"""Verify actual Qt5 component rendering and live updates using a synthetic HA cache."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent


def test_weather_projection_node() -> None:
    node = shutil.which("node")
    if not node:
        pytest.skip("node is required")
    subprocess.run([node, str(ROOT / "tests/test_room_weather.js")], check=True)  # noqa: S603


def test_native_room_weather(tmp_path: Path) -> None:
    pytest.importorskip("PyQt5.QtQml")
    fixture = tmp_path / "native"
    shutil.copytree(ROOT / "native", fixture)
    (fixture / "Ha.qml").write_text(
        """pragma Singleton
import QtQuick 2.15
Item {
    property bool connected: true
    property bool statesReady: true
    property bool loaded: true
    property int freshRev: 0
    property var _seen: ({})
    property var states: ({
        "weather.test": {state:"rainy",attributes:{temperature:56.8,temperature_unit:"°F",humidity:96,dew_point:55,wind_speed:7.4,wind_bearing:225,wind_speed_unit:"mph"}},
        "sensor.pressure": {state:"29.72",attributes:{unit_of_measurement:"inHg"}},
        "sensor.trend":{state:"falling"},
        "sensor.rain":{state:"0.23",attributes:{unit_of_measurement:"in/h"}},
        "sensor.today":{state:"0.44",attributes:{unit_of_measurement:"in"}},
        "sensor.intensity":{state:"moderate"}
    })
    property int historyCalls:0
    property int forecastCalls:0
    signal entityUpdated(string id)
    signal statesLoaded()
    function entityFresh(id) { return !!_seen[id]; }
    function get(id) { _seen[id]=true; return states[id] || null; }
    function readUrl(url) {var r=new XMLHttpRequest();r.open("GET",url,false);r.send();return r.responseText;}
    function getForecast(id,p,callback) {
        forecastCalls++;
        var now=new Date("2026-12-29T12:00:00Z").getTime(), out=[];
        for(var i=0;i<(p==="hourly"?24:7);i++) out.push({datetime:new Date(now+i*(p==="hourly"?3600000:86400000)).toISOString(),temperature:61,templow:49,condition:"rainy",precipitation_probability:40});
        callback(out);
    }
    function send(msg,cb){
        historyCalls++;
        if(msg.type!=="history/history_during_period")throw Error("Unexpected request");
        var start=new Date(msg.start_time).getTime(),end=new Date(msg.end_time).getTime(),out={};
        out[msg.entity_ids[0]]=[{state:"29.92",last_updated:new Date(start).toISOString(),attributes:{unit_of_measurement:"inHg"}},
        {state:"29.82",last_updated:new Date((start+end)/2).toISOString(),attributes:{unit_of_measurement:"inHg"}},
        {state:"29.72",last_updated:new Date(end).toISOString(),attributes:{unit_of_measurement:"inHg"}}];
        cb({success:true,result:out});return historyCalls;
    }
}
""",
        encoding="utf-8",
    )
    (fixture / "TestRoomWeather.qml").write_text(
        """import QtQuick 2.15
import "."
Item {
    id:root; width:720;height:1280
    property bool passed:false
    property string failure:""
    property var weatherContext:({weather:"weather.test",weatherSensors:{pressure:"sensor.pressure",pressureTrend:"sensor.trend",rainRate:"sensor.rain",rainToday:"sensor.today",rainIntensity:"sensor.intensity"}})
    function check(ok,msg){if(!ok&&!failure)failure=msg;}
    function find(item,name){if(item.objectName===name)return item;for(var i=0;i<item.children.length;i++){var v=find(item.children[i],name);if(v)return v;}return null;}
    RoomWeatherPage {id:weather;x:32;width:656;context:root.weatherContext;now:new Date("2026-12-29T12:00:00Z");active:false;}
    RoomWeatherGlance {id:glance;x:32;width:656;context:root.weatherContext;now:weather.now;active:false;visible:false}
    Component.onCompleted:Qt.callLater(run)
    function run(){
        Theme.configure("KIOSK_THEME=harborline\\nKIOSK_THEME_MODE=light",function(url){return Ha.readUrl(url);});
        weather.active=true;
        check(weather.snapshot.temperature.value===56.8,"temperature from HA");
        check(weather.snapshot.wind==="7.4 mph SW","wind units and compass");
        check(weather.snapshot.rainText==="Moderate Rain · 0.23 in/h · 0.44 in Today","rain intensity and accumulation");
        check(weather.snapshot.pressureTrend==="↓","pressure trend arrow");
        check(Ha.historyCalls>0,"read-only recorder history request sent");
        check(find(weather,"roomWeatherSparkline").visible,"sparkline visible");
        check(find(weather,"roomWeatherTemperature").text==="56.8","one decimal temperature render");
        Theme.mode="dark";
        Ha.states["sensor.trend"].state="steady";Ha.entityUpdated("sensor.trend");
        check(weather.snapshot.pressureTrend==="→","live trend changes");
        Ha.connected=false;Ha.loaded=false;
        check(weather.snapshot.temperature.value===null,"disconnect suppresses stale values");
        Ha.connected=true;
        check(weather.snapshot.temperature.value===null,"auth alone does not revive stale values");
        for(var k in Ha.states)Ha._seen[k]=true;
        Ha.loaded=true;Ha.statesLoaded();
        check(weather.snapshot.temperature.value===56.8,"fresh states restored");
        weather.active=false;glance.visible=true;glance.active=true;
        check(glance.snapshot.temperature.value===56.8,"glance live HA data");
        check(glance.highLow.temperature===61,"glance real daily data");
        passed=failure==="";
    }
}
""",
        encoding="utf-8",
    )
    env = dict(
        os.environ,
        QT_QPA_PLATFORM="offscreen",
        QT_QUICK_BACKEND="software",
        QML_XHR_ALLOW_FILE_READ="1",
    )
    code = """
import sys
from PyQt5.QtCore import QUrl,QTimer
from PyQt5.QtGui import QGuiApplication
from PyQt5.QtQml import QQmlEngine, QQmlComponent
app=QGuiApplication([])
engine=QQmlEngine()
component=QQmlComponent(engine,QUrl.fromLocalFile(sys.argv[1]))
obj=component.create()
assert obj is not None, [e.toString() for e in component.errors()]
def conclusion():
    assert obj.property("passed"), obj.property("failure")
    app.exit(0)
QTimer.singleShot(1500,conclusion)
sys.exit(app.exec_())
"""
    run = subprocess.run(  # noqa: S603
        [sys.executable, "-c", code, str(fixture / "TestRoomWeather.qml")],
        env=env,
        text=True,
        capture_output=True,
        timeout=20,
    )
    assert run.returncode == 0, run.stdout + run.stderr
