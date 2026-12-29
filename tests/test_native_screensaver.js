const assert = require("node:assert/strict");
const A = require("../native/ScreensaverAlerts.js");
const Art = require("../native/ScreensaverWeatherArt.js");

const cfg = A.settings([
    "SCREENSAVER_NWS_ENTITY=sensor.alerts",
    'SCREENSAVER_LIGHTNING_TIME="sensor.strike_time"',
    "SCREENSAVER_LIGHTNING_DISTANCE=sensor.strike_distance",
    "SCREENSAVER_STATION_ONLINE=binary_sensor.station_online",
    "SCREENSAVER_LIGHTNING_ACTIVE=binary_sensor.strike"
].join("\n"));
assert.deepEqual(cfg, {nws:"sensor.alerts",time:"sensor.strike_time",distance:"sensor.strike_distance",online:"binary_sensor.station_online",active:"binary_sensor.strike"});
assert.deepEqual(A.settings(""), {nws:"",time:"",distance:"",online:"",active:""});
assert.equal(A.settings("SCREENSAVER_NWS_ENTITY=sensor.real\nSCREENSAVER_NWS_ENTITY=bad").nws,"");
assert.equal(A.settings("SCREENSAVER_STATION_ONLINE=sensor.not_binary").online,"");
assert.equal(A.settings("SCREENSAVER_NWS_ENTITY=https://weather.test").nws,"");

const at = s => Date.parse(s);
const now = at("2026-12-27T13:00:00-05:00");
const iso = ms => new Date(ms).toISOString();
const entity = rows => ({state:String(rows.length),attributes:{Alerts:rows}});
const flood = {ID:"flood",Event:"Flood Watch",Status:"Actual",Severity:"Severe",Certainty:"Possible",
    Onset:"2026-12-27T13:00:00-05:00",Expires:"2026-12-27T07:00:00-05:00",Ends:"2026-12-28T07:00:00-05:00"};
const official = (rows,time=now) => A.officialRows(entity(rows),time);
assert.equal(official([flood],now-1).length,0,"future watch must not show");
assert.equal(official([flood])[0].end,at(flood.Ends),"bulletin expiry before onset must not hide active watch");
assert.equal(official([flood])[0].tone,"amber");
assert.equal(official([flood],at(flood.Ends)-1).length,1);
assert.equal(official([flood],at(flood.Ends)).length,0);
assert.equal(official([{...flood,Ends:null,Expires:iso(now+1000)}])[0].end,now+1000);
assert.equal(official([{...flood,Ends:"malformed",Expires:iso(now+1000)}])[0].end,now+1000);
assert.equal(official([{...flood,Ends:null,Expires:null}])[0].end,null);
assert.equal(official([{...flood,Status:"Test"}]).length,0);
assert.equal(official([{...flood,Status:"Exercise"}]).length,0);
assert.equal(official([{...flood,messageType:"Cancel"}]).length,0);
assert.equal(official([{...flood,MessageType:"Cancel"},flood]).length,0);
assert.equal(official([{...flood,Event:"Flood Warning",Onset:iso(now+3600000)}])[0].tone,"red");
assert.equal(official([{...flood,Certainty:"Observed"}])[0].tone,"orange");
assert.equal(official([{...flood,Severity:"Minor",Certainty:"Likely",Event:"Wind Advisory"}])[0].tone,"info");
assert.equal(official([{...flood,Event:"Flood Warning",Sent:iso(now+1000)}]).length,0);
assert.equal(official([{...flood,Sent:iso(now-1000)}, {...flood,Sent:iso(now-500),message_type:"Cancel"}]).length,0);
assert.equal(official([{...flood,Sent:iso(now-500)}, {...flood,Sent:iso(now-1000),message_type:"Cancel"}]).length,1);
assert.equal(official([{properties:{...flood}}]).length,1);
assert.equal(A.officialRows({state:"unavailable",attributes:{Alerts:[flood]}},now).length,0);
assert.equal(official([null,{}, {Event:5}]).length,0);
assert.equal(official([flood,{...flood,ID:"warning",Event:"Flood Warning"}])[0].title,"Flood Warning");
const many = [1,2,3,4,5].map(n => ({...flood,ID:String(n),Event:"Flood Watch " + n}));
assert.equal(A.rows({nws:entity(many)},cfg,now,true)[3].title,"+2 more weather alerts");
assert.deepEqual(A.rows({nws:entity([flood])},cfg,now,false),[]);

