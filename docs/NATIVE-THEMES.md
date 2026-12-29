# Native appearance themes

The original Brilliant native client, Home Assistant integration, Lovelace layout parser,
control tiles, service calls, voice, intercom, and dashboard configuration remain the
source of truth. No alternate UI, room discovery, integration or HA helpers are required.

Set the following on the panel with the existing `ha-kiosk-setup` configuration tool:

- `KIOSK_THEME=harborline` selects the optional Harborline palette and bundled fonts.
- `KIOSK_THEME_MODE=light|dark|auto` chooses appearance. Default is auto for Harborline.
- Auto uses a valid configured HA `LIGHT_SENSOR`, then sun elevation, then the local clock.
  `KIOSK_THEME_AUTO_SOURCE=sun|clock` restricts selection to a preferred fallback.
- `KIOSK_THEME_DAY_START=07:00` and `KIOSK_THEME_NIGHT_START=19:00` set clock fallback.
- `KIOSK_THEME=stock` (default) leaves the original appearance in place.

Use the existing `LAYOUT_DASHBOARD` setting and dashboard-defined views and entities.
The original weather effects, night/day flow, local controls, and photo screensaver are
retained. A custom theme changes colors, fonts, and dimensions, not service behavior.

The profile is validated data, with local bundled fonts (OFL licenses included). Invalid
or missing profiles fall back to stock. No extra integration or network endpoint is needed.

Tests: `node tests/test_native_theme_profiles.js`; `node tests/test_native_theme_auto.js`.
