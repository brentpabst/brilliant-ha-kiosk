// Contract: only the room's selected player, plus explicitly registry-approved Sonos members.
// Service calls always re-check fresh HA state and advertised capabilities.
var FEATURE = { pause: 1, volume: 4, mute: 8, previous: 16, next: 32,
    playMedia: 512, source: 2048, play: 16384, shuffle: 32768, browse: 131072,
    repeat: 262144, group: 524288 };

function validId(id) { return typeof id === "string" && /^media_player\.[a-z0-9_]+$/.test(id); }
function available(st) { return !!st && typeof st.state === "string" && ["unavailable", "unknown"].indexOf(st.state) < 0; }
function attrs(st) { return st && st.attributes || {}; }
function feature(st, f) { return available(st) && (Number(attrs(st).supported_features) & f) !== 0; }
function level(st) {
    var a = attrs(st), v = a.volume_level;
    return available(st) && typeof v === "number" && isFinite(v) ? Math.max(0, Math.min(1,v)) : null;
}
function levelOf(st) { return level(st) || 0; }
function label(st, fallback) {
    return String(attrs(st).friendly_name || fallback || "Speaker");
}
function approved(ctx) {
    var local = ctx && ctx.music;
    if (!validId(local)) return [];
    var out = [{ entity: local, name: ctx.musicName || "", local: true }];
    var seen = {}; seen[local] = true;
    var extra = ctx.mediaPlayers || ctx.musicPlayers || [];
    if (!Array.isArray(extra)) return out;
    extra.forEach(function (row) {
        var id = typeof row === "string" ? row : row && row.entity;
        if (validId(id) && !seen[id]) {
            seen[id] = true;
            out.push({ entity:id, name: typeof row === "object" ? (row.name || row.title || "") : "", local:false });
        }
    });
    return out;
}
function group(st, approvedIds) {
    var g = attrs(st).group_members;
    return Array.isArray(g) ? g.filter(function (e, i) { return approvedIds.indexOf(e)>=0 && g.indexOf(e)===i; }) : [];
}
function snapshot(ctx, get, connected, now) {
    var players = approved(ctx);
    var id = players.length ? players[0].entity : "";
    var st = id && get(id);
    var a = attrs(st), ok = connected && available(st), ids = players.map(function (e) {return e.entity;});
    var members = group(st,ids);
    var playing = ok && st.state === "playing";
    var duration = ok && typeof a.media_duration === "number" && a.media_duration > 0 ? a.media_duration : 0;
    var position = duration && typeof a.media_position === "number" ? a.media_position : null;
    if (position !== null && playing && a.media_position_updated_at) {
        var dt = Date.parse(a.media_position_updated_at);
        if (isFinite(dt)) position += Math.max(0, (now-dt)/1000);
    }
    if (position !== null) position = Math.max(0,Math.min(duration,position));
    return {
        entity:id, available:ok, playing:playing, state: ok ? st.state : (id ? "unavailable" : "unconfigured"),
        title:ok ? String(a.media_title || (playing ? "Playing" : "Nothing playing")) : (id ? "Unavailable" : "No room speaker"),
        artist:ok ? [a.media_artist,a.media_album_name].filter(function(v){return typeof v==="string" && !!v;}).join(" · ") : "",
        picture:ok && typeof a.entity_picture==="string" ? a.entity_picture : "",
        source:ok ? String(a.source || "") : "",
        sources:ok && feature(st,FEATURE.source) && Array.isArray(a.source_list) ? a.source_list.filter(function(s){return typeof s==="string";}) : [],
        volume:ok && feature(st,FEATURE.volume) ? level(st) : null,
        canMute:ok && feature(st,FEATURE.mute), muted:!!a.is_volume_muted,
        canPause:ok && playing && feature(st,FEATURE.pause),
        canPlay:ok && !playing && feature(st,FEATURE.play),
        canPrev:ok && feature(st,FEATURE.previous), canNext:ok && feature(st,FEATURE.next),
        canBrowse:ok && feature(st,FEATURE.browse) && feature(st,FEATURE.playMedia),
        canGroup:ok && feature(st,FEATURE.group) && players.length>1,
        duration:duration, position:position,
        groupLabel: members.length>1 ? players.filter(function(p){return members.indexOf(p.entity)>=0;}).map(function(p){return p.name||label(get(p.entity));}).join(" + ") : "",
        players:players.map(function(p){
            var ps=get(p.entity), online=connected&&available(ps), joined=p.local || members.indexOf(p.entity)>=0;
            return {entity:p.entity,name:p.name||label(ps),local:p.local,available:online,joined:joined,
                volume:online && joined && feature(ps,FEATURE.volume) ? level(ps):null,
                canToggle:online && !p.local && ok && feature(st,FEATURE.group) && feature(ps,FEATURE.group)};
        })
    };
}
function canVolume(ctx, id, get, connected) {
    var p=approved(ctx);
    if (!connected || !p.length || !feature(get(id),FEATURE.volume) || level(get(id))===null) return false;
    if (id===p[0].entity) return true;
    return p.some(function(row){return row.entity===id;}) &&
        available(get(p[0].entity)) && feature(get(p[0].entity),FEATURE.group) &&
        feature(get(id),FEATURE.group) && group(get(p[0].entity),p.map(function(row){return row.entity;})).indexOf(id)>=0;
}
function volumePlan(ctx, get, connected, requested, mix) {
    var p=approved(ctx), result=[];
    if(!p.length || !isFinite(requested) || !canVolume(ctx,p[0].entity,get,connected)) return result;
    var id=p[0].entity, st=get(id), raw=attrs(st).group_members, known=group(st,p.map(function(row){return row.entity;}));
    // If an actual group includes an unapproved/unreachable speaker, control only the local speaker.
    // Never quietly target a room we cannot identify.
    var complete=Array.isArray(raw) && raw.length>1 && raw.length===known.length && known.indexOf(id)>=0 &&
        known.every(function(e){return canVolume(ctx,e,get,connected);});
    if (!complete) return [{entity:id,level:Math.round(Math.max(0,Math.min(1,requested))*100)/100}];
    var max=known.reduce(function(v,e){return Math.max(v,level(get(e)));},0);
    return known.map(function(e){
        var share=max>0.02 ? level(get(e))/max : (mix && typeof mix[e]==="number" ? mix[e] : 1);
        return {entity:e,level:Math.round(Math.max(0,Math.min(1,requested*share))*100)/100,share:share};
    });
}
function action(ctx, get, connected, op, target, value) {
    var p=approved(ctx);
    if(!connected || !p.length || !available(get(p[0].entity))) return null;
    var id=p[0].entity, st=get(id), a=attrs(st), f=FEATURE;
    if (op==="transport") {
        if(value==="previous" && feature(st,f.previous)) return {entity:id,service:"media_previous_track",data:null};
        if(value==="next" && feature(st,f.next)) return {entity:id,service:"media_next_track",data:null};
        if(value==="toggle" && st.state==="playing" && feature(st,f.pause)) return {entity:id,service:"media_pause",data:null};
        if(value==="toggle" && st.state!=="playing" && feature(st,f.play)) return {entity:id,service:"media_play",data:null};
    }
    if (op==="volume" && canVolume(ctx,target,get,connected) && typeof value==="number" && isFinite(value))
        return {entity:target,service:"volume_set",data:{volume_level:Math.round(Math.max(0,Math.min(1,value))*100)/100}};
    if (op==="mute" && feature(st,f.mute))
        return {entity:id,service:"volume_mute",data:{is_volume_muted:!a.is_volume_muted}};
    if (op==="source" && feature(st,f.source) && Array.isArray(a.source_list) && a.source_list.indexOf(value)>=0)
        return {entity:id,service:"select_source",data:{source:value}};
    if (op==="favorite" && feature(st,f.browse) && feature(st,f.playMedia) && value && value.can_play &&
            typeof value.media_content_id==="string" && typeof value.media_content_type==="string")
        return {entity:id,service:"play_media",data:{media_content_id:value.media_content_id,media_content_type:value.media_content_type}};
    if (op==="group" && target!==id && p.some(function(row){return row.entity===target;}) &&
            feature(st,f.group) && feature(get(target),f.group)) {
        if (group(st,p.map(function(row){return row.entity;})).indexOf(target)>=0)
            return {entity:target,service:"unjoin",data:null};
        return {entity:id,service:"join",data:{group_members:[target]}};
    }
    return null;
}
function clock(seconds) {
    var s=Math.max(0,Math.floor(seconds||0)), m=Math.floor(s/60), r=s%60;
    return m+":"+(r<10?"0":"")+r;
}
function imageUrl(base, p) {
    // HA proxy and explicit HTTPS media artwork only; never include authentication in UI source paths.
    if (typeof p!=="string" || !p) return "";
    if (p.indexOf("/")===0 && p.indexOf("//")!==0) return base+p;
    return /^https?:\/\//i.test(p) ? p : "";
}
function favoriteItems(children) {
    return (Array.isArray(children)?children:[]).filter(function(k){return k&&k.can_play&&typeof k.media_content_id==="string"&&typeof k.media_content_type==="string";}).slice(0,30);
}
if(typeof module!=="undefined") module.exports={FEATURE:FEATURE,approved:approved,snapshot:snapshot,action:action,volumePlan:volumePlan,clock:clock,imageUrl:imageUrl,favoriteItems:favoriteItems,levelOf:levelOf};