const strike = (age, value, unit="mi", online="on", active="off") => ({
    online:{state:online}, time:{state:iso(now-age)},
    distance:{state:String(value),attributes:{unit_of_measurement:unit}},active:{state:active}
});
const lightning = s => A.lightningRow(s,cfg,now);
assert.equal(lightning(strike(1000,4.2)).detail,"4.2 mi");
assert.equal(lightning(strike(29*60000+59999,15)).title,"Lightning Nearby");
assert.equal(lightning(strike(30*60000,4.2)),null);
assert.equal(lightning(strike(-1,4.2)),null);
assert.equal(lightning(strike(1000,15.01)),null);
assert.equal(lightning(strike(1000,24.14,"km")).detail,"24.1 km");
assert.equal(lightning(strike(1000,24.15,"km")),null);
assert.equal(lightning(strike(1000,-1)),null);
assert.equal(lightning(strike(1000,0)).detail,"0.0 mi");
assert.equal(lightning(strike(1000,"unknown")).title,"Lightning Detected");
assert.equal(lightning(strike(1000,1,"m")).detail,"");
assert.equal(lightning(strike(1000,4.2,"mi","off")),null);
assert.equal(lightning(strike(1000,4.2,"mi","unavailable")),null);
assert.equal(lightning({online:{state:"on"},active:{state:"on"}}).title,"Lightning Detected");
assert.equal(lightning({online:{state:"off"},active:{state:"on"}}),null);
assert.equal(lightning({online:{state:"on"},active:{state:"on"},time:{state:iso(now-30*60000)}}),null);
assert.equal(A.rows({...strike(10,4.2),nws:entity([flood])},cfg,now,true)[1].title,"Lightning Nearby");

// Independent layer extents for every condition, both celestial variants and travel extrema.
const b = {
  sun:[181,53,363,235],moon:[200,74,388,211], "partial-sun":[85,30,230,176],"partial-moon":[100,47,250,157],
  "wind-sun":[147,47,280,180],"wind-moon":[161,62,298,162],
  distantCloud:[278,113,386,155],clouds:[35,168,379,307],overcast:[35,168,419,323],"wind-cloud":[54,64,319,171],
  wind:[41,142,401,331],fogBack:[11,157,421,327],fogFront:[61,196,421,287],storm:[333,155,383,241],
  unusual:[245,115,423,277],rain1:[31,90,436,378],rain2:[45,70,354,373],
  heavy1:[23,90,436,396],heavy2:[26,66,447,395],snow1:[37,89,437,361],snow2:[50,65,448,349],
  hail1:[33,88,438,362],hail2:[49,64,449,350]
};
function layers(c,n) {
    const celestial=n?"moon":"sun";
    return ({
        sunny:[celestial],"clear-night":[celestial],partlycloudy:["partial-"+celestial,"distantCloud","clouds"],
        cloudy:["distantCloud","overcast"],windy:["wind-"+celestial,"wind"],"windy-variant":["wind-cloud","wind"],
        fog:["fogBack","fogFront"],exceptional:["unusual"],lightning:["clouds","storm"],
        "lightning-rainy":["clouds","storm","rain1","rain2"],rainy:["rain1","rain2"],pouring:["heavy1","heavy2"],
        snowy:["snow1","snow2"],"snowy-rainy":["snow1","snow2","rain1","rain2"],hail:["hail1","hail2"]
    })[c];
}
let checks=0;
for(const c of Object.keys(Art.extents))
  for(const night of [false,true])
    for(const animated of [false,true])
      for(const [width,height,u] of [[337,324,2],[168.5,162,1],[200,150,1]]) {
        const l=Art.layout(width,height,u,c,night,animated,true), scale=l.width/490;
        assert.ok(scale>0 && Math.abs(l.height/404-scale)<1e-8);
        for (const mark of layers(c,night)) {
          const falling=/^(rain|heavy|snow|hail)[12]$/.test(mark);
          const dx=animated?(falling?[-7,7]:[-3,6]):[0,0];
          const dy=animated&&falling?[-16,16]:[0,0];
          const [x1,y1,x2,y2]=b[mark];
          assert.ok(l.x+scale*x1+dx[0]*u>=-1e-8,c+" left");
          assert.ok(l.x+scale*x2+dx[1]*u<=width+1e-8,c+" right");
          assert.ok(l.y+scale*y1+dy[0]*u>=-1e-8,c+" top");
          assert.ok(l.y+scale*y2+dy[1]*u<=height+1e-8,c+" bottom");
          checks+=4;
        }
      }
console.log("Native screensaver alert lifecycle and "+checks+" artwork envelope checks passed");
