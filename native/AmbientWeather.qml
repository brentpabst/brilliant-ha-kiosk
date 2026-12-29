// Transparent, pre-rasterized Harborline weather line art; native Qt animations.
// Source path geometry: Harborline Cards weather-ambient.ts (see bundled provenance).
import QtQuick 2.15
import "."

Item {
    id: art
    // The screensaver positions the full alpha/motion envelope in its own clipping rail.
    property bool clipArtwork: true
    clip: clipArtwork
    property string condition: ""
    property bool night: false
    property string appearance: Theme.mode
    property bool running: true
    property string effectMode: "sky"
    readonly property bool animate: running && effectMode === "full"
    readonly property bool partial: condition === "partlycloudy"
    readonly property bool clear: condition === "sunny" || condition === "clear-night"
    readonly property bool rain: condition === "rainy" || condition === "pouring" || condition === "lightning-rainy" || condition === "snowy-rainy"
    readonly property bool heavy: condition === "pouring"
    readonly property bool snow: condition === "snowy" || condition === "snowy-rainy"
    readonly property bool hail: condition === "hail"
    readonly property bool windy: condition === "windy" || condition === "windy-variant"
    readonly property bool cloudy: condition === "cloudy" || condition === "windy-variant"
    readonly property bool fog: condition === "fog"
    readonly property bool storm: condition === "lightning" || condition === "lightning-rainy"
    readonly property bool supported: clear || partial || rain || snow || hail || windy || cloudy || fog || storm || condition === "exceptional"
    visible: effectMode !== "off" && supported
    // Any loaded visible figure has a bitmap; fallback native condition icon if custom artwork is missing.
    readonly property bool artReady: { for (var i=0;i<children.length;i++) { var item=children[i]; if(item.visible && item.status===Image.Ready)return true; } return false; }
    opacity: appearance === "dark" ? Theme.profile.weatherArt.darkOpacity : Theme.profile.weatherArt.lightOpacity
    function image(name) { return Theme.weatherAsset(name, appearance); }
    property string celestial: night ? "moon" : "sun"
    component Figure: Image {
        property string mark: ""
        property real drift: 0
        property int period: 7500
        property bool enabledMotion: art.animate && visible
        width: art.width; height: art.height; fillMode: Image.PreserveAspectFit
        source: visible ? art.image(mark) : ""
        sourceSize.width: Math.min(490, Math.ceil(width))
        smooth: true
        cache: true
        x: drift; y: 0
        SequentialAnimation on drift {
            running: enabledMotion; loops: Animation.Infinite
            NumberAnimation { from: -3 * Theme.u; to: 6 * Theme.u; duration: period; easing.type: Easing.InOutSine }
            NumberAnimation { from: 6 * Theme.u; to: -3 * Theme.u; duration: period; easing.type: Easing.InOutSine }
        }
    }
    Figure { mark: art.partial ? "partial-" + art.celestial : art.windy ? "wind-" + art.celestial : art.celestial; visible: art.clear || art.partial || art.condition === "windy"; opacity: .9 }
    Figure { mark: "distantCloud"; visible: art.partial || art.condition === "cloudy"; period: 8500; opacity: .55 }
    Figure { mark: art.cloudy ? (art.windy ? "wind-cloud" : "overcast") : "clouds"; visible: art.partial || art.cloudy || art.storm; period: 9000; opacity: .85 }
    Figure { mark: "wind"; visible: art.windy; period: 6700; opacity: .75 }
    Figure { mark: "fogBack"; visible: art.fog; period: 7400; opacity: .53 }
    Figure { mark: "fogFront"; visible: art.fog; period: 5400; opacity: .85 }
    Figure { mark: "storm"; visible: art.storm; period: 7000; opacity: .84 }
    Figure { mark: "unusual"; visible: art.condition === "exceptional"; opacity: .8 }
    component Falling: Image {
        property string mark: ""
        property int phase: 0
        property int period: 2800
        property real progress: phase / 2
        width: art.width; height: art.height
        source: visible ? art.image(mark) : ""
        sourceSize.width: Math.min(490, Math.ceil(width))
        fillMode: Image.PreserveAspectFit
        smooth: true
        x: (0.5-progress) * 14 * Theme.u
        y: (progress-0.5) * 32 * Theme.u
        opacity: Math.min(1, progress*4, (1-progress)*4) * .82
        NumberAnimation on progress {
            running: art.animate && visible; loops: Animation.Infinite
            from: 0; to: 1; duration: period
        }
    }
    Falling { mark: art.heavy ? "heavy1" : "rain1"; visible: art.rain; period: art.heavy ? 1550 : 2800; phase: 1 }
    Falling { mark: art.heavy ? "heavy2" : "rain2"; visible: art.rain; period: art.heavy ? 1850 : 3400; phase: 1 }
    Falling { mark: "snow1"; visible: art.snow; period: 6200; phase: 1 }
    Falling { mark: "snow2"; visible: art.snow; period: 7000; phase: 1 }
    Falling { mark: "hail1"; visible: art.hail; period: 2400; phase: 1 }
    Falling { mark: "hail2"; visible: art.hail; period: 2800; phase: 1 }
}
