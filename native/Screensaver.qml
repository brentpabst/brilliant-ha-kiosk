// Photo screensaver: crossfading slideshow of the panel's photos with a clock and current weather.
// Weather comes from the layout's weather entity; SCREENSAVER_WEATHER=0 in kiosk.env hides it.
// Playlist: /run/ha-kiosk-display/photos.txt (written by ha-kiosk-display.sh).
// Shown while the display state is "photos"; the waking tap is swallowed by main.qml.
import QtQuick 2.15
import "."
import "WeatherEffects.js" as WeatherEffects

Rectangle {
    id: ss
    color: Theme.custom ? Theme.bg : "black"
    property bool active: false
    property int photoSecs: 15
    property var photos: []
    property int pos: 0
    property bool frontIsA: true
    property date now: new Date()
    property string weatherEntity: ""
    property bool showWeather: true
    property var w: null
    property var today: null
    property string effectMode: WeatherEffects.mode("")
    property var sun: null
    readonly property bool hasPhoto: imgA.status === Image.Ready || imgB.status === Image.Ready
    readonly property var photoPalette: Theme.profile.palette.dark
    readonly property color displayText: hasPhoto ? photoPalette.text : Theme.text
    readonly property color displayMuted: hasPhoto ? photoPalette.textDim : Theme.textDim
    readonly property bool validWeather: showWeather && !!w && w.state !== "unavailable" && w.state !== "unknown"
        && !!w.attributes && w.attributes.temperature !== null && w.attributes.temperature !== undefined
        && w.attributes.temperature !== "" && isFinite(Number(w.attributes.temperature))
    readonly property bool validLowHigh: !!today && today.templow !== null && today.templow !== undefined
        && today.temperature !== null && today.temperature !== undefined && today.templow !== "" && today.temperature !== ""
        && isFinite(Number(today.templow)) && isFinite(Number(today.temperature))
    readonly property var condIcon: ({
        "clear-night": "weather-night", "cloudy": "weather-cloudy", "exceptional": "alert-circle-outline",
        "fog": "weather-fog", "hail": "weather-hail", "lightning": "weather-lightning",
        "lightning-rainy": "weather-lightning-rainy", "partlycloudy": "weather-partly-cloudy",
        "pouring": "weather-pouring", "rainy": "weather-rainy", "snowy": "weather-snowy",
        "snowy-rainy": "weather-snowy-rainy", "sunny": "weather-sunny", "windy": "weather-windy",
        "windy-variant": "weather-windy-variant" })
    readonly property var condText: ({
        "clear-night": "Clear", "partlycloudy": "Partly cloudy", "lightning-rainy": "Storms",
        "snowy-rainy": "Sleet", "windy-variant": "Windy", "exceptional": "Alert" })
    function cond(s) { return condText[s] || (s ? s.charAt(0).toUpperCase() + s.slice(1) : ""); }
    function loadWeather() {
        w = weatherEntity ? Ha.get(weatherEntity) : null;
        if (Theme.custom) { sun = Ha.get("sun.sun"); today = null; }
        if (!weatherEntity || !showWeather) return;
        Ha.getForecast(weatherEntity, "daily", function (l) { ss.today = l.length ? l[0] : null; });
    }
    Connections {
        target: Ha
        function onEntityUpdated(id) {
            if (ss.active && id === ss.weatherEntity) ss.w = Ha.get(id);
            if (Theme.custom && ss.active && id === "sun.sun") ss.sun = Ha.get(id);
        }
        function onStatesLoaded() { if (Theme.custom && ss.active) ss.loadWeather(); }
    }

    function shuffle(a) {
        for (var i = a.length - 1; i > 0; i--) {
            var j = Math.floor(Math.random() * (i + 1)); var t = a[i]; a[i] = a[j]; a[j] = t;
        }
        return a;
    }
    function load() {
        var env = Ha.readFile("/etc/ha-kiosk/kiosk.env");
        var m = /^PHOTO_SECS=(\d+)/m.exec(env); if (m) photoSecs = Math.max(5, parseInt(m[1]));
        showWeather = !/^SCREENSAVER_WEATHER=["']?(0|off|false|no)\b/mi.test(env);
        effectMode = WeatherEffects.mode(env);
        var list = Ha.readFile("/run/ha-kiosk-display/photos.txt").split("\n")
                     .map(function (s) { return s.trim(); }).filter(function (s) { return s !== ""; });
        photos = shuffle(list); pos = 0;
        console.log("screensaver: " + photos.length + " photos, " + photoSecs + "s each");
    }
    // Load the next photo into the hidden image; it fades in once decoded.
    function advance() {
        if (photos.length === 0) return;
        var back = frontIsA ? imgB : imgA;
        back.source = "file://" + photos[pos % photos.length];
        pos = (pos + 1) % photos.length;
        if (pos === 0) photos = shuffle(photos);
    }
    function swapIfReady(img) {
        if (img.status !== Image.Ready || img === (frontIsA ? imgA : imgB)) return;
        frontIsA = (img === imgA);
    }

    onActiveChanged: {
        if (active) { load(); loadWeather(); imgA.source = ""; imgB.source = ""; frontIsA = false; advance(); }
        else { imgA.source = ""; imgB.source = ""; }   // free the decoded images
    }

    Image {
        id: imgA
        anchors.fill: parent
        fillMode: Image.PreserveAspectCrop
        asynchronous: true; cache: false
        autoTransform: true
        sourceSize: Qt.size(ss.width, ss.height)
        opacity: ss.frontIsA ? 1 : 0
        Behavior on opacity { NumberAnimation { duration: 1200; easing.type: Easing.InOutQuad } }
        onStatusChanged: ss.swapIfReady(imgA)
    }
    Image {
        id: imgB
        anchors.fill: parent
        fillMode: Image.PreserveAspectCrop
        asynchronous: true; cache: false
        autoTransform: true
        sourceSize: Qt.size(ss.width, ss.height)
        opacity: ss.frontIsA ? 0 : 1
        Behavior on opacity { NumberAnimation { duration: 1200; easing.type: Easing.InOutQuad } }
        onStatusChanged: ss.swapIfReady(imgB)
    }

    // Stock screensaver remains unchanged.
    // Clock over a soft gradient so it reads on bright photos.
    Rectangle {
        visible: !Theme.custom
        anchors { left: parent.left; right: parent.right; bottom: parent.bottom }
        height: 220 * Theme.u
        gradient: Gradient {
            GradientStop { position: 0.0; color: "#00000000" }
            GradientStop { position: 1.0; color: "#99000000" }
        }
    }
    Column {
        visible: !Theme.custom
        anchors { left: parent.left; bottom: parent.bottom; leftMargin: 24 * Theme.u; bottomMargin: 28 * Theme.u }
        Label { size: 64; font.weight: Theme.clockWeight; color: "white"
                text: Qt.formatTime(ss.now, "h:mm AP").replace(/\s*[AP]M$/i, "") }
        Label { size: 16; color: "#e0e0e0"; text: Qt.formatDate(ss.now, "dddd, MMMM d") }
    }
    Column {
        visible: !Theme.custom && ss.showWeather && ss.w !== null && ss.w.state !== "unavailable"
        anchors { right: parent.right; bottom: parent.bottom; rightMargin: 24 * Theme.u; bottomMargin: 28 * Theme.u }
        spacing: 2 * Theme.u
        Row {
            anchors.right: parent.right; spacing: 8 * Theme.u
            Icon { size: 44; color: "white"; anchors.verticalCenter: parent.verticalCenter
                   name: ss.w ? (ss.condIcon[ss.w.state] || "weather-cloudy") : "weather-cloudy" }
            Label { size: 48; font.weight: Theme.clockWeight; color: "white"
                    text: ss.w && ss.w.attributes.temperature !== undefined ? Math.round(ss.w.attributes.temperature) + "°" : "" }
        }
        Label { anchors.right: parent.right; size: 16; color: "#e0e0e0"
                text: ss.w ? ss.cond(ss.w.state) + (ss.today && ss.today.templow !== undefined
                      ? "  ·  " + Math.round(ss.today.temperature) + "° / " + Math.round(ss.today.templow) + "°" : "") : "" }
    }

    // Semantic theme: art and type match Home, while photos remain the focal point.
    // A dark scrim is used regardless of theme only over photos; a solid fallback uses
    // the live theme palette. Keep gradients confined to the lower part of the image.
    Rectangle {
        visible: Theme.custom && ss.hasPhoto
        anchors { left: parent.left; right: parent.right; bottom: parent.bottom }
        height: Math.min(ss.height, semantic.height + 105 * Theme.u)
        gradient: Gradient {
            GradientStop { position: 0.0; color: "#00000000" }
            GradientStop { position: 0.38; color: "#66000000" }
            GradientStop { position: 0.62; color: "#cc000000" }
            GradientStop { position: 1.0; color: "#ed000000" }
        }
    }
    Item {
        id: semantic
        visible: Theme.custom
        anchors { left: parent.left; right: parent.right; bottom: parent.bottom; margins: 24 * Theme.u }
        height: Math.max(clockBlock.height, weatherBlock.visible ? weatherBlock.height : 0)
        ClockReadout {
            id: clockBlock
            width: semantic.width * (ss.validWeather ? 0.53 : 1)
            anchors { left: parent.left; bottom: parent.bottom }
            preferredSize: 58; clockWeight: Theme.clockWeight; now: ss.now
            primaryText: ss.displayText; secondaryText: ss.displayMuted
            accentText: ss.hasPhoto ? ss.photoPalette.blue : Theme.blue
        }
        Column {
            id: weatherBlock
            visible: ss.validWeather
            anchors { right: parent.right; bottom: parent.bottom }
            width: semantic.width * 0.44
            spacing: 3 * Theme.u
            Item {
                width: parent.width; height: 78 * Theme.u
                Loader {
                    id: weatherArt
                    anchors { fill: parent; leftMargin: 8 * Theme.u }
                    active: ss.active && semantic.visible && weatherBlock.visible && Theme.lineWeatherArt && ss.effectMode !== "off"
                    sourceComponent: AmbientWeather {
                        condition: ss.w ? ss.w.state : ""
                        night: condition === "clear-night" || (!!ss.sun && !!ss.sun.attributes && ss.sun.attributes.elevation < -6)
                        appearance: ss.hasPhoto ? "dark" : Theme.mode
                        effectMode: ss.effectMode; running: ss.active
                    }
                }
                Icon {
                    anchors { right: parent.right; verticalCenter: parent.verticalCenter }
                    visible: !weatherArt.item || !weatherArt.item.visible || !weatherArt.item.artReady
                    size: 44; color: ss.displayText
                    name: ss.w ? (ss.condIcon[ss.w.state] || "weather-cloudy") : "weather-cloudy"
                }
            }
            Label {
                width: parent.width; size: 42; font.family: Theme.displayFont; font.weight: Theme.clockWeight
                fontSizeMode: Text.HorizontalFit; minimumPixelSize: Math.round(28 * Theme.u)
                horizontalAlignment: Text.AlignRight; color: ss.displayText
                text: ss.validWeather ? Math.round(Number(ss.w.attributes.temperature)) + "°" : ""
            }
            Label {
                width: parent.width; size: 15; color: ss.displayMuted; horizontalAlignment: Text.AlignRight
                minimumPixelSize: Math.round(11 * Theme.u); fontSizeMode: Text.HorizontalFit
                text: ss.validWeather ? ss.cond(ss.w.state) : ""
            }
            Label {
                visible: ss.validLowHigh; width: parent.width; size: 13; color: ss.displayMuted
                horizontalAlignment: Text.AlignRight; minimumPixelSize: Math.round(10 * Theme.u); fontSizeMode: Text.HorizontalFit
                text: ss.validLowHigh ? Math.round(Number(ss.today.temperature)) + "° / " + Math.round(Number(ss.today.templow)) + "°" : ""
            }
        }
    }

    Timer { interval: ss.photoSecs * 1000; running: ss.active; repeat: true; onTriggered: ss.advance() }
    Timer { interval: 1000; running: ss.active; repeat: true; triggeredOnStart: true; onTriggered: ss.now = new Date() }
    Timer { interval: 30 * 60 * 1000; running: ss.active; repeat: true; onTriggered: ss.loadWeather() }
}
