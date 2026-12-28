# Native kiosk theme profiles (v1 schema)

Native QML does not inherit Home Assistant CSS or dashboard themes. The built-in stock profile remains the **exact default** for every panel. New optional data-only profiles map color, typography, geometry, and weather artwork to native semantic roles; the native HA and local hardware service interfaces are unchanged.

## Select

Through the normal kiosk settings editor or setup configuration, set:
```
KIOSK_THEME=harborline
KIOSK_THEME_MODE=dark
```
Use `light` for the light palette, and `stock` to return to the original appearance. The setting is per-panel and applied with the normal UI restart (the linked display, bridge and slider services follow that restart). It does not alter Home Assistant's selected theme or affect web mode. `WEATHER_FX=off|sky|full` still governs artwork and motion: off hides native art, sky remains still, full animates. Unknown profiles, malformed JSON, unsafe asset paths, or unsupported schema versions fall back to stock. An invalid mode falls back to the selected profile's default (the setup tool rejects invalid configured values).

## Create another profile

Copy `native/themes/harborline/profile.json` as a starting point. The engine also reads local root-administered profiles at `/var/lib/ha-kiosk/themes/<id>/profile.json` when a bundled profile with that ID is absent. Custom packs live outside the native release directory so normal kiosk upgrades do not remove them. Choose a safe lower-case identifier (letters/digits/underscore/hyphen, 1–32 characters, starts with a letter). Use a distinct ID; bundled stock/Harborline take priority. The schema version is 1 and style is semantic. Both mode palettes must specify all semantic roles from the example as #RRGGBB. The palette's paired foreground/background roles should be readable in both modes. Geometry is bounded, in logical units; body/display fonts can be bundled local TTF or OTF files under the profile, or empty strings with safe installed-font fallback names. Asset paths are restricted to a local relative path: no URLs, absolute paths or traversal. Fonts/art and profile must be trusted, local files administered by the panel owner. Nothing is downloaded at runtime or evaluated as executable theme code.

The weather-art descriptor can choose `stock` (original Sky graphics), or `line` with a local directory containing mode-prefixed transparent sprites matching the Harborline mark names. The optional native Qt line-art component animates only visible, needed layers, with bounded source sizes, and keeps static HA weather text independent of art. Missing line assets restore the native glyph fallback. A data-only theme cannot execute service calls or modify controls.

Bundled Harborline palette and line art derive from the corresponding MIT-licensed Harborline theme and Cards repositories. Fonts retain OFL notices; the display font is a static Regular instance for compatibility with Qt 5.15. Artwork uses pre-rendered transparent bitmaps, avoiding an added SVG renderer/effects module. The native detailed weather overlay preserves its touch interactions, and uses the selected palette.

Validation: run `node tests/test_native_theme_profiles.js` and existing kiosk/library tests. Desktop Qt5/Qt6 simulation can validate appearance and interaction, but real embedded GPU, slider, microphone, and camera performance must be checked on a panel before release. No automatic deployment is implied.

Maintain the bundled palette from the theme repository without guessing duplicated values:
`python scripts/update-harborline-profile.py /path/to/lovelace-harborline-theme/themes/harborline.yaml`.
The optional maintainer tool validates the expected mode and radius definitions through exact key lookup; inspect the resulting diff, run the profile validation, and repeat native visual verification. It does not download assets or execute in CI/device runtime.
