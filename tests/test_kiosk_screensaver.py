"""Exercise the real Qt5 screensaver with synthetic local photos and HA state."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent


def test_native_screensaver_appearance_and_photo_lifecycle(tmp_path: Path) -> None:
    pytest.importorskip("PyQt5.QtQml")
    fixture = tmp_path / "native"
    shutil.copytree(ROOT / "native", fixture)
    # A small white PPM is sufficient for testing the decoded image and contrast state.
    photo = fixture / "test.ppm"
    photo.write_bytes(b"P6\n2 2\n255\n" + b"\xff" * 12)
    (fixture / "Ha.qml").write_text(
        """pragma Singleton
import QtQuick 2.15
Item {
    property string env: "KIOSK_THEME=harborline\\nKIOSK_THEME_MODE=light\\nWEATHER_FX=off"
    property string photoPath: ""
    property bool connected: true
    property var states: ({ "weather.test": {state: "partlycloudy", attributes: {temperature: 63}},
                            "sun.sun": {state: "above_horizon", attributes: {elevation: 10}} })
    signal entityUpdated(string id)
    signal statesLoaded()
    function get(id) { return states[id] || null; }
    function readFile(path) { return path.indexOf("photos.txt") >= 0 ? photoPath : env; }
    function readUrl(url) { var r=new XMLHttpRequest(); r.open("GET",url,false); r.send(); return r.responseText; }
    function getForecast(id, period, cb) { cb([{temperature: 68, templow: 44}]); }
}
""",
        encoding="utf-8",
    )
    (fixture / "TestScreensaver.qml").write_text(
        """import QtQuick 2.15
