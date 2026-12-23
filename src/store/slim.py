"""Slimmed copies of the serving stores, for the server (docs/deploiement.md).

    python -m src.store.slim            # everything, into data/serve_v3
    python -m src.store.slim point/era5/tas map585/cordex/clt   # some arrays

Four stores are copied, the originals left untouched:

    data/serve/point.zarr         -> data/serve_v3/point.zarr
    data/serve/map.zarr           -> data/serve_v3/map.zarr
    data/niveaux/point585.zarr    -> data/serve_v3/point585.zarr
    data/niveaux/map585.zarr      -> data/serve_v3/map585.zarr

with places.tsv and geocode.sqlite. What changes (validated 22/12/2026):

- coarser steps (STEPS): 0.1 deg C for the daily extremes, 1 % of cloud cover and humidity, 0.1 m/s,
  rain (0.1 mm), radiation (0.1 W m-2), pressure (0.1 hPa) and soil water as
  they were (radiation at 1 W m-2 upset the soil water near the polar circle, in
  December and January, where the sun hardly rises). The
  mean temperature stays at 0.01 deg C (23/12/2026): at 0.1, a day at 0.46 deg C
  turned its snow into rain, and the soil water of a place could be off by 80
  points for a few days;
- the simulated series of the point stores start later (FIRST): 1990 under
  SSP3-7.0 (the snow baseline 1991-2020 needs August 1990), 2026 under SSP5-8.5;
- zstd, with the filter and shuffle that suit each variable (coding, measured on
  samples): level 7 for the series, 9 for the maps;
- the sea-level pressure of the point stores is left out: the server never
  reads it (the isobars come from the map stores).

Same groups, names, chunks and attributes, so that the site reads them with the
same code. Every block is read back once written: same gaps, and no value
further than half a step from the original. The attribute `built` is written
last: an array that has it is skipped by the next run, one that lacks it is
redone. WSA_SLIM writes elsewhere than data/serve_v3.
"""

from __future__ import annotations

import logging
import os
import shutil
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import zarr
from numcodecs import blosc
from zarr.codecs import BloscCodec
from zarr.codecs.numcodecs import Delta

from src.config import DATA

OUT = Path(os.environ.get("WSA_SLIM", DATA / "serve_v3"))
STORES = {
    "point": DATA / "serve" / "point.zarr",
    "map": DATA / "serve" / "map.zarr",
    "point585": DATA / "niveaux" / "point585.zarr",
    "map585": DATA / "niveaux" / "map585.zarr",
}
FILES = (DATA / "serve" / "places.tsv", DATA / "serve" / "geocode.sqlite")
STEPS = {"tasmax": 0.1, "tasmin": 0.1, "clt": 1.0, "hurs": 1.0, "sfcWind": 0.1}
FIRST = {"point": date(1990, 1, 1), "point585": date(2026, 1, 1)}  # simulated groups only
WORKERS = 8
RAW = ("pr", "clt", "hurs", "sfcWind")  # series smaller without the delta filter


def coding(store: str, name: str, dtype) -> tuple[list, list]:
    """Filters and compressors of an array."""
    maps = store.startswith("map")
    if maps:
        shuffle = {"psl": "noshuffle", "soil": "shuffle", "soil_anomaly": "shuffle"}.get(name, "bitshuffle")
    else:
        shuffle = "bitshuffle" if name in ("tasmax", "tasmin") else "shuffle"
    filters = [] if not maps and name in RAW else [Delta(dtype=np.dtype(dtype).name)]
    return filters, [BloscCodec(cname="zstd", clevel=9 if maps else 7, shuffle=shuffle)]


def single_thread() -> None:
    """One core per worker: the pool does the sharing."""
    blosc.use_threads = False

log = logging.getLogger("slim")


def origin(units: str) -> date:
    if not (units.startswith("days since ") and units.endswith(" 00:00:00")):
        raise ValueError(f"axe des temps : unite {units}")
    return date.fromisoformat(units[len("days since "):-len(" 00:00:00")])


def skipped_days(store: str, group: zarr.Group, name: str) -> int:
    """How many days are cut at the start of a group."""
    if store not in FIRST or not name.startswith("cordex"):
        return 0
    first = origin(group["time"].attrs["units"]) + timedelta(days=int(group["time"][0]))
    return max((FIRST[store] - first).days, 0)


def copy_small(src: zarr.Array, dst: zarr.Group, name: str, k0: int = 0) -> None:
    """Coordinates and masks, whole, as they are."""
    arr = dst.create_array(name, data=src[k0:], overwrite=True, fill_value=src.fill_value,
                           dimension_names=src.metadata.dimension_names)
    arr.attrs.update(dict(src.attrs))


