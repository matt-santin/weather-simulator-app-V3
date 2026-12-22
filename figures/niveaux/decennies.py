"""Les climats du futur par décennie (21/12/2026, docs/plan_decennies.md) : années servies et poids de chaque décennie.

    ~/Projets_data/VirtualEnv/weather_simulator_v2/bin/python figures/niveaux/decennies.py

Le visiteur choisit une décennie (années 2030 à 2090) ; une saison est tirée parmi les années servies (src/app/niveaux.csv,
figures/niveaux/groupes.py), chacune avec un poids qui combine la réponse incertaine du climat et la variabilité d'une
année à l'autre :
  - réchauffement mondial au milieu de la décennie (2035 ... 2095) de chaque membre de FaIR, scénario Medium de
    ScenarioMIP-CMIP7 (figures/niveaux/cmip7_medium.py), membres entre le 5e et le 95e centile ;
  - équivalent mondial de chaque année servie : son niveau européen lissé sur 21 ans (data/niveaux/groupes.csv,
    niveau_annee), converti par la correspondance Europe / monde des cibles des niveaux (Atlas du GIEC, médiane CMIP6 ;
    +1,38 K pour un monde à +1,5 °C, groupes.py), linéaire par morceaux, prolongée au-delà des bornes ;
  - pour chaque membre, les années servies à TOL de son réchauffement (la plus proche à défaut) se partagent un poids
    égal ; poids d'une décennie ramenés à une somme de 1.
Les décennies ne découpent pas les années servies : une année entre dans toute décennie où un membre de FaIR a son
réchauffement, 2100 comprise.
Dernier cran, « le monde d'après » (id p4) : les années du niveau +4 °C, poids égaux ; réchauffement médian et
fourchette 17-83 % de FaIR en 2300 (le scénario Medium prolongé se stabilise vers +4 °C).

Vitrine (22/12/2026) : VITRINE années par décennie, celles que la liste de la page des cartes propose (le tirage garde
toutes les autres) : les années classées par équivalent mondial, une à chaque tranche de 1/VITRINE du poids cumulé,
celle du milieu de la tranche ; elles reproduisent la répartition de la décennie. Toutes les années du monde d'après.

Écrit src/app/decennies.csv (id, monde, bas, haut, scenario, annee, poids, niveau, vitrine ; monde, bas, haut :
médiane et 17-83 % du réchauffement mondial au milieu de la décennie ; vitrine : 1 pour une année de la liste des
cartes) et figures/niveaux/decennies.png (poids par année).
"""
import sys
from pathlib import Path as P

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

ROOT = P(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "figures" / "niveaux"))
import cmip7_medium as C  # noqa: E402
import groupes as G  # noqa: E402

GROUPES = ROOT / "data" / "niveaux" / "groupes.csv"
SITE = ROOT / "src" / "app" / "niveaux.csv"
OUT = ROOT / "src" / "app" / "decennies.csv"
FIG = ROOT / "figures" / "niveaux" / "decennies.png"
DECENNIES = range(2030, 2100, 10)
TOL = 0.15  # K ; ±0,1 et ±0,25 K donnent des poids voisins (contrôle du 21/12/2026)
APRES = 2300  # le monde d'après : réchauffement de FaIR à cette date
VITRINE = 15
# Cibles européennes (K, au-dessus de 1976-2005) des niveaux mondiaux (°C, au-dessus de 1850-1900).
EUROPE = [1.38, 2.111, 2.747, 3.340, 3.949, 4.700]
MONDE = [1.5, 2.0, 2.5, 3.0, 3.5, 4.0]


def mondial(europe):
    """Équivalent mondial d'un niveau européen, linéaire par morceaux, prolongé par la pente des bouts."""
    e, m = np.asarray(EUROPE), np.asarray(MONDE)
    x = np.asarray(europe, dtype=float)
    out = np.interp(x, e, m)
    bas, haut = x < e[0], x > e[-1]
    out[bas] = m[0] + (x[bas] - e[0]) * (m[1] - m[0]) / (e[1] - e[0])
    out[haut] = m[-1] + (x[haut] - e[-1]) * (m[-1] - m[-2]) / (e[-1] - e[-2])
    return out


