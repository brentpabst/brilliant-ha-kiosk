// Photo screensaver: crossfading slideshow of the panel's photos with a clock and current weather.
// Weather comes from the layout's weather entity; SCREENSAVER_WEATHER=0 in kiosk.env hides it.
// Playlist: /run/ha-kiosk-display/photos.txt (written by ha-kiosk-display.sh).
// Shown while the display state is "photos"; the waking tap is swallowed by main.qml.
import QtQuick 2.15
import "."
import "WeatherEffects.js" as WeatherEffects
import "ScreensaverAlerts.js" as AlertModel
import "ScreensaverWeatherArt.js" as ArtLayout

Rectangle {
    id: ss
    color: Theme.custom ? Theme.bg : "black"
    property bool active: false
    property bool alertCacheReady: false
    property var alertConfig: AlertModel.settings("")
    property var alertSources: ({})
    property var alertRowsData: []
    function refreshAlertSources() {
        if (!Theme.custom || !ss.active || !ss.showWeather || !Ha.connected || !ss.alertCacheReady) {
            alertSources = ({}); alertRowsData = []; return;
        }
        var selected = {};
        Object.keys(alertConfig).forEach(function(k) {
            if (alertConfig[k]) selected[k] = Ha.get(alertConfig[k]);
        });
        alertSources = selected;
        refreshAlerts();
    }
    function refreshAlerts() {
        var projected = Theme.custom && ss.active && ss.showWeather
            ? AlertModel.rows(alertSources, alertConfig, ss.now.getTime(), Ha.connected && ss.alertCacheReady) : [];
        // The clock ticks every second; don't rebuild delegates if labels did not change.
        if (JSON.stringify(alertRowsData) !== JSON.stringify(projected)) alertRowsData = projected;
    }
    function endLabel(end) {
        if (end === null || !isFinite(end)) return "";
        var d = new Date(end), today = new Date(ss.now.getTime());
        today.setHours(0, 0, 0, 0);
        var tomorrow = new Date(today.getTime()); tomorrow.setDate(today.getDate()+1);
        var nextWeek = new Date(today.getTime()); nextWeek.setDate(today.getDate()+7);
        var day = d < tomorrow ? "" : Qt.formatDate(d, d < nextWeek ? "ddd" : "MMM d") + " ";
        return "Until " + day + Qt.formatTime(d, "h:mm AP");
    }
    onNowChanged: if (Theme.custom && ss.active && ss.showWeather) refreshAlerts()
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
            if (Theme.custom && ss.active && Object.keys(ss.alertConfig).some(function(k) {
                return ss.alertConfig[k] === id;
            })) ss.refreshAlertSources();
        }
        function onStatesLoaded() {
            ss.alertCacheReady = Ha.connected;
            if (Theme.custom && ss.active) { ss.loadWeather(); ss.refreshAlertSources(); }
        }
        function onConnectedChanged() {
            // Clear when disconnected; wait for the fresh state load before showing again.
            if (!Ha.connected) { ss.alertCacheReady = false; ss.alertSources = ({}); ss.alertRowsData = []; }
        }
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
        alertConfig = Theme.custom ? AlertModel.settings(env) : AlertModel.settings("");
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
        if (active) { load(); loadWeather(); refreshAlertSources(); imgA.source = ""; imgB.source = ""; frontIsA = false; advance(); }
        else { imgA.source = ""; imgB.source = ""; alertSources = ({}); alertRowsData = []; }   // free the decoded images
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

    // Photo-focused semantic screensaver: large top clock and independent bottom weather rail.
    Rectangle {
        visible: Theme.custom && ss.hasPhoto
        anchors { left: parent.left; right: parent.right; top: parent.top }
        height: alertRows.visible ? Math.min(ss.height * 0.50, alertRows.y + alertRows.height + 96 * Theme.u) : Math.min(ss.height * 0.38, clockBlock.height + 96 * Theme.u)
        gradient: Gradient {
            GradientStop { position: 0; color: "#ca000000" }
            GradientStop { position: alertRows.visible ? 0.63 : 0.46; color: alertRows.visible ? "#b0000000" : "#90000000" }
            GradientStop { position: 1.0; color: "#00000000" }
        }
    }
    Rectangle {
        visible: Theme.custom && ss.hasPhoto && ss.validWeather
        anchors { left: parent.left; right: parent.right; bottom: parent.bottom }
        height: Math.min(ss.height * 0.40, semantic.height + 90 * Theme.u)
        gradient: Gradient {
            GradientStop { position: 0.0; color: "#00000000" }
            GradientStop { position: 0.4; color: "#66000000" }
            GradientStop { position: 0.73; color: "#bc000000" }
            GradientStop { position: 1.0; color: "#ed000000" }
        }
    }
    ClockReadout {
        id: clockBlock
        objectName: "screensaverClock"
        visible: Theme.custom
        anchors { left: parent.left; right: parent.right; top: parent.top; margins: 24 * Theme.u }
        preferredSize: 112
        dateSize: 15; dateGap: 0; stackRatio: 0.43; stackSpacing: -0.12
        clockWeight: Theme.clockWeight; now: ss.now
        primaryText: ss.displayText; secondaryText: ss.displayMuted
        accentText: ss.hasPhoto ? ss.photoPalette.blue : Theme.blue
    }
    Column {
        id: alertRows
        objectName: "screensaverAlerts"
        visible: Theme.custom && ss.alertRowsData.length > 0
        anchors { left: clockBlock.left; right: clockBlock.right }
        y: clockBlock.y + clockBlock.timeBaseline + 12 * Theme.u
        spacing: 3 * Theme.u
        Repeater {
            model: alertRows.visible ? ss.alertRowsData : []
            Row {
                objectName: "screensaverAlert"
                width: alertRows.width
                spacing: 6 * Theme.u
                readonly property string alertTitle: modelData.title
                readonly property string alertDetail: modelData.detail || ss.endLabel(modelData.end)
                readonly property color tone: ss.hasPhoto ? ss.photoPalette[modelData.tone] : Theme.palette[modelData.tone]
                Icon {
                    id: alertIcon
                    name: modelData.icon; size: 18; color: parent.tone
                    anchors.top: parent.top
                }
                Label {
                    id: alertLabel
                    width: parent.width - alertIcon.width - parent.spacing
                    size: 16; font.weight: Font.Medium; color: parent.tone
                    wrapMode: Text.WordWrap; elide: Text.ElideNone; textFormat: Text.PlainText
                    text: parent.alertTitle + (parent.alertDetail ? (alertMetrics.advanceWidth <= width ? " · " : "\n") + parent.alertDetail : "")
                    TextMetrics {
                        id: alertMetrics
                        font: alertLabel.font
                        text: alertLabel.parent.alertTitle + " · " + alertLabel.parent.alertDetail
                    }
                }
            }
        }
    }
    Item {
        id: semantic
        objectName: "screensaverWeather"
        visible: Theme.custom && ss.validWeather
        anchors { left: parent.left; right: parent.right; bottom: parent.bottom; margins: 24 * Theme.u }
        height: Math.max(weatherBlock.height, weatherFigure.height)
        Column {
            id: weatherBlock
            width: semantic.width * 0.46
            anchors { left: parent.left; bottom: parent.bottom }
            spacing: 3 * Theme.u
            Text {
                id: temperatureText
                objectName: "screensaverTemperature"
                width: parent.width
                readonly property real preferredPixels: 76 * Theme.u
                font.family: Theme.displayFont; font.weight: Theme.clockWeight
                font.pixelSize: Math.max(1, Math.floor(preferredPixels * Math.min(1, width / Math.max(1, temperatureMetrics.advanceWidth + 2 * Theme.u))))
                color: ss.displayText; renderType: Text.QtRendering
                text: ss.validWeather ? Number(ss.w.attributes.temperature).toFixed(1) + "°" : ""
                height: baselineOffset + 3 * Theme.u
                TextMetrics {
                    id: temperatureMetrics
                    font.family: Theme.displayFont; font.weight: Theme.clockWeight
                    font.pixelSize: Math.round(temperatureText.preferredPixels)
                    text: temperatureText.text
                }
            }
            Label {
                width: parent.width; size: 18; color: ss.displayMuted
                minimumPixelSize: Math.round(11 * Theme.u); fontSizeMode: Text.HorizontalFit
                text: ss.validWeather ? ss.cond(ss.w.state) : ""
            }
            Label {
                visible: ss.validLowHigh; width: parent.width; size: 14; color: ss.displayMuted
                minimumPixelSize: Math.round(10 * Theme.u); fontSizeMode: Text.HorizontalFit
                text: ss.validLowHigh ? "H " + Math.round(Number(ss.today.temperature)) + "° · L " + Math.round(Number(ss.today.templow)) + "°" : ""
            }
        }
        Item {
            id: weatherFigure
            clip: true
            objectName: "screensaverArtRail"
            // Position the visible art, not its transparent canvas; reserve motion travel.
            readonly property string condition: ss.w ? ss.w.state : ""
            readonly property bool night: condition === "clear-night" || (!!ss.sun && !!ss.sun.attributes && ss.sun.attributes.elevation < -6)
            readonly property var artLayout: ArtLayout.layout(width, height, Theme.u, condition,
                night, ss.effectMode === "full", Theme.profileId === "harborline")
            width: semantic.width * 0.54
            height: 162 * Theme.u
            anchors { right: parent.right; bottom: parent.bottom }
            Loader {
                id: weatherArt
                width: parent.artLayout.width; height: parent.artLayout.height
                x: parent.artLayout.x; y: parent.artLayout.y
                active: ss.active && semantic.visible && Theme.lineWeatherArt && ss.effectMode !== "off"
                sourceComponent: AmbientWeather {
                    condition: ss.w ? ss.w.state : ""
                    night: condition === "clear-night" || (!!ss.sun && !!ss.sun.attributes && ss.sun.attributes.elevation < -6)
                    appearance: ss.hasPhoto ? "dark" : Theme.mode
                    clipArtwork: false
                    effectMode: ss.effectMode; running: ss.active
                }
            }
            Icon {
                anchors { right: parent.right; bottom: parent.bottom }
                visible: !weatherArt.item || !weatherArt.item.visible || !weatherArt.item.artReady
                size: 72; color: ss.displayText
                name: ss.w ? (ss.condIcon[ss.w.state] || "weather-cloudy") : "weather-cloudy"
            }
        }
    }

    Timer { interval: ss.photoSecs * 1000; running: ss.active; repeat: true; onTriggered: ss.advance() }
    Timer { interval: 1000; running: ss.active; repeat: true; triggeredOnStart: true; onTriggered: ss.now = new Date() }
    Timer { interval: 30 * 60 * 1000; running: ss.active; repeat: true; onTriggered: ss.loadWeather() }
}
