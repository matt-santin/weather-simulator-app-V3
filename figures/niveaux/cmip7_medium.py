"""Réchauffement mondial du scénario Medium de ScenarioMIP-CMIP7 (politiques en vigueur en 2025) et dates des niveaux.

    ~/Projets_data/VirtualEnv/weather_simulator_v2/bin/python figures/niveaux/cmip7_medium.py

Données : data/cmip7 (PROVENANCE.md). FaIR 2.2, ensemble calibré du GIEC AR6 (841 membres), lancé par le code de
l'article de description de ScenarioMIP-CMIP7 (van Vuuren et al. 2026). Température de surface, écart à 1850-1900
(moyenne des bornes 1850 à 1901, comme l'article), moyenne annuelle = moyenne des bornes du 1er janvier et du
1er janvier suivant. Pas de variabilité interne dans FaIR : la courbe d'un membre est déjà lisse, comparable au
niveau lissé sur 20 ans du GIEC.

Date d'un niveau : pour chaque membre, première année où sa moyenne annuelle atteint le niveau (après 1900), puis
centiles de ces années sur les 841 membres ; un membre qui ne l'atteint pas avant 2500 compte comme « jamais ».
Contrôle : médiane MAGICC v7.6 du fichier officiel des scénarios marqueurs (2000-2100).

Écrit figures/niveaux/cmip7_medium.png, cmip7_medium.csv (centiles par année, 1850-2300),
cmip7_medium_dates.csv (centiles des années d'atteinte et probabilité d'atteinte avant 2100, par niveau) et
web/static/geo/rechauffement.json (21/12/2026 : médiane, 17-83 % et 5-95 % de 1960 à 2100, le graphe « Une autre
période » de la page de résultats, web/static/js/trajectory.js ; avec la température mondiale observée, ERA5 annuel
de Copernicus en écart à 1850-1900, data/c3s/PROVENANCE.md).
"""
import json
from pathlib import Path as P

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import xarray as xr  # noqa: E402

ROOT = P(__file__).resolve().parents[2]
DATA = ROOT / "data" / "cmip7"
OUT = ROOT / "figures" / "niveaux"
SCENARIO = "M"
Q = [0.05, 0.17, 0.33, 0.5, 0.67, 0.83, 0.95]
NIVEAUX = [1.5, 2.0, 2.5, 3.0, 3.5, 4.0]  # crans du site (src/app/niveaux.csv) ; 1,5 °C pour situer le climat actuel
FIN = 2300
WEB = ROOT / "web" / "static" / "geo" / "rechauffement.json"
OBSERVE = ROOT / "data" / "c3s" / "GCH2025_Fig3a_timeseries_annual_global_temperature_anomalies_preindustrial_data.csv"


def annuelle():
    """Années, matrice (année, membre) de l'écart à 1850-1900."""
    t = xr.open_dataset(DATA / "fair_run.nc").temperature.sel(scenario=SCENARIO)
    t = t - t.sel(timebounds=np.arange(1850, 1902)).mean("timebounds")
    v, tb = t.transpose("timebounds", "config").values, t.timebounds.values
    return tb[:-1].astype(int), (v[:-1] + v[1:]) / 2


def atteintes(ans, a, niveau):
    """Année d'atteinte de chaque membre (inf s'il ne l'atteint pas)."""
    ok = (a >= niveau) & (ans[:, None] > 1900)
    return np.where(ok.any(0), ans[ok.argmax(0)], np.inf)


