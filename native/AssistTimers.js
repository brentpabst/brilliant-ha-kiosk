// Parse only a fresh snapshot from this panel's private voice service.
function rows(raw, now) {
    if (!raw || raw.length > 65536) return [];
    var data;
    try { data = JSON.parse(raw); } catch (e) { return []; }
    if (!data || data.version !== 1 || typeof data.observed_ms !== "number" ||
            !isFinite(data.observed_ms) || !Array.isArray(data.timers)) return [];
    var age = now - data.observed_ms;
    if (age < -1000 || age > 6000) return [];  // voice stopped, stale or clock changed
    age = Math.max(0, age);
    var result = [], seen = Object.create(null);
    for (var i = 0; i < Math.min(32, data.timers.length); i++) {
        var t = data.timers[i];
        if (!t || typeof t.id !== "string" || !/^[A-Za-z0-9_-]{1,128}$/.test(t.id) ||
                seen[t.id] || typeof t.remaining_ms !== "number" ||
                !isFinite(t.remaining_ms) || t.remaining_ms <= 0 ||
                typeof t.active !== "boolean") continue;
        var remaining = Math.max(0, t.remaining_ms - (t.active ? age : 0));
        if (remaining <= 0) continue;
        seen[t.id] = true;
        var total = typeof t.total_ms === "number" && isFinite(t.total_ms) && t.total_ms > 0
            ? t.total_ms : null;
        result.push({ id: t.id, name: (typeof t.name === "string" && t.name.trim())
                     ? t.name.slice(0, 100) : "Timer", active: t.active,
                     seconds: Math.ceil(remaining / 1000),
                     fraction: total === null ? null : Math.min(1, remaining / total) });
    }
    // Keep the rows in start order (the voice service uses an insertion-ordered dictionary).
    return result;
}

function duration(seconds) {
    var n = Math.max(0, Math.ceil(seconds));
    var h = Math.floor(n / 3600), m = Math.floor(n / 60) % 60, s = n % 60;
    function pad(v) { return v < 10 ? "0" + v : String(v); }
    return h ? h + ":" + pad(m) + ":" + pad(s) : m + ":" + pad(s);
}

if (typeof module !== "undefined") module.exports = { rows: rows, duration: duration };
