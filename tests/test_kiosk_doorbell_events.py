"""Native camera events: exact subtypes, freshness, priority and close/reconnect behavior."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SOURCE = (ROOT / "native" / "Doorbell.qml").read_text(encoding="utf-8")
EVENTS = (
    "parseMappings",
    "cameraFor",
    "kindOf",
    "niceName",
    "eventTitle",
    "eventLabel",
    "remember",
    "seedEvents",
    "handleEvent",
)
MAP = "event.entry_ring:ring=camera.entry,event.side_smart_detection:person=camera.side"


def _run(steps: str) -> list[list[str]]:
    node = shutil.which("node")
    if not node:
        if os.environ.get("CI"):
            pytest.fail("Node is needed to test the screen's JavaScript")
        pytest.skip("Node is not installed")
    functions = []
    for name in EVENTS:
        match = re.search(rf"^    function {name}\(.*?^    }}$", SOURCE, re.M | re.S)
        assert match, name
        functions.append(match.group(0))
    script = f"""
        var Ha = {{states: {{}}, get: id => Ha.states[id]}};
        var enabled_ = true, motion = false, active = false, camera = "", lastSeen = {{}};
        var seen = [], now = Date.now();
        var Qt = {{formatTime: () => "10:00 AM"}};
        function open(cam, title, subtitle, wake, kind) {{
            active = true; camera = cam; seen.push([cam, title, subtitle, kind]);
        }}
        function close() {{ active = false; camera = ""; }}
        function event(id, type, stamp, deviceClass, name, extra) {{
            Ha.states[id] = {{state: new Date(stamp).toISOString(),
                attributes: Object.assign({{event_type: type, device_class: deviceClass, friendly_name: name}}, extra || {{}})}};
            handleEvent(id, now);
        }}
        {chr(10).join(functions)}
        var manual = parseMappings({json.dumps(MAP)});
        console.log = function () {{}};
        {steps}
        process.stdout.write(JSON.stringify(seen));
    """
    result = subprocess.run([node, "-e", script], capture_output=True, text=True, check=True)  # noqa: S603
    return json.loads(result.stdout)


def test_only_exact_event_type_and_front_priority() -> None:
    assert _run("""
        event("event.side_smart_detection", "vehicle", now-50, "", "Side Smart detection");
        event("event.side_smart_detection", "animal", now-40, "", "Side Smart detection");
        event("event.side_smart_detection", "person", now-30, "", "Side Smart detection");
        event("event.side_smart_detection", "person", now-20, "", "Side Smart detection");
        event("event.entry_ring", "ring", now-10, "doorbell", "Entry Doorbell");
        event("event.side_smart_detection", "person", now-5, "", "Side Smart detection");
        close();
        event("event.side_smart_detection", "person", now-5, "", "Side Smart detection");
        event("event.side_smart_detection", "person", now-4, "", "Side Smart detection");
    """) == [
        ["camera.side", "Side", "Person detected · 10:00 AM", "person"],
        ["camera.entry", "Entry", "Doorbell · 10:00 AM", "doorbell"],
        ["camera.side", "Side", "Person detected · 10:00 AM", "person"],
    ]


def test_freshness_and_initial_or_reconnect_snapshot() -> None:
    assert _run("""
        event("event.entry_ring", "ring", now-60001, "doorbell", "Entry Doorbell");
        event("event.entry_ring", "ring", now+1, "doorbell", "Entry Doorbell");
        event("event.side_smart_detection", "car", now-10, "", "Side Smart detection");
        event("event.side_smart_detection", "person", now-10, "", "Side Smart detection");
        Ha.states["event.entry_ring"] = {state: new Date(now-3).toISOString(),
            attributes: {event_type: "ring", device_class: "doorbell", friendly_name: "Entry Doorbell"}};
        seedEvents();
        handleEvent("event.entry_ring", now);
        event("event.entry_ring", "ring", now-4, "doorbell", "Entry Doorbell");
        event("event.entry_ring", "ring", now-2, "doorbell", "Entry Doorbell");
    """) == [["camera.entry", "Entry", "Doorbell · 10:00 AM", "doorbell"]]


def test_legacy_unqualified_and_automatic_discovery() -> None:
    assert _run("""
        manual = parseMappings("event.old=camera.old,event.hall_motion=camera.hall");
        Ha.states["camera.auto"] = {attributes: {}};
        event("event.old", "anything", now-4, "", "Old");
        event("event.hall_motion", "motion", now-4, "motion", "Hall Motion");
        event("event.auto_ding", "ring", now-4, "doorbell", "Auto Ding");
        event("binary_sensor.ignore", "person", now-4, "", "Ignore");
        event("event.other_motion", "motion", now-4, "motion", "Other motion");
    """) == [
        ["camera.old", "Old", "Doorbell · 10:00 AM", "doorbell"],
        ["camera.hall", "Hall", "Motion · 10:00 AM", "motion"],
        ["camera.auto", "Auto", "Doorbell · 10:00 AM", "doorbell"],
    ]


def test_disabled_and_manual_camera_view_are_unchanged() -> None:
    assert _run("""
        enabled_ = false;
        event("event.entry_ring", "ring", now-4, "doorbell", "Entry Doorbell");
        enabled_ = true; active = true; camera = "camera.manual";
        event("event.side_smart_detection", "person", now-3, "", "Side Smart detection");
        close();
        event("event.side_smart_detection", "person", now-3, "", "Side Smart detection");
        event("event.side_smart_detection", "person", now-2, "", "Side Smart detection");
    """) == [["camera.side", "Side", "Person detected · 10:00 AM", "person"]]


def test_native_qt_popup_lifecycle(tmp_path: Path) -> None:
    """Use the real QML popup and its timers when the local Qt5 runtime is installed."""
    pytest.importorskip("PyQt5.QtQml")
    fixture = tmp_path / "native"
    shutil.copytree(ROOT / "native", fixture)
    # Only synthetic HA state and a blank camera picture: no live service or footage.
    (fixture / "Ha.qml").write_text(
        f"""pragma Singleton
