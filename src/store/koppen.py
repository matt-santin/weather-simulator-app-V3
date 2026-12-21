"""The two Köppen-Geiger maps of the page /climats, written once as static files.

The classes of 1991-2020 (past data) and of each warming level (the corrected
simulation), over the box of the map page (src.store.outlines.BOX), on the
0.1 deg grid of the temperatures, as the climate block of the results computes
them (src.app.api.climate, src.app.domain.koppen): monthly mean temperature of
the 0.1 deg cell, rain of the 0.25 deg cell nearest to it. The temperatures
are those of the cell, not brought to the altitude of a place. Where the
store has no 0.1 deg cell (small islands), the 0.25 deg cell holding the point
gives both, on land only (the land mask of the map store).

Written to web/static/geo/:
  - koppen_1991-2020.png, koppen_2071-2100.png: one 8-bit grey pixel per cell,
    row 0 to the north, the class as numbered in the legend of Beck et al. 2023
    (data/koppen/beck2023/legend.txt), 0 for no class (sea, outside);
  - koppen.json: the grid (north, west, step, rows, cols, the centres of the
    first row and column), the periods and their files.

    caffeinate -i ~/Projets_data/VirtualEnv/weather_simulator_v2/bin/python -m src.store.koppen

About 10 minutes, reading the point store bands of BAND rows at a time.

Warming levels (2026-12-12, trial), as a slider since 17/12/2026: the past
observed (1970-1990, 1991-2020), then one map per notch of the slider of
data/niveaux/curseur.csv (figures/niveaux/curseur.py: a world at +1.6 to
+4.0 °C, every 0.2 °C, and the European level its target). A notch is not an
average of chosen years but a regression (17/12/2026): in each cell and each
month, over the 211 years of the simulation (historical 1976-2014, SSP3-7.0
2015-2100 in data/serve/point.zarr, SSP5-8.5 2015-2100 in
data/niveaux/point585.zarr) and their European level
(data/niveaux/annees_niveau.csv), the mean temperature as a straight line of
the level, the rain as an exponential one (Poisson regression, log link: a
change in per cent, never below zero), read at the target. Averaging 20 or 30
chosen years left the classes flickering from a notch to the next where a
criterion sits on its threshold (the summer-dry rain of Brittany): the
regression takes the noise of single years out. Its checks against those
averages, a quadratic, and either scenario alone:
figures/niveaux/koppen_regression.py. The files are koppen_<label>.png
(koppen_1970-1990.png, koppen_w16.png ... koppen_w40.png).
"""

from __future__ import annotations

import csv
import json
import sys
import time
from calendar import monthrange
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import zarr
from PIL import Image

from src.app.domain import koppen
from src.config import DATA
from src.store.outlines import BOX

ROOT = Path(__file__).resolve().parents[2]
POINT = DATA / "serve" / "point.zarr"
POINT585 = DATA / "niveaux" / "point585.zarr"
MAP = DATA / "serve" / "map.zarr"
OUT = ROOT / "web" / "static" / "geo"
NOTCHES = DATA / "niveaux" / "curseur.csv"
YEARS = DATA / "niveaux" / "annees_niveau.csv"
PAST = [(1970, 1990), (1991, 2020)]
STORES = {"ssp370": POINT, "ssp585": POINT585}
# The numbers of the legend of Beck et al. 2023: they are what the PNG holds.
CODES = ["", "Af", "Am", "Aw", "BWh", "BWk", "BSh", "BSk", "Csa", "Csb", "Csc", "Cwa", "Cwb", "Cwc",
         "Cfa", "Cfb", "Cfc", "Dsa", "Dsb", "Dsc", "Dsd", "Dwa", "Dwb", "Dwc", "Dwd", "Dfa", "Dfb",
         "Dfc", "Dfd", "ET", "EF"]
NUMBER = {code: k for k, code in enumerate(CODES) if code}
BAND = 2  # rows of 0.1 deg read at once: the chunks of the point store


@dataclass(frozen=True)
class Part:
    """Years of one store: (coarse group, fine group) read over them."""
    store: Path
    coarse: str
    fine: str
    years: tuple[int, ...]


def periods() -> list[tuple[str, str, list[Part]]]:
    """(label, origin, parts) of the past observed: its months averaged over its years."""
    return [(f"{a}-{b}", "observed", [Part(POINT, "era5", "era5land", tuple(range(a, b + 1)))]) for a, b in PAST]


