"""Exact Wyoming framing and panel-local lifecycle without audio, HA or hardware."""

from __future__ import annotations

import importlib.util
import io
import json
import sys
import types
from pathlib import Path
from unittest.mock import Mock

import pytest

ROOT = Path(__file__).resolve().parent.parent


def load(filename):
    spec = importlib.util.spec_from_file_location(filename, ROOT / "kiosk" / filename)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class Clock:
    def __init__(self):
        self.now = 100.0

    def monotonic(self):
        return self.now

    def wall(self):
        return self.now + 1_700_000_000


@pytest.fixture
def fixture(tmp_path):
    mod = load("ha-kiosk-assist-timers.py")
    clock = Clock()
    path = tmp_path / "timers.json"
    model = mod.AssistTimers(str(path), monotonic=clock.monotonic, wall=clock.wall)
    conn = object()
    model.connect(conn)

    def rows():
        return json.loads(path.read_text())["timers"] if path.exists() else []

    return model, conn, clock, path, rows


def test_running_paused_resumed_adjusted_and_finished(fixture):
    model, conn, clock, path, rows = fixture
    model.event(conn, "timer-started", {"id": "abc", "name": "Tea", "total_seconds": 300})
    assert rows()[0]["remaining_ms"] == rows()[0]["total_ms"] == 300_000
    assert path.stat().st_mode & 0o777 == 0o600
    clock.now += 5
    model.activity(conn)
    model.heartbeat()
    assert rows()[0]["remaining_ms"] == 295_000
    # A duplicate STARTED must not extend or duplicate the timer.
    model.event(conn, "timer-started", {"id": "abc", "total_seconds": 300})
    assert len(rows()) == 1 and rows()[0]["remaining_ms"] == 295_000
    model.event(conn, "timer-updated", {"id": "abc", "is_active": False, "total_seconds": 295})
    # HA keeps pinging every two seconds (simulate the live active socket).
    # A silence instead would intentionally clear this display.
    for _ in range(10):
        clock.now += 2
        model.activity(conn)
        model.heartbeat()
    assert rows()[0]["remaining_ms"] == 295_000 and rows()[0]["active"] is False
    model.event(conn, "timer-updated", {"id": "abc", "is_active": True, "total_seconds": 295})
    clock.now += 3
    model.heartbeat()
    assert rows()[0]["remaining_ms"] == 292_000
    model.event(conn, "timer-updated", {"id": "abc", "is_active": True, "total_seconds": 450})
    assert rows()[0]["remaining_ms"] == rows()[0]["total_ms"] == 450_000
    model.event(conn, "timer-updated", {"id": "abc", "is_active": True, "total_seconds": 200})
    assert rows()[0]["total_ms"] == 450_000 and rows()[0]["remaining_ms"] == 200_000
    model.event(conn, "timer-finished", {"id": "abc"})
    assert not path.exists()
    model.event(conn, "timer-started", {"id": "abc", "total_seconds": 300})
    assert not rows()  # finished ids cannot reappear from duplicate events


def test_multi_timer_update_and_cancel(fixture):
    model, conn, _, _, rows = fixture
    for ident, name, seconds in (("a", "Tea", 30), ("b", "Cookies", 60), ("c", "Tea", 90)):
        model.event(conn, "timer-started", {"id": ident, "name": name, "total_seconds": seconds})
    model.event(conn, "timer-cancelled", {"id": "b"})
    assert [r["id"] for r in rows()] == ["a", "c"]
    model.event(conn, "timer-updated", {"id": "a", "is_active": False, "total_seconds": 10})
    assert rows()[0]["name"] == "Tea" and rows()[1]["remaining_ms"] == 90_000
    model.event(conn, "timer-finished", {"id": "c"})
    assert [r["id"] for r in rows()] == ["a"]


