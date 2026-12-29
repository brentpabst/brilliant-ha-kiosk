// Read-only weather projection for the room-first native panel. No household IDs,
// external polling, or generated weather values. Local station readings override
// configured provider current attributes only while the station is available.
var ICONS = {"clear-night":"weather-night",cloudy:"weather-cloudy",exceptional:"alert-circle-outline",
    fog:"weather-fog",hail:"weather-hail",lightning:"weather-lightning","lightning-rainy":"weather-lightning-rainy",
    partlycloudy:"weather-partly-cloudy",pouring:"weather-pouring",rainy:"weather-rainy",snowy:"weather-snowy",
    "snowy-rainy":"weather-snowy-rainy",sunny:"weather-sunny",windy:"weather-windy","windy-variant":"weather-windy-variant"};
var WORDS = {"clear-night":"Clear",partlycloudy:"Partly Cloudy","lightning-rainy":"Thunderstorms",lightning:"Thunderstorms",
    rainy:"Rain",pouring:"Heavy Rain",snowy:"Snow","snowy-rainy":"Sleet","windy-variant":"Windy",exceptional:"Alert"};
var aliases={apparentTemperature:"feels_like",windSpeed:"wind_speed",windBearing:"wind_bearing",windGust:"wind_gust",
    dewPoint:"dew_point",pressure:"sea_level_pressure",pressureTrend:"pressure_trend",rainRate:"rain_rate",rainToday:"rain_today",
    rainIntensity:"rain_intensity",forecastOutlook:"forecast_outlook",stationOnline:"station_online",isRaining:"is_raining"};
function valid(s){return s!==undefined && s!==null && s!=="" && s!=="unknown" && s!=="unavailable";}
function num(v){if(!valid(v)||typeof v==="boolean"||String(v).trim()==="")return null;var n=Number(v);return isFinite(n)?n:null;}
function entityId(context,key) {var m=context&&context.weatherSensors||{};return m[key]||m[aliases[key]]||"";}
function entity(get,id){var s=id?get(id):null;return s&&valid(s.state)?s:null;}
function reading(s, key, fallbackUnit){var a=s&&s.attributes||{},v=key?a[key]:s&&s.state;return {value:num(v),unit:String(fallbackUnit||a.unit_of_measurement||"").trim()};}
function fmt(n,places){return n===null||n===undefined?"—":n.toFixed(places);}
function measure(r,places){return r.value===null?"—":fmt(r.value,places)+(r.unit?" "+r.unit:"");}
function temp(r,places){return r.value===null?"—":fmt(r.value,places)+(r.unit?(r.unit.charAt(0)==="°"?"":" ")+r.unit:"");}
function compactTemp(v){return num(v)===null?"—":fmt(num(v),0)+"°";}
function cond(s){return WORDS[s]||(ICONS[s]?s.charAt(0).toUpperCase()+s.slice(1):"Unavailable");}
function icon(s,night){if(s==="partlycloudy"&&night)return "weather-night-partly-cloudy";return ICONS[s]||"weather-cloudy-alert";}
function compass(deg){if(typeof deg==="string"&&/^(N|NNE|NE|ENE|E|ESE|SE|SSE|S|SSW|SW|WSW|W|WNW|NW|NNW)$/i.test(deg))return deg.toUpperCase();
    var n=num(deg);return n===null?"":["N","NNE","NE","ENE","E","ESE","SE","SSE","S","SSW","SW","WSW","W","WNW","NW","NNW"][Math.round(((n%360+360)%360)/22.5)%16];}
function knots(value,unit){var rates={"kt":1,"kts":1,"kn":1,"knots":1,"mph":0.868976,"mi/h":0.868976,"km/h":0.539957,"kph":0.539957,"m/s":1.943844};
    var factor=rates[String(unit).toLowerCase()];return factor&&value!==null?value*factor:null;}
function windText(r,dir){if(r.value===null||r.value<0)return "—";var k=knots(r.value,r.unit);if(k!==null&&k<1)return "Calm";
    return measure(r,1)+(dir?" "+dir:"");}
function trend(s){s=String(s||"").toLowerCase().replace(/[_-]/g," ");if(/rising|increasing|up/.test(s))return "↑";
    if(/falling|decreasing|down/.test(s))return "↓";if(/steady|stable/.test(s))return "→";return "";}
