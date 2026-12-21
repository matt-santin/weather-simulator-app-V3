/**
 * A cool, normal or warm season of an epoch, drawn at random, or its record.
 *
 * The server ranks the years of each epoch (`/api/kinds`, src/app/api/kinds.py);
 * this file only names the kinds and draws one year among those of the kind
 * asked for. The records (7/11/2026) are no draw: the season of the epoch with the
 * highest, or the lowest, mean of the daily maximum, the criterion of the
 * ranking, read in the `values` the server sends. No DOM, no fetching: `node --test` checks it.
 */

import { texts } from "./i18n.js";

// In the order of the scale, from the coldest record to the hottest.
export const KINDS = ["coldRecord", "cool", "normal", "warm", "record"];

/**
 * The kinds a season offers: the five above, then its extreme days: the hottest
 * day and the coldest night in spring, summer and autumn (the coldest night
 * since 17/11/2026), the coldest night only in winter (7/11/2026).
 */
export function kindsOf(season) {
  return season === "winter" ? [...KINDS, "coldestDay"] : [...KINDS, "hottestDay", "coldestDay"];
}

/** The peak of the epoch a day kind asks for, or null for the other kinds. */
function peakOf(ranked, kind) {
  if (kind === "hottestDay") return ranked?.hottest ?? null;
  if (kind === "coldestDay") return ranked?.coldest ?? null;
  return null;
}

/** The day a kind leads to (the extreme day), or null: the season opens on it. */
export function dayOf(ranked, kind) {
  return peakOf(ranked, kind)?.date ?? null;
}

/** The words of the drawn kinds in the home list, after "Un été plutôt…". */
export function kindChoices(season) {
  return season === "winter" ? texts.form.kindChoicesWinter : texts.form.kindChoices;
}

/**
 * The kinds offered as boxes under a drawn kind, on its side of the scale: the
 * coldest record and the coldest night under cool, the hottest record (and the
 * hottest day out of winter) under warm, nothing under normal.
 */
export function extrasOf(season, kind) {
  const winter = season === "winter";
  if (kind === "cool") return ["coldRecord", "coldestDay"];
  if (kind === "warm") return winter ? ["record"] : ["record", "hottestDay"];
  return [];
}

/** The words of the boxes: "Voir le record de chaleur". */
export function extraLabels(season) {
  return season === "winter" ? texts.form.kindExtrasWinter : texts.form.kindExtras;
}

/** The words of the kinds: a winter is cold or mild, not cool or warm. */
export function kindLabels(season) {
  return season === "winter" ? texts.form.kindsWinter : texts.form.kinds;
}

/** What the epoch is called in the list, with its years. */
export function epochLabel(epoch) {
  const label = texts.form.epochs[epoch.id] ?? epoch.id;
  if (isLevel(epoch)) return texts.form.levelOption(label, epoch.world, epoch.tracc, epoch.id === "actuel");
  return texts.form.epochOption(label, epoch.first, epoch.last);
}

/**
 * A climate of the future (src/app/levels.py): a decade or the world after,
 * named by its warming rather than a span of years.
 */
export function isLevel(epoch) {
  return epoch?.world !== null && epoch?.world !== undefined;
}

/**
 * The year a season is asked for in, to query `/api/kinds`: the first one of
 * the epoch that `yearsFor` offers. Any year of the epoch would do, the server
 * shifts the dates to every other; it only has to be a served one.
 */
export function anyYearOf(epoch, years) {
  const own = epoch.years ?? [];
  return years.find((year) => (own.length ? own.includes(year) : year >= epoch.first && year <= epoch.last)) ?? null;
}

/**
 * The record of an epoch: the year of the highest value (`sign` 1) or of the
 * lowest (`sign` -1), the later one on a tie. Null when there is no value.
 */
export function record(ranked, sign = 1) {
  let best = null;
  for (const [year, value] of Object.entries(ranked?.values ?? {})) {
    if (best === null || sign * value >= sign * best.value) best = { year: Number(year), value };
  }
  return best?.year ?? null;
}

/**
 * One year of `ranked[kind]`, or null if there is none. `random` is in [0, 1).
 * The record is not drawn: it is the one year.
 */
/** The kinds whose year is drawn at random: the others always give the same one. */
export const DRAWN = ["cool", "normal", "warm"];

/**
 * Another year of the same kind than `shown`, or null when there is none: the
 * kind has one year only, or always gives the same (a record, an extreme day).
 */
export function drawAnother(ranked, kind, shown, random = Math.random) {
  if (!DRAWN.includes(kind)) return null;
  return pick((ranked?.[kind] ?? []).filter((year) => year !== shown), ranked?.weights, random);
}

/**
 * One of `years` by its weight (21/12/2026: the years of a decade weigh what the
 * world they belong to is likely), all alike without weights; null if none.
 */
export function pick(years, weights, random = Math.random) {
  if (years.length === 0) return null;
  const w = years.map((year) => (weights ? weights[year] ?? 0 : 1));
  const total = w.reduce((a, b) => a + b, 0);
  if (!(total > 0)) return years[Math.min(years.length - 1, Math.floor(random() * years.length))];
  let left = random() * total;
  for (const [k, year] of years.entries()) {
    left -= w[k];
    if (left < 0) return year;
  }
  return years.at(-1);
}

export function draw(ranked, kind, random = Math.random) {
  if (kind === "hottestDay" || kind === "coldestDay") return peakOf(ranked, kind)?.year ?? null;
  if (kind === "record") return record(ranked, 1);
  if (kind === "coldRecord") return record(ranked, -1);
  return pick(ranked?.[kind] ?? [], ranked?.weights, random);
}

// The colours of the warming (20/12/2026), by global warming: green near
// today's +1.5 °C, yellow at +2.5, a dark red at +4.
const WARMING = [[1.5, [63, 155, 79]], [2, [168, 194, 58]], [2.5, [240, 196, 25]], [3, [236, 138, 28]],
  [3.5, [200, 54, 29]], [4, [110, 15, 18]]];

/** The colour of a global warming, between those of WARMING. */
export function warmingColour(world) {
  const v = Math.min(WARMING.at(-1)[0], Math.max(WARMING[0][0], world));
  const k = Math.max(0, WARMING.findIndex(([w]) => w >= v) - 1);
  const [[w0, c0], [w1, c1]] = [WARMING[k], WARMING[k + 1]];
  const t = (v - w0) / (w1 - w0);
  return `rgb(${c0.map((c, i) => Math.round(c + t * (c1[i] - c))).join(" ")})`;
}

/**
 * The track of a slider of climates (21/12/2026): each notch in the colour of
 * its median warming, so that the 2090s are orange and not the red of +4 °C.
 * `before` colours put first (the grey of the past on the map page).
 */
export function warmingTrack(epochs, before = []) {
  const colours = [...before, ...epochs.map((e) => warmingColour(e.world))];
  const n = colours.length;
  return `linear-gradient(to right, ${colours.map((c, k) => `${c} ${n > 1 ? (100 * k) / (n - 1) : 0}%`).join(", ")})`;
}