import QtQuick 2.15
Item {{
    property var states: ({{}})
    property string baseUrl: ""
    property var wantLog: []
    signal entityUpdated(string id)
    signal statesLoaded()
    function get(id) {{ return states[id] || null; }}
    function want(text) {{ wantLog.push(text); }}
    function answered(x) {{ return x.readyState === XMLHttpRequest.DONE; }}
    function readFile(path) {{ return "DOORBELL_CAMERAS={MAP}\\nCAMERA_LIVE_ON=0"; }}
    function ring(cam) {{ return {{stream: "", still: "", at: 0}}; }}
    function stillEntity(cam) {{ return cam; }}
    function stillTaken(cam) {{ return 0; }}
    function stillAge(cam, now) {{ return ""; }}
    function stillFailed(cam) {{}}
    function keepWarm(cam) {{}}
    function setEvent(id, type, stamp, dc, title) {{
        states[id] = {{state: new Date(stamp).toISOString(),
            attributes: {{event_type: type, device_class: dc, friendly_name: title}}}};
        entityUpdated(id);
    }}
}}
""",
        encoding="utf-8",
    )
    (fixture / "Panel.qml").write_text(
        """pragma Singleton
import QtQuick 2.15
Item {
    property bool cameraOpen: false
    property var locks: []
    property var ringAlarm: null
    property var security: null
    property var ringDevices: []
    signal showCamera(string entity, string title)
    function cameraForName(name) { return ""; }
}
""",
        encoding="utf-8",
    )
    harness = fixture / "TestDoorbell.qml"
    harness.write_text(
        """import QtQuick 2.15
