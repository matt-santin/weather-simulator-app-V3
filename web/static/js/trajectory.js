/**
 * The chart of the periods of the results page (21/12/2026): the global
 * warming under the policies in force in 2025 (ScenarioMIP-CMIP7 Medium,
 * FaIR; web/static/geo/rechauffement.json, figures/niveaux/cmip7_medium.py),
 * its median and its 17-83 % and 5-95 % ranges, the observed global warming
 * year by year (ERA5, Copernicus, data/c3s), then the climates the site
 * serves: one column a decade, with the median and the 17-83 % range of its
 * middle year, and the world after, at the right of 2100.
 *
 * The chart is a way to pick the period: a year of the past (a click on it
 * asks for that year's weather) or a climate of the future (a click in its
 * column asks for a season of it). Hovering says what a click would give.
 */

import { texts } from "./i18n.js";

const NS = "http://www.w3.org/2000/svg";
const W = 560;
const H = 300;
// The right margin holds the column of the world after.
const M = { left: 38, right: 60, top: 14, bottom: 26 };
const X0 = 1960;
const X1 = 2100;
const Y0 = 0;
const Y1 = 5.6;
const PRESENT = 2025;
// The colour of the curve (21/12/2026: the blue of figures/niveaux/cmip7_medium.png): dark on the white card of the
// results page, light on a dark page.
const ACCENT = { light: "#2a6fb0", dark: "#7fb2e5" };

const x = (year) => M.left + ((year - X0) / (X1 - X0)) * (W - M.left - M.right);
const y = (value) => H - M.bottom - ((value - Y0) / (Y1 - Y0)) * (H - M.top - M.bottom);
const unx = (px) => X0 + ((px - M.left) / (W - M.left - M.right)) * (X1 - X0);
// The column of the world after, right of 2100.
const AFTER = { left: x(X1) + 10, right: W - 8 };

function node(name, attrs = {}, text = null) {
  const element = document.createElementNS(NS, name);
  for (const [key, value] of Object.entries(attrs)) element.setAttribute(key, String(value));
  if (text !== null) element.textContent = text;
  return element;
}

const path = (points) => points.map(([a, b], k) => `${k ? "L" : "M"}${x(a).toFixed(1)},${y(b).toFixed(1)}`).join("");

/** The area between two curves of `data`. */
function area(data, low, high) {
  const upper = data.years.map((year, k) => [year, data[high][k]]);
  const lower = data.years.map((year, k) => [year, data[low][k]]).reverse();
  return `${path(upper)}L${path(lower).slice(1)}Z`;
}

/** The decade of a climate id ("d2070"), or null for the world after. */
const decadeOf = (id) => (/^d\d{4}$/.test(id) ? Number(id.slice(1)) : null);

/**
 * Draw the chart in `holder`. `climates` are the climates of the future of
 * /api/config (id, world, low, high); `past` the first and last years a click
 * may ask for. `onYear(year)` and `onClimate(id)` are called on a click,
 * `caption` receives what the pointer shows. Returns `select(kind, value)`,
 * kind "year" or "climate", to show a choice made elsewhere.
 */
