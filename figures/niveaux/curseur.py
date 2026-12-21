"""Crans du curseur de la page /climats et niveau européen de chaque année du modèle (17/12/2026).

    ~/Projets_data/VirtualEnv/weather_simulator_v2/bin/python figures/niveaux/curseur.py

Crans : monde +1,6 à +4,0 °C, de 0,2 en 0,2 °C. Cible européenne de chaque cran : médiane CMIP6 de l'Atlas du GIEC
(figures/niveaux/repartition.py, références), interpolée linéairement entre les niveaux de 0,5 °C.

Années : les 211 années du modèle (historique 1976-2014, SSP3-7.0 et SSP5-8.5 2015-2100) et leur niveau européen
(régression locale sur 21 ans, repartition.py). src/store/koppen.py en tire, maille par maille et mois par mois,
la température et la pluie de chaque cran par régression sur ce niveau (contrôles :
figures/niveaux/koppen_regression.py).

Écrit data/niveaux/curseur.csv (cran, monde, cible) et data/niveaux/annees_niveau.csv (scenario, annee, niveau).
"""
import sys
from pathlib import Path as P

import numpy as np
import pandas as pd

ROOT = P(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "figures" / "niveaux"))
import repartition as RP  # noqa: E402

CRANS = np.round(np.arange(1.6, 4.0 + 1e-9, 0.2), 1)
OUT = ROOT / "data" / "niveaux"


def main():
    ref, _ = RP.references()
    cand, obs = RP.modele()
    monde, europe = np.array(ref.index), ref.europe.values
    print(f"Actuel observé (E-OBS 2016-2025) : Europe {obs.loc[2016:2025].mean():+.2f} K, "
          f"monde {np.interp(obs.loc[2016:2025].mean(), europe, monde):+.2f} °C")
    crans = pd.DataFrame({"cran": [f"w{round(g * 10)}" for g in CRANS], "monde": CRANS,
                          "cible": [round(float(np.interp(g, monde, europe)), 3) for g in CRANS]})
    crans.to_csv(OUT / "curseur.csv", index=False)
    annees = cand[["scenario", "annee", "niveau"]].round(3)
    annees.to_csv(OUT / "annees_niveau.csv", index=False)
    print(crans.to_string(index=False))
    print(f"{len(annees)} années, niveaux {annees.niveau.min():+.2f} à {annees.niveau.max():+.2f}")


if __name__ == "__main__":
    main()
