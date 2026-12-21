"""Les paquets d'années de chaque niveau servi par le site : moyenne et écart type (19/12/2026).

    ~/Projets_data/VirtualEnv/weather_simulator_v2/bin/python figures/niveaux/paquets.py

Grandeur : température moyenne annuelle de l'Europe (régions AR6 NEU, WCE, EEU, MED), MPI-ESM1-2-HR / ICON-CLM
brut, écart à 1850-1900 (20/12/2026) : colonne `anomalie` de data/niveaux/groupes.csv (écart à 1976-2005, écrit
par groupes.py) plus le décalage 1850-1900 -> 1976-2005 de MPI-ESM1-2-HR (repartition.references), le même que
pour les cibles et pour le graphe du site (accueil_graphe.py). C'est l'année elle-même, pas son niveau lissé sur
21 ans qui décide de son appartenance au paquet. Cibles en pointillés : le réchauffement européen médian des
modèles CMIP6 quand le monde atteint chaque niveau (colonne `cible`), et pour le climat actuel l'observé 2016-2025.
Paquets : ceux du site (src/app/niveaux.csv, groupes.py) : actuel, p2 (+2 °C), p3 (+3 °C), p4 (+4 °C), centrés
sur leur cible depuis le 20/12/2026. En tête, le passé observé :
E-OBS 1976-2025, mêmes régions et mêmes poids (repartition.py, `modele`), même décalage vers 1850-1900, sans
le réchauffement : chaque année moins son niveau (régression locale sur 21 ans, repartition.niveau_local, comme
pour le modèle), plus le niveau moyen de 1976-2005. Reste la variabilité d'une année à l'autre autour du climat
de 1976-2005.
Dans un paquet, les années sont placées au hasard (graine fixe) : un nuage, sans ordre.

Écrit figures/niveaux/paquets.png et affiche le tableau.
Version publique (20/12/2026) pour la page de documentation : web/static/img/doc_paquets.webp, mêmes points,
sans titre, sans chiffres au-dessus des paquets, scénarios nommés par leurs émissions (la page explique le reste).
"""
import io
import sys
from pathlib import Path as P

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from PIL import Image

ROOT = P(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "figures" / "niveaux"))
import repartition as RP  # noqa: E402

GROUPES = ROOT / "data" / "niveaux" / "groupes.csv"
OUT = P(__file__).with_name("paquets.png")
PUBLIC = ROOT / "web" / "static" / "img" / "doc_paquets.webp"
NOMS_PUBLICS = {"obs": "Passé observé\n(1976-2025,\nsans la tendance)", "actuel": "Climat\nactuel",
                "p2": "Monde\nà +2 °C", "p25": "Monde\nà +2,5 °C", "p3": "Monde\nà +3 °C",
                "p35": "Monde\nà +3,5 °C", "p4": "Monde\nà +4 °C"}
LEGENDES_PUBLIQUES = {"eobs": "Année observée", "ssp370": "Année simulée, émissions élevées",
                      "ssp585": "Année simulée, émissions très élevées"}

IDS = {"actuel": "actuel", "+2": "p2", "+2.5": "p25", "+3": "p3", "+3.5": "p35", "+4": "p4"}
NOMS = {"obs": "Passé observé sans tendance\n(E-OBS 1976-2025,\nniveau 1976-2005)", "actuel": "Climat actuel", "p2": "Monde +2 °C", "p25": "Monde +2,5 °C", "p3": "Monde +3 °C", "p35": "Monde +3,5 °C", "p4": "Monde +4 °C"}
# Couleurs des scénarios du site (web/static/js/trajectory.js, fond clair), formes différentes en plus.
STYLE = {"eobs": dict(color="#555555", marker="s", label="Observé (E-OBS), sans tendance"),
         "ssp370": dict(color="#d07a1c", marker="o", label="SSP3-7.0 (émissions élevées)"),
         "ssp585": dict(color="#a3201b", marker="^", label="SSP5-8.5 (émissions très élevées)")}
ENCRE, GRIS, CIBLE = "#222222", "#8a8a8a", "#1d4e89"
LARGEUR, ECART = 1.0, 0.75  # largeur d'un paquet et espace entre deux, en unités de l'axe


def paquets(decal):
    """Les années de chaque paquet, écart à 1850-1900 ; et les cibles {paquet: [(libellé, valeur)]}."""
    g = pd.read_csv(GROUPES)
    g["anomalie"] += decal
    cibles = {}
    for (nom, monde), c in g.groupby(["niveau", "monde"])["cible"].first().items():
        libelle = "observé 2016-2025" if nom == "actuel" else f"monde {nom} °C".replace(".", ",")
        cibles.setdefault(IDS[nom], []).append((libelle, c + decal))
    g["id"] = g["niveau"].map(IDS)
    g = g.dropna(subset=["id"]).drop_duplicates(["id", "scenario", "annee"])
    _, obs = RP.modele()
    obs = obs.dropna()
    niveau = RP.niveau_local(obs)
    obs = obs - niveau + niveau.loc[1976:2005].mean() + decal
    o = pd.DataFrame({"id": "obs", "scenario": "eobs", "annee": obs.index, "anomalie": obs.values})
    return pd.concat([o, g[["id", "scenario", "annee", "anomalie"]]], ignore_index=True), cibles


