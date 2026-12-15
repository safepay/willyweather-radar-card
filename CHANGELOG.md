# Changelog

All notable changes to this project are documented here. The format is based on
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project
adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [2.0.0] - Unreleased

### Added

- **Playback controls.** A control bar below the map with a play/pause button
  and a draggable timeline scrubber replaces the old non-interactive progress
  dots. The animation still autoplays; pausing or scrubbing is now possible, and
  a manual pause is kept even as the card scrolls off screen or the tab is
  hidden.
- The card now shows an in-card message when something goes wrong instead of a
  silent blank map: a distinct message when the integration is not set up, when
  WillyWeather is unavailable or the API key is rejected, when the map library
  cannot load, and a "no radar data" message when a location has no coverage.

### Changed

- **Rearchitected from an add-on + standalone card into a single HACS custom
  integration with a bundled card.** The integration proxies the WillyWeather
  API from inside Home Assistant, so the API key stays server-side and the card
  works locally, over HTTPS, and via Nabu Casa remote.
- The card now fetches radar through authenticated Home Assistant endpoints
  (`/api/willyweather_radar/timestamps` and `/frame`) instead of a hardcoded
  `http://homeassistant.local:8099`.
- The card is auto-registered by the integration; no manual Lovelace resource
  step is required. Its URL is version-stamped so a release never serves a
  stale cached card (HACS does not cache-bust integration-served frontends).
- Base map now defaults to Esri (keyless, embed-friendly) instead of
  OpenStreetMap, whose tile servers block embedded use. A `base_map` card option
  selects Esri street/topo/gray/satellite or `osm`.
- Home marker restyled to match the BOM radar card (teardrop pin).
- **Settings split clarified.** The integration now collects only the API key
  and server-side image/cache settings; the card holds the view settings (zoom,
  frames, base map, location). The duplicated/unused `frames` and default
  latitude/longitude were removed from the integration.

### Removed

- The hardcoded add-on host/port.

### Fixed

- Radar timestamps now display in the viewer's own timezone instead of always
  showing Melbourne time, which was wrong for users elsewhere in Australia.
- The card registers idempotently, so the version-stamped URL re-evaluating the
  module in one frontend session no longer throws "already defined".
- Leaflet is loaded through a single shared promise, so multiple cards on a page
  no longer inject duplicate `<script>` tags.
- Removed verbose `console.log` debug output and dead code from the card.

### Migration

- The HACS category changed from a Frontend card to an Integration, so existing
  installs do not migrate automatically. See the upgrade steps in the README.

## [1.2.1]

- Final release of the standalone card (national radar via the separate add-on).
