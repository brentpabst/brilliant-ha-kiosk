import QtQuick 2.15
import "."
import "RoomControlModel.js" as Model

// Room-first controls retain the native local bridge and Bar drag semantics. Control type and
// supported capabilities determine actions; a fan wired as an on/off light still has no dimmer.
Tile {
    id: tile
    property var entry: ({})
    property bool compact: false
    property bool active: true
    property bool commandsAllowed: true
    entity: entry&&entry.entity || ""
    name: entry&&entry.title || ""
    icon: Model.symbol(entry)
    readonly property string domain: Model.domain(entity)
    readonly property string kind: Model.kind(entry)
    readonly property bool local: Panel.available && Panel.wired && entity !== "" && entity === Panel.loadEntity
    property bool entityIsFresh: false
    property bool stateAvailable: false
    readonly property bool online: local || (active && Ha.connected && entity && entityIsFresh && stateAvailable)
    function syncFreshFlags() { entityIsFresh = !!entity && Ha.entityFresh(entity); }
    function refresh() {
        st = entity ? Ha.get(entity) : null;
        if (!name && st && st.attributes.friendly_name) name = st.attributes.friendly_name;
        stateAvailable = Model.available(st);
        syncFreshFlags();
    }
    readonly property bool on: local ? Panel.on : online && stateText === "on"
    readonly property var slider: local
       ? (Panel.dims && kind !== "fan" ? {kind:"brightness",value:Panel.level,valid:true}:null)
       : (online ? Model.slider(entry, st):null)
    readonly property bool canLevel: !!slider && slider.valid
    readonly property bool canToggle: online && (local||commandsAllowed) && (local || ["light","fan","switch","humidifier"].indexOf(domain)>=0 && (stateText==="on"||stateText==="off"))
    readonly property color ink: kind==="light"?Theme.amber:kind==="switch"?Theme.blue:Theme.info
    readonly property color tint: kind==="light"?Theme.amberSoft:Theme.blueSoft
    readonly property string status: !online?"Unavailable":(on?"On":"Off")+
         (on && canLevel && slider.kind!=="humidity"?" · "+Math.round(slider.value*100)+"%":"")
    readonly property int compactNameLines: Theme.textScale>=1.5?3:2
    readonly property real compactMinHeight: Math.max(102*Theme.u+Theme.grow(26),
        16*Theme.u+(canLevel?Math.max(badge.height,sliderText.implicitHeight)+Theme.gap+32*Theme.u:simpleText.implicitHeight))
    unavailable: !online
    height: compact ? compactMinHeight:
       (2*Theme.pad + header.height + (canLevel ? Theme.gap + levels.implicitHeight : 0))
    color: compact?(pressed?Theme.cardPressed:on?Theme.onTint:Theme.track):(pressed?Theme.cardPressed:Theme.card)
    radius: compact?Theme.controlRadius:Theme.radius
    function toggleLoad() {
        if(!canToggle||Panel.multi)return;
        if(!local&&(!Ha.connected||!Ha.entityFresh(entity)))return;
        if(local)Panel.toggle();
        else sent(Ha.callService(domain,domain==="humidifier"?(on?"turn_off":"turn_on"):"toggle",null,entity));
    }
    function setLevel(v) {
        if(!canLevel||Panel.multi||(!local&&!commandsAllowed))return;
        if(!local&&(!Ha.connected||!Ha.entityFresh(entity)))return;
        if(local)Panel.setLevel(v);
        else {
            var command=Model.levelCommand(entry,slider,v);
            if(command)sent(Ha.callService(command.domain,command.service,command.data,entity));
        }
    }
    tapArea.enabled: canToggle
    onTapped: toggleLoad()
    onEntityChanged: refresh()
    Connections {
        target: Ha
        function onConnectedChanged() { tile.refresh(); }
    }
    Item {
        id: header
        x: compact?8*Theme.u:Theme.pad; y:compact?8*Theme.u:Theme.pad
        width:parent.width-2*x; height: compact?(canLevel?Math.max(39*Theme.u+Theme.grow(26),sliderText.implicitHeight):tile.height-2*y):49*Theme.u+Theme.grow(20)
        // The narrow fan switch is vertically centered; a dimmable light uses the wide badge row.
        Column {
            id:simpleText
            visible:tile.compact && !tile.canLevel
            anchors.centerIn:parent; width:parent.width; spacing:3*Theme.u
            Icon {name:tile.icon;size:30;color:tile.on?tile.ink:Theme.textDim;anchors.horizontalCenter:parent.horizontalCenter}
            Label {text:tile.name;size:13;font.weight:Font.DemiBold;width:parent.width;horizontalAlignment:Text.AlignHCenter;wrapMode:Text.Wrap;maximumLineCount:tile.compactNameLines}
            Label {text:tile.status;size:12;color:tile.on?tile.ink:Theme.textDim;width:parent.width;horizontalAlignment:Text.AlignHCenter}
        }
        Rectangle {
            id:badge; visible:!tile.compact||tile.canLevel
            width:(tile.compact?28:38)*Theme.u;height:width;radius:width/2
            color:tile.on?tile.tint:Theme.track;anchors.verticalCenter:parent.verticalCenter
            Icon {anchors.centerIn:parent;name:tile.icon;size:22;color:tile.on?tile.ink:Theme.textDim}
        }
        Column {
            id:sliderText
            visible:badge.visible
            anchors{left:badge.right;leftMargin:(tile.compact?6:8)*Theme.u;right:header.right;rightMargin:tile.compact?0:52*Theme.u;verticalCenter:parent.verticalCenter}
            spacing:1*Theme.u
            Label {text:tile.name;size:tile.compact?13:16;width:parent.width;font.weight:Font.DemiBold;wrapMode:tile.compact?Text.Wrap:Text.NoWrap;maximumLineCount:tile.compact?tile.compactNameLines:1}
            Label {text:tile.status;size:13;width:parent.width;color:tile.on?tile.ink:Theme.textDim}
        }
        Rectangle {
            visible:!tile.compact
            width:42*Theme.u;height:24*Theme.u;radius:height/2;color:tile.on?Theme.blue:Theme.track
            anchors{right:parent.right;verticalCenter:parent.verticalCenter}
            opacity:tile.canToggle?1:0.5
            Rectangle {width:18*Theme.u;height:width;radius:width/2;color:tile.on?Theme.onAccent:Theme.textDim;anchors.verticalCenter:parent.verticalCenter;x:tile.on?parent.width-width-3*Theme.u:3*Theme.u}
        }
    }
    Column {
        id:levels
        visible:tile.canLevel
        anchors{left:parent.left;right:parent.right;bottom:parent.bottom;margins:tile.compact?8*Theme.u:Theme.pad}
        spacing:5*Theme.u
        Label {visible:!tile.compact;text:tile.slider&&tile.slider.kind==="humidity"?"Target Humidity · "+Math.round(tile.slider.min+tile.slider.value*(tile.slider.max-tile.slider.min))+"%":tile.slider&&tile.slider.kind==="speed"?"Fan Speed":"Brightness";size:13;color:Theme.textDim}
        Bar {objectName:"roomLevelBar";enabled:tile.local||tile.commandsAllowed;width:parent.width;height:(tile.compact?32:40)*Theme.u;value:tile.slider?tile.slider.value:0;fill:Theme.blue;onCommitted:tile.setLevel(v);onTapped:tile.toggleLoad()}
        Rectangle {visible:!tile.compact;width:parent.width;height:1;color:Theme.border}
        Row {
            visible:!tile.compact
            width:parent.width;spacing:Theme.gap
            Repeater {
                model:[25,50,75,100]
                Rectangle {
                    width:(parent.width-3*Theme.gap)/4;height:30*Theme.u;radius:Theme.controlRadius
                    readonly property bool selected:tile.slider&&Math.round(tile.slider.value*100)===modelData
                    color:selected?Theme.blueSoft:Theme.track;border.color:selected?Theme.blue:"transparent";border.width:1
                    Label {anchors.centerIn:parent;text:tile.slider&&tile.slider.kind==="humidity"?Math.round(tile.slider.min+(tile.slider.max-tile.slider.min)*modelData/100)+"%":modelData+"%";size:12;color:parent.selected?Theme.blue:Theme.text}
                    MouseArea {anchors.fill:parent;enabled:tile.canLevel&&(tile.local||tile.commandsAllowed);onClicked:tile.setLevel(modelData/100)}
                }
            }
        }
    }
}
