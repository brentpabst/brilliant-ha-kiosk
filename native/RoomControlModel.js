// Pure capability mapping for the room panel. Never infer writable services from a friendly name.
function numeric(v) { return v !== null && v !== undefined && v !== "" && isFinite(Number(v)); }
function available(s) { return !!s && typeof s.state === "string" && ["unknown","unavailable",""].indexOf(s.state) < 0; }
function domain(id) { return String(id || "").split(".")[0]; }
function title(v) { return String(v || "").replace(/_/g, " ").replace(/\b\w/g, function(c){ return c.toUpperCase(); }); }
function pct(v) { return Math.round(Math.max(0,Math.min(100,Number(v)))); }
function attrs(s) { return s && s.attributes || {}; }
function switchable(s) { return available(s) && (s.state === "on" || s.state === "off"); }
function kind(e) {
    e=e||{};
    var d=domain(e.entity), icon=String(e.icon||"").replace(/^mdi:/,"");
    if (icon==="fan" || icon==="fan-off" || icon==="ceiling-fan") return "fan";
    return d;
}
function symbol(e) {
    e=e||{};
    var ic=String(e.icon||"").replace(/^mdi:/,""), k=kind(e);
    if(k==="fan" && (!ic || ["fan","fan-off","ceiling-fan"].indexOf(ic)>=0)) return "ceiling-fan";
    if(ic) return ic;
    return k==="light"?"lightbulb-outline":k==="humidifier"?"air-humidifier":"power";
}
function slider(e,s) {
    if(!switchable(s))return null;
    var a=attrs(s),d=domain(e.entity),k=kind(e);
    if(d==="light" && k!=="fan" && Array.isArray(a.supported_color_modes) &&
       a.supported_color_modes.some(function(m){return ["brightness","color_temp","hs","xy","rgb","rgbw","rgbww","white"].indexOf(m)>=0;}))
        return {kind:"brightness", value:s.state==="on" && numeric(a.brightness)?pct(a.brightness/255*100)/100:0, valid:s.state==="off"||numeric(a.brightness)};
    if(d==="fan" && (Number(a.supported_features||0)&1))
        return {kind:"speed", value:s.state==="on" && numeric(a.percentage)?pct(a.percentage)/100:0, valid:s.state==="off"||numeric(a.percentage)};
    if(d==="humidifier" && numeric(a.min_humidity) && numeric(a.max_humidity) && numeric(a.humidity) && a.max_humidity>a.min_humidity)
        return {kind:"humidity",value:Math.max(0,Math.min(1,(a.humidity-a.min_humidity)/(a.max_humidity-a.min_humidity))),valid:true,min:Number(a.min_humidity),max:Number(a.max_humidity)};
    return null;
}
function levelCommand(e, model, v) {
    if(!model || !model.valid || !numeric(v))return null;
    var d=domain(e.entity),p=pct(Number(v)*100);
    if(model.kind==="humidity") return {domain:d,service:"set_humidity",data:{humidity:Math.round(model.min+(model.max-model.min)*p/100)}};
    if(p===0)return {domain:d,service:"turn_off",data:null};
    return model.kind==="brightness" ? {domain:d,service:"turn_on",data:{brightness_pct:p}}
         : model.kind==="speed" ? {domain:d,service:"set_percentage",data:{percentage:p}} : null;
}
function modeOptions(s) {
    var a=attrs(s);
    function list(v){return Array.isArray(v)?v.filter(function(m){return typeof m==="string" && m.length>0;}):[];}
    return {modes:list(a.hvac_modes),fans:list(a.fan_modes)};
}
function setpoints(s) {
    var a=attrs(s), feats=Number(a.supported_features||0);
    if(!available(s) || s.state==="off")return [];
    if((feats&2) && numeric(a.target_temp_low) && numeric(a.target_temp_high) &&
       (!numeric(a.temperature)||s.state==="heat_cool"))return [{label:"Low",key:"target_temp_low",value:Number(a.target_temp_low)},{label:"High",key:"target_temp_high",value:Number(a.target_temp_high)}];
    return (feats&1)&&numeric(a.temperature)?[{label:"",key:"temperature",value:Number(a.temperature)}]:[];
}
function temperatureCommand(s,key,delta) {
    var targets=setpoints(s),a=attrs(s),t=targets.find(function(v){return v.key===key;});
    if(!t || !numeric(delta) || !numeric(a.min_temp)||!numeric(a.max_temp) || a.max_temp<a.min_temp)return null;
    var step=numeric(a.target_temp_step)&&Number(a.target_temp_step)>0?Number(a.target_temp_step):1;
    var v=Math.min(Number(a.max_temp),Math.max(Number(a.min_temp),Math.round((t.value+delta*step)*1000)/1000)),data={};
    if (targets.length===2) {
        var lo=Number(a.target_temp_low),hi=Number(a.target_temp_high);
        if(key==="target_temp_low")lo=Math.min(v,hi);else hi=Math.max(v,lo);
        if(lo===Number(a.target_temp_low)&&hi===Number(a.target_temp_high))return null;
        data.target_temp_low=lo;data.target_temp_high=hi;
    } else {
        if(v===t.value)return null;data.temperature=v;
    }
    return data;
}
function activity(s) {
    if(!available(s))return "Unavailable";
    var state=String(s.state), lower=state.toLowerCase();
    if(["active","on","true"].indexOf(lower)>=0)return "Active";
    if(["inactive","off","false"].indexOf(lower)>=0)return "Inactive";
    return title(state);
}
function activityCommand(id,s) {
    if(!available(s))return null;
    var d=domain(id),st=String(s.state).toLowerCase(),a=attrs(s);
    if(d==="switch"&&switchable(s))return {domain:d,service:"toggle",data:null};
    if(d==="select" && Array.isArray(a.options) && (st==="active" || st==="inactive")){
        var option=a.options.find(function(o){return String(o).toLowerCase()===(st==="active"?"inactive":"active");});
        if(option)return {domain:d,service:"select_option",data:{option:option}};
    }
    return null;
}
function ventTitle(entry,index) {
    var value=String(entry&&entry.title||"").trim();
    return !value||/^(vent|offline|unavailable|unknown)$/i.test(value)?"Vent "+(index+1):value;
}
function vent(s,position) {
    if(!available(s) && !available(position))return {value:null,label:"Offline",available:false};
    if(s && !available(s))return {value:null,label:"Offline",available:false};
    var a=attrs(s),p=available(position)&&numeric(position.state)&&attrs(position).unit_of_measurement==="%"?Number(position.state):a.current_position;
    if(numeric(p)&&p>=0&&p<=100)return {value:Number(p)/100,label:pct(p)+"% Open",available:true};
    if(available(s))return {value:null,label:title(s.state),available:true};
    return {value:null,label:"Position unavailable",available:true};
}
if(typeof module !== "undefined")module.exports={numeric,available,domain,title,kind,symbol,slider,levelCommand,modeOptions,setpoints,temperatureCommand,activity,activityCommand,vent,ventTitle};
