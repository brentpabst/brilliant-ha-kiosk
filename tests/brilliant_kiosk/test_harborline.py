"""Review-pinned fork bundles are opt-in per panel, not an upstream release source."""

from __future__ import annotations

import hashlib
import re
from dataclasses import replace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from custom_components.brilliant_kiosk.const import CHANNEL_HARBORLINE, DOMAIN
from custom_components.brilliant_kiosk.harborline import (
    HARBORLINE_RELEASES,
    catalog,
    harborline_is_newer,
    harborline_version,
    pinned_harborline,
)
from custom_components.brilliant_kiosk.pinned import PinnedRelease
from homeassistant.const import ATTR_ENTITY_ID, STATE_OFF, STATE_ON
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
from pybrilliantkiosk import ActivationRolledBack, Releases
from pytest_homeassistant_custom_component.common import MockConfigEntry

from .conftest import HEALTH, STABLE, entity_id, make_entry, make_panel, setup_entry

TAG = "v1.7.7-harborline.1"
V178_TAG = "v1.7.8-harborline.1"
PREVIOUS_TAG = "v1.7.8-harborline.2"
ROOM_FIRST_TAG = "v1.7.8-harborline.3"
REGRESSION_FIX_TAG = "v1.7.8-harborline.4"
LATEST_TAG = "v1.7.8-harborline.5"
BUNDLE = b"reviewed test bundle"
PIN = PinnedRelease(hashlib.sha256(BUNDLE).hexdigest(), len(BUNDLE))


def test_catalog_is_canonical_and_independent_of_remote_metadata() -> None:
    for tag, pin in HARBORLINE_RELEASES.items():
        assert harborline_version(tag) is not None
        assert re.fullmatch(r"[0-9a-f]{64}", pin.sha256)
        assert 0 < pin.size < 50 * 1024 * 1024
    assert set(HARBORLINE_RELEASES) == {
        TAG,
        V178_TAG,
        PREVIOUS_TAG,
        ROOM_FIRST_TAG,
        REGRESSION_FIX_TAG,
        LATEST_TAG,
    }
    assert HARBORLINE_RELEASES[TAG] == PinnedRelease(
        "cf9bf3bec5faf92483307f8bf4989d270c5271ddd3166b07834b1269b6336cdc", 1880113
    )
    assert HARBORLINE_RELEASES[V178_TAG] == PinnedRelease(
        "b3f74cfdf485f83b6ad8865be8234887eeacf992e3e0338b0bdcabd58238bc6c", 1894211
    )
    assert HARBORLINE_RELEASES[PREVIOUS_TAG] == PinnedRelease(
        "afde2ef58fadf19552b01273ca9c1a659d32a5229e79cbf0449a4cd0d2eb6c07", 1899519
    )
    assert HARBORLINE_RELEASES[ROOM_FIRST_TAG] == PinnedRelease(
        "1a6cae85bc4cdd26105fd33786745de2e73de04a4d424583750628e32dd09e15", 1938279
    )
    assert HARBORLINE_RELEASES[REGRESSION_FIX_TAG] == PinnedRelease(
        "42aca506a22affb333d331738071d1a6937c92bfd177f716990c37ac4f9ee893", 1953731
    )
    assert HARBORLINE_RELEASES[LATEST_TAG] == PinnedRelease(
        "824b3b8578808ac2fa24f84f75d6d23cf90293d61bd515a14509887ad8a50ef0", 1956768
    )
    for release in catalog():
        assert pinned_harborline(release) == HARBORLINE_RELEASES[release.tag]
        assert release.sha256_url is None
        assert (
            pinned_harborline(replace(release, bundle_url="https://example.invalid/other")) is None
        )
        assert pinned_harborline(replace(release, tag="unknown")) is None


@pytest.mark.parametrize(
    ("candidate", "installed", "expected"),
    [
        (TAG, "v1.7.7", True),
        (TAG, "v1.7.8", False),
        (LATEST_TAG, TAG, True),
        (LATEST_TAG, PREVIOUS_TAG, True),
        (LATEST_TAG, ROOM_FIRST_TAG, True),
        (LATEST_TAG, REGRESSION_FIX_TAG, True),
        (REGRESSION_FIX_TAG, LATEST_TAG, False),
        (ROOM_FIRST_TAG, LATEST_TAG, False),
        (PREVIOUS_TAG, LATEST_TAG, False),
        (LATEST_TAG, "v1.7.8", True),
        (LATEST_TAG, "v1.7.9", False),
        (TAG, LATEST_TAG, False),
        (TAG, "v1.7.7-nightly.20261228.gabcdef", False),
        (TAG, None, False),
        (TAG, "weird", False),
        (TAG, TAG, False),
        ("v1.7.7-harborline.10", TAG, True),
        (TAG, "v1.7.7-harborline.2", False),
        (None, TAG, False),
        ("v1.7.7-harborline.0", TAG, False),
    ],
)
def test_fork_order_does_not_automatically_downgrade(candidate, installed, expected) -> None:
    assert harborline_is_newer(candidate, installed) is expected


