// Brief, accessible alert row. The semantic tone comes from ScreensaverAlerts.js.
import QtQuick 2.15
import "."

Rectangle {
    id: pill
    property var alert: ({})
    property date now: new Date()
    property bool actionable: false
    property int more: 0
    signal activated()
    readonly property color tone: alert.tone === "red" ? Theme.red : alert.tone === "orange" ? Theme.orange
        : alert.tone === "info" ? Theme.info : Theme.amber
    readonly property string until: {
        if (alert.end === null || alert.end === undefined || !isFinite(alert.end)) return "";
        var d = new Date(alert.end), today = new Date(now.getTime()); today.setHours(0,0,0,0);
        var tomorrow = new Date(today.getTime()); tomorrow.setDate(today.getDate()+1);
        var week = new Date(today.getTime()); week.setDate(today.getDate()+7);
        return "Until " + (d < tomorrow ? "" : Qt.formatDate(d, d < week ? "ddd" : "MMM d") + " ") + Qt.formatTime(d,"h:mm AP");
    }
    readonly property string description: String(alert.title || "") + (until ? " · " + until : alert.detail ? " · " + alert.detail : "") + (more > 0 ? " · +" + more : "")
    color: alert.tone === "red" ? Theme.redSoft : alert.tone === "orange" ? Theme.orangeSoft : alert.tone === "info" ? Theme.blueSoft : Theme.amberSoft
    radius: Theme.controlRadius; border.color: tone; border.width: Math.max(1,Theme.u*0.5)
    height: Math.max(29*Theme.u, caption.implicitHeight + 12*Theme.u)
    Icon { id: glyph; x:10*Theme.u; anchors.verticalCenter:parent.verticalCenter; size:17; name:alert.icon || "alert-outline"; color:pill.tone }
    Label {
        id:caption; anchors { left:glyph.right; right:parent.right; leftMargin:7*Theme.u; rightMargin:pill.actionable ? 31*Theme.u : 10*Theme.u; verticalCenter:parent.verticalCenter }
        size:12; font.weight:Font.DemiBold; color:pill.tone; text:pill.description; textFormat:Text.PlainText
        wrapMode:Text.WordWrap; elide:Text.ElideNone
    }
    Icon { visible:pill.actionable; name:"chevron-right"; size:17; color:pill.tone; anchors { right:parent.right; rightMargin:9*Theme.u; verticalCenter:parent.verticalCenter } }
    MouseArea { anchors.fill:parent; enabled:pill.actionable; onClicked: if(!Panel.multi) pill.activated() }
}
