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
ROOM_EXTRA_ENTITIES=light.entry
ROOM_PRIMARY_CLIMATE=climate.main
ROOM_LOCAL_CLIMATE=climate.room
ROOM_ACTIVITY=select.room_activity
ROOM_VENTS=cover.vent,cover.offline
ROOM_SPEAKERS=media_player.room
ROOM_WEATHER_ENTITY=weather.test
ROOM_WEATHER_SENSORS=pressure=sensor.pressure,pressure_trend=sensor.pressure_trend,rain_rate=sensor.rain_rate,rain_today=sensor.rain_today,rain_intensity=sensor.rain_intensity,wind_gust=sensor.wind_gust,feels_like=sensor.feels_like
SCREENSAVER_NWS_ENTITY=sensor.alerts
TEST_VARIANT={variant}
"""

RUNNER = """
import sys
from pathlib import Path
from PyQt5.QtCore import QUrl, QTimer, Qt, QPoint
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
        if capture:
            image=window.grabWindow()
            assert not image.isNull(), 'Qt screenshot is empty'
            assert image.save(str(capture/('tab-'+str(i)+'.png'))), 'screenshot not saved'
    assert find(window.contentItem(),'nativeNav5') is None, 'room nav has extra destination'
    window.setProperty('displayState','photos');QTest.qWait(350)
    assert window.property('current')==0, 'sleep did not reset to Room'
    window.setProperty('displayState','awake');QTest.qWait(350)
    assert window.property('current')==0, 'wake did not return to Room'
    app.exit(0)

def guarded():
    try:run()
    except BaseException:
        import traceback;traceback.print_exc();app.exit(1)
QTimer.singleShot(1300,guarded);QTimer.singleShot(20000,lambda:app.exit(2));sys.exit(app.exec_())
"""


@pytest.mark.parametrize(
    "theme,mode,variant",
    [
        ("light", "1", "weather"),
        ("dark", "1", "timer"),
        ("dark", "1", "music"),
        ("light", "0", "weather"),
    ],
)
def test_native_main_room_first(tmp_path: Path, theme: str, mode: str, variant: str):
    pytest.importorskip("PyQt5.QtQml")
    fixture = tmp_path / "native"
    shutil.copytree(ROOT / "native", fixture)
    shutil.copy2(ROOT / "tests/fixtures/room-main/Ha.qml", fixture / "Ha.qml")
    (fixture / "fixture.env").write_text(
        ENV.format(theme=theme, mode=mode, variant=variant), encoding="utf-8"
    )
    # The regular sample layout is a valid fallback, including in legacy mode.
    shutil.copy2(fixture / "layout.example.json", fixture / "layout.json")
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