def _id(hass, entry, platform, key):
    return er.async_get(hass).async_get_entity_id(platform, DOMAIN, f"{entry.unique_id}_{key}")


async def _service(hass, entry, service, **kwargs):
    return await hass.services.async_call(
        DOMAIN, service, {"config_entry_id": entry.entry_id, **kwargs}, blocking=True
    )


async def test_default_and_fork_panel_are_isolated(
    hass: HomeAssistant, panel: MagicMock, releases: MagicMock
) -> None:
    first = make_entry()
    await setup_entry(hass, first)
    second_panel = make_panel()
    second_panel.device_id.return_value = "fedcba9876543210"
    panel.coordinator_panel_cls.return_value = second_panel
    second = MockConfigEntry(
        domain=DOMAIN,
        title="Second",
        unique_id="brilliant_fedcba987654",
        version=2,
        data={**first.data, "host": "192.168.1.51", "node": "brilliant_fedcba987654"},
        options=dict(first.options),
    )
    await setup_entry(hass, second)
    update1 = _id(hass, first, "update", "kiosk")
    update2 = _id(hass, second, "update", "kiosk")
    select2 = _id(hass, second, "select", "channel")
    assert first.options["channel"] == second.options["channel"] == "stable"
    assert hass.states.get(update1).attributes["latest_version"] == STABLE.tag
    await hass.services.async_call(
        "select",
        "select_option",
        {ATTR_ENTITY_ID: select2, "option": CHANNEL_HARBORLINE},
        blocking=True,
    )
    await hass.async_block_till_done()
    fork = hass.states.get(update2)
    assert fork.state == STATE_ON
    assert fork.attributes["latest_version"] == LATEST_TAG
    assert fork.attributes["release_url"].endswith("/tag/" + LATEST_TAG)
    assert hass.states.get(update1).attributes["latest_version"] == STABLE.tag
    assert first.options["channel"] == "stable"
    pinned = HARBORLINE_RELEASES[LATEST_TAG]
    await hass.services.async_call("update", "install", {ATTR_ENTITY_ID: update2}, blocking=True)
    release = next(item for item in catalog() if item.tag == LATEST_TAG)
    releases.download.assert_awaited_once_with(release, sha256=pinned.sha256, size=pinned.size)
    second_panel.install.assert_awaited_once_with(b"bundle", pinned.sha256, size=pinned.size)
    second_panel.close.assert_awaited()
    panel.install.assert_not_awaited()
    # Reverting the selection does not install anything; the normal upstream offer returns.
    await hass.services.async_call(
        "select", "select_option", {ATTR_ENTITY_ID: select2, "option": "stable"}, blocking=True
    )
    await hass.async_block_till_done()
    assert hass.states.get(update2).attributes["latest_version"] == STABLE.tag
    second_panel.install.assert_awaited_once()


async def test_fork_install_refuses_unknown_or_unselected_targets(
    hass: HomeAssistant, panel: MagicMock, releases: MagicMock
) -> None:
    entry = make_entry()
    await setup_entry(hass, entry)
    with pytest.raises(HomeAssistantError) as err:
        await _service(hass, entry, "install_version", tag=TAG)
    assert err.value.translation_key == "release_not_found"
    with pytest.raises(HomeAssistantError) as err:
        await entry.runtime_data.async_install(catalog()[0])
    assert err.value.translation_key == "harborline_not_allowed"
    hass.config_entries.async_update_entry(
        entry, options={**entry.options, "channel": "harborline"}
    )
    with pytest.raises(HomeAssistantError) as err:
        await _service(hass, entry, "install_version", tag="v1.7.7-harborline.2")
    assert err.value.translation_key == "release_not_found"
    for target in (STABLE, replace(catalog()[0], bundle_url="https://example.invalid/untrusted")):
        with pytest.raises(HomeAssistantError) as err:
            await entry.runtime_data.async_install(target)
        assert err.value.translation_key == "harborline_not_pinned"
    releases.download.assert_not_awaited()
    panel.install.assert_not_awaited()


