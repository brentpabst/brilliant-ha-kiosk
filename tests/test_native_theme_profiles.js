/* Run with Node; execute the same Qt-compatible, dependency-free profile validator. */
"use strict";
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const assert = require("node:assert/strict");
const root = path.join(__dirname, "..", "native");
const context = vm.createContext({});
const script = fs.readFileSync(path.join(root, "ThemeProfiles.js"), "utf8").replace(/^\.pragma library\s*/m, "");
vm.runInContext(script, context);
const harborline = JSON.parse(fs.readFileSync(path.join(root, "themes/harborline/profile.json"), "utf8"));
const read = id => id === "harborline" ? JSON.stringify(harborline) : "";
let checks=0;
function check(name, fn) { fn(); checks++; console.log("PASS", name); }
check("stock exact default, ignores light request", () => {
  const result = context.select("KIOSK_THEME_MODE=light", () => { throw Error("must not read files") });
  assert.equal(result.id, "stock");assert.equal(result.mode, "dark");
  assert.equal(result.profile.palette.dark.bg,"#0e1013");assert.equal(result.profile.palette.dark.amber,"#f5b54a");
  assert.equal(result.profile.geometry.cardRadius,18);assert.equal(result.profile.typography.bodyFallback,"Open Sans");
});
check("Harborline selects both modes", () => {
  assert.equal(context.select("KIOSK_THEME=harborline",read).mode, "auto");
  const result=context.select('KIOSK_THEME=harborline\nKIOSK_THEME_MODE="light"',read);
  assert.equal(result.id,"harborline");assert.equal(result.mode,"light");assert.equal(result.profile.palette.light.bg,"#DEE5ED");
});
check("last assignment wins",()=>assert.equal(context.select("KIOSK_THEME=stock\nKIOSK_THEME=harborline",read).id,"harborline"));
check("missing/malformed profiles fall back safely",()=> {
  assert.equal(context.select("KIOSK_THEME=unknown",read).id,"stock");
  assert.equal(context.select("KIOSK_THEME=custom",()=>"{").id,"stock");
  assert.equal(context.select("KIOSK_THEME=../secret",()=>{throw Error("must not read")}).id,"stock");
});
check("auto default and invalid mode fallback",()=> {assert.equal(context.select("KIOSK_THEME=harborline\nKIOSK_THEME_MODE=auto",read).mode,"auto");assert.equal(context.select("KIOSK_THEME=harborline\nKIOSK_THEME_MODE=invalid",read).mode,"auto");});
for (const [label, mutate] of [
    ["missing palette role",p=>delete p.palette.dark.bg],
    ["non-hex color",p=>p.palette.dark.text="url(https://example.com)"],
    ["oversized geometry",p=>p.geometry.cardRadius=1000],
    ["font traversal",p=>p.typography.body="fonts/../../secrets.ttf"],
    ["remote font",p=>p.typography.body="https://example.com/a.ttf"],
    ["remote art",p=>p.weatherArt.directory="https://example.com"],
    ["arbitrary QML artwork",p=>p.weatherArt.type="exec"],
    ["wrong schema",p=>p.schemaVersion=2]
]) check(label+" rejected",()=> {
    const p=JSON.parse(JSON.stringify(harborline));mutate(p);
    assert.equal(context.select("KIOSK_THEME=custom",()=>JSON.stringify(p)).id,"stock");
});
check("custom valid profile accepts stock weather option and local assets",()=> {
    const p=JSON.parse(JSON.stringify(harborline));p.weatherArt={type:"stock",directory:"",darkOpacity:1,lightOpacity:1};
    assert.equal(context.select("KIOSK_THEME=custom",()=>JSON.stringify(p)).id,"custom");
});
check("every bundled profile font and art layer exists",()=>{
   for(const file of ["body","bold","display"])assert(fs.existsSync(path.join(root,"themes/harborline",harborline.typography[file])));
   const marks=["sun","moon","clouds","distantCloud","partial-sun","partial-moon","overcast","wind","wind-sun","wind-moon","wind-cloud","fogBack","fogFront","storm","unusual","rain1","rain2","heavy1","heavy2","hail1","hail2","snow1","snow2"];
   for(const mode of ["dark","light"]) for(const mark of marks)assert(fs.existsSync(path.join(root,"themes/harborline",harborline.weatherArt.directory,mode+"-"+mark+".png")));
});
function luminance(hex) {
    const channels = [1, 3, 5].map(i => parseInt(hex.slice(i, i + 2), 16) / 255)
        .map(c => c <= .04045 ? c / 12.92 : ((c + .055) / 1.055) ** 2.4);
    return .2126 * channels[0] + .7152 * channels[1] + .0722 * channels[2];
}
function contrast(a, b) {
    const values = [luminance(a), luminance(b)].sort((x, y) => x - y);
    return (values[1] + .05) / (values[0] + .05);
}
for (const mode of ["light", "dark"]) check(mode + " panel text and semantic accent contrast", () => {
    const p = harborline.palette[mode];
    const pairs = [];
    for (const surface of ["bg", "card", "track", "cardPressed", "onTint", "nav"]) {
        for (const ink of ["text", "textDim", "textFaint", "blue", "amber", "info", "orange", "green", "red"])
            pairs.push([ink, surface]);
    }
    for (const [ink, fill] of [["amber", "amberSoft"], ["blue", "blueSoft"], ["orange", "orangeSoft"],
        ["green", "greenSoft"], ["red", "redSoft"], ["navSelected", "nav"], ["heroText", "hero"],
        ["heroMuted", "hero"], ["weatherIcon", "hero"]]) pairs.push([ink, fill]);
    for (const accent of ["blue", "amber", "info", "orange", "green", "red"]) pairs.push(["onAccent", accent]);
    for (const [fg, bg] of pairs)
        assert(contrast(p[fg], p[bg]) >= 4.5, mode + " " + fg + "/" + bg + " is below 4.5:1");
});
check("light panel outlines stay visually distinct", () => {
    const p = harborline.palette.light;
    for (const surface of ["bg", "card", "track", "onTint", "cardPressed", "nav"])
        assert(contrast(p.border, p[surface]) >= 3, "light border/" + surface + " is below 3:1");
});
check("light weather lines retain opacity headroom; dark lines are quiet", () => {
    assert(harborline.weatherArt.lightOpacity >= .95);
    assert(harborline.weatherArt.darkOpacity >= .65 && harborline.weatherArt.darkOpacity <= .8);
});
console.log(checks+" native theme profile cases passed.");
