// Alpha extents [left, top, right, bottom] of the bundled 490 x 404
// Harborline bitmaps, matching both modes. Union the visible layers of each
// condition (see AmbientWeather.qml). Custom profiles retain their full canvas.
var extents = {
    sunny: [181,53,363,235],
    "clear-night": [200,74,388,211],
    partlycloudy: [35,30,386,307],
    cloudy: [35,113,419,323],
    windy: [41,47,401,331],
    "windy-variant": [41,64,401,331],
    fog: [11,157,421,327],
    exceptional: [245,115,423,277],
    lightning: [35,155,383,307],
    "lightning-rainy": [31,70,436,378],
    rainy: [31,70,436,378],
    pouring: [23,66,447,396],
    snowy: [37,65,448,361],
    "snowy-rainy": [31,65,448,378],
    hail: [33,64,449,362]
};
function layout(width,height,u,condition,night,animated,harborline) {
    var clear = condition === "sunny" || condition === "clear-night";
    var falling = ["rainy","pouring","lightning-rainy","snowy-rainy","snowy","hail"].indexOf(condition) >= 0;
    var bounds = harborline ? (extents[clear ? (night ? "clear-night" : "sunny") : condition] || [0,0,490,404]) : [0,0,490,404];
    var preferredScale = harborline && clear ? (night ? 1.85 : 1.78) : 1;
    // Figure drift: -3..6u horizontally; Falling: +/-7u horizontal and +/-16u vertical.
    // Reserve the whole motion envelope on all sides rather than clip moving pixels.
    var left = animated ? (falling ? 7 : 3) * u : 0;
    var right = animated ? (falling ? 7 : 6) * u : 0;
    var vertical = animated && falling ? 16*u : 0;
    var fit = Math.max(0, Math.min(width/490*preferredScale, height/404*preferredScale,
        (width-left-right)/(bounds[2]-bounds[0]), (height-2*vertical)/(bounds[3]-bounds[1])));
    return { width:490*fit, height:404*fit, x:width-right-bounds[2]*fit,
        y:height-vertical-bounds[3]*fit };
}
if (typeof module !== "undefined") module.exports = {layout:layout, extents:extents};