@pytest.mark.parametrize("bad", [BUNDLE + b"!", b"x" * len(BUNDLE)])
async def test_actual_downloader_rejects_mismatched_size_and_digest_before_ssh(
    hass: HomeAssistant, panel: MagicMock, releases: MagicMock, bad: bytes
) -> None:
    entry = make_entry(channel="harborline")
    await setup_entry(hass, entry)
    client = Releases(MagicMock())
    # Real library verification with only the HTTP body substituted.
    client._read_capped = AsyncMock(return_value=bad)
    releases.download.side_effect = client.download
    with patch.dict(HARBORLINE_RELEASES, {TAG: PIN}), pytest.raises(HomeAssistantError) as err:
        await _service(hass, entry, "install_version", tag=TAG)
    assert err.value.translation_key == "checksum_mismatch"
    panel.install.assert_not_awaited()


async def test_opt_out_during_download_refuses_ssh(
    hass: HomeAssistant, panel: MagicMock, releases: MagicMock
) -> None:
    entry = make_entry(channel="harborline")
    await setup_entry(hass, entry)

    async def opt_out(*args, **kwargs):
        hass.config_entries.async_update_entry(
            entry, options={**entry.options, "channel": "stable"}
        )
        return BUNDLE, PIN.sha256

    releases.download.side_effect = opt_out
    with pytest.raises(HomeAssistantError) as err:
        await _service(hass, entry, "install_version", tag=TAG)
    assert err.value.translation_key == "harborline_not_allowed"
    panel.install.assert_not_awaited()


async def test_failed_activation_reports_existing_rollback(
    hass: HomeAssistant, panel: MagicMock, releases: MagicMock
) -> None:
    entry = make_entry(channel="harborline")
    await setup_entry(hass, entry)
    panel.install.side_effect = ActivationRolledBack("activation failed; restored previous")
    with pytest.raises(HomeAssistantError) as err:
        await _service(hass, entry, "install_version", tag=TAG)
    assert err.value.translation_key == "activation_rolled_back"
    panel.set_env.assert_not_awaited()
    panel.setup_command.assert_not_awaited()  # the installer, not this integration, rolls back


async def test_already_installed_fork_is_not_offered_again(
    hass: HomeAssistant, panel: MagicMock, releases: MagicMock
) -> None:
    panel.health.return_value = replace(HEALTH, version=LATEST_TAG)
    await setup_entry(hass, make_entry(channel="harborline"))
    state = hass.states.get(entity_id(hass, "update", "kiosk"))
    assert state.state == STATE_OFF
    assert state.attributes["latest_version"] == LATEST_TAG


async def test_earlier_reviewed_fork_is_offered_new_release(
    hass: HomeAssistant, panel: MagicMock, releases: MagicMock
) -> None:
    panel.health.return_value = replace(HEALTH, version=TAG)
    await setup_entry(hass, make_entry(channel="harborline"))
    state = hass.states.get(entity_id(hass, "update", "kiosk"))
    assert state.state == STATE_ON
    assert state.attributes["latest_version"] == LATEST_TAG


async def test_theme_settings_are_validated_by_panel_without_secrets(
    hass: HomeAssistant, panel: MagicMock, releases: MagicMock
) -> None:
    entry = make_entry(channel="harborline")
    await setup_entry(hass, entry)
    panel.get_settings.return_value = {
        "KIOSK_THEME_DAY_START": "07:00",
        "KIOSK_THEME_NIGHT_START": "19:00",
        "MQTT_PASSWORD": "********",
    }
    values = {"KIOSK_THEME": "harborline", "KIOSK_THEME_MODE": "auto"}
    await _service(hass, entry, "set_env", values=values, restart=True)
    text = panel.check_env.await_args.args[0]
    assert 'KIOSK_THEME_MODE="auto"' in text
    assert 'KIOSK_THEME_DAY_START="07:00"' in text
    assert "MQTT_PASSWORD" not in text
    panel.set_env.assert_awaited_with(values, [], restart=True)
    panel.set_env.reset_mock()
    panel.check_env.return_value = ("KIOSK_THEME_MODE must be auto, dark or light",)
    with pytest.raises(HomeAssistantError) as err:
        await _service(hass, entry, "set_env", values={"KIOSK_THEME_MODE": "bad"})
    assert err.value.translation_key == "settings_rejected"
    panel.set_env.assert_not_awaited()
    panel.check_env.reset_mock()
    panel.get_settings.return_value = {"KIOSK_THEME": "harborline"}
    await _service(hass, entry, "set_env", delete=["KIOSK_THEME"])
    panel.check_env.assert_not_awaited()
    panel.set_env.assert_awaited_with({}, ["KIOSK_THEME"], restart=False)


