"""Config and options flow tests."""
from unittest.mock import patch

import aiohttp
from homeassistant import config_entries
from homeassistant.const import CONF_LATITUDE, CONF_LONGITUDE
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from custom_components.willyweather_radar.const import (
    CONF_API_KEY,
    CONF_BLUR_RADIUS,
    CONF_CACHE_DURATION,
    CONF_FRAMES,
    CONF_SCALE_FACTOR,
    CONF_SMOOTH,
    CONF_UPSCALE,
    DOMAIN,
)

MAPS_URL = "https://api.willyweather.com.au/v2/TESTKEY/maps.json"
USER_INPUT = {CONF_API_KEY: "TESTKEY", CONF_LATITUDE: -33.8, CONF_LONGITUDE: 151.2}


async def _submit(hass: HomeAssistant, user_input: dict) -> dict:
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    return await hass.config_entries.flow.async_configure(
        result["flow_id"], user_input
    )


async def test_user_flow_success(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(MAPS_URL, json=[])
    with patch(
        "custom_components.willyweather_radar.async_setup_entry", return_value=True
    ):
        result = await _submit(hass, USER_INPUT)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"][CONF_API_KEY] == "TESTKEY"
    assert result["data"][CONF_LATITUDE] == -33.8


async def test_user_flow_invalid_auth(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(MAPS_URL, status=401)
    result = await _submit(hass, USER_INPUT)
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "invalid_auth"}


async def test_user_flow_maps_not_authorised(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(
        MAPS_URL,
        status=403,
        text='{"error":{"description":"not authorised for the maps endpoint"}}',
    )
    result = await _submit(hass, USER_INPUT)
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "maps_not_authorised"}


async def test_user_flow_cannot_connect(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(MAPS_URL, exc=aiohttp.ClientError())
    result = await _submit(hass, USER_INPUT)
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "cannot_connect"}


async def test_single_instance(hass: HomeAssistant) -> None:
    MockConfigEntry(domain=DOMAIN, data={CONF_API_KEY: "x"}).add_to_hass(hass)
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "single_instance_allowed"


async def test_options_flow(hass: HomeAssistant) -> None:
    entry = MockConfigEntry(domain=DOMAIN, data={CONF_API_KEY: "x"})
    entry.add_to_hass(hass)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] is FlowResultType.FORM

    submitted = {
        CONF_FRAMES: 3,
        CONF_UPSCALE: False,
        CONF_SMOOTH: False,
        CONF_SCALE_FACTOR: 2.0,
        CONF_BLUR_RADIUS: 1.0,
        CONF_CACHE_DURATION: 30,
    }
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], submitted
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"][CONF_FRAMES] == 3
    assert result["data"][CONF_UPSCALE] is False
