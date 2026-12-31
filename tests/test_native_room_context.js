/* Read-only node tests for the shared area-aware layout. */
const fs = require("node:fs");
const vm = require("node:vm");
const assert = require("node:assert/strict");
const file = require("node:path").join(__dirname, "../native/RoomContext.js");
const sandbox = { module:{ exports:{} } };
vm.runInNewContext(fs.readFileSync(file,"utf8").replace(/^\.pragma library\s*/m,""),sandbox);
const model=sandbox.module.exports;
const s={};
function state(id,name,a={}) {s[id]={entity_id:id,state:'on',attributes:{friendly_name:name,...a}};return id;}
const e=[];
function row(id,device,platform,extra={}) {e.push({ei:id,di:device,pl:platform,...extra});return id;}
const raw={areas:[{area_id:"den",name:"Den",floor_id:"upper"},{area_id:"hall",name:"Hall",floor_id:"upper"},{area_id:"office",name:"Office",floor_id:"lower"}],
 floors:[{floor_id:"upper",name:"Upper Floor"},{floor_id:"lower",name:"Lower Floor"}],
 devices:[
   {id:"panel",area_id:"den",identifiers:[["mqtt","testpanel"],["brilliant_kiosk","brilliant_123456789abc"]]},
   {id:"lennox",area_id:"hall",manufacturer:"Lennox"},{id:"flair",area_id:"den",manufacturer:"Flair",model:"Room"},
   {id:"vent",area_id:"den",manufacturer:"Flair",model:"Smart Vent"},
   {id:"speaker",area_id:"den",manufacturer:"Sonos"},{id:"speaker2",area_id:"hall",manufacturer:"Sonos"},
   {id:"office",area_id:"office"},{id:"air",area_id:"den",manufacturer:"Blueair"},{id:"otherair",area_id:"office",manufacturer:"Blueair"},
   {id:"weatherStation",manufacturer:"Weatherflow"}],
 entities:{entities:e},config:{unit_system:{temperature:"°F"}}};
