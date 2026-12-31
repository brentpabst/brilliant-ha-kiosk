"""Test room-first controls with a real Qt renderer, a read-only synthetic HA cache and mocked commands."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent


def test_room_control_model() -> None:
    node = shutil.which("node")
    if not node:
        pytest.skip("Node is required for the pure JavaScript model tests")
    subprocess.run([node, str(ROOT / "tests/test_room_control_model.js")], check=True, timeout=15)  # noqa: S603


def test_native_room_controls(tmp_path: Path) -> None:
    pytest.importorskip("PyQt5.QtQml")
    fixture = tmp_path / "native"
    shutil.copytree(ROOT / "native", fixture)
    (fixture / "Ha.qml").write_text(
        """pragma Singleton
import QtQuick 2.15
Item {
 property bool connected:true
 property bool statesReady:true
 property bool loaded:true
 property int freshRev:0
 property var _used: ({})
 property var _seen: ({})
 property var states: ({})
 property var calls: []
 signal entityUpdated(string id)
 signal statesLoaded()
 signal callFailed(int id, string message)
 signal callDone(int id)
 function entityFresh(id) { return !!_seen[id]; }
 function _bumpFresh() { freshRev++; }
 function get(id) { _used[id]=true; return states[id]||null }
 function callService(d,s,data,id) {calls=calls.concat([{domain:d,service:s,data:data,entity:id}]);return calls.length;}
 function readUrl(url){var r=new XMLHttpRequest();r.open("GET",url,false);r.send();return r.responseText;}
}
""",
        encoding="utf-8",
    )
    (fixture / "Panel.qml").write_text(
        """pragma Singleton
import QtQuick 2.15
Item {
 property bool available:false
 property bool wired:true
 property string loadEntity:""
 property bool dims:false
 property bool on:false
 property real level:0
 property bool multi:false
 function toggle(){on=!on}
 function setLevel(v){level=v}
}
""",
        encoding="utf-8",
    )
    (fixture / "TestRoomControls.qml").write_text(
        """import QtQuick 2.15