def notches() -> list[dict]:
    """The notches of the slider: label, world level, European target."""
    return [{"label": r["cran"], "world": float(r["monde"]), "europe": float(r["cible"])}
            for r in csv.DictReader(NOTCHES.open())]


def model_years() -> list[tuple[str, int, float]]:
    """(store name, year, European level) of every year of the simulation the regression reads."""
    out = []
    for r in csv.DictReader(YEARS.open()):
        store = STORES["ssp585"] if r["scenario"] == "ssp585" else STORES["ssp370"]
        out.append((store.name, int(r["annee"]), float(r["niveau"])))
    return out


def origin(time: zarr.Array) -> date:
    """The day of index 0 of a time axis ("days since ... 00:00:00", 1970 or 2015)."""
    units = time.attrs["units"]
    return date.fromisoformat(units[len("days since "):-len(" 00:00:00")]) + timedelta(days=int(time[0]))


def sums(array, first: date, years: tuple[int, ...], rows: slice, cols: slice) -> tuple[np.ndarray, np.ndarray]:
    """Sum and count of the values of each month over ``years`` (12, rows, cols), float64."""
    start, end = date(years[0], 1, 1), date(years[-1], 12, 31)
    n = (end - start).days + 1
    days = [start + timedelta(days=k) for k in range(n)]
    keep = np.array([d.year in years for d in days])
    month = np.array([d.month for d in days])[keep]
    k0 = (start - first).days
    raw = array[k0:k0 + n, rows, cols][keep]
    ok = raw != array.attrs["_FillValue"]
    values = np.where(ok, raw.astype("float64") * array.attrs["scale_factor"], 0.0)
    total = np.stack([values[month == m].sum(axis=0) for m in range(1, 13)])
    count = np.stack([ok[month == m].sum(axis=0) for m in range(1, 13)])
    return total, count


def monthly(parts: list[Part], name: str, fine: bool, rows: slice, cols: slice) -> np.ndarray:
    """The mean of each month over every year of the parts (12, rows, cols), NaN without a value."""
    total = count = 0
    for part in parts:
        group = zarr.open_group(part.store, mode="r")[part.fine if fine else part.coarse]
        t, c = sums(group[name], origin(group["time"]), part.years, rows, cols)
        total, count = total + t, count + c
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.where(count > 0, total / np.maximum(count, 1), np.nan)


def lengths(parts: list[Part]) -> np.ndarray:
    """The mean length of each month over the years of the parts."""
    years = [y for part in parts for y in part.years]
    return np.array([np.mean([monthrange(y, m)[1] for y in years]) for m in range(1, 13)])


def yearly(group, name: str, rows: slice, cols: slice, years: list[int]) -> np.ndarray:
    """The mean of each month of each year (len(years), 12, rows, cols), float64, NaN without a value."""
    array = group[name]
    first = origin(group["time"])
    raw = array[:, rows, cols]
    ok = raw != array.attrs["_FillValue"]
    values = np.where(ok, raw.astype("float32") * array.attrs["scale_factor"], 0.0)
    out = np.full((len(years), 12) + raw.shape[1:], np.nan)
    for i, year in enumerate(years):
        for m in range(12):
            k0 = (date(year, m + 1, 1) - first).days
            k1 = k0 + monthrange(year, m + 1)[1]
            count = ok[k0:k1].sum(0)
            with np.errstate(invalid="ignore", divide="ignore"):
                out[i, m] = np.where(count > 0, values[k0:k1].sum(0, dtype="float64") / np.maximum(count, 1), np.nan)
    return out


def poisson(D: np.ndarray, Y: np.ndarray, iterations: int = 12) -> np.ndarray:
    """Poisson regression with a log link, column by column: Y (n, M) >= 0 on the design D (n, p), its
    coefficients (p, M); NaN where a column is all zero (never any rain: read as zero)."""
    mean = Y.mean(0)
    beta = np.zeros((D.shape[1], Y.shape[1]))
    beta[0] = np.log(np.maximum(mean, 1e-6))
    for _ in range(iterations):
        eta = D @ beta
        mu = np.exp(np.clip(eta, -30, 30))
        z = eta + (Y - mu) / mu
        A = np.einsum("np,nm,nq->mpq", D, mu, D)
        b = np.einsum("np,nm->mp", D, mu * z)
        beta = np.linalg.solve(A + 1e-9 * np.eye(D.shape[1]), b[..., None])[..., 0].T
    beta[:, mean <= 0] = np.nan
    return beta


