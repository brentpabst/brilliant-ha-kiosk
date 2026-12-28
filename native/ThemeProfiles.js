.pragma library
// Native UI themes are data-only JSON. Never eval, import arbitrary QML, or fetch network assets.
var stockPalette = {
    bg:"#0e1013",card:"#181b21",cardPressed:"#22262e",border:"#232730",track:"#2a2f38",
    text:"#eef0f3",textDim:"#a3a9b4",textFaint:"#555b66",amber:"#f5b54a",amberSoft:"#3a2f1b",
    onTint:"#231e16",blue:"#5ec2e8",blueSoft:"#1b3038",info:"#5ec2e8",orange:"#ff8a4c",
    green:"#7bd88f",red:"#ff6b6b",onAccent:"#0e1013",heroLine:"#232730",nativeWarning:"#f5b54a",
    nav:"#121418",navSelected:"#f5b54a",hero:"#0e1013",heroText:"#eef0f3",heroMuted:"#a3a9b4",
    weatherIcon:"#f5b54a",captureOnRecord:"#ffffff"
};
var stock = {
    schemaVersion:1,name:"Stock",style:"stock",defaultMode:"dark",
    palette:{dark:stockPalette,light:stockPalette},
    geometry:{cardRadius:18,heroRadius:18,controlRadius:12,gap:10,pad:14},
    typography:{body:"",bold:"",display:"",bodyFallback:"Open Sans",displayFallback:"Open Sans"},
    weatherArt:{type:"stock",directory:"",darkOpacity:1,lightOpacity:1}
};
function settings(env) {
    var values = {};
    String(env || "").split(/\r?\n/).forEach(function(line) {
        var m = /^\s*(KIOSK_THEME|KIOSK_THEME_MODE)\s*=\s*["']?([a-z0-9_-]+)["']?\s*(?:#.*)?$/i.exec(line);
        if(m) values[m[1]]=m[2].toLowerCase();
    });
    return {id:values.KIOSK_THEME || "stock",mode:values.KIOSK_THEME_MODE || ""};
}
function validId(id) { return /^[a-z][a-z0-9_-]{0,31}$/.test(id); }
function localAsset(path) {
    return typeof path === "string" && path.length <= 120 &&
        /^[A-Za-z0-9_-]+(?:\/[A-Za-z0-9_.-]+)*$/.test(path) &&
        path.split("/").every(function(part) { return part !== "." && part !== ".."; });
}
function numberIn(n,lo,hi) { return typeof n === "number" && isFinite(n) && n>=lo && n<=hi; }
function stringName(v) { return typeof v === "string" && v.length>0 && v.length<=60 && !/[\x00-\x1f]/.test(v); }
function validate(p) {
    if (!p || p.schemaVersion !== 1 || !stringName(p.name) || p.style !== "semantic") return false;
    if (p.defaultMode !== "dark" && p.defaultMode !== "light") return false;
    var roles=Object.keys(stockPalette);
    if(!p.palette || !["dark","light"].every(function(mode) {
        return p.palette[mode] && roles.every(function(role) {
            return typeof p.palette[mode][role] === "string" && /^#[0-9a-fA-F]{6}$/.test(p.palette[mode][role]);
        });
    }))return false;
    var g=p.geometry,t=p.typography,a=p.weatherArt;
    if(!g || !["cardRadius","heroRadius","controlRadius"].every(function(k){return numberIn(g[k],0,36);}) ||
        !["gap","pad"].every(function(k){return numberIn(g[k],6,22);}))return false;
    if(!t || !["body","bold","display"].every(function(k){return t[k]==="" || (localAsset(t[k]) && /\.(?:ttf|otf)$/i.test(t[k]));}) ||
        !stringName(t.bodyFallback) || !stringName(t.displayFallback)) return false;
    if(!a || (a.type!=="stock" && a.type!=="line"))return false;
    if(a.type==="line" && (!localAsset(a.directory) || !numberIn(a.darkOpacity,0,1) || !numberIn(a.lightOpacity,0,1)))return false;
    return true;
}
function select(env, read) {
    var request=settings(env),id=request.id;
    if(id==="stock" || !validId(id)) return {id:"stock",mode:"dark",profile:stock};
    try {
        var p=JSON.parse(read(id));
        if(validate(p)) return {id:id,mode:request.mode==="light"||request.mode==="dark"?request.mode:p.defaultMode,profile:p};
    } catch(e) {}
    return {id:"stock",mode:"dark",profile:stock};
}
