/**
 * The choice of a season, shared by the home form, the frame "Changer de
 * saison" of the results page and the maps page (22/12/2026).
 *
 * Three pieces, each on elements its page owns:
 * - `wireKind`: the season and the kind ("Un été plutôt… chaud"), with the
 *   boxes of the record and the extreme day under it;
 * - `wireClimate`: the slider of the climates of the future, its name over the
 *   track, the warming of the climate chosen beside it;
 * - `drawSeason`: a season of that kind in that climate, at a place, drawn
 *   once `/api/kinds` has ranked the seasons there.
 *
 * `periodFrame` builds a compact form of the same choice (past by year, or
 * future by kind) for the results page.
 */

import { refuse } from "./bounds.js";
import { el } from "./dom.js";
import { seasonKinds } from "./fetch.js";
import { texts } from "./i18n.js";
import {
  DRAWN, anyYearOf, dayOf, draw, epochLabel, extraLabels, extrasOf, kindChoices, kindLabels, kindsOf, warmingTrack,
} from "./kinds.js";
import { rangeOf, yearsFor } from "./season.js";

/** A draw the data refuse (no year of the kind, dates not served): its message is for the visitor. */
export class DrawRefused extends Error {}

// The past climate stays served (the winter suggestions of the results page
// read it) but is not offered: the past is asked for by year (17/12/2026).
const PAST_EPOCH = "old";

/** The climates of the future offered, coldest first, as /api/config serves them. */
export function futureClimates(config) {
  return (config?.epochs ?? []).filter((epoch) => epoch.id !== PAST_EPOCH);
}

/** The four seasons, by name, in each select; `value` chosen. */
export function fillSeasons(selects, value) {
  for (const pick of selects) {
    pick.replaceChildren(
      ...Object.entries(texts.season).map(([name, label]) => el("option", { text: label, attrs: { value: name } })),
    );
    if (value) pick.value = value;
  }
}

/**
 * The kind of a season: the three drawn kinds named for the season ("Un hiver
 * plutôt… doux"), and the boxes of its side of the scale, one ticked at most.
 * The kind and the box survive a change of season when still offered.
 * `chosen()` is the box ticked, else the kind of the list.
 */
export function wireKind({ season, kind, label, extras, initial = "warm" }) {
  function fillExtras(ticked = extras.querySelector("input:checked")?.value ?? null) {
    const labels = extraLabels(season.value);
    const offered = extrasOf(season.value, kind.value);
    extras.replaceChildren(
      ...offered.map((name) => {
        const box = el("input", { attrs: { type: "checkbox", value: name } });
        box.checked = name === ticked;
        box.addEventListener("change", () => {
          if (!box.checked) return;
          for (const other of extras.querySelectorAll("input")) if (other !== box) other.checked = false;
        });
        return el("p", { className: "maps-check" }, [el("label", {}, [box, el("span", { text: labels[name] })])]);
      }),
    );
    extras.hidden = offered.length === 0;
  }
  function fill() {
    const chosen = kind.value || drawnOf(initial);
    const labels = kindChoices(season.value);
    if (label) label.textContent = texts.form.kindPrompt(texts.summary.seasons[season.value][0]);
    kind.replaceChildren(...DRAWN.map((name) => el("option", { text: labels[name], attrs: { value: name } })));
    kind.value = chosen;
    fillExtras();
  }
  season.addEventListener("change", fill);
  kind.addEventListener("change", () => fillExtras());
  fill();
  // A record or an extreme day asked for at the start: its side, its box ticked.
  if (!DRAWN.includes(initial)) fillExtras(initial);
  return {
    chosen: () => extras.querySelector("input:checked")?.value ?? kind.value,
    refill: fill,
  };
}

/** The drawn kind a record or an extreme day belongs to. */
function drawnOf(kind) {
  if (DRAWN.includes(kind)) return kind;
  return kind === "coldRecord" || kind === "coldestDay" ? "cool" : "warm";
}

/**
 * The slider of the climates of the future (21/12/2026): one notch a decade,
 * then the world after, its label under the track, a click on it moving there;
 * the track in the colour of the warming. Beside it (`when`, optional): the
 * global warming large, a sentence, the method behind the "?".
 */
