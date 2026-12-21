"""Maquette (18/12/2026) : le graphe des périodes pour une saison et un lieu, à la place de la matrice des années.

    ~/Projets_data/VirtualEnv/weather_simulator_v2/bin/python figures/niveaux/maquette_saison.py

Le site local doit tourner (port 8766) : les saisons sont lues par /api/days, comme la page de résultats.

Axe vertical : température moyenne de la saison au lieu ((Tn + Tx) / 2 des jours, moyennée).
  - Passé, 1970-2025 : les saisons observées.
  - Futur : les années servies (SSP3-7.0 et SSP5-8.5, 2027-2100), placées comme dans web/static/geo/trajectoires.json
    (même année du modèle, même date sur la courbe), à la hauteur de leur saison au lieu.
  - Courbes et bandes : la relation saison locale = a + b x niveau européen, ajustée sur les 148 années servies
    (niveau : data/niveaux/annees_niveau.csv), appliquée aux médianes CMIP6 et aux bornes des bandes du graphe
    européen (décalage 1850-1900 -> 1976-2005 de MPI retiré).

Écrit figures/niveaux/maquette_saison.png et affiche, par lieu : pente, dispersion autour de la relation, part
des points hors de la bande de leur climat.
"""
import json
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path as P

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

ROOT = P(__file__).resolve().parents[2]
SITE = "http://localhost:8766"
DECAL = 0.65  # MPI-ESM1-2-HR, 1850-1900 -> 1976-2005 (accueil_graphe.py)
COULEURS = {"ssp126": "#1d4e89", "ssp245": "#3f8fb5", "ssp370": "#d07a1c", "ssp585": "#a3201b"}
NOMS = {"ssp126": "Émissions faibles", "ssp245": "Émissions intermédiaires", "ssp370": "Émissions élevées",
        "ssp585": "Émissions très élevées"}
BANDES = {"actuel": "climat actuel", "p2": "monde +2 à +2,5 °C", "p3": "monde +3 à +3,5 °C", "p4": "monde +4 °C"}
CAS = [("Lyon, été", 45.76, 4.84, "06-21", "09-20", 0), ("Varsovie, hiver", 52.23, 21.01, "12-21", "03-19", 1)]


def saison(lat, lon, debut, fin, plus, annee):
    """Moyenne de (Tn + Tx) / 2 sur la saison commençant en `annee`, ou None."""
    q = f"latitude={lat}&longitude={lon}&start={annee}-{debut}&end={annee + plus}-{fin}"
    try:
        d = json.load(urllib.request.urlopen(f"{SITE}/api/days?{q}", timeout=60))
    except Exception:
        return None
    v = [(j["temperature_min"] + j["temperature_max"]) / 2 for j in d["days"]
         if j["temperature_min"] is not None and j["temperature_max"] is not None]
    return float(np.mean(v)) if len(v) > 0.9 * len(d["days"]) else None


def main():
    data = json.load(open(ROOT / "web/static/geo/trajectoires.json"))
    niv = pd.read_csv(ROOT / "data/niveaux/annees_niveau.csv")
    niv = niv[niv.scenario != "historical"]
    niv = niv[niv.annee >= 2027]
    niv["servie"] = niv.annee + np.where(niv.scenario == "ssp585", 400, 0)
    fig, axes = plt.subplots(1, 2, figsize=(15, 6.2))

    for ax, (titre, lat, lon, debut, fin, plus) in zip(axes, CAS):
        annees = list(range(1970, 2026)) + niv.servie.tolist()
        with ThreadPoolExecutor(8) as ex:
            val = dict(zip(annees, ex.map(lambda a: saison(lat, lon, debut, fin, plus, a), annees)))
        obs = pd.Series({a: val[a] for a in range(1970, 2026) if val[a] is not None})
        m = niv.assign(t=niv.servie.map(val)).dropna(subset=["t"])
        b, a = np.polyfit(m.niveau, m.t, 1)
        reste = m.t - (a + b * m.niveau)
        loc = lambda europe: a + b * (np.asarray(europe, float) - DECAL)  # noqa: E731

        # Bandes, courbes, points.
        hauts = []
        for band in data["bands"]:
            bas = loc(band["low"])
            haut = loc(band["high"]) if band["high"] is not None else loc(7.5)
            hauts.append((band["id"], bas, haut))
            ax.axhspan(bas, haut, xmin=(2025.5 - 1965) / 135, color="0.5", alpha=0.07, lw=0)
            ax.axhline(bas, xmin=(2025.5 - 1965) / 135, color="0.6", lw=0.5)
            ax.text(2027, haut if band["high"] is not None else bas, BANDES[band["id"]], fontsize=8, color="0.35",
                    va="top" if band["high"] is not None else "bottom")
        h = data["historical"]
        ax.plot(h["years"], loc(h["median"]), color="0.6", lw=1.4)
        for scen, s in data["scenarios"].items():
            ax.fill_between(s["years"], loc(s["low"]), loc(s["high"]), color=COULEURS[scen], alpha=0.08, lw=0)
            ax.plot(s["years"], loc(s["median"]), color=COULEURS[scen], lw=1.8, label=NOMS[scen])
        dehors = total = 0
        for scen, f in data["future"].items():
            xs, ys = [], []
            for an, servie, id_ in zip(f["years"], f["served"], f["ids"]):
                if val.get(servie) is None:
                    continue
                xs.append(an)
                ys.append(val[servie])
                _, bas, haut = next(t for t in hauts if t[0] == id_)
                total += 1
                dehors += not (bas <= val[servie] < haut)
            ax.scatter(xs, ys, s=9, color=COULEURS[scen], alpha=0.6, lw=0)
        ax.plot(obs.index, obs.values, color="0.55", lw=0.7)
        ax.scatter(obs.index, obs.values, s=14, color="#14202e", zorder=3)
        ax.axvline(2025.5, color="0.6", lw=0.8, ls="--")
        ax.set_xlim(1965, 2101)
        ax.set_title(titre, loc="left", fontsize=13)
        ax.set_ylabel("Température moyenne de la saison (°C)")
        ax.grid(alpha=0.25)
        ax.spines[["top", "right"]].set_visible(False)
        ax.legend(loc="upper left", fontsize=8, frameon=False)
        print(f"{titre} : saison = {a:.2f} + {b:.2f} x niveau européen ; dispersion autour {reste.std():.2f} °C ; "
              f"points hors de la bande de leur climat : {dehors}/{total} ({100 * dehors / total:.0f} %)")

    fig.text(0.01, 0.01, "Maquette. Points noirs : saisons observées (E-OBS, ERA5). Points de couleur : saisons "
             "simulées (MPI-ESM1-2-HR / ICON-CLM corrigé), placées par leur niveau de réchauffement européen. "
             "Courbes et bandes : relation locale saison / niveau européen appliquée aux médianes CMIP6.",
             fontsize=8, color="0.35")
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(ROOT / "figures/niveaux/maquette_saison.png", dpi=130)


if __name__ == "__main__":
    main()
