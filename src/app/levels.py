"""The climates of the future offered to the visitor: decades, then the world after.

Since 21/12/2026 (docs/plan_decennies.md) the visitor picks a decade, the 2030s
to the 2090s, not a warming level. A season of a decade is drawn among the
served years of the run, each with a weight that holds both the uncertain
response of the climate and the variability from one year to the next: the
global warming of the decade under the policies in force in 2025
(ScenarioMIP-CMIP7 Medium, FaIR), matched to the global equivalent of each
served year. A year can be in several decades. The last climate, "p4", the
world after: the years of the +4 °C level, equal weights, where the Medium
scenario carried past 2100 levels off. The table is written by
figures/niveaux/decennies.py (decennies.csv, next to this file); the served
years themselves by figures/niveaux/groupes.py (niveaux.csv). The years of
SSP5-8.5 are served SHIFT years later (src.app.store): 2085 of SSP5-8.5 is the
year 2485 of the site. They are kept only where its store is served; the
weights of a climate are then summed to one again.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path

from src.app.store import PERIODS, SHIFT

TABLE = Path(__file__).with_name("decennies.csv")
# Scenario of the table to the shift of the years that serve it.
SCENARIOS = {"ssp370": 0, **({"ssp585": SHIFT} if any(p.source == "cordex585" for p in PERIODS) else {})}


@dataclass(frozen=True)
class Level:
    id: str  # "d2030" ... "d2090", "p4"
    world: float  # median global warming, degrees above 1850-1900 (mid-decade; 2300 for p4)
    low: float  # 17th percentile
    high: float  # 83rd percentile
    years: tuple[int, ...]  # years of the site: SSP5-8.5 ones shifted by SHIFT
    weights: dict[int, float]  # year of the site to its weight, summing to one
    levels: dict[int, str]  # year of the site to the warming level it belongs to (niveaux.csv)
    shown: tuple[int, ...] = ()  # the years the list of the map page offers (decennies.py, vitrine)
    tracc: int | None = None  # kept for the contract; no climate has one since 21/12/2026

    @property
    def decade(self) -> int | None:
        return int(self.id[1:]) if self.id.startswith("d") else None


def read(table: Path = TABLE) -> tuple[Level, ...]:
    rows: dict[str, list[dict]] = {}
    with table.open(newline="") as f:
        for row in csv.DictReader(f):
            if row["scenario"] in SCENARIOS:
                rows.setdefault(row["id"], []).append(row)
    out = []
    for key, group in rows.items():
        site = {int(r["annee"]) + SCENARIOS[r["scenario"]]: r for r in group}
        total = sum(float(r["poids"]) for r in site.values())
        first = group[0]
        out.append(Level(
            id=key,
            world=float(first["monde"]),
            low=float(first["bas"]),
            high=float(first["haut"]),
            years=tuple(sorted(site)),
            weights={y: float(r["poids"]) / total for y, r in sorted(site.items())},
            levels={y: r["niveau"] for y, r in sorted(site.items())},
            shown=tuple(y for y, r in sorted(site.items()) if r.get("vitrine") == "1"),
        ))
    return tuple(sorted(out, key=lambda level: level.decade or 10_000))


LEVELS = read()
