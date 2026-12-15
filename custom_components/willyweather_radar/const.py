"""Constants for the WillyWeather Radar integration."""
from __future__ import annotations

from typing import Final

DOMAIN: Final = "willyweather_radar"

BASE_URL: Final = "https://api.willyweather.com.au/v2"
USER_AGENT: Final = "HomeAssistant-WillyWeatherRadar/2.0"
MAP_TYPE_NATIONAL: Final = "radar"
HISTORY_OFFSET: Final = -60
HISTORY_LIMIT: Final = 60

CONF_API_KEY: Final = "api_key"

CONF_FRAMES: Final = "frames"
CONF_UPSCALE: Final = "upscale"
CONF_SMOOTH: Final = "smooth"
CONF_SCALE_FACTOR: Final = "scale_factor"
CONF_BLUR_RADIUS: Final = "blur_radius"
CONF_CACHE_DURATION: Final = "cache_duration"

DEFAULT_FRAMES: Final = 5
DEFAULT_UPSCALE: Final = True
DEFAULT_SMOOTH: Final = True
DEFAULT_SCALE_FACTOR: Final = 1.5
DEFAULT_BLUR_RADIUS: Final = 1.0
DEFAULT_CACHE_DURATION: Final = 60

DATA_API: Final = "api"
DATA_CACHE: Final = "cache"

CARD_FILENAME: Final = "willyweather-radar-card.js"
CARD_URL: Final = f"/{DOMAIN}/{CARD_FILENAME}"