async def test_alert_settings_are_validated_by_panel_without_secrets(
    hass: HomeAssistant, panel: MagicMock, releases: MagicMock
) -> None:
    entry = make_entry(channel="harborline")
    await setup_entry(hass, entry)
    panel.get_settings.return_value = {
        "SCREENSAVER_STATION_ONLINE": "binary_sensor.station_online",
        "MQTT_PASSWORD": "********",
    }
    values = {"SCREENSAVER_NWS_ENTITY": "sensor.alerts"}
    await _service(hass, entry, "set_env", values=values, restart=True)
    text = panel.check_env.await_args.args[0]
    assert 'SCREENSAVER_NWS_ENTITY="sensor.alerts"' in text
    assert 'SCREENSAVER_STATION_ONLINE="binary_sensor.station_online"' in text
    assert "MQTT_PASSWORD" not in text
    panel.set_env.assert_awaited_with(values, [], restart=True)
    panel.set_env.reset_mock()
    panel.check_env.return_value = ("SCREENSAVER_NWS_ENTITY must be a sensor entity ID or empty",)
    with pytest.raises(HomeAssistantError) as err:
        await _service(hass, entry, "set_env", values={"SCREENSAVER_NWS_ENTITY": "bad"})
    assert err.value.translation_key == "settings_rejected"
    panel.set_env.assert_not_awaited()


async def test_room_ui_settings_are_validated_by_panel_without_secrets(
    hass: HomeAssistant, panel: MagicMock, releases: MagicMock
) -> None:
    entry = make_entry(channel="harborline")
    await setup_entry(hass, entry)
    panel.get_settings.return_value = {
        "ROOM_AREA": "den",
        "ROOM_FLOOR_CLIMATE": "upper=climate.main",
        "MQTT_PASSWORD": "********",
    }
    values = {"ROOM_UI": "1", "ROOM_EXTRA_ENTITIES": "light.entry"}
    await _service(hass, entry, "set_env", values=values, restart=True)
    text = panel.check_env.await_args.args[0]
    assert 'ROOM_UI="1"' in text
    assert 'ROOM_EXTRA_ENTITIES="light.entry"' in text
    assert 'ROOM_AREA="den"' in text
    assert 'ROOM_FLOOR_CLIMATE="upper=climate.main"' in text
    assert "MQTT_PASSWORD" not in text
    panel.set_env.assert_awaited_with(values, [], restart=True)
    panel.set_env.reset_mock()
    panel.check_env.return_value = (
        "ROOM_EXTRA_ENTITIES must be a comma-separated list of supported entity IDs",
    )
    with pytest.raises(HomeAssistantError) as err:
        await _service(hass, entry, "set_env", values={"ROOM_EXTRA_ENTITIES": "lock.entry"})
    assert err.value.translation_key == "settings_rejected"
    panel.set_env.assert_not_awaited()


async def test_room_exclusions_are_validated_when_changed_or_removed(
    hass: HomeAssistant, panel: MagicMock, releases: MagicMock
) -> None:
    """A panel-scoped exclusion uses the normal validated, secret-free settings action."""
    entry = make_entry(channel="harborline")
    await setup_entry(hass, entry)
    panel.get_settings.return_value = {
        "ROOM_UI": "1",
        "ROOM_EXTRA_ENTITIES": "light.entry",
        "MQTT_PASSWORD": "********",
    }
    values = {"ROOM_EXCLUDE_ENTITIES": "light.entry,fan.ceiling"}
    await _service(hass, entry, "set_env", values=values, restart=True)
    effective = panel.check_env.await_args.args[0]
    assert 'ROOM_EXCLUDE_ENTITIES="light.entry,fan.ceiling"' in effective
    assert 'ROOM_EXTRA_ENTITIES="light.entry"' in effective
    assert "MQTT_PASSWORD" not in effective
    panel.set_env.assert_awaited_with(values, [], restart=True)

    panel.set_env.reset_mock()
    panel.check_env.return_value = (
        "ROOM_EXCLUDE_ENTITIES must be a comma-separated list of supported entity IDs",
    )
    with pytest.raises(HomeAssistantError) as err:
        await _service(hass, entry, "set_env", values={"ROOM_EXCLUDE_ENTITIES": "lock.entry"})
    assert err.value.translation_key == "settings_rejected"
    panel.set_env.assert_not_awaited()

    panel.check_env.return_value = ()
    panel.get_settings.return_value.update(values)
    await _service(hass, entry, "set_env", delete=["ROOM_EXCLUDE_ENTITIES"])
    assert "ROOM_EXCLUDE_ENTITIES" not in panel.check_env.await_args.args[0]
    panel.set_env.assert_awaited_with({}, ["ROOM_EXCLUDE_ENTITIES"], restart=False)
