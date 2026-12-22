"""Les deux figures de la page de documentation sur les décennies (22/12/2026).

    ~/Projets_data/VirtualEnv/weather_simulator_v2/bin/python figures/niveaux/doc_decennies.py

1. web/static/img/doc_rechauffement.webp : réchauffement mondial depuis 1850-1900, observé année par année (ERA5
   annuel de Copernicus, data/c3s), puis scénario Medium de CMIP7 (FaIR, figures/niveaux/cmip7_medium.csv :
   médiane, 17-83 %, 5-95 %) ; une colonne par décennie du site (médiane et 17-83 % au milieu de la décennie,
   src/app/decennies.csv), et la fin du XXIIe siècle à droite (FaIR en 2300).
   Prolongée jusqu'en 2150 (22/12/2026) : le réchauffement continue après 2100.
3. web/static/img/doc_scenarios.webp : médiane FaIR des sept scénarios de ScenarioMIP-CMIP7, 1960-2150
   (data/cmip7/fair_run.nc), le scénario Medium en avant.
4. web/static/img/doc_simulation.webp : la trajectoire propre à la simulation (équivalent mondial du réchauffement
   européen lissé de chaque année, data/niveaux/annees_niveau.csv, figures/niveaux/decennies.py, mondial), sous
   SSP3-7.0 et SSP5-8.5, face au scénario Medium (FaIR) et au réchauffement observé.
2. web/static/img/doc_decennies.webp : de quoi est faite chaque décennie, la part des tirages qui tombent dans
   chaque niveau de réchauffement de la simulation (somme des poids de decennies.csv par niveau).

Affiche les chiffres que cite la page.
"""
import io
from pathlib import Path as P

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import xarray as xr
from PIL import Image

ROOT = P(__file__).resolve().parents[2]
CENT = P(__file__).with_name("cmip7_medium.csv")
DEC = ROOT / "src" / "app" / "decennies.csv"
OBS = ROOT / "data" / "c3s" / "GCH2025_Fig3a_timeseries_annual_global_temperature_anomalies_preindustrial_data.csv"
IMG = ROOT / "web" / "static" / "img"
FAIR = ROOT / "data" / "cmip7" / "fair_run.nc"
ANNEES = ROOT / "data" / "niveaux" / "annees_niveau.csv"
ORANGE, ROUGE = "#d08a3c", "#a8321d"
FIN = 2150
# Les sept scénarios de ScenarioMIP-CMIP7 (codes du fichier FaIR, noms de van Vuuren et al. 2026).
SCENARIOS = {"VL": "Très faibles", "LN": "Faibles, avec dépassement", "L": "Faibles", "ML": "Moyennes-faibles",
             "M": "Medium : politiques de 2025", "HL": "Élevées puis faibles", "H": "Élevées"}

ENCRE, GRIS, BLEU = "#222222", "#8a8a8a", "#2a6fb0"
NIVEAUX = ["actuel", "p2", "p25", "p3", "p35", "p4"]
NOMS = {"actuel": "Climat actuel", "p2": "Monde à +2 °C", "p25": "Monde à +2,5 °C", "p3": "Monde à +3 °C",
        "p35": "Monde à +3,5 °C", "p4": "Monde à +4 °C"}
# Les couleurs du curseur du site (web/static/js/kinds.js, WARMING).
COULEURS = {"actuel": "#3f9b4f", "p2": "#a8c23a", "p25": "#f0c419", "p3": "#ec8a1c", "p35": "#c8361d", "p4": "#6e0f12"}


def webp(fig, nom):
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=150)
    plt.close(fig)
    Image.open(buf).save(IMG / nom, "WEBP", quality=88)
    print("Écrit", IMG / nom)


