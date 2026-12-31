"""Theme selection is a supported validated setting, not an executable file path."""

from __future__ import annotations

import json
import runpy
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
PARSE_ENV = runpy.run_path(str(ROOT / "kiosk" / "ha-kiosk-setup"))["parse_env"]


@pytest.mark.parametrize("profile", ["stock", "harborline", "my_theme-2"])
@pytest.mark.parametrize("mode", ["auto", "dark", "light"])
def test_theme_settings_accepted(profile: str, mode: str) -> None:
    values, errors = PARSE_ENV(f"KIOSK_THEME={profile}\nKIOSK_THEME_MODE={mode}\n")
    assert not errors
    assert values == {"KIOSK_THEME": profile, "KIOSK_THEME_MODE": mode}


@pytest.mark.parametrize(
    "setting",
    [
        "KIOSK_THEME=../credential",
        "KIOSK_THEME=https://example.com",
        "KIOSK_THEME=invalid profile",
        "KIOSK_THEME_MODE=invalid",
        "KIOSK_THEME_AUTO_SOURCE=unknown",
        "KIOSK_THEME_DAY_START=24:00",
        "KIOSK_THEME_NIGHT_START=19:60",
        "KIOSK_THEME_DAY_START=19:00",
        "KIOSK_THEME_NIGHT_START=07:00",
    ],
)
def test_invalid_theme_settings_rejected(setting: str) -> None:
    _, errors = PARSE_ENV(setting)
    assert errors


def test_absent_theme_is_not_written_to_config() -> None:
    values, errors = PARSE_ENV("KIOSK_MODE=native\n")
    assert not errors
    assert values == {"KIOSK_MODE": "native"}


@pytest.mark.parametrize("source", ["auto", "sun", "clock"])
def test_valid_automatic_sources(source: str) -> None:
    values, errors = PARSE_ENV(
        f"KIOSK_THEME_AUTO_SOURCE={source}\nKIOSK_THEME_DAY_START=06:30\n"
        "KIOSK_THEME_NIGHT_START=20:15\n"
    )
    assert not errors
    assert values["KIOSK_THEME_AUTO_SOURCE"] == source


@pytest.mark.parametrize(
    ("key", "domain"),
    [
        ("SCREENSAVER_NWS_ENTITY", "sensor"),
        ("SCREENSAVER_LIGHTNING_TIME", "sensor"),
        ("SCREENSAVER_LIGHTNING_DISTANCE", "sensor"),
        ("SCREENSAVER_STATION_ONLINE", "binary_sensor"),
        ("SCREENSAVER_LIGHTNING_ACTIVE", "binary_sensor"),
    ],
)
def test_optional_alert_entity_setting_validation(key: str, domain: str) -> None:
    for value in (f"{domain}.example_42", ""):
        settings, errors = PARSE_ENV(f'{key}="{value}"\n')
        assert not errors
        assert settings[key] == value
    other_domain = "sensor" if domain == "binary_sensor" else "binary_sensor"
    for value in (f"{other_domain}.test", "https://example.test", "sensor.Foo", "sensor.x y"):
        _, errors = PARSE_ENV(f"{key}={value}\n")
        assert errors


def test_web_palette_refresh_preserves_panel_tuning(tmp_path: Path) -> None:
    updater = runpy.run_path(str(ROOT / "scripts" / "update-harborline-profile.py"))
    source = tmp_path / "theme.yaml"
    target = tmp_path / "profile.json"
    original = json.loads(
        (ROOT / "native" / "themes" / "harborline" / "profile.json").read_text(encoding="utf-8")
    )
    target.write_text(json.dumps(original), encoding="utf-8")
    common = [f'  {key}: "#234567"' for key in updater["GLOBAL"].values()]
    geometry = [f'  harborline-radius-{role}: "20px"' for role in ("card", "hero", "control")]
    roles = {**updater["ROLES"], **updater["OPTIONAL_ROLES"]}
    values = [f'      {key}: "#123456"' for key in sorted(set(roles.values()))]
    source.write_text(
        "\n".join([*common, *geometry, "    light:", *values, "    dark:", *values]) + "\n",
        encoding="utf-8",
    )
    updater["update"](source, target)
    result = json.loads(target.read_text(encoding="utf-8"))
    for mode in ("light", "dark"):
        for role in updater["PANEL_TUNED"][mode]:
            assert result["palette"][mode][role] == original["palette"][mode][role]
        for role in roles:
            if role not in updater["PANEL_TUNED"][mode]:
                assert result["palette"][mode][role] == "#123456"
    assert result["palette"]["light"]["border"] == original["palette"]["light"]["border"]
    assert result["palette"]["dark"]["blue"] == original["palette"]["dark"]["blue"]
    assert result["palette"]["dark"]["heroText"] == original["palette"]["dark"]["heroText"]
    assert result["palette"]["dark"]["hero"] == "#234567"
    assert result["geometry"]["cardRadius"] == 20
    assert result["weatherArt"] == original["weatherArt"]