def main():
    ans, a = C.annuelle()
    site = pd.read_csv(SITE)[["id", "scenario", "annee"]]
    g = pd.read_csv(GROUPES)
    g = g.merge(site, on=["scenario", "annee"], how="inner")
    assert len(g) == len(site), "data/niveaux/groupes.csv ne correspond pas à src/app/niveaux.csv"
    g["equivalent"] = mondial(g.niveau_annee)

    lignes = []
    for d in DECENNIES:
        t = a[ans == d + 5][0]
        lo, hi = np.quantile(t, [0.05, 0.95])
        w = np.zeros(len(g))
        for x in t[(t >= lo) & (t <= hi)]:
            dist = np.abs(g.equivalent.values - x)
            m = dist <= TOL
            if not m.any():
                m = dist == dist.min()
            w[m] += 1 / m.sum()
        w /= w.sum()
        p17, p50, p83 = np.quantile(t, [0.17, 0.5, 0.83])
        garde = np.flatnonzero(w > 0)
        ordre = garde[np.lexsort((g.annee.values[garde], g.equivalent.values[garde]))]
        cumul = np.cumsum(w[ordre])
        vitrine = {int(ordre[min(np.searchsorted(cumul, (j + 0.5) / VITRINE), len(ordre) - 1)]) for j in range(VITRINE)}
        for k in garde:
            r = g.iloc[k]
            lignes.append({"id": f"d{d}", "monde": round(p50, 2), "bas": round(p17, 2), "haut": round(p83, 2),
                           "scenario": r.scenario, "annee": int(r.annee), "poids": round(float(w[k]), 6),
                           "niveau": r.id, "vitrine": int(k in vitrine)})
    t = a[ans == APRES][0]
    p17, p50, p83 = np.quantile(t, [0.17, 0.5, 0.83])
    p4 = site[site.id == "p4"]
    for r in p4.itertuples():
        lignes.append({"id": "p4", "monde": round(p50, 2), "bas": round(p17, 2), "haut": round(p83, 2),
                       "scenario": r.scenario, "annee": int(r.annee), "poids": round(1 / len(p4), 6), "niveau": "p4",
                       "vitrine": 1})
    out = pd.DataFrame(lignes)
    out["_ordre"] = out.id.map(lambda v: int(v[1:]) if v.startswith("d") else 9999)
    out = out.sort_values(["_ordre", "scenario", "annee"]).drop(columns="_ordre")
    out.to_csv(OUT, index=False)

    # Contrôle : nombre d'années, nombre effectif, part de chaque niveau.
    ordre = ["actuel", "p2", "p25", "p3", "p35", "p4"]
    for id_, d in out.groupby("id", sort=False):
        part = d.groupby("niveau").poids.sum().reindex(ordre).dropna() * 100
        vit = d[d.vitrine == 1].groupby("niveau").size().reindex(ordre).dropna().astype(int)
        print(f"{id_:6s} monde {d.monde.iloc[0]:.2f} ({d.bas.iloc[0]:.2f}-{d.haut.iloc[0]:.2f}) ; {len(d):3d} années, "
              f"effectif {1 / (d.poids ** 2).sum():5.1f} ; " + " ".join(f"{k} {v:.0f}" for k, v in part.items() if v >= 0.5)
              + " ; vitrine " + " ".join(f"{k} {v}" for k, v in vit.items()))

    fig, axes = plt.subplots(len(DECENNIES), 1, figsize=(10, 12), dpi=120, sharex=True)
    couleurs = dict(zip(ordre, ["#3f9b4f", "#a8c23a", "#f0c419", "#ec8a1c", "#c8361d", "#6e0f12"]))
    for ax, d in zip(axes, DECENNIES):
        sel = out[out.id == f"d{d}"]
        x = sel.annee + np.where(sel.scenario == "ssp585", 0.4, 0)
        ax.bar(x, sel.poids * 100, width=0.4, color=sel.niveau.map(couleurs))
        ax.set_ylabel(f"{d}s\n%", fontsize=8)
        for s in ("top", "right"):
            ax.spines[s].set_visible(False)
    axes[-1].set_xlabel("Année de la simulation (SSP3-7.0 ; SSP5-8.5 décalé de 0,4)")
    fig.suptitle("Poids des années servies par décennie (couleur : niveau de l'année)", fontsize=10)
    fig.tight_layout()
    fig.savefig(FIG)
    print(f"Écrit {OUT} ({len(out)} lignes) et {FIG}")


if __name__ == "__main__":
    main()
