#!/usr/bin/env python3
"""Refresh the bundled palette from a local Harborline theme checkout; no network."""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

ROLES = {
    "bg": "harborline-canvas",
    "card": "harborline-surface",
    "cardPressed": "harborline-tint",
    "border": "harborline-line",
    "track": "harborline-raised",
    "text": "harborline-ink",
    "textDim": "harborline-muted",
    "textFaint": "harborline-disabled",
    "amber": "harborline-warning",
    "amberSoft": "ha-color-fill-warning-quiet-resting",
    "onTint": "harborline-tint",
    "blue": "harborline-accent",
    "blueSoft": "harborline-tint",
    "info": "harborline-info",
    "orange": "harborline-caution",
    "green": "harborline-good",
    "red": "harborline-error",
    "onAccent": "harborline-on-accent",
    "heroLine": "harborline-hero-line",
    "nativeWarning": "harborline-native-warning",
    "nav": "harborline-surface",
    "navSelected": "harborline-accent",
    "captureOnRecord": "harborline-on-accent",
}
OPTIONAL_ROLES = {
    "redSoft": "ha-color-fill-danger-quiet-resting",
    "greenSoft": "ha-color-fill-success-quiet-resting",
    "orangeSoft": "harborline-caution-bg",
}
GLOBAL = {
    "hero": "harborline-hero-background",
    "heroText": "harborline-hero-text",
    "heroMuted": "harborline-hero-muted",
}


# Brilliant's LCD is not a calibrated desktop display. Preserve these deliberately
# tuned native roles from the bundled profile when refreshing upstream web colors.
# The profile JSON remains the single source of truth for the panel-specific values.
PANEL_TUNED = {
    "light": {
        "bg", "cardPressed", "border", "track", "textDim", "textFaint",
        "amber", "amberSoft", "onTint", "blue", "blueSoft", "info", "orange",
        "green", "red", "nav", "navSelected", "redSoft", "greenSoft", "orangeSoft",
    },
    "dark": {
        "cardPressed", "text", "textDim", "textFaint", "amber", "amberSoft",
        "onTint", "blue", "blueSoft", "info", "orange", "green", "red",
        "navSelected", "heroText", "heroMuted", "weatherIcon", "redSoft",
        "greenSoft", "orangeSoft",
    },
}


def update(source: Path, target: Path) -> None:
    text = source.read_text(encoding="utf-8")
    profile = json.loads(target.read_text(encoding="utf-8"))
    common = dict(re.findall(r'^  ([\w-]+): "(#[0-9a-fA-F]{6})"$', text, re.M))
    geometry = dict(re.findall(r'^  harborline-radius-(card|hero|control): "(\d+)px"$', text, re.M))
    for role in ("card", "hero", "control"):
        profile["geometry"][role + "Radius"] = int(geometry[role])
    for mode in ("light", "dark"):
        block = text.split("    " + mode + ":\n", 1)[1].split("\n    dark:", 1)[0]
        colors = dict(re.findall(r'^      ([\w-]+): "(#[0-9a-fA-F]{6})"$', block, re.M))
        palette = profile["palette"][mode]
        for role, key in ROLES.items():
            value = colors[key]
            if role not in PANEL_TUNED[mode]:
                palette[role] = value
        for role, key in OPTIONAL_ROLES.items():
            if key in colors and role not in PANEL_TUNED[mode]:
                palette[role] = colors[key]
        for role, key in GLOBAL.items():
            value = common[key]
            if role not in PANEL_TUNED[mode]:
                palette[role] = value
        if "weatherIcon" not in PANEL_TUNED[mode]:
            palette["weatherIcon"] = "#F5C77A"  # warm icon on the branded navy hero
    target.write_text(json.dumps(profile, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("theme_yaml", type=Path)
    parser.add_argument(
        "--target",
        type=Path,
        default=Path(__file__).resolve().parent.parent / "native/themes/harborline/profile.json",
    )
    args = parser.parse_args()
    update(args.theme_yaml, args.target)