function snapshot(context,get,connected,now){
    context=context||{};var getSafe=connected?get:function(){return null;};
    var w=entity(getSafe,context.weather),a=w&&w.attributes||{},sun=entity(getSafe,"sun.sun");
    var stId=entityId(context,"stationOnline"),st=entity(getSafe,stId);
    var online=!stId||(st&&st.state==="on"),stationIssue=!!stId&&!online&&["temperature","apparentTemperature","windSpeed","windBearing","windGust","humidity","dewPoint","pressure","rainRate","rainToday"].some(function(k){return !!entityId(context,k);});
    function sensor(k){return online?entity(getSafe,entityId(context,k)):null;}
    function m(k,attr,unitAttr){var s=sensor(k),r=reading(s,null,null);if(r.value!==null)return r;
        return reading(w,attr,a[unitAttr]);}
    function station(k){return reading(sensor(k),null,null);}
    var temperature=m("temperature","temperature","temperature_unit"),apparent=m("apparentTemperature","apparent_temperature","temperature_unit"),
        wind=m("windSpeed","wind_speed","wind_speed_unit"),gust=m("windGust","wind_gust_speed","wind_speed_unit"),humidity=m("humidity","humidity","humidity_unit"),
        dew=m("dewPoint","dew_point","temperature_unit"),pressure=m("pressure","pressure","pressure_unit"),rain=station("rainRate"),today=station("rainToday");
    if(humidity.value!==null&&!humidity.unit)humidity.unit="%";
    if(gust.value===null&&w&&num(a.wind_gust)!==null)gust=reading(w,"wind_gust",a.wind_speed_unit);
    var direction=sensor("windBearing"),weatherState=sensor("condition"),condition=weatherState&&ICONS[weatherState.state]?weatherState.state:w&&w.state||"";
    var rainState=sensor("isRaining"),wet=rainState&&rainState.state==="on" || rain.value!==null&&rain.value>0;
    if(wet&&!/rain|pouring|lightning|snow|hail/.test(condition))condition="rainy";
    var intensity=sensor("rainIntensity"),rword=String(intensity&&intensity.state||"").toLowerCase().replace(/[_-]/g," ").replace(/ rain$/,"").trim();
    if(!wet||!["very light","light","moderate","heavy","very heavy","extreme"].includes(rword))rword="";
    var rainParts=[];
    if(wet){rainParts.push(rword?rword.charAt(0).toUpperCase()+rword.slice(1)+" Rain":"Rain");if(rain.value!==null&&rain.value>0)rainParts.push(measure(rain,2));}
    if(today.value!==null&&today.value>0)rainParts.push(measure(today,2)+" Today");
    var pressureSensor=sensor("pressure"),pressureEntity=pressureSensor&&num(pressureSensor.state)!==null?entityId(context,"pressure"):(w&&num(a.pressure)!==null?context.weather:"");
    var trendSensor=sensor("pressureTrend"), outlookSensor=entity(getSafe,entityId(context,"forecastOutlook")||entityId(context,"summary"));
    var outlookAttributes=outlookSensor&&outlookSensor.attributes||{};
    var updated=Date.parse(outlookAttributes.updated_at || (outlookSensor&&outlookSensor.last_updated) || "");
    var age=(isFinite(now)?now:Date.now())-updated;
    // A cached narrative must not outlive a stalled source. Actual hourly forecasts
    // remain available as the fallback; never present an old forecast as current.
    var freshOutlook=isFinite(age)&&age>=-5*60000&&age<=60*60000;
    function validNarrative(value,limit){
        return typeof value==="string"&&value.trim().length>0&&value.length<=limit&&!/^[-+]?[\d.]+$/.test(value.trim())&&!/^\d{4}-\d\d-\d\dT/.test(value)?value.trim():"";
    }
    var shortOutlook=freshOutlook?validNarrative(outlookSensor&&outlookSensor.state,500):"";
    var longOutlook=freshOutlook?validNarrative(outlookAttributes.long_outlook || outlookAttributes.summary || outlookAttributes.outlook || outlookAttributes.short_summary,800):"";
    var summary=longOutlook||shortOutlook;
    // If an authoritative pressure trend is absent, do not manufacture one; history may be
    // sparse and measurement precision varies. Use only legitimate trend state.
    return {condition:condition,conditionLabel:cond(condition),icon:icon(condition,sun&&sun.state==="below_horizon"),
        night:sun?sun.state==="below_horizon":condition==="clear-night",temperature:temperature,
        feelsLike:temperature.value!==null&&apparent.value!==null&&temperature.unit===apparent.unit&&fmt(temperature.value,1)!==fmt(apparent.value,1)?temp(apparent,1):"",
        wind:windText(wind,compass(direction?direction.state:a.wind_bearing)),gust:gust.value!==null&&gust.value>0?measure(gust,1):"",
        humidity:humidity.value!==null?fmt(humidity.value,0)+(humidity.unit==="%"?"%":humidity.unit?" "+humidity.unit:""):"—",
        dewPoint:temp(dew,1),pressure:pressure,pressureEntity:pressureEntity,pressureTrend:trendSensor?trend(trendSensor.state):"",
        rainText:rainParts.join(" · "),stationIssue:stationIssue,summary:summary,shortOutlook:shortOutlook,
        connected:!!connected,providerAvailable:!!w};
}
function dateMs(v){if(typeof v==="number")return v>1e12?v:v*1000;return Date.parse(v);}
function hourly(list,now){return (list||[]).filter(function(r){var t=dateMs(r.datetime);return isFinite(t)&&t>=now-3600000&&t<=now+24*3600000;}).sort(function(a,b){return dateMs(a.datetime)-dateMs(b.datetime);}).slice(0,24);}
function daily(list,now){var d=new Date(now);d.setHours(0,0,0,0);var cutoff=d.getTime()-12*3600000;return (list||[]).filter(function(r){return isFinite(dateMs(r.datetime))&&dateMs(r.datetime)>=cutoff;}).sort(function(a,b){return dateMs(a.datetime)-dateMs(b.datetime);}).slice(0,7);}
function dailyRange(list){var vals=[];(list||[]).forEach(function(r){var h=num(r.temperature),l=num(r.templow);if(h!==null)vals.push(h);if(l!==null)vals.push(l);});return vals.length?{low:Math.min.apply(null,vals),high:Math.max.apply(null,vals)}:{low:0,high:0};}
function probability(v){var n=num(v);return n===null||n<0||n>100?"—":fmt(n,0)+"%";}
function dateLabel(ms){var d=new Date(ms),h=d.getHours(),m=d.getMinutes();return (h%12||12)+(m?":"+("0"+m).slice(-2):"")+(h<12?" AM":" PM");}
function isWet(r){return r&&(/rain|pouring|lightning|snow|hail/.test(r.condition)||num(r.precipitation_probability)>=60);}
function weatherEvidence(r){return r&&(!!ICONS[r.condition]||num(r.precipitation_probability)!==null);}
function outlook(weather,hourList,dayList,now){
    var provider=String(weather.summary||"").trim();if(provider&&provider.length<=800)return provider;
    var next=hourly(hourList,now).filter(function(r){return dateMs(r.datetime)>=now&&weatherEvidence(r);}).slice(0,12);
    if(!next.length)return "";
    var startWet=isWet({condition:weather.condition}),change=null;
    for(var i=0;i<next.length;i++){if(!!isWet(next[i])!==!!startWet){change=next[i];break;}}
    var result="";
    if(change)result=startWet?"Wet weather may ease by "+dateLabel(dateMs(change.datetime))+".":"Precipitation possible by "+dateLabel(dateMs(change.datetime))+".";
    else result=startWet?"Wet conditions continue through "+dateLabel(dateMs(next[next.length-1].datetime))+".":"No significant precipitation indicated through "+dateLabel(dateMs(next[next.length-1].datetime))+".";
    var first=next[0],last=next[next.length-1],f=num(first.temperature),l=num(last.temperature);
    if(f!==null&&l!==null&&Math.abs(f-l)>=2)result+=" "+(l>f?"Warmer":"Cooler")+" by "+dateLabel(dateMs(last.datetime))+" ("+compactTemp(l)+").";
    var nextDay=new Date(now);nextDay.setDate(nextDay.getDate()+1);
    var tomorrow=(dayList||[]).filter(function(r){return new Date(r.datetime).toDateString()===nextDay.toDateString();})[0];
    if(tomorrow){var h=num(tomorrow.temperature),low=num(tomorrow.templow);if(h!==null&&low!==null&&ICONS[tomorrow.condition])result+=" "+cond(tomorrow.condition)+" tomorrow, "+compactTemp(low)+"–"+compactTemp(h)+".";}
    return result;
}
function historyPoints(rows,entity,unit,start,end){
    var isWeather=String(entity).indexOf("weather.")===0;
    return (Array.isArray(rows)?rows:[]).map(function(r){
        var a=r.attributes||r.a||{},v=isWeather?num(a.pressure):num(r.state!==undefined?r.state:r.s),
            ru=isWeather?a.pressure_unit:a.unit_of_measurement,t=dateMs(r.last_updated||r.lu||r.last_changed||r.lc);
        if(!isFinite(t)||t>end)return null;
        // Full history response carries units on each row. Incompatible or absent units
        // cannot safely be stitched to the current measurement.
        if(!ru||String(ru)!==String(unit))v=null;
        return {time:Math.max(start,t),value:v};
    }).filter(function(r){return r!==null;}).sort(function(a,b){return a.time-b.time;});
}
function graph(points,start,end){
    var vals=points.filter(function(p){return p.value!==null;}).map(function(p){return p.value;});
    if(vals.length<2||!(end>start))return [];
    var lo=Math.min.apply(null,vals),hi=Math.max.apply(null,vals),segments=[],line=[];
    function close(){if(line.length>1)segments.push(line);line=[];}
    // Preserve recorder unavailable and unknown gaps; no interpolation across them.
    points.forEach(function(p){if(p.value===null){close();return;}line.push({x:Math.min(1,Math.max(0,(p.time-start)/(end-start))),y:hi===lo?.5:1-(p.value-lo)/(hi-lo)});});close();
    return segments;
}
function endText(end,now){if(end===null||!isFinite(end))return "";var d=new Date(end),n=new Date(now),same=d.toDateString()===n.toDateString();return "Until "+(same?"":["Sun","Mon","Tue","Wed","Thu","Fri","Sat"][d.getDay()]+" ")+dateLabel(end);}
if(typeof module!=="undefined")module.exports={snapshot:snapshot,entityId:entityId,icon:icon,cond:cond,fmt:fmt,measure:measure,temp:temp,compactTemp:compactTemp,probability:probability,historyPoints:historyPoints,graph:graph,hourly:hourly,daily:daily,dailyRange:dailyRange,outlook:outlook,endText:endText,knots:knots,windText:windText};
