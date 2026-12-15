# WillyWeather Radar

Home Assistant custom integration that displays animated Australian weather radar, with a bundled Lovelace card. The integration proxies the [WillyWeather](https://www.willyweather.com.au/) API from inside Home Assistant, so your API key stays server-side and the card works locally, over HTTPS, and via Nabu Casa remote.

This repo replaces the previous two-part setup (a separate add-on plus a standalone card). See [docs/MIGRATION_PLAN.md](docs/MIGRATION_PLAN.md) for the full plan.

## Features

- 🗺️ Auto-centers on your Home Assistant home zone
- 🎬 Auto-animates the latest radar frames
- 🔐 API key kept server-side; no hardcoded host or port
- 🌐 Works locally, over HTTPS, and via Nabu Casa remote
- 📦 Card is auto-registered — no manual Lovelace resource step

## Requirements

- Home Assistant 2024.11 or newer
- A [WillyWeather API key](https://www.willyweather.com.au/info/api.html)

## Installation (HACS)

1. In HACS, add this repository as a custom repository with category **Integration**.
2. Install **WillyWeather Radar** and restart Home Assistant.
3. Go to **Settings → Devices & Services → Add Integration**, search for **WillyWeather Radar**, and enter your API key.

## Upgrading from the card + add-on

The old setup shipped a Lovelace **card** (HACS "Frontend" category) and a separate **add-on**. This repo is now an **integration**. Because the HACS category changed, HACS will not migrate the old install automatically:

1. Remove the old WillyWeather Radar **card** from HACS and delete its Lovelace resource (**Settings → Dashboards → Resources**).
2. Stop and uninstall the old **WillyWeather Radar add-on**.
3. Install this integration as above. The card registers itself, so your existing `type: custom:willyweather-radar-card` dashboard entries keep working.

## Card usage

Add a card to any dashboard:

```yaml
type: custom:willyweather-radar-card
```

### Card options (what you see)

Set per card in the dashboard — these control the view:

| Option | Type | Default | Description |
|--------|------|---------|-------------|
| `zoom` | number | 8 | Initial zoom level (1–15) |
| `frames` | number | 5 | Radar frames to animate (1–10) |
| `base_map` | string | `esri` | Base map: `esri`, `esri_topo`, `esri_gray`, `satellite`, or `osm` |
| `latitude` | number | home zone | Optional map centre latitude |
| `longitude` | number | home zone | Optional map centre longitude |

The default base map is Esri (keyless, embed-friendly); `osm` is offered for networks that allow OpenStreetMap's tile servers.

### Integration options (server-side)

Set once in the integration's **Configure** dialog — these control how frames are fetched and processed, and apply to every card: image upscaling and smoothing (`upscale`, `smooth`, `scale_factor`, `blur_radius`) and server cache duration (`cache_duration`).

## How it works

The integration registers two authenticated endpoints:

- `GET /api/willyweather_radar/timestamps` — recent radar frame timestamps
- `GET /api/willyweather_radar/frame` — a processed PNG frame with `X-Radar-Bounds-*` headers

The card fetches both with your Home Assistant auth token, so they resolve over any session. Milestone 1 serves the national radar (matching the previous add-on). The interactive regional-radar zoom pyramid is planned for Milestone 2.

## License

MIT License

## Credits

- Weather data: [WillyWeather](https://www.willyweather.com.au/)
- Map tiles: [OpenStreetMap](https://www.openstreetmap.org/)
- Built with [Leaflet.js](https://leafletjs.com/)
