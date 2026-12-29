"""Theme selection is a supported validated setting, not an executable file path."""

from __future__ import annotations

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
