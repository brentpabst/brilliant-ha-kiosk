pragma Singleton
import QtQuick 2.15
import "ThemeProfiles.js" as Profiles
import "ThemeAuto.js" as Auto

QtObject {
    // 1 "u" = one CSS-ish pixel on a 360-wide layout; set from the screen width at startup.
    property real u: 2
    // TEXT_SCALE in kiosk.env (or the HA "Text size" select): enlarges ordinary text. Labels of
    // size 28 and up (clock, header temperature, screensaver) are already large and stay put.
    property real textScale: 1
    // CLOCK_WEIGHT: thickness of the screensaver's time and temperature.
    property int clockWeight: Font.Light
    // Extra height a box needs at the current TEXT_SCALE for text lines totalling px (in u) of font size.
    // Large text (1.25 and up): views drop secondary words so the essentials fit.
    readonly property bool compact: textScale >= 1.25
    function grow(px) { return Math.round((textScale - 1) * px * 1.4 * u); }

    property string profileId: "stock"
    property string profileBase: ""
    property string mode: "dark"
    property string requestedMode: "dark"
    property var autoState: null
    property var autoSettings: null
    property var profile: Profiles.stock
    readonly property bool custom: profile.style === "semantic"
    readonly property var palette: profile.palette[mode] || profile.palette.dark
    readonly property bool lineWeatherArt: custom && profile.weatherArt.type === "line"
    readonly property real artOpacity: mode === "dark" ? profile.weatherArt.darkOpacity : profile.weatherArt.lightOpacity
    function profileAsset(file) {
        return custom && file ? profileBase + file : "";
    }
    function weatherAsset(mark, appearance) {
        return lineWeatherArt && /^[a-zA-Z0-9_-]+$/.test(mark) ?
            profileAsset(profile.weatherArt.directory + "/" + (appearance === "light" || appearance === "dark" ? appearance : mode) + "-" + mark + ".png") : "";
    }
    function configure(env, reader) {
        var base="";
        var result=Profiles.select(env, function(id) {
            var bundled=String(Qt.resolvedUrl("themes/" + id + "/"));
            var text=reader(bundled + "profile.json");
            if(text) { base=bundled; return text; }
            // Store root-administered custom themes outside the release directory so they survive updates.
            base="file:///var/lib/ha-kiosk/themes/" + id + "/";
            return reader(base + "profile.json");
        });
        profileBase=result.id==="stock" ? "" : base;
        profileId=result.id;profile=result.profile;
        requestedMode=result.mode;autoSettings=result.id==="stock" ? null : Auto.settings(env);autoState=null;
        mode=requestedMode==="auto" ? Auto.clockMode(autoSettings,new Date(),profile.defaultMode) : requestedMode;
        console.log("native theme: " + profileId + "/" + mode);
    }
    function appearanceSettings(env, overrides) {
        if(!custom)return; // Stock profile never reads or changes automatic appearance state.
        var cfg=Auto.settings(env+"\n"+overrides);
        if(requestedMode!==cfg.requested) {
            requestedMode=cfg.requested;autoState=null;
            if(requestedMode!=="auto") mode=requestedMode;
        }
        // Changes in sensor, schedule or source restart the debounce without changing UI settings.
        if(JSON.stringify(autoSettings)!==JSON.stringify(cfg)) autoState=null;
        autoSettings=cfg;
    }
    function refreshAppearance(connected, sensor, sun, date) {
        if(!custom||requestedMode!=="auto")return;
        autoState=Auto.step(autoState,autoSettings,connected,sensor,sun,date,profile.defaultMode);
        if(mode!==autoState.mode) {
            mode=autoState.mode;
            console.log("native theme: "+profileId+"/"+mode+" ("+autoState.source+")");
        }
    }
    readonly property color bg: palette.bg
    readonly property color card: palette.card
    readonly property color cardPressed: palette.cardPressed
    readonly property color border: palette.border
    readonly property color track: palette.track
    readonly property color text: palette.text
    readonly property color textDim: palette.textDim
    readonly property color textFaint: palette.textFaint
    readonly property color amber: palette.amber
    readonly property color amberSoft: palette.amberSoft
    readonly property color onTint: palette.onTint
    readonly property color blue: palette.blue
    readonly property color blueSoft: palette.blueSoft
    readonly property color info: palette.info
    readonly property color orange: palette.orange
    readonly property color green: palette.green
    readonly property color red: palette.red
    // Quiet semantic fills are optional for existing schema-v1 custom profiles.
    function quietFill(role, ink) {
        var value=palette[role];
        return typeof value === "string" && /^#[0-9a-fA-F]{6}$/.test(value) ? value : Qt.tint(card, Qt.rgba(ink.r,ink.g,ink.b,0.12));
    }
    readonly property color redSoft: quietFill("redSoft", red)
    readonly property color orangeSoft: quietFill("orangeSoft", orange)
    readonly property color greenSoft: quietFill("greenSoft", green)
    readonly property color onAccent: palette.onAccent
    readonly property color heroLine: palette.heroLine
    readonly property color nativeWarning: palette.nativeWarning
    readonly property color nav: palette.nav
    readonly property color navSelected: palette.navSelected
    readonly property color hero: palette.hero
    readonly property color heroText: palette.heroText
    readonly property color heroMuted: palette.heroMuted
    readonly property color weatherIcon: palette.weatherIcon
    readonly property color captureOnRecord: palette.captureOnRecord

    readonly property real radius: profile.geometry.cardRadius * u
    readonly property real heroRadius: profile.geometry.heroRadius * u
    readonly property real controlRadius: profile.geometry.controlRadius * u
    readonly property real gap: profile.geometry.gap * u
    readonly property real pad: profile.geometry.pad * u

    property FontLoader iconFont: FontLoader { source: "fonts/materialdesignicons-webfont.ttf" }
    property FontLoader bodyFont: FontLoader { source: profileAsset(profile.typography.body) }
    property FontLoader boldFont: FontLoader { source: profileAsset(profile.typography.bold) }
    property FontLoader displayFontLoader: FontLoader { source: profileAsset(profile.typography.display) }
    readonly property string font: custom && bodyFont.status === FontLoader.Ready ? bodyFont.name : profile.typography.bodyFallback
    readonly property string displayFont: custom && displayFontLoader.status === FontLoader.Ready ? displayFontLoader.name : profile.typography.displayFallback
}
