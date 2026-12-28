.pragma library
// Appearance-only policy. Reuses the display manager's configured HA lux sensor and thresholds,
// but never writes brightness, touches hardware, or issues a separate HA request.
var DEBOUNCE_MS = 30000;
function number(value, lo, hi) {
    if (typeof value !== "number" && (typeof value !== "string" || !/^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:e[+-]?\d+)?$/i.test(value.trim()))) return null;
    var n=Number(value);
    return isFinite(n) && n>=lo && n<=hi ? n : null;
}
function minutes(value) {
    var m=/^([01]\d|2[0-3]):([0-5]\d)$/.exec(value || "");
    return m ? Number(m[1])*60 + Number(m[2]) : null;
}
function settings(env) {
    var values={};
    String(env || "").split(/\r?\n/).forEach(function(line) {
        var m=/^\s*(LIGHT_SENSOR|LUX_DARK|LUX_BRIGHT|SUN_DARK_ELEV|SUN_BRIGHT_ELEV|KIOSK_THEME_MODE|KIOSK_THEME_AUTO_SOURCE|KIOSK_THEME_DAY_START|KIOSK_THEME_NIGHT_START)\s*=\s*["']?([a-zA-Z0-9_.:+-]*)["']?\s*(?:#.*)?$/.exec(line);
        if(m) values[m[1]]=m[2];
    });
    var low=number(values.LUX_DARK,0.01,1000000),high=number(values.LUX_BRIGHT,0.01,1000000);
    if(low===null||high===null||low>=high) {low=5;high=300;}
    // Use a narrower log-scale band within the existing backlight endpoints; never flap at one value.
    var luxDark=low*Math.pow(high/low,1/3),luxLight=low*Math.pow(high/low,2/3);
    var sunDark=number(values.SUN_DARK_ELEV,-90,90),sunLight=number(values.SUN_BRIGHT_ELEV,-90,90);
    if(sunDark===null||sunLight===null||sunDark>=sunLight){sunDark=-4;sunLight=10;}
    var day=minutes(values.KIOSK_THEME_DAY_START),night=minutes(values.KIOSK_THEME_NIGHT_START);
    if(day===null) day=420;
    if(night===null) night=1140;
    if(day===night){day=420;night=1140;}
    var source=values.KIOSK_THEME_AUTO_SOURCE;
    var requested=values.KIOSK_THEME_MODE;
    return {
        requested:requested==="dark"||requested==="light"?requested:"auto",
        source:source==="sun"||source==="clock"?source:"auto",
        sensor:/^sensor\.[a-z0-9_]+$/.test(values.LIGHT_SENSOR || "")?values.LIGHT_SENSOR:"",
        luxDark:luxDark,luxLight:luxLight,sunDark:sunDark,sunLight:sunLight,day:day,night:night
    };
}
function clockMode(cfg, date, fallback) {
    if(!date||!isFinite(date.getTime())) return fallback || "dark";
    var t=date.getHours()*60+date.getMinutes();
    var day=cfg.day<cfg.night?t>=cfg.day&&t<cfg.night:t>=cfg.day||t<cfg.night;
    return day?"light":"dark";
}
function luxValue(entity) {
    if(!entity || !entity.attributes) return null;
    var unit=String(entity.attributes.unit_of_measurement || "").toLowerCase().trim();
    // Explicit LIGHT_SENSOR is a lux reading; reject other units rather than interpret raw values as lux.
    if(unit!=="lx" && unit!=="lux") return null;
    return number(entity.state,0,1000000);
}
function elevation(entity) {
    if(!entity || !entity.attributes || (entity.state!=="above_horizon"&&entity.state!=="below_horizon")) return null;
    return number(entity.attributes.elevation,-90,90);
}
function band(value, low, high, previous, fallback) {
    if(value<=low) return "dark";
    if(value>=high) return "light";
    return previous || fallback;
}
function choose(cfg, connected, sensor, sun, date, previous, fallback) {
    var clock=clockMode(cfg,date,fallback),e=connected?elevation(sun):null;
    var solar=e===null?clock:band(e,cfg.sunDark,cfg.sunLight,null,clock);
    if(cfg.source==="auto"&&connected&&cfg.sensor) {
        var lux=luxValue(sensor);
        if(lux!==null) return {mode:band(lux,cfg.luxDark,cfg.luxLight,previous,solar),source:"lux"};
    }
    if(cfg.source!=="clock"&&e!==null)
        return {mode:band(e,cfg.sunDark,cfg.sunLight,previous,clock),source:"sun"};
    return {mode:clock,source:"clock"};
}
function initial(cfg, connected, sensor, sun, date, fallback) {
    var c=choose(cfg,connected,sensor,sun,date,null,fallback);
    return {mode:c.mode,pending:"",since:0,firstData:c.source!=="clock"||cfg.source==="clock",source:c.source};
}
function step(state,cfg,connected,sensor,sun,date,fallback) {
    if(!state)return initial(cfg,connected,sensor,sun,date,fallback);
    // First genuine HA reading may correct the initial clock appearance immediately; later changes
    // require a stable candidate for 30 seconds, including reconnect and source fallback.
    var c=choose(cfg,connected,sensor,sun,date,state.firstData?state.mode:null,fallback);
    var now=date.getTime(),first=state.firstData||c.source!=="clock"||cfg.source==="clock";
    if(!state.firstData&&first)
        return {mode:c.mode,pending:"",since:0,firstData:true,source:c.source};
    if(c.mode===state.mode)
        return {mode:state.mode,pending:"",since:0,firstData:first,source:c.source};
    if(!isFinite(now)) return state;
    if(state.pending!==c.mode || now<state.since)
        return {mode:state.mode,pending:c.mode,since:now,firstData:first,source:c.source};
    if(now-state.since>=DEBOUNCE_MS)
        return {mode:c.mode,pending:"",since:0,firstData:first,source:c.source};
    return {mode:state.mode,pending:state.pending,since:state.since,firstData:first,source:c.source};
}
