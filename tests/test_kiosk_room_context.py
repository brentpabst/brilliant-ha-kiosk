"""Native room scoping, validation and real Qt5 reconnect lifecycle."""

from __future__ import annotations

import os
import runpy
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
PARSE_ENV = runpy.run_path(str(ROOT / "kiosk" / "ha-kiosk-setup"))["parse_env"]


@pytest.mark.parametrize(
    "setting",
    [
        "ROOM_UI=1",
        "ROOM_AREA=Guest Room",
        "ROOM_PANEL_DEVICE=abc123",
        "ROOM_FLOOR=second_floor",
        "ROOM_EXTRA_ENTITIES=light.hall,fan.ceiling",
        "ROOM_EXCLUDE_ENTITIES=",
        "ROOM_EXCLUDE_ENTITIES=light.hall, fan.ceiling, switch.task",
        "ROOM_PRIMARY_CLIMATE=climate.main",
        "ROOM_FLOOR_CLIMATE=upper=climate.main,lower=climate.basement",
        "ROOM_LOCAL_CLIMATE=climate.room",
        "ROOM_ACTIVITY=select.room_active",
        "ROOM_TEMPERATURE=sensor.temperature",
        "ROOM_VENTS=cover.vent,sensor.position",
        "ROOM_WEATHER_ENTITY=weather.home",
        "ROOM_WEATHER_STATION=sensor.station_temp",
        "ROOM_WEATHER_SENSORS=forecastOutlook=sensor.summary",
        "ROOM_WEATHER_SENSORS=temperature=sensor.temp,stationOnline=binary_sensor.online",
    ],
)
def test_room_config_valid(setting: str) -> None:
    _, errors = PARSE_ENV(setting)
    assert not errors


@pytest.mark.parametrize(
    "setting",
    [
        "ROOM_UI=maybe",
        "ROOM_AREA=../secret",
        "ROOM_PANEL_DEVICE=https://example.test",
        "ROOM_EXTRA_ENTITIES=lock.door",
        "ROOM_EXTRA_ENTITIES=light.one,",
        "ROOM_EXCLUDE_ENTITIES=lock.door",
        "ROOM_EXCLUDE_ENTITIES=light.one,",
        "ROOM_EXCLUDE_ENTITIES=light.one,not_an_entity",
        "ROOM_EXCLUDE_ENTITIES=light.*",
        "ROOM_PRIMARY_CLIMATE=sensor.not_climate",
        "ROOM_FLOOR_CLIMATE=upper=sensor.not_climate",
        "ROOM_FLOOR_CLIMATE=upper=climate.a,upper=climate.b",
        "ROOM_ACTIVITY=light.active",
        "ROOM_TEMPERATURE=climate.room",
        "ROOM_VENTS=lock.door",
        "ROOM_WEATHER_ENTITY=sensor.weather",
        "ROOM_WEATHER_STATION=weather.home",
        "ROOM_WEATHER_SENSORS=forecastOutlook=binary_sensor.status",
        "ROOM_WEATHER_SENSORS=unknown=sensor.a",
        "ROOM_WEATHER_SENSORS=temperature=light.one",
    ],
)
def test_room_config_invalid(setting: str) -> None:
    _, errors = PARSE_ENV(setting)
    assert errors


def test_room_context_projection() -> None:
    node = shutil.which("node")
    if not node:
        pytest.skip("Node is required for the native JavaScript projection tests")
    result = subprocess.run(  # noqa: S603
        [node, str(ROOT / "tests/test_native_room_context.js")],
        capture_output=True,
        text=True,
        timeout=15,
    )
    assert result.returncode == 0, result.stdout + result.stderr


