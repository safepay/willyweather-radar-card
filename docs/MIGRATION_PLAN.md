# WillyWeather Radar — Migration Plan

Rearchitect the WillyWeather radar project from a Home Assistant **add-on + a
separate Lovelace card** into a single **HACS custom integration with a bundled
card**, and retire the old repos.

## Decisions (locked)

- **Architecture: custom integration + bundled card** (not an add-on).
  A `custom_components/willyweather_radar/` component runs inside HA core,
  proxies the WillyWeather API (API key stays server-side), and serves radar at
  `/api/willyweather_radar/...`. The card reaches that over the authenticated HA
  session, so it works locally, over HTTPS, and via Nabu Casa remote.
- **Ship the migration first; the regional pyramid is a follow-up.** The current
  server is national-radar only (verified: `server.py` hardcodes `map_type='radar'`
  and ignores `zoom`). Milestone 1 ports that national behaviour onto a reachable
  integration backend — this alone fixes the remote/HTTPS bug. Milestone 2 adds
  the interactive zoom→provider pyramid (below) as a separate PR, where the real
  unknowns live (regional provider coverage, cache growth, rate limits).
- **Frames load via authenticated fetch, not signed paths.** The card already
  fetches frames with `fetch()` → blob → Leaflet overlay and reads bounds from
  `X-Radar-Bounds-*` response headers. We keep that pattern and make the fetch
  carry the HA auth token, so it works remotely while the header-based bounds
  mechanism survives untouched. (Signed paths would force bounds out of headers,
  since an `<img>` exposes none — kept only as a fallback.)
- **Interactive pyramid (Milestone 2, not location-locked).** The integration
  fetches WillyWeather on demand and picks a `regional-radar` provider by the
  card's zoom level (a resolution "pyramid": national when zoomed out, higher-res
  regional when zoomed in, nearest the viewport centre). Pan anywhere → it fetches
  that region. Cached server-side. This is net-new work, not a port. The detailed
  design (and what the regional API actually returns) is in
  `MILESTONE_2_PLAN.md`.
- **Target repo: repurpose `willyweather-radar-card`** into the combined
  integration + card (likely renamed `willyweather-radar`). One repo replaces
  two.
- **Retire `willyweather-radar-addon`** (the current server repo) and fold the
  standalone card into the new repo.
- **Full BOM-parity scaffolding:** `CLAUDE.md`, `CHANGELOG.md`, `.github/`
  (lint + manual-dispatch release, issue templates), real metadata.

## Why not the alternatives

