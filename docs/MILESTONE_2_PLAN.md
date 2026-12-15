# WillyWeather Radar — Milestone 2 Plan (regional radar)

Add higher-resolution **regional** radar when the map is zoomed in, falling
back to the **national** image when zoomed out. Milestone 1 shipped
national-only (see `MIGRATION_PLAN.md`); this is the net-new follow-up.

Status: **not started.** This document is the design to build from.

## What the WillyWeather API actually gives us

Probed live on 2026-12-16 (`maps.json`, `mapTypes: [{code: ...}]`). The result
shapes the whole design, so it is recorded here:

- **`regional-radar` returns exactly ONE provider — the single nearest radar
  station** to the requested `lat`/`lng` (e.g. Sydney → "Terrey Hills", a
  far-west-NSW point → "Brewarrina"). The API does the nearest-station pick for
  us.
- That provider has **one fixed range**: `radius` ≈ `zoom` ≈ `256000`
  (metres, i.e. ~256 km). There are **no per-station range levels** in the
  response.
- Provider fields seen: `id, name, lat, lng, bounds, typeId, zoom, radius,
  interval, overlayPath, overlays, classification, mapLegend, status,
  nextIssueDateTime`.
- `national` (`code: "radar"`) returns one provider "National", bounds
  ~`{minLat: -45, minLng: 110, maxLat: -8, maxLng: 155}`, `radius: 0`.
- Both carry `overlays: [{dateTime, name}, ...]` and `bounds` exactly as the
  national path already consumes, and a `mapLegend` URL.

**Consequence:** WillyWeather cannot feed a BoM-card-style multi-range pyramid
(the BoM card only does that because its add-on enumerates ranges itself into a
manifest). The WillyWeather "pyramid" is therefore just **two levels** —
national ⇄ one regional product — switched by zoom. This rules out multi-range
and multi-station compositing as data we can get; see "Out of scope" below.

## Design: a request-driven national⇄regional switch (M2a)

Unlike the BoM card (static manifest walked client-side), this integration
queries `maps.json` live per request. So the switch is **driven by requests**:
the card sends its viewport centre + zoom, the server maps that to a map type,
queries WillyWeather, and returns frames + `X-Radar-Bounds-*` headers exactly as
today. Pan/zoom = new (debounced, cached) requests.

**Regional must be optional.** Every regional view is extra `maps.json` traffic
on top of national, so regional is opt-in (default off). With it off, the card
behaves exactly as Milestone 1 with zero extra API calls.

### Zoom → map type

- The card already sends `zoom` to both endpoints; the server currently ignores
  it and hardcodes national (`radar_view.py`, `MAP_TYPE_NATIONAL`).
- Pick regional when: regional is enabled **and** the Leaflet zoom is at/above a
  threshold (a single ~256 km station can meaningfully cover the view).
  - Start with a simple configurable zoom threshold (e.g. `regional_min_zoom`,
    default ~8). Tune against real use.
  - The old synthetic formula `radius_km = 5000 / 2^(zoom - 5)` (from the retired
    add-on's `server.py`, and the removed card `_getMapType`) is an available
    reference if a span-based threshold is preferred over a fixed zoom level.
- Below the threshold, or when regional is disabled, use national.

### Provider selection

- For regional, query `get_map_providers(lat, lng, "regional-radar")` and use
  `providers[0]` — the API already returns the nearest station. No client-side
  nearest-pick needed.
- **Rural fallback:** if regional returns no provider (a gap between stations),
  fall back to national for that request so the card never goes blank.
- `timestamps` and `frame` must resolve the **same** map type for a given
  lat/lng/zoom, or the frame times won't match the frames.

### Caching & rate limits

- The disk frame cache keys on the overlay `name` (+ processing params). Regional
  overlay names are per-station and distinct (e.g. `71-...png`, `93-...png`), so
  national and regional frames coexist in the cache without collision — no cache
  key change needed.
- `maps.json` metadata is currently fetched on every request. Panning fast at
  regional zoom would hammer it. Add a short in-memory TTL cache of the
  `maps.json` result keyed by rounded (lat, lng, map_type) — e.g. 30–60 s — so a
  burst of pans reuses one lookup.
- Debounce pan/zoom in the card (~400–500 ms on `moveend`/`zoomend`) before
  firing a reload.

## Card changes

- **Reload on pan/zoom.** Today the card deliberately never reloads on map
  interaction (national is a fixed image). For M2 it must, when regional is
  enabled, reload timestamps+frames on a debounced `moveend`/`zoomend`. Keep the
  national behaviour (no reload) when regional is off or below the threshold.
- Send the live viewport centre + zoom (it already captures `_lockedCenter` /
  `_lockedZoom` in `_loadTimestamps`).
- Still one overlay at a time — no multi-overlay management. The overlay just
  swaps between the national image and whichever regional station is nearest.
- A config toggle for regional on/off and the zoom threshold (card editor +
  YAML). Decide whether the toggle lives on the card (view concern) or the
  integration options (server does the fetching) — likely the card, mirroring the
  existing zoom/frames/base_map split.

## Server changes

- `const.py`: add `MAP_TYPE_REGIONAL = "regional-radar"`.
- `radar_view.py`: a small resolver, `resolve_map_type(zoom, enabled) -> str`,
  used by **both** views; thread `regional` enablement + threshold through from
  options/query. Keep the national path untouched when regional is off.
- `api.get_map_providers` already accepts `map_type` — no client change beyond
  calling it with the regional code.
- Add the short-TTL `maps.json` metadata cache described above.

## Out of scope (possible M2b, data permitting)

- **Multi-station blanketing / per-station range levels** — the API does not
  expose these, so they are not buildable against WillyWeather. Documented so
  nobody re-litigates it.
- **Rainfall-intensity legend** — the response's `mapLegend` URL makes this
  cheap, but it's an independent UI PR, not part of the switch.

## Risks to validate early

- Threshold tuning: the right zoom to flip national→regional is a feel thing;
  expect to iterate. Make it configurable from day one.
- Station boundaries: panning across the edge of a station's ~256 km square swaps
  to the next nearest station (overlay jump). Acceptable, but confirm it isn't
  jarring; zooming out returns to national.
- `maps.json` usage/rate limits when panning at regional zoom — the TTL cache +
  debounce are the mitigations; watch real usage.
- Confirm regional `overlays` cadence/count vs national (`interval`,
  `nextIssueDateTime`) doesn't break the fixed 5-frame animation assumption.

## Build order

1. Server: `MAP_TYPE_REGIONAL`, `resolve_map_type`, wire into both views behind
   an `enabled` flag + threshold; national untouched when off. Tests for the
   resolver and the regional path (mock a regional `maps.json`).
2. Server: short-TTL `maps.json` metadata cache.
3. Card: regional toggle + threshold config; debounced reload on
   `moveend`/`zoomend`; national behaviour preserved when off.
4. Verify in a test HA: national when zoomed out, regional (nearest station)
   when zoomed in, rural fallback to national, and API call volume with regional
   on vs off.
