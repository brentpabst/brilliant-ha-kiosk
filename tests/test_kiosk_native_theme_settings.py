"""Theme selection is a supported validated setting, not an executable file path."""

from __future__ import annotations

import runpy
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
PARSE_ENV = runpy.run_path(str(ROOT / "kiosk" / "ha-kiosk-setup"))["parse_env"]


@pytest.mark.parametrize("profile", ["stock", "harborline", "my_theme-2"])
@pytest.mark.parametrize("mode", ["dark", "light"])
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
        "KIOSK_THEME_MODE=auto",
        "KIOSK_THEME_MODE=invalid",
    ],
)
def test_invalid_theme_settings_rejected(setting: str) -> None:
    _, errors = PARSE_ENV(setting)
    assert errors


def test_absent_theme_is_not_written_to_config() -> None:
    values, errors = PARSE_ENV("KIOSK_MODE=native\n")
    assert not errors
    assert values == {"KIOSK_MODE": "native"}
