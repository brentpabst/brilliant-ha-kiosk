"""Exercise the actual room-first entry point, using a fake local intercom transport."""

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
from PyQt5.QtCore import QPoint, QMetaObject, Q_ARG, QVariant, QTimer, Qt, QUrl
from PyQt5.QtGui import QGuiApplication, QWindow
from PyQt5.QtQml import QQmlApplicationEngine
from PyQt5.QtQuick import QQuickItem, QQuickWindow
from PyQt5.QtTest import QTest
app = QGuiApplication([])
engine = QQmlApplicationEngine()
engine.load(QUrl.fromLocalFile(sys.argv[1]))
assert engine.rootObjects(), "main.qml failed"
window = engine.rootObjects()[0]
window.setVisibility(QWindow.Windowed)
window.setGeometry(0, 0, 720, 1280)
window.show()
mode, scale, available, capture = sys.argv[2:]

def find(item, name):
    if item.objectName() == name: return item
    for child in item.childItems():
        found = find(child, name)
        if found is not None: return found
    return None

def click(x, y):
    QTest.mouseClick(window, Qt.LeftButton, Qt.NoModifier, QPoint(x,y))
    QTest.qWait(280)

def commands(ic):
    return str(ic.property("fixtureCalls")).split("|")

def run():
    ic = find(window.contentItem(), "nativeIntercom")
    slot = find(window.contentItem(), "intercomSlot")
    assert ic is not None and slot is not None
    assert bool(ic.property("available")) == (available == "1")
    assert bool(slot.isVisible()) == (mode == "1" and available == "1")
    if mode != "1":
        assert ic.parentItem() == window.contentItem()
        assert ic.isVisible()
        return
    assert find(window.contentItem(), "nativeNav5") is None
    expected = 120 if available == "1" else 144
    for i in range(5):
        nav = find(window.contentItem(), "nativeNav"+str(i))
        assert nav.width() == expected, (i, nav.width())
        for child in nav.childItems():
            for label in child.childItems():
                if label.property("text") in ("Room","Lighting","Climate","Music","Weather") and label.isVisible():
                    assert not label.property("truncated"), label.property("text")
        click(round(expected*(i+0.5)),1240)
        assert window.property("current") == i
    if available != "1": return
    assert slot.width() == 120 and slot.x() == 600
    assert ic.parentItem() == slot
    label = find(ic,"intercomNavLabel")
    assert label.isVisible() == (float(scale)<1.25)
    if label.isVisible():
        assert not label.property("truncated")
    if capture:
        QMetaObject.invokeMethod(window,"fixtureCapture",Qt.DirectConnection,Q_ARG(QVariant,capture))
        QTest.qWait(450)
        assert window.property("fixtureCaptured")
    # Short tap opens the picker but never turns on the mic or changes the page.
    click(660,1240)
    assert ic.property("pickerOpen"), "short tap failed to open picker"
    assert not any("/talk?" in x for x in commands(ic))
    assert window.property("current")==4
    picker = find(window.contentItem(),"intercomTargetPicker")
    assert picker and picker.isVisible()
    if capture:
        popup_path = str(Path(capture).with_name(Path(capture).stem + "-picker.png"))
        QMetaObject.invokeMethod(window,"fixtureCapture",Qt.DirectConnection,Q_ARG(QVariant,popup_path))
        QTest.qWait(450)
        assert window.property("fixtureCaptured")
    target = find(picker,"intercomTarget1")
    assert target and target.isVisible()
    pos = target.mapToScene(QPoint(round(target.width()/2), round(target.height()/2)))
    click(round(pos.x()),round(pos.y()))
    assert not ic.property("pickerOpen"), "target click failed"
    assert ic.property("target") == "Kitchen"
    assert not any("/talk?" in x for x in commands(ic))
    # Hold initiates once, release ends the exact same press, never opens picker.
    QTest.mousePress(window,Qt.LeftButton,Qt.NoModifier,QPoint(660,1240))
    QTest.qWait(1100)
    assert ic.property("pressedDown")
    assert sum("/talk?on=1" in x for x in commands(ic)) == 1
    QTest.mouseRelease(window,Qt.LeftButton,Qt.NoModifier,QPoint(660,1240))
    QTest.qWait(80)
    assert not ic.property("pressedDown") and not ic.property("pickerOpen")
    ons = [x for x in commands(ic) if "/talk?on=1" in x]
    offs = [x for x in commands(ic) if "/talk?on=0" in x]
    assert len(ons) == len(offs) == 1
    assert ons[0].split("press=")[1] == offs[0].split("press=")[1]
    assert window.property("current")==4
    # Display goes dark while held, then recovers; failed release must retry
    # the same ID before another local talk can begin.
    ic.setProperty("fixtureFailStop",True)
    QTest.mousePress(window,Qt.LeftButton,Qt.NoModifier,QPoint(660,1240))
    QTest.qWait(1100)
    assert ic.property("pressedDown")
    window.setProperty("displayState","photos")
    QTest.qWait(50)
    assert not ic.property("pressedDown") and ic.property("stopping")
    QTest.mouseRelease(window,Qt.LeftButton,Qt.NoModifier,QPoint(660,1240))
    QTest.qWait(1150)
    assert not ic.property("stopping")
    offs = [x for x in commands(ic) if "/talk?on=0" in x]
    assert len(offs)==3 and offs[1] == offs[2]
    window.setProperty("displayState","awake")
    QTest.qWait(400)
    # Losing availability while held must issue a release; the slot disappears.
    QTest.mousePress(window,Qt.LeftButton,Qt.NoModifier,QPoint(660,1240))
    QTest.qWait(1100)
    assert ic.property("pressedDown")
    ic.setProperty("fixturePeer",False)
    ic.setProperty("mic",False)
    QTest.qWait(80)
    assert not ic.property("pressedDown")
    QTest.mouseRelease(window,Qt.LeftButton,Qt.NoModifier,QPoint(660,1240))
    assert not slot.isVisible()
    assert len([x for x in commands(ic) if "/talk?on=0" in x]) == 4
    assert find(window.contentItem(),"nativeNav4").width() == 144