def rechauffement(cent, dec, obs):
    fig, ax = plt.subplots(figsize=(10.5, 5.2))
    c = cent.loc[1960:FIN]
    ax.fill_between(c.index, c.p5, c.p95, color=BLEU, alpha=0.13, lw=0, label="Neuf chances sur dix")
    ax.fill_between(c.index, c.p17, c.p83, color=BLEU, alpha=0.28, lw=0, label="Deux chances sur trois")
    ax.plot(c.index, c.p50, color=BLEU, lw=2, label="Médiane, politiques en vigueur en 2025")
    o = obs.loc[1960:]
    ax.plot(o.index, o.values, color=ENCRE, lw=0.7, alpha=0.5)
    ax.scatter(o.index, o.values, s=9, color=ENCRE, zorder=3, label="Observé (ERA5, Copernicus)")
    cols = dec.groupby("id")[["monde", "bas", "haut"]].first()
    for i, r in cols.iterrows():
        if i == "p4":
            continue
        x = int(i[1:]) + 5
        ax.errorbar(x, r.monde, yerr=[[r.monde - r.bas], [r.haut - r.monde]], fmt="o", color=ENCRE, ms=5,
                    capsize=3, lw=1.2, zorder=4)
        ax.text(x, r.haut + 0.12, f"{i[1:]}", ha="center", va="bottom", fontsize=8.5, color=ENCRE)
    p4 = cols.loc["p4"]
    xp4 = FIN + 13
    ax.errorbar(xp4, p4.monde, yerr=[[p4.monde - p4.bas], [p4.haut - p4.monde]], fmt="D", color="#6e0f12",
                ms=6, capsize=3, lw=1.2, zorder=4)
    ax.text(xp4, p4.haut + 0.12, "Fin du\nXXII$^{\\rm e}$ siècle", ha="center", va="bottom", fontsize=8.5, color="#6e0f12")
    ax.axvline(FIN + 4, color=GRIS, lw=0.6, ls=":")
    ax.set_xlim(1958, FIN + 22)
    ax.set_ylim(0, 6.2)
    ax.set_xticks(list(range(1960, FIN + 1, 20)) + [FIN])
    ax.set_ylabel("Réchauffement mondial depuis 1850-1900 (°C)")
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.grid(axis="y", color="#e5e5e5", lw=0.6)
    ax.legend(loc="upper left", frameon=False, fontsize=9)
    fig.tight_layout()
    webp(fig, "doc_rechauffement.webp")


def simulation(cent, obs):
    import decennies as D
    a = pd.read_csv(ANNEES)
    a["monde"] = D.mondial(a.niveau)
    fig, ax = plt.subplots(figsize=(10.5, 4.8))
    c = cent.loc[1976:2100]
    ax.fill_between(c.index, c.p5, c.p95, color=BLEU, alpha=0.13, lw=0)
    ax.fill_between(c.index, c.p17, c.p83, color=BLEU, alpha=0.28, lw=0)
    ax.plot(c.index, c.p50, color=BLEU, lw=2, label="Trajectoire retenue (Medium : politiques de 2025)")
    o = obs.loc[1976:]
    ax.scatter(o.index, o.values, s=9, color=ENCRE, zorder=3, label="Observé (ERA5, Copernicus)")
    h = a[a.scenario == "historical"].set_index("annee").monde
    ax.plot(h.index, h.values, color="#6b6b6b", lw=1.8, label="Simulation, période historique")
    for sc, coul, nom in (("ssp370", ORANGE, "Simulation, émissions élevées"),
                          ("ssp585", ROUGE, "Simulation, émissions très élevées")):
        v = a[a.scenario == sc].set_index("annee").monde
        ax.plot(v.index, v.values, color=coul, lw=1.8, label=nom)
        v = pd.concat([h, v])
        print("Simulation", sc, {y: round(float(v.loc[y]), 2) for y in (2025, 2050, 2075, 2100)})
    ax.set_xlim(1975, 2102)
    ax.set_ylim(0, 4.6)
    ax.set_ylabel("Réchauffement mondial depuis 1850-1900 (°C)")
    for sp in ("top", "right"):
        ax.spines[sp].set_visible(False)
    ax.grid(axis="y", color="#e5e5e5", lw=0.6)
    ax.legend(loc="upper left", frameon=False, fontsize=9)
    fig.tight_layout()
    webp(fig, "doc_simulation.webp")


