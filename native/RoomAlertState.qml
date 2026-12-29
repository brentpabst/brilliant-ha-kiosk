// Active weather alerts for the native room UI, from the same cached HA sources as the screensaver.
import QtQuick 2.15
import "."
import "ScreensaverAlerts.js" as Alerts

Item {
    id: state
    visible: false
    property bool active: false
    property string env: ""
    property date now: new Date()
    readonly property var config: Alerts.settings(env)
    property bool cacheReady: false
    property var sources: ({})
    property var rows: []
    function refresh() {
        if (!active || !cacheReady || !Ha.connected) { sources = ({}); rows = []; return; }
        var selected = {};
        Object.keys(config).forEach(function(k) { if (config[k]) selected[k] = Ha.get(config[k]); });
        sources = selected;
        project();
    }
    function project() {
        var data = active ? Alerts.rows(sources, config, now.getTime(), cacheReady && Ha.connected) : [];
        if (JSON.stringify(data) !== JSON.stringify(rows)) rows = data;
    }
    onActiveChanged: refresh()
    onConfigChanged: refresh()
    onNowChanged: if (active) project()
    Component.onCompleted: cacheReady = false
    Connections {
        target: Ha
        function onStatesLoaded() { state.cacheReady = Ha.connected; state.refresh(); }
        function onConnectedChanged() { if (!Ha.connected) { state.cacheReady = false; state.refresh(); } }
        function onEntityUpdated(id) {
            if (state.active && Object.keys(state.config).some(function(k) { return state.config[k] === id; })) state.refresh();
        }
    }
}
