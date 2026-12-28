"""WEATHER_FX defaults to the cheap ``sky`` mode; ``full`` (about one CPU core) is opt-in."""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_shared_weather_effects_falls_back_to_sky_without_a_setting() -> None:
    src = (ROOT / "native" / "WeatherEffects.js").read_text(encoding="utf-8")
    fallback = re.search(r'return m \? m\[1\]\.toLowerCase\(\) : "(\w+)";', src)
    assert fallback, "fallback of shared mode not found"
    assert fallback.group(1) == "sky"
    assert "(off|sky|full)" in src, "full must stay selectable"


def test_no_qml_file_picks_its_own_default() -> None:
    for qml in (ROOT / "native").glob("*.qml"):
        code = re.sub(r"//.*", "", qml.read_text(encoding="utf-8"))
        assert "WEATHER_FX" not in code, qml.name
    for name in ("Sky.qml", "Screensaver.qml"):
        code = (ROOT / "native" / name).read_text(encoding="utf-8")
        assert 'import "WeatherEffects.js" as WeatherEffects' in code
        assert "WeatherEffects.mode(" in code


def test_the_example_file_sets_sky() -> None:
    text = (ROOT / "config" / "kiosk.env.example").read_text(encoding="utf-8")
    assert re.search(r"^WEATHER_FX=sky\s*$", text, re.MULTILINE)
    assert "Default sky" in text