export function wireClimate({ input, name, ticks, levels, initial, when = null, onChange = () => {} }) {
  input.max = String(levels.length - 1);
  input.value = String(Math.max(0, levels.findIndex((epoch) => epoch.id === initial)));
  ticks.style.setProperty("--notches", String(levels.length));
  input.style.setProperty("--warming", warmingTrack(levels));
  ticks.replaceChildren(
    ...levels.map((epoch, k) => {
      const tick = el("button", {
        className: "epoch-tick",
        text: texts.form.notch(epoch),
        attrs: { type: "button", tabindex: "-1", "aria-hidden": "true", style: `--k: ${k}` },
      });
      tick.addEventListener("click", () => {
        input.value = String(k);
        say();
        onChange();
      });
      return tick;
    }),
  );
  function say() {
    const epoch = levels[Number(input.value)];
    if (!epoch) return;
    name.textContent = epochLabel(epoch);
    input.setAttribute("aria-valuetext", epochLabel(epoch));
    for (const [k, tick] of [...ticks.children].entries()) tick.classList.toggle("on", k === Number(input.value));
    if (!when) return;
    when.text.textContent = texts.form.levelBrief(epoch);
    if (when.year) when.year.textContent = texts.form.levelYear(epoch);
    if (when.note) when.note.textContent = texts.form.levelDetail(epoch);
    when.box.hidden = !when.text.textContent;
  }
  input.addEventListener("input", say);
  input.addEventListener("change", onChange);
  say();
  return { chosen: () => levels[Number(input.value)]?.id ?? null };
}

/**
 * A season of `kind` in the climate `epochId` at `place` ({ latitude,
 * longitude, elevation }): the seasons of the place ranked by /api/kinds, one
 * year drawn (kinds.js). Its dates, and the day it opens on for an extreme
 * day. Throws DrawRefused when the data have none; a SearchError when the
 * server refuses; anything else when it does not answer.
 */
export async function drawSeason({ config, place, season, epochId, kind }) {
  const lat = Number(place.latitude);
  const epoch = config.epochs.find((e) => e.id === epochId);
  const asked = epoch && rangeOf(season, anyYearOf(epoch, yearsFor(season, lat, config)), lat);
  if (!asked) throw new DrawRefused(texts.form.noYear);
  const answer = await seasonKinds({
    latitude: place.latitude,
    longitude: place.longitude,
    elevation: place.elevation ?? null,
    start: asked.start,
    end: asked.end,
  });
  const ranked = answer.epochs.find((e) => e.id === epoch.id);
  const year = draw(ranked, kind);
  const range = year === null ? null : rangeOf(season, year, lat);
  if (!range) throw new DrawRefused(texts.form.noYear);
  const reason = refuse(range, config);
  if (reason) throw new DrawRefused(reason);
  return { range, year, day: dayOf(ranked, kind), kind, epoch: epoch.id };
}

/** The first and last observed years, or null. */
export function observedYears(config) {
  const observed = (config?.periods ?? []).filter((p) => p.origin === "observed");
  if (observed.length === 0) return null;
  return {
    first: Math.min(...observed.map((p) => Number(p.start.slice(0, 4)))),
    last: Math.max(...observed.map((p) => Number(p.end.slice(0, 4)))),
  };
}

/** The observed years a season can be asked for at a latitude. */
export function pastYears(config, season, latitude) {
  const observed = { ...config, periods: config.periods.filter((p) => p.origin === "observed") };
  return yearsFor(season, Number(latitude), observed);
}

let frames = 0;

/**
 * The whole choice in one compact row (results page, 22/12/2026): the period
 * (the past, a decade or the world after, with its warming), the season, then
 * the year for the past or the kind for the future, and a button. No slider:
 * the home form is the place for it.
 *
 * `initial`: { season, year, epoch (null for the past), kind }. On the button:
 * `onSeason({ season, year })` for the past, `onKind({ season, epoch, kind })`
 * for the future; either may return a message to show.
 */
