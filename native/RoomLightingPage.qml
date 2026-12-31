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
        id:compactRow
        // Use the taller content requirement for both peers, but don't enlarge ordinary labels.
        readonly property real tileHeight: {
            var revision=tiles.revision, height=0;
            for(var i=0;i<tiles.count;i++) {
                var tile=tiles.itemAt(i);
                if(tile)height=Math.max(height,tile.compactMinHeight);
            }
            return height;
        }
        visible:root.compact && root.selectedControls.length>0
        width:parent.width;spacing:Theme.gap
        Repeater {
            id:tiles
            property int revision:0
            onItemAdded: revision++
            onItemRemoved: revision++
            model:root.compact?root.selectedControls:[]
            RoomControlTile {
                height:compactRow.tileHeight
                // Only a dimmable light paired with a simple fan benefits from extra slider width.
                width: {
                    if (root.selectedControls.length===1) return parent.width;
                    var first=root.selectedControls[0], second=root.selectedControls[1];
                    var mixed=Model.kind(first)==="light" && first.dimmable &&
                        Model.kind(second)==="fan" && !second.speedCapable;
                    return (parent.width-Theme.gap)*(mixed?(index===0?0.64:0.36):0.5);
                }
                compact:true;entry:modelData;active:root.active;commandsAllowed:root.commandsAllowed
            }
        }
    }
    Repeater {
        model:root.compact?[]:root.selectedControls
        RoomControlTile {width:root.width;entry:modelData;active:root.active;commandsAllowed:root.commandsAllowed}
    }
}