export function drawTrajectory(holder, caption, data, { climates, past, onYear, onClimate, light = false }) {
  const accent = light ? ACCENT.light : ACCENT.dark;
  const words = texts.periodChart;
  const svg = node("svg", { viewBox: `0 0 ${W} ${H}`, class: light ? "trajectory trajectory-light" : "trajectory", role: "img", "aria-label": words.label });

  for (let v = 0; v <= 5; v += 1) {
    svg.append(node("line", { x1: M.left, x2: W - M.right, y1: y(v), y2: y(v), class: "trajectory-grid" }));
    svg.append(node("text", { x: M.left - 6, y: y(v) + 3, class: "trajectory-tick", "text-anchor": "end" }, `+${v}`));
  }
  for (const year of [1970, 2000, 2025, 2050, 2075, 2100]) {
    svg.append(node("text", { x: x(year), y: H - 8, class: "trajectory-tick", "text-anchor": "middle" }, String(year)));
  }
  svg.append(node("text", { x: 4, y: M.top - 2, class: "trajectory-axis" }, words.world));
  svg.append(node("line", { x1: x(PRESENT + 0.5), x2: x(PRESENT + 0.5), y1: M.top, y2: H - M.bottom, class: "trajectory-now" }));

  // The columns of the climates, under the curve: a decade from its first year
  // to the first of the next, the world after in its own column.
  const columns = climates.map((climate) => {
    const decade = decadeOf(climate.id);
    const [left, right] = decade ? [x(decade), x(Math.min(decade + 10, X1 + 1))] : [AFTER.left, AFTER.right];
    const rect = node("rect", { x: left + 0.5, width: right - left - 1, y: M.top, height: H - M.bottom - M.top,
      class: "trajectory-decade" });
    svg.append(rect);
    return { ...climate, decade, left, right, rect };
  });
  svg.append(node("text", { x: (AFTER.left + AFTER.right) / 2, y: H - 8, class: "trajectory-tick", "text-anchor": "middle" },
    words.after));

  // The ranges, then the median.
  svg.append(node("path", { d: area(data, "p5", "p95"), fill: accent, class: "trajectory-wide" }));
  svg.append(node("path", { d: area(data, "p17", "p83"), fill: accent, class: "trajectory-likely" }));
  svg.append(node("path", { d: path(data.years.map((year, k) => [year, data.p50[k]])), stroke: accent,
    class: "trajectory-median" }));

  // Each climate: its median and 17-83 % range, at the middle of its column.
  for (const c of columns) {
    const middle = (c.left + c.right) / 2;
    svg.append(node("line", { x1: middle, x2: middle, y1: y(c.high), y2: y(c.low), class: "trajectory-bar" }));
    svg.append(node("circle", { cx: middle, cy: y(c.world), r: 3, class: "trajectory-dot" }));
  }

  // The past, year by year: the observed global warming.
  const o = data.observed ?? { years: [], values: [] };
  svg.append(node("path", { d: path(o.years.map((year, k) => [year, o.values[k]])), class: "trajectory-observed" }));
  for (const [k, year] of o.years.entries()) {
    svg.append(node("circle", { cx: x(year), cy: y(o.values[k]), r: 2, class: "trajectory-point" }));
  }

  const cursor = node("line", { y1: M.top, y2: H - M.bottom, class: "trajectory-cursor", visibility: "hidden" });
  const ring = node("circle", { r: 5, class: "trajectory-ring", visibility: "hidden" });
  svg.append(cursor, ring);
  holder.replaceChildren(svg);

  // Where a year of the past is marked: its observed value, else the median.
  const heightOf = (year) => (o.years.includes(year) ? o.values[o.years.indexOf(year)] : data.p50[data.years.indexOf(year)]);
  let chosen = null; // { kind: "year" | "climate", value }

  function pointer(event) {
    const box = svg.getBoundingClientRect();
    const px = ((event.clientX - box.left) / box.width) * W;
    const column = columns.find((c) => px >= c.left && px < c.right);
    if (column) return { kind: "climate", value: column.id };
    if (px < M.left) return null;
    const year = Math.round(unx(px));
    if (!past || year > past[1]) return null;
    return { kind: "year", value: Math.max(past[0], year) };
  }

  function show(target) {
    const shown = target ?? chosen;
    cursor.setAttribute("visibility", "hidden");
    ring.setAttribute("visibility", "hidden");
    for (const c of columns) c.rect.classList.toggle("on", shown?.kind === "climate" && shown.value === c.id);
    if (!shown) {
      caption.textContent = words.hint;
      return;
    }
    if (shown.kind === "year") {
      cursor.setAttribute("x1", x(shown.value));
      cursor.setAttribute("x2", x(shown.value));
      ring.setAttribute("cx", x(shown.value));
      ring.setAttribute("cy", y(heightOf(shown.value) ?? 0));
      cursor.setAttribute("visibility", "visible");
      ring.setAttribute("visibility", "visible");
      const k = o.years.indexOf(shown.value);
      caption.textContent = k < 0 ? String(shown.value) : words.yearCaption(shown.value, o.values[k]);
      return;
    }
    const c = columns.find((column) => column.id === shown.value);
    caption.textContent = c ? words.climateCaption(texts.form.epochs[c.id] ?? c.id, c.world, c.low, c.high) : "";
  }

  svg.addEventListener("pointermove", (event) => show(pointer(event)));
  svg.addEventListener("pointerleave", () => show(null));
  svg.addEventListener("click", (event) => {
    const target = pointer(event);
    if (!target) return;
    chosen = target;
    show(chosen);
    if (target.kind === "year") onYear(target.value);
    else onClimate(target.value);
  });
  show(null);
  return (kind, value) => {
    chosen = kind && value !== null ? { kind, value } : null;
    show(chosen);
  };
}
