"""Les blocs d'années servis par niveau, en fonction de l'année du modèle (20/12/2026).

    ~/Projets_data/VirtualEnv/weather_simulator_v2/bin/python figures/niveaux/blocs.py

Un panneau par scénario (SSP3-7.0, SSP5-8.5). Abscisse : année du modèle, 2015-2100. Ordonnée : température
moyenne annuelle de l'Europe (régions AR6 NEU, WCE, EEU, MED), MPI-ESM1-2-HR / ICON-CLM brut, écart à 1850-1900
(écart à 1976-2005 de repartition.modele plus le décalage de MPI-ESM1-2-HR, comme paquets.py et le site).
Points : chaque année, en couleur si elle est servie (src/app/niveaux.csv : son niveau), en gris sinon (avant 2027
ou entre deux niveaux). Trait : le niveau lissé de chaque année (régression locale sur 21 ans), qui décide de son
groupe. Bandes : la cible de chaque niveau (médiane CMIP6, ou l'observé 2016-2025 pour le climat actuel) et la
tolérance du groupe (groupes.py).

Écrit figures/niveaux/blocs.png.
"""
import sys
from pathlib import Path as P

import matplotlib.pyplot as plt
import pandas as pd

ROOT = P(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "figures" / "niveaux"))
import groupes as G  # noqa: E402
import repartition as RP  # noqa: E402

OUT = P(__file__).with_name("blocs.png")
SITE = ROOT / "src" / "app" / "niveaux.csv"
NOMS = {"actuel": "Climat actuel", "p2": "Monde à +2 °C", "p25": "Monde à +2,5 °C", "p3": "Monde à +3 °C",
        "p35": "Monde à +3,5 °C", "p4": "Monde à +4 °C"}
# Les crans dans l'ordre, une teinte chacun (palette catégorielle de référence, ordre fixe).
COUL = {"actuel": "#257de0", "p2": "#00b894", "p25": "#6a4ce2", "p3": "#f2a600", "p35": "#008a17", "p4": "#ec4647"}
SCEN = {"ssp370": "SSP3-7.0 (émissions élevées)", "ssp585": "SSP5-8.5 (émissions très élevées)"}
ENCRE, GRIS = "#222222", "#b5b5b5"


def main():
    ref, decal = RP.references()
    cand, obs = RP.modele()
    cand = cand[cand.scenario.isin(SCEN) & (cand.annee >= 2015)].copy()
    cand["t"] = cand.anomalie + decal
    cand["lisse"] = cand.niveau + decal
    site = pd.read_csv(SITE)[["id", "scenario", "annee"]]
    cand = cand.merge(site, on=["scenario", "annee"], how="left")
    cibles = {"actuel": (obs.loc[2016:2025].mean() + decal, G.DEMI)}
    cibles |= {G.IDS[f"+{g:g}"]: (ref.loc[g, "europe"] + decal, G.LARGE) for g in G.NIVEAUX}

    fig, axes = plt.subplots(1, 2, figsize=(14, 6.4), dpi=150, sharey=True)
    for ax, (scen, titre) in zip(axes, SCEN.items()):
        d = cand[cand.scenario == scen]
        for id_, (c, demi) in cibles.items():
            ax.axhspan(c - demi, c + demi, color=COUL[id_], alpha=0.10, lw=0)
            ax.axhline(c, color=COUL[id_], lw=1, ls=(0, (4, 3)), alpha=0.9)
            if ax is axes[1]:
                ax.text(2101.5, c, NOMS[id_], va="center", ha="left", fontsize=9, color=ENCRE)
        ax.plot(d.annee, d.lisse, color=ENCRE, lw=1.4, label="niveau lissé (21 ans), qui décide du groupe")
        hors = d[d.id.isna()]
        ax.scatter(hors.annee, hors.t, s=22, color=GRIS, edgecolor="white", linewidth=0.6, zorder=3,
                   label="année non servie")
        for id_ in NOMS:
            x = d[d.id == id_]
            if x.empty:
                continue
            ax.scatter(x.annee, x.t, s=34, color=COUL[id_], edgecolor="white", linewidth=0.8, zorder=4,
                       marker="o" if scen == "ssp370" else "^", label=NOMS[id_])
            haut = max(x.t.max(), cibles[id_][0] + cibles[id_][1]) + 0.15
            ax.text(x.annee.mean(), haut, f"{x.annee.min()}-{x.annee.max()}\n{len(x)} ans", ha="center", va="bottom",
                    fontsize=8.5, color=ENCRE)
        ax.set_title(titre, fontsize=11, color=ENCRE, loc="left")
        ax.set_xlim(2014, 2101)
        ax.grid(color="#ececec", lw=0.8)
        ax.set_axisbelow(True)
        for side in ("top", "right"):
            ax.spines[side].set_visible(False)
        for side in ("left", "bottom"):
            ax.spines[side].set_color("#8a8a8a")
        ax.tick_params(colors=ENCRE)
        ax.set_xlabel("Année du modèle", color=ENCRE)
    axes[0].set_ylabel("Température moyenne annuelle de l'Europe,\nécart à 1850-1900 (°C)", color=ENCRE)
    axes[0].yaxis.set_major_formatter(lambda v, _: f"{v:+.0f}".replace("+0", "0"))
    poignees = [plt.Line2D([], [], color=ENCRE, lw=1.4, label="niveau lissé sur 21 ans (décide du groupe)"),
                plt.Line2D([], [], ls="", marker="o", color=GRIS, markeredgecolor="white", label="année non servie")]
    poignees += [plt.Line2D([], [], ls="", marker="s", markersize=8, color=COUL[i], label=n) for i, n in NOMS.items()]
    poignees += [plt.Rectangle((0, 0), 1, 1, color="#999999", alpha=0.25, label="cible ± tolérance du groupe")]
    axes[0].legend(handles=poignees, loc="lower right", frameon=False, fontsize=8.5)
    fig.suptitle("Années servies par niveau de réchauffement, MPI-ESM1-2-HR / ICON-CLM (brut), Europe",
                 fontsize=12, color=ENCRE, x=0.01, ha="left")
    fig.tight_layout(rect=(0, 0, 0.94, 1))
    fig.savefig(OUT)
    print(f"écrit {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
