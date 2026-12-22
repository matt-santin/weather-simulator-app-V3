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
 * `periodFrame` builds the whole form (past by year, or future by kind) for
 * the pages that have no markup of their own for it: the results page.
 */

import { refuse } from "./bounds.js";
import { el } from "./dom.js";
import { seasonKinds } from "./fetch.js";
import { texts } from "./i18n.js";
import {
  DRAWN, anyYearOf, dayOf, draw, epochLabel, extraLabels, extrasOf, kindChoices, warmingTrack,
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
 * The whole choice, built here (results page, 22/12/2026): two tabs, the past
 * by season and year, the future by climate, season and kind, then a button.
 * The markup and the classes are those of the home form, so it reads the same.
 *
 * `initial`: { mode: "season" | "kind", season, year, epoch, kind }. On the
 * button: `onSeason({ season, year })` for the past, `onKind({ season, epoch,
 * kind })` for the future; either may return a message to show.
 */
export function periodFrame({ config, latitude, initial, onSeason, onKind }) {
  frames += 1;
  const id = (name) => `pf${frames}-${name}`;
  const words = texts.form;
  const span = observedYears(config);
  const tab = (mode, text) => el("button", {
    className: "mode", text, attrs: { type: "button", "aria-pressed": "false", "aria-controls": id(mode) },
  });
  const seasonTab = tab("season", span ? words.modeSeasonYears(span.first, span.last) : words.modeSeason);
  const kindTab = tab("kind", words.modeKind);

  const field = (name, label, control, className = "field") =>
    el("p", { className }, [el("label", { text: label, attrs: { for: id(name) } }), control]);
  const select = (name) => el("select", { attrs: { id: id(name) } });

  // The past: a season, a year.
  const seasonPick = select("season-past");
  const yearPick = select("year");
  const seasonPanel = el("div", { className: "dates", attrs: { id: id("season") } }, [
    field("season-past", words.season, seasonPick),
    field("year", words.year, yearPick),
  ]);

  // The future: a climate, a season, a kind.
  const slider = el("input", { attrs: { type: "range", id: id("epoch"), min: "0", max: "0", step: "1", value: "0" } });
  const climateName = el("output", { className: "epoch-name", attrs: { for: id("epoch") } });
  const ticks = el("span", { className: "epoch-ticks" });
  const whenYear = el("span", { className: "epoch-when-year", attrs: { "aria-hidden": "true" } });
  const whenText = el("span", { attrs: { "aria-live": "polite" } });
  const whenNote = el("p", { className: "hint-text", attrs: { id: id("epoch-note"), role: "tooltip" } });
  whenNote.hidden = true;
  const whenBox = el("div", { className: "epoch-when" }, [
    whenYear, whenText,
    el("button", {
      className: "hint", text: "?",
      attrs: { type: "button", "data-hint": "true", "aria-expanded": "false", "aria-controls": id("epoch-note"), "aria-label": words.epochHint },
    }),
    whenNote,
  ]);
  const kindSeason = select("season-kind");
  const kindPick = select("kind");
  const kindLabel = el("label", { attrs: { for: id("kind") } });
  const extras = el("div", { className: "kind-extras" });
  const kindPanel = el("div", { className: "kind-panel", attrs: { id: id("kind") + "-panel" } }, [
    el("div", { className: "dates kinds" }, [
      el("div", { className: "field epoch" }, [
        el("span", { className: "label-row" }, [el("label", { text: words.epoch, attrs: { for: id("epoch") } })]),
        climateName, slider, ticks,
      ]),
      whenBox,
      field("season-kind", words.season, kindSeason, "field season-field"),
      el("p", { className: "field kind-field" }, [kindLabel, kindPick]),
    ]),
    extras,
  ]);
  kindTab.setAttribute("aria-controls", kindPanel.id);

  const status = el("p", { className: "status", attrs: { "aria-live": "polite" } });
  const goButton = el("button", { text: words.submit, attrs: { type: "submit" } });
  const form = el("form", { className: "period-form" }, [
    el("div", { className: "modes", attrs: { role: "group" } }, [seasonTab, kindTab]),
    seasonPanel, kindPanel,
    el("p", { className: "period-go" }, [goButton]),
    status,
  ]);

  fillSeasons([seasonPick, kindSeason], initial.season);
  function fillYears() {
    const years = pastYears(config, seasonPick.value, latitude);
    const kept = Number(yearPick.value) || initial.year || span?.last;
    yearPick.replaceChildren(...years.map((y) => el("option", { text: String(y), attrs: { value: String(y) } })));
    if (years.length) yearPick.value = String(Math.min(Math.max(kept, years[0]), years.at(-1)));
  }
  seasonPick.addEventListener("change", fillYears);
  fillYears();
  const levels = futureClimates(config);
  const climate = wireClimate({
    input: slider, name: climateName, ticks, levels,
    initial: initial.epoch ?? config.epochs_default,
    when: { box: whenBox, year: whenYear, text: whenText, note: whenNote },
  });
  const kind = wireKind({ season: kindSeason, kind: kindPick, label: kindLabel, extras, initial: initial.kind ?? "warm" });

  let mode = initial.mode;
  function show(next) {
    mode = next;
    seasonPanel.hidden = mode !== "season";
    kindPanel.hidden = mode !== "kind";
    seasonTab.setAttribute("aria-pressed", String(mode === "season"));
    kindTab.setAttribute("aria-pressed", String(mode === "kind"));
    status.textContent = "";
  }
  seasonTab.addEventListener("click", () => show("season"));
  kindTab.addEventListener("click", () => show("kind"));
  show(mode);

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    goButton.disabled = true;
    if (mode === "kind") status.textContent = words.drawing;
    try {
      const message = mode === "season"
        ? await onSeason({ season: seasonPick.value, year: Number(yearPick.value) })
        : await onKind({ season: kindSeason.value, epoch: climate.chosen(), kind: kind.chosen() });
      status.textContent = message ?? "";
    } finally {
      goButton.disabled = false;
    }
  });
  return form;
}
