"""Ce que fait la correction du modèle, à Paris, pour la documentation (22/12/2026).

    ~/Projets_data/VirtualEnv/weather_simulator_v2/bin/python figures/niveaux/doc_correction.py

Écrit web/static/img/doc_correction.webp : températures minimales puis maximales de juillet à la maille 0,1°
de Paris, en violons (les minimales : biais brut de +1,7 K ; les maximales : brut presque juste).
- 1970-2014, période de calibration : données passées (E-OBS, groupe era5land du stockage), modèle brut
  (LaCie, cordex/eur12_mpi_010, remappé à 0,1° sans correction) et modèle corrigé (groupe cordex010) ;
- 2071-2100, SSP3-7.0 : brut et corrigé.
Affiche les chiffres cités dans la page (moyenne, centiles 5 et 95, réchauffement de chaque série).
Demande le disque LaCie.
"""
import io
import warnings
from pathlib import Path as P

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import xarray as xr
from PIL import Image

from src.config import ARCHIVE

warnings.filterwarnings("ignore")
ROOT = P(__file__).resolve().parents[2]
Z = ROOT / "data" / "serve" / "point.zarr"
BRUT = ARCHIVE / "cordex" / "eur12_mpi_010"
IMG = ROOT / "web" / "static" / "img"
LAT, LON = 48.86, 2.35  # Paris
MOIS = 7
PASSE, FUTUR = (1970, 2014), (2071, 2100)
ENCRE, GRIS = "#222222", "#8a8a8a"
COULEURS = {"ref": "#52514e", "brut": "#d08a3c", "corr": "#2a6fb0"}


def webp(fig, nom):
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=150)
    plt.close(fig)
    Image.open(buf).save(IMG / nom, "WEBP", quality=88)
    print("Écrit", IMG / nom)


def juillet(s: pd.Series, p) -> np.ndarray:
    s = s[(s.index.month == MOIS) & (s.index.year >= p[0]) & (s.index.year <= p[1])]
    return s.dropna().values


def stockage(groupe, var):
    ds = xr.open_zarr(Z, group=groupe, consolidated=False)
    cell = ds[var].sel(latitude=LAT, longitude=LON, method="nearest")
    return cell.load().to_series(), (float(cell.latitude), float(cell.longitude))


def brut(var, ans, at):
    parts = []
    for y in ans:
        f = next(BRUT.glob(f"{var}_*_day_{y}0101-{y}1231.nc"))
        da = xr.open_dataset(f)[var].sel(latitude=at[0], longitude=at[1], method="nearest")
        assert abs(float(da.latitude) - at[0]) < 1e-3 and abs(float(da.longitude) - at[1]) < 1e-3
        da = da.sel(time=da.time.dt.month == MOIS)
        parts.append(pd.Series(da.values - 273.15, index=pd.DatetimeIndex(da.time.values)))
    return pd.concat(parts)


def violon(ax, x, v, couleur):
    parts = ax.violinplot([v], positions=[x], widths=0.8, showextrema=False)
    for b in parts["bodies"]:
        b.set_facecolor(couleur)
        b.set_edgecolor(couleur)
        b.set_alpha(0.35)
    p5, p50, p95 = np.percentile(v, [5, 50, 95])
    ax.vlines(x, p5, p95, color=couleur, lw=2)
    ax.plot(x, p50, "o", ms=7, color="white", mec=couleur, mew=2, zorder=3)
    return p50


def series(var):
    corr, at = stockage("cordex010", var)
    ref, at2 = stockage("era5land", var)
    assert at == at2, (at, at2)
    b = brut(var, list(range(PASSE[0], PASSE[1] + 1)) + list(range(FUTUR[0], FUTUR[1] + 1)), at)
    s = {
        ("passe", "ref"): juillet(ref, PASSE),
        ("passe", "brut"): juillet(b, PASSE),
        ("passe", "corr"): juillet(corr, PASSE),
        ("futur", "brut"): juillet(b, FUTUR),
        ("futur", "corr"): juillet(corr, FUTUR),
    }
    print(var, "maille", at)
    for k, v in s.items():
        print(" ", k, len(v), "moyenne %.1f, P5 %.1f, P50 %.1f, P95 %.1f, max %.1f"
              % (v.mean(), *np.percentile(v, [5, 50, 95]), v.max()))
    for q in ("brut", "corr"):
        print("  Réchauffement", q, "moyenne %+.1f K, P95 %+.1f K" % (
            s["futur", q].mean() - s["passe", q].mean(),
            np.percentile(s["futur", q], 95) - np.percentile(s["passe", q], 95)))
    return s


def panneau(ax, s, titre):
    pos = {("passe", "ref"): 0, ("passe", "brut"): 1, ("passe", "corr"): 2,
           ("futur", "brut"): 3.5, ("futur", "corr"): 4.5}
    noms = {"ref": "Passé\n(E-OBS)", "brut": "Brut", "corr": "Corrigé"}
    med = {k: violon(ax, pos[k], v, COULEURS[k[1]]) for k, v in s.items()}
    ax.set_xticks(list(pos.values()), [noms[k[1]] for k in pos], fontsize=9, color=ENCRE)
    lo, hi = ax.get_ylim()
    for (p0, p1), t in (((-0.5, 2.5), f"{PASSE[0]}-{PASSE[1]}"), ((3.0, 5.0), f"{FUTUR[0]}-{FUTUR[1]}")):
        ax.text((p0 + p1) / 2, hi + 0.3, t, ha="center", va="bottom", fontsize=9.5, color=ENCRE)
    ax.axvline(2.75, color="#cccccc", lw=1)
    ax.set_ylim(lo, hi + 2)
    ax.set_xlim(-0.6, 5.1)
    ax.set_title(titre, fontsize=10.5, color=ENCRE, loc="left", pad=8)
    ax.tick_params(axis="y", labelsize=8.5, colors=ENCRE)
    ax.grid(axis="y", color="#e6e6e6", lw=0.8)
    ax.set_axisbelow(True)
    for c in ("top", "right"):
        ax.spines[c].set_visible(False)
    for c in ("left", "bottom"):
        ax.spines[c].set_color("#bbbbbb")
    for e in ("passe", "futur"):
        ax.annotate("", xy=(pos[e, "corr"] - 0.1, med[e, "corr"]), xytext=(pos[e, "brut"] + 0.1, med[e, "brut"]),
                    arrowprops=dict(arrowstyle="->", color=GRIS, lw=1))


def main():
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(10.5, 5.2))
    panneau(a1, series("tasmin"), "Températures minimales de juillet")
    panneau(a2, series("tasmax"), "Températures maximales de juillet")
    a1.set_ylabel("°C", fontsize=9.5, color=ENCRE)
    fig.text(0.06, 0.025, "Paris, maille de 0,1°. Point : médiane ; trait : 90 % des journées (centiles 5 à 95) ; "
             "flèche : effet de la correction. Futur : scénario d'émissions élevées.", fontsize=8, color=GRIS)
    fig.subplots_adjust(left=0.06, right=0.98, top=0.88, bottom=0.15, wspace=0.18)
    webp(fig, "doc_correction.webp")


if __name__ == "__main__":
    main()