def block(store: str, path: str, k0: int, region: tuple[tuple[int, int], ...]) -> float:
    """Copies one block, reads it back, and returns the largest gap to the original."""
    src = zarr.open_array(STORES[store] / path, mode="r")
    dst = zarr.open_array(OUT / f"{store}.zarr" / path, mode="r+")
    at = tuple(slice(a, b) for a, b in region)
    raw = src[(slice(at[0].start + k0, at[0].stop + k0), *at[1:])]
    fill = src.attrs["_FillValue"]
    old, new = src.attrs["scale_factor"], dst.attrs["scale_factor"]
    gap = raw == fill
    if old == new:
        out = raw
    else:
        out = np.rint(raw * (old / new)).astype(raw.dtype)
        out[gap] = fill
    dst[at] = out
    back = dst[at]
    if not np.array_equal(back == fill, gap):
        raise ValueError(f"{store}/{path} {region} : valeurs manquantes differentes")
    worst = float(np.abs(back * float(new) - raw * float(old))[~gap].max(initial=0.0))
    if worst > (new / 2 if new != old else 0) + 1e-6:
        raise ValueError(f"{store}/{path} {region} : ecart {worst}")
    return worst


def blocks(arr: zarr.Array, k: int) -> list[tuple[tuple[int, int], ...]]:
    """Regions made of whole stored files (shards, or chunks without shards), so
    that two workers never write the same one."""
    size = list(arr.shards or arr.chunks)
    if not arr.shards:
        size[0] *= k
    cuts = [[(a, min(a + s, n)) for a in range(0, n, s)] for n, s in zip(arr.shape, size)]
    return [(t, y, x) for t in cuts[0] for y in cuts[1] for x in cuts[2]]


def slim(pool: ProcessPoolExecutor, store: str, source: str, name: str, k0: int) -> None:
    t0 = time.time()
    path = f"{source}/{name}"
    src = zarr.open_array(STORES[store] / path, mode="r")
    if "built" not in src.attrs:
        raise ValueError(f"{store}/{path} : original incomplet")
    target = OUT / f"{store}.zarr"
    if (target / path / "zarr.json").exists() and "built" in zarr.open_array(target / path, mode="r").attrs:
        log.info("%s/%s : deja fait", store, path)
        return
    shutil.rmtree(target / path, ignore_errors=True)
    n = src.shape[0] - k0
    whole = src.chunks[0] == src.shape[0]
    attrs = dict(src.attrs)
    built = attrs.pop("built")
    step = STEPS.get(name, attrs["scale_factor"])
    filters, compressors = coding(store, name, src.dtype)
    dst = zarr.open_group(target, mode="a").require_group(source).create_array(
        name, shape=(n, *src.shape[1:]), dtype=src.dtype,
        chunks=(n if whole else src.chunks[0], *src.chunks[1:]),
        shards=None if src.shards is None else (n, *src.shards[1:]),
        fill_value=attrs["_FillValue"], filters=filters or None, compressors=compressors,
        dimension_names=src.metadata.dimension_names)
    dst.attrs.update(attrs | {"scale_factor": step, "original_built": built,
                              "original_step": attrs["scale_factor"]})
    todo = blocks(dst, 20)
    jobs = [pool.submit(block, store, path, k0, region) for region in todo]
    try:
        worst = max(j.result() for j in jobs)
    except BaseException:
        for j in jobs:
            j.cancel()
        raise
    dst.attrs["built"] = time.strftime("%Y-%m-%d %H:%M")
    old, new = (sum(p.stat().st_size for p in (root / path).rglob("*") if p.is_file()) / 1e9
                for root in (STORES[store], target))
    log.info("%s/%s : %d jours, pas %g, ecart maximal %.3f, %.2f Go au lieu de %.2f, %.0f s",
             store, path, n, step, worst, new, old, time.time() - t0)


def main(argv: list[str]) -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    log.setLevel(logging.INFO)
    for handler in (logging.StreamHandler(), logging.FileHandler(OUT / "slim.log")):
        handler.setFormatter(logging.Formatter("%(asctime)s %(message)s", "%Y-%m-%d %H:%M:%S"))
        log.addHandler(handler)
    if not argv:
        for f in FILES:
            shutil.copy2(f, OUT / f.name)
    done = set()
    with ProcessPoolExecutor(WORKERS, initializer=single_thread) as pool:
        for store, where in STORES.items():
            root = zarr.open_group(where, mode="r")
            target = zarr.open_group(OUT / f"{store}.zarr", mode="a", zarr_format=3)
            for key, arr in root.arrays():
                copy_small(arr, target, key)
            for source, group in root.groups():
                k0 = skipped_days(store, group, source)
                out = target.require_group(source)
                for name, arr in group.arrays():
                    path = f"{store}/{source}/{name}"
                    if arr.ndim == 1:
                        copy_small(arr, out, name, k0 if name == "time" else 0)
                    elif store.startswith("point") and name == "psl":
                        continue
                    elif not argv or path in argv:
                        slim(pool, store, source, name, k0)
                        done.add(path)
    if missing := set(argv) - done:
        log.error("inconnus : %s", ", ".join(sorted(missing)))
        return 1
    log.info("termine : %d tableaux", len(done))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