def test_native_room_registry_reconnect(tmp_path: Path) -> None:
    pytest.importorskip("PyQt5.QtQml")
    fixture = tmp_path / "native"
    fixture.mkdir()
    for file in ("RoomContext.qml", "RoomContext.js"):
        shutil.copy(ROOT / "native" / file, fixture)
    (fixture / "qmldir").write_text("singleton Ha 1.0 Ha.qml\n", encoding="utf-8")
    (fixture / "Ha.qml").write_text(
        """pragma Singleton
import QtQuick 2.15
Item {
    property bool connected: false
    property bool statesReady: false
    property bool loaded: false
    property int freshRev: 0
    property int calls: 0
    property int watches: 0
    property bool denied: false
    property bool moved: false
    property var _seen: ({})
    property var states: ({"light.room":{state:"on",attributes:{friendly_name:"Den Lamp"}},
                           "light.hall":{state:"on",attributes:{friendly_name:"Hall Entry"}}})
    signal entityUpdated(string id)
    signal statesLoaded()
    signal roomRegistryUpdated()
    signal allLoaded()
    function entityFresh(id){return !!_seen[id];}
    function markAllFresh(){for(var k in states)_seen[k]=true;loaded=true;allLoaded();}
    function get(id){return states[id]||null;}
    function readFile(path){return "";}
    function watchRoomRegistry(){watches++;}
    function send(req,cb){
        calls++;
        var data={
            "config/area_registry/list":[{area_id:"den",name:"Den"}],
            "config/device_registry/list":[{id:"panel",area_id:"den"}],
            "config/floor_registry/list":[],
            "get_config":{unit_system:{temperature:"°F"}},
            "config/entity_registry/list_for_display":{entities:[{ei:"light.room",ai:moved?"hall":"den",di:"panel",pl:"mqtt"},
                {ei:"light.hall",ai:"hall",di:"panel",pl:"mqtt"}]}
        };
        Qt.callLater(function(){
            if (denied) cb({success:false});
            else cb({success:true,result:data[req.type]});
        });
        return calls;
    }
}""",
        encoding="utf-8",
    )
    (fixture / "Test.qml").write_text(
        """import QtQuick 2.15
import "."
Item {
    property bool passed:false
    property string failure:""
    function check(ok,msg){if(!ok && !failure)failure=msg;}
    RoomContext {id:context;env:"ROOM_UI=0"}
    Component.onCompleted: Qt.callLater(run)
    function run(){
        Ha.connected=true; Ha.statesReady=true; Ha.statesLoaded();
        check(Ha.calls===0 && Ha.watches===0 && !context.context.enabled,"Legacy layout fetched registry");
        context.env="ROOM_UI=1\\nROOM_AREA=den\\nROOM_EXTRA_ENTITIES=light.hall\\nLOAD_ENTITY=light.room";
        check(!context.context.ready,"Premature context");
        Ha.markAllFresh();
        check(!context.context.ready,"Still waiting for all entities before registry fetch");
        step.start();
    }
    Timer {
        id:step; interval:150
        onTriggered:{
            var c=context.context;
            check(c.ready && c.areaId==="den" && c.temperatureUnit==="°F","Registry projection failed");
            check(c.controls.length===2 && c.controls.some(function(x){return x.entity==="light.room";}) && c.controls.some(function(x){return x.entity==="light.hall";}),"Area precedence and explicit extra");
            Ha.roomRegistryUpdated(); Ha.roomRegistryUpdated(); Ha.roomRegistryUpdated();
            check(context.context===c && context.context.ready,"Registry burst cleared the visible layout");
            check(context.registryRefreshing,"Registry burst did not inhibit commands");
            burst.start();
        }
    }
    Timer {
        id:burst; interval:500
        onTriggered:{
            var c=context.context;
            check(c.ready && !context.registryRefreshing && Ha.calls===10,"Registry burst did not coalesce to one refresh");
            Ha.moved=true; Ha.roomRegistryUpdated();
            check(context.context===c && context.registryRefreshing,"Membership change did not hold read-only projection");
            moved.start();
        }
    }
    Timer {
        id:moved; interval:500
        onTriggered:{
            var c=context.context;
            check(c.ready && !context.registryRefreshing && !c.controls.some(function(x){return x.entity==="light.room";}),"Moved member remained in room");
            Ha.moved=false; Ha.roomRegistryUpdated(); restored.start();
        }
    }
    Timer {
        id:restored; interval:500
        onTriggered:{
            var c=context.context;
            var originalTitle=c.controls.filter(function(x){return x.entity==="light.room";})[0].title;
            context.localLoad={available:true,wired:true,entity:"light.room",name:"Wired Lamp",dims:true};
            Ha.connected=false; Ha.statesReady=false;
            check(!context.context.ready && context.context.controls.length===1 && context.context.controls[0].entity==="light.room","Only the configured verified local load survives");
            check(context.context.controls[0].title===originalTitle,"Verified local descriptor retained");
            context.localLoad={available:false,wired:true,entity:"light.room",name:"Wired Lamp"};
            check(context.context.controls.length===0,"Unconfirmed physical output must not show controls");
            context.localLoad={available:true,wired:true,entity:"light.hall",name:"Unrelated load"};
            check(context.context.controls.length===0,"Different physical identity must not show controls");
            context.localLoad={available:true,wired:true,entity:"light.room",name:"Wired Lamp",dims:true};
            check(context.context.controls.length===1,"Confirmed local output can recover offline");
            Ha._seen=({}); Ha.connected=true; Ha.entityUpdated("light.room");
            check(!context.context.ready,"Reconnect used stale state");
            Ha.markAllFresh();
            check(!context.context.ready,"Stale cached entity must not enable controls until fresh");
            Ha.denied=true; Ha.statesReady=true; Ha.statesLoaded(); Ha.markAllFresh();
            step2.start();
        }
    }
    Timer {
        id:step2; interval:150
        onTriggered:{
            var c=context.context;
            check(c.ready && c.registryStatus==="limited","Registry denial did not settle");
            check(c.controls.length===2 && c.controls.some(function(x){return x.entity==="light.hall";}) && c.controls.some(function(x){return x.entity==="light.room";}),"Registry denial widened scope beyond explicit or locally confirmed output");
            Ha.denied=false;
            context.env += "\\nROOM_EXCLUDE_ENTITIES=light.room,light.hall";
            excluded.start();
        }
    }
    Timer {
        id:excluded; interval:150
        onTriggered:{
            check(context.context.ready && context.context.controls.length===0,"Exclusion did not win over discovery, extra or verified local load");
            Ha.roomRegistryUpdated();
            excludedRefresh.start();
        }
    }
    Timer {
        id:excludedRefresh; interval:500
        onTriggered:{
            check(context.context.ready && context.context.controls.length===0,"Registry refresh restored an excluded control");
            Ha.connected=false; Ha.statesReady=false;
            check(!context.context.ready && context.context.controls.length===0,"Offline fallback restored an excluded control");
            check(context.localLoad.available && context.localLoad.wired,"Exclusion mutated local bridge confirmation");
            context.env="ROOM_UI=1\\nROOM_AREA=den\\nLOAD_ENTITY=light.room";
            check(context.context.controls.length===1 && context.context.controls[0].entity==="light.room","Removing exclusion did not recover verified local control");
            context.env="ROOM_UI=0";
            check(!context.context.enabled && context.context.controls.length===0,"Opt-out did not clear controls");
            passed=true;
        }
    }
}""",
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
    assert obj.property('passed'), 'Qt lifecycle did not finish'
    assert not obj.property('failure'), obj.property('failure')
    app.exit(0)
QTimer.singleShot(3500,done); sys.exit(app.exec_())
"""
    result = subprocess.run(  # noqa: S603
        [sys.executable, "-c", runner, str(fixture / "Test.qml")],
        env={**os.environ, "QT_QPA_PLATFORM": "offscreen", "QT_QUICK_BACKEND": "software"},
        capture_output=True,
        text=True,
        timeout=15,
    )
    assert result.returncode == 0, result.stdout + result.stderr
