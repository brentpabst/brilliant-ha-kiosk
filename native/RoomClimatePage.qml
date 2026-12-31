import QtQuick 2.15
import "."
import "RoomControlModel.js" as Model

Column {
    id: root
    property var context: ({})
    property bool active:true
    property bool commandsAllowed:true
    property int revision:0
    property string pendingEntity:""
    property string pendingKey:""
    property int pendingDelta:0
    readonly property string primary: context.climate || ""
    readonly property var thermostat: live(primary)
    readonly property var ta: thermostat ? thermostat.attributes||{} : ({})
    readonly property var roomState: live(context.roomClimate)
    readonly property var activityState: live(context.roomActivity)
    readonly property var roomTemperature: live(context.roomTemperature)
    readonly property var ventRows: context.vents||[]
    readonly property var fans: (context.controls||[]).filter(function(c){return Model.kind(c)==="fan"})
    readonly property var airQuality: context.airQuality||[]
    readonly property var modes: Model.modeOptions(thermostat).modes
    readonly property var fanModes: Model.modeOptions(thermostat).fans
    readonly property var setpoints: Model.setpoints(thermostat)
    readonly property string unit: ta.temperature_unit||context.temperatureUnit||""
    readonly property string action: ta.hvac_action||""
    readonly property color actionColor:action==="heating"?Theme.orange:action==="cooling"?Theme.info:Theme.textDim
    width:parent?parent.width:0; spacing:Theme.gap
    function live(id) {
        var refresh=revision; // entityUpdated and statesLoaded are emitted after in-place cache changes
        return Ha.connected && id && Ha.entityFresh(id) ? Ha.get(id) : null;
    }
    function formatTemp(value) { return Model.numeric(value)?Number(value).toFixed(1):"—"; }
    function thermostatLabel() {
        var label=context.climateTitle||ta.friendly_name||"";
        return (context.floor?context.floor+(label?" · ":""):"")+label;
    }
    function request(service,data) {
        if(!active||!commandsAllowed||Panel.multi||!Ha.connected||!primary||!Ha.entityFresh(primary)||!Model.available(thermostat))return;
        Ha.callService("climate",service,data,primary);
    }
    function targetDisplay(t) {
        if(pendingEntity===primary && pendingKey===t.key && pendingDelta) {
            var d=Model.temperatureCommand(thermostat,t.key,pendingDelta);
            if(d)return formatTemp(d[t.key]);
        }
        return formatTemp(t.value);
    }
    function flush() {
        var key=pendingKey, delta=pendingDelta, entity=pendingEntity;
        pendingKey="";pendingDelta=0;pendingEntity="";
        if(!active||!commandsAllowed||!Ha.connected||entity!==primary||!delta||!Ha.entityFresh(primary))return;
        var data=Model.temperatureCommand(thermostat,key,delta);
        if(data)request("set_temperature",data);
    }
    function cancelSetpoint() { commit.stop();pendingKey="";pendingDelta=0;pendingEntity=""; }
    function bump(key,d) {
        if(!active||!commandsAllowed||Panel.multi||!Ha.connected||!primary||!Ha.entityFresh(primary)||!Model.available(thermostat)) return;
        if(pendingKey && pendingKey!==key) flush();
        var n=pendingDelta+d;
        if(!n) {cancelSetpoint();return;}
        if(!Model.temperatureCommand(thermostat,key,n))return;
        pendingEntity=primary;pendingKey=key;pendingDelta=n;commit.restart();
    }
    function setMode(mode) {
        if(modes.indexOf(mode)<0||thermostat.state===mode)return;
        cancelSetpoint();request("set_hvac_mode",{hvac_mode:mode});
    }
    function setFanMode(mode) {
        if(fanModes.indexOf(mode)<0||ta.fan_mode===mode)return;
        request("set_fan_mode",{fan_mode:mode});
    }
    function toggleActivity() {
        var command=Model.activityCommand(context.roomActivity,activityState);
        if(active&&commandsAllowed&&Ha.connected&&context.roomActivity&&Ha.entityFresh(context.roomActivity)&&!Panel.multi&&command)Ha.callService(command.domain,command.service,command.data,context.roomActivity);
    }
    onActiveChanged: if(!active)cancelSetpoint()
    onCommandsAllowedChanged: if(!commandsAllowed)cancelSetpoint()
    onPrimaryChanged: cancelSetpoint()
    Timer {id:commit;interval:350;repeat:false;onTriggered:root.flush()}
    Connections {
        target:Ha
        function onEntityUpdated(id) {
            if(id===root.primary||id===root.context.roomClimate||id===root.context.roomActivity||id===root.context.roomTemperature ||
                root.ventRows.some(function(v){return v.entity===id||v.positionEntity===id;}))root.revision++;
        }
        function onStatesLoaded(){root.revision++}
        function onConnectedChanged(){root.revision++;if(!Ha.connected)root.cancelSetpoint()}
    }
    component PanelCard: Rectangle {
        default property alias contents: body.data
        property real itemGap:5*Theme.u
        width:parent.width;height:body.height+2*Theme.pad
        color:Theme.card;radius:Theme.radius;border.color:Theme.border;border.width:1
        Column {id:body;x:Theme.pad;y:Theme.pad;width:parent.width-2*Theme.pad;spacing:parent.itemGap}
    }
    component Header: Label {size:12;color:Theme.textDim;font.weight:Font.DemiBold;font.letterSpacing:Theme.u*0.65}
    component Divider: Rectangle {width:parent.width;height:1;color:Theme.border}
    component Pill: Rectangle {
        property string title:"";property string symbol:"";property bool selected:false
        property bool ready:true; property color ink:Theme.blue
        signal clicked()
        height:32*Theme.u+Theme.grow(14);radius:Theme.controlRadius;color:selected?Theme.blueSoft:Theme.track
        opacity:ready?1:.5;border.color:selected?ink:"transparent";border.width:1
        Row {anchors.centerIn:parent;spacing:3*Theme.u
            Icon {visible:parent.parent.symbol!=="";name:parent.parent.symbol;size:15;color:parent.parent.selected?parent.parent.ink:Theme.textDim;anchors.verticalCenter:parent.verticalCenter}
            Label {text:parent.parent.title;size:13;color:parent.parent.selected?parent.parent.ink:Theme.text;font.weight:Font.DemiBold;anchors.verticalCenter:parent.verticalCenter}
        }
        MouseArea {anchors.fill:parent;enabled:parent.ready;onClicked:if(!Panel.multi)parent.clicked()}
    }

    PanelCard {
        Item {width:parent.width;height:17*Theme.u+Theme.grow(12)
            Header {text:"THERMOSTAT";anchors.verticalCenter:parent.verticalCenter}
            Label {text:root.thermostatLabel();size:11;color:Theme.textDim;width:parent.width*.55;horizontalAlignment:Text.AlignRight;anchors{right:parent.right;verticalCenter:parent.verticalCenter}}
        }
        Label {visible:!root.primary||!Model.available(root.thermostat);width:parent.width;text:root.primary?"Thermostat Unavailable":"No Thermostat Configured";size:14;color:Theme.textDim;horizontalAlignment:Text.AlignHCenter}
        Item {
            visible:Model.available(root.thermostat)
            width:parent.width;height:Math.max(currentReadout.implicitHeight,humidityReadout.implicitHeight)
            Column {
                id:currentReadout;anchors.verticalCenter:parent.verticalCenter;spacing:0
                Row {spacing:3*Theme.u
                    Label {size:44;font.family:Theme.displayFont;text:root.formatTemp(root.ta.current_temperature)}
                    Label {size:21;font.family:Theme.displayFont;text:root.unit;topPadding:3*Theme.u}
                }
                Row {spacing:4*Theme.u
                    Icon {name:root.action==="heating"||root.thermostat&&root.thermostat.state==="heat"?"fire":root.action==="cooling"||root.thermostat&&root.thermostat.state==="cool"?"snowflake":"thermostat";size:15;color:root.actionColor;anchors.verticalCenter:parent.verticalCenter}
                    Label {size:12;text:root.thermostat?Model.title(root.thermostat.state)+(root.action?" · "+Model.title(root.action):""):"";color:Theme.textDim;anchors.verticalCenter:parent.verticalCenter}
                }
            }
            Column {
                id:humidityReadout;visible:Model.numeric(root.ta.current_humidity)
                anchors{right:parent.right;verticalCenter:parent.verticalCenter} spacing:4*Theme.u
                Icon {name:"water-percent";size:22;color:Theme.info;anchors.horizontalCenter:parent.horizontalCenter}
                Label {text:Math.round(Number(root.ta.current_humidity))+"%";size:17;anchors.horizontalCenter:parent.horizontalCenter}
                Label {text:"Humidity";size:10;color:Theme.textDim;anchors.horizontalCenter:parent.horizontalCenter}
            }
        }
        Item {visible:root.setpoints.length>0||root.modes.length>0||root.fanModes.length>0;width:parent.width;height:7*Theme.u
            Divider {anchors.verticalCenter:parent.verticalCenter}
        }
        Header {visible:root.setpoints.length>0;text:"SETPOINT"}
        Repeater {
            model:root.setpoints
            Row {
                width:parent.width;spacing:Theme.gap
                Pill {width:58*Theme.u;title:"−";ready:root.active&&root.commandsAllowed&&!!Model.temperatureCommand(root.thermostat,modelData.key,-1);onClicked:root.bump(modelData.key,-1)}
                Label {width:parent.width-2*(58*Theme.u+Theme.gap);horizontalAlignment:Text.AlignHCenter;size:26;font.family:Theme.displayFont;
                    text:(modelData.label?modelData.label+" ":"")+root.targetDisplay(modelData)+root.unit;anchors.verticalCenter:parent.verticalCenter}
                Pill {width:58*Theme.u;title:"+";ready:root.active&&root.commandsAllowed&&!!Model.temperatureCommand(root.thermostat,modelData.key,1);onClicked:root.bump(modelData.key,1)}
            }
        }
        Header {visible:root.modes.length>0;text:"MODE"}
        Grid {
            visible:root.modes.length>0;width:parent.width;columns:Math.min(4,Math.max(1,root.modes.length));spacing:5*Theme.u
            Repeater {
                model:root.modes
                Pill {
                    width:(parent.width-(parent.columns-1)*parent.spacing)/parent.columns
                    title:Model.title(modelData)
                    symbol:({off:"power",heat:"fire",cool:"snowflake",auto:"autorenew",heat_cool:"autorenew",dry:"water-percent",fan_only:"fan"})[modelData]||""
                    selected:root.thermostat&&root.thermostat.state===modelData
                    ink:modelData==="heat"?Theme.orange:modelData==="cool"?Theme.info:modelData==="auto"?Theme.green:modelData==="heat_cool"?Theme.amber:Theme.blue;ready:root.active&&root.commandsAllowed&&Model.available(root.thermostat)
                    onClicked:root.setMode(modelData)
                }
            }
        }
        Header {visible:root.fanModes.length>0;text:"HVAC FAN"}
        Grid {
            visible:root.fanModes.length>0;width:parent.width;columns:Math.min(3,Math.max(1,root.fanModes.length));spacing:5*Theme.u
            Repeater {
                model:root.fanModes
                Pill {
                    width:(parent.width-(parent.columns-1)*parent.spacing)/parent.columns
                    title:Model.title(modelData);selected:root.ta.fan_mode===modelData;ready:root.active&&root.commandsAllowed&&Model.available(root.thermostat)
                    onClicked:root.setFanMode(modelData)
                }
            }
        }
    }

    PanelCard {
        visible:!!root.context.roomActivity || (!!root.context.roomClimate&&root.context.roomClimate!==root.primary) || root.ventRows.length>0
        Header {text:"ROOM AIRFLOW"}
        Item {
            width:parent.width;height:40*Theme.u+Theme.grow(25)
            Rectangle {id:airBadge;width:36*Theme.u;height:width;radius:width/2;color:Theme.blueSoft;anchors.verticalCenter:parent.verticalCenter
                Icon {name:"air-filter";size:22;color:Theme.info;anchors.centerIn:parent}
            }
            Column {
                anchors{left:airBadge.right;leftMargin:8*Theme.u;right:parent.right;rightMargin:60*Theme.u;verticalCenter:parent.verticalCenter}
                spacing:1*Theme.u
                Label {text:"Smart Vents";size:15;font.weight:Font.DemiBold;width:parent.width}
                Label {text:root.context.roomActivity?("Room "+Model.activity(root.activityState)):"Room Airflow";size:12;color:Theme.textDim;width:parent.width}
                Label {visible:Model.numeric(root.roomTemperature&&root.roomTemperature.state)||Model.numeric(root.roomState&&root.roomState.attributes&&root.roomState.attributes.current_temperature);
                    text:root.formatTemp(Model.numeric(root.roomTemperature&&root.roomTemperature.state)?root.roomTemperature.state:root.roomState&&root.roomState.attributes&&root.roomState.attributes.current_temperature)+(Model.numeric(root.roomTemperature&&root.roomTemperature.state)?(root.roomTemperature.attributes.unit_of_measurement||root.unit):root.unit);size:12;color:Theme.textDim}
            }
            Rectangle {
                visible:!!Model.activityCommand(root.context.roomActivity,root.activityState)
                width:42*Theme.u;height:24*Theme.u;radius:height/2;color:Model.activity(root.activityState)==="Active"?Theme.blue:Theme.track
                anchors{right:parent.right;verticalCenter:parent.verticalCenter}
                Rectangle {width:18*Theme.u;height:width;radius:width/2;color:Model.activity(root.activityState)==="Active"?Theme.onAccent:Theme.textDim;anchors.verticalCenter:parent.verticalCenter;x:Model.activity(root.activityState)==="Active"?parent.width-width-3*Theme.u:3*Theme.u}
                MouseArea {anchors.fill:parent;enabled:root.active&&root.commandsAllowed;onClicked:root.toggleActivity()}
            }
        }
        Divider {visible:root.ventRows.length>0}
        Grid {
            visible:root.ventRows.length>0;width:parent.width;columns:Math.min(2,Math.max(1,root.ventRows.length));spacing:Theme.gap
            Repeater {
                model:root.ventRows
                Column {
                    width:(parent.width-(parent.columns-1)*parent.spacing)/parent.columns;spacing:3*Theme.u
                    readonly property var vent:Model.vent(root.live(modelData.entity),root.live(modelData.positionEntity))
                    Label {text:Model.ventTitle(modelData,index);size:11;color:Theme.textDim;width:parent.width}
                    Label {text:vent.label;size:15;color:vent.available?Theme.green:Theme.amber;width:parent.width}
                    Rectangle {width:parent.width;height:4*Theme.u;radius:height/2;color:Theme.track
                        Rectangle {width:parent.width*(vent.value===null?0:vent.value);height:parent.height;radius:height/2;color:Theme.green}
                    }
                }
            }
        }
        Label {visible:root.primary&&root.context.roomClimate&&root.primary!==root.context.roomClimate;width:parent.width;text:"Thermostat controls temperature; room airflow is managed separately.";size:11;color:Theme.textDim;wrapMode:Text.WordWrap}
    }
    Repeater {
        model:root.fans.concat(root.airQuality)
        RoomControlTile {width:root.width;active:root.active;commandsAllowed:root.commandsAllowed;entry:modelData}
    }
}