def regressed(T: np.ndarray, P: np.ndarray | None, level: np.ndarray, targets: list[float]):
    """Temperature (straight line) and rain (exponential) of each month read at each target level, from the
    yearly values T and P (n, 12, ...): two arrays (len(targets), 12, ...), NaN where a year lacks a value."""
    n, shape = T.shape[0], T.shape[1:]
    T = T.reshape(n, -1)
    D = np.vstack([np.ones(n), level]).T
    at = np.vstack([np.ones(len(targets)), targets]).T
    hole = np.isnan(T).any(0)
    t = at @ np.linalg.lstsq(D, np.where(np.isnan(T), 0.0, T), rcond=None)[0]
    t[:, hole] = np.nan
    if P is None:
        return t.reshape((len(targets),) + shape), None
    P = P.reshape(n, -1)
    hole |= np.isnan(P).any(0)
    beta = poisson(D, np.where(np.isnan(P), 0.0, P))
    p = np.where(np.isnan(beta[0]), 0.0, np.exp(at @ np.nan_to_num(beta, nan=-50.0)))
    p[:, hole] = np.nan
    return t.reshape((len(targets),) + shape), p.reshape((len(targets),) + shape)


def classes(T: np.ndarray, P: np.ndarray) -> np.ndarray:
    """The legend numbers of (12, ...) temperatures and rains, 0 where a month is missing."""
    shape = T.shape[1:]
    code = koppen.classify(T.reshape(12, -1), P.reshape(12, -1))
    return np.array([NUMBER.get(str(c), 0) for c in code], dtype=np.uint8).reshape(shape)


def build() -> None:
    point = zarr.open_group(POINT, mode="r")
    lat, lon = point["latitude"][:], point["longitude"][:]
    lat10, lon10 = point["latitude010"][:], point["longitude010"][:]
    fine = point["domain010"][:].astype(bool)
    land = zarr.open_group(MAP, mode="r")["land"][:].astype(bool)
    step = 0.1
    r0 = int(np.argmin(np.abs(lat10 - BOX["north"])))
    r1 = int(np.argmin(np.abs(lat10 - BOX["south"]))) + 1
    c0 = int(np.argmin(np.abs(lon10 - BOX["west"])))
    c1 = int(np.argmin(np.abs(lon10 - BOX["east"]))) + 1
    rows, cols = r1 - r0, c1 - c0
    # The 0.25 deg cell nearest to each 0.1 deg cell: its rain, and its class where there is no fine cell.
    ci = np.clip(np.rint((lat[0] - lat10[r0:r1]) / 0.25).astype(int), 0, lat.size - 1)
    cj = np.clip(np.rint((lon10[c0:c1] - lon[0]) / 0.25).astype(int), 0, lon.size - 1)
    meta = {
        "north": float(lat10[r0]), "west": float(lon10[c0]), "step": step, "rows": rows, "cols": cols,
        "source": "src/store/koppen.py", "built": time.strftime("%Y-%m-%d %H:%M"),
        "codes": CODES, "periods": [],
    }
    OUT.mkdir(parents=True, exist_ok=True)
    for label, kind, parts in periods():
        t0 = time.time()
        # The coarse grid whole: rain everywhere, and the classes of the cells without a fine one.
        cr = slice(int(ci.min()), int(ci.max()) + 1)
        cc = slice(int(cj.min()), int(cj.max()) + 1)
        rain = monthly(parts, "pr", False, cr, cc) * lengths(parts)[:, None, None]
        coarse_class = classes(monthly(parts, "tas", False, cr, cc), rain)
        out = np.zeros((rows, cols), np.uint8)
        for r in range(r0 - r0 % BAND, r1, BAND):
            band = slice(max(r, r0), min(r + BAND, r1))
            if not fine[band, c0:c1].any():
                continue
            T = monthly(parts, "tas", True, band, slice(c0, c1))
            P = rain[:, ci[band.start - r0:band.stop - r0, None] - cr.start, cj[None, :] - cc.start]
            out[band.start - r0:band.stop - r0] = classes(T, P)
            if (r - r0) % 40 == 0:
                print(f"  {label} : lignes {band.stop - r0}/{rows}, {time.time() - t0:.0f} s", flush=True)
        out[~fine[r0:r1, c0:c1]] = 0
        # No fine cell: the coarse class, on land.
        holes = ~fine[r0:r1, c0:c1] & land[ci[:, None], cj[None, :]]
        out[holes] = coarse_class[ci[:, None] - cr.start, cj[None, :] - cc.start][holes]
        name = f"koppen_{label}.png"
        Image.fromarray(out, mode="L").save(OUT / name, optimize=True)
        meta["periods"].append({"label": label, "file": name, "origin": kind,
                                "years": {p.store.name: list(p.years) for p in parts}})
        print(f"{label} : {OUT / name}, {(OUT / name).stat().st_size // 1024} ko, {time.time() - t0:.0f} s", flush=True)
    slider(meta, rows, cols, r0, r1, c0, c1, ci, cj, fine, land)
    (OUT / "koppen.json").write_text(json.dumps(meta, ensure_ascii=False))
    print("écrit", OUT / "koppen.json")