import "."
Item {
    width: 720; height: 1280
    property bool passed: false
    property string failure: ""
    function check(ok, message) { if (!ok && !failure) failure = message; }
    function findByName(item, name) {
        if (item.objectName === name) return item;
        for (var i=0; i<item.children.length; i++) {
            var found=findByName(item.children[i],name);
            if(found) return found;
        }
        return null;
    }
    Screensaver { id: ss; anchors.fill: parent; weatherEntity: "weather.test" }
    ClockReadout { id: clock; opacity: 0; width: 312; preferredSize: 58; now: new Date(2026,11,28,12,59,59) }
    Component.onCompleted: Qt.callLater(run)
    function run() {
        Theme.configure(Ha.env, function(url) { return Ha.readUrl(url); });
        check(Theme.custom && Theme.mode === "light", "theme did not load");
        check(clock.timeText === "12:59" && clock.secondsText === ":59" && clock.periodText === "PM", "desktop clock fields");
        check(clock.fit <= 1 && clock.stackPixels === clock.mainPixels * 0.38 && clock.height > 0, "clock fit");
        clock.now = new Date(2026,11,29,0,0,0);
        check(clock.timeText === "12:00" && clock.secondsText === ":00" && clock.periodText === "AM", "midnight clock");
        Ha.statesLoaded();
        ss.active = true;
        check(!ss.hasPhoto && ss.displayText === Theme.text && ss.color === Theme.bg, "solid light fallback");
        check(ss.validWeather && ss.validLowHigh && ss.effectMode === "off", "weather settings");
        Theme.mode = "dark";
        check(ss.color === Theme.bg && ss.displayText === Theme.text, "live dark fallback");
        ss.active = false;
        Ha.photoPath = Qt.resolvedUrl("test.ppm").toString().replace("file://", "");
        ss.active = true;
        ready.start();
    }
    Timer {
        id: ready; interval: 1400
        onTriggered: {
            clock.now = new Date(2026,11,28,12,59,59);
            var row = clock.children[1]; var minute = row.children[0]; var stack = row.children[1]; stack.forceLayout();
        check(stack.x + stack.width <= clock.width + 2, "noon stack fits available rail");
        check(Math.abs(minute.y + minute.baselineOffset - (stack.y + stack.children[1].y + stack.children[1].baselineOffset)) < 2, "period baseline");
            check(ss.hasPhoto, "white test photo not decoded");
            check(Qt.colorEqual(ss.displayText, ss.photoPalette.text), "photo foreground");
            Theme.mode = "light";
            check(Qt.colorEqual(ss.displayText, ss.photoPalette.text), "photo retains contrast in light mode");
            check(Theme.weatherAsset("sun", "dark").indexOf("dark-sun.png") > 0, "dark photo artwork");
            Ha.states["weather.test"] = {state:"unknown", attributes:{temperature:63}};
            Ha.entityUpdated("weather.test"); check(!ss.validWeather, "unavailable weather hidden");
            ss.active=false; check(!ss.hasPhoto, "photo freed on wake");
            Ha.photoPath=""; Ha.env += "\\nSCREENSAVER_WEATHER=0"; ss.active=true;
            check(!ss.showWeather && !ss.validWeather && !ss.hasPhoto, "weather disabled");
            ss.active=false;
            Ha.env = "KIOSK_THEME=harborline\\nWEATHER_FX=full\\nSCREENSAVER_NWS_ENTITY=sensor.alerts\\nSCREENSAVER_LIGHTNING_TIME=sensor.last_strike\\nSCREENSAVER_LIGHTNING_DISTANCE=sensor.strike_distance\\nSCREENSAVER_STATION_ONLINE=binary_sensor.station_online";
            Ha.states["weather.test"] = {state:"partlycloudy",attributes:{temperature:63.4}};
            var alert = {ID:"flood",Event:"Flood Watch",Status:"Actual",Severity:"Severe",Certainty:"Possible",
                Onset:"2026-12-27T13:00:00-05:00",Expires:"2026-12-27T07:00:00-05:00",Ends:"2026-12-28T07:00:00-05:00"};
            Ha.states["sensor.alerts"] = {state:"1",attributes:{Alerts:[alert]}};
            Ha.states["sensor.last_strike"] = {state:"2026-12-27T12:45:00-05:00"};
            Ha.states["sensor.strike_distance"] = {state:"4.2",attributes:{unit_of_measurement:"mi"}};
            Ha.states["binary_sensor.station_online"] = {state:"on"};
            ss.active=true;
            ss.now=new Date("2026-12-27T12:59:59-05:00");
            check(ss.alertRowsData.length===1 && ss.alertRowsData[0].title==="Lightning Nearby","future watch suppressed while lightning visible");
            ss.now=new Date("2026-12-27T13:00:00-05:00");
            check(ss.alertRowsData.length===2 && ss.alertRowsData[0].title==="Flood Watch","watch starts on existing clock tick");
            check(ss.endLabel(ss.alertRowsData[0].end)==="Until Mon 7:00 AM","hazard end local day and time");
            check(ss.alertRowsData[1].detail==="4.2 mi","unit-aware lightning detail");
            var weather=findByName(ss,"screensaverWeather"), temp=findByName(ss,"screensaverTemperature");
            var renderedClock=findByName(ss,"screensaverClock"), rows=findByName(ss,"screensaverAlerts");
            check(temp.text==="63.4°","current temperature one decimal");
            check(renderedClock.y===24*Theme.u && renderedClock.dateSize===15,"large top clock and date");
            check(weather.y+weather.height===ss.height-24*Theme.u,"weather bottom rail inset");
            check(rows.y>renderedClock.y+renderedClock.timeBaseline,"alerts below baseline");
            Ha.connected=false;
            check(ss.alertRowsData.length===0,"disconnect clears stale alerts");
            Ha.connected=true;
            Ha.entityUpdated("sensor.alerts");
            check(ss.alertRowsData.length===0,"reconnect does not replay cached alerts");
            Ha.statesLoaded();
            check(ss.alertRowsData.length===2,"reconnect reads current HA state");
            ss.now=new Date("2026-12-27T13:15:00-05:00");
            check(ss.alertRowsData.length===1,"lightning ages exactly 30 min");
            ss.now=new Date("2026-12-28T07:00:00-05:00");
            check(ss.alertRowsData.length===0,"watch removed on hazard end");
            ss.now=new Date("2026-12-27T13:00:00-05:00");
            Ha.states["sensor.alerts"]={state:"0",attributes:{Alerts:[]}};
            Ha.entityUpdated("sensor.alerts");
            check(ss.alertRowsData.length===1 && ss.alertRowsData[0].title==="Lightning Nearby","clear state removes official alert only");
            Ha.states["binary_sensor.station_online"]={state:"off"};
            Ha.entityUpdated("binary_sensor.station_online");
            check(ss.alertRowsData.length===0,"station unavailable suppresses lightning");
            ss.active=false;
            check(ss.alertRowsData.length===0,"wake clears cached rows");
            Theme.configure("", function(url) { return ""; });
            check(!Theme.custom && Qt.colorEqual(ss.color,"black"), "stock default preserved");
            passed=true;
        }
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
app=QGuiApplication([]); engine=QQmlEngine()
component=QQmlComponent(engine,QUrl.fromLocalFile(sys.argv[1])); obj=component.create()
assert obj is not None, [e.toString() for e in component.errors()]
def done():
    assert obj.property('passed'), 'Qt test did not finish'
    assert not obj.property('failure'), obj.property('failure')
    app.exit(0)
QTimer.singleShot(2200,done); sys.exit(app.exec_())
"""
    env = {
        **os.environ,
        "QT_QPA_PLATFORM": "offscreen",
        "QT_QUICK_BACKEND": "software",
        "QML_XHR_ALLOW_FILE_READ": "1",
        "TZ": "America/New_York",
    }
    result = subprocess.run(  # noqa: S603
        [sys.executable, "-c", runner, str(fixture / "TestScreensaver.qml")],
        env=env,
        capture_output=True,
        text=True,
        timeout=15,
    )
    assert result.returncode == 0, result.stdout + result.stderr


def test_native_screensaver_alert_projection_and_art_envelopes() -> None:
    node = shutil.which("node")
    if not node:
        pytest.skip("Node is required for the pure native JavaScript tests")
    result = subprocess.run(  # noqa: S603
        [node, str(ROOT / "tests/test_native_screensaver.js")],
        capture_output=True,
        text=True,
        timeout=15,
    )
    assert result.returncode == 0, result.stdout + result.stderr
