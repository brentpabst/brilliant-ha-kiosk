"""Actual Wyoming event lifecycle and microphone framing, without audio hardware."""

from __future__ import annotations

import io
import json
import sys
import threading
import types
from unittest.mock import Mock

import pytest

from tests.test_kiosk_assist_timers import Clock, load


@pytest.fixture
def satellite(tmp_path, monkeypatch):
    monkeypatch.setitem(sys.modules, "alsaaudio", types.ModuleType("alsaaudio"))
    voice = load("ha-kiosk-voice.py")
    clock = Clock()
    path = tmp_path / "voice-feedback.json"
    sat = voice.Satellite.__new__(voice.Satellite)
    sat.wake = "ha"
    sat.sock = None
    sat.running = False
    sat.pipeline_id = 0
    sat.streaming = threading.Event()
    sat.stream_until = 0
    sat.tts = None
    sat.state_cb = Mock()
    sat.state = "idle"
    sat.speaker = Mock()
    sat.speaker.busy = threading.Event()
    sat.assist_timers = Mock()
    sat.feedback = voice.VoiceFeedback(str(path), clock=clock.monotonic, wall=clock.wall)
    sat.wake_chime = False
    sat._send = Mock(return_value=True)

    def snapshot():
        return json.loads(path.read_text()) if path.exists() else {}

    return voice, sat, clock, path, snapshot


def wire(voice, sat, conn, kind, data=None, payload=b""):
    body = json.dumps(data or {}).encode()
    header = (
        json.dumps(
            {"type": kind, "data_length": len(body), "payload_length": len(payload)}
        ).encode()
        + b"\n"
    )
    sat.handle(conn, *voice.read_event(io.BytesIO(header + body + payload)))


def test_detection_not_continuous_wake_and_complete_lifecycle(satellite):
    voice, sat, clock, path, snapshot = satellite
    conn, probe = object(), object()
    wire(voice, sat, conn, "run-satellite")
    assert sat.streaming.is_set() and not snapshot()
    wire(voice, sat, probe, "detection", {"name": "Private wake"})
    assert not snapshot()
    wire(voice, sat, conn, "detection", {"name": "Private wake"})
    first = snapshot()
    assert first["state"] == "listening" and sat.streaming.is_set()
    assert set(first) == {"version", "state", "observed_ms", "expires_ms"}
    assert path.stat().st_mode & 0o777 == 0o600
    assert not sat.speaker.acknowledge.called  # default visual only
    clock.now += 1
    wire(voice, sat, conn, "detection", {"name": "duplicate"})
    assert snapshot() == first
    wire(voice, sat, conn, "voice-stopped")
    assert snapshot()["state"] == "thinking" and not sat.streaming.is_set()
    wire(voice, sat, conn, "transcript", {"text": "private"})
    assert snapshot()["state"] == "thinking"
    wire(voice, sat, conn, "audio-start", {"rate": 16000, "channels": 1, "width": 2})
    wire(voice, sat, conn, "audio-chunk", {}, b"\x00\x00")
    wire(voice, sat, conn, "audio-stop")
    assert snapshot()["state"] == "responding"
    sat.speaker.play_pcm.call_args.kwargs["done"]()
    assert not snapshot() and sat.streaming.is_set() and sat.stream_until == 0


def test_mute_error_disconnect_restart_and_timeout(satellite):
    voice, sat, clock, path, snapshot = satellite
    conn = object()
    wire(voice, sat, conn, "run-satellite")
    wire(voice, sat, conn, "detection")
    wire(voice, sat, conn, "pause-satellite")
    assert not snapshot()
    wire(voice, sat, conn, "detection")
    assert not snapshot()
    wire(voice, sat, conn, "run-satellite")
    wire(voice, sat, conn, "detection")
    wire(voice, sat, conn, "error", {"code": "cancelled"})
    assert not snapshot() and sat.streaming.is_set()
    wire(voice, sat, conn, "detection")
    clock.now += 61
    wire(voice, sat, conn, "voice-stopped")
    assert not snapshot()  # late lifecycle event cannot resurrect an expired command
    wire(voice, sat, conn, "run-satellite")
    wire(voice, sat, conn, "detection")
    new_conn = Mock()
    wire(voice, sat, new_conn, "run-satellite")
    assert not snapshot()
    wire(voice, sat, new_conn, "detection")
    new_conn.makefile.return_value = io.BytesIO(b"")
    sat._client(new_conn, ("127.0.0.1", 1))
    assert not snapshot() and not sat.running
    sat.feedback.start(15)
    voice.VoiceFeedback(str(path), clock=clock.monotonic, wall=clock.wall)
    assert not snapshot()


