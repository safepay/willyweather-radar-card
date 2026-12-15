"""The WillyWeather Radar integration: serves the card and proxies the API."""
from __future__ import annotations

import logging
import os
from typing import Any

from homeassistant.components.frontend import add_extra_js_url
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.loader import async_get_integration

from .api import FrameCache, WillyWeatherAPI
from .const import (
    CARD_FILENAME,
    CARD_URL,
    CONF_API_KEY,
    CONF_BLUR_RADIUS,
    CONF_CACHE_DURATION,
    CONF_FRAMES,
    CONF_SCALE_FACTOR,
    CONF_SMOOTH,
    CONF_UPSCALE,
    DATA_API,
    DATA_CACHE,
    DEFAULT_BLUR_RADIUS,
    DEFAULT_CACHE_DURATION,
    DEFAULT_FRAMES,
    DEFAULT_SCALE_FACTOR,
    DEFAULT_SMOOTH,
    DEFAULT_UPSCALE,
    DOMAIN,
)
from .radar_view import RadarFrameView, RadarTimestampsView

_LOGGER = logging.getLogger(__name__)

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

_FRONTEND_READY = "frontend_ready"


def _resolved_options(entry: ConfigEntry) -> dict[str, Any]:
    options = entry.options
    return {
        CONF_FRAMES: options.get(CONF_FRAMES, DEFAULT_FRAMES),
        CONF_UPSCALE: options.get(CONF_UPSCALE, DEFAULT_UPSCALE),
        CONF_SMOOTH: options.get(CONF_SMOOTH, DEFAULT_SMOOTH),
        CONF_SCALE_FACTOR: options.get(CONF_SCALE_FACTOR, DEFAULT_SCALE_FACTOR),
        CONF_BLUR_RADIUS: options.get(CONF_BLUR_RADIUS, DEFAULT_BLUR_RADIUS),
        CONF_CACHE_DURATION: options.get(CONF_CACHE_DURATION, DEFAULT_CACHE_DURATION),
    }


async def _async_register_frontend(hass: HomeAssistant) -> None:
    if hass.data.get(DOMAIN, {}).get(_FRONTEND_READY):
        return

    card_path = os.path.join(os.path.dirname(__file__), "frontend", CARD_FILENAME)
    await hass.http.async_register_static_paths(
        [StaticPathConfig(CARD_URL, card_path, cache_headers=True)]
    )

    # Cache-bust by version: HACS does not stamp the URL for an integration-category
    # repo, and the card is injected here rather than as a HACS Lovelace resource.
    integration = await async_get_integration(hass, DOMAIN)
    version = str(integration.version) if integration.version else ""
    add_extra_js_url(hass, f"{CARD_URL}?v={version}" if version else CARD_URL)

    hass.http.register_view(RadarTimestampsView())
    hass.http.register_view(RadarFrameView())

    hass.data.setdefault(DOMAIN, {})[_FRONTEND_READY] = True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up WillyWeather Radar from a config entry."""
    options = _resolved_options(entry)
    api = WillyWeatherAPI(async_get_clientsession(hass), entry.data[CONF_API_KEY])
    cache = FrameCache(hass.config.path(f"{DOMAIN}_cache"), options[CONF_CACHE_DURATION])

    await _async_register_frontend(hass)
    domain_data = hass.data.setdefault(DOMAIN, {})
    domain_data[DATA_API] = api
    domain_data[DATA_CACHE] = cache
    domain_data["options"] = options

    entry.async_on_unload(entry.add_update_listener(_async_update_options))
    return True


async def _async_update_options(hass: HomeAssistant, entry: ConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Drop runtime data; views and the card asset stay registered and 503."""
    domain_data = hass.data.get(DOMAIN, {})
    for key in (DATA_API, DATA_CACHE, "options"):
        domain_data.pop(key, None)
    return True
