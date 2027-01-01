// The local Wyoming service publishes only an expiring phase, not audio or text.
function phase(raw, now) {
    if (!raw || raw.length > 1024) return "";
    var data;
    try { data = JSON.parse(raw); } catch (e) { return ""; }
    if (!data || data.version !== 1 ||
            ["listening", "thinking", "responding"].indexOf(data.state) < 0 ||
            typeof data.observed_ms !== "number" || !isFinite(data.observed_ms) ||
            typeof data.expires_ms !== "number" || !isFinite(data.expires_ms) ||
            data.observed_ms > now + 1000 || data.expires_ms <= now ||
            data.expires_ms < data.observed_ms || data.expires_ms - data.observed_ms > 60000)
        return "";
    return data.state;
}
if (typeof module !== "undefined") module.exports = { phase: phase };
