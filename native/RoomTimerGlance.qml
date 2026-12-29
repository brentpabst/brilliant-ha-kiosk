// Panel-local Wyoming timers: keep the Room context area fixed while allowing extra timers to scroll.
import QtQuick 2.15
import "."
import "AssistTimers.js" as Timers

Flickable {
    id: glance
    property var timers: []
    contentWidth: width; contentHeight: body.height; clip: true
    boundsBehavior:Flickable.StopAtBounds; flickableDirection:Flickable.VerticalFlick
    implicitHeight: Math.min(body.height, 130*Theme.u + Theme.grow(48))
    Column {
        id:body; width:glance.width; spacing:8*Theme.u
        Repeater {
            model:glance.timers
            Column {
                width:body.width; spacing:5*Theme.u
                Rectangle { visible:index>0; width:parent.width; height:1; color:Theme.border }
                Item {
                    width:parent.width; height:Math.max(36*Theme.u, caption.height, counter.height)
                    Rectangle {
                        id:badge; anchors.verticalCenter:parent.verticalCenter; width:36*Theme.u; height:width; radius:width/2
                        color:modelData.active?Theme.blueSoft:Theme.track
                        Icon { anchors.centerIn:parent; name:modelData.active?"timer-outline":"timer-pause-outline"; size:23; color:modelData.active?Theme.blue:Theme.textDim }
                    }
                    Column {
                        id:caption; anchors { left:badge.right; right:counter.left; leftMargin:8*Theme.u; rightMargin:8*Theme.u; verticalCenter:parent.verticalCenter } spacing:2*Theme.u
                        Label { width:parent.width; size:15; font.weight:Font.DemiBold; text:modelData.name; textFormat:Text.PlainText }
                        Label { width:parent.width; size:12; color:Theme.textDim; text:modelData.active?"Running":"Paused" }
                    }
                    Label { id:counter; anchors { right:parent.right; verticalCenter:parent.verticalCenter } width:Math.min(implicitWidth,parent.width*.44); horizontalAlignment:Text.AlignRight; size:27; font.family:Theme.displayFont; text:Timers.duration(modelData.seconds) }
                }
                Rectangle { visible:modelData.fraction!==null; width:parent.width; height:4*Theme.u; radius:height/2; color:Theme.track
                    Rectangle { width:parent.width*(modelData.fraction||0); height:parent.height; radius:height/2; color:modelData.active?Theme.blue:Theme.textDim }
                }
            }
        }
    }
}