import "."
Item {
    width: 720; height: 720
    property string failure: ""
    property bool passed: false
    Doorbell { id: popup; anchors.fill: parent }
    function check(ok, message) { if (!ok && !failure) failure = message; }
    function side(type, t) {
        Ha.setEvent("event.side_smart_detection", type, t, "", "Side Smart detection");
    }
    function front(t) {
        Ha.setEvent("event.entry_ring", "ring", t, "doorbell", "Entry Doorbell");
    }
    Component.onCompleted: Qt.callLater(run)
    function run() {
        var now = Date.now();
        // A reconnect snapshot contains an old timestamp. The actual signal must seed it.
        Ha.states["event.entry_ring"] = {state: new Date(now-20).toISOString(),
            attributes: {event_type: "ring", device_class: "doorbell", friendly_name: "Entry Doorbell"}};
        Ha.statesLoaded();
        check(Ha.wantLog.length > 0, "Ha.want missing on statesLoaded seed");
        front(now-20); check(!popup.active, "reconnect replay");
        side("vehicle", now-19); check(!popup.active, "unrelated vehicle event");
        side("person", now-18);
        check(popup.active && Panel.cameraOpen && popup.activeKind === "person",
               "person popup or cameraOpen/activeKind");
        check(popup.camera === "camera.side" && popup.title === "Side"
               && popup.subtitle.indexOf("Person detected") === 0, "person did not open with right title");
        front(now-17);
        check(Panel.cameraOpen && popup.camera === "camera.entry" && popup.title === "Entry", "ring did not take priority");
        side("person", now-16); check(popup.camera === "camera.entry", "side replaced ring");
        popup.close(); check(!popup.active && !Panel.cameraOpen && popup.activeKind === "", "manual close failed");
        side("person", now-16); check(!popup.active, "duplicate after close");
        popup.secs = 1;
        side("person", now-15); check(popup.active, "new side event did not open");
        repeated.start(); finished.start();
    }
    Timer {
        id: repeated; interval: 700
        onTriggered: Ha.setEvent("event.side_smart_detection", "person", Date.now(), "", "Side Smart detection")
    }
    Timer {
        id: finished; interval: 1300
        onTriggered: {
            check(!popup.active, "duplicate detection extended timeout");
            passed = true;
        }
    }
}
""",
        encoding="utf-8",
    )
    # Use the GUI process in offscreen/software mode; do not change global Qt/pytest state.
    runner = """
import sys
from PyQt5.QtCore import QUrl, QTimer
from PyQt5.QtGui import QGuiApplication
from PyQt5.QtQml import QQmlEngine, QQmlComponent
app = QGuiApplication([])
engine = QQmlEngine()
component = QQmlComponent(engine, QUrl.fromLocalFile(sys.argv[1]))
obj = component.create()
assert obj is not None, [x.toString() for x in component.errors()]
def done():
    assert obj.property("passed"), "Qt fixture never finished"
    assert obj.property("failure") == "", obj.property("failure")
    app.exit(0)
QTimer.singleShot(1800, done)
sys.exit(app.exec_())
"""
    env = {**os.environ, "QT_QPA_PLATFORM": "offscreen", "QT_QUICK_BACKEND": "software"}
    result = subprocess.run(  # noqa: S603
        [sys.executable, "-c", runner, str(harness)],
        env=env,
        capture_output=True,
        text=True,
        timeout=15,
    )
    assert result.returncode == 0, result.stdout + result.stderr


def test_native_qt_sensor_popup_person_before_motion_class(tmp_path: Path) -> None:
    """CAMERA_POPUP: person in the entity id wins over device_class motion."""
    pytest.importorskip("PyQt5.QtQml")
    fixture = tmp_path / "native"
    shutil.copytree(ROOT / "native", fixture)
    (fixture / "Ha.qml").write_text(
        """pragma Singleton
import QtQuick 2.15
Item {
    property var states: ({})
    property var wantLog: []
    signal entityUpdated(string id)
    signal statesLoaded()
    function get(id) { return states[id] || null; }
    function want(text) { wantLog.push(text); }
    function readFile(path) {
        return "DOORBELL=1\\nCAMERA_POPUP=binary_sensor.yard_person=camera.side\\nCAMERA_LIVE_ON=0";
    }
    function ring(cam) { return {stream: "", still: "", at: 0}; }
    function stillEntity(cam) { return cam; }
    function stillTaken(cam) { return 0; }
    function stillAge(cam, now) { return ""; }
    function stillFailed(cam) {}
    function keepWarm(cam) {}
    function setSensor(state) {
        states["binary_sensor.yard_person"] = {state: state,
            attributes: {device_class: "motion", friendly_name: "Yard PIR"}};
        entityUpdated("binary_sensor.yard_person");
    }
}
""",
        encoding="utf-8",
    )
    (fixture / "Panel.qml").write_text(
        """pragma Singleton
import QtQuick 2.15
Item { property bool cameraOpen: false }
""",
        encoding="utf-8",
    )
    harness = fixture / "TestDoorbellSensor.qml"
    harness.write_text(
        """import QtQuick 2.15