def scenarios():
    t = xr.open_dataset(FAIR).temperature
    t = t - t.sel(timebounds=np.arange(1850, 1902)).mean("timebounds")
    t = t.median("config")
    ans = np.arange(1960, FIN + 1)
    fig, ax = plt.subplots(figsize=(10.5, 4.6))
    fins = {}
    for code, nom in SCENARIOS.items():
        v = t.sel(scenario=code)
        y = (v.sel(timebounds=ans).values + v.sel(timebounds=ans + 1).values) / 2
        m = code == "M"
        ax.plot(ans, y, color=BLEU if m else GRIS, lw=2.4 if m else 1.1, zorder=3 if m else 2)
        fins[code] = y[-1]
        print("Scénario", code, "2100 %.2f, 2150 %.2f" % (y[ans == 2100][0], y[-1]))
    # Étiquettes à droite, écartées d'au moins 0,22 °C.
    ordre = sorted(fins, key=fins.get)
    pos, prec = {}, -9
    for code in ordre:
        pos[code] = max(fins[code], prec + 0.22)
        prec = pos[code]
    for code in ordre:
        m = code == "M"
        ax.text(FIN + 2, pos[code], SCENARIOS[code], va="center", fontsize=8.5,
                color=BLEU if m else ENCRE, fontweight="bold" if m else "normal")
    ax.text(FIN + 2, 5.05, "Émissions", va="center", fontsize=8.5, color=GRIS)
    ax.axvline(2025, color=GRIS, lw=0.6, ls=":")
    ax.set_xlim(1958, FIN + 32)
    ax.set_ylim(0, 5.2)
    ax.set_xticks(list(range(1960, FIN + 1, 20)) + [FIN])
    ax.set_ylabel("Réchauffement mondial depuis 1850-1900 (°C)")
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.grid(axis="y", color="#e5e5e5", lw=0.6)
    fig.tight_layout()
    webp(fig, "doc_scenarios.webp")


def contenu(dec):
    part = dec.groupby(["id", "niveau"]).poids.sum().unstack(fill_value=0).reindex(columns=NIVEAUX, fill_value=0)
    part = part.div(part.sum(axis=1), axis=0) * 100
    ordre = sorted([i for i in part.index if i != "p4"]) + ["p4"]
    part = part.loc[ordre]
    annees = dec.groupby("id").size()
    noms = [(f"Années\n{i[1:]}" if i != "p4" else "Fin du\nXXII$^{\\rm e}$ siècle") for i in ordre]
    fig, ax = plt.subplots(figsize=(10.5, 4.6))
    bas = pd.Series(0.0, index=part.index)
    for n in NIVEAUX:
        ax.bar(noms, part[n], bottom=bas, color=COULEURS[n], width=0.68, label=NOMS[n], edgecolor="white", lw=1)
        for k, (i, v) in enumerate(part[n].items()):
            if v >= 8:
                ax.text(k, bas[i] + v / 2, f"{v:.0f}", ha="center", va="center", fontsize=8.5,
                        color="white" if n in ("p35", "p4", "actuel") else ENCRE)
        bas += part[n]
    ax.set_ylim(0, 100)
    ax.set_ylabel("Sur 100 saisons tirées")
    for k, i in enumerate(ordre):
        ax.text(k, -0.2, f"{annees[i]} années", transform=ax.get_xaxis_transform(), ha="center", va="top",
                fontsize=8, color=GRIS)
    ax.text(-0.75, -0.2, "Tirées parmi", transform=ax.get_xaxis_transform(), ha="right", va="top", fontsize=8,
            color=GRIS)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.legend(loc="upper left", bbox_to_anchor=(1.0, 1.0), frameon=False, fontsize=9, reverse=True)
    fig.tight_layout()
    fig.subplots_adjust(bottom=0.2)
    webp(fig, "doc_decennies.webp")
    print(annees.loc[ordre])
    print(part.round(0))


def main():
    cent = pd.read_csv(CENT).set_index("annee")
    dec = pd.read_csv(DEC)
    obs = pd.read_csv(OBS, comment="#").set_index("year").ano_pi
    rechauffement(cent, dec, obs)
    simulation(cent, obs)
    scenarios()
    contenu(dec)
    print(dec.groupby("id")[["monde", "bas", "haut"]].first())
    print("Années par décennie :", dec.groupby("id").size().to_dict())
    print("FaIR 2025 :", cent.loc[2025, "p50"], "; 2100 :", cent.loc[2100, ["p17", "p50", "p83"]].to_dict(),
          "; 2150 :", cent.loc[2150, ["p5", "p17", "p50", "p83", "p95"]].to_dict())
    print("ERA5 2024, 2025 :", obs.loc[2024], obs.loc[2025])


if __name__ == "__main__":
    main()
