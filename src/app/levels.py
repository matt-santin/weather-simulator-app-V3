"""Warming levels: the years of the simulation that make each one.

A level is a state of the European climate, not a date: the years of the run
whose European level (annual mean temperature over NEU, WCE, EEU and MED,
smoothed over 21 years) falls within 0.35 K of a target, each year going to
the nearest target. The targets (20/12/2026, the notches of the home slider):
the level observed in 2016-2025 ("actuel", close to a world at +1.5 °C), then
the European warming of CMIP6 models when the world reaches +2, +2.5, +3, +3.5
and +4 °C (IPCC AR6 Atlas, median): "p2", "p25", "p3", "p35", "p4". The table
is written by figures/niveaux/groupes.py (niveaux.csv, next to this file). The years of
SSP5-8.5 are served SHIFT years later (src.app.store): 2085 of SSP5-8.5 is the
year 2485 of the site. They are kept only where its store is served.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path

from src.app.store import PERIODS, SHIFT

TABLE = Path(__file__).with_name("niveaux.csv")
# Scenario of the table to the shift of the years that serve it.
SCENARIOS = {"ssp370": 0, **({"ssp585": SHIFT} if any(p.source == "cordex585" for p in PERIODS) else {})}


@dataclass(frozen=True)
class Level:
    id: str
    world: float  # global warming, degrees above 1850-1900
    tracc: int | None  # the year of the French reference trajectory (TRACC), if any
    target: float  # European warming, K above 1976-2005
    years: tuple[int, ...]  # years of the site: SSP5-8.5 ones shifted by SHIFT


def read(table: Path = TABLE) -> tuple[Level, ...]:
    rows: dict[str, list[dict]] = {}
    with table.open(newline="") as f:
        for row in csv.DictReader(f):
            if row["scenario"] in SCENARIOS:
                rows.setdefault(row["id"], []).append(row)
    out = []
    for key, group in rows.items():
        first = min(group, key=lambda r: float(r["cible"]))
        out.append(Level(
            id=key,
            world=float(first["monde"]),
            tracc=int(first["tracc"]) if first["tracc"] else None,
            target=float(first["cible"]),
            years=tuple(sorted({int(r["annee"]) + SCENARIOS[r["scenario"]] for r in group})),
        ))
    return tuple(sorted(out, key=lambda level: level.target))


LEVELS = read()
