/**
 * The way between the results page and the map page: the address of one built
 * from what the other shows. No DOM, no fetching: `node --test` checks it.
 *
 * What travels is a place (name, latitude, longitude), a season and a year,
 * and a day of it (`jour`) when the visitor moves from one day to the same day.
 * The results page reads dates (`debut`, `fin`), the map a season and a year
 * (`saison`, `annee`): one is turned into the other with season.js, so that
 * both pages agree on what "été 2063" is.
 */

import { rangeOf, seasonOf } from "./season.js";

/** The map page reads its seasons at this latitude: Europe is northern. */
export const MAP_LATITUDE = 50;

/**
 * The scenarios served at shifted dates (20/12/2026): SSP5-8.5 is read 400
 * years after its own (store.py, SHIFT; the `shift` of its period in
 * /api/config). An address writes the year of the simulation and the scenario
 * (`debut=2079-06-21&scenario=ssp585`); the pages and the API read the shifted
 * dates. A constant, not the config: the pages read their address before the
 * config comes (test_pages checks it against store.py).
 */
export const SHIFTS = { ssp585: 400 };

/** The first year served at shifted dates: below it, a date is a real one. */
export const SHIFTED_FROM = 2400;

/** A day moved by whole years: the calendar repeats every 400, 29 February too. */
export function moveYears(day, years) {
  return `${String(Number(day.slice(0, 4)) + years).padStart(4, "0")}${day.slice(4)}`;
}

/**
 * The served dates of an address: `debut`, `fin` and `jour` of a shifted
 * scenario moved to the dates the pages read, `scenario` dropped. An address
 * already at served dates (before 20/12/2026) passes as it is.
 */
export function servedQuery(query) {
  const next = new URLSearchParams(query);
  const shift = SHIFTS[next.get("scenario")] ?? 0;
  next.delete("scenario");
  for (const key of ["debut", "fin", "jour"]) {
    const day = next.get(key);
    if (shift && day && Number(day.slice(0, 4)) < SHIFTED_FROM) next.set(key, moveYears(day, shift));
  }
  return next;
}

/**
 * The address of served dates: the years of the simulation, and the scenario
 * when they are shifted. The reverse of servedQuery.
 */
export function publicQuery(query) {
  const next = new URLSearchParams(query);
  next.delete("scenario");
  const start = next.get("debut");
  const [scenario, shift] = Object.entries(SHIFTS).find(() => start && Number(start.slice(0, 4)) >= SHIFTED_FROM) ?? [];
  if (!shift) return next;
  for (const key of ["debut", "fin", "jour"]) {
    if (next.get(key)) next.set(key, moveYears(next.get(key), -shift));
  }
  next.set("scenario", scenario);
  return next;
}

/** A served year as an address writes it: { year, scenario } (scenario null when not shifted). */
export function publicYear(year) {
  if (year < SHIFTED_FROM) return { year, scenario: null };
  const [scenario, shift] = Object.entries(SHIFTS)[0];
  return { year: year - shift, scenario };
}

/** The served year of an address's year and scenario. */
export function servedYear(year, scenario) {
  const shift = SHIFTS[scenario] ?? 0;
  return shift && year < SHIFTED_FROM ? year + shift : year;
}

/**
 * The year of `season` a range falls in: the one whose dates hold the middle of
 * the range. A winter is the year it opens in (December 2080 to March 2081 is
 * 2080), as rangeOf says. Null when neither candidate holds it.
 */
export function seasonYear(season, start, end) {
  const middle = new Date((Date.parse(start) + Date.parse(end)) / 2).toISOString().slice(0, 10);
  const first = Number(start.slice(0, 4));
  for (const year of [first, first - 1, first + 1]) {
    const range = rangeOf(season, year, MAP_LATITUDE);
    if (range && range.start <= middle && middle <= range.end) return year;
  }
  return null;
}

/** The season and year of the map that hold a day: { season, year }. */
export function seasonOfDay(day) {
  const season = seasonOf(day, MAP_LATITUDE);
  return { season, year: seasonYear(season, day, day) };
}

/** Whether a point is inside the frame of the map (`map_box` of /api/config). */
export function insideMap(box, latitude, longitude) {
  return Boolean(box) &&
    latitude >= box.south && latitude <= box.north &&
    longitude >= box.west && longitude <= box.east;
}

/** Coordinates as they travel in an address: four decimals, about 10 m. */
const coordinate = (value) => String(Math.round(value * 1e4) / 1e4);

/**
 * The altitude of a place as it travels (`alt` in an address, `elevation` to
 * the API): whole metres, or null for anything that is not an altitude the API
 * accepts. A place without one is read at the altitude of its cell.
 */
export function elevationOf(value) {
  if (value === null || value === undefined || value === "") return null;
  const metres = Math.round(Number(value));
  return Number.isFinite(metres) && metres >= -500 && metres <= 6000 ? metres : null;
}

/** The map of a season, with a place marked on it. */
export function mapHref({
  season, year, place, latitude, longitude, elevation = null, day = null, variable = "tasmax", epoch = null, kind = null,
}) {
  const shown = publicYear(year);
  const query = new URLSearchParams({
    grandeur: variable,
    saison: season,
    annee: String(shown.year),
    lieu: place,
    lat: coordinate(latitude),
    lon: coordinate(longitude),
  });
  if (elevationOf(elevation) !== null) query.set("alt", String(elevationOf(elevation)));
  if (day) query.set("jour", shown.scenario ? moveYears(day, shown.year - year) : day);
  if (shown.scenario) query.set("scenario", shown.scenario);
  if (epoch) query.set("epoque", epoch);
  if (epoch && kind) query.set("type", kind);
  return `/cartes?${query}`;
}

/**
 * The map of the climates (/climats) for a place, with the query of its
 * results: the page marks the place and leads back to them.
 */
export function climatesHref(where) {
  return resultsHref(where).replace(/^\/resultats\?/, "/climats?");
}

/** The results of a season at a place. */
export function resultsHref({
  season, year, place, latitude, longitude, elevation = null, day = null, epoch = null, kind = null,
}) {
  const range = rangeOf(season, year, MAP_LATITUDE);
  const query = new URLSearchParams({
    lieu: place,
    lat: coordinate(latitude),
    lon: coordinate(longitude),
    debut: range.start,
    fin: range.end,
  });
  if (elevationOf(elevation) !== null) query.set("alt", String(elevationOf(elevation)));
  if (day && range.start <= day && day <= range.end) query.set("jour", day);
  // A season of a warming level (maps.js): the results name the level, not the year.
  if (epoch) query.set("epoque", epoch);
  // The kind it was drawn as (22/12/2026), said by the results page.
  if (epoch && kind) query.set("type", kind);
  return `/resultats?${publicQuery(query)}`;
}
