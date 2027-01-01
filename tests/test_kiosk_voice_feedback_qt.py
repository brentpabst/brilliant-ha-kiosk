"""Native Qt entry point: portrait phase strip, no layout hop or wake side effect."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

from tests.test_kiosk_room_main import prepare_fixture

RUNNER = r"""
import sys
from pathlib import Path
from PyQt5.QtCore import QPointF, QMetaObject, Q_ARG, QVariant, QTimer, Qt, QUrl
from PyQt5.QtGui import QGuiApplication, QWindow
from PyQt5.QtQuick import QQuickItem, QQuickWindow
from PyQt5.QtQml import QQmlApplicationEngine
from PyQt5.QtTest import QTest
app=QGuiApplication([])
engine=QQmlApplicationEngine()
engine.load(QUrl.fromLocalFile(sys.argv[1]))
assert engine.rootObjects(), "main.qml failed"
window=engine.rootObjects()[0]
window.setVisibility(QWindow.Windowed)
window.setGeometry(0,0,720,1280)
window.show()
enabled=sys.argv[2]=="1"
capture=Path(sys.argv[3]) if sys.argv[3] else None

def find(item,name):
    if item.objectName()==name:return item
    for child in item.childItems():
        result=find(child,name)
        if result is not None:return result
    return None

def set_phase(phase):
    QMetaObject.invokeMethod(window,"fixtureVoice",Qt.DirectConnection,Q_ARG(QVariant,phase))
    QTest.qWait(350)

def render(name):
    if capture:
        QMetaObject.invokeMethod(window,"fixtureCapture",Qt.DirectConnection,
                                 Q_ARG(QVariant,str(capture/(name+".png"))))
        QTest.qWait(450)
        assert window.property("fixtureCaptured")

def run():
    root=window.contentItem()
    status=find(root,"voiceStatus")
    label=find(status,"voiceStatusLabel")
    room=find(root,"roomTab0")
    nav=find(root,"nativeNav0")
    assert status and label and room and nav
    assert not label.isVisible(), "idle stream must not show Listening"
    if not enabled:
        assert status.height()==0 and not status.isVisible()
        set_phase("listening")
        assert not label.isVisible()
        return
    assert status.height()>0 and status.isVisible()
    original=(status.y(),status.height(),room.height())
    assert room.height() == status.y(), (room.height(),status.y())
    nav_y=nav.mapToScene(QPointF(0,0)).y()
    assert nav_y>=status.y()+status.height()-1
    render("idle")
    for phase in ("listening","thinking","responding"):
        set_phase(phase)
        assert label.isVisible() and label.property("text")==phase.title()
        assert not label.property("truncated")
        assert (status.y(),status.height(),room.height())==original, "layout shifted"
        assert window.property("current")==0
        render(phase)
    set_phase("expired")
    assert not label.isVisible()
    set_phase("malformed")
    assert not label.isVisible()
    set_phase("listening")
    assert label.isVisible()
    window.setProperty("displayState","photos")
    QTest.qWait(400)
    assert window.property("displayState")=="photos" and not label.isVisible()
    set_phase("responding")
    assert window.property("displayState")=="photos" and not label.isVisible()
    window.setProperty("displayState","awake")
    QTest.qWait(350)
    set_phase("")
    assert not label.isVisible()
    assert (status.y(),status.height(),room.height())==original

def guarded():
    try:run();app.exit(0)
    except BaseException:
        import traceback
        traceback.print_exc()
        app.exit(1)
QTimer.singleShot(1300,guarded)
QTimer.singleShot(18000,lambda:app.exit(2))
sys.exit(app.exec_())
"""


@pytest.mark.parametrize(
    "theme,enabled,scale",
    [("light", "1", "1"), ("dark", "1", "1.6"), ("dark", "0", "1")],
)
def test_actual_native_voice_feedback(tmp_path, theme, enabled, scale):
    pytest.importorskip("PyQt5.QtQml")
    fixture = tmp_path / "native"
    prepare_fixture(fixture, theme, "1", "weather")
    env = fixture / "fixture.env"
    env.write_text(
        env.read_text().replace("KIOSK_VOICE=1", f"KIOSK_VOICE={enabled}")
        + f"\nTEXT_SCALE={scale}\n",
        encoding="utf-8",
    )
    ha = fixture / "Ha.qml"
    source = ha.read_text(encoding="utf-8")
    source = source.replace(
        "    function readFile(path) {",
        """    property string fixturePhase: ""
    function readFile(path) {
        if (path.indexOf("voice-feedback.json") >= 0) {
            if (fixturePhase === "malformed") return "[";
            if (!fixturePhase) return "";
            var now = Date.now();
            return JSON.stringify({version:1,state:fixturePhase==="expired"?"listening":fixturePhase,
                observed_ms:now-1000,expires_ms:fixturePhase==="expired"?now-1:now+10000});
        }""",
    )
    ha.write_text(source, encoding="utf-8")
    entry = fixture / "main.qml"
    entry.write_text(
        entry.read_text(encoding="utf-8").replace(
            "    property bool fixtureCaptured: false",
            """    property bool fixtureCaptured: false
    function fixtureVoice(phase) { Ha.fixturePhase=phase; }""",
        ),
        encoding="utf-8",
    )
    capture_dir = os.getenv("VOICE_CAPTURE_DIR")
    capture = Path(capture_dir) / f"{theme}-{scale}" if capture_dir and enabled == "1" else None
    if capture:
        capture.mkdir(parents=True, exist_ok=True)
    result = subprocess.run(  # noqa: S603
        [sys.executable, "-c", RUNNER, str(entry), enabled, str(capture) if capture else ""],
        env={
            **os.environ,
            "QT_QPA_PLATFORM": "offscreen",
            "QT_QUICK_BACKEND": "software",
            "QML_XHR_ALLOW_FILE_READ": "1",
        },
        capture_output=True,
        text=True,
        timeout=22,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "Binding loop detected" not in result.stderr, result.stderr
