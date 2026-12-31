// Five native room-first pages. No dashboard data is fabricated; all control components
// receive the same area-aware context. The main entry point retains the legacy layout path.
import QtQuick 2.15
import "."
import "RoomWeather.js" as Weather

Item {
    id: page
    property int tab: 0
    property var context: ({})
    property date now: new Date()
    property var timers: []
    property var alerts: []
    property bool active: false
    property bool commandsAllowed: true
    property string effectMode: "full"
    signal navigate(int index)
    readonly property var names: ["Room","Lighting","Climate","Music","Weather"]
    property var weatherSnapshot: Weather.snapshot({},function(){return null;},false)
    property var climateState: null
    property var roomClimateState: null
    property var musicState: null
    readonly property bool playing: !!musicState && musicState.state === "playing"
    readonly property string slot: timers.length ? "timers" : playing ? "music" : "weather"
    // Same scroll-to-top contract as Page.qml (Flickable) for win.tapTab.
    property alias contentY: scroll.contentY
    function cancelFlick() { scroll.cancelFlick(); }
    function usable(s) { return !!s && s.state !== "unknown" && s.state !== "unavailable"; }
    function number(value) { return value !== null && value !== undefined && value !== "" && isFinite(Number(value)) ? Number(value) : null; }
    function formatTemp(value, unit) {
        var v=number(value); if(v===null) return "—";
        return v.toFixed(1) + (unit && String(unit).indexOf("°")===0 ? unit : unit ? " "+unit : "°");
    }
    function refresh() {
        if (!active || !context.ready || !Ha.connected) { weatherSnapshot=Weather.snapshot({},function(){return null;},false); climateState=null; roomClimateState=null; musicState=null; return; }
        weatherSnapshot=Weather.snapshot(context,function(id){return Ha.get(id);},Ha.loaded,now.getTime());
        climateState=context.climate?Ha.get(context.climate):null;
        roomClimateState=context.roomClimate?Ha.get(context.roomClimate):null;
        musicState=context.music?Ha.get(context.music):null;
    }
    onContextChanged: refresh()
    onActiveChanged: refresh()
    Connections {
        target:Ha
        function onStatesLoaded() { page.refresh(); }
        function onConnectedChanged() { if (!Ha.connected) page.refresh(); }
        function onEntityUpdated(id) { if(page.active) {
            var e=page.context, s=e.weatherSensors||{};
            if(id===e.weather||id===e.climate||id===e.roomClimate||id===e.music||Object.keys(s).some(function(k){return s[k]===id;})||id==="sun.sun") page.refresh();
        } }
    }
    Connections {target:Panel; function onGoHome(){scroll.contentY=0;}}
    readonly property string weatherSummary: Weather.temp(weatherSnapshot.temperature,1)
    readonly property var thermostat: context.climate ? (usable(climateState)?climateState:null) : (usable(roomClimateState)?roomClimateState:null)
    readonly property string climateSummary: thermostat ? formatTemp(thermostat.attributes.current_temperature,thermostat.attributes.temperature_unit || context.temperatureUnit || "°") : "—"
    readonly property string musicSummary: !usable(musicState)?"—":playing?"Playing":musicState.state==="paused"?"Paused":musicState.state==="idle"?"Idle":musicState.state==="off"?"Off":"Ready"
    Item {
        id:header; x:16*Theme.u; y:14*Theme.u; width:page.width-32*Theme.u; height:clock.height
        ClockReadout { id:clock; objectName:"roomClock"; width:page.tab===0?parent.width:parent.width*.64; preferredSize:53; dateSize:13; dateGap:0; stackRatio:.43; stackSpacing:-.12; now:page.now }
        Label { visible:page.tab!==0; anchors{right:parent.right;verticalCenter:parent.verticalCenter} width:parent.width*.34
            objectName:"roomTabTitle"; size:24; text:page.names[page.tab]||""; horizontalAlignment:Text.AlignRight; font.family:Theme.displayFont
            font.weight:Font.Normal; fontSizeMode:Text.HorizontalFit; minimumPixelSize:Math.round(18*Theme.u) }
        Label { objectName:"roomRegistryStatus"; visible:page.tab!==0&&!page.commandsAllowed
            anchors{right:parent.right;top:parent.top} width:parent.width*.34
            size:11; text:"REFRESHING"; color:Theme.textDim; horizontalAlignment:Text.AlignRight
            fontSizeMode:Text.HorizontalFit;minimumPixelSize:Math.round(9*Theme.u) }
    }
    Column {
        id:alerts; objectName:"roomAlertRows"; x:header.x; width:header.width; spacing:3*Theme.u
        anchors { top:header.bottom; topMargin:3*Theme.u }
        visible:(page.tab===0||page.tab===4)&&page.alerts.length>0
        // Room shows one actionable row; Weather shows the actual individual active alerts.
        Repeater {
            model:alerts.visible ? page.alerts.slice(0,1) : []
            RoomAlertPill { width:alerts.width; alert:modelData; now:page.now; more:page.alerts.length-1; actionable:page.tab===0; onActivated:page.navigate(4) }
        }
    }
    Flickable {
        id:scroll; objectName:"roomScroll"; anchors{top:header.bottom;topMargin:alerts.visible?alerts.height+9*Theme.u:page.tab===0?24*Theme.u:14*Theme.u;left:parent.left;right:parent.right;bottom:parent.bottom}
        contentHeight:body.height+16*Theme.u; contentWidth:width; clip:true; boundsBehavior:Flickable.StopAtBounds; flickableDirection:Flickable.VerticalFlick
        interactive:page.active && !Panel.multi
        Column {
            id:body; x:16*Theme.u; width:parent.width-32*Theme.u; spacing:Theme.gap
            Repeater {
                // Keep one alert pinned below the clock; additional active alerts
                // remain in the Weather scroll rail so a long bulletin list cannot
                // consume the entire viewport or displace Room controls.
                model:page.tab===4?page.alerts.slice(1):[]
                RoomAlertPill {width:body.width;alert:modelData;now:page.now}
            }
            Loader { width:parent.width; active:true; sourceComponent:page.tab===0?room:page.tab===1?lighting:page.tab===2?climate:page.tab===3?music:weather }
        }
    }
    Component {id:lighting; RoomLightingPage {context:page.context;active:page.active;commandsAllowed:page.commandsAllowed;compact:false}}
    Component {id:climate; RoomClimatePage {context:page.context;active:page.active;commandsAllowed:page.commandsAllowed}}
    Component {id:music; RoomMusicPage {context:page.context;active:page.active;commandsAllowed:page.commandsAllowed}}
    Component {id:weather; RoomWeatherPage {context:page.context;active:page.active;now:page.now;effectMode:page.effectMode;alertRows:page.alerts;showAlerts:false}}
    Component {
        id:room
        Column {
            width:parent.width; spacing:Theme.gap
            Rectangle {
                width:parent.width; height:controlBody.height+2*Theme.pad; radius:Theme.radius; color:Theme.card; border.color:Theme.border; border.width:Math.max(1,Theme.u*.5)
                Column { id:controlBody; x:Theme.pad;y:Theme.pad;width:parent.width-2*Theme.pad;spacing:Theme.gap
                    Item { width:parent.width;height:21*Theme.u+Theme.grow(12)
                        Label { objectName:"roomLightingTitle"; text:page.commandsAllowed?"LIGHTING & CONTROLS":"LIGHTING & CONTROLS · REFRESHING";width:parent.width-24*Theme.u;fontSizeMode:Text.HorizontalFit;minimumPixelSize:Math.round(9*Theme.u);size:12;color:Theme.textDim;font.weight:Font.DemiBold;font.letterSpacing:Theme.u*.65; anchors.verticalCenter:parent.verticalCenter }
                        Icon { name:"chevron-right";size:18;color:Theme.textDim;anchors{right:parent.right;verticalCenter:parent.verticalCenter} }
                        MouseArea {anchors.fill:parent;onClicked:if(!Panel.multi)page.navigate(1)}
                    }
                    RoomLightingPage { width:parent.width;context:page.context;active:page.active;commandsAllowed:page.commandsAllowed;compact:true }
                }
            }
            Rectangle {
                width:parent.width; height:Math.max(184*Theme.u+Theme.grow(49),contextBody.height+2*Theme.pad);radius:Theme.radius;color:Theme.card;border.color:Theme.border;border.width:Math.max(1,Theme.u*.5)
                Column {id:contextBody; x:Theme.pad;y:Theme.pad;width:parent.width-2*Theme.pad;spacing:Theme.gap
                    Item {width:parent.width;height:20*Theme.u+Theme.grow(12)
                        Label {text:page.slot==="timers"?"TIMERS ("+page.timers.length+")":page.slot==="music"?"NOW PLAYING":"CURRENT WEATHER";size:12;color:Theme.textDim;font.weight:Font.DemiBold;font.letterSpacing:Theme.u*.65;anchors.verticalCenter:parent.verticalCenter}
                        Icon {visible:page.slot!=="timers";name:"chevron-right";size:18;color:Theme.textDim;anchors{right:parent.right;verticalCenter:parent.verticalCenter}}
                        MouseArea {anchors.fill:parent;enabled:page.slot!=="timers";onClicked:if(!Panel.multi)page.navigate(page.slot==="music"?3:4)}
                    }
                    Loader {objectName:"roomContextGlance";width:parent.width;sourceComponent:page.slot==="timers"?timerGlance:page.slot==="music"?musicGlance:weatherGlance}
                }
            }
            Row { width:parent.width; spacing:Theme.gap
                Repeater {model:[{t:"Weather",i:page.weatherSnapshot.icon,v:page.weatherSummary,index:4},{t:"Climate",i:"thermostat",v:page.climateSummary,index:2},{t:"Music",i:"music-note-outline",v:page.musicSummary,index:3}]
                    Rectangle {width:(parent.width-2*Theme.gap)/3;height:55*Theme.u+Theme.grow(28);radius:Theme.controlRadius;color:Theme.card;border.color:Theme.border;border.width:Math.max(1,Theme.u*.5)
                        Column {width:parent.width-4*Theme.u;anchors.centerIn:parent;spacing:2*Theme.u
                            Row {spacing:3*Theme.u;anchors.horizontalCenter:parent.horizontalCenter
                                Icon {name:modelData.i;size:14;color:Theme.textDim;anchors.verticalCenter:parent.verticalCenter}
                                Label {text:modelData.t;size:11;color:Theme.textDim;anchors.verticalCenter:parent.verticalCenter}
                            }
                            Label {width:parent.width;horizontalAlignment:Text.AlignHCenter;text:modelData.v;size:17;font.weight:Font.DemiBold;fontSizeMode:Text.HorizontalFit;minimumPixelSize:Math.round(12*Theme.u)}
                        }
                        MouseArea {anchors.fill:parent;onClicked:if(!Panel.multi)page.navigate(modelData.index)}
                    }
                }
            }
        }
    }
    Component {id:timerGlance; RoomTimerGlance {width:parent.width;height:implicitHeight;timers:page.timers}}
    Component {id:musicGlance; RoomMusicGlance {width:parent.width;context:page.context;active:page.active;commandsAllowed:page.commandsAllowed}}
    Component {id:weatherGlance; RoomWeatherGlance {width:parent.width;context:page.context;active:page.active;now:page.now;effectMode:page.effectMode;alertRows:page.alerts}}
}