row(state("light.fan_light","Den Panel (MQTT) Fan Light"),"panel","mqtt");
row(state("light.ceiling_fan","Den Panel (MQTT) Fan",{supported_color_modes:["onoff"]}),"panel","mqtt");
row(state("light.entry","Hall Entry"),"panel","mqtt",{ai:"hall"});
row(state("light.hidden","Den Hidden"),"panel","mqtt",{hb:true});
row(state("switch.debug","Debug"),"panel","mqtt",{ec:1});
row(state("switch.alarm","Alarm Disconnect"),"panel","mqtt");
row(state("switch.camera_privacy","Camera Privacy"),"panel","unifiprotect");
row(state("switch.camera_person_detection","Person Detection"),"panel","unifiprotect");
row(state("switch.camera_motion","Motion Detection"),"panel","unifiprotect");
row(state("switch.speaker_night_sound","Night Sound"),"speaker","sonos");
row(state("switch.hvac_mode","Away Mode"),"flair","flair");
row(state("switch.panel_voice","Voice Service"),"panel","mqtt");
row(state("switch.task_lamp","Task Lamp"),"panel","mqtt");
row(state("light.mixed_group","Den Mixed Group",{entity_id:["light.fan_light","switch.camera_privacy"]}),"panel","group");
row(state("light.group","Den All",{entity_id:["light.fan_light","light.entry"]}),"panel","group");
row(state("climate.floor","Upper Thermostat"),"lennox","lennox");
row(state("climate.local","Den Room Controller"),"flair","flair");
row(state("select.active","Den Room Active",{options:["Active","Inactive"]}),"flair","flair",{ec:0});
row(state("sensor.room_temperature","Den Temperature",{device_class:"temperature"}),"flair","flair");
row(state("cover.vent","Den Vent",{current_position:50}),"vent","flair");
row(state("sensor.vent_position","Den Vent Position",{unit_of_measurement:"%"}),"vent","flair",{ec:1});
row(state("fan.purifier","Den Purifier"),"air","blueair");
row(state("humidifier.humidifier","Den Humidifier"),"air","blueair");
row(state("fan.office","Office Purifier"),"otherair","blueair");
row(state("media_player.den","Den Sonos"),"speaker","sonos");
row(state("media_player.hall","Hall"),"speaker2","sonos");
row(state("media_player.tv","Office TV"),"office","webostv");
row(state("sensor.outdoor_temp","Air Temperature",{device_class:"temperature"}),"weatherStation","weatherflow");
row(state("sensor.outdoor_wind","Wind Speed",{device_class:"wind_speed"}),"weatherStation","weatherflow");
row(state("sensor.station_pressure","Station pressure",{device_class:"pressure"}),"weatherStation","weatherflow");
row(state("sensor.sea_level_pressure","Sea level pressure",{device_class:"pressure"}),"weatherStation","weatherflow");
row(state("sensor.rain_today","Rain Today"),"weatherStation","weatherflow");
row(state("binary_sensor.data_available","Data Available"),"weatherStation","weatherflow",{ec:1});
state("weather.forecast","Forecast");
state("sensor.outlook","Forecast Outlook");
const cfg=model.settings("ROOM_UI=1\nMQTT_DEVICE_ID=testpanel\nROOM_EXTRA_ENTITIES=light.entry\nROOM_FLOOR_CLIMATE=upper=climate.floor");
let m=model.build(cfg,raw,s,{},"ready");
function plain(v){return JSON.parse(JSON.stringify(v));}
assert.equal(m.areaId,"den"); assert.equal(m.floorId,"upper");
assert.deepEqual(plain(m.controls.map(x=>x.entity)),["light.fan_light","light.ceiling_fan","light.entry"]);
assert.equal(m.controls[0].icon,"ceiling-fan-light"); assert.equal(m.controls[1].icon,"ceiling-fan");
assert.equal(m.controls[0].title,"Fan Light"); assert.equal(m.controls[1].title,"Fan");
// A generic numeric suffix is not a useful default name; keep real custom labels.
const savedName=s["light.fan_light"].attributes.friendly_name;
s["light.fan_light"].attributes.friendly_name="Den Panel (MQTT) 1";
const renamedRow=e.find(x=>x.ei==="light.fan_light");
renamedRow.original_name="Fan Light";
assert.equal(model.build(cfg,raw,s,{},"ready").controls.find(c=>c.entity==="light.fan_light").title,"Fan Light");
delete renamedRow.original_name;
assert.equal(model.build(cfg,raw,s,{},"ready").controls.find(c=>c.entity==="light.fan_light").title,"Fan Light");
renamedRow.en="1";
assert.equal(model.build(cfg,raw,s,{},"ready").controls.find(c=>c.entity==="light.fan_light").title,"1");
delete renamedRow.en;
s["light.fan_light"].attributes.friendly_name=savedName;
const explicitSwitch=model.settings("ROOM_UI=1\nROOM_AREA=den\nROOM_EXTRA_ENTITIES=switch.task_lamp");
const switchIds=plain(model.build(explicitSwitch,raw,s,{},"ready").controls.map(c=>c.entity));
assert.deepEqual(switchIds,["light.fan_light","light.ceiling_fan","switch.task_lamp"]);
const renamed=e.find(x=>x.ei==="light.fan_light");renamed.en="Den Reading Lamp";
assert.equal(model.build(cfg,raw,s,{},"ready").controls.find(c=>c.entity==="light.fan_light").title,"Den Reading Lamp");delete renamed.en;
const fullRegistry={...raw,entities:[{entity_id:"light.fan_light",device_id:"panel",platform:"mqtt",name:"Den Custom Lamp"}]};
assert.equal(model.build(cfg,fullRegistry,s,{},"ready").controls.find(c=>c.entity==="light.fan_light").title,"Den Custom Lamp");
const otherDevice={...raw,devices:[{id:"panel",area_id:"den",manufacturer:"Other",identifiers:[["mqtt","testpanel"]]}],entities:{entities:[{ei:"light.fan_light",di:"panel",pl:"mqtt"}]}};
assert.equal(model.build(cfg,otherDevice,s,{},"ready").controls.find(c=>c.entity==="light.fan_light").title,"Panel (MQTT) Fan Light");
assert.equal(m.climate,"climate.floor"); assert.equal(m.roomClimate,"climate.local");
assert.equal(m.roomActivity,"select.active");assert.equal(m.roomTemperature,"sensor.room_temperature");
assert.equal(m.temperatureUnit,"°F"); assert.equal(m.vents[0].positionEntity,"sensor.vent_position");
assert.deepEqual(plain(m.airQuality.map(x=>x.entity)),["fan.purifier","humidifier.humidifier"]);
assert.equal(m.airQuality[0].icon,"air-filter");
assert.equal(m.music,"media_player.den");
assert.deepEqual(plain(m.mediaPlayers),["media_player.den","media_player.hall"]);
assert.equal(m.weather,"weather.forecast");
assert.equal(m.weatherSensors.pressure,"sensor.sea_level_pressure");
assert.equal(m.weatherSensors.rainToday,"sensor.rain_today");
assert.equal(m.stationOnline,"binary_sensor.data_available");
const anchored=model.settings("ROOM_UI=1\nROOM_AREA=den\nROOM_WEATHER_STATION=sensor.outdoor_temp\nROOM_WEATHER_SENSORS=forecast_outlook=sensor.outlook");
assert.equal(model.build(anchored,raw,s,{},"ready").weatherSensors.forecastOutlook,"sensor.outlook");
assert.equal(model.build(anchored,raw,s,{},"ready").weatherSensors.temperature,"sensor.outdoor_temp");
const auto=model.settings("ROOM_UI=1", "homeassistant/light/brilliant_123456789abc/load/config\n");
assert.equal(model.build(auto,raw,s,{},"ready").areaId,"den");
const ambiguous=model.settings("ROOM_UI=1","ha/light/brilliant_123456789abc/load/config\nha/light/brilliant_abcdef123456/load/config");
assert.equal(model.build(ambiguous,raw,s,{},"ready").controls.length,0);
const direct=model.settings("ROOM_UI=1\nROOM_AREA=Den\nROOM_PRIMARY_CLIMATE=climate.floor");
assert.equal(model.build(direct,raw,s,{},"ready").areaId,"den");
const degraded=model.build(cfg,{},s,{},"limited");
assert.deepEqual(plain(degraded.controls.map(x=>x.entity)),["light.entry"]);
assert.equal(degraded.climate,"");assert.equal(degraded.music,"");assert.equal(degraded.weather,"weather.forecast");
assert.equal(model.build(cfg,raw,s,{},"disconnected").ready,false);
assert.equal(model.build(model.settings("ROOM_UI=0"),raw,s,{},"ready").enabled,false);
assert.equal(model.build(model.settings("ROOM_UI=1\nROOM_AREA=Unknown"),raw,s,{},"ready").controls.length,0);
const restricted=model.build(model.settings("ROOM_UI=1\nROOM_AREA=Den\nROOM_SPEAKERS=media_player.tv"),raw,s,{},"ready");
assert.deepEqual(plain(restricted.mediaPlayers),[]);
assert.equal(restricted.music,"media_player.tv");
// An entity assigned to another area is never selected automatically.
assert.equal(model.build(direct,raw,s,{},"ready").controls.some(c=>c.entity==="light.entry"),false);
const wireCfg=model.settings("ROOM_UI=1\nLOAD_ENTITY=light.fan_light");
const unconfirmed={available:false,wired:true,entity:"light.fan_light",name:"Fan Light"};
const confirmed={available:true,wired:true,entity:"light.fan_light",name:"Fan Light",dims:true};
let cold=model.empty(wireCfg,"disconnected");
assert.equal(model.withLocalLoad(wireCfg,cold,unconfirmed,null).controls.length,0);
assert.equal(model.withLocalLoad(wireCfg,cold,{...confirmed,wired:false},null).controls.length,0);
assert.equal(model.withLocalLoad(wireCfg,cold,{...confirmed,entity:"light.other"},null).controls.length,0);
const wire=model.withLocalLoad(wireCfg,cold,confirmed,m.controls[0]);
assert.deepEqual(plain(wire.controls.map(c=>c.entity)),["light.fan_light"]);
assert.equal(wire.controls[0].icon,"ceiling-fan-light");assert.equal(wire.ready,false);assert.equal(wire.climate,"");assert.equal(wire.music,"");
assert.equal(model.withLocalLoad(model.settings("ROOM_UI=0\nLOAD_ENTITY=light.fan_light"),cold,confirmed,m.controls[0]).controls.length,0);
// Exclusions are exact, panel-scoped presentation settings and beat explicit extras.
const ordinaryFan="fan.ceiling";
const scopedRaw={...raw,entities:{entities:[...e,{ei:ordinaryFan,di:"panel",pl:"mqtt"}]}};
const scopedStates={...s,[ordinaryFan]:{state:"on",attributes:{friendly_name:"Den Ceiling Fan"}}};
const allControls=model.settings("ROOM_UI=1\nROOM_AREA=den\nROOM_EXTRA_ENTITIES=light.entry");
assert.ok(model.build(allControls,scopedRaw,scopedStates,{},"ready").controls.some(c=>c.entity===ordinaryFan));
const excludeCfg=model.settings("ROOM_UI=1\nROOM_AREA=den\nROOM_EXTRA_ENTITIES=light.entry\nROOM_EXCLUDE_ENTITIES=light.fan_light, fan.ceiling,light.entry,lock.door,light.*,oops,light.hidden,switch.debug");
assert.deepEqual(plain(excludeCfg.exclude),["light.fan_light","fan.ceiling","light.entry","light.hidden","switch.debug"]);
const excluded=model.build(excludeCfg,scopedRaw,scopedStates,{},"ready");
assert.deepEqual(plain(excluded.controls.map(c=>c.entity)),["light.ceiling_fan"]);
assert.equal(excluded.climate,m.climate);
assert.deepEqual(plain(excluded.airQuality),plain(m.airQuality));
assert.equal(excluded.weather,m.weather);
assert.equal(model.build(excludeCfg,{},scopedStates,{},"limited").controls.length,0);
assert.equal(model.build(allControls,scopedRaw,scopedStates,{},"ready").controls.length,4);
const excludedWire=model.settings("ROOM_UI=1\nLOAD_ENTITY=light.fan_light\nROOM_EXCLUDE_ENTITIES=light.fan_light");
assert.equal(model.withLocalLoad(excludedWire,model.empty(excludedWire,"disconnected"),confirmed,m.controls[0]).controls.length,0);
assert.equal(model.withLocalLoad(wireCfg,cold,confirmed,m.controls[0]).controls.length,1);
console.log("Room context: scoped controls, device and area precedence, floor climate, local Flair and Blueair, Sonos peers, coherent weather station, registry denial passed.");
