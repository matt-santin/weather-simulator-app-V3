"""Groupes d'années retenus pour le site par niveaux (décidé le 12/12/2026).

    ~/Projets_data/VirtualEnv/weather_simulator_v2/bin/python figures/niveaux/groupes.py

Niveaux : « actuel » (niveau observé E-OBS 2016-2025 en Europe, proche d'un monde à +1,5 °C : le groupe +1,5
n'est pas gardé, sa cible européenne +1,38 K est sous l'observé), puis monde +2, +2,5, +3, +3,5 °C
(référence CMIP6 de figures/niveaux/repartition.py). Une année du modèle appartient à un groupe si son niveau
européen est à ±DEMI de la cible ; une année peut appartenir à deux groupes voisins.

Écrit data/niveaux/groupes.csv : niveau, monde, cible, scenario, annee, niveau_annee, anomalie ;
et src/app/niveaux.csv, lu par le site (versionné, envoyé avec le code) : id, monde, tracc, cible, scenario, annee ;
le site regroupe +2 et +2,5 °C (p2), +3 et +3,5 °C (p3) depuis le 17/12/2026.
"""
import sys
from pathlib import Path as P

import pandas as pd

ROOT = P(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "figures" / "niveaux"))
import repartition as RP  # noqa: E402

NIVEAUX = [2.0, 2.5, 3.0, 3.5, 4.0]
# Les crans du curseur de la page d'accueil (20/12/2026) : climat actuel, puis le monde à +2 ... +4 °C par 0,5 °C.
# Une année va au cran dont la cible est la plus proche de son niveau, à LARGE au plus : les crans se touchent
# (demi-écart entre deux cibles voisines de 0,26 à 0,38 K), presque toutes les années sont servies.
LARGE = 0.35
DEMI = LARGE  # climat actuel compris
PREMIERE = 2027  # première année servie de la simulation (src/app/store.py, PERIODS)
OUT = ROOT / "data" / "niveaux" / "groupes.csv"
SITE = ROOT / "src" / "app" / "niveaux.csv"
# Des niveaux centrés sur leur cible (20/12/2026 ; les paquets +2 à +2,5 et +3 à +3,5 °C du 17/12/2026 étaient plus
# chauds que leur nom : figures/niveaux/paquets.py). Une année à portée de deux cibles va à la plus proche.
# p2, p3, p4 gardent leur nom (adresses déjà partagées) ; p25 et p35 pour +2,5 et +3,5 °C.
IDS = {"actuel": "actuel", "+2": "p2", "+2.5": "p25", "+3": "p3", "+3.5": "p35", "+4": "p4"}


def main():
    ref, _ = RP.references()
    cand, obs = RP.modele()
    cand = cand.rename(columns={"niveau": "niveau_annee"})
    cand = cand[cand.scenario.isin(["ssp370", "ssp585"]) & (cand.annee >= PREMIERE)]
    cibles = [("actuel", 1.5, obs.loc[2016:2025].mean(), DEMI)]
    cibles += [(f"+{g:g}", g, ref.loc[g, "europe"], LARGE) for g in NIVEAUX]
    rows = []
    for nom, g, c, demi in cibles:
        m = cand[(cand.niveau_annee - c).abs() <= demi].copy()
        m.insert(0, "niveau", nom)
        m.insert(1, "monde", g)
        m.insert(2, "cible", round(c, 3))
        m["distance"] = (m.niveau_annee - c).abs()
        rows.append(m)
    grp = pd.concat(rows, ignore_index=True)
    # À portée de deux cibles : la plus proche.
    grp = grp.sort_values("distance").drop_duplicates(["scenario", "annee"]).sort_values(["cible", "scenario", "annee"])
    grp = grp[["niveau", "monde", "cible", "scenario", "annee", "niveau_annee", "anomalie"]]
    OUT.parent.mkdir(parents=True, exist_ok=True)
    grp.round(3).to_csv(OUT, index=False)
    site = grp.assign(id=grp.niveau.map(IDS), tracc=grp.monde.map(RP.TRACC).where(grp.niveau != "actuel").astype("Int64"))
    site[["id", "monde", "tracc", "cible", "scenario", "annee"]].round(3).to_csv(SITE, index=False)

    print(f"Cibles Europe (K / 1976-2005), climat actuel à ±{DEMI} K, niveaux mondiaux à ±{LARGE} K :")
    for nom, g, c, _ in cibles:
        m = grp[grp.niveau == nom]
        par = ", ".join(f"{s} {len(x)} ({x.annee.min()}-{x.annee.max()})"
                        for s, x in m.groupby("scenario"))
        print(f"  {nom:7s} cible {c:+.2f}  {len(m):2d} années : {par}")
    vus = {}
    for r in grp.itertuples():
        vus.setdefault(f"{r.scenario} {r.annee}", []).append(r.niveau)
    doubles = {k: v for k, v in vus.items() if len(v) > 1}
    print(f"Années dans deux groupes : {len(doubles)}")
    for k, v in doubles.items():
        print(f"  {k} : {', '.join(v)}")
    print(f"Écrit {OUT}")


if __name__ == "__main__":
    main()
