import QtQuick 2.15
import "."
import "RoomWeather.js" as Weather
import "ScreensaverWeatherArt.js" as WeatherArt

// Content of the Weather tab. The room-first page owns scrolling and navigation.
Column {
    id: page
    property var context: ({})
    property date now: new Date()
    property bool active: visible
    property string effectMode: "full"
    property var alertRows: []
    // The parent normally supplies the same compact alert strip under the header.
    property bool showAlerts: false
    readonly property var snapshot: source.snapshot
    readonly property var highLow: source.daily.length ? source.daily[0] : null
    readonly property string outlook:Weather.outlook(snapshot,source.hourly,source.daily,now.getTime())
    readonly property var range:Weather.dailyRange(source.daily)
    spacing:Theme.gap

    RoomWeatherData {id:source;context:page.context;now:page.now;active:page.active;includeHistory:true}

    component Header: Label {
        size:12;color:Theme.textDim;font.weight:Font.DemiBold;font.letterSpacing:.65*Theme.u
    }
    component PanelCard: Rectangle {
        default property alias contents:body.data
        property real itemGap:9*Theme.u
        width:parent.width;height:body.height+2*Theme.pad
        radius:Theme.radius;color:Theme.card;border.color:Theme.border;border.width:1
        Column {id:body;x:Theme.pad;y:Theme.pad;spacing:parent.itemGap;width:parent.width-2*Theme.pad}
    }
    component Separator: Rectangle {width:parent.width;height:1;color:Theme.border}
    component Metric: Column {
        property string title:"";property string value:"";property string symbol:""
        width:(parent.width-Theme.gap)/2;spacing:3*Theme.u
        Row {
            spacing:5*Theme.u
            Icon {name:parent.parent.symbol;size:14;color:Theme.textDim;anchors.verticalCenter:parent.verticalCenter}
            Label {text:parent.parent.title;size:12;color:Theme.textDim;anchors.verticalCenter:parent.verticalCenter}
        }
        Label {width:parent.width;text:parent.value;size:19;fontSizeMode:Text.HorizontalFit;minimumPixelSize:13*Theme.u}
    }

    PanelCard {
        visible:page.showAlerts&&page.alertRows.length>0
        itemGap:5*Theme.u
        Repeater {
            model:page.alertRows
            Row {
                width:parent.width;spacing:5*Theme.u
                readonly property color ink:modelData.tone==="red"?Theme.red:modelData.tone==="orange"?Theme.orange:modelData.tone==="amber"?Theme.amber:Theme.info
                Icon {name:modelData.icon;size:17;color:parent.ink;anchors.verticalCenter:parent.verticalCenter}
                Label {width:parent.width-25*Theme.u;wrapMode:Text.WordWrap;elide:Text.ElideNone;size:12;color:parent.ink;
                    text:modelData.title+(modelData.detail?" · "+modelData.detail:"")+(modelData.end!==null?" · "+Weather.endText(modelData.end,page.now.getTime()):"")}
            }
        }
    }

    PanelCard {
        Header {text:"CURRENT WEATHER"}
        Item {
            id:hero
            objectName:"roomWeatherHero"
            width:parent.width;height:heroText.height+6*Theme.u
            Column {
                id:heroText;width:parent.width*.58;spacing:Theme.u
                Row {
                    width:parent.width;spacing:Theme.u
                    Label {
                        id:temperature;objectName:"roomWeatherTemperature"
                        width:Math.min(implicitWidth,parent.width-unitLabel.implicitWidth-Theme.u)
                        text:Weather.fmt(page.snapshot.temperature.value,1);size:48;font.family:Theme.displayFont;
                        fontSizeMode:Text.HorizontalFit;minimumPixelSize:32*Theme.u
                    }
                    Label {
                        id:unitLabel;text:page.snapshot.temperature.value!==null?page.snapshot.temperature.unit:""
                        size:23;font.family:Theme.displayFont;topPadding:4*Theme.u
                    }
                }
                Label {width:parent.width;text:page.snapshot.conditionLabel;size:16;font.weight:Font.DemiBold}
                Label {visible:!!page.snapshot.feelsLike;width:parent.width;text:"Feels Like "+page.snapshot.feelsLike;size:12;color:Theme.textDim}
            }
            Item {
                width:parent.width*.42;height:parent.height;anchors.right:parent.right;clip:true
                readonly property var artLayout:WeatherArt.layout(width,height,Theme.u,page.snapshot.condition,page.snapshot.night,page.effectMode==="full",Theme.custom)
                AmbientWeather {
                    id:art; x:parent.artLayout.x;y:parent.artLayout.y;width:parent.artLayout.width;height:parent.artLayout.height
                    condition:page.snapshot.condition;night:page.snapshot.night;effectMode:page.effectMode;running:page.active;clipArtwork:false
                }
                Icon {anchors.centerIn:parent;visible:!art.artReady&&page.snapshot.providerAvailable;name:page.snapshot.icon;size:42;color:Theme.blue}
            }
        }
        Row {
            visible:!!page.snapshot.rainText; spacing:5*Theme.u;width:parent.width
            Icon {name:"weather-rainy";size:16;color:Theme.info;anchors.verticalCenter:parent.verticalCenter}
            Label {width:parent.width-23*Theme.u;text:page.snapshot.rainText;size:12;color:Theme.textDim;wrapMode:Text.WordWrap;elide:Text.ElideNone;anchors.verticalCenter:parent.verticalCenter}
        }
        Flow {
            width:parent.width;spacing:7*Theme.u
            Label {visible:!!page.highLow;text:page.highLow?"H "+Weather.compactTemp(page.highLow.temperature)+" · L "+Weather.compactTemp(page.highLow.templow):"";size:13;color:Theme.textDim}
            Row {
                spacing:4*Theme.u
                Icon {name:"weather-windy";size:16;color:Theme.textDim;anchors.verticalCenter:parent.verticalCenter}
                Label {text:page.snapshot.wind+(page.snapshot.gust?" · Gust "+page.snapshot.gust:"");size:13;color:Theme.textDim;anchors.verticalCenter:parent.verticalCenter}
            }
        }
        Label {
            width:parent.width;visible:page.snapshot.stationIssue&&page.snapshot.connected
            text:page.snapshot.providerAvailable?"Weather station offline · Forecast provider readings":"Weather station offline"
            wrapMode:Text.WordWrap;size:11;color:Theme.amber
        }
        Separator {}
        Row {
            width:parent.width;spacing:Theme.gap
            Metric {title:"Humidity";value:page.snapshot.humidity;symbol:"water-percent"}
            Metric {title:"Dew Point";value:page.snapshot.dewPoint;symbol:"water-outline"}
        }
        Column {
            width:parent.width;spacing:2*Theme.u
            Row {
                spacing:5*Theme.u
                Icon {name:"gauge";size:14;color:Theme.textDim;anchors.verticalCenter:parent.verticalCenter}
                Label {text:"Sea-level Pressure";size:12;color:Theme.textDim;anchors.verticalCenter:parent.verticalCenter}
            }
            Row {
                width:parent.width;spacing:8*Theme.u
                Label {
                    objectName:"roomWeatherPressure"
                    text:Weather.measure(page.snapshot.pressure,2)+(page.snapshot.pressureTrend?" "+page.snapshot.pressureTrend:"")
                    size:18
                }
                Canvas {
                    id:chart;objectName:"roomWeatherSparkline"
                    width:59*Theme.u;height:18*Theme.u;anchors.verticalCenter:parent.verticalCenter
                    property var paths:source.sparkline
                    visible:paths.length>0
                    onPathsChanged:requestPaint()
                    onWidthChanged:requestPaint()
                    Connections {target:Theme;function onModeChanged(){chart.requestPaint();}}
                    onPaint:{
                        var c=getContext("2d");c.reset();c.strokeStyle=Theme.blue;c.lineWidth=1.5*Theme.u;c.lineCap="round";c.lineJoin="round";
                        paths.forEach(function(path){
                            c.beginPath();path.forEach(function(p,i){
                                var x=Theme.u+p.x*(width-2*Theme.u),y=Theme.u+p.y*(height-2*Theme.u);
                                if(i===0)c.moveTo(x,y);else c.lineTo(x,y);
                            });c.stroke();
                        });
                    }
                }
            }
        }
        Rectangle {
            width:parent.width;height:outlookCol.height+16*Theme.u;radius:Theme.controlRadius;color:Theme.onTint
            visible:!!page.outlook
            Column {
                id:outlookCol;x:8*Theme.u;y:8*Theme.u;width:parent.width-16*Theme.u;spacing:4*Theme.u
                Label {text:"WHAT CHANGES NEXT";size:10;color:Theme.blue;font.weight:Font.DemiBold;font.letterSpacing:.3*Theme.u}
                Label {width:parent.width;text:page.outlook;textFormat:Text.PlainText;size:12;color:Theme.text;wrapMode:Text.WordWrap;elide:Text.ElideNone}
            }
        }
    }

    PanelCard {
        Header {text:"NEXT 24 HOURS"}
        Label {visible:!source.hourly.length;text:"Hourly forecast unavailable";size:12;color:Theme.textDim}
        Flickable {
            id:hours; width:parent.width;height:hourlyRow.height;visible:source.hourly.length>0
            contentWidth:hourlyRow.width;clip:true;boundsBehavior:Flickable.StopAtBounds;
            flickableDirection:Flickable.HorizontalFlick
            Row {
                id:hourlyRow;spacing:0
                Repeater {
                    model:source.hourly
                    Column {
                        width:hours.width/5;spacing:5*Theme.u
                        Label {text:Qt.formatTime(new Date(modelData.datetime),"h AP");size:10;color:Theme.textDim;anchors.horizontalCenter:parent.horizontalCenter}
                        Icon {name:Weather.icon(modelData.condition,modelData.is_daytime===false);size:22;color:Theme.blue;anchors.horizontalCenter:parent.horizontalCenter}
                        Label {text:Weather.compactTemp(modelData.temperature);size:16;anchors.horizontalCenter:parent.horizontalCenter}
                        Label {text:Weather.probability(modelData.precipitation_probability);size:11;color:Theme.info;anchors.horizontalCenter:parent.horizontalCenter}
                    }
                }
            }
        }
    }

    PanelCard {
        Header {text:"7-DAY OUTLOOK"}
        Label {visible:!source.daily.length;text:"Daily forecast unavailable";size:12;color:Theme.textDim}
        Repeater {
            model:source.daily
            Item {
                width:parent.width;height:29*Theme.u
                readonly property real span:Math.max(1,page.range.high-page.range.low)
                readonly property real low:Number(modelData.templow)
                readonly property real high:Number(modelData.temperature)
                readonly property bool hasRange:Weather.compactTemp(modelData.templow)!=="—"&&Weather.compactTemp(modelData.temperature)!=="—"&&high>=low
                Label {x:0;text:Qt.formatDate(new Date(modelData.datetime),"ddd");size:13;anchors.verticalCenter:parent.verticalCenter}
                Icon {x:44*Theme.u;name:Weather.icon(modelData.condition,false);size:19;color:Theme.blue;anchors.verticalCenter:parent.verticalCenter}
                Label {x:76*Theme.u;text:Weather.compactTemp(modelData.templow);size:13;color:Theme.textDim;anchors.verticalCenter:parent.verticalCenter}
                Rectangle {
                    x:113*Theme.u;width:Math.max(0,parent.width-184*Theme.u);height:6*Theme.u;radius:height/2;color:Theme.track;anchors.verticalCenter:parent.verticalCenter
                    Rectangle {visible:parent.parent.hasRange;x:parent.width*(parent.parent.low-page.range.low)/parent.parent.span;
                        width:Math.max(Theme.u,parent.width*(parent.parent.high-parent.parent.low)/parent.parent.span);
                        height:parent.height;radius:height/2;color:Theme.blue}
                }
                Label {anchors{right:parent.right;rightMargin:34*Theme.u;verticalCenter:parent.verticalCenter}text:Weather.compactTemp(modelData.temperature);size:13}
                Label {anchors{right:parent.right;verticalCenter:parent.verticalCenter}text:Weather.probability(modelData.precipitation_probability);size:11;color:Theme.info}
            }
        }
    }
}
