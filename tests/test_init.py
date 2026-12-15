"""Setup and HTTP view tests."""
from homeassistant.const import CONF_LATITUDE, CONF_LONGITUDE
from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from custom_components.willyweather_radar.const import (
    CONF_API_KEY,
    CONF_SMOOTH,
    CONF_UPSCALE,
    DATA_API,
    DOMAIN,
)

MAPS_URL = "https://api.willyweather.com.au/v2/TESTKEY/maps.json"
OVERLAY_URL = "https://cdnmaps.willyweather.com.au/radar/frame.png"

PROVIDER = {
    "bounds": {"minLat": -45, "minLng": 110, "maxLat": -8, "maxLng": 155},
    "overlayPath": "https://cdnmaps.willyweather.com.au/radar/",
    "overlays": [
        {"dateTime": "2026-12-15 05:00:00", "name": "a.png"},
        {"dateTime": "2026-12-15 05:10:00", "name": "frame.png"},
    ],
}


async def _setup(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> MockConfigEntry:
    aioclient_mock.get(MAPS_URL, json=[PROVIDER])
    aioclient_mock.get(OVERLAY_URL, content=b"PNGBYTES")
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={CONF_API_KEY: "TESTKEY", CONF_LATITUDE: -33.8, CONF_LONGITUDE: 151.2},
        options={CONF_UPSCALE: False, CONF_SMOOTH: False},
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def test_setup_stores_client(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    await _setup(hass, aioclient_mock)
    assert DATA_API in hass.data[DOMAIN]


async def test_timestamps_view(
    hass: HomeAssistant, hass_client, aioclient_mock: AiohttpClientMocker
) -> None:
    await _setup(hass, aioclient_mock)
    client = await hass_client()
    resp = await client.get(
        "/api/willyweather_radar/timestamps?lat=-33.8&lng=151.2&limit=5"
    )
    assert resp.status == 200
    assert await resp.json() == ["2026-12-15 05:00:00", "2026-12-15 05:10:00"]


async def test_frame_view(
    hass: HomeAssistant, hass_client, aioclient_mock: AiohttpClientMocker
) -> None:
    await _setup(hass, aioclient_mock)
    client = await hass_client()
    resp = await client.get("/api/willyweather_radar/frame?lat=-33.8&lng=151.2")
    assert resp.status == 200
    assert resp.headers["X-Radar-Bounds-South"] == "-45"
    assert resp.headers["X-Radar-Bounds-East"] == "155"
    assert resp.content_type == "image/png"
    assert await resp.read() == b"PNGBYTES"


async def test_frame_view_requires_auth(
    hass: HomeAssistant, hass_client_no_auth, aioclient_mock: AiohttpClientMocker
) -> None:
    await _setup(hass, aioclient_mock)
    client = await hass_client_no_auth()
    resp = await client.get("/api/willyweather_radar/frame?lat=-33.8&lng=151.2")
    assert resp.status == 401
