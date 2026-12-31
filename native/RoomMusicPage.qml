// Room-first Music tab: this room is always the playback anchor.
// Cross-room controls are restricted to registry-approved compatible Sonos members.
import QtQuick 2.15
import "."

Column {
    id:root
    property var context: ({})
    property bool active: false
    property bool commandsAllowed: true
    readonly property var snapshot: musicModel.snapshot
    spacing:Theme.gap
    RoomMusicModel { id:musicModel;context:root.context;active:root.active;commandsAllowed:root.commandsAllowed;browse:true }

    component PanelCard: Rectangle {
        default property alias contents:body.data
        property real itemGap:9*Theme.u
        width:parent.width;height:body.height+2*Theme.pad
        color:Theme.card;radius:Theme.radius;border.color:Theme.border;border.width:1
        Column {id:body;x:Theme.pad;y:Theme.pad;width:parent.width-2*Theme.pad;spacing:parent.itemGap}
    }
    component Header: Label {
        size:12;color:Theme.textDim;font.weight:Font.DemiBold;font.letterSpacing:Theme.u*.65
    }
    component Divider: Rectangle {width:parent.width;height:1;color:Theme.border}
    PanelCard {
        Header {text:"NOW PLAYING"}
        Item {
            width:parent.width;height:68*Theme.u+Theme.grow(32)
            Rectangle {
                width:68*Theme.u;height:width;radius:Theme.controlRadius;color:Theme.blueSoft;clip:true
                Image {id:mainArt;anchors.fill:parent;asynchronous:true;fillMode:Image.PreserveAspectCrop;
                    visible:status===Image.Ready;sourceSize.width:width;sourceSize.height:height
                    source:root.active?musicModel.picture(root.snapshot.picture):""}
                Icon {anchors.centerIn:parent;name:"music-note";size:34;color:Theme.info;visible:mainArt.status!==Image.Ready}
            }
            Column {
                x:80*Theme.u;width:parent.width-x;anchors.verticalCenter:parent.verticalCenter;spacing:3*Theme.u
                Label {text:root.snapshot.title;size:21;font.family:Theme.displayFont;width:parent.width;textFormat:Text.PlainText}
                Label {text:root.snapshot.artist||root.snapshot.source;size:13;color:Theme.textDim;visible:text!=="";width:parent.width;textFormat:Text.PlainText}
                Label {text:root.snapshot.groupLabel;size:12;color:Theme.info;visible:text!=="";width:parent.width;textFormat:Text.PlainText}
            }
        }
        Item {
            width:parent.width;height:18*Theme.u;visible:root.snapshot.duration>0&&root.snapshot.position!==null
            Label {id:elapsed;anchors{left:parent.left;verticalCenter:parent.verticalCenter}text:musicModel.time(root.snapshot.position);size:11;color:Theme.textDim}
            Label {id:duration;anchors{right:parent.right;verticalCenter:parent.verticalCenter}text:musicModel.time(root.snapshot.duration);size:11;color:Theme.textDim}
            Rectangle {anchors{left:elapsed.right;right:duration.left;verticalCenter:parent.verticalCenter;margins:8*Theme.u}height:4*Theme.u;radius:height/2;color:Theme.track
                Rectangle {width:parent.width*(root.snapshot.duration>0?root.snapshot.position/root.snapshot.duration:0);height:parent.height;radius:height/2;color:Theme.blue}
            }
        }
        Row {
            anchors.horizontalCenter:parent.horizontalCenter;spacing:12*Theme.u
            Repeater {
                model:[{icon:"skip-previous",verb:"previous",show:root.snapshot.canPrev},{icon:root.snapshot.playing?"pause":"play",verb:"toggle",show:root.snapshot.canPause||root.snapshot.canPlay,main:true},{icon:"skip-next",verb:"next",show:root.snapshot.canNext}].filter(function(b){return b.show;})
                Item {
                    width:(modelData.main?50:38)*Theme.u;height:50*Theme.u
                    Rectangle {anchors.centerIn:parent;width:parent.width;height:width;radius:width/2;color:Theme.blue;visible:!!modelData.main}
                    Icon {anchors.centerIn:parent;name:modelData.icon;size:modelData.main?28:24;color:modelData.main?Theme.onAccent:Theme.text}
                    MouseArea {objectName:"musicPage_"+modelData.verb;anchors.fill:parent;enabled:root.active&&root.commandsAllowed&&root.snapshot.available
                        onClicked:musicModel.send("transport","",modelData.verb)}
                }
            }
        }
        Row {
            width:parent.width;spacing:8*Theme.u;visible:root.snapshot.volume!==null
            Item {
                width:23*Theme.u;height:33*Theme.u
                Icon {anchors.centerIn:parent;name:root.snapshot.muted?"volume-off":"volume-high";size:23;color:root.snapshot.muted?Theme.red:Theme.textDim}
                MouseArea {anchors.fill:parent;enabled:root.snapshot.canMute&&root.active&&root.commandsAllowed;onClicked:musicModel.send("mute","","")}
            }
            Bar {width:parent.width-31*Theme.u;height:33*Theme.u;value:musicModel.mainVolume();fill:Theme.blue
                enabled:root.active&&root.commandsAllowed&&root.snapshot.available;onCommitted:function(v){musicModel.setMainVolume(v)}}
        }
        Label {width:parent.width;visible:!root.snapshot.available;text:root.snapshot.entity?"The room speaker is offline.":"No room speaker configured.";size:12;color:Theme.textDim;wrapMode:Text.WordWrap}
    }
    PanelCard {
        visible:root.snapshot.canGroup
        itemGap:7*Theme.u
        Header {text:"PLAY IN THESE ROOMS"}
        Repeater {
            model:root.snapshot.players
            Column {
                width:parent.width;spacing:6*Theme.u
                Item {
                    width:parent.width;height:26*Theme.u+Theme.grow(14)
                    Icon {id:roomIcon;name:modelData.joined?"check-circle":"circle-outline";size:20;
                        color:modelData.joined&&modelData.available?Theme.blue:Theme.textDim;anchors.verticalCenter:parent.verticalCenter}
                    Label {anchors{left:roomIcon.right;leftMargin:6*Theme.u;right:roomStatus.left;rightMargin:4*Theme.u;verticalCenter:parent.verticalCenter}
                        text:modelData.name+(modelData.local?" · This Room":"");size:14;textFormat:Text.PlainText}
                    Label {id:roomStatus;anchors{right:parent.right;verticalCenter:parent.verticalCenter}text:modelData.available?"":"Offline";size:11;color:Theme.textDim}
                    MouseArea {objectName:"roomGroup_"+index;anchors.fill:parent;enabled:root.active&&root.commandsAllowed&&modelData.canToggle
                        onClicked:musicModel.send("group",modelData.entity,"")}
                }
                Bar {width:parent.width;height:24*Theme.u;value:modelData.volume===null?0:modelData.volume;fill:Theme.blue
                    visible:modelData.volume!==null;enabled:root.active&&root.commandsAllowed&&modelData.available
                    onCommitted:function(v){musicModel.send("volume",modelData.entity,v)}}
                Divider {visible:index<root.snapshot.players.length-1}
            }
        }
    }
    PanelCard {
        visible:root.snapshot.sources.length>1
        Header {text:"SOURCE"}
        Flow {
            width:parent.width;spacing:5*Theme.u
            Repeater {
                model:root.snapshot.sources
                Rectangle {
                    width:Math.min(parent.width,sourceLabel.implicitWidth+24*Theme.u);height:32*Theme.u+Theme.grow(13);radius:Theme.controlRadius
                    color:modelData===root.snapshot.source?Theme.blueSoft:Theme.track
                    border.color:modelData===root.snapshot.source?Theme.blue:"transparent";border.width:1
                    Label {id:sourceLabel;anchors.centerIn:parent;width:Math.min(implicitWidth,parent.width-10*Theme.u);text:modelData;
                        size:13;color:modelData===root.snapshot.source?Theme.blue:Theme.text;textFormat:Text.PlainText}
                    MouseArea {anchors.fill:parent;enabled:root.active&&root.commandsAllowed&&root.snapshot.available;onClicked:musicModel.send("source","",modelData)}
                }
            }
        }
    }
    PanelCard {
        visible:root.snapshot.canBrowse
        Header {text:"FAVORITES"}
        Label {width:parent.width;visible:musicModel.loading||musicModel.browseMessage!=="";text:musicModel.loading?"Loading favorites…":musicModel.browseMessage;size:12;color:Theme.textDim;wrapMode:Text.WordWrap}
        Repeater {
            model:musicModel.favorites
            Column {
                width:parent.width;spacing:6*Theme.u
                Header {text:String(modelData.title||"Favorites").toUpperCase();visible:musicModel.favorites.length>1||text!=="FAVORITES";width:parent.width;textFormat:Text.PlainText}
                Flow {
                    width:parent.width;spacing:6*Theme.u
                    Repeater {
                        model:modelData.items
                        Rectangle {
                            width:(parent.width-12*Theme.u)/3;height:width+32*Theme.u+Theme.grow(14);radius:Theme.controlRadius;color:Theme.track;clip:true
                            Rectangle {
                                id:favoriteArtBox;x:5*Theme.u;y:5*Theme.u;width:parent.width-10*Theme.u;height:width;radius:Theme.controlRadius;color:Theme.blueSoft;clip:true
                                Image {id:favArt;anchors.fill:parent;asynchronous:true;fillMode:Image.PreserveAspectCrop;sourceSize.width:width;sourceSize.height:height;
                                    source:root.active?musicModel.picture(modelData.thumbnail):"";visible:status===Image.Ready}
                                Icon {anchors.centerIn:parent;size:25;name:"star";color:Theme.blue;visible:favArt.status!==Image.Ready}
                            }
                            Label {anchors{top:favoriteArtBox.bottom;left:parent.left;right:parent.right;margins:4*Theme.u}size:11;
                                text:modelData.title||"Favorite";textFormat:Text.PlainText;horizontalAlignment:Text.AlignHCenter}
                            MouseArea {anchors.fill:parent;enabled:root.active&&root.commandsAllowed&&root.snapshot.available;onClicked:musicModel.send("favorite","",modelData)}
                        }
                    }
                }
            }
        }
    }
}