import "."
Item {
 width:720;height:1280
 property bool passed:false
 property string failure:""
 function check(ok,message){if(!ok&&!failure)failure=message}
 function tileFor(item,entity) {if(item.entity===entity)return item;for(var i=0;i<item.children.length;i++){var result=tileFor(item.children[i],entity);if(result)return result;}return null;}
 function labelFor(item,text) {if(item.visible&&item.text===text)return item;for(var i=0;i<item.children.length;i++){var result=labelFor(item.children[i],text);if(result)return result;}return null;}
 function find(item,name) {if(item.objectName===name)return item;for(var i=0;i<item.children.length;i++){var result=find(item.children[i],name);if(result)return result;}return null;}
 property var modelCfg:({ready:true,floor:"2nd Floor",climate:"climate.main",temperatureUnit:"°F",
  controls:[{entity:"light.demo",title:"Fan Light",icon:"ceiling-fan-light",dimmable:true},{entity:"light.fan",title:"Ceiling Fan",icon:"ceiling-fan"},{entity:"light.entry",title:"Entry Light"}],
  roomActivity:"select.room_activity",roomClimate:"climate.room",vents:[{entity:"cover.vent",title:"Vent 1"},{entity:"cover.offline",title:"Vent 2"}],
  airQuality:[{entity:"fan.purifier",title:"Air Purifier",icon:"air-filter"}]})
 RoomClimatePage {id:climate;width:656;context:modelCfg}
 RoomLightingPage {id:lighting;width:656;context:modelCfg;visible:false}
 RoomLightingPage {id:compact;width:656;context:modelCfg;compact:true;visible:false}
 RoomLightingPage {id:peers;width:600;context:({ready:true,controls:[modelCfg.controls[0],{entity:"light.entry",title:"Overhead Ceiling Light",dimmable:true}]});compact:true}
 RoomLightingPage {id:single;width:600;context:({ready:true,controls:[modelCfg.controls[0]]});compact:true}
 RoomLightingPage {id:twoSliders;width:600;context:({ready:true,controls:[modelCfg.controls[0],{entity:"fan.purifier",title:"Ceiling Fan",speedCapable:true}]});compact:true}
 RoomControlTile {id:tile;width:400;entry:modelCfg.controls[0];visible:false}
 RoomControlTile {id:fan;width:210;entry:modelCfg.controls[1];compact:true;visible:false}
 Component.onCompleted:Qt.callLater(run)
 function run() {
    Theme.u=2
    Theme.configure("KIOSK_THEME=harborline\\nKIOSK_THEME_MODE=light",function(u){return Ha.readUrl(u)})
        Ha._seen=({});
        Ha.states = ({
      "climate.main":{state:"heat",attributes:{friendly_name:"Lennox",supported_features:9,current_temperature:74,current_humidity:40,temperature:74,min_temp:60,max_temp:85,target_temp_step:1,hvac_modes:["off","heat","cool","auto"],fan_modes:["auto","on","circulate"],fan_mode:"auto",hvac_action:"idle"}},
      "climate.room":{state:"heat",attributes:{current_temperature:73.2}},
      "select.room_activity":{state:"Active",attributes:{options:["Active","Inactive"]}},
      "cover.vent":{state:"open",attributes:{current_position:100}},
      "cover.offline":{state:"unavailable",attributes:{}},
      "light.demo":{state:"on",attributes:{brightness:191,supported_color_modes:["brightness"]}},
      "light.fan":{state:"on",attributes:{supported_color_modes:["onoff"]}},
      "light.entry":{state:"on",attributes:{brightness:255,supported_color_modes:["brightness"]}},
      "fan.purifier":{state:"on",attributes:{supported_features:1,percentage:50}}
        })
        for(var k in Ha.states)Ha._seen[k]=true;
        Ha._bumpFresh();
        Ha.statesLoaded()
        check(climate.primary==="climate.main","primary device")
    check(climate.setpoints.length===1,"setpoint feature")
    check(climate.formatTemp(climate.ta.current_temperature)==="74.0","one decimal")
    check(compact.selectedControls.length===2 && lighting.selectedControls.length===2,"compact/lighting controls")
    var peer1=tileFor(peers,"light.demo"),peer2=tileFor(peers,"light.entry");
    check(peer1&&peer2&&Math.abs(peer1.width-peer2.width)<1,"peer lights use equal width")
    check(Math.abs(peer1.height-peer2.height)<1,"peer lights share row height")
    check(tileFor(single,"light.demo").width===single.width,"single light fills row")
    check(tileFor(single,"light.demo").height===102*Theme.u,"single short label retains compact height")
    check(tileFor(compact,"light.demo").width>tileFor(compact,"light.fan").width,"dimmer wider than simple fan")
    check(Math.abs(tileFor(twoSliders,"light.demo").width-tileFor(twoSliders,"fan.purifier").width)<1,"two slider controls use equal width")
    var longLabel=labelFor(peer2,"Overhead Ceiling Light"), fullStatus=labelFor(peer2,"On · 100%");
    check(longLabel&&!longLabel.truncated&&longLabel.lineCount<=2,"long peer label fits across two lines")
    check(fullStatus&&!fullStatus.truncated,"peer status shows entire percentage")
    check(longLabel&&fullStatus&&longLabel.parent.height<=longLabel.parent.parent.height,"name and status fit header "+longLabel.parent.height+" vs "+longLabel.parent.parent.height)
    Theme.textScale=1.25
    check(!longLabel.truncated&&!fullStatus.truncated&&longLabel.parent.height<=longLabel.parent.parent.height,"enlarged peer labels retain status")
    Theme.textScale=1.5
    check(!longLabel.truncated&&!fullStatus.truncated&&longLabel.parent.height<=longLabel.parent.parent.height,"largest selectable text size retains labels")
    Theme.textScale=1
    check(tile.canLevel && tile.status==="On · 75%","brightness inside tile")
    check(fan.icon==="ceiling-fan"&&!fan.canLevel,"non-dimmable ceiling fan")
    check(tile.height>fan.height,"bar card layout")
    tile.setLevel(.5)
    check(Ha.calls[0].entity==="light.demo"&&Ha.calls[0].data.brightness_pct===50,"native brightness")
    fan.toggleLoad()
    check(Ha.calls[1].entity==="light.fan"&&Ha.calls[1].service==="toggle","typed fan toggle")
    climate.bump("temperature",1);climate.bump("temperature",1);climate.flush()
    check(Ha.calls[2].entity==="climate.main"&&Ha.calls[2].data.temperature===76,"debounced main thermostat")
    climate.setMode("cool")
    check(Ha.calls[3].entity==="climate.main"&&Ha.calls[3].data.hvac_mode==="cool","primary hvac mode")
    climate.setFanMode("circulate")
    check(Ha.calls[4].data.fan_mode==="circulate","available fan mode")
    climate.toggleActivity()
    check(Ha.calls[5].entity==="select.room_activity"&&Ha.calls[5].data.option==="Inactive","local room activity")
    climate.bump("temperature",1);
    var tileHeight=tile.height;
    tile.commandsAllowed=false;fan.commandsAllowed=false;climate.commandsAllowed=false;
    check(tile.online&&tile.canLevel&&tile.height===tileHeight&&!tile.canToggle,"refresh preserves visible read-only controls");
    check(climate.pendingDelta===0,"registry refresh cancels a pending setpoint");
    tile.setLevel(.75);tile.toggleLoad();fan.toggleLoad();climate.bump("temperature",1);climate.flush();climate.setMode("off");climate.setFanMode("on");climate.toggleActivity();
    check(Ha.calls.length===6,"registry refresh blocked every remote command");
    tile.commandsAllowed=true;fan.commandsAllowed=true;climate.commandsAllowed=true;
    check(tile.canToggle&&climate.pendingDelta===0,"registry refresh restored controls without replaying a command");
    Ha.connected=false;tile.setLevel(.75);fan.toggleLoad();climate.setMode("off")
    check(Ha.calls.length===6,"offline commands blocked")
    check(!tile.online&&!fan.canToggle&&!climate.thermostat,"offline states")
    Ha._seen=({});Ha.statesReady=false;Ha.connected=true;tile.setLevel(.8);climate.setMode("off");check(Ha.calls.length===6,"cached state blocked on reconnect")
    for(var k in Ha.states)Ha._seen[k]=true;Ha._bumpFresh();Ha.statesReady=true;Ha.statesLoaded();check(tile.online,"fresh reconnect restored")
    Ha.connected=true;Panel.available=true;Panel.loadEntity=fan.entity;Panel.dims=false;Panel.on=true
    fan.commandsAllowed=false;Ha.connected=false;fan.toggleLoad();check(!Panel.on,"local bridge retained offline")
    check(Ha.calls.length===6,"offline local bridge never sends an HA call")
    Panel.wired=false;Panel.on=true;fan.toggleLoad();check(Panel.on&&!fan.canToggle,"unknown wired output is blocked")
    check(Ha.calls.length===6,"unconfirmed wired output never sends an HA call")
    Theme.mode="dark";check(Theme.mode==="dark","theme switch")
    passed=!failure;Qt.quit()
 }
}
""",
        encoding="utf-8",
    )
    script = """
import sys
from PyQt5.QtCore import QUrl, QTimer
from PyQt5.QtGui import QGuiApplication
from PyQt5.QtQml import QQmlEngine, QQmlComponent
app=QGuiApplication([])
engine=QQmlEngine()
component=QQmlComponent(engine,QUrl.fromLocalFile(sys.argv[1]))
obj=component.create()
assert obj is not None, [e.toString() for e in component.errors()]
def done():
    assert obj.property("passed"), obj.property("failure")
    app.exit(0)
engine.quit.connect(done)
QTimer.singleShot(10000,done)
sys.exit(app.exec_())
"""
    env = dict(
        os.environ,
        QT_QPA_PLATFORM="offscreen",
        QT_QUICK_BACKEND="software",
        QML_XHR_ALLOW_FILE_READ="1",
    )
    result = subprocess.run(  # noqa: S603
        [sys.executable, "-c", script, str(fixture / "TestRoomControls.qml")],
        env=env,
        text=True,
        capture_output=True,
        timeout=15,
    )
    assert result.returncode == 0, result.stdout + result.stderr