def main():
    ans, a = annuelle()
    garde = (ans >= 1850) & (ans <= FIN)
    cent = pd.DataFrame(np.quantile(a[garde], Q, axis=1).T, index=pd.Index(ans[garde], name="annee"),
                        columns=[f"p{round(q * 100)}" for q in Q]).round(3)
    cent.to_csv(OUT / "cmip7_medium.csv")
    web = cent.loc[1960:2100]
    obs = pd.read_csv(OBSERVE, comment="#").set_index("year").ano_pi.loc[1960:]
    WEB.write_text(json.dumps({"source": "ScenarioMIP-CMIP7 Medium, FaIR 2.2 (figures/niveaux/cmip7_medium.py)",
                               "years": web.index.tolist(),
                               **{c: web[c].round(2).tolist() for c in ("p5", "p17", "p50", "p83", "p95")},
                               "observed": {"source": "ERA5, Copernicus Climate Change Service",
                                            "years": obs.index.tolist(), "values": obs.round(2).tolist()}},
                              separators=(",", ":")))

    lignes = []
    for n in NIVEAUX:
        cy = atteintes(ans, a, n)
        qs = np.quantile(cy, Q, method="inverted_cdf")  # années entières ; inf = après 2500
        lignes.append({"niveau": n, **{f"p{round(q * 100)}": (int(x) if np.isfinite(x) else None) for q, x in zip(Q, qs)},
                       "proba_avant_2100": round(float(np.mean(cy <= 2100)), 3)})
    dates = pd.DataFrame(lignes).astype({f"p{round(q * 100)}": "Int64" for q in Q})
    dates.to_csv(OUT / "cmip7_medium_dates.csv", index=False)

    mg = pd.read_csv(DATA / "magicc_gsat.csv")
    mg = mg[mg.scenario.str.startswith("Medium -") & mg.variable.str.contains("Median")]
    mg = mg[[c for c in mg.columns if c.isdigit()]].iloc[0].astype(float)

    # Figure : bandes 5-95 % et 17-83 %, médiane ; atteinte des niveaux, médiane et 17-83 %.
    bleu, encre, gris = "#2a6fb0", "#1f2328", "#6e7781"
    fig, ax = plt.subplots(figsize=(10, 6), dpi=150)
    x = cent.index.values
    ax.fill_between(x, cent.p5, cent.p95, color=bleu, alpha=0.15, lw=0, label="5-95 %")
    ax.fill_between(x, cent.p17, cent.p83, color=bleu, alpha=0.3, lw=0, label="17-83 % (« probable »)")
    ax.plot(x, cent.p50, color=bleu, lw=2, label="Médiane FaIR")
    ax.plot(mg.index.astype(int), mg.values, color=encre, lw=1.2, ls="--", label="Médiane MAGICC (contrôle)")
    ax.axvline(2100, color=gris, lw=0.8, ls=":")
    ax.text(2101, -0.15, "2100", color=gris, fontsize=8)
    for _, d in dates.iterrows():
        n = d.niveau
        ax.axhline(n, color=gris, lw=0.5, alpha=0.6, zorder=0)
        lo, med, hi = d.p17, d.p50, d.p83
        if pd.isna(med):
            continue
        if pd.isna(hi):  # borne haute au-delà de 2500 : trait jusqu'au bord, flèche
            ax.errorbar(med, n, xerr=[[med - lo], [0]], fmt="o", ms=5, color=encre, capsize=3, lw=1.2, zorder=5)
            ax.annotate("", xy=(FIN, n), xytext=(med, n), zorder=5,
                        arrowprops=dict(arrowstyle="-|>", color=encre, lw=1.2, shrinkA=0, shrinkB=0))
        else:
            ax.errorbar(med, n, xerr=[[med - lo], [hi - med]], fmt="o", ms=5, color=encre, capsize=3, lw=1.2,
                        zorder=5)
        txt = f"+{n:g} °C : {med} ({lo}-{hi})" if not pd.isna(hi) else f"+{n:g} °C : {med} (dès {lo}, ou jamais)"
        ax.text(1852, n + 0.05, txt.replace(".", ","), fontsize=8, color=encre)
    ax.set_xlim(1850, FIN)
    ax.set_ylim(-0.3, 5.5)
    ax.set_xlabel("Année")
    ax.set_ylabel("Réchauffement mondial par rapport à 1850-1900 (°C)")
    ax.set_title("Scénario Medium de ScenarioMIP-CMIP7 (politiques en vigueur en 2025)\n"
                 "FaIR 2.2, 841 membres ; points : année d'atteinte de chaque niveau, médiane et 17-83 %",
                 fontsize=10)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.grid(axis="x", color=gris, lw=0.3, alpha=0.4)
    ax.legend(loc="lower right", frameon=False, fontsize=8)
    fig.tight_layout()
    fig.savefig(OUT / "cmip7_medium.png")

    print(cent.loc[[2025, 2050, 2075, 2100, 2150, 2200, 2300]].to_string())
    print(dates.to_string(index=False))


if __name__ == "__main__":
    main()