def slider(meta, rows, cols, r0, r1, c0, c1, ci, cj, fine, land) -> None:
    """The notches of the slider, by regression on the European level of the 211 years of the simulation."""
    t0 = time.time()
    marks = notches()
    targets = [m["europe"] for m in marks]
    table = model_years()
    stores = {store.name: store for store in STORES.values()}
    order = [name for name in dict.fromkeys(name for name, _, _ in table)]
    years = {name: [y for s, y, _ in table if s == name] for name in order}
    level = np.array([lv for name in order for s, y, lv in table if s == name])
    days = np.array([[monthrange(y, m)[1] for m in range(1, 13)] for name in order for y in years[name]], float)

    def read(group, name, rows_, cols_):
        return np.concatenate([yearly(zarr.open_group(stores[s], mode="r")[group], name, rows_, cols_, years[s])
                               for s in order])

    # The 0.25 deg grid: the rain everywhere, the temperature of the cells without a fine one.
    cr = slice(int(ci.min()), int(ci.max()) + 1)
    cc = slice(int(cj.min()), int(cj.max()) + 1)
    k = len(marks)
    rain = np.full((k, 12, cr.stop - cr.start, cc.stop - cc.start), np.nan)
    warm = np.full_like(rain, np.nan)
    for r in range(cr.start, cr.stop, BAND):
        band = slice(r, min(r + BAND, cr.stop))
        t, p = regressed(read("cordex", "tas", band, cc),
                         read("cordex", "pr", band, cc) * days[:, :, None, None], level, targets)
        warm[:, :, band.start - cr.start:band.stop - cr.start] = t
        rain[:, :, band.start - cr.start:band.stop - cr.start] = p
    print(f"  pluie (0,25°) : {time.time() - t0:.0f} s", flush=True)

    out = np.zeros((k, rows, cols), np.uint8)
    for r in range(r0 - r0 % BAND, r1, BAND):
        band = slice(max(r, r0), min(r + BAND, r1))
        if not fine[band, c0:c1].any():
            continue
        t, _ = regressed(read("cordex010", "tas", band, slice(c0, c1)), None, level, targets)
        ii = ci[band.start - r0:band.stop - r0, None] - cr.start
        jj = cj[None, :] - cc.start
        for n in range(k):
            P = rain[n][:, ii, jj]
            got = classes(np.nan_to_num(t[n]), np.nan_to_num(P))
            got[np.isnan(t[n]).any(0) | np.isnan(P).any(0)] = 0
            out[n, band.start - r0:band.stop - r0] = got
        if (r - r0) % 40 == 0:
            print(f"  curseur : lignes {band.stop - r0}/{rows}, {time.time() - t0:.0f} s", flush=True)
    outside = ~fine[r0:r1, c0:c1]
    holes = outside & land[ci[:, None], cj[None, :]]
    for n, mark in enumerate(marks):
        coarse = classes(np.nan_to_num(warm[n]), np.nan_to_num(rain[n]))
        coarse[np.isnan(warm[n]).any(0) | np.isnan(rain[n]).any(0)] = 0
        out[n][outside] = 0
        out[n][holes] = coarse[ci[:, None] - cr.start, cj[None, :] - cc.start][holes]
        name = f"koppen_{mark['label']}.png"
        Image.fromarray(out[n], mode="L").save(OUT / name, optimize=True)
        meta["periods"].append({"label": mark["label"], "file": name, "origin": "simulated",
                                "world": mark["world"], "europe": mark["europe"], "method": "regression",
                                "years": {s: years[s] for s in order}})
    print(f"curseur : {k} cartes, {time.time() - t0:.0f} s", flush=True)


if __name__ == "__main__":
    sys.exit(build())
