import assert from "node:assert/strict";
import { test } from "node:test";

import {
  insideMap, mapHref, publicQuery, publicYear, resultsHref, seasonOfDay, seasonYear, servedQuery, servedYear,
} from "../../web/static/js/links.js";

const BOX = { west: -25, east: 45, south: 34, north: 72 };

test("a season's year is the one its dates open in", () => {
  assert.equal(seasonYear("summer", "2063-06-21", "2063-09-20"), 2063);
  assert.equal(seasonYear("winter", "2080-12-21", "2081-03-20"), 2080);
  // A part of a winter, in January: the winter that opened the December before.
  assert.equal(seasonYear("winter", "2081-01-05", "2081-02-10"), 2080);
});

test("a range outside its season has no year", () => {
  assert.equal(seasonYear("summer", "2063-01-01", "2063-02-01"), null);
});

test("the map shows the places inside its frame only", () => {
  assert.ok(insideMap(BOX, 45.75, 4.85));
  assert.ok(!insideMap(BOX, 33.9, 4.85));
  assert.ok(!insideMap(BOX, 45.75, 46));
  assert.ok(!insideMap(null, 45.75, 4.85));
});

test("results and map send each other the same season at the same place", () => {
  const asked = { season: "winter", year: 2080, place: "Grenoble", latitude: 45.178712, longitude: 5.714791 };
  const map = new URL(mapHref(asked), "http://x");
  assert.equal(map.pathname, "/cartes");
  assert.deepEqual(Object.fromEntries(map.searchParams), {
    grandeur: "tasmax", saison: "winter", annee: "2080", lieu: "Grenoble", lat: "45.1787", lon: "5.7148",
  });
  const results = new URL(resultsHref(asked), "http://x");
  assert.equal(results.pathname, "/resultats");
  assert.deepEqual(Object.fromEntries(results.searchParams), {
    lieu: "Grenoble", lat: "45.1787", lon: "5.7148", debut: "2080-12-21", fin: "2081-03-20",
  });
  const back = Object.fromEntries(results.searchParams);
  assert.equal(seasonYear("winter", back.debut, back.fin), 2080);
});

test("a day is in the season of the map that holds it", () => {
  assert.deepEqual(seasonOfDay("2063-07-14"), { season: "summer", year: 2063 });
  assert.deepEqual(seasonOfDay("2081-01-10"), { season: "winter", year: 2080 });
  assert.deepEqual(seasonOfDay("2080-12-25"), { season: "winter", year: 2080 });
});

test("a day travels with the season, when the season holds it", () => {
  const asked = { season: "summer", year: 2063, place: "Lyon", latitude: 45.75, longitude: 4.85 };
  const map = new URL(mapHref({ ...asked, day: "2063-07-14" }), "http://x");
  assert.equal(map.searchParams.get("jour"), "2063-07-14");
  const results = new URL(resultsHref({ ...asked, day: "2063-07-14" }), "http://x");
  assert.equal(results.searchParams.get("jour"), "2063-07-14");
  const outside = new URL(resultsHref({ ...asked, day: "2063-12-01" }), "http://x");
  assert.equal(outside.searchParams.get("jour"), null);
  assert.equal(new URL(mapHref(asked), "http://x").searchParams.get("jour"), null);
});

test("the altitude of a place travels in whole metres, or not at all", async () => {
  const { elevationOf } = await import("../../web/static/js/links.js");
  assert.equal(elevationOf("1035.4"), 1035);
  assert.equal(elevationOf(0), 0);
  for (const none of [null, undefined, "", "haut", 9000, -900]) assert.equal(elevationOf(none), null);

  const asked = { season: "winter", year: 2080, place: "Chamonix", latitude: 45.92, longitude: 6.87 };
  assert.equal(new URL(resultsHref(asked), "http://x").searchParams.has("alt"), false);
  assert.equal(new URL(mapHref(asked), "http://x").searchParams.has("alt"), false);
  const high = { ...asked, elevation: 1035 };
  assert.equal(new URL(resultsHref(high), "http://x").searchParams.get("alt"), "1035");
  assert.equal(new URL(mapHref(high), "http://x").searchParams.get("alt"), "1035");
});

test("an address writes the year of the simulation and its scenario, the pages read the served dates", () => {
  const served = new URLSearchParams({ lieu: "Lyon", debut: "2479-12-21", fin: "2480-03-20", jour: "2480-02-29" });
  const shown = publicQuery(served);
  assert.equal(shown.get("debut"), "2079-12-21");
  assert.equal(shown.get("fin"), "2080-03-20");
  assert.equal(shown.get("jour"), "2080-02-29");
  assert.equal(shown.get("scenario"), "ssp585");
  assert.equal(servedQuery(shown).toString(), served.toString());
  // SSP3-7.0 and the past: no scenario written, nothing moved.
  const plain = new URLSearchParams({ debut: "2079-06-21", fin: "2079-09-20" });
  assert.equal(publicQuery(plain).toString(), plain.toString());
  assert.equal(servedQuery(plain).toString(), plain.toString());
  // An address of before 20/12/2026, at served dates with the scenario, passes as it is.
  assert.equal(servedQuery(new URLSearchParams({ debut: "2479-06-21", scenario: "ssp585" })).get("debut"), "2479-06-21");
});

test("a year of the maps is the model's, with its scenario", () => {
  assert.deepEqual(publicYear(2479), { year: 2079, scenario: "ssp585" });
  assert.deepEqual(publicYear(2079), { year: 2079, scenario: null });
  assert.equal(servedYear(2079, "ssp585"), 2479);
  assert.equal(servedYear(2079, null), 2079);
  const asked = { season: "summer", year: 2479, place: "Lyon", latitude: 45.75, longitude: 4.85, day: "2479-07-14" };
  const map = new URL(mapHref(asked), "http://x");
  assert.equal(map.searchParams.get("annee"), "2079");
  assert.equal(map.searchParams.get("jour"), "2079-07-14");
  assert.equal(map.searchParams.get("scenario"), "ssp585");
  const results = new URL(resultsHref(asked), "http://x");
  assert.equal(results.searchParams.get("debut"), "2079-06-21");
  assert.equal(results.searchParams.get("scenario"), "ssp585");
});