def test_old_playback_completion_cannot_clear_next_command(satellite):
    voice, sat, _, _, snapshot = satellite
    conn = object()
    wire(voice, sat, conn, "run-satellite")
    wire(voice, sat, conn, "detection")
    wire(voice, sat, conn, "audio-start")
    wire(voice, sat, conn, "audio-stop")
    done = sat.speaker.play_pcm.call_args.kwargs["done"]
    wire(voice, sat, conn, "run-satellite")
    wire(voice, sat, conn, "detection")
    assert snapshot()["state"] == "listening"
    done()
    assert snapshot()["state"] == "listening" and sat.streaming.is_set()


def test_ptt_feedback_and_unsupported_tts_cleanup(satellite):
    voice, sat, _, _, snapshot = satellite
    sat.wake = "off"
    conn = object()
    wire(voice, sat, conn, "run-satellite")
    assert not snapshot()
    sat.talk()
    assert snapshot()["state"] == "listening"
    wire(voice, sat, conn, "audio-start", {"width": 3})
    assert not snapshot()
    assert not sat.speaker.acknowledge.called


@pytest.mark.parametrize(
    "value,expected", [(None, False), ("0", False), ("1", True), ("yes", False)]
)
def test_wake_chime_explicit_opt_in(satellite, monkeypatch, value, expected):
    voice, _, _, _, _ = satellite
    if value is None:
        monkeypatch.delenv("VOICE_WAKE_CHIME", raising=False)
    else:
        monkeypatch.setenv("VOICE_WAKE_CHIME", value)
    monkeypatch.setattr(voice, "Speaker", Mock())
    monkeypatch.setattr(voice, "VoiceFeedback", Mock())
    monkeypatch.setattr(voice, "assist_timers", Mock())
    # Inject the simulated worker into this loaded module, not the global
    # threading module. HA's pytest cleanup needs real executor threads.
    thread_factory = Mock()
    monkeypatch.setattr(
        voice,
        "threading",
        types.SimpleNamespace(Event=threading.Event, Lock=threading.Lock, Thread=thread_factory),
    )
    assert voice.Satellite().wake_chime is expected
    thread_factory.return_value.start.assert_called_once_with()


def test_send_failure_clears_feedback(satellite):
    voice, sat, _, _, snapshot = satellite
    conn = object()
    wire(voice, sat, conn, "run-satellite")
    wire(voice, sat, conn, "detection")
    assert snapshot()
    sat._send.return_value = False
    assert not sat.start_pipeline("asr")
    assert not snapshot()


def test_optional_ack_keeps_rapid_command_frames_streaming(satellite, monkeypatch):
    voice, sat, _, _, _ = satellite
    conn = object()
    speaker = voice.Speaker.__new__(voice.Speaker)
    speaker.busy = threading.Event()
    output = Mock()
    speaker._open = Mock(return_value=output)
    sat.speaker = speaker
    sat.wake_chime = True
    # Hold the acknowledgement PCM write open while the real mic loop sends
    # command frames. It must not set the half-duplex busy flag or wait for sound.
    tone_started, tone_done, tone_release = (threading.Event() for _ in range(3))

    def write_tone(_):
        tone_started.set()
        tone_release.wait(timeout=5)

    output.write.side_effect = write_tone
    output.close.side_effect = tone_done.set
    monkeypatch.setattr(voice.alsaaudio, "PCM_CAPTURE", 1, raising=False)
    monkeypatch.setattr(voice.alsaaudio, "PCM_FORMAT_S16_LE", 2, raising=False)
    wire(voice, sat, conn, "run-satellite")
    chunks = [b"\x01\x00", b"\x02\x00", b"\x03\x00"]
    frames = iter(chunks)
    pcm = Mock()

    def read():
        frame = next(frames)
        if frame == chunks[0]:
            wire(voice, sat, conn, "detection")
            assert tone_started.wait(timeout=2)
        elif frame == chunks[-1]:
            sat.streaming.clear()
        return 1, frame

    pcm.read.side_effect = read
    monkeypatch.setattr(voice.alsaaudio, "PCM", Mock(return_value=pcm), raising=False)
    sat.streaming.wait = Mock(side_effect=[True, StopIteration])
    try:
        with pytest.raises(StopIteration):
            sat._mic_loop()
        assert tone_started.is_set() and not tone_done.is_set()
        assert not speaker.busy.is_set()
    finally:
        tone_release.set()
        assert tone_done.wait(timeout=2)
    assert output.write.call_count == 1
    assert len(output.write.call_args.args[0]) == voice.CHUNK * 2
    assert output.close.called
    assert [
        call.args[2] for call in sat._send.call_args_list if call.args[0] == "audio-chunk"
    ] == chunks
    assert [call.args[0] for call in sat._send.call_args_list].count("audio-start") == 1
    assert [call.args[0] for call in sat._send.call_args_list].count("audio-stop") == 1
