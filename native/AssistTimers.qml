// Local Assist timer readout: no global HA entities and no invented control actions.
import QtQuick 2.15
import "."
import "AssistTimers.js" as Timers

Rectangle {
    id: card
    property var timers: []
    visible: timers.length > 0
    radius: Theme.radius
    color: Theme.card
    border.color: Theme.border
    border.width: Math.max(1, Theme.u * 0.5)
    height: visible ? contents.height + 2 * Theme.pad : 0

    Column {
        id: contents
        x: Theme.pad; y: Theme.pad
        width: parent.width - 2 * Theme.pad
        spacing: 8 * Theme.u
        Label {
            width: parent.width
            text: card.timers.length === 1 ? "TIMER" : "TIMERS (" + card.timers.length + ")"
            size: Theme.custom ? 13 : 15; color: Theme.textDim
            font.weight: Font.DemiBold
            font.letterSpacing: Theme.custom ? Theme.u * 0.7 : 0
        }
        Repeater {
            model: card.timers
            Column {
                width: contents.width
                spacing: 4 * Theme.u
                Rectangle {
                    visible: index > 0
                    width: parent.width; height: Math.max(1, Theme.u * 0.5)
                    color: Theme.border
                }
                Item {
                    width: parent.width
                    height: Math.max(icon.height, caption.height, timeLabel.height)
                    Icon {
                        id: icon
                        anchors { left: parent.left; verticalCenter: parent.verticalCenter }
                        name: modelData.active ? "timer-outline" : "timer-pause-outline"
                        size: 22; color: modelData.active ? Theme.blue : Theme.textDim
                    }
                    Column {
                        id: caption
                        anchors { left: icon.right; leftMargin: 8 * Theme.u; right: timeLabel.left
                                  rightMargin: 8 * Theme.u; verticalCenter: parent.verticalCenter }
                        spacing: 2 * Theme.u
                        Label {
                            width: parent.width; size: 15; font.weight: Font.DemiBold
                            textFormat: Text.PlainText; text: modelData.name
                        }
                        Label { visible: !modelData.active; width: parent.width; size: 12
                                color: Theme.textDim; text: "Paused" }
                    }
                    Label {
                        id: timeLabel
                        anchors { right: parent.right; verticalCenter: parent.verticalCenter }
                        width: Math.min(implicitWidth, parent.width * 0.46)
                        horizontalAlignment: Text.AlignRight
                        size: 28; font.weight: Font.DemiBold
                        color: Theme.text
                        text: Timers.duration(modelData.seconds)
                    }
                }
                Rectangle {
                    visible: modelData.fraction !== null
                    width: parent.width; height: 3 * Theme.u; radius: height / 2
                    color: Theme.track
                    Rectangle {
                        width: parent.width * (modelData.fraction || 0)
                        height: parent.height; radius: height / 2
                        color: modelData.active ? Theme.blue : Theme.textDim
                    }
                }
            }
        }
    }
}