export function periodFrame({ config, latitude, initial, onSeason, onKind }) {
  frames += 1;
  const id = (name) => `pf${frames}-${name}`;
  const words = texts.form;
  const span = observedYears(config);
  const PAST = "";
  const select = (name) => el("select", { attrs: { id: id(name) } });
  const field = (name, label, control) =>
    el("p", { className: "period-field" }, [el("label", { text: label, attrs: { for: id(name) } }), control]);

  const periodPick = select("period");
  const levels = futureClimates(config);
  periodPick.replaceChildren(
    el("option", { text: span ? texts.maps.epochPast(span.first, span.last) : texts.maps.pastNotch, attrs: { value: PAST } }),
    ...levels.map((epoch) => el("option", {
      text: `${words.epochs[epoch.id] ?? epoch.id} (${words.levelYear(epoch)})`, attrs: { value: epoch.id },
    })),
  );
  periodPick.value = initial.epoch && levels.some((e) => e.id === initial.epoch) ? initial.epoch : PAST;

  const seasonPick = select("season");
  fillSeasons([seasonPick], initial.season);
  const yearPick = select("year");
  const kindPick = select("kind");
  const yearField = field("year", words.year, yearPick);
  const kindField = field("kind", texts.maps.kind, kindPick);

  function fillYears() {
    const years = pastYears(config, seasonPick.value, latitude);
    const kept = Number(yearPick.value) || initial.year || span?.last;
    yearPick.replaceChildren(...years.map((y) => el("option", { text: String(y), attrs: { value: String(y) } })));
    if (years.length) yearPick.value = String(Math.min(Math.max(kept, years[0]), years.at(-1)));
  }
  function fillKinds() {
    const kept = kindPick.value || initial.kind || "warm";
    const labels = kindLabels(seasonPick.value);
    const offered = kindsOf(seasonPick.value);
    kindPick.replaceChildren(...offered.map((kind) => el("option", { text: labels[kind], attrs: { value: kind } })));
    kindPick.value = offered.includes(kept) ? kept : "warm";
  }
  function show() {
    const past = periodPick.value === PAST;
    yearField.hidden = !past;
    kindField.hidden = past;
    status.textContent = "";
  }
  seasonPick.addEventListener("change", () => {
    fillYears();
    fillKinds();
  });
  periodPick.addEventListener("change", show);

  const status = el("p", { className: "status", attrs: { "aria-live": "polite" } });
  const goButton = el("button", { text: words.submit, attrs: { type: "submit" } });
  const form = el("form", { className: "period-form" }, [
    el("div", { className: "period-row" }, [
      field("period", words.epoch, periodPick),
      field("season", words.season, seasonPick),
      yearField, kindField,
      el("p", { className: "period-go" }, [goButton]),
    ]),
    status,
  ]);
  fillYears();
  fillKinds();
  show();

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    goButton.disabled = true;
    const past = periodPick.value === PAST;
    if (!past) status.textContent = words.drawing;
    try {
      const message = past
        ? await onSeason({ season: seasonPick.value, year: Number(yearPick.value) })
        : await onKind({ season: seasonPick.value, epoch: periodPick.value, kind: kindPick.value });
      status.textContent = message ?? "";
    } finally {
      goButton.disabled = false;
    }
  });
  return form;
}

/**
 * Every year of the simulation a season of the future can come from
 * (22/12/2026), for whoever noted "Simulation : 2066, SSP3-7.0" and wants it
 * back: { year (served), model, scenario, epoch }, the epoch being the climate
 * where the year weighs most. Sorted by scenario, then year.
 */
export function simulationYears(config) {
  const levels = (config?.epochs ?? []).filter((e) => e.world !== null && e.world !== undefined);
  const best = new Map();
  for (const level of levels) {
    for (const year of level.years ?? []) {
      const weight = level.weights?.[year] ?? 0;
      if (!best.has(year) || weight > best.get(year).weight) best.set(year, { epoch: level.id, weight });
    }
  }
  return [...best.entries()].map(([year, { epoch }]) => {
    const period = config.periods.find((p) => Number(p.start.slice(0, 4)) <= year && year <= Number(p.end.slice(0, 4)));
    return { year, model: year - (period?.shift ?? 0), scenario: period?.scenario ?? "", epoch };
  }).sort((a, b) => a.scenario.localeCompare(b.scenario) || a.model - b.model);
}

/**
 * "Simulation : 2066, SSP3-7.0", small, as a list (22/12/2026): it reads as the
 * mention, and opens on every year of the simulation, grouped by scenario. The
 * year chosen goes to `onPick({ year, model, scenario, epoch })`.
 */
export function simulationPicker({ config, year, onPick }) {
  const items = simulationYears(config);
  const ssp = (scenario) => String(scenario).replace(/^ssp(\d)(\d)(\d)$/, "SSP$1-$2.$3");
  const scenarios = [...new Set(items.map((item) => item.scenario))];
  const select = el("select", { className: "model-select", attrs: { "aria-label": texts.summary.modelPick } },
    scenarios.map((scenario) => el("optgroup", { attrs: { label: ssp(scenario) } },
      items.filter((item) => item.scenario === scenario).map((item) => el("option", {
        text: texts.summary.model(item.model, item.scenario), attrs: { value: String(item.year) },
      })))));
  select.value = String(year);
  select.addEventListener("change", () => {
    const item = items.find((i) => i.year === Number(select.value));
    if (item) onPick(item);
  });
  return select;
}
