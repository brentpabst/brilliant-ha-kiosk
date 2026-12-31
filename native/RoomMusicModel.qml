import QtQuick 2.15
import "."
import "RoomMusic.js" as Music

Item {
    id: model
    visible: false
    height: 0
    readonly property bool ready: Ha.connected && Ha.loaded
    property var context: ({})
    property bool active: false
    property bool commandsAllowed: true
    property bool browse: false
    property var snapshot: Music.snapshot({},function(){return null;},false,Date.now())
    property var favorites: []
    property bool loading: false
    property string browseMessage: ""
    property int generation: 0
    property var mix: ({})
    property string loadedEntity: ""
    function get(id) { return Ha.get(id); }
    function update() {
        var prev=snapshot.entity;
        snapshot=Music.snapshot(context,get,ready,Date.now());
        if (snapshot.entity!==prev) { mix={};invalidate(); }
        if(active && commandsAllowed && browse && snapshot.canBrowse && loadedEntity!==snapshot.entity && !loading) loadFavorites();
    }
    function invalidate() {
        generation++; favorites=[]; loading=false; browseMessage=""; loadedEntity="";
    }
    onContextChanged: update()
    onReadyChanged: { if(!ready) { invalidate(); update(); } }
    onActiveChanged: { if(!active) invalidate(); else update(); }
    onCommandsAllowedChanged: {
        if(commandsAllowed) update();
        // Preserve completed favorites, but ignore in-flight browsing against
        // a room assignment whose validity is being re-checked.
        else if(loading) { generation++; loading=false; loadedEntity=""; }
    }
    Component.onCompleted: update()
    Connections { target: Ha
        function onEntityUpdated(id) { if(id.indexOf("media_player.")===0) model.update(); }
        function onStatesLoaded() { model.invalidate(); model.update(); }
        function onConnectedChanged() { if(!Ha.connected) model.invalidate(); model.update(); }
    }
    Timer { interval:1000; repeat:true; running:model.active && model.snapshot.playing
        onTriggered:model.update() }
    function send(op,target,value) {
        if(!active || !commandsAllowed || Panel.multi) return;
        var a=Music.action(context,get,ready,op,target,value);
        if(a) Ha.callService("media_player",a.service,a.data,a.entity);
    }
    function setMainVolume(v) {
        if(!active || !commandsAllowed || Panel.multi) return;
        Music.volumePlan(context,get,ready,v,mix).forEach(function(row){
            if(row.share!==undefined) mix[row.entity]=row.share;
            send("volume",row.entity,row.level);
        });
    }
    function mainVolume() {
        if(snapshot.volume===null) return 0;
        var plan=Music.volumePlan(context,get,ready,1,mix);
        return plan.length>1 ? Math.max.apply(null,plan.map(function(row){return Music.levelOf(get(row.entity));})) : snapshot.volume;
    }
    function picture(p) {return Music.imageUrl(Ha.baseUrl,p);}
    function time(s) {return Music.clock(s);}
    function loadFavorites() {
        if(!active || !commandsAllowed || !browse || !snapshot.canBrowse || !Ha.connected) return;
        var entity=snapshot.entity, gen=++generation;
        loadedEntity=entity; loading=true; browseMessage="";
        function stale(){return gen!==model.generation || !model.active || !model.commandsAllowed || !Ha.connected || model.snapshot.entity!==entity;}
        function complete(rows,message) {
            if(stale()) return;
            favorites=rows;loading=false;browseMessage=rows.length?"":message;
        }
        function expand(children,title) {
            if(stale())return;
            var list=Array.isArray(children)?children:[];
            var loose=Music.favoriteItems(list), folders=list.filter(function(k){return k&&!k.can_play&&k.can_expand;}).slice(0,8);
            var groups=[], pending=folders.length;
            if(loose.length)groups.push({title:title,items:loose});
            if(!pending){complete(groups,"No favorites available");return;}
            folders.forEach(function(f,i){
                var id=Ha.send({type:"media_player/browse_media",entity_id:entity,media_content_type:f.media_content_type,media_content_id:f.media_content_id},function(r){
                    if(stale())return;
                    var items=Music.favoriteItems(r.success&&r.result?r.result.children:[]);
                    if(items.length) groups.push({title:f.title||"Favorites",items:items});
                    if(--pending===0) complete(groups,"No favorites available");
                });
                if(id<0 && --pending===0)complete(groups,"Couldn't load favorites");
            });
        }
        function queryRoot(){
            if(stale())return;
            var id=Ha.send({type:"media_player/browse_media",entity_id:entity},function(r){
                if(stale())return;
                if(!r.success||!r.result){complete([],"Favorites unavailable");return;}
                expand(r.result.children,"Library");
            });
            if(id<0)complete([],"Favorites unavailable");
        }
        var id=Ha.send({type:"media_player/browse_media",entity_id:entity,media_content_type:"favorites",media_content_id:""},function(r){
            if(stale())return;
            var kids=r.success&&r.result?r.result.children:[];
            if(Array.isArray(kids)&&kids.length)expand(kids,"Favorites"); else queryRoot();
        });
        if(id<0)complete([],"Favorites unavailable");
    }
}
