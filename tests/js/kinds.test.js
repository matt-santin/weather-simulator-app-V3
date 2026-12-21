/**
 * The kind mode of the home form: the words of the three kinds, the year the
 * server is asked about, and the draw.
 */

import assert from "node:assert/strict";
import { describe, it } from "node:test";

import {
  DRAWN, KINDS, anyYearOf, dayOf, draw, drawAnother, epochLabel, extraLabels, extrasOf, kindChoices, kindLabels, kindsOf, levelYears, record,
} from "../../web/static/js/kinds.js";
import { texts } from "../../web/static/js/i18n.js";

describe("kindLabels", () => {
  it("names every kind, a winter cold or mild", () => {
    for (const season of Object.keys(texts.season)) {
      const labels = kindLabels(season);
      assert.deepEqual(Object.keys(labels).sort(), [...kindsOf(season)].sort());
    }
    assert.equal(kindLabels("winter").warm, "Doux");
    assert.equal(kindLabels("summer").warm, "Chaud");
    assert.equal(kindLabels("summer").record, "Record de chaleur");
    assert.equal(kindLabels("winter").record, "Record de douceur");
    assert.equal(kindLabels("winter").coldRecord, "Record de froid");
    assert.equal(kindLabels("summer").coldRecord, "Record de fraîcheur");
  });
});

describe("kindChoices", () => {
  it("names the drawn kinds in the home list, after \"Un été plutôt…\"", () => {
    for (const season of Object.keys(texts.season)) {
      assert.deepEqual(Object.keys(kindChoices(season)).sort(), [...DRAWN].sort());
    }
    assert.equal(texts.form.kindPrompt("été"), "Un été plutôt…");
    assert.equal(kindChoices("summer").cool, "frais");
    assert.equal(kindChoices("winter").warm, "doux");
  });
});

describe("extrasOf", () => {
  it("offers the record and the extreme day on the side of the kind", () => {
    assert.deepEqual(extrasOf("summer", "warm"), ["record", "hottestDay"]);
    assert.deepEqual(extrasOf("summer", "cool"), ["coldRecord", "coldestDay"]);
    assert.deepEqual(extrasOf("winter", "warm"), ["record"]);
    assert.deepEqual(extrasOf("winter", "cool"), ["coldRecord", "coldestDay"]);
    assert.deepEqual(extrasOf("summer", "normal"), []);
  });

  it("offers, over the three kinds, every other kind of the season, each named", () => {
    for (const season of Object.keys(texts.season)) {
      const extras = DRAWN.flatMap((kind) => extrasOf(season, kind));
      const others = kindsOf(season).filter((kind) => !DRAWN.includes(kind));
      assert.deepEqual(extras.sort(), others.sort());
      for (const kind of extras) assert.ok(extraLabels(season)[kind].startsWith("Voir "));
    }
    assert.equal(extraLabels("summer").record, "Voir le record de chaleur");
    assert.equal(extraLabels("winter").coldestDay, "Voir le jour le plus froid");
  });
});

describe("epochLabel", () => {
  it("writes the name and the years", () => {
    assert.equal(epochLabel({ id: "old", first: 1970, last: 2010 }), "Climat passé (1970-2010)");
  });
  it("names a level by its global warming only, never by a year", () => {
    assert.equal(epochLabel({ id: "p3", world: 3, tracc: 2100 }), "Monde à +3 °C");
    assert.equal(epochLabel({ id: "p2", world: 2, tracc: 2050 }), "Monde à +2 °C");
    assert.equal(epochLabel({ id: "actuel", world: 1.5, tracc: null }), "Climat actuel");
  });
});

describe("levelYears", () => {
  const data = { dates: { p2: { median: 2047, early: 2037, before2100: 0.994 } } };
  it("reads when the world reaches a level under current policies", () => {
    assert.deepEqual(levelYears(data, "p2"), { median: 2047, early: 2037, before2100: 0.994 });
    assert.equal(levelYears(data, "actuel"), null);
    assert.equal(levelYears(null, "p2"), null);
  });
});

describe("anyYearOf", () => {
  it("takes the first served year of the epoch", () => {
    const years = [1994, 1995, 1996, 1997, 2027, 2028];
    assert.equal(anyYearOf({ first: 1996, last: 2025 }, years), 1996);
    assert.equal(anyYearOf({ first: 2027, last: 2056 }, years), 2027);
    assert.equal(anyYearOf({ first: 1995, last: 2028, years: [1995, 2028] }, years), 1995);
    assert.equal(anyYearOf({ first: 1996, last: 2028, years: [1999, 2028] }, years), 2028);
    assert.equal(anyYearOf({ first: 2071, last: 2100 }, years), null);
  });
});

describe("draw", () => {
  const ranked = { cool: [2001, 2005], normal: [2002], warm: [2003, 2004, 2010] };

  it("draws among the years of the kind asked for", () => {
    assert.equal(draw(ranked, "warm", () => 0), 2003);
    assert.equal(draw(ranked, "warm", () => 0.5), 2004);
    assert.equal(draw(ranked, "warm", () => 0.9999), 2010);
    assert.equal(draw(ranked, "cool", () => 0.6), 2005);
  });

  it("gives the record without drawing: the highest mean, the later year on a tie", () => {
    const epoch = { ...ranked, values: { 2001: 24.1, 2003: 29.8, 2004: 27.0, 2010: 29.8 } };
    assert.equal(record(epoch), 2010);
    assert.equal(draw(epoch, "record", () => 0), 2010);
    assert.equal(draw({ values: { 2003: 29.8, 2004: 27.0 } }, "record"), 2003);
    assert.equal(record({ values: {} }), null);
    assert.equal(draw(epoch, "coldRecord"), 2001);
    assert.equal(record({ values: { 2001: 20, 2002: 20 } }, -1), 2002);
  });

  it("answers null when there is none", () => {
    assert.equal(draw({ cool: [] }, "cool"), null);
    assert.equal(draw(undefined, "warm"), null);
  });
});

