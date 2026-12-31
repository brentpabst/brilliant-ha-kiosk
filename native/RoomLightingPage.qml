import QtQuick 2.15
import "."
import "RoomControlModel.js" as Model

Column {
    id: root
    property var context: ({})
    property bool active:true
    property bool commandsAllowed:true
    property bool compact:false
    readonly property var controls: (context.controls||[]).filter(function(c) {
        return compact ? ["light","switch","fan"].indexOf(Model.domain(c.entity))>=0
                       : ["light","switch"].indexOf(Model.domain(c.entity))>=0 && Model.kind(c)!=="fan";
    })
    readonly property var selectedControls: {
        if(!compact)return controls;
        var light=controls.find(function(c){return Model.kind(c)==="light";});
        var fan=controls.find(function(c){return Model.kind(c)==="fan";});
        return light&&fan?[light,fan]:controls.slice(0,2);
    }
    width:parent?parent.width:0
    spacing:Theme.gap
    Label {visible:root.selectedControls.length===0;width:parent.width;text:root.context.ready?"No Lighting Controls":"Room Controls Unavailable";size:13;color:Theme.textDim;horizontalAlignment:Text.AlignHCenter}
    Row {
        visible:root.compact && root.selectedControls.length>0
        width:parent.width;spacing:Theme.gap
        Repeater {
            model:root.compact?root.selectedControls:[]
            RoomControlTile {
                width:root.selectedControls.length===1?parent.width:(parent.width-Theme.gap)*(index===0?0.64:0.36)
                compact:true;entry:modelData;active:root.active;commandsAllowed:root.commandsAllowed
            }
        }
    }
    Repeater {
        model:root.compact?[]:root.selectedControls
        RoomControlTile {width:root.width;entry:modelData;active:root.active;commandsAllowed:root.commandsAllowed}
    }
}
