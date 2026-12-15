"""Config and options flow for WillyWeather Radar."""
from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import WillyWeatherAPI, WillyWeatherApiError
from .const import (
    CONF_API_KEY,
    CONF_BLUR_RADIUS,
    CONF_CACHE_DURATION,
    CONF_SCALE_FACTOR,
    CONF_SMOOTH,
    CONF_UPSCALE,
    DEFAULT_BLUR_RADIUS,
    DEFAULT_CACHE_DURATION,
    DEFAULT_SCALE_FACTOR,
    DEFAULT_SMOOTH,
    DEFAULT_UPSCALE,
    DOMAIN,
    MAP_TYPE_NATIONAL,
)


async def _validate_key(hass, api_key: str, lat: float, lng: float) -> None:
    api = WillyWeatherAPI(async_get_clientsession(hass), api_key)
    await api.get_map_providers(lat, lng, MAP_TYPE_NATIONAL)


class WillyWeatherRadarConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle the initial setup (API key only)."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if self._async_current_entries():
            return self.async_abort(reason="single_instance_allowed")

        errors: dict[str, str] = {}
        if user_input is not None:
            try:
                await _validate_key(
                    self.hass,
                    user_input[CONF_API_KEY],
                    self.hass.config.latitude,
                    self.hass.config.longitude,
                )
            except WillyWeatherApiError as err:
                if err.maps_forbidden:
                    errors["base"] = "maps_not_authorised"
                elif err.invalid_auth:
                    errors["base"] = "invalid_auth"
                else:
                    errors["base"] = "cannot_connect"
            else:
                return self.async_create_entry(
                    title="WillyWeather Radar",
                    data={CONF_API_KEY: user_input[CONF_API_KEY]},
                )

        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema({vol.Required(CONF_API_KEY): str}),
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(entry: ConfigEntry) -> OptionsFlow:
        return WillyWeatherRadarOptionsFlow()


class WillyWeatherRadarOptionsFlow(OptionsFlow):
    """Edit server-side image processing and caching after setup."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(title="", data=user_input)

        options = self.config_entry.options
        schema = vol.Schema(
            {
                vol.Optional(
                    CONF_UPSCALE,
                    default=options.get(CONF_UPSCALE, DEFAULT_UPSCALE),
                ): bool,
                vol.Optional(
                    CONF_SMOOTH,
                    default=options.get(CONF_SMOOTH, DEFAULT_SMOOTH),
                ): bool,
                vol.Optional(
                    CONF_SCALE_FACTOR,
                    default=options.get(CONF_SCALE_FACTOR, DEFAULT_SCALE_FACTOR),
                ): vol.All(vol.Coerce(float), vol.Range(min=1.0, max=4.0)),
                vol.Optional(
                    CONF_BLUR_RADIUS,
                    default=options.get(CONF_BLUR_RADIUS, DEFAULT_BLUR_RADIUS),
                ): vol.All(vol.Coerce(float), vol.Range(min=0.0, max=5.0)),
                vol.Optional(
                    CONF_CACHE_DURATION,
                    default=options.get(CONF_CACHE_DURATION, DEFAULT_CACHE_DURATION),
                ): vol.All(vol.Coerce(int), vol.Range(min=1, max=360)),
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema)
