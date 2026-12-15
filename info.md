Australian weather radar integration with a bundled Lovelace card.

**Features:**
- Proxies the WillyWeather API from inside Home Assistant (API key stays server-side)
- Works locally, over HTTPS, and via Nabu Casa remote
- Auto-registers the card — no manual Lovelace resource step
- Auto-centers on your home location and animates recent radar frames

After install, add the integration from **Settings → Devices & Services** and enter your WillyWeather API key, then add `type: custom:willyweather-radar-card` to a dashboard.
