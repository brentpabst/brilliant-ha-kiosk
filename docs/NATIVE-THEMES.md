# Native kiosk theme profiles (v1 schema)

Native QML does not inherit Home Assistant CSS or dashboard themes. The built-in stock profile remains the **exact default** for every panel. New optional data-only profiles map color, typography, geometry, and weather artwork to native semantic roles; the native HA and local hardware service interfaces are unchanged.

## Select

Through the normal kiosk settings editor or setup configuration, set:
```
KIOSK_THEME=harborline
KIOSK_THEME_MODE=auto
```
Use `auto` (the default for every non-stock profile) for automatic switching, or force `light` or `dark`. Use `KIOSK_THEME=stock` to return to the exact original appearance. The setting is per-panel and applied with the normal UI restart (the linked display, bridge and slider services follow that restart). It does not alter Home Assistant's selected theme or affect web mode. `WEATHER_FX=off|sky|full` still governs artwork and motion: off hides native art, sky remains still, full animates. Unknown profiles, malformed JSON, unsafe asset paths, or unsupported schema versions fall back to stock. An invalid mode falls back to auto (the setup tool rejects invalid configured values).

## Automatic light and dark appearance

The default `KIOSK_THEME_AUTO_SOURCE=auto` uses the existing per-panel `LIGHT_SENSOR` (configured HA illuminance entity, units lx or lux). The Brilliant's faceplate sensor is not a usable lux source; as with smart dimming, use an actual room illuminance sensor in HA if available. No separate HTTP requests or backlight settings are changed. Only the connected HA WebSocket state cache is read. Invalid, unknown, unavailable, disconnected, non-numeric, negative or wrong-unit lux values fall back to HA `sun.sun` elevation; if that is missing/invalid, use the panel clock (the same local time shown by its clock).

Use `KIOSK_THEME_AUTO_SOURCE=sun` to ignore lux and follow solar elevation; `clock` uses only `KIOSK_THEME_DAY_START=07:00` and `KIOSK_THEME_NIGHT_START=19:00`. Adjust both in local HH:MM to your preference. When the selected source is valid, the existing `LUX_DARK` and `LUX_BRIGHT` backlight endpoints establish a logarithmic theme hysteresis band at one-third and two-thirds between them (defaults ~20 lx dark and ~77 lx light); `SUN_DARK_ELEV` and `SUN_BRIGHT_ELEV` are the separate solar transition thresholds. In either deadband, keep the last appearance. Following the initial time estimate and first valid HA data, new appearance candidates must persist for at least 30 seconds; brief spikes or unavailable/recovery events do not flap the theme. The native UI updates live via HA state changes and its existing five-second settings timer. A manually forced mode wins immediately; no theme logic runs in stock mode. Automatic appearance does not change display sleep/wake or smart dimming behavior.

## Create another profile

Copy `native/themes/harborline/profile.json` as a starting point. The engine also reads local root-administered profiles at `/var/lib/ha-kiosk/themes/<id>/profile.json` when a bundled profile with that ID is absent. Custom packs live outside the native release directory so normal kiosk upgrades do not remove them. Choose a safe lower-case identifier (letters/digits/underscore/hyphen, 1–32 characters, starts with a letter). Use a distinct ID; bundled stock/Harborline take priority. The schema version is 1 and style is semantic. Both mode palettes must specify all semantic roles from the example as #RRGGBB. The palette's paired foreground/background roles should be readable in both modes. Geometry is bounded, in logical units; body/display fonts can be bundled local TTF or OTF files under the profile, or empty strings with safe installed-font fallback names. Asset paths are restricted to a local relative path: no URLs, absolute paths or traversal. Fonts/art and profile must be trusted, local files administered by the panel owner. Nothing is downloaded at runtime or evaluated as executable theme code.

The weather-art descriptor can choose `stock` (original Sky graphics), or `line` with a local directory containing mode-prefixed transparent sprites matching the Harborline mark names. The optional native Qt line-art component animates only visible, needed layers, with bounded source sizes, and keeps static HA weather text independent of art. Missing line assets restore the native glyph fallback. A data-only theme cannot execute service calls or modify controls.

Bundled Harborline palette and line art derive from the corresponding MIT-licensed Harborline theme and Cards repositories. The bundled native profile is tuned for the Brilliant LCD: light mode separates cards from the blue-gray canvas with stronger outlines, deeper semantic inks and visible line artwork; dark mode keeps its navy surfaces with quieter text and accents. The native tuning does not alter the web theme, stock profile or user-created themes. The profile tests require at least 4.5:1 contrast for ordinary foreground/background pairs and 3:1 for light-mode outlines; these are digital contrast checks, not measurements of the physical LCD. Fonts retain OFL notices; the display font is a static Regular instance for compatibility with Qt 5.15. Artwork uses pre-rendered transparent bitmaps, avoiding an added SVG renderer/effects module. The native detailed weather overlay preserves its touch interactions, and uses the selected palette.

Validation: run `node tests/test_native_theme_profiles.js` and existing kiosk/library tests. Desktop Qt5/Qt6 simulation can validate appearance and interaction, but real embedded GPU, slider, microphone, and camera performance must be checked on a panel before release. No automatic deployment is implied.

Maintain the bundled palette from the theme repository without guessing duplicated values:
`python scripts/update-harborline-profile.py /path/to/lovelace-harborline-theme/themes/harborline.yaml`.
The optional maintainer tool validates the expected mode and radius definitions through exact key lookup and preserves the panel-specific tuned roles already in the bundled profile. Inspect the resulting diff, run the profile validation, and repeat native visual verification. It does not download assets or execute in CI/device runtime.
