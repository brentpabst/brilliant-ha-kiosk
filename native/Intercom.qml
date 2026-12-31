// Native room navbar action, or the legacy floating hold-to-talk button. Shown only when this panel runs
// ha-kiosk-intercom with INTERCOM_MIC=1 and another intercom panel exists. Talks to the service on
// 127.0.0.1 (INTERCOM_PORT + 1, default 10711). Tap to choose a room; hold to talk.
import QtQuick 2.15
import "."

Item {
    id: ic
    property string api: "http://127.0.0.1:10711"
    property string press: ""                          // names one press: its release may arrive first
    property bool mic: false
    property bool talking: false
    property bool pressedDown: false
    property string target: ""
    property var targets: []
    property string icState: "idle"
    readonly property bool available: mic && targets.length > 0
    property bool navMode: false
    property bool tabLabels: true
    property Item pickerParent
    property real pickerBottomMargin: 0
    property bool pickerOpen: false
    property bool selecting: false
    property bool stopping: false
    property bool starting: false
    property int targetRevision: 0
    visible: available
    onVisibleChanged: if (!visible) cancel()
    onEnabledChanged: if (!enabled) cancel()
    onNavModeChanged: cancel()

    function beginPress() {
        if (!available || !enabled || pressedDown || selecting || starting || stopping || pickerOpen ||
                targets.indexOf(target) < 0) return;
        pressedDown = true;
        press = Date.now() + "-" + Math.random();
        starting = true;
        talk(1, function () { starting = false; });
    }
    function endPress() {
        if (!pressedDown) return;
        pressedDown = false;
        stopping = true;
        stopPress();
    }
    function stopPress() {
        talk(0, function (ok) {
            if (ok) stopping = false;
            else stopRetry.restart();
        });
    }
    Timer { id: stopRetry; interval: ic.mic ? 1000 : 5000; onTriggered: if (ic.stopping) ic.stopPress() }
    function cancel() {
        pickerOpen = false;
        endPress();
    }
    function selectTarget(name) {
        if (!available || selecting || pressedDown || starting || stopping || targets.indexOf(name) < 0) return;
        selecting = true;
        targetRevision++;
        pickerOpen = false;
        call("/target?name=" + encodeURIComponent(name), function (ok) {
            selecting = false;
            if (!ok && available && navMode && enabled) pickerOpen = true;
        });
    }
    width: 76 * Theme.u; height: 96 * Theme.u

    // XHR has no portable timeout on the panel Qt version. Bound each request so a
    // failed target selection can recover, and an unacknowledged release is retried
    // with the same press ID before another local press is allowed.
    Component { id: requestDeadline; Timer { interval: 5000 } }
    function call(path, cb) {
        var revision = targetRevision;
        var x = new XMLHttpRequest();
        var deadline = requestDeadline.createObject(ic);
        var done = false;
        function finish(ok) {
            if (done) return;
            done = true;
            deadline.stop();
            deadline.destroy();
            if (cb) cb(ok);
        }
        deadline.triggered.connect(function () {
            ic.mic = false;
            finish(false);
            x.abort();
        });
        x.onreadystatechange = function () {
            if (done || !Ha.answered(x)) return;
            if (x.status !== 200) { ic.mic = false; finish(false); return; }
            try {
                var s = JSON.parse(x.responseText);
                ic.mic = s.mic; ic.talking = s.talking;
                if (revision === targetRevision) ic.target = s.target;
                ic.targets = s.targets || []; ic.icState = s.state;
                finish(s.ok === true);
            } catch (e) {
                ic.mic = false;
                finish(false);
            }
        };
        try {
            x.open(path === "/status" ? "GET" : "POST", api + path);
            x.setRequestHeader("X-Kiosk", "1");
            deadline.start();
            x.send();
        } catch (e) {
            ic.mic = false;
            finish(false);
        }
    }

    function talk(on, cb) { call("/talk?on=" + on + "&press=" + press, cb); }

    Timer { interval: ic.pressedDown || ic.talking ? 1000 : (ic.mic ? 5000 : 30000); running: true; repeat: true; triggeredOnStart: true
            onTriggered: {   // only when the service is there to answer
                if (ic.selecting) return;
                if (/^\s*KIOSK_INTERCOM\s*=\s*["']?1["']?\s*$/m.test(Ha.readFile("/etc/ha-kiosk/kiosk.env"))) ic.call("/status");
                else ic.mic = false;
            } }

    Rectangle {
        id: btn
        visible: !ic.navMode
        anchors { horizontalCenter: parent.horizontalCenter; top: parent.top }
        width: 64 * Theme.u; height: width; radius: width / 2
        color: ic.talking || ic.pressedDown ? Theme.red : "#e6181b21"
        border.color: ic.icState.indexOf("listening") === 0 ? Theme.blue : Theme.border
        border.width: ic.icState.indexOf("listening") === 0 ? 3 : 1
        Icon { anchors.centerIn: parent; size: 30; name: "microphone"
               color: ic.talking || ic.pressedDown ? "white" : Theme.textDim }
        MouseArea {
            anchors.fill: parent
            onPressed: ic.beginPress()
            onReleased: ic.endPress()
            onCanceled: ic.endPress()
        }
    }
    Label {
        visible: !ic.navMode
        anchors { horizontalCenter: parent.horizontalCenter; top: btn.bottom; topMargin: 4 * Theme.u }
        size: 10; color: Theme.textDim; elide: Text.ElideRight; width: parent.width
        horizontalAlignment: Text.AlignHCenter
        text: ic.target
        MouseArea {
            anchors.fill: parent
            onClicked: {   // cycle through the rooms
                var i = ic.targets.indexOf(ic.target);
                var n = ic.targets[(i + 1) % ic.targets.length];
                ic.selectTarget(n);
            }
        }
    }

    // The action has its own visual and input state, never a page index.
    Item {
        anchors.fill: parent
        visible: ic.navMode
        Column {
            anchors.centerIn: parent; spacing: 2 * Theme.u
            Icon {
                anchors.horizontalCenter: parent.horizontalCenter
                size: 26; name: "microphone"
                color: ic.pressedDown || ic.talking ? Theme.red :
                       ic.icState.indexOf("listening") === 0 ? Theme.blue : Theme.textDim
            }
            Label {
                objectName: "intercomNavLabel"
                anchors.horizontalCenter: parent.horizontalCenter
                size: 11; text: "Intercom"; visible: ic.tabLabels
                width: Math.min(implicitWidth, ic.width - 4 * Theme.u)
                color: Theme.textDim
            }
        }
        MouseArea {
            objectName: "intercomNavAction"
            anchors.fill: parent
            onPressAndHold: if (containsMouse) ic.beginPress()
            onPositionChanged: if (pressed && !containsMouse) ic.endPress()
            onReleased: ic.endPress()
            onCanceled: ic.endPress()
            // Qt emits clicked only if pressAndHold did not consume the gesture.
            onClicked: if (!ic.selecting && !ic.starting && !ic.stopping) ic.pickerOpen = true
        }
    }

    // Shown only on an explicit short tap. The modal captures dismissal touches,
    // so choosing a room cannot simultaneously activate any underlying control.
    Item {
        parent: ic.pickerParent || ic
        anchors.fill: parent
        z: 60
        visible: ic.navMode && ic.pickerOpen && ic.available && ic.enabled
        MouseArea { anchors.fill: parent; onClicked: ic.pickerOpen = false }
        Rectangle {
            objectName: "intercomTargetPicker"
            anchors { left: parent.left; right: parent.right; bottom: parent.bottom
                      margins: 12 * Theme.u; bottomMargin: ic.pickerBottomMargin + 8 * Theme.u }
            height: header.height + Math.min(choices.contentHeight, 240 * Theme.u) + 12 * Theme.u
            radius: 12 * Theme.u; color: Theme.card; border.color: Theme.border
            MouseArea { anchors.fill: parent } // swallow touches inside the picker
            Label {
                id: header
                anchors { left: parent.left; right: parent.right; top: parent.top; margins: 12 * Theme.u }
                text: "Talk to"; size: 15; font.weight: Font.DemiBold
            }
            ListView {
                id: choices
                anchors { left: parent.left; right: parent.right; top: header.bottom; bottom: parent.bottom
                          leftMargin: 8 * Theme.u; rightMargin: 8 * Theme.u; topMargin: 4 * Theme.u }
                model: ic.targets
                clip: true
                delegate: Item {
                    objectName: "intercomTarget" + index
                    width: choices.width; height: 44 * Theme.u + Theme.grow(14)
                    Label {
                        anchors { left: parent.left; right: parent.right; verticalCenter: parent.verticalCenter; margins: 8 * Theme.u }
                        size: 14; text: modelData
                        color: modelData === ic.target ? Theme.navSelected : Theme.text
                        font.weight: modelData === ic.target ? Font.DemiBold : Font.Normal
                    }
                    MouseArea { anchors.fill: parent; onClicked: ic.selectTarget(modelData) }
                }
            }
        }
    }
}
