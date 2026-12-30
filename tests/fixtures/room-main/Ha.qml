pragma Singleton
import QtQuick 2.15

// Synthetic HA transport for the actual native main.qml integration test. Never bundled.
Item {
    id: ha
    property bool connected:false
    property bool statesReady:false
    property bool loaded:false
    property var _used:({})
    property var _seen:({})
    property string status:"connecting"
    property string baseUrl:""
    property string token:""
    property double downSince:0
    property int rev:0
    property int freshRev:0
    property int seq:0
    property var calls:[]
    property string fixture:readUrl(Qt.resolvedUrl("fixture.env"))
    property bool playing: fixture.indexOf("TEST_VARIANT=music")>=0
    property bool rain: fixture.indexOf("TEST_VARIANT=rain")>=0
    property bool timers: fixture.indexOf("TEST_VARIANT=timer")>=0
    property var states: ({})
    signal entityUpdated(string entityId)
    signal statesLoaded()
    signal roomRegistryUpdated()
    signal lovelaceUpdated(string urlPath)
    signal callFailed(int id,string message)
    signal callDone(int id)
    signal allLoaded()
    function entityFresh(id){return !!_seen[id]}
    function _bumpFresh(){freshRev++}
    function want(text){}
    function readUrl(url) {var x=new XMLHttpRequest();try{x.open("GET",url,false);x.send();return x.responseText||""}catch(e){return ""}}
    function readFile(path) {
        if(path==="/etc/ha-kiosk/kiosk.env") return fixture;
        if(path.indexOf("assist-timers.json")>=0 && timers) return JSON.stringify({version:1,observed_ms:Date.now(),timers:[{id:"tea",name:"Tea",active:true,total_ms:600000,remaining_ms:360000},{id:"bread",name:"Bread",active:false,total_ms:900000,remaining_ms:735000}]});
        if(path.indexOf("layout-cache.json")>=0) return "";
        return "";
    }
    function answered(x){return x.readyState===XMLHttpRequest.DONE}
    function get(id){_used[id]=true;return states[id]||null}
    function watchRoomRegistry(){}
    function start(){ Qt.callLater(function(){
        connected=true;status="connected";var now=Date.now();
        states=({
            "light.fan_light":{state:"on",attributes:{friendly_name:"Example Room Panel (MQTT) Fan Light",brightness:191,supported_color_modes:["brightness"]}},
            "light.ceiling_fan":{state:"on",attributes:{friendly_name:"Example Room Panel (MQTT) Fan",supported_color_modes:["onoff"]}},
            "light.entry":{state:"off",attributes:{friendly_name:"Entry Light",supported_color_modes:["onoff"]}},
            "switch.camera_privacy":{state:"off",attributes:{friendly_name:"Camera Privacy"}},
            "switch.camera_person_detection":{state:"on",attributes:{friendly_name:"Person Detection"}},
            "switch.speaker_night_sound":{state:"on",attributes:{friendly_name:"Night Sound"}},
            "switch.hvac_away":{state:"off",attributes:{friendly_name:"Away Mode"}},
            "switch.panel_voice":{state:"on",attributes:{friendly_name:"Voice Service"}},
            "light.other":{state:"on",attributes:{friendly_name:"Other Room",supported_color_modes:["brightness"],brightness:191}},
            "climate.main":{state:"heat",attributes:{friendly_name:"Lennox",supported_features:9,current_temperature:74,current_humidity:40,temperature:74,min_temp:60,max_temp:85,target_temp_step:1,hvac_modes:["off","heat","cool","auto"],fan_modes:["auto","on","circulate"],fan_mode:"auto",hvac_action:"idle"}},
            "climate.room":{state:"heat",attributes:{friendly_name:"Room Climate",current_temperature:73.2}},
            "select.room_activity":{state:"Active",attributes:{options:["Active","Inactive"]}},
            "cover.vent":{state:"open",attributes:{current_position:100}},
            "cover.offline":{state:"unavailable",attributes:{}},
            "fan.purifier":{state:"on",attributes:{friendly_name:"Air Purifier",supported_features:1,percentage:50}},
            "media_player.room":{state:playing?"playing":"paused",attributes:{friendly_name:"Example Room",supported_features:674365,volume_level:.34,media_title:"Evening Jazz",media_artist:"Sonos",media_duration:222,media_position:84,media_position_updated_at:new Date(now).toISOString(),group_members:["media_player.room","media_player.kitchen"],source_list:["Line In","TV"],source:"Line In"}},
            "media_player.kitchen":{state:playing?"playing":"paused",attributes:{friendly_name:"Kitchen",supported_features:674365,volume_level:.25,group_members:["media_player.room","media_player.kitchen"]}},
            "media_player.deck":{state:"idle",attributes:{friendly_name:"Deck",supported_features:674365,volume_level:.2}},
            "weather.test":{state:rain?"rainy":"clear-night",attributes:{temperature:rain?56.8:37.8,temperature_unit:"°F",humidity:rain?96:88,dew_point:rain?55:35,pressure:29.91,pressure_unit:"inHg",wind_speed:rain?7.4:0,wind_bearing:225,wind_speed_unit:"mph",precipitation_unit:"in"}},
            "sun.sun":{state:rain?"above_horizon":"below_horizon",attributes:{elevation:rain?20:-20}},
            "sensor.pressure":{state:rain?"29.72":"29.91",attributes:{unit_of_measurement:"inHg"}},
            "sensor.pressure_trend":{state:rain?"falling":"steady",attributes:{}},
            "sensor.rain_rate":{state:rain?"0.23":"0",attributes:{unit_of_measurement:"in/h"}},
            "sensor.rain_today":{state:rain?"0.44":"0",attributes:{unit_of_measurement:"in"}},
            "sensor.rain_intensity":{state:rain?"moderate":"none",attributes:{}},
            "sensor.wind_gust":{state:rain?"13.2":"0",attributes:{unit_of_measurement:"mph"}},
            "sensor.feels_like":{state:rain?"54.2":"37.8",attributes:{unit_of_measurement:"°F"}},
            "sensor.outlook":{state:rain?"Showers taper later this morning.":"Clear and cool through the morning.",attributes:{updated_at:new Date(now-60000).toISOString(),long_outlook:rain?"Rain continues through early morning, then gradually tapers. Cooler and partly cloudy later today.":"Clear and cool through the morning, then gradually warming with partly cloudy skies this afternoon."}},
            "sensor.alerts":{state:timers?"1":"0",attributes:{Alerts:timers?[{Event:"Flood Watch",Status:"Actual",ID:"watch",Severity:"Severe",Certainty:"Possible",Onset:new Date(now-3600000).toISOString(),Ends:new Date(now+43200000).toISOString()}]:[]}}
        });
        for(var id in states){_seen[id]=true;}
        _bumpFresh();
        statesReady=true;loaded=true;rev++;statesLoaded();allLoaded();
    });}
    function send(msg,cb){
        var id=++seq;calls=calls.concat([msg]);if(!cb)return id;
        Qt.callLater(function(){var r=[];switch(msg.type){
        case "config/area_registry/list":r=[{area_id:"room",name:"Example Room",floor_id:"second"},{area_id:"kitchen",name:"Kitchen"},{area_id:"deck",name:"Deck"},{area_id:"other",name:"Other Room"}];break;
        case "config/floor_registry/list":r=[{floor_id:"second",name:"2nd Floor"}];break;
        case "get_config":r={unit_system:{temperature:"°F"}};break;
        case "config/device_registry/list":r=[{id:"panel",area_id:"room",manufacturer:"Brilliant"},{id:"lennox",area_id:"room",manufacturer:"Lennox"},{id:"flair",area_id:"room",manufacturer:"Flair"},{id:"blueair",area_id:"room",manufacturer:"Blueair"},{id:"sonos1",area_id:"room",manufacturer:"Sonos"},{id:"sonos2",area_id:"kitchen",manufacturer:"Sonos"},{id:"sonos3",area_id:"deck",manufacturer:"Sonos"}];break;
        case "config/entity_registry/list_for_display":r={entities:[
          {ei:"light.fan_light",di:"panel",ai:"room",pl:"mqtt",ic:"mdi:ceiling-fan-light"},
          {ei:"light.ceiling_fan",di:"panel",ai:"room",pl:"mqtt",ic:"mdi:ceiling-fan"},
          {ei:"switch.camera_privacy",ai:"room",pl:"unifiprotect"},{ei:"switch.camera_person_detection",ai:"room",pl:"unifiprotect"},
          {ei:"switch.speaker_night_sound",di:"sonos1",ai:"room",pl:"sonos"},{ei:"switch.hvac_away",di:"flair",ai:"room",pl:"flair"},
          {ei:"switch.panel_voice",di:"panel",ai:"room",pl:"mqtt"},
          {ei:"light.entry",ai:"other",pl:"mqtt",en:"Entry Light"},{ei:"light.other",ai:"other",pl:"mqtt"},
          {ei:"climate.main",di:"lennox",ai:"room",pl:"lennox"},{ei:"climate.room",di:"flair",ai:"room",pl:"flair"},
          {ei:"select.room_activity",di:"flair",ai:"room",pl:"flair"},{ei:"cover.vent",di:"flair",ai:"room",pl:"flair"},{ei:"cover.offline",di:"flair",ai:"room",pl:"flair"},
          {ei:"fan.purifier",di:"blueair",ai:"room",pl:"blueair"},{ei:"media_player.room",di:"sonos1",ai:"room",pl:"sonos"},{ei:"media_player.kitchen",di:"sonos2",ai:"kitchen",pl:"sonos"},{ei:"media_player.deck",di:"sonos3",ai:"deck",pl:"sonos"}
        ]};break;
        case "history/history_during_period":var now=Date.now(), points=[];for(var i=0;i<24;i++)points.push({s:String(rain?30.03-i*.012+(i%3)*.02:29.90+(i%4)*.012),lu:(now-(24-i)*3600000)/1000,a:{unit_of_measurement:"inHg"}});r={"sensor.pressure":points};break;
        case "media_player/browse_media":r={children:[{title:"Evening Jazz",can_play:true,media_content_id:"favorite:demo",media_content_type:"music"}]};break;
        }cb({success:true,result:r});});return id;
    }
    function getForecast(id,period,cb){var now=Date.now(),out=[];for(var i=0;i<(period==="daily"?7:24);i++)out.push({datetime:new Date(now+i*(period==="daily"?86400000:3600000)).toISOString(),temperature:period==="daily"?(rain?61-Math.round(i%3*1.5):52+i):(rain?Math.max(48,57-Math.round(i*.6)):38+Math.round(i*.4)),templow:(rain?49:34)+Math.round(i/2),condition:period==="daily"?(rain&&i<2?"rainy":i%3===0?"cloudy":"partlycloudy"):i===0?(rain?"rainy":"clear-night"):rain&&i<7?"rainy":"partlycloudy",precipitation_probability:period==="daily"?(rain&&i<2?75:i%3===0?20:0):rain&&i<7?85:0});Qt.callLater(function(){cb(out)});}
    function callService(domain,service,data,entity){calls=calls.concat([{domain:domain,service:service,data:data,entity:entity}]);return ++seq}
    function ring(){return {stream:""}} function stillEntity(id){return id} function stillAge(){return ""} function keepWarm(){} function stillFailed(){}
}
