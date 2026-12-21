/**
 * The chart of the home page (17/12/2026, mock-up): the warming of Europe, the
 * past year by year (observed), then the four scenarios of the CMIP6 models,
 * and over the future the bands of the climates the site serves
 * (web/static/geo/trajectoires.json, figures/niveaux/accueil_graphe.py).
 *
 * The chart is a way to pick the period: a year of the past (a click on it
 * asks for that year's weather), or a climate of the future (a click in a
 * band asks for a season of that climate). Hovering says what a click would
 * give. A band is a height, not a span of years: the scenarios cross it at
 * their own pace, and the parts of their curves inside it are drawn thicker.
 */

import { texts } from "./i18n.js";

const NS = "http://www.w3.org/2000/svg";
const W = 560;
const H = 300;
// The right margin holds the column of the world levels (20/12/2026).
const M = { left: 38, right: 50, top: 12, bottom: 26 };
const X0 = 1965;
const X1 = 2100;
const Y0 = -0.75;
const Y1 = 7;
const PRESENT = 2025;
// The colours of the scenarios: light on the dark home, dark on the white card
// of the results page (those of figures/niveaux/trajectoires.py).
const DARK_PAGE = { ssp126: "#7fb2e5", ssp245: "#a8dcee", ssp370: "#f2a65a", ssp585: "#e8604a" };
const LIGHT_PAGE = { ssp126: "#1d4e89", ssp245: "#3f8fb5", ssp370: "#d07a1c", ssp585: "#a3201b" };

const x = (year) => M.left + ((year - X0) / (X1 - X0)) * (W - M.left - M.right);
const y = (value) => H - M.bottom - ((value - Y0) / (Y1 - Y0)) * (H - M.top - M.bottom);
const unx = (px) => X0 + ((px - M.left) / (W - M.left - M.right)) * (X1 - X0);
const uny = (py) => Y0 + ((H - M.bottom - py) / (H - M.top - M.bottom)) * (Y1 - Y0);

function node(name, attrs = {}, text = null) {
  const element = document.createElementNS(NS, name);
  for (const [key, value] of Object.entries(attrs)) element.setAttribute(key, String(value));
  if (text !== null) element.textContent = text;
  return element;
}

const path = (points) => points.map(([a, b], k) => `${k ? "L" : "M"}${x(a).toFixed(1)},${y(b).toFixed(1)}`).join("");

/** The parts of a curve inside [low, high): one list of points per run of years. */
function inside(years, values, low, high) {
  const runs = [];
  let run = null;
  years.forEach((year, k) => {
    const ok = values[k] >= low && (high === null || values[k] < high);
    if (ok) {
      if (!run) runs.push((run = []));
      run.push([year, values[k]]);
    } else run = null;
  });
  return runs;
}

/**
 * Draw the chart in `holder`; `onYear(year)` and `onBand(id)` are called on a
 * click, `caption` receives what the pointer shows. Returns `select(kind, value)`
 * to show a choice made elsewhere.
 */