- **Keep the add-on + live server (status quo).** A custom Lovelace card cannot
  reliably reach a live add-on backend remotely: HA's ingress session endpoint
  returns 401/503 from card JS (home-assistant/supervisor#7096); only iframe
  webpage cards work, not a data-fetching map card. The current card's hardcoded
  `http://homeassistant.local:8099` breaks on HTTPS dashboards (mixed content),
  Nabu Casa remote, and non-default hostnames/ports.
- **Add-on, BOM-style file generation** (write frames to `/config/www`, card
  reads `/local/...`). Robust everywhere, but can't fetch arbitrary live
  locations on demand — less flexible than the integration, which gets both
  robustness *and* live per-location fetching because its backend is reachable.

## Key techniques

- **Authenticated fetch for frames.** The card fetches each frame with the HA
  auth token (reusing the existing `fetch()` → blob → `L.imageOverlay` pattern),
  so overlays load locally, over HTTPS, and via Nabu Casa remote. The
  `X-Radar-Bounds-*` response headers stay as the bounds mechanism. This replaces
  the hardcoded `http://homeassistant.local:8099` host/port.
- **Auto-registered card resource.** The integration registers the card JS via
  `async_register_static_paths` (the non-deprecated async API) +
  `frontend.add_extra_js_url`, so users do **not** perform a manual
  Lovelace-resource step. Note `add_extra_js_url` injects the module into every
  HA frontend page — deliberate, but a side effect to be aware of.
- **Reused almost verbatim** from the current server (`server.py`): the
  `WillyWeatherAPI` client (`get_map_providers`, `download_overlay`, connection
  pooling), the Pillow upscale/blur, and the frame cache — moved from a Flask
  route into a `HomeAssistantView`.

## Build plan (ordered)

### Phase 0 — Prep (before any code)
- Clone `willyweather-radar-card` locally (the `willyweather-radar-addon`
  checkout is not the target). All work on a branch → PR.
- Confirm the HA minimum version to target (`auth/sign_path` and config-flow
  APIs are long-stable, so any recent HA is fine).
- Decide the repo rename timing (`willyweather-radar-card` → `willyweather-radar`);
  note the HACS caveat (users may need to re-add after a rename).

### Phase 1 — Repo re-scaffold to a HACS integration
1. Add `custom_components/willyweather_radar/` with `__init__.py`,
   `manifest.json`, `const.py`, `config_flow.py`, `api.py`, `radar_view.py`,
   `strings.json` + `translations/en.json`.
2. Move `willyweather-radar-card.js` → `www/willyweather-radar-card.js`
   (served + auto-registered by the integration).
3. Update `hacs.json` for an integration (`"content_in_root": false`, name, HA
   version floor). Keep `info.md`.
4. Rewrite root `README.md` (HACS install, config flow, card usage). Add
   `CHANGELOG.md`, `CLAUDE.md`.

### Phase 2 — Backend: `api.py` (port from `server.py`)
5. Port `WillyWeatherAPI` (`get_map_providers`, `download_overlay`, connection
   pooling) verbatim. Keep national (`map_type='radar'`) behaviour for Milestone 1.
6. *(Milestone 2)* Add a **zoom → provider** resolver: map Leaflet zoom →
   `national` vs `regional-radar` range, and pick the regional provider nearest
   the viewport centre (the "overlapping radars at different zooms" pyramid).
   Net-new, not a port — deferred to the follow-up PR.
7. Port the Pillow upscale/blur and the frame cache (disk-backed under
   `hass.config.path(...)`, to survive restarts; keyed by provider + timestamp +
   processing params).

### Phase 3 — Backend: `radar_view.py` (replaces Flask routes)
8. Register two `HomeAssistantView`s in `__init__.py`:
   - `GET /api/willyweather_radar/timestamps?lat&lng&zoom` → JSON list.
   - `GET /api/willyweather_radar/frame?lat&lng&zoom&timestamp` → PNG +
     `X-Radar-Bounds-*` headers (ported logic).
9. `requires_auth = True` for both views. The card fetches both with the HA auth
   token, so frames load remotely while the `X-Radar-Bounds-*` headers remain the
   bounds mechanism (no signed paths).
10. Store the API client + config on `hass.data[DOMAIN]`; read the API key and
    options from the config entry.

### Phase 4 — Config flow (`config_flow.py`)
11. UI setup form: `api_key` (required), default `latitude`/`longitude`
    (prefilled from `hass.config` home), and options: `frames` (default 5),
    `upscale`, `scale_factor`, `blur_radius`, `cache_duration`.
12. Validate the API key with one `maps.json` call; friendly error on failure.
13. `OptionsFlow` so processing/frame settings are editable after setup.

### Phase 5 — Card changes (`www/willyweather-radar-card.js`)
14. Delete `_getAddonUrl` and the `homeassistant.local:8099` hardcode.
15. Timestamps via `hass.callApi('GET', 'willyweather_radar/timestamps?...')`.
16. Frames via an **authenticated fetch** (HA token) to
    `/api/willyweather_radar/frame?...` → blob → `L.imageOverlay`, reading bounds
    from the `X-Radar-Bounds-*` response headers exactly as today. No signed paths.
17. Keep the 5-frame animation and the editor. *(Milestone 2)* add the zoom →
    range request param for the pyramid. Consider vendoring Leaflet/Lit instead of
    the unpkg CDN loads (CSP / offline / privacy on remote dashboards).
18. Confirm the card auto-registers via the integration — no manual Lovelace
    resource step.

### Phase 6 — BOM-parity CI & release
19. `.github/workflows/lint.yaml` (hassfest / HACS validation + ruff / lightweight
    JS lint).
20. `.github/workflows/release.yml` — manual dispatch, bumps `version` in
    `manifest.json`, tags, generates notes (single version source here, unlike
    BOM's two).
21. Issue templates + `release.yml` notes config.

### Phase 7 — Verify
22. Install the branch in a test HA (HACS custom repo), set the API key, add
    `type: custom:willyweather-radar-card`, and confirm: national at low zoom,
    regional at high zoom, animation, and loading over an HTTPS / remote session
    (the signed-path check).

### Phase 8 — Retire the old repos
23. After verification: archive `willyweather-radar-addon` (this repo) with a
    README banner pointing to the new integration.
24. Add a deprecation pointer to the standalone card's `README` / `info.md`
    (steps only — don't touch those repos without maintainer sign-off).

## Risks to validate early

- Authenticated binary fetch from card JS: confirm the chosen call (e.g.
  `hass.fetchWithAuth`) returns a `Response` whose `.blob()` and
  `X-Radar-Bounds-*` headers are both readable over a remote/Nabu Casa session.
  (Replaces the old signed-path header risk.)
- HACS category change (plugin → integration) is breaking for existing card
  installs, not just a rename — document the upgrade path; note re-add behaviour.
- *(Milestone 2)* WillyWeather regional-radar coverage + rate/usage when panning
  fast — debounce + cache; watch cache-key growth across providers.

## Conventions

- Branch → PR for every change (never push to `main`).
- Version bumped only via the release workflow (not in feature PRs).
- No AI attribution in commit messages or PR descriptions.
