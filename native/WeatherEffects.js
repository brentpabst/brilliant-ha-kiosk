// Shared native weather-art preference. The low-cost sky mode is the only default.
.pragma library

function mode(env) {
    var m = /^\s*WEATHER_FX\s*=\s*"?(off|sky|full)/mi.exec(env || "");
    return m ? m[1].toLowerCase() : "sky";
}
