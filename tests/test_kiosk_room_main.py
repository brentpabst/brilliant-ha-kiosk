"""Actual Qt5 native main.qml startup and navigation, with synthetic HA transport only."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent

ENV = """KIOSK_THEME=harborline
KIOSK_THEME_MODE={theme}
KIOSK_VOICE=1
ROOM_UI={mode}
ROOM_AREA=room
LOAD_ENTITY=light.fan_light
ROOM_EXTRA_ENTITIES=light.entry
ROOM_PRIMARY_CLIMATE=climate.main
ROOM_LOCAL_CLIMATE=climate.room
ROOM_ACTIVITY=select.room_activity
ROOM_VENTS=cover.vent,cover.offline
ROOM_SPEAKERS=media_player.room
ROOM_WEATHER_ENTITY=weather.test
ROOM_WEATHER_SENSORS=pressure=sensor.pressure,pressure_trend=sensor.pressure_trend,rain_rate=sensor.rain_rate,rain_today=sensor.rain_today,rain_intensity=sensor.rain_intensity,wind_gust=sensor.wind_gust,feels_like=sensor.feels_like,forecastOutlook=sensor.outlook
SCREENSAVER_NWS_ENTITY=sensor.alerts
TEST_VARIANT={variant}
"""

RUNNER = """
import sys
from pathlib import Path
from PyQt5.QtCore import QUrl, QTimer, Qt, QPoint, QMetaObject, Q_ARG, QVariant
from PyQt5.QtGui import QGuiApplication, QWindow
from PyQt5.QtQuick import QQuickItem, QQuickWindow
from PyQt5.QtQml import QQmlApplicationEngine
from PyQt5.QtTest import QTest
app=QGuiApplication([]); engine=QQmlApplicationEngine()
engine.load(QUrl.fromLocalFile(sys.argv[1]))
assert engine.rootObjects(), 'main.qml failed to load'
window=engine.rootObjects()[0]
window.setVisibility(QWindow.Windowed);window.setGeometry(0,0,720,1280);window.show()
mode=sys.argv[2]; variant=sys.argv[3]; capture=Path(sys.argv[4]) if len(sys.argv)>4 else None

def find(item,name):
    if item.objectName()==name:return item
    for child in item.childItems():
        v=find(child,name)
        if v is not None:return v
    return None

def run():
    assert bool(window.property('roomFirst')) == (mode=='1'), 'wrong opt-in mode'
    if mode!='1':
        assert find(window.contentItem(),'roomTab0') is None, 'legacy mode loaded room-first component'
        app.exit(0);return
    for i in range(5):
        nav=find(window.contentItem(),'nativeNav'+str(i))
        assert nav is not None, 'missing navigation '+str(i)
        QTest.mouseClick(window,Qt.LeftButton,Qt.NoModifier,QPoint(72+144*i,1240))
        QTest.qWait(550)
        assert window.property('current')==i, 'tab did not select '+str(i)
        page=find(window.contentItem(),'roomTab'+str(i))
        assert page is not None, 'missing actual tab '+str(i)
        assert page.property('active'), 'selected tab did not activate '+str(i)
        assert page.width()>0 and page.height()>0, 'empty tab geometry'
        if i==0:
            expected='timers' if variant=='timer' else 'music' if variant=='music' else 'weather'
            assert page.property('slot')==expected, 'wrong contextual slot: '+str(page.property('slot'))
            assert page.property('weatherSummary')!='—', 'missing current conditions'
            assert page.property('climateSummary')=='74.0°F', 'configured thermostat reading missing'
            assert find(page,'roomLevelBar') is not None, 'primary dimmable light is missing'
            assert window.property('fixtureControlIds')=='light.fan_light,light.ceiling_fan,light.entry', 'uncategorized nonlighting switch exposed'
            assert window.property('fixtureControlLabels')=='Fan Light|Fan|Entry Light', 'Brilliant MQTT generic device prefix was not removed'
        if variant=='weather' and i in (0, 2):
            scroll=find(page,'roomScroll')
            height=scroll.property('contentHeight')
            previous=page.property('climateSummary')
            QMetaObject.invokeMethod(window,'fixtureRegistryRefresh',Qt.DirectConnection)
            QTest.qWait(50)
            assert not page.property('commandsAllowed'), 'stale registry commands allowed'
            if i==0:
                assert 'REFRESHING' in find(page,'roomLightingTitle').property('text')
                assert not find(page,'roomLevelBar').property('enabled'), 'stale lighting bar enabled'
            else:
                assert find(page,'roomRegistryStatus').property('visible'), 'stale indicator missing'
            assert page.property('climateSummary')==previous, 'registry refresh blanked room data'
            assert scroll.property('contentHeight')==height, 'registry refresh shifted layout'
            QTest.qWait(500)
            assert page.property('commandsAllowed'), 'registry refresh did not restore commands'
            assert not find(page,'roomRegistryStatus').property('visible'), 'refresh indicator stuck'
        if capture:
            QMetaObject.invokeMethod(window,"fixtureCapture",Qt.DirectConnection,Q_ARG(QVariant,str(capture/('tab-'+str(i)+'.png'))))
            QTest.qWait(450)
            assert window.property('fixtureCaptured'), 'screenshot not saved'
        scroll=find(page,'roomScroll')
        if scroll.property('contentHeight')>scroll.property('height')+20:
            bottom=scroll.property('contentHeight')-scroll.property('height')
            scroll.setProperty('contentY',bottom)
            QTest.qWait(250)
            assert scroll.property('contentY')>0 and window.property('current')==i, 'scroll displaced navigation'
            if capture:
                QMetaObject.invokeMethod(window,"fixtureCapture",Qt.DirectConnection,Q_ARG(QVariant,str(capture/('tab-'+str(i)+'-bottom.png'))))
                QTest.qWait(450)
                assert window.property('fixtureCaptured'), 'bottom screenshot not saved'
            assert scroll.property('contentY')>0, 'same-tab tap needs positive scroll before click'
            QTest.mouseClick(window,Qt.LeftButton,Qt.NoModifier,QPoint(72+144*i,1240))
            QTest.qWait(400)
            assert scroll.property('contentY')==0, 'tapTab did not scroll room tab to top'
    assert find(window.contentItem(),'nativeNav5') is None, 'room nav has extra destination'
    window.setProperty('displayState','photos');QTest.qWait(350)
    assert window.property('current')==0, 'sleep did not reset to Room'
    window.setProperty('displayState','awake');QTest.qWait(350)
    assert window.property('current')==0, 'wake did not return to Room'
    if variant=='weather':
        # Feed the same synthetic local bridge confirmation into the actual main.qml
        # RoomContext binding. Never send a hardware command from this transport fixture.
        QMetaObject.invokeMethod(window,'fixtureOffline',Qt.DirectConnection,Q_ARG(QVariant,True))
        QTest.qWait(100)
        assert window.property('fixtureControlIds')=='light.fan_light', 'offline Room must keep only the confirmed local output: '+str(window.property('fixtureLocalDebug'))
        QMetaObject.invokeMethod(window,'fixtureOffline',Qt.DirectConnection,Q_ARG(QVariant,False))
        QTest.qWait(100)
        assert window.property('fixtureControlIds')=='', 'offline Room must hide unconfirmed output'
    app.exit(0)

