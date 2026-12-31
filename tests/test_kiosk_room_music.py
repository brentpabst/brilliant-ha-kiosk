"""Real Qt5 contract for the room-first player, with a synthetic HA service endpoint."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent


def test_room_music_model_js() -> None:
    node = shutil.which("node")
    if not node:
        pytest.skip("node unavailable")
    subprocess.run([node, str(ROOT / "tests/test_room_music.js")], check=True)  # noqa: S603


def test_room_music_qt(tmp_path: Path) -> None:
    pytest.importorskip("PyQt5.QtQml")
    fixture = tmp_path / "native"
    shutil.copytree(ROOT / "native", fixture)
    (fixture / "Ha.qml").write_text(
        """pragma Singleton
import QtQuick 2.15
Item {
    property string baseUrl:""
    property bool connected:true
    property bool statesReady:true
    property bool loaded:true
    property int freshRev:0
    property var _seen:({})
    property var states: ({})
    property var calls:[]
    property int browseCount:0
    signal statesLoaded()
    signal entityUpdated(string id)
    function entityFresh(id){return !!_seen[id]}
    function get(id){_seen[id]=true;return states[id]||null}
    function readUrl(url){var x=new XMLHttpRequest();x.open("GET",url,false);x.send();return x.responseText}
    function callService(domain,service,data,id){calls=calls.concat([{domain:domain,service:service,data:data,id:id}]);return calls.length}
    function send(msg,cb) {
        browseCount++;
        var response={success:true,result:{children:[{can_play:true,title:"Radio",media_content_id:"radio",media_content_type:"music"}]}};
        cb(response);
        return browseCount;
    }
}
""",
        encoding="utf-8",
    )
    (fixture / "Panel.qml").write_text(
        """pragma Singleton
import QtQuick 2.15
QtObject { property bool multi:false }
""",
        encoding="utf-8",
    )
    (fixture / "TestRoomMusic.qml").write_text(
        """import QtQuick 2.15
import "."
Item {
    id:root; width:720;height:1280
    property bool passed:false
    property string failure:""
    property var ctx:({music:"media_player.room",musicName:"Room",mediaPlayers:[{entity:"media_player.neighbor",name:"Neighbor"}]})
    function check(ok,message){if(!ok&&!failure)failure=message}
    function child(item,name){
        if(item.objectName===name)return item;
        for(var i=0;i<item.children.length;i++){
            var found=child(item.children[i],name);if(found)return found;
        }
        return null;
    }
    RoomMusicPage{id:page;width:688;context:root.ctx;active:true}
    RoomMusicGlance{id:glance;width:688;context:root.ctx;active:false;y:page.height}
    Component.onCompleted:Qt.callLater(run)
    function run(){
        Theme.configure("KIOSK_THEME=harborline\\nKIOSK_THEME_MODE=light",function(url){return Ha.readUrl(url)});
        var f=1+4+8+16+32+512+2048+16384+131072+524288;
        Ha.states={"media_player.room":{state:"playing",attributes:{supported_features:f,media_title:"Evening Music",volume_level:.34,group_members:["media_player.room","media_player.neighbor"],source_list:["Line in","Radio"],source:"Radio",media_duration:222,media_position:84}},
            "media_player.neighbor":{state:"playing",attributes:{supported_features:f,volume_level:.25}},
            "media_player.other":{state:"playing",attributes:{supported_features:f,volume_level:.9}}};
        for(var k in Ha.states)Ha._seen[k]=true;
        Ha.statesLoaded();
        glance.active=true;
        check(page.snapshot.playing&&glance.snapshot.playing,"playing state loaded");
        check(page.snapshot.players.length===2&&page.snapshot.players[1].joined,"scoped group membership");
        check(page.height>0&&glance.height>0,"real component layout");
        check(Ha.browseCount===1,"only full tab loads favorites");
        finish.start();
    }
    Timer{ id:finish;interval:250;onTriggered:{
        var control=child(page,"musicPage_toggle");
        check(control!==null,"transport delegate rendered");
        if(control)control.clicked(null);
        check(Ha.calls.length===1&&Ha.calls[0].service==="media_pause"&&Ha.calls[0].id==="media_player.room","transport targets local player");
        var group=child(page,"roomGroup_1");
        check(group!==null,"group delegate rendered");
        if(group)group.clicked(null);
        check(Ha.calls.length===2&&Ha.calls[1].service==="unjoin"&&Ha.calls[1].id==="media_player.neighbor","group targets only joined compatible room");
        var height=page.height;
        page.commandsAllowed=false; glance.commandsAllowed=false;
        var glanceControl=child(glance,"musicGlance_toggle");
        check(page.snapshot.available&&glance.snapshot.available&&page.height===height,"registry refresh retained read-only music");
        check(!control.enabled&&!group.enabled&&glanceControl&&!glanceControl.enabled,"registry refresh disabled music controls");
        control.clicked(null);group.clicked(null);if(glanceControl)glanceControl.clicked(null);
        check(Ha.calls.length===2,"stale music commands blocked at dispatch");
        page.commandsAllowed=true; glance.commandsAllowed=true;
        check(control.enabled&&group.enabled&&glanceControl.enabled,"music controls re-enabled");
        Theme.mode="dark";
        check(page.snapshot.title==="Evening Music","light/dark state retains title");
        Ha.loaded=false;
        Ha.connected=false;
        check(!page.snapshot.available&&!glance.snapshot.available,"disconnect clears controls");
        Ha.connected=true;
        check(!page.snapshot.available,"reconnect before state refresh stays unavailable");
        Ha.loaded=true;
        for(var k in Ha.states)Ha._seen[k]=true;
        Ha.statesLoaded();
        check(page.snapshot.available,"fresh state restores controls");
        glance.active=false;
        page.active=false;
        var count=Ha.calls.length;
        if(control)control.clicked(null);
        check(Ha.calls.length===count,"hidden page cannot dispatch");
        passed=true;
    }}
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
QTimer.singleShot(1100,done); sys.exit(app.exec_())
"""
    result = subprocess.run(  # noqa: S603
        [sys.executable, "-c", runner, str(fixture / "TestRoomMusic.qml")],
        env={**os.environ, "QT_QPA_PLATFORM": "offscreen", "QT_QUICK_BACKEND": "software"},
        capture_output=True,
        text=True,
        timeout=12,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
