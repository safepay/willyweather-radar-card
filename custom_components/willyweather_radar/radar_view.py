"""Authenticated HTTP views proxying WillyWeather radar."""
from __future__ import annotations

import logging
from typing import Any

from aiohttp import web

from homeassistant.components.http import HomeAssistantView
from homeassistant.core import HomeAssistant

from .api import FrameCache, WillyWeatherAPI, WillyWeatherApiError, process_image
from .const import (
    CONF_BLUR_RADIUS,
    CONF_SCALE_FACTOR,
    CONF_SMOOTH,
    CONF_UPSCALE,
    DATA_API,
    DATA_CACHE,
    DEFAULT_BLUR_RADIUS,
    DEFAULT_SCALE_FACTOR,
    DOMAIN,
    MAP_TYPE_NATIONAL,
)

_LOGGER = logging.getLogger(__name__)

_DEFAULT_LAT = -33.8688
_DEFAULT_LNG = 151.2093


def _domain_data(hass: HomeAssistant) -> dict[str, Any] | None:
    return hass.data.get(DOMAIN)


class _RadarBaseView(HomeAssistantView):
    requires_auth = True

    @staticmethod
    def _latlng(request: web.Request) -> tuple[float, float]:
        query = request.query
        try:
            return float(query.get("lat", _DEFAULT_LAT)), float(
                query.get("lng", _DEFAULT_LNG)
            )
        except (TypeError, ValueError):
            return _DEFAULT_LAT, _DEFAULT_LNG


class RadarTimestampsView(_RadarBaseView):
    url = "/api/willyweather_radar/timestamps"
    name = "api:willyweather_radar:timestamps"

    async def get(self, request: web.Request) -> web.Response:
        hass: HomeAssistant = request.app["hass"]
        data = _domain_data(hass)
        if not data or DATA_API not in data:
            return web.json_response([], status=503)

        api: WillyWeatherAPI = data[DATA_API]
        lat, lng = self._latlng(request)
        try:
            limit = int(request.query.get("limit", 5))
        except (TypeError, ValueError):
            limit = 5

        try:
            providers = await api.get_map_providers(lat, lng, MAP_TYPE_NATIONAL)
        except WillyWeatherApiError as err:
            _LOGGER.error("Timestamps lookup failed: %s", err)
            return web.json_response([], status=502)

        if not providers:
            return web.json_response([])

        overlays = providers[0].get("overlays", [])
        return web.json_response([o["dateTime"] for o in overlays[-limit:]])


class RadarFrameView(_RadarBaseView):
    url = "/api/willyweather_radar/frame"
    name = "api:willyweather_radar:frame"

    async def get(self, request: web.Request) -> web.Response:
        hass: HomeAssistant = request.app["hass"]
        data = _domain_data(hass)
        if not data or DATA_API not in data:
            return web.json_response({"error": "not set up"}, status=503)

        api: WillyWeatherAPI = data[DATA_API]
        cache: FrameCache = data[DATA_CACHE]
        options: dict[str, Any] = data["options"]

        lat, lng = self._latlng(request)
        timestamp = request.query.get("timestamp")

        upscale = _flag(request, "upscale", options.get(CONF_UPSCALE, True))
        smooth = _flag(request, "smooth", options.get(CONF_SMOOTH, True))
        scale_factor = (
            _num(request, "scale", options.get(CONF_SCALE_FACTOR, DEFAULT_SCALE_FACTOR))
            if upscale
            else 1.0
        )
        blur_radius = (
            _num(request, "blur", options.get(CONF_BLUR_RADIUS, DEFAULT_BLUR_RADIUS))
            if smooth
            else 1.0
        )

        try:
            providers = await api.get_map_providers(lat, lng, MAP_TYPE_NATIONAL)
        except WillyWeatherApiError as err:
            _LOGGER.error("Frame lookup failed: %s", err)
            return web.json_response({"error": "upstream failure"}, status=502)

        if not providers:
            return web.json_response({"error": "no radar data"}, status=404)

        provider = providers[0]
        overlays = provider.get("overlays", [])
        if not overlays:
            return web.json_response({"error": "no overlays"}, status=404)

        if timestamp:
            overlay = next(
                (o for o in overlays if o["dateTime"] == timestamp), overlays[-1]
            )
        else:
            overlay = overlays[-1]
        overlay_name = overlay["name"]

        image_data = await hass.async_add_executor_job(
            cache.load, overlay_name, upscale, smooth, scale_factor, blur_radius
        )

        if image_data is None:
            raw = await api.download_overlay(provider["overlayPath"], overlay_name)
            if not raw:
                return web.json_response({"error": "download failed"}, status=502)
            image_data = await hass.async_add_executor_job(
                lambda: process_image(
                    raw,
                    upscale=upscale,
                    smooth=smooth,
                    scale_factor=scale_factor,
                    blur_radius=blur_radius,
                )
            )
            await hass.async_add_executor_job(
                cache.save,
                overlay_name,
                image_data,
                upscale,
                smooth,
                scale_factor,
                blur_radius,
            )

        bounds = provider["bounds"]
        return web.Response(
            body=image_data,
            content_type="image/png",
            headers={
                "X-Radar-Bounds-South": str(bounds["minLat"]),
                "X-Radar-Bounds-West": str(bounds["minLng"]),
                "X-Radar-Bounds-North": str(bounds["maxLat"]),
                "X-Radar-Bounds-East": str(bounds["maxLng"]),
                "Cache-Control": "no-cache",
            },
        )


def _flag(request: web.Request, key: str, default: bool) -> bool:
    raw = request.query.get(key)
    return default if raw is None else raw.lower() == "true"


def _num(request: web.Request, key: str, default: float) -> float:
    try:
        return float(request.query.get(key, default))
    except (TypeError, ValueError):
        return float(default)