def guarded():
    try:run()
    except BaseException:
        import traceback;traceback.print_exc();app.exit(1)
QTimer.singleShot(1300,guarded);QTimer.singleShot(20000,lambda:app.exit(2));sys.exit(app.exec_())
"""


def prepare_fixture(fixture: Path, theme: str, mode: str, variant: str) -> None:
    """Give the actual entry point a synthetic HA singleton and panel-sized offscreen window."""
    shutil.copytree(ROOT / "native", fixture)
    shutil.copy2(ROOT / "tests/fixtures/room-main/Ha.qml", fixture / "Ha.qml")
    (fixture / "fixture.env").write_text(
        ENV.format(theme=theme, mode=mode, variant=variant), encoding="utf-8"
    )
    shutil.copy2(fixture / "layout.example.json", fixture / "layout.json")
    # The physical bridge is unavailable in CI. Stub only its local HTTP transport
    # so a failed background request cannot overwrite injected bridge confirmation.
    panel = fixture / "Panel.qml"
    panel.write_text(
        panel.read_text(encoding="utf-8").replace(
            "function _req(method, body, cb) {",
            "function _req(method, body, cb) { if(cb)cb(); return;",
        ),
        encoding="utf-8",
    )
    # Offscreen Qt reports its virtual display as 800x600. Set only fixture window geometry
    # before Component.onCompleted, so the native Theme.u matches the physical 720x1280 panel.
    # Item grabs exclude Window.color; the fixture paints that exact same canvas behind content.
    entry = fixture / "main.qml"
    entry.write_text(
        entry.read_text(encoding="utf-8").replace(
            "visibility: Window.FullScreen",
            """visibility: Window.Windowed
    width:720; height:1280
    Rectangle { anchors.fill: parent; z:-100; color:Theme.bg }
    property bool fixtureCaptured: false
    property string fixtureControlIds: roomContext.context.controls.map(function(c){return c.entity;}).join(",")
    property string fixtureControlLabels: roomContext.context.controls.map(function(c){return c.title;}).join("|")
    property string fixtureLocalDebug: JSON.stringify({configured:roomContext.settings.load,local:roomContext.localLoad,enabled:roomContext.settings.enabled,controls:roomContext.context.controls})
    function fixtureRegistryRefresh() { Ha.roomRegistryUpdated(); Ha.roomRegistryUpdated(); }
    function fixtureOffline(confirmed) {
        Ha.connected=false; Ha.loaded=false;
        Panel.loadEntity="light.fan_light"; Panel.name="Fan Light"; Panel.dims=true;
        Panel.wired=confirmed; Panel.available=confirmed;
    }
    function fixtureCapture(path) {
        fixtureCaptured=false;
        contentItem.grabToImage(function(result){fixtureCaptured=result.saveToFile(path);});
    }""",
        ),
        encoding="utf-8",
    )


@pytest.mark.parametrize(
    "theme,mode,variant",
    [
        ("light", "1", "weather"),
        ("dark", "1", "timer"),
        ("dark", "1", "rain"),
        ("dark", "1", "music"),
        ("light", "0", "weather"),
    ],
)
def test_native_main_room_first(tmp_path: Path, theme: str, mode: str, variant: str):
    pytest.importorskip("PyQt5.QtQml")
    fixture = tmp_path / "native"
    prepare_fixture(fixture, theme, mode, variant)
    result = subprocess.run(  # noqa: S603
        [sys.executable, "-c", RUNNER, str(fixture / "main.qml"), mode, variant],
        env={
            **os.environ,
            "QT_QPA_PLATFORM": "offscreen",
            "QT_QUICK_BACKEND": "software",
            "QML_XHR_ALLOW_FILE_READ": "1",
        },
        capture_output=True,
        text=True,
        timeout=25,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    if mode == "1":
        assert "Binding loop detected" not in result.stderr, result.stderr