def guarded():
    try: run(); app.exit(0)
    except BaseException:
        import traceback
        traceback.print_exc()
        app.exit(1)
QTimer.singleShot(1300,guarded)
QTimer.singleShot(18000,lambda:app.exit(2))
sys.exit(app.exec_())
"""

MOCK = r"""
    property string fixtureCalls: ""
    property bool fixtureFailStop: false
    property bool fixturePeer: true
    function call(path, cb) {
        fixtureCalls += path + "|";
        if (path === "/status") {
            mic = fixturePeer;
            targets = ["All", "Kitchen", "Living Room"];
            target = target || "All";
        } else if (path.indexOf("/target?") === 0) {
            target = decodeURIComponent(path.split("=")[1]);
        }
        if (path.indexOf("/talk?on=0") === 0 && fixtureFailStop) {
            fixtureFailStop = false;
            if (cb) cb(false);
            return;
        }
        if (cb) cb(true);
    }
"""


@pytest.mark.parametrize(
    "theme,mode,scale,available",
    [
        ("light", "1", "1.0", "1"),
        ("dark", "1", "1.0", "1"),
        ("light", "1", "1.2", "1"),
        ("light", "1", "1.25", "1"),
        ("dark", "1", "1.6", "1"),
        ("light", "1", "1.0", "0"),
        ("dark", "0", "1.0", "1"),
    ],
)
def test_intercom_nav(tmp_path: Path, theme: str, mode: str, scale: str, available: str):
    pytest.importorskip("PyQt5.QtQml")
    fixture = tmp_path / "native"
    prepare_fixture(fixture, theme, mode, "weather")
    env_file = fixture / "fixture.env"
    with env_file.open("a", encoding="utf-8") as env:
        env.write(f"\nTEXT_SCALE={scale}\nKIOSK_INTERCOM={available}\n")
    source = fixture / "Intercom.qml"
    text = source.read_text(encoding="utf-8")
    start = text.index("    function call(path, cb)")
    end = text.index("    function talk(", start)
    source.write_text(text[:start] + MOCK + text[end:], encoding="utf-8")
    capture_dir = os.getenv("INTERCOM_CAPTURE_DIR")
    capture = (
        str(Path(capture_dir) / f"{theme}-{scale}.png")
        if capture_dir and mode == "1" and available == "1"
        else ""
    )
    result = subprocess.run(  # noqa: S603
        [sys.executable, "-c", RUNNER, str(fixture / "main.qml"), mode, scale, available, capture],
        env={
            **os.environ,
            "QT_QPA_PLATFORM": "offscreen",
            "QT_QUICK_BACKEND": "software",
            "QML_XHR_ALLOW_FILE_READ": "1",
        },
        capture_output=True,
        text=True,
        timeout=20,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "Binding loop detected" not in result.stderr, result.stderr
