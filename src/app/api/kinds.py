"""Cool, normal and warm seasons of an epoch, at a place.

The form of the home page lets the visitor ask for "a warm summer of the
future climate" rather than for a year. The years of each epoch (EPOCHS) are
ranked by the mean of the daily maximum temperature (tasmax) over the dates of
the season, at the place: the coolest SHARE are "cool", the warmest SHARE are
"warm", the rest "normal". The browser then draws one year at random in the
category asked for.

The epochs (12/12/2026): the old climate (1970-2010, past data), then the
warming levels (src/app/levels.py): each level is a list of years of the
simulation whose European climate sits at that level, whatever their date.
Within a level the trend no longer weighs in the ranking. Each epoch also gives
the shift of its mean tasmax over the dates, at the place, from the same dates
of 1976-2005 (past data): what the level means here. A year whose dates fall
outside one served period (a winter running into 2026 or 2101) is left out.
Epochs, share and criterion are choices of this project.

Each epoch also names its two extreme days over the same dates (7/11/2026): the
hottest day (highest tasmax) and the coldest night (lowest tasmin), with their
date, for "the hottest day" and "the coldest day" of the form. The later one on
a tie.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

import numpy as np

from src.app.api.contract import Kinds, KindsEpoch, Peak
from src.app.api.years import season, whole
from src.app.domain.records import Origin
from src.app.levels import LEVELS
from src.app.store import Cell, Store, simulated

NAME = "tasmax"
COLD = "tasmin"  # the coldest night
SHARE = 0.2  # coolest and warmest share of the years of an epoch


REFERENCE = (1976, 2005)  # the shift of each epoch is measured from these years


@dataclass(frozen=True)
class Epoch:
    id: str
    years: tuple[int, ...]
    world: float | None = None  # global warming of a level, degrees above 1850-1900
    tracc: int | None = None  # the year the TRACC reaches it, if any

    @property
    def first(self) -> int:
        return self.years[0]

    @property
    def last(self) -> int:
        return self.years[-1]


EPOCHS = (
    Epoch("old", tuple(range(1970, 2011))),
    *(Epoch(lv.id, lv.years, lv.world, lv.tracc) for lv in LEVELS),
)
DEFAULT = "p2"


def split(values: dict[int, float]) -> tuple[list[int], list[int], list[int]]:
    """The years ranked by value: (cool, normal, warm), each in calendar order.

    round(SHARE * n) years at each end, one at least: 8 of 41, 10 of 50.
    """
    ranked = sorted(values, key=lambda year: (values[year], year))
    k = max(1, round(SHARE * len(ranked)))
    if 2 * k >= len(ranked):
        return [], sorted(ranked), []
    return sorted(ranked[:k]), sorted(ranked[k:-k]), sorted(ranked[-k:])


def run(store: Store, cell: Cell, start: date, end: date) -> Kinds:
    series = whole(store, cell, (NAME, COLD))

    def chunks(year: int):
        """The source, the first day and both series of the season of `year`."""
        first, _, source, values = season(series, start, end, year)
        return None if source is None else (source, first, values)

    def measure(year: int) -> tuple[str, float] | None:
        found = chunks(year)
        if found is None or not np.isfinite(found[2][NAME]).any():
            return None
        return found[0], float(np.nanmean(found[2][NAME]))

    def peak(years, name: str, sign: int) -> Peak | None:
        """The day of the highest (sign 1) or lowest (sign -1) value of `name`."""
        best = None
        for year in years:
            found = chunks(year)
            if found is None:
                continue
            _, first, values = found
            v = sign * values[name]
            if not np.isfinite(v).any():
                continue
            k = int(np.nanargmax(v))
            if best is None or v[k] >= best[0]:
                best = (float(v[k]), year, first + timedelta(days=k))
        if best is None:
            return None
        return Peak(year=best[1], date=best[2], value=round(sign * best[0], 1))

    base = [m[1] for m in (measure(y) for y in range(REFERENCE[0], REFERENCE[1] + 1)) if m is not None]
    base_mean = float(np.mean(base)) if base else None

    epochs = []
    for epoch in EPOCHS:
        measured = {y: measure(y) for y in epoch.years}
        measured = {y: m for y, m in measured.items() if m is not None}
        values = {y: v for y, (_, v) in measured.items()}
        cool, normal, warm = split(values)
        sources = {s for s, _ in measured.values()}
        epochs.append(KindsEpoch(
            id=epoch.id,
            first=epoch.first,
            last=epoch.last,
            years=list(epoch.years),
            world=epoch.world,
            tracc=epoch.tracc,
            shift=None if base_mean is None or not values else round(float(np.mean(list(values.values()))) - base_mean, 1),
            # Two scenarios in one level are still all simulated; ERA5 with CORDEX is mixed.
            origin=Origin.SIMULATED if sources and all(simulated(x) for x in sources) else
            Origin.OBSERVED if sources and not any(simulated(x) for x in sources) else None,
            cool=cool,
            normal=normal,
            warm=warm,
            values={y: round(v, 1) for y, v in sorted(values.items())},
            hottest=peak(sorted(values), NAME, 1),
            coldest=peak(sorted(values), COLD, -1),
        ))
    return Kinds(epochs=epochs)