def main():
    _, decal = RP.references()
    g, cibles = paquets(decal)
    print(f"décalage 1850-1900 -> 1976-2005 (MPI-ESM1-2-HR) : {decal:+.2f} °C")
    lignes = dessin(g, cibles, public=False)
    print(pd.DataFrame(lignes).to_string(index=False))
    print(f"écrit {OUT.relative_to(ROOT)}")
    dessin(g, cibles, public=True)
    print(f"écrit {PUBLIC.relative_to(ROOT)}")


def dessin(g, cibles, public):
    """Les paquets ; la version publique sans titre, chiffres ni libellés de cibles, et en webp."""
    noms = NOMS_PUBLICS if public else NOMS
    fig, ax = plt.subplots(figsize=(10, 5.4) if public else (12.5, 6.4), dpi=150)
    hasard = np.random.default_rng(2026)
    lignes = []
    for k, pid in enumerate(noms):
        p = g[g.id == pid].reset_index(drop=True)
        x0 = k * (LARGEUR + ECART)
        xs = pd.Series(x0 + 0.06 + hasard.random(len(p)) * (LARGEUR - 0.12))
        m, s = p.anomalie.mean(), p.anomalie.std(ddof=1)
        ax.fill_between([x0, x0 + LARGEUR], m - s, m + s, color="#000000", alpha=0.07, lw=0)
        ax.plot([x0, x0 + LARGEUR], [m, m], color=ENCRE, lw=2)
        for libelle, c in cibles.get(pid, []):
            ax.plot([x0 - 0.04, x0 + LARGEUR + 0.04], [c, c], color=CIBLE, lw=1.3, ls=(0, (4, 3)), zorder=4)
            if not public:
                ax.text(x0 + LARGEUR + 0.06, c, libelle, ha="left", va="center", fontsize=8, color=CIBLE)
        for sc, st in STYLE.items():
            q = p.scenario == sc
            ax.scatter(xs[q], p.anomalie[q], s=34, color=st["color"], marker=st["marker"],
                       edgecolor="white", linewidth=0.8, zorder=3)
        if not public:
            ax.text(x0 + LARGEUR / 2, p.anomalie.max() + 0.25,
                    f"moyenne {m:+.2f} °C\nécart type {s:.2f} °C\n{len(p)} années".replace(".", ","),
                    ha="center", va="bottom", fontsize=9, color=ENCRE)
        lignes.append({"paquet": pid, "années": len(p),
                       "E-OBS": int((p.scenario == "eobs").sum()), "SSP3-7.0": int((p.scenario == "ssp370").sum()), "SSP5-8.5": int((p.scenario == "ssp585").sum()),
                       "moyenne": round(m, 2), "écart type": round(s, 2),
                       "min": round(p.anomalie.min(), 2), "max": round(p.anomalie.max(), 2)})
    ax.set_xticks([k * (LARGEUR + ECART) + LARGEUR / 2 for k in range(len(noms))], list(noms.values()), fontsize=10)
    ax.set_xlim(-0.3, len(noms) * (LARGEUR + ECART) - ECART + (0.3 if public else 0.75))
    ax.set_ylabel("Température moyenne annuelle de l'Europe,\nécart à 1850-1900 (°C)", color=ENCRE)
    ax.yaxis.set_major_formatter(lambda v, _: f"{v:+.0f}".replace("+0", "0"))
    ax.grid(axis="y", color="#e5e5e5", lw=0.8)
    ax.set_axisbelow(True)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    ax.spines["left"].set_color(GRIS)
    ax.spines["bottom"].set_color(GRIS)
    ax.tick_params(colors=ENCRE)
    poignees = [plt.Line2D([], [], ls="", markeredgecolor="white", markersize=7,
                           **{k: (LEGENDES_PUBLIQUES[sc] if public and k == "label" else v) for k, v in st.items()})
                for sc, st in STYLE.items()]
    poignees += [plt.Line2D([], [], color=ENCRE, lw=2, label="moyenne"),
                 plt.Rectangle((0, 0), 1, 1, color="#000000", alpha=0.07, label="moyenne ± 1 écart type"),
                 plt.Line2D([], [], color=CIBLE, lw=1.3, ls=(0, (4, 3)),
                            label="Europe quand le monde atteint ce niveau (médiane des modèles)" if public
                            else "cible : Europe quand le monde atteint le niveau (médiane CMIP6)")]
    ax.legend(handles=poignees, loc="upper left", frameon=False, fontsize=9.5 if public else 9)
    if not public:
        ax.set_title("Années servies par niveau de réchauffement, et années observées\n"
                     "MPI-ESM1-2-HR / ICON-CLM brut et E-OBS, une année = un point, placée au hasard dans son paquet", fontsize=11, color=ENCRE, loc="left")
    top = g.anomalie.max() + (0.5 if public else 1.3)
    ax.set_ylim(min(0, g.anomalie.min() - 0.3), top)
    fig.tight_layout()
    if public:
        buf = io.BytesIO()
        fig.savefig(buf, format="png")
        Image.open(buf).save(PUBLIC, "WEBP", lossless=True, method=6)
    else:
        fig.savefig(OUT)
    plt.close(fig)
    return lignes


if __name__ == "__main__":
    main()
