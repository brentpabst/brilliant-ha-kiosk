// Build a room-scoped native layout from authorized HA state and registry data.
// This is a projection only: no registry writes, network requests, or service calls.
.pragma library

var WEATHER_KEYS = {
    temperature: "temperature", apparentTemperature: "apparentTemperature", feels_like: "apparentTemperature",
    windSpeed: "windSpeed", wind_speed: "windSpeed", windBearing: "windBearing", wind_bearing: "windBearing",
    windGust: "windGust", wind_gust: "windGust", humidity: "humidity", dewPoint: "dewPoint", dew_point: "dewPoint",
    pressure: "pressure", pressureTrend: "pressureTrend", pressure_trend: "pressureTrend",
    rainRate: "rainRate", rain_rate: "rainRate", rainToday: "rainToday", rain_today: "rainToday",
    rainIntensity: "rainIntensity", rain_intensity: "rainIntensity", summary: "summary", condition: "condition",
    forecastOutlook: "forecastOutlook", forecast_outlook: "forecastOutlook", outlook: "forecastOutlook",
    stationOnline: "stationOnline", station_online: "stationOnline", isRaining: "isRaining", is_raining: "isRaining"
};
var CONTROL_DOMAINS = ["light", "switch", "fan"];
function words(s) { return String(s || "").toLowerCase().replace(/[^a-z0-9]+/g, " ").trim(); }
function titleCase(s) { return String(s || "").replace(/_/g, " ").replace(/\b\w/g, function(c) { return c.toUpperCase(); }); }
function list(v) { return String(v || "").split(",").map(function(v) { return v.trim(); }).filter(Boolean); }
function validId(v, domains) { return /^[a-z_]+\.[a-z0-9_]+$/.test(v || "") && (!domains || domains.indexOf(domainOf(v)) >= 0); }
function domainOf(v) { return String(v || "").split(".")[0]; }
function readEnv(text) {
    var out = {};
    String(text || "").split(/\r?\n/).forEach(function(line) {
        var m = /^\s*([A-Z][A-Z0-9_]*)\s*=\s*(.*?)\s*$/.exec(line);
        if (!m) return;
        var val = m[2];
        if (/^".*"$|^'.*'$/.test(val)) val=val.slice(1,-1);
        else val=val.split(/\s+#/)[0].trim();
        out[m[1]]=val;
    });
    return out;
}
function pairs(v, keys, domains) {
    var out={};
    list(v).forEach(function(p) {
        var i=p.indexOf("="), k=p.slice(0,i), value=p.slice(i+1);
        if (i>0 && /^[a-zA-Z0-9_-]+$/.test(k) && (!keys || keys[k]) && validId(value,domains))
            out[keys ? keys[k] : k]=value;
    });
    return out;
}
function panelNode(topics) {
    var found=[];
    String(topics||"").split(/\r?\n/).forEach(function(t){
        // Local MQTT discovery bookkeeping is one config topic per line. No
        // names, secrets, or HA-wide searches are needed to identify this panel.
        var m=/(?:^|\/)(brilliant_[a-f0-9]{12})\/[^/]+\/config$/i.exec(t.trim());
        if(m && found.indexOf(m[1])<0)found.push(m[1]);
    });
    return found.length===1?found[0]:"";
}
function settings(env,topics) {
    var e=readEnv(env);
    return {
        enabled:/^(1|on|true|yes)$/i.test(e.ROOM_UI || ""), area:e.ROOM_AREA || "", floor:e.ROOM_FLOOR || "",
        device:e.ROOM_PANEL_DEVICE || "", mqttDevice:e.MQTT_DEVICE_ID || "", node:panelNode(topics), load:e.LOAD_ENTITY || "",
        extra:list(e.ROOM_EXTRA_ENTITIES).filter(function(id){return validId(id,CONTROL_DOMAINS);}),
        exclude:list(e.ROOM_EXCLUDE_ENTITIES).filter(function(id){return validId(id,CONTROL_DOMAINS);}),
        primary:e.ROOM_PRIMARY_CLIMATE || "", floorClimate:pairs(e.ROOM_FLOOR_CLIMATE,null,["climate"]),
        localClimate:e.ROOM_LOCAL_CLIMATE || "", roomActivity:e.ROOM_ACTIVITY || "", roomTemperature:e.ROOM_TEMPERATURE || "",
        ventList:list(e.ROOM_VENTS).filter(function(v){return validId(v,["cover","sensor","number"]);}),
        speakers:list(e.ROOM_SPEAKERS).filter(function(v){return validId(v,["media_player"]);}),
        weather:e.ROOM_WEATHER_ENTITY || "", weatherStation:e.ROOM_WEATHER_STATION || "",
        weatherSensors:pairs(e.ROOM_WEATHER_SENSORS,WEATHER_KEYS,["sensor","binary_sensor"])
    };
}
function registryEntries(raw) {
    var rows=Array.isArray(raw) ? raw : raw && Array.isArray(raw.entities) ? raw.entities : [];
    return rows.map(function(e){
        if (!e || !(e.ei || e.entity_id) || e.disabled_by) return null;
        return {
            entity:e.ei || e.entity_id, area:e.ai || e.area_id || "", device:e.di || e.device_id || "",
            platform:e.pl || e.platform || "", name:e.en || e.name || e.original_name || "",
            customName:e.en || e.name || "",
            icon:e.ic || e.icon || "", category:e.ec !== undefined ? e.ec : e.entity_category,
            hidden:!!(e.hb || e.hidden_by)
        };
    }).filter(Boolean);
}
function findNamed(rows, input, idKey) {
    if (!input) return null;
    var exact=rows.filter(function(r){return r[idKey]===input;});
    if (exact.length===1) return exact[0];
    // Exact normalized name is allowed only when unambiguous. Never substring match rooms.
    var matches=rows.filter(function(r){return words(r.name)===words(input);});
    return matches.length===1 ? matches[0] : null;
}
function unique(rows) { return rows.length===1 ? rows[0] : null; }
function array(v){return Array.isArray(v)?v:[];}
function lookup(rows,key) { var out={}; rows.forEach(function(r){if(r && r[key])out[r[key]]=r;}); return out; }
function usable(st,id,domains) { return validId(id,domains) && !!st[id]; }
function normalEntry(e) { return !e.hidden && (e.category===undefined || e.category===null || e.category===""); }
function attrs(st,id) { return st[id] && st[id].attributes || {}; }
function brand(e,dev) { return words([e.platform,dev && dev.manufacturer,dev && dev.model].join(" ")); }
function isFlair(e,d) { return /\bflair\b/.test(brand(e,d)); }
function isSonos(e,d) { return /\bsonos\b/.test(brand(e,d)); }
function isBlueair(e,d) { return /\bblueair\b/.test(brand(e,d)); }
function isBrilliantMqtt(e,d) {
    if(!e || e.platform!=="mqtt") return false;
    return /\bbrilliant\b/.test(brand(e,d)) || /(?:^|_)brilliant(?:_|$)/i.test(e.entity.split(".")[1]||"") ||
        array(d&&d.identifiers).some(function(i){return Array.isArray(i) && (i[0]==="brilliant_kiosk" || i[0]==="mqtt" && /^brilliant_[a-f0-9]{12}$/i.test(i[1]||""));});
}
function empty(cfg,status) {
    return {enabled:cfg.enabled,ready:false,area:"",areaId:"",floor:"",floorId:"",controls:[],
        climate:"",roomClimate:"",roomActivity:"",roomTemperature:"",temperatureUnit:"",vents:[],airQuality:[],
        music:"",musicName:"",musicPlayers:[],mediaPlayers:[],weather:"",weatherSensors:{},stationOnline:"",
        registryStatus:status||"loading"};
}
// Preserve a confirmed physically wired local output during HA/registry loss. Only the
// explicitly configured LOAD_ENTITY can use the local bridge; a cached descriptor supplies
// a label/icon, never state or a remote service target. Other controls remain unavailable.
function withLocalLoad(cfg, model, local, known) {
    if(!cfg.enabled || !local || local.available!==true || local.wired!==true ||
       !validId(cfg.load,CONTROL_DOMAINS) || local.entity!==cfg.load) return model;
    // Excluding the confirmed load hides its native tile, not the independent physical bridge.
    if(cfg.exclude.indexOf(cfg.load)>=0 || model.controls.some(function(c){return c.entity===cfg.load;})) return model;
    var d=domainOf(cfg.load),name=typeof local.name==="string"&&local.name.trim()?local.name.trim():"Local Load";
    var symbol=d==="fan" || (local.dims===false && /\b(ceiling fan|fan)\b/.test(words(name)) && !/\blight\b/.test(words(name)))?"ceiling-fan":d==="light"?"lightbulb-outline":"power";
    var entry=known&&known.entity===cfg.load?{entity:cfg.load,title:known.title,domain:d,icon:known.icon,dimmable:known.dimmable,speedCapable:known.speedCapable}:
        {entity:cfg.load,title:name,domain:d,icon:symbol,dimmable:d==="light"&&local.dims===true};
    var out=Object.assign({},model);out.controls=model.controls.concat([entry]);return out;
}
function selectArea(cfg,areas,devices,byEnt,byDevice) {
    if (cfg.area) {
        var a=findNamed(areas,cfg.area,"area_id");
        if(a) return a;
        // Permit an exact ID in a partial allowed registry response; never a guessed name.
        if(devices.some(function(d){return d.area_id===cfg.area;}) ||
                Object.keys(byEnt).some(function(id){return byEnt[id].area===cfg.area;}))
            return {area_id:cfg.area,name:titleCase(cfg.area)};
        return null;
    }
    var matched=devices.filter(function(d) {
        if(cfg.device) return d.id===cfg.device;
        return (d.identifiers||[]).some(function(i) {
            return cfg.mqttDevice && i[0]==="mqtt" && i[1]===cfg.mqttDevice ||
                cfg.node && i[1]===cfg.node && (i[0]==="mqtt" || i[0]==="brilliant_kiosk");
        });
    });
    var matchedAreas=matched.map(function(d){return d.area_id || (byDevice[d.via_device_id]||{}).area_id;})
        .filter(function(a,i,all){return !!a && all.indexOf(a)===i;});
    // MQTT and management entries can both identify the same panel. If HA gives
    // those two devices conflicting area assignments, require explicit ROOM_AREA.
    if(matchedAreas.length===1) {
        var area=matchedAreas[0];
        return findNamed(areas,area,"area_id") || {area_id:area,name:titleCase(area)};
    }
    if(matchedAreas.length>1 || cfg.device) return null;
    var e=byEnt[cfg.load];
    if (e) {
        var id=e.area || (byDevice[e.device] || {}).area_id;
        if(id) return findNamed(areas,id,"area_id")||{area_id:id,name:titleCase(id)};
    }
    return null;
}
function metricOf(e,st) {
    var a=attrs(st,e.entity), dc=a.device_class || "", n=words(e.name || a.friendly_name || e.entity.split(".")[1]);
    // Suffix-specific names first; mean speed and ambient temperature are intentionally different
    // from gust and feels-like values. Pressure trends need a real trend entity.
    if (/\b(feels like|apparent temperature)\b/.test(n)) return "apparentTemperature";
    if (/\b(dew point|dewpoint)\b/.test(n)) return "dewPoint";
    if (/\b(pressure trend|barometric trend)\b/.test(n)) return "pressureTrend";
    if (/\b(wind gust|gust speed)\b/.test(n)) return "windGust";
    if (/\b(wind direction|wind bearing)\b/.test(n)) return "windBearing";
    if (/\b(rain intensity|precipitation intensity)\b/.test(n)) return "rainIntensity";
    if (/\b(rain rate|precipitation rate)\b/.test(n)) return "rainRate";
    if (/\b(rain today|today rain|today precipitation|precipitation today|daily rain|daily precipitation|rain accumulation today|rain accumulation daily)\b/.test(n)) return "rainToday";
    if (domainOf(e.entity)==="binary_sensor" && /\b(is raining|raining)\b/.test(n)) return "isRaining";
    if (domainOf(e.entity)==="binary_sensor" && /\b(data available|station online|station available)\b/.test(n)) return "stationOnline";
    if (/\b(air temperature|outdoor temperature)\b/.test(n) || dc==="temperature" && !/\b(cpu|device|battery|internal|indoor)\b/.test(n)) return "temperature";
    if (dc==="wind_speed" || /\bwind speed\b/.test(n)) return "windSpeed";
    if (dc==="humidity") return "humidity";
    if (dc==="pressure" || dc==="atmospheric_pressure" || /\b(sea level pressure|barometric pressure)\b/.test(n)) return "pressure";
    return "";
}
function weatherMap(cfg,entries,st,devices,weather,byEnt) {
    var groups={};
    entries.forEach(function(e) {
        if (!e.device || !usable(st,e.entity,["sensor","binary_sensor"])) return;
        if (e.hidden) return;
        var metric=metricOf(e,st);
        if (!metric) return;
        var g=groups[e.device] || (groups[e.device]={});
        // Avoid silently choosing between duplicate readings.
        if(g[metric]===undefined) g[metric]=e.entity;
        else if(metric==="pressure") {
            function sea(id){return /\bsea level\b/.test(words(id+" "+attrs(st,id).friendly_name));}
            if(!g[metric]) {if(sea(e.entity))g[metric]=e.entity;}
            else if(sea(e.entity) && !sea(g[metric]))g[metric]=e.entity;
            else if(sea(e.entity)===sea(g[metric]))g[metric]="";
        } else g[metric]="";
    });
    var stationIds=Object.keys(groups).filter(function(id){
        var g=groups[id]; return !!(g.temperature && g.windSpeed && g.pressure);
    });
    var preferred=weather && byEnt[weather] ? byEnt[weather].device : "";
    var explicitStation=byEnt[cfg.weatherStation] ? byEnt[cfg.weatherStation].device : cfg.weatherStation;
    var station=cfg.weatherStation ? (groups[explicitStation] ? explicitStation : "") :
        stationIds.indexOf(preferred)>=0 ? preferred : stationIds.length===1 ? stationIds[0] : "";
    if (!cfg.weatherStation && !station && stationIds.length>1) {
        // An explicit metric selects the station if it is one of those coherent device groups.
        var selected=Object.keys(cfg.weatherSensors).map(function(k){return byEnt[cfg.weatherSensors[k]];})
            .filter(Boolean).map(function(e){return e.device;}).filter(function(d,i,a){return a.indexOf(d)===i && stationIds.indexOf(d)>=0;});
        if(selected.length===1) station=selected[0];
    }
    var out={};
    if(station) Object.keys(groups[station]).forEach(function(k){if(groups[station][k])out[k]=groups[station][k];});
    Object.keys(cfg.weatherSensors).forEach(function(k){if(usable(st,cfg.weatherSensors[k],k==="forecastOutlook" ? ["sensor"] : ["sensor","binary_sensor"]))out[k]=cfg.weatherSensors[k];});
    return out;
}
function build(cfg,raw,st,legacy,status) {
    var result=empty(cfg,status);
    if(!cfg.enabled || status==="disconnected" || status==="loading" || status==="disabled") return result;
    raw=raw||{}; st=st||{}; legacy=legacy||{};
    var entries=registryEntries(raw.entities), areas=array(raw.areas), devices=array(raw.devices), floors=array(raw.floors);
    var byEnt=lookup(entries,"entity"), byDevice=lookup(devices,"id");
    var area=selectArea(cfg,areas,devices,byEnt,byDevice), areaId=area ? area.area_id : "";
    var floor=findNamed(floors,cfg.floor || area && area.floor_id,"floor_id");
    var floorId=floor ? floor.floor_id : cfg.floor || area && area.floor_id || "";
    result.ready=true; if(!areaId && status==="ready") result.registryStatus="limited"; result.areaId=areaId; result.area=area && area.name || "";
    result.floorId=floorId; result.floor=floor && floor.name || (floorId ? titleCase(floorId) : "");
    result.temperatureUnit=raw.config && raw.config.unit_system && raw.config.unit_system.temperature || "";
    var areaFloor=lookup(areas,"area_id");
    function belongs(e) {return e && (e.area || (byDevice[e.device]||{}).area_id) || "";}
    function local(e) {return !!areaId && belongs(e)===areaId;}
    var roomTelemetry=entries.filter(function(e){return !e.hidden && local(e) && usable(st,e.entity);});
    var room=roomTelemetry.filter(normalEntry);
    function displayTitle(id,e,meaningfulDefault) {
        // Registry name is the user's explicit override (compact `en` or full `name`).
        // Do not shorten it, even if the user deliberately includes a room/device prefix.
        if(e && typeof e.customName==="string" && e.customName.trim()) return e.customName;
        var roomPrefix=result.area ? result.area+" " : "";
        var panelPrefix=roomPrefix+"Panel (MQTT) ";
        function shorten(value) {
            var name=String(value||"").trim();
            // Remove the generic device label only for positively identified Brilliant MQTT entities.
            if(roomPrefix && isBrilliantMqtt(e,e && byDevice[e.device]) && name.toLowerCase().indexOf(panelPrefix.toLowerCase())===0 && name.length>panelPrefix.length)
                return name.slice(panelPrefix.length).trim();
            if(roomPrefix && name.toLowerCase().indexOf(roomPrefix.toLowerCase())===0 && name.length>roomPrefix.length)
                return name.slice(roomPrefix.length).trim();
            return name;
        }
        var name=shorten(attrs(st,id).friendly_name || e && e.name || titleCase(id.split(".")[1]));
        // A stripped default may be only a load/channel number. Prefer an actual
        // registry label, then the entity ID; never guess the fixture's purpose.
        if(meaningfulDefault && (!name || /^\d+$/.test(name))) {
            var registryName=shorten(e && e.name), entityName=shorten(titleCase(id.split(".")[1]));
            if(registryName && !/^\d+$/.test(registryName)) return registryName;
            if(entityName && !/^\d+$/.test(entityName)) return entityName;
            return titleCase(domainOf(id))+" "+(entityName||name);
        }
        return name || id;
    }
    function describe(id,e) {
        var name=displayTitle(id,e,true), d=domainOf(id), a=attrs(st,id), ico=String(e && e.icon || a.icon || "").replace(/^mdi:/,"");
        // Some Brilliant fan loads are exposed as light.* on/off. Keep their real service domain.
        if(d==="fan" && e && isBlueair(e,byDevice[e.device])) ico="air-filter";
        else if(d==="fan" || /\b(ceiling fan|fan)\b/.test(words(name)) && !/\blight\b/.test(words(name)))
            ico="ceiling-fan";
        else if (d==="light" && /\bfan light\b/.test(words(name))) ico="ceiling-fan-light";
        if(!ico) ico=d==="light" ? "lightbulb-outline" : d==="fan" ? "ceiling-fan" : d==="humidifier" ? "air-humidifier" : "power-socket-us";
        var modes=Array.isArray(a.supported_color_modes)?a.supported_color_modes:[];
        var dims=d==="light" && modes.some(function(mode){return ["brightness","color_temp","hs","xy","rgb","rgbw","rgbww","white"].indexOf(mode)>=0;});
        return {entity:id,title:name,name:name,domain:d,icon:ico,local:local(e),dimmable:dims,speedCapable:d==="fan" && !!(Number(a.supported_features||0)&1)};
    }
    function groupLocal(e,depth) {
        var ids=attrs(st,e.entity).entity_id;
        if(!Array.isArray(ids)) return true;
        if(!ids.length || depth>3) return false;
        return ids.every(function(id){return domainOf(id)===domainOf(e.entity) && byEnt[id] && local(byEnt[id]) && normalEntry(byEnt[id]) && groupLocal(byEnt[id],depth+1);});
    }
    var specialAir=room.filter(function(e){var d=domainOf(e.entity); return d==="humidifier" || d==="fan" && isBlueair(e,byDevice[e.device]);});
    result.airQuality=specialAir.map(function(e){return describe(e.entity,e);});
    var airIds=result.airQuality.map(function(a){return a.entity;});
    var ids=[];
    room.filter(function(e) {
        // Generic switches may be privacy, security, HVAC, speaker settings or
        // service controls even without a diagnostic category. Expose none by
        // automatic discovery; an intentional ROOM_EXTRA_ENTITIES override (or
        // the verified, explicitly configured local LOAD_ENTITY) is required.
        var domain=domainOf(e.entity);
        if ((domain!=="light" && domain!=="fan") || airIds.indexOf(e.entity)>=0 || !groupLocal(e,0)) return false;
        return true;
    }).forEach(function(e){ids.push(e.entity);});
    cfg.extra.forEach(function(id){if(usable(st,id,CONTROL_DOMAINS) && ids.indexOf(id)<0 && airIds.indexOf(id)<0)ids.push(id);});
    // Exclusion wins over discovery and explicit extras, without changing any HA registry metadata.
    result.controls=ids.filter(function(id){return cfg.exclude.indexOf(id)<0;}).map(function(id){return describe(id,byEnt[id]);}).sort(function(a,b){
        function rank(v) {
            if(!v.local) return v.domain==="light" && v.icon!=="ceiling-fan" ? 10 : v.icon==="ceiling-fan" ? 11 : 12;
            if(v.icon==="ceiling-fan-light") return 0;
            if(v.domain==="light" && v.icon!=="ceiling-fan") return v.dimmable ? 1 : 2;
            return v.icon==="ceiling-fan" ? 3 : 4;
        }
        return rank(a)-rank(b) || a.title.localeCompare(b.title);
    });
    var floorClimate=entries.filter(function(e) {
        if(!normalEntry(e)||!usable(st,e.entity,["climate"])) return false;
        var a=areaFloor[belongs(e)];
        return floorId && a && a.floor_id===floorId;
    });
    var localClimate=room.filter(function(e){return usable(st,e.entity,["climate"]);});
    var floorMapping=cfg.floorClimate[floorId] || cfg.floorClimate[floor && floor.name && floor.name.replace(/[^a-zA-Z0-9_-]/g,"_")] || "";
    var primary=cfg.primary || floorMapping;
    if(usable(st,primary,["climate"])) result.climate=primary;
    else if(!primary) {
        // Never silently choose a thermostat from an ambiguous floor or global list.
        var candidate=unique(floorClimate.filter(function(e){return !isFlair(e,byDevice[e.device]);})) ||
            unique(floorClimate) || (!floorClimate.length ? unique(localClimate) : null);
        if(candidate) result.climate=candidate.entity;
    }
    var localFlair=unique(localClimate.filter(function(e){return e.entity!==result.climate && isFlair(e,byDevice[e.device]);}));
    if(usable(st,cfg.localClimate,["climate"])) result.roomClimate=cfg.localClimate;
    else if(!cfg.localClimate && localFlair) result.roomClimate=localFlair.entity;
    var activity=unique(roomTelemetry.filter(function(e){
        var d=domainOf(e.entity), a=attrs(st,e.entity), n=words(e.name||a.friendly_name||e.entity);
        return isFlair(e,byDevice[e.device]) && (d==="select" && Array.isArray(a.options) &&
            a.options.some(function(o){return words(o)==="active";}) && a.options.some(function(o){return words(o)==="inactive";}) ||
            (d==="binary_sensor"||d==="sensor") && /\b(room active|room activity|room status|active room|active)\b/.test(n));
    }));
    result.roomActivity=usable(st,cfg.roomActivity,["select","sensor","binary_sensor","switch"]) ? cfg.roomActivity :
        !cfg.roomActivity && activity ? activity.entity : "";
    var roomTemp=unique(roomTelemetry.filter(function(e) {
        var a=attrs(st,e.entity);
        return usable(st,e.entity,["sensor"]) && a.device_class==="temperature" &&
            isFlair(e,byDevice[e.device]) && !/\bvent\b/.test(brand(e,byDevice[e.device]));
    }));
    result.roomTemperature=usable(st,cfg.roomTemperature,["sensor"]) ? cfg.roomTemperature :
        !cfg.roomTemperature && roomTemp ? roomTemp.entity : "";
    var ventGroups={};
    roomTelemetry.filter(function(e) {
        var a=attrs(st,e.entity), n=words([a.friendly_name,e.name,brand(e,byDevice[e.device]),e.entity].join(" "));
        return isFlair(e,byDevice[e.device]) && /\bvent\b/.test(n) &&
            /^(cover|sensor|number)$/.test(domainOf(e.entity)) &&
            (domainOf(e.entity)==="cover" || /\b(position|opening|open percentage|vent percent|percent open)\b/.test(n));
    }).forEach(function(e){
        var key=e.device||e.entity;
        var g=ventGroups[key]||(ventGroups[key]={covers:[],positions:[]});
        (domainOf(e.entity)==="cover" ? g.covers : g.positions).push(e);
    });
    if(cfg.ventList.length) cfg.ventList.forEach(function(id){
        if(usable(st,id,["cover","sensor","number"]))
            result.vents.push({entity:id,title:displayTitle(id,byEnt[id]),positionEntity:domainOf(id)==="cover"?"":id});
    });
    else Object.keys(ventGroups).forEach(function(k) {
        var g=ventGroups[k], c=unique(g.covers), p=unique(g.positions), e=c||p;
        if(e) result.vents.push({entity:e.entity,title:displayTitle(e.entity,e),positionEntity:p ? p.entity : ""});
    });
    var sonos=entries.filter(function(e){return normalEntry(e) && usable(st,e.entity,["media_player"]) && isSonos(e,byDevice[e.device]);});
    result.musicPlayers=sonos.map(function(e){return {entity:e.entity,title:attrs(st,e.entity).friendly_name || e.name || titleCase(e.entity.split(".")[1]),name:attrs(st,e.entity).friendly_name || e.name || titleCase(e.entity.split(".")[1])};});
    result.mediaPlayers=result.musicPlayers.map(function(e){return e.entity;});
    var explicitMusic=cfg.speakers.filter(function(id){return usable(st,id,["media_player"]);});
    var roomSonos=sonos.filter(local);
    var onlyRoomPlayer=unique(room.filter(function(e){return usable(st,e.entity,["media_player"]);}));
    // Only group candidates can cross rooms, and only when verified Sonos. An explicit local player
    // override still works if the token cannot read the registry, but does not infer group support.
    result.music=explicitMusic[0] || (roomSonos.length===1 ? roomSonos[0].entity : onlyRoomPlayer ? onlyRoomPlayer.entity : "");
    if (result.mediaPlayers.indexOf(result.music)<0) { result.mediaPlayers=[]; result.musicPlayers=[]; }
    result.musicName=result.music ? displayTitle(result.music,byEnt[result.music]) : "";
    var candidates=Object.keys(st).filter(function(id){return validId(id,["weather"]);});
    if(usable(st,cfg.weather,["weather"])) result.weather=cfg.weather;
    else if(!cfg.weather && usable(st,legacy.weather,["weather"])) result.weather=legacy.weather;
    else if(!cfg.weather && candidates.length===1) result.weather=candidates[0];
    result.weatherSensors=weatherMap(cfg,entries,st,devices,result.weather,byEnt);
    result.stationOnline=result.weatherSensors.stationOnline||"";
    return result;
}
if(typeof module!=="undefined") module.exports={settings:settings,empty:empty,build:build,registryEntries:registryEntries,metricOf:metricOf,withLocalLoad:withLocalLoad};
