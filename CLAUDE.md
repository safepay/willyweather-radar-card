# CLAUDE.md

Guidance for AI agents (and humans) working in this repo. Keep it short and
repo-specific: record the non-obvious, not what the code already shows.

## What this is

A Home Assistant **custom integration** that proxies the WillyWeather maps API
and serves animated Australian weather radar, **plus a bundled Lovelace card**
that renders it on a live Leaflet map. There is **no build step**: the Python
runs as-is inside HA core, and the card JS is shipped and loaded verbatim (no
bundler, no transpile).

- Integration (`custom_components/willyweather_radar/`): `api.py`
  (`WillyWeatherAPI`, `process_image`, `FrameCache`), `radar_view.py` (the two
  authenticated HTTP views), `config_flow.py`, `__init__.py` (registers the
  views, serves + auto-registers the card, stores the client on
  `hass.data[DOMAIN]`).
- Card (`custom_components/willyweather_radar/frontend/willyweather-radar-card.js`):
  vanilla Lit + Leaflet (both from a CDN, for now).
- Endpoints: `GET /api/willyweather_radar/timestamps` and `.../frame`. Both
  `requires_auth`; the card calls them via `_authFetch` (HA token). Frame
  bounds travel in `X-Radar-Bounds-*` response headers.

## Architecture notes (non-obvious)

- **Single-instance.** One API key, one config entry. The views read the one
  client from `hass.data[DOMAIN]`; the config flow aborts a second entry.
- **No entities, no coordinator.** This is a frontend-proxy integration, unlike
  the entity-based `ha_bom_australia` sibling — do not add coordinator
  machinery.
- **Blocking work goes to the executor.** HTTP is async (aiohttp via
  `async_get_clientsession`). Pillow processing and the disk cache are blocking
  and are called with `hass.async_add_executor_job` from `radar_view.py`.
- **National radar only (Milestone 1).** `MAP_TYPE_NATIONAL = "radar"`; the
  `zoom` query param is accepted but ignored server-side. The regional zoom
  pyramid is Milestone 2 (see `docs/MIGRATION_PLAN.md`) — net-new, not a port.
- **Frames use authenticated fetch, not signed paths.** Keeping the
  fetch→blob→overlay pattern preserves the `X-Radar-Bounds-*` header mechanism.

## Workflow rules (read first)

- **Use a pull request — always the default.** Branch → PR → merge to `main`;
  do not push directly to `main`.
- **Never bump the version in a PR.** `version` in
  `custom_components/willyweather_radar/manifest.json` is the single source of
  truth, bumped only by the release workflow.
- **Changelog:** add entries under the top heading of `CHANGELOG.md`.
- **No AI attribution** in commit messages or PR descriptions.
- **Minimal code comments.** Prefer self-explanatory names; comment only
  non-obvious intent.
