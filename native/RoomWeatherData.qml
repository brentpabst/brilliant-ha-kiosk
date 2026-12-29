import QtQuick 2.15
import "."
import "RoomWeather.js" as Weather

// Consumer-driven, read-only HA state and forecast cache. Disable when its tab or
// contextual glance is not selected; requests and late replies are generation guarded.
Item {
    id: data
    visible: false
    property var context: ({})
    property date now: new Date()
    property bool active: false
    property bool includeHistory: false
    readonly property bool ready: Ha.statesReady
    property int requestSerial: 0
    property int historySerial: 0
    property var snapshot: Weather.snapshot(context, function(id){return Ha.get(id);}, false)
    property var forecastHours: []
    property var forecastDays: []
    property var pressurePoints: []
    property real historyStart: 0
    property real historyEnd: 0
    property string historyKey: ""
    property real summaryMinute: -1
    readonly property var hourly: Weather.hourly(forecastHours, now.getTime())
    readonly property var daily: Weather.daily(forecastDays, now.getTime())
    readonly property var sparkline: Weather.graph(pressurePoints,historyStart,historyEnd)
    function refreshState(fetchOnChange) {
        var old = historyKey;
        snapshot = Weather.snapshot(context,function(id){return Ha.get(id);},ready&&Ha.connected,now.getTime());
        summaryMinute = Math.floor(now.getTime()/60000);
        historyKey = snapshot.pressureEntity+"|"+snapshot.pressure.unit;
        if(old!==historyKey) {clearHistory(); if(active&&fetchOnChange!==false) loadHistory();}
    }
    function clearHistory() { historySerial++; pressurePoints=[];historyStart=0;historyEnd=0; }
    function clear() {
        requestSerial++; forecastHours=[]; forecastDays=[]; clearHistory();
    }
    function loadForecast() {
        if(!active||!ready||!Ha.connected||!context||!context.weather)return;
        var serial=++requestSerial, id=context.weather;
        Ha.getForecast(id,"hourly",function(rows){
            if(serial===requestSerial&&active&&Ha.connected&&ready&&context.weather===id)
                forecastHours=Array.isArray(rows)?rows:[];
        });
        Ha.getForecast(id,"daily",function(rows){
            if(serial===requestSerial&&active&&Ha.connected&&ready&&context.weather===id)
                forecastDays=Array.isArray(rows)?rows:[];
        });
    }
    function loadHistory() {
        var id=snapshot.pressureEntity, unit=snapshot.pressure.unit;
        if(!includeHistory||!active||!ready||!Ha.connected||!id||!unit)return;
        var end=now.getTime(),start=end-86400000,serial=++historySerial;
        Ha.send({type:"history/history_during_period",entity_ids:[id],start_time:new Date(start).toISOString(),
                 end_time:new Date(end).toISOString(),include_start_time_state:true,significant_changes_only:false,
                 minimal_response:false,no_attributes:false},function(r){
            if(serial!==historySerial||!active||!Ha.connected||!ready||snapshot.pressureEntity!==id||snapshot.pressure.unit!==unit)return;
            pressurePoints=Weather.historyPoints(r&&r.success&&r.result?r.result[id]:[],id,unit,start,end);
            historyStart=start; historyEnd=end;
        });
    }
    onNowChanged: if(active&&snapshot.summary&&Math.floor(now.getTime()/60000)!==summaryMinute) refreshState(false)
    onContextChanged: { clear(); refreshState(false); if(active){loadForecast();loadHistory();} }
    onActiveChanged: { if(active){refreshState(false);loadForecast();loadHistory();}else clear(); }
    onIncludeHistoryChanged: { if(includeHistory&&active)loadHistory();else clearHistory(); }
    Connections {
        target: Ha
        function onEntityUpdated(id) {
            if(!active || !ready)return;
            var map=data.context&&data.context.weatherSensors||{};
            if(id===data.context.weather||id==="sun.sun"||Object.keys(map).some(function(k){return map[k]===id;}))data.refreshState();
        }
        function onConnectedChanged(){
            if(!Ha.connected){data.clear();data.refreshState();}
            // Do not replay an obsolete snapshot before the new get_states reply.
        }
        function onStatesLoaded(){if(active){data.refreshState(false);data.loadForecast();data.loadHistory();}}
    }
    Timer {
        interval: 5*60*1000; repeat: true
        running: data.active&&data.ready&&Ha.connected
        onTriggered:{data.loadForecast();data.loadHistory();}
    }
    Component.onCompleted: {refreshState(false);if(active){loadForecast();loadHistory();}}
}
