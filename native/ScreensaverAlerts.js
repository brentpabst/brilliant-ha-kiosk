// Read-only projection of the selected HA weather alert and station entities.
// No additional API calls, notifications, or display wake actions.
var fields = {
    SCREENSAVER_NWS_ENTITY: ["nws", "sensor"],
    SCREENSAVER_LIGHTNING_TIME: ["time", "sensor"],
    SCREENSAVER_LIGHTNING_DISTANCE: ["distance", "sensor"],
    SCREENSAVER_STATION_ONLINE: ["online", "binary_sensor"],
    SCREENSAVER_LIGHTNING_ACTIVE: ["active", "binary_sensor"]
};

function settings(env) {
    var result = { nws: "", time: "", distance: "", online: "", active: "" };
    String(env || "").split(/\r?\n/).forEach(function(line) {
        var m = /^\s*([A-Z_]+)\s*=\s*(.*?)\s*$/.exec(line);
        if (!m || !Object.prototype.hasOwnProperty.call(fields, m[1])) return;
        var value = m[2], field = fields[m[1]];
        if (/^"[^"]*"$|^'[^']*'$/.test(value)) value = value.slice(1, -1);
        // The setup tool validates these too. Do not resolve arbitrary strings or URLs.
        result[field[0]] = new RegExp("^" + field[1] + "\\.[a-z0-9_]+$").test(value) ? value : "";
    });
    return result;
}

function available(v) {
    return v !== undefined && v !== null && v !== "" && v !== "unknown" && v !== "unavailable";
}

function get(obj, keys) {
    for (var i = 0; obj && i < keys.length; i++)
        if (available(obj[keys[i]])) return obj[keys[i]];
    return null;
}

function date(value) {
    // NWS and HA provide timestamp values with an explicit offset; no guessing local time.
    if (typeof value !== "string" ||
            !/^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d+)?(?:Z|[+-]\d\d:\d\d)$/.test(value)) return NaN;
    return Date.parse(value);
}

function rank(value, order) { return order.indexOf(String(value || "").toLowerCase()) + 1; }
function kind(title) {
    return /\bwarning\b/i.test(title) ? 4 : /\bwatch\b/i.test(title) ? 3 :
        /\badvisory\b/i.test(title) ? 2 : 1;
}
function tone(category, severity, certainty) {
    if (category === 4) return "red";
    if (category === 3) return severity >= 3 && certainty >= 3 ? "orange" : "amber";
    return severity >= 3 ? "amber" : "info";
}
function officialRows(entity, now) {
    if (!entity || !available(entity.state) || !isFinite(now)) return [];
    var alerts = entity.attributes && entity.attributes.Alerts;
    if (!Array.isArray(alerts)) return [];
    var result = [], byId = Object.create(null);
    alerts.forEach(function(raw) {
        if (!raw || typeof raw !== "object") return;
        var r = raw.properties || raw;
        var title = get(r, ["Event", "event", "title"]);
        var status = String(get(r, ["Status","status"]) || "").toLowerCase();
        if (status && status !== "actual") return;
        var canceled = /cancel/i.test(String(get(r, ["Message Type","MessageType","messageType","message_type"]) || ""));
        var category = typeof title === "string" ? kind(title) : 0;
        var onset = date(get(r, ["Onset","onset"]));
        // An NWS message can expire before the hazard even starts; hazard end is authoritative.
        var end = date(get(r, ["Ends","ends"]));
        if (!isFinite(end)) end = date(get(r, ["Expires","expires","Event Expires"]));
        var sent = date(get(r, ["Sent","sent","Effective","effective"]));
        var id = String(get(r, ["ID","id","Identifier","identifier","Event ID","event_id"]) ||
            get(raw, ["id"]) || [title, onset, end].join("|"));
        var severity = rank(get(r, ["Severity","severity"]), ["minor","moderate","severe","extreme"]);
        var certainty = rank(get(r, ["Certainty","certainty"]), ["unlikely","possible","likely","observed"]);
        var urgency = rank(get(r, ["Urgency","urgency"]), ["past","future","expected","immediate"]);
        // Future watches are intentionally suppressed until the actual onset. Warnings are
        // shown promptly upon issue. No invented start/end dates for feeds without them.
        var hidden = canceled || !category || (isFinite(sent) && sent > now) ||
            (isFinite(end) && end <= now) || (category === 3 && isFinite(onset) && onset > now);
        var row = {
            title: typeof title === "string" ? title.trim().slice(0, 160) : "",
            end: isFinite(end) ? end : null, tone: tone(category,severity,certainty),
            icon: "alert-outline", detail: "", category: category,
            severity: severity, certainty: certainty, urgency: urgency,
            sent: isFinite(sent) ? sent : 0, hidden: hidden
        };
        var old = byId[id];
        if (!old || row.sent > old.sent || (row.sent === old.sent && (hidden || !old.hidden)))
            byId[id] = row;
    });
    Object.keys(byId).forEach(function(id) {
        var row = byId[id];
        if (!row.hidden && row.title) result.push(row);
    });
    result.sort(function(a,b) {
        return b.category-a.category || b.severity-a.severity || b.certainty-a.certainty ||
            b.urgency-a.urgency || b.sent-a.sent;
    });
    return result;
}

function distance(entity) {
    if (!entity || !available(entity.state)) return null;
    var value = entity.state;
    if (typeof value !== "number" &&
            (typeof value !== "string" || !/^[+-]?(?:\d+(?:\.\d*)?|\.\d+)$/.test(value.trim()))) return null;
    value = Number(value);
    if (!isFinite(value)) return null;
    var unit = String(entity.attributes && entity.attributes.unit_of_measurement || "").toLowerCase().trim();
    if (unit !== "mi" && unit !== "km") return null;
    return { value: value, unit: unit, miles: unit === "km" ? value * 0.621371192237334 : value };
}

function lightningRow(source, cfg, now) {
    if (cfg.online && (!source.online || source.online.state !== "on")) return null;
    var timestamp = date(source.time && source.time.state);
    var age = now - timestamp, measured = distance(source.distance);
    // Same proximity/recency policy as Harborline Weather (not the pool-specific cutoff).
    // Unknown distance never turns into zero or an all-clear.
    if (isFinite(age) && age >= 0 && age < 30 * 60 * 1000 &&
            (!measured || (measured.miles >= 0 && measured.miles <= 15))) {
        return { title: measured ? "Lightning Nearby" : "Lightning Detected",
            detail: measured ? measured.value.toFixed(1) + " " + measured.unit : "",
            end: null, icon: "weather-lightning", tone: "amber" };
    }
    if (source.active && source.active.state === "on" && !measured && !isFinite(timestamp))
        return { title: "Lightning Detected", detail: "", end: null, icon: "weather-lightning", tone: "amber" };
    return null;
}

function rows(source, cfg, now, connected) {
    if (!connected || !source || !cfg || !isFinite(now)) return [];
    var official = officialRows(source.nws,now);
    // Keep the glanceable surface bounded: highest priority first; indicate extra
    // official alerts, not a claim that the complete alert list is visible.
    var result = official.slice(0, 3);
    if (official.length > 3)
        result.push({ title: "+" + (official.length - 3) + " more weather alerts",
            icon: "alert-outline", tone: "info", end: null, detail: "" });
    var lightning = lightningRow(source,cfg,now);
    if (lightning) result.push(lightning);
    return result;
}

if (typeof module !== "undefined") module.exports = {
    settings:settings, rows:rows, officialRows:officialRows, lightningRow:lightningRow
};
