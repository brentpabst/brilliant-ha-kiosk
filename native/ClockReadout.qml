// Desktop Harborline header clock: date above H:MM, with a 38% seconds/period stack.
// Native Qt adaptation of the Cards page-heading-clock styles, kept within a panel's rail.
import QtQuick 2.15
import "."

Item {
    id: clock
    property date now: new Date()
    property real preferredSize: 53
    property real dateSize: 12
    property real dateGap: 4
    property real stackRatio: 0.38
    property real stackSpacing: 0.13
    property int clockWeight: Font.Normal
    property color primaryText: Theme.text
    property color secondaryText: Theme.textDim
    property color accentText: Theme.blue
    readonly property real preferredPixels: preferredSize * Theme.u
    readonly property real fit: Math.min(1, width / Math.max(1, mainMetrics.advanceWidth + stackMetrics.advanceWidth + Theme.u * 2))
    readonly property real mainPixels: Math.max(1, preferredPixels * fit)
    readonly property real stackPixels: mainPixels * stackRatio
    readonly property string timeText: Qt.formatTime(now, "h:mm AP").replace(/\s*[AP]M$/i, "")
    readonly property string secondsText: ":" + Qt.formatTime(now, "ss")
    readonly property string periodText: Qt.formatTime(now, "AP")
    readonly property real timeBaseline: timeRow.y + minute.y + minute.baselineOffset
    height: date.height + dateGap * Theme.u + timeRow.height

    // Fit against a worst-width minute and period, not the changing seconds, so the
    // clock stays stationary on minute/hour changes. Qt 5 has no CSS tabular-nums.
    TextMetrics {
        id: mainMetrics
        font.family: Theme.displayFont; font.weight: clock.clockWeight
        font.pixelSize: Math.round(clock.preferredPixels); font.letterSpacing: -0.025 * clock.preferredPixels
        text: "88:88"
    }
    TextMetrics {
        id: stackMetrics
        font.family: Theme.displayFont; font.weight: clock.clockWeight
        font.pixelSize: Math.round(clock.preferredPixels * clock.stackRatio)
        text: "AM"
    }
    Label {
        id: date
        width: parent.width; size: clock.dateSize; font.weight: Font.Medium
        font.letterSpacing: clock.dateSize * Theme.u * Theme.textScale * 0.045; color: clock.accentText
        fontSizeMode: Text.HorizontalFit; minimumPixelSize: Math.round(9 * Theme.u)
        text: Qt.formatDate(clock.now, "dddd, MMMM d").toUpperCase()
    }
    Item {
        id: timeRow
        anchors { left: parent.left; right: parent.right; top: date.bottom; topMargin: clock.dateGap * Theme.u }
        height: Math.max(minute.implicitHeight, stack.height)
        Text {
            id: minute
            anchors { left: parent.left; bottom: parent.bottom }
            font.family: Theme.displayFont; font.weight: clock.clockWeight
            font.pixelSize: Math.round(clock.mainPixels); font.letterSpacing: -0.025 * clock.mainPixels
            color: clock.primaryText; text: clock.timeText; renderType: Text.QtRendering
        }
        Column {
            id: stack
            anchors { left: minute.right; leftMargin: Math.round(clock.mainPixels * 0.025); bottom: minute.bottom; bottomMargin: minute.height - minute.baselineOffset - (period.height - period.baselineOffset) }
            spacing: clock.stackSpacing < 0 ? Math.round(clock.stackPixels * clock.stackSpacing) : Math.max(1, Math.round(clock.stackPixels * clock.stackSpacing))
            Text {
                font.family: Theme.displayFont; font.weight: clock.clockWeight; font.pixelSize: Math.round(clock.stackPixels)
                color: clock.secondaryText; text: clock.secondsText; renderType: Text.QtRendering
            }
            Text {
                id: period
                font.family: Theme.displayFont; font.weight: clock.clockWeight; font.pixelSize: Math.round(clock.stackPixels)
                color: clock.primaryText; text: clock.periodText; renderType: Text.QtRendering
            }
        }
    }
}
