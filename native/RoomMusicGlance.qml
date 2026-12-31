// Compact music content for the Room contextual card. The parent supplies the card/header.
import QtQuick 2.15
import "."

Column {
    id: root
    property var context: ({})
    property bool active: false
    property bool commandsAllowed: true
    readonly property var snapshot: musicModel.snapshot
    readonly property bool playing: snapshot.playing
    spacing: 5*Theme.u
    RoomMusicModel { id:musicModel; context:root.context; active:root.active;commandsAllowed:root.commandsAllowed }
    Row {
        width:parent.width; spacing:10*Theme.u
        Rectangle {
            width:48*Theme.u;height:width;radius:Theme.controlRadius;color:Theme.blueSoft;clip:true
            Image { id:art; anchors.fill:parent; asynchronous:true; sourceSize.width:width;sourceSize.height:height;
                fillMode:Image.PreserveAspectCrop; source:root.active?musicModel.picture(root.snapshot.picture):"";visible:status===Image.Ready }
            Icon { anchors.centerIn:parent;name:"music-note";size:31;color:Theme.info;visible:art.status!==Image.Ready }
        }
        Column {
            width:parent.width-58*Theme.u;anchors.verticalCenter:parent.verticalCenter;spacing:2*Theme.u
            Label { text:root.snapshot.title;size:21;font.family:Theme.displayFont;width:parent.width; textFormat:Text.PlainText }
            Label { text:root.snapshot.groupLabel || root.snapshot.artist || root.snapshot.source;size:12;color:Theme.info;width:parent.width;visible:text!=="";textFormat:Text.PlainText }
        }
    }
    Row {
        width:parent.width;spacing:6*Theme.u;visible:root.snapshot.volume!==null
        Icon { name:"volume-high";size:20;color:Theme.textDim;anchors.verticalCenter:parent.verticalCenter}
        Bar { width:parent.width-26*Theme.u;height:26*Theme.u;value:musicModel.mainVolume();fill:Theme.blue
            enabled:root.active&&root.commandsAllowed&&root.snapshot.available;onCommitted:function(v){musicModel.setMainVolume(v)} }
    }
    Row {
        anchors.horizontalCenter:parent.horizontalCenter;spacing:10*Theme.u
        Repeater {
            model:[{icon:"skip-previous",verb:"previous",show:root.snapshot.canPrev},
                   {icon:root.snapshot.playing?"pause":"play",verb:"toggle",show:root.snapshot.canPause||root.snapshot.canPlay,main:true},
                   {icon:"skip-next",verb:"next",show:root.snapshot.canNext}].filter(function(b){return b.show;})
            Item {
                width:36*Theme.u;height:36*Theme.u
                Rectangle { anchors.fill:parent;radius:width/2;color:Theme.blue;visible:!!modelData.main }
                Icon { anchors.centerIn:parent;size:24;name:modelData.icon;color:modelData.main?Theme.onAccent:Theme.text }
                MouseArea { objectName:"musicGlance_"+modelData.verb;anchors.fill:parent;enabled:root.active&&root.commandsAllowed&&root.snapshot.available
                    onClicked:musicModel.send("transport","",modelData.verb) }
            }
        }
    }
}
