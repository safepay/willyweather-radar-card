"""WillyWeather API client, image processing and frame cache."""
from __future__ import annotations

import asyncio
import json
import logging
import os
import time
from io import BytesIO
from typing import Any

import aiohttp
from PIL import Image, ImageFilter

from .const import BASE_URL, HISTORY_LIMIT, HISTORY_OFFSET, USER_AGENT

_LOGGER = logging.getLogger(__name__)

_REQUEST_TIMEOUT = aiohttp.ClientTimeout(total=15)


class WillyWeatherApiError(Exception):
    """WillyWeather API is unreachable or rejected the request."""

    def __init__(
        self,
        message: str,
        *,
        invalid_auth: bool = False,
        maps_forbidden: bool = False,
    ) -> None:
        super().__init__(message)
        self.invalid_auth = invalid_auth
        self.maps_forbidden = maps_forbidden


class WillyWeatherAPI:
    """Async interface to the WillyWeather maps API."""

    def __init__(self, session: aiohttp.ClientSession, api_key: str) -> None:
        self._session = session
        self._api_key = api_key

    async def get_map_providers(
        self,
        lat: float,
        lng: float,
        map_type: str,
        offset: int = HISTORY_OFFSET,
        limit: int = HISTORY_LIMIT,
    ) -> list[dict[str, Any]]:
        """Return map providers (with overlay lists) for a location."""
        url = f"{BASE_URL}/{self._api_key}/maps.json"
        headers = {
            "Content-Type": "application/json",
            "User-Agent": USER_AGENT,
            "x-payload": json.dumps(
                {
                    "lat": lat,
                    "lng": lng,
                    "mapTypes": [{"code": map_type}],
                    "offset": offset,
                    "limit": limit,
                    "verbose": True,
                    "units": {"distance": "km", "speed": "km/h"},
                }
            ),
        }

        try:
            async with self._session.get(
                url, headers=headers, timeout=_REQUEST_TIMEOUT
            ) as resp:
                if resp.status == 401:
                    raise WillyWeatherApiError(
                        "WillyWeather rejected the API key (401)",
                        invalid_auth=True,
                    )
                if resp.status == 403:
                    detail = (await resp.text())[:200]
                    raise WillyWeatherApiError(
                        f"WillyWeather account not authorised for the maps "
                        f"endpoint (403): {detail}",
                        maps_forbidden=True,
                    )
                resp.raise_for_status()
                data = await resp.json()
        except WillyWeatherApiError:
            raise
        except (aiohttp.ClientError, asyncio.TimeoutError, json.JSONDecodeError) as err:
            raise WillyWeatherApiError(f"Failed to get map providers: {err}") from err

        if not isinstance(data, list):
            raise WillyWeatherApiError("Unexpected maps response (not a list)")
        return data

    async def download_overlay(
        self, overlay_path: str, overlay_name: str
    ) -> bytes | None:
        """Download a raw overlay image, or None on failure."""
        if overlay_path.startswith("//"):
            url = f"https:{overlay_path}{overlay_name}"
        else:
            url = f"{overlay_path}{overlay_name}"

        try:
            async with self._session.get(url, timeout=_REQUEST_TIMEOUT) as resp:
                resp.raise_for_status()
                return await resp.read()
        except (aiohttp.ClientError, asyncio.TimeoutError) as err:
            _LOGGER.error("Failed to download overlay %s: %s", url, err)
            return None


def process_image(
    data: bytes,
    *,
    upscale: bool,
    smooth: bool,
    scale_factor: float,
    blur_radius: float,
) -> bytes:
    """Upscale and/or blur a PNG. Blocking; run in executor. Returns the
    original bytes on any Pillow failure so a bad decode never drops a frame."""
    if not (upscale or smooth):
        return data

    try:
        img = Image.open(BytesIO(data))
        if upscale:
            new_size = (int(img.width * scale_factor), int(img.height * scale_factor))
            img = img.resize(new_size, Image.LANCZOS)
        if smooth:
            img = img.filter(ImageFilter.GaussianBlur(radius=blur_radius))
        output = BytesIO()
        img.save(output, format="PNG", optimize=True)
        return output.getvalue()
    except Exception as err:  # noqa: BLE001
        _LOGGER.warning("Image processing failed (%s); using original", err)
        return data


class FrameCache:
    """Disk-backed cache of processed frames. Methods are blocking; run in
    the executor."""

    def __init__(self, cache_dir: str, duration_minutes: int) -> None:
        self._dir = cache_dir
        self._duration = duration_minutes * 60

    def _path(
        self,
        overlay_name: str,
        upscale: bool,
        smooth: bool,
        scale_factor: float,
        blur_radius: float,
    ) -> str:
        safe = overlay_name.replace("/", "_").replace("\\", "_")
        if upscale or smooth:
            parts = []
            if upscale:
                parts.append(f"scale{scale_factor:.1f}")
            if smooth:
                parts.append(f"blur{blur_radius:.1f}")
            safe = f"{safe}_{'_'.join(parts)}"
        return os.path.join(self._dir, safe)

    def load(
        self,
        overlay_name: str,
        upscale: bool,
        smooth: bool,
        scale_factor: float,
        blur_radius: float,
    ) -> bytes | None:
        path = self._path(overlay_name, upscale, smooth, scale_factor, blur_radius)
        try:
            if time.time() - os.path.getmtime(path) > self._duration:
                return None
            with open(path, "rb") as handle:
                return handle.read()
        except OSError:
            return None

    def save(
        self,
        overlay_name: str,
        data: bytes,
        upscale: bool,
        smooth: bool,
        scale_factor: float,
        blur_radius: float,
    ) -> None:
        path = self._path(overlay_name, upscale, smooth, scale_factor, blur_radius)
        try:
            os.makedirs(self._dir, exist_ok=True)
            with open(path, "wb") as handle:
                handle.write(data)
        except OSError as err:
            _LOGGER.warning("Failed to cache %s: %s", overlay_name, err)