export function drawTrajectory(holder, caption, data, { onYear, onBand, onPoint = null, light = false }) {
  const COLORS = light ? LIGHT_PAGE : DARK_PAGE;
  const words = texts.periodChart;
  const svg = node("svg", { viewBox: `0 0 ${W} ${H}`, class: light ? "trajectory trajectory-light" : "trajectory", role: "img", "aria-label": words.label });

  // The axis of Europe; the world levels are named by the bands (17/12/2026:
  // a second axis made the chart too busy).
  for (let v = 0; v <= 6; v += 1) {
    svg.append(node("line", { x1: M.left, x2: W - M.right, y1: y(v), y2: y(v), class: "trajectory-grid" }));
    svg.append(node("text", { x: M.left - 6, y: y(v) + 3, class: "trajectory-tick", "text-anchor": "end" }, `+${v}`));
  }
  for (const year of [1970, 2000, 2025, 2050, 2075, 2100]) {
    svg.append(node("text", { x: x(year), y: H - 8, class: "trajectory-tick", "text-anchor": "middle" }, String(year)));
  }
  svg.append(node("text", { x: 4, y: M.top + 2, class: "trajectory-axis" }, words.europe));
  svg.append(node("line", { x1: x(PRESENT + 0.5), x2: x(PRESENT + 0.5), y1: M.top, y2: H - M.bottom, class: "trajectory-now" }));

  // The bands of the future climates, drawn under the curves. Their world
  // warming is a column of its own at the right (20/12/2026): the axis on the
  // left is European, and a band named "+2 °C" at +2.8 on it was misread. The
  // band shown is named in full inside the chart, the others not.
  svg.append(node("text", { x: W - 2, y: M.top + 2, class: "trajectory-axis", "text-anchor": "end" }, words.world));
  const bands = data.bands.map((band) => {
    const top = band.high === null ? Y1 : band.high;
    const rect = node("rect", { x: x(PRESENT + 0.5), width: x(X1) - x(PRESENT + 0.5), y: y(top), height: y(band.low) - y(top),
      class: "trajectory-band" });
    // Named at the left of the future, where the curves are still under the
    // warmer bands; today's climate, which they cross there, at the bottom right.
    const today = band.id === "actuel";
    const label = node("text", { x: today ? x(X1) - 4 : x(PRESENT + 0.5) + 4, y: today ? y(band.low) - 4 : y(top) + 11,
      class: "trajectory-bandlabel", "text-anchor": today ? "end" : "start", visibility: "hidden" }, words.bands[band.id] ?? band.id);
    const edge = W - M.right;
    const bracket = node("line", { x1: edge + 3, x2: edge + 3, y1: y(top) + 1.5, y2: y(band.low) - 1.5, class: "trajectory-bracket" });
    const short = node("text", { x: edge + 8, y: (y(top) + y(band.low)) / 2 + 3.5, class: "trajectory-world" },
      words.bandsShort[band.id] ?? band.id);
    svg.append(rect, label, bracket, short);
    return { ...band, top, rect, label, short };
  });

  // The ranges of the models, then the medians.
  for (const [scenario, s] of Object.entries(data.scenarios)) {
    const upper = s.years.map((year, k) => [year, s.high[k]]);
    const lower = s.years.map((year, k) => [year, s.low[k]]).reverse();
    svg.append(node("path", { d: `${path(upper)}L${path(lower).slice(1)}Z`, fill: COLORS[scenario], class: "trajectory-range" }));
  }
  const h = data.historical;
  svg.append(node("path", { d: path(h.years.map((year, k) => [year, h.median[k]]).filter(([year]) => year >= X0)),
    class: "trajectory-historical" }));
  for (const [scenario, s] of Object.entries(data.scenarios)) {
    svg.append(node("path", { d: path(s.years.map((year, k) => [year, s.median[k]])), stroke: COLORS[scenario],
      class: "trajectory-median" }));
  }
  const strong = node("g", { class: "trajectory-strong" });
  svg.append(strong);

  // The past, year by year.
  const o = data.observed;
  svg.append(node("path", { d: path(o.years.map((year, k) => [year, o.values[k]])), class: "trajectory-observed" }));
  for (const [k, year] of o.years.entries()) {
    svg.append(node("circle", { cx: x(year), cy: y(o.values[k]), r: 2.2, class: "trajectory-point" }));
  }
  // The future, year by year: the years of the simulation placed on each curve
  // by their warming level (figures/niveaux/accueil_graphe.py, points).
  const future = [];
  for (const [scenario, f] of Object.entries(data.future ?? {})) {
    f.years.forEach((year, k) => {
      future.push({ scenario, year, value: f.values[k], served: f.served[k], id: f.ids[k] });
      svg.append(node("circle", { cx: x(year), cy: y(f.values[k]), r: 1.7, fill: COLORS[scenario],
        class: "trajectory-future" }));
    });
  }
  const cursor = node("line", { y1: M.top, y2: H - M.bottom, class: "trajectory-cursor", visibility: "hidden" });
  const ring = node("circle", { r: 5, class: "trajectory-ring", visibility: "hidden" });
  svg.append(cursor, ring);

  // The legend: one line per scenario, in its colour, the highest emissions on
  // top as their curve is.
  const legend = node("g", { class: "trajectory-legend" });
  Object.keys(data.scenarios).reverse().forEach((scenario, k) => {
    legend.append(node("text", { x: M.left + 8, y: M.top + 28 + k * 13, fill: COLORS[scenario] }, words.scenarios[scenario]));
  });
  svg.append(legend);

  holder.replaceChildren(svg);

  let chosen = null; // { kind: "year" | "band", value }

  function pointer(event) {
    const box = svg.getBoundingClientRect();
    const px = ((event.clientX - box.left) / box.width) * W;
    const py = ((event.clientY - box.top) / box.height) * H;
    if (px < M.left || px > W - M.right) return null;
    const year = Math.round(unx(px));
    if (year <= PRESENT) {
      const k = o.years.indexOf(Math.max(o.years[0], year));
      return k < 0 ? null : { kind: "year", value: o.years[k] };
    }
    // A point of the future under the pointer, within a few units, before the bands.
    if (onPoint) {
      let best = null;
      let distance = 7;
      for (const point of future) {
        const d = Math.hypot(x(point.year) - px, y(point.value) - py);
        if (d < distance) [best, distance] = [point, d];
      }
      if (best) return { kind: "point", value: best };
    }
    const v = uny(py);
    const band = bands.find((b) => v >= b.low && v < b.top)
      ?? bands.reduce((best, b) => (Math.abs((b.low + b.top) / 2 - v) < Math.abs((best.low + best.top) / 2 - v) ? b : best));
    return { kind: "band", value: band.id };
  }

  function show(target) {
    const shown = target ?? chosen;
    cursor.setAttribute("visibility", "hidden");
    ring.setAttribute("visibility", "hidden");
    strong.replaceChildren();
    for (const band of bands) {
      const on = shown?.kind === "band" && shown.value === band.id;
      band.rect.classList.toggle("on", on);
      band.short.classList.toggle("on", on);
      band.label.setAttribute("visibility", on ? "visible" : "hidden");
    }
    if (!shown) {
      caption.textContent = words.hint;
      return;
    }
    if (shown.kind === "year") {
      const k = o.years.indexOf(shown.value);
      cursor.setAttribute("x1", x(shown.value));
      cursor.setAttribute("x2", x(shown.value));
      ring.setAttribute("cx", x(shown.value));
      ring.setAttribute("cy", y(o.values[k]));
      cursor.setAttribute("visibility", "visible");
      ring.setAttribute("visibility", "visible");
      caption.textContent = String(shown.value);
      return;
    }
    if (shown.kind === "point") {
      const point = shown.value;
      ring.setAttribute("cx", x(point.year));
      ring.setAttribute("cy", y(point.value));
      ring.setAttribute("visibility", "visible");
      caption.textContent = words.point(point.year, words.scenarios[point.scenario]);
      return;
    }
    const band = bands.find((b) => b.id === shown.value);
    for (const [scenario, s] of Object.entries(data.scenarios)) {
      for (const run of inside(s.years, s.median, band.low, band.high)) {
        strong.append(node("path", { d: path(run), stroke: COLORS[scenario], class: "trajectory-thick" }));
      }
    }
    caption.textContent = words.bandCaption(texts.form.epochs[band.id] ?? band.id, band.low, band.top);
  }

  svg.addEventListener("pointermove", (event) => show(pointer(event)));
  svg.addEventListener("pointerleave", () => show(null));
  svg.addEventListener("click", (event) => {
    const target = pointer(event);
    if (!target) return;
    chosen = target;
    show(chosen);
    if (target.kind === "year") onYear(target.value);
    else if (target.kind === "point") onPoint(target.value);
    else onBand(target.value);
  });
  show(null);
  return (kind, value) => {
    // A point is asked for by its served year: the first on a curve.
    if (kind === "point") value = future.find((point) => point.served === value) ?? null;
    chosen = kind && value !== null ? { kind, value } : null;
    show(chosen);
  };
}