import "."
Item {
    width: 720; height: 720
    property bool passed: false
    property string failure: ""
    Doorbell { id: popup; anchors.fill: parent }
    function check(ok, msg) { if (!ok && !failure) failure = msg; }
    Component.onCompleted: Qt.callLater(run)
    function run() {
        Ha.states["camera.side"] = {state: "idle", attributes: {friendly_name: "Side Live view"}};
        Ha.states["binary_sensor.yard_person"] = {state: "off",
            attributes: {device_class: "motion", friendly_name: "Yard PIR"}};
        Ha.statesLoaded();
        check(Ha.wantLog.length > 0, "sensor map not registered with Ha.want");
        Ha.setSensor("on");
        check(popup.active && popup.activeKind === "person" && Panel.cameraOpen,
              "motion-class yard_person must open as person");
        passed = !failure; Qt.quit();
    }
}
""",
        encoding="utf-8",
    )
    runner = """
import sys
from PyQt5.QtCore import QUrl, QTimer
from PyQt5.QtGui import QGuiApplication
from PyQt5.QtQml import QQmlEngine, QQmlComponent
app = QGuiApplication([])
engine = QQmlEngine()
component = QQmlComponent(engine, QUrl.fromLocalFile(sys.argv[1]))
obj = component.create()
assert obj is not None, [e.toString() for e in component.errors()]
def done():
    assert obj.property("passed"), obj.property("failure")
    app.exit(0)
QTimer.singleShot(1200, done)
sys.exit(app.exec_())
"""
    env = {**os.environ, "QT_QPA_PLATFORM": "offscreen", "QT_QUICK_BACKEND": "software"}
    result = subprocess.run(  # noqa: S603
        [sys.executable, "-c", runner, str(harness)],
        env=env,
        capture_output=True,
        text=True,
        timeout=15,
    )
    assert result.returncode == 0, result.stdout + result.stderr


def test_stream_addresses_and_backend_error_text_are_never_logged() -> None:
    # RTSP userinfo, opaque Protect paths and query tokens are all credentials.
    logs = [line for line in SOURCE.splitlines() if "console.log(" in line]
    for line in logs:
        assert not any(
            word in line for word in ("masked(", "errorString", "+ live", "+ url", "+ source)")
        )
    assert 'console.log("doorbell: live camera " + camera)' in SOURCE
    assert "function masked(" not in SOURCE
    ha = (ROOT / "native" / "Ha.qml").read_text(encoding="utf-8")
    assert 'console.log("ha: no stream for " + entityId);' in ha


@pytest.mark.parametrize("motion", [False, True])
def test_a_press_passed_on_by_another_panel_is_no_second_doorbell(motion: bool) -> None:
    """Upstream forwarded-press cases, using the subtype-capable event dispatcher."""
    events = _run(f"""
        manual = parseMappings(""); motion = {json.dumps(motion)};
        Ha.states["camera.front_door_live_view"] = {{state:"idle", attributes:{{}}}};
        Ha.states["camera.bedroom_panel_ring"] = {{state:"idle", attributes:{{}}}};
        for (var i=0;i<3;i++) {{
            var at=now-30000+i*1000;
            event("event.front_door_ding","ring",at,"doorbell","Front Door Ding"); close();
            event("event.front_door_ding","ring",at,"doorbell","Front Door Ding");
            event("event.front_door_motion","motion",at,"motion","Front Door Motion"); close();
            event("event.bedroom_panel_ring_doorbell","press",at+500,"doorbell","Panel Doorbell",{{doorbell:"Front Door"}}); close();
        }}
    """)
    expected = ["camera.front_door_live_view"] * (2 if motion else 1)
    assert [item[0] for item in events] == expected * 3


def test_a_panels_event_that_is_paired_with_a_camera_still_opens_it() -> None:
    events = _run("""
        manual = parseMappings("event.bedroom_panel_ring_doorbell=camera.hall");
        Ha.states["camera.front_door_live_view"] = {state:"idle", attributes:{}};
        for (var i=0;i<3;i++) {
            var at=now-30000+i*1000;
            event("event.front_door_ding","ring",at,"doorbell","Front Door Ding"); close();
            event("event.bedroom_panel_ring_doorbell","press",at+500,"doorbell","Panel Doorbell",{doorbell:"Front Door"}); close();
        }
    """)
    assert [item[0] for item in events] == ["camera.front_door_live_view", "camera.hall"] * 3
