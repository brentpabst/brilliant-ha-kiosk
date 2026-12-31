import QtQuick 2.15
import "."
import "RoomContext.js" as Model

// One projection is shared by all native room pages. This component does not own
// HA state or issue services; it only fetches read-only registry metadata.
Item {
    id: root
    visible: false
    property string env: ""
    property var legacyLayout: ({})
    property var localLoad: ({}) // actual Panel bridge identity/status; never HA cached state
    property var verifiedLocalDescriptor: null
    readonly property var settings: {
        var parsed=Model.settings(env);
        return parsed.enabled ? Model.settings(env,Ha.readFile("/var/lib/ha-kiosk/mqtt-discovery-topics")) : parsed;
    }
    property var context: Model.empty(settings, settings.enabled ? "loading" : "disabled")
    property var metadata: ({})
    property var known: ({})
    property int generation: 0
    property bool fetching: false
    // Keep the last complete projection visible while metadata is being verified.
    // Consumers must not issue remote commands until that refresh settles.
    property bool registryRefreshing: false
    property int pending: 0
    property bool limited: false
    property bool freshStates: false

    function fallback(status) {
        return Model.withLocalLoad(settings,Model.empty(settings,status),localLoad,verifiedLocalDescriptor);
    }
    onLocalLoadChanged: {
        if (!settings.enabled) return;
        if (registryRefreshing && context && context.ready) return;
        if (freshStates && Ha.connected && context && context.ready) project();
        else context=fallback(context&&context.registryStatus||"loading");
    }
    onSettingsChanged: {
        generation++;
        fetching=false;
        if (verifiedLocalDescriptor && verifiedLocalDescriptor.entity!==settings.load) verifiedLocalDescriptor=null;
        timeout.stop(); refresh.stop(); registryRefresh.stop(); registryRefreshing=false;
        if (!settings.enabled) {
            metadata=({}); known=({});
            context=fallback("disabled");
        } else if (freshStates && Ha.connected) {
            context=fallback("loading");
            request();
        } else context=fallback(Ha.connected?"loading":"disconnected");
    }
    onLegacyLayoutChanged: if(settings.enabled && context.ready && !registryRefreshing) project()

    function project() {
        if (!settings.enabled || !Ha.connected || !freshStates) return;
        known=({});
        Object.keys(Ha.states).forEach(function(id){known[id]=true;});
        var next=Model.build(settings,metadata,Ha.states,legacyLayout,limited?"limited":"ready");
        var descriptor=next.controls.filter(function(c){return c.entity===settings.load;})[0];
        if(descriptor) verifiedLocalDescriptor=descriptor;
        next=Model.withLocalLoad(settings,next,localLoad,verifiedLocalDescriptor);
        if(JSON.stringify(next)!==JSON.stringify(context)) context=next;
    }

    function request() {
        if(!settings.enabled || !Ha.connected || !freshStates) return;
        Ha.watchRoomRegistry();
        var ticket=++generation, data={}, failed=false;
        registryRefresh.stop(); refresh.stop();
        registryRefreshing=true; fetching=true; pending=5;
        function finish(key,r) {
            if(ticket!==generation || !fetching) return;
            if (r && r.success && r.result!==undefined && r.result!==null) {
                data[key]=r.result;
            } else failed=true;
            pending--;
            if(pending===0) {
                timeout.stop(); fetching=false; metadata=data; limited=failed;
                project(); registryRefreshing=false;
            }
        }
        function fetch(key,type) {
            var req=Ha.send({type:type},function(r){finish(key,r);});
            if(req<0) finish(key,null);
        }
        fetch("areas","config/area_registry/list");
        fetch("devices","config/device_registry/list");
        fetch("floors","config/floor_registry/list");
        fetch("config","get_config");
        var req=Ha.send({type:"config/entity_registry/list_for_display"},function(r) {
            if(ticket!==generation || !fetching) return;
            if(r && r.success) finish("entities",r);
            else {
                // Older HA versions may only support the full list. Failing
                // authorization is not a reason to infer a house-wide selection.
                var fallback=Ha.send({type:"config/entity_registry/list"},function(f){finish("entities",f);});
                if(fallback<0) finish("entities",null);
            }
        });
        if(req<0) finish("entities",null);
        timeout.restart();
    }

    Connections {
        target: Ha
        ignoreUnknownSignals: true
        function onStatesLoaded() { }
        function onAllLoaded() {
            root.freshStates = true;
            if (root.settings.enabled && Ha.connected && !root.registryRefreshing) root.request();
        }
        function onConnectedChanged() {
            if(!Ha.connected) {
                root.freshStates=false; root.generation++;
                root.fetching=false; root.registryRefreshing=false; timeout.stop(); refresh.stop(); registryRefresh.stop();
                root.metadata=({}); root.known=({});
                root.context=root.fallback(root.settings.enabled?"disconnected":"disabled");
            }
        }
        function onRoomRegistryUpdated() {
            if(root.settings.enabled && root.freshStates) {
                root.registryRefreshing=true;
                root.generation++; root.fetching=false; timeout.stop(); refresh.stop();
                // A burst is handled in one bounded window; a new event during
                // an in-flight fetch invalidates its results and queues another.
                if(!registryRefresh.running) registryRefresh.start();
            }
        }
        function onEntityUpdated(id) {
            if(!root.settings.enabled || !root.freshStates || root.registryRefreshing || !root.context.ready) return;
            // Value-only updates are consumed by the native controls themselves.
            // Project only when the accessible entity set changes.
            if(!!root.known[id]!==!!Ha.get(id)) refresh.restart();
        }
    }
    Timer { id: refresh; interval:250; onTriggered:root.project() }
    Timer { id: registryRefresh; interval:350; onTriggered:root.request() }
    Timer {
        id: timeout; interval:10000
        onTriggered: {
            if(!root.fetching) return;
            root.generation++; root.fetching=false; root.metadata=({});
            root.limited=true; root.project(); root.registryRefreshing=false;  // explicit accessible IDs only
        }
    }
    Component.onCompleted: {
        // Handles a lazy-loaded RoomContext after HA has already loaded.
        if (Ha.connected && Ha.loaded) {
            freshStates = true;
            if (settings.enabled && !fetching) request();
        }
    }
}
