const assert=require("node:assert/strict");
const w=require("../native/RoomWeather.js");
const states={
    "weather.house":{state:"clear-night",attributes:{temperature:37.8,temperature_unit:"°F",apparent_temperature:37.8,wind_speed:.9,wind_speed_unit:"kt",humidity:88,dew_point:35,pressure:29.91,pressure_unit:"inHg"}},
    "sun.sun":{state:"below_horizon"},
    "sensor.temperature":{state:"56.8",attributes:{unit_of_measurement:"°F"}},
    "sensor.feels":{state:"54.2",attributes:{unit_of_measurement:"°F"}},
    "sensor.wind":{state:"7.4",attributes:{unit_of_measurement:"mph"}},
    "sensor.gust":{state:"13.2",attributes:{unit_of_measurement:"mph"}},
    "sensor.bearing":{state:"225"},
    "sensor.rain_rate":{state:".23",attributes:{unit_of_measurement:"in/h"}},
    "sensor.rain_today":{state:".44",attributes:{unit_of_measurement:"in"}},
    "sensor.intensity":{state:"moderate"},
    "sensor.pressure":{state:"29.72",attributes:{unit_of_measurement:"inHg"}},
    "sensor.trend":{state:"falling"},
    "binary_sensor.station":{state:"on"}
};
const context={weather:"weather.house",weatherSensors:{temperature:"sensor.temperature",apparentTemperature:"sensor.feels",windSpeed:"sensor.wind",windGust:"sensor.gust",windBearing:"sensor.bearing",rainRate:"sensor.rain_rate",rainToday:"sensor.rain_today",rainIntensity:"sensor.intensity",pressure:"sensor.pressure",pressureTrend:"sensor.trend",stationOnline:"binary_sensor.station"}};
const get=id=>states[id];
let s=w.snapshot(context,get,true);
assert.equal(s.condition,"rainy");
assert.equal(w.temp(s.temperature,1),"56.8°F");
assert.equal(s.feelsLike,"54.2°F");
assert.equal(s.wind,"7.4 mph SW");
assert.equal(s.gust,"13.2 mph");
assert.equal(s.rainText,"Moderate Rain · 0.23 in/h · 0.44 in Today");
assert.equal(s.pressureTrend,"↓");
assert.equal(s.pressureEntity,"sensor.pressure");
states["sensor.trend"].state="steady";
assert.equal(w.snapshot(context,get,true).pressureTrend,"→");
states["binary_sensor.station"].state="off";
s=w.snapshot(context,get,true);
assert.equal(s.temperature.value,37.8);assert.equal(s.pressureEntity,"weather.house");
assert.equal(s.wind,"Calm");assert.equal(s.feelsLike,"");assert.equal(s.rainText,"");
assert.equal(s.stationIssue,true);
assert.equal(w.snapshot(context,get,false).temperature.value,null);
assert.equal(w.windText({value:1,unit:"kt"},"N"),"1.0 kt N");
assert.equal(w.windText({value:1.1,unit:"mph"},"N"),"Calm");
assert.equal(w.windText({value:1.5,unit:"mph"},"N"),"1.5 mph N");
let end=Date.parse("2026-12-29T12:00:00Z"),start=end-86400000;
const dates=[start,start+3600000,start+7200000,start+10800000,start+14400000,start+18000000];
const rows=dates.map((t,i)=>({state:["29.72","29.71","unavailable","29.73","29.71","1000"][i],last_updated:new Date(t).toISOString(),attributes:{unit_of_measurement:i===5?"hPa":"inHg"}}));
let pts=w.historyPoints(rows,"sensor.pressure","inHg",start,end);
assert.equal(pts[2].value,null);assert.equal(pts[5].value,null);
let segments=w.graph(pts,start,end);assert.equal(segments.length,2);assert.equal(segments[0].length,2);assert.equal(segments[1].length,2);
const compact=dates.map((t,i)=>({s:["29.72","29.71","unavailable","29.73","29.71","1000"][i],lu:i===4?Math.floor(t/1000):new Date(t).toISOString(),a:{unit_of_measurement:i===5?"hPa":"inHg"}}));
pts=w.historyPoints(compact,"sensor.pressure","inHg",start,end);
assert.equal(pts[2].value,null);assert.equal(pts.length,6);assert.equal(pts[5].value,null);
assert.equal(w.graph([pts[0]],start,end).length,0);
assert.equal(w.graph([{time:start,value:2},{time:end,value:2}],start,end)[0][0].y,.5);
let hr=[{datetime:new Date(end).toISOString(),temperature:62,condition:"sunny"},{datetime:new Date(end+7200000).toISOString(),temperature:56,condition:"rainy"}];
assert.match(w.outlook({condition:"sunny"},hr,[],end),/Precipitation possible/);
assert.equal(w.outlook({},[],[],end),"");
states["sensor.outlook"]={state:"Clouds increase tonight.",attributes:{updated_at:new Date(end-60000).toISOString(),long_outlook:"Clouds increase tonight, then clear tomorrow."}};
context.weatherSensors.forecastOutlook="sensor.outlook";
assert.equal(w.outlook(w.snapshot(context,get,true,end),[],[],end),"Clouds increase tonight, then clear tomorrow.");
assert.equal(w.snapshot(context,get,true,end).shortOutlook,"Clouds increase tonight.");
assert.equal(w.snapshot(context,get,true,end+3600000).summary,"");
states["sensor.outlook"].attributes={updated_at:new Date(end+600000).toISOString()};assert.equal(w.snapshot(context,get,true,end).summary,"");
states["sensor.outlook"].attributes={updated_at:new Date(end-60000).toISOString()};assert.equal(w.snapshot(context,get,true,end).summary,"Clouds increase tonight.");
console.log("Weather snapshot, units, calm threshold, real history gaps, and outlook passed");