describe("the extreme days", () => {
  const ranked = {
    hottest: { year: 2087, date: "2087-07-12", value: 43.1 },
    coldest: { year: 2056, date: "2057-01-08", value: -14.2 },
  };

  it("are offered both out of winter, the coldest only in winter", () => {
    assert.deepEqual(kindsOf("summer"), [...KINDS, "hottestDay", "coldestDay"]);
    assert.deepEqual(kindsOf("winter"), [...KINDS, "coldestDay"]);
  });

  it("give their season and the day it opens on", () => {
    assert.equal(draw(ranked, "hottestDay"), 2087);
    assert.equal(dayOf(ranked, "hottestDay"), "2087-07-12");
    assert.equal(draw(ranked, "coldestDay"), 2056);
    assert.equal(dayOf(ranked, "coldestDay"), "2057-01-08");
    assert.equal(dayOf(ranked, "warm"), null);
    assert.equal(draw({}, "hottestDay"), null);
  });
});

describe("another year of the same kind", () => {
  const ranked = { warm: [2018, 2022, 2030], normal: [2015], values: { 2018: 28, 2022: 29, 2030: 28.5 } };

  it("is never the year shown", () => {
    for (const random of [() => 0, () => 0.5, () => 0.999]) {
      assert.notEqual(drawAnother(ranked, "warm", 2022, random), 2022);
    }
    assert.equal(drawAnother(ranked, "warm", 2022, () => 0), 2018);
    assert.equal(drawAnother(ranked, "warm", 2022, () => 0.999), 2030);
  });

  it("is null when the kind holds that year alone, or always gives the same", () => {
    assert.equal(drawAnother(ranked, "normal", 2015), null);
    assert.equal(drawAnother(ranked, "record", 2022), null);
    assert.equal(drawAnother(ranked, "hottestDay", 2022), null);
    assert.deepEqual(DRAWN, ["cool", "normal", "warm"]);
  });
});

describe("levelBrief", () => {
  const brief = texts.form.levelBrief;
  it("dates a level the median reaches by 2100 to 5 years, with its early year", () => {
    assert.equal(brief("p2", { median: 2047, early: 2037, before2100: 0.994 }), "Aux alentours de 2045, possiblement dès 2035.");
    assert.equal(brief("p3", { median: 2098, early: 2071, before2100: 0.529 }), "Aux alentours de 2100, possiblement dès 2070.");
  });
  it("gives the chance before 2100 when the median gets there later", () => {
    assert.equal(brief("p35", { median: 2132, early: 2092, before2100: 0.244 }),
      "Plutôt au siècle prochain, possiblement dès 2090 : une chance sur quatre avant 2100.");
    assert.equal(brief("p4", { median: 2185, early: 2114, before2100: 0.083 }),
      "Peu probable avant 2100 (moins d'une chance sur dix), possiblement dès 2115.");
  });
  it("names the present climate by its observed years", () => {
    assert.match(brief("actuel", null), /2016-2025/);
  });
});

describe("levelYear", () => {
  const year = texts.form.levelYear;
  it("writes the median year to 5 years, or after 2100, or today", () => {
    assert.equal(year("p25", { median: 2071, early: 2053, before2100: 0.836 }), "2070");
    assert.equal(year("p35", { median: 2132, early: 2092, before2100: 0.244 }), "Après 2100");
    assert.equal(year("actuel", null), "Aujourd'hui");
    assert.equal(year("p2", null), "");
  });
});

describe("levelDetail", () => {
  it("says the scenario, the model and the years unrounded", () => {
    const text = texts.form.levelDetail("p25", { median: 2071, early: 2053, before2100: 0.836 });
    assert.match(text, /scénario Medium de CMIP7, modèle FaIR/);
    assert.match(text, /en 2071 ou avant, une sur six dès 2053 ; 84 % l'atteignent avant 2100/);
  });
});

describe("the sentence of a season of a level", () => {
  const w = texts.summary;
  it("dates the level as beside the slider", () => {
    const when = w.levelWhen("p3", { median: 2098, early: 2071, before2100: 0.529 });
    assert.equal(w.levelDrawn("hiver", "Doux", "p3", when), "Un hiver doux tiré au hasard dans un monde à +3 °C, atteint aux alentours de 2100.");
    assert.equal(w.levelOnly("p2", w.levelWhen("p2", { median: 2047, early: 2037, before2100: 0.994 })), "Un monde à +2 °C, atteint aux alentours de 2045.");
  });
  it("says the next century, or unlikely before 2100, for the highest levels", () => {
    assert.equal(w.levelWhen("p35", { median: 2132, early: 2092, before2100: 0.244 }), ", plutôt atteint au siècle prochain");
    assert.equal(w.levelWhen("p4", { median: 2185, early: 2114, before2100: 0.083 }), ", peu probable avant 2100");
  });
  it("says no date before the data comes, and the observed years for today", () => {
    assert.equal(w.levelOnly("p3", w.levelWhen("p3", null)), "Un monde à +3 °C.");
    assert.equal(w.levelOnly("actuel", w.levelWhen("actuel", null)), "Le climat actuel, celui de l'Europe en 2016-2025.");
  });
});
