import QtQuick 2.15
import "."
import "RoomWeather.js" as Weather
import "ScreensaverWeatherArt.js" as WeatherArt

// Contents of the fixed-size contextual Room glance; the parent supplies the card
// and title. Only live HA data is used.
Column {
    id: glance
    property var context: ({})
    property date now: new Date()
    property bool active: visible
    property string effectMode: "full"
    property var alertRows: []
    readonly property var snapshot: source.snapshot
    readonly property var highLow: source.daily.length ? source.daily[0] : null
    spacing: 6*Theme.u
    RoomWeatherData {id:source; context:glance.context; now:glance.now;active:glance.active}
    Item {
        width:parent.width;height:71*Theme.u
        Column {
            width:parent.width*.58; spacing:0
            Row {width:parent.width;spacing:2*Theme.u
                Label {width:Math.min(implicitWidth,parent.width-glanceUnit.implicitWidth-parent.spacing);size:40;font.family:Theme.displayFont
                    text:Weather.fmt(glance.snapshot.temperature.value,1);fontSizeMode:Text.HorizontalFit;minimumPixelSize:28*Theme.u}
                Label {id:glanceUnit;size:19;font.family:Theme.displayFont;topPadding:3*Theme.u
                    text:glance.snapshot.temperature.value!==null?glance.snapshot.temperature.unit:""}
            }
            Label {width:parent.width;size:13;color:Theme.textDim; text:glance.snapshot.conditionLabel+(glance.highLow?" · H "+Weather.compactTemp(glance.highLow.temperature)+" L "+Weather.compactTemp(glance.highLow.templow):"")}
        }
        Item {
            width:parent.width*.40;height:parent.height;anchors.right:parent.right;clip:true
            readonly property var artLayout:WeatherArt.layout(width,height,Theme.u,glance.snapshot.condition,glance.snapshot.night,glance.effectMode==="full",Theme.custom)
            AmbientWeather {
                id:art; x:parent.artLayout.x;y:parent.artLayout.y;width:parent.artLayout.width;height:parent.artLayout.height
                clipArtwork:false;condition:glance.snapshot.condition;night:glance.snapshot.night;effectMode:glance.effectMode;running:glance.active
            }
            Icon { anchors.centerIn:parent;visible:!art.artReady&&glance.snapshot.providerAvailable;name:glance.snapshot.icon;size:37;color:Theme.blue }
        }
    }
    Label { visible:!!glance.snapshot.shortOutlook; width:parent.width; size:11; color:Theme.textDim
        text:glance.snapshot.shortOutlook; textFormat:Text.PlainText; elide:Text.ElideRight }
    Rectangle {width:parent.width;height:1;color:Theme.border}
    Item {
        width:parent.width;height:40*Theme.u
        Row {
            anchors.fill:parent; visible:source.hourly.length>0
            Repeater {
                model:Math.min(4,Math.ceil(source.hourly.length/2))
                Column {
                    readonly property var forecast:source.hourly[index*2]
                    width:parent.width/4; spacing:1*Theme.u
                    Label {size:11;color:Theme.textDim;anchors.horizontalCenter:parent.horizontalCenter;
                        text:index===0&&new Date(forecast.datetime).getTime()<=glance.now.getTime()?"Now":Qt.formatTime(new Date(forecast.datetime),"h AP")}
                    Row {
                        anchors.horizontalCenter:parent.horizontalCenter;spacing:3*Theme.u
                        Icon {name:Weather.icon(parent.parent.forecast.condition,parent.parent.forecast.is_daytime===false);size:17;color:Theme.blue;anchors.verticalCenter:parent.verticalCenter}
                        Label {text:Weather.compactTemp(parent.parent.forecast.temperature);size:14;anchors.verticalCenter:parent.verticalCenter}
                    }
                }
            }
        }
        Label { anchors.centerIn:parent;visible:!source.hourly.length;text:glance.snapshot.connected?"Hourly forecast unavailable":"Weather unavailable";size:12;color:Theme.textDim }
    }
}