def test_lost_connection_or_service_restart_never_restores_stale(fixture):
    model, conn, clock, path, rows = fixture
    model.event(conn, "timer-started", {"id": "a", "name": "Private", "total_seconds": 60})
    assert rows()
    # UI restarts do not alter the service's private snapshot.
    model.heartbeat()
    assert rows()[0]["name"] == "Private"
    new_conn = object()
    model.connect(new_conn)
    assert not rows()
    model.event(conn, "timer-started", {"id": "old", "total_seconds": 60})
    model.disconnect(conn)
    assert not rows()
    # A fresh scoped update is authoritative even without the old STARTED metadata.
    model.event(new_conn, "timer-updated", {"id": "a", "is_active": False, "total_seconds": 20})
    assert rows()[0]["name"] == "" and rows()[0]["total_ms"] is None
    clock.now += 13
    model.heartbeat()
    assert not rows()
    model.activity(new_conn)  # a ping after silent connectivity loss cannot restore it
    assert not rows()
    model.event(new_conn, "timer-started", {"id": "new", "total_seconds": 60})
    assert rows()
    model.disconnect(new_conn)
    assert not rows()
    model.connect(new_conn)
    model.event(new_conn, "timer-started", {"id": "new", "total_seconds": 60})
    mod = load("ha-kiosk-assist-timers.py")
    restarted = mod.AssistTimers(str(path), monotonic=clock.monotonic, wall=clock.wall)
    assert restarted.connection is None and not rows()


def test_expired_timer_hides_and_fresh_add_time_can_restore(fixture):
    model, conn, clock, _, rows = fixture
    model.event(conn, "timer-started", {"id": "a", "total_seconds": 1})
    clock.now += 2
    model.heartbeat()
    assert not rows()
    model.event(conn, "timer-started", {"id": "a", "total_seconds": 1})
    assert not rows()  # duplicate start cannot resurrect an elapsed timer
    model.event(conn, "timer-updated", {"id": "a", "is_active": True, "total_seconds": 5})
    assert rows()[0]["remaining_ms"] == 5000
    model.event(conn, "timer-updated", {"id": "a", "is_active": True, "total_seconds": 0})
    assert not rows()


def test_invalid_fields_safe_and_labels_plain(fixture):
    model, conn, _, _, rows = fixture
    for data in (
        {},
        {"id": "a", "total_seconds": True},
        {"id": "a", "total_seconds": -1},
        {"id": "../a", "total_seconds": 3},
        {"id": "a", "total_seconds": float("nan")},
        {"id": "a", "total_seconds": 10**30},
    ):
        model.event(conn, "timer-started", data)
    assert not rows()
    model.event(conn, "timer-started", {"id": "a", "name": "<b>Tea</b>\n", "total_seconds": 60})
    model.event(conn, "timer-updated", {"id": "a", "is_active": "false", "total_seconds": 5})
    assert rows()[0]["name"] == "<b>Tea</b>" and rows()[0]["remaining_ms"] == 60_000


def test_real_satellite_accepts_only_its_running_wyoming_socket(fixture, tmp_path, monkeypatch):
    model, _, clock, _, rows = fixture
    monkeypatch.setitem(sys.modules, "alsaaudio", types.ModuleType("alsaaudio"))
    voice = load("ha-kiosk-voice.py")
    projection_mod = load("ha-kiosk-assist-timers.py")
    path2 = tmp_path / "other.json"
    other_model = projection_mod.AssistTimers(
        str(path2), monotonic=clock.monotonic, wall=clock.wall
    )

    def sat(projection):
        obj = voice.Satellite.__new__(voice.Satellite)
        obj.sock = None
        obj.running = False
        obj.pipeline_id = 0
        obj.wake = "off"
        obj.assist_timers = projection
        obj.feedback = Mock()
        obj._stop_stream = Mock()
        obj.lock = None
        return obj

    def wire(satellite, connection, kind, data):
        # Actual protocol framing (JSON header and optional additional data body).
        payload = json.dumps(data).encode()
        header = json.dumps({"type": kind, "data_length": len(payload)}).encode() + b"\n"
        event = voice.read_event(io.BytesIO(header + payload))
        satellite.handle(connection, *event)

    a, b = sat(model), sat(other_model)
    one, two, probe = object(), object(), object()
    wire(a, one, "run-satellite", {})
    wire(b, two, "run-satellite", {})
    wire(a, one, "timer-started", {"id": "a", "name": "A", "total_seconds": 60})
    wire(b, two, "timer-started", {"id": "b", "name": "B", "total_seconds": 60})
    wire(a, probe, "timer-started", {"id": "b", "total_seconds": 60})
    wire(a, two, "timer-cancelled", {"id": "a"})
    assert [r["id"] for r in rows()] == ["a"]
    assert [r["id"] for r in json.loads(path2.read_text())["timers"]] == ["b"]
    wire(a, one, "pause-satellite", {})
    assert not rows() and path2.exists()
    wire(a, one, "timer-started", {"id": "c", "total_seconds": 70})
    assert not rows()
    wire(a, one, "run-satellite", {})
    wire(a, one, "timer-started", {"id": "c", "total_seconds": 70})
    assert [r["id"] for r in rows()] == ["c"]
