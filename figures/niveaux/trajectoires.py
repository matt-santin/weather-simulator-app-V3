"""Trajectoires de l'Europe d'après l'Atlas du GIEC AR6 (CMIP6), par scénario et selon le niveau mondial.

    ~/Projets_data/VirtualEnv/weather_simulator_v2/bin/python figures/niveaux/trajectoires.py

Europe : régions AR6 NEU, WCE, EEU, MED (terres) pondérées comme figures/niveaux/repartition.py. Monde : terres et
mers. Écarts à 1850-1900 pour chaque modèle (un membre par modèle, celui de data/atlas), puis médiane des modèles
et fourchette 17-83 % (fourchette « probable » du GIEC).

A : Europe, moyenne glissante 20 ans centrée, par scénario ; E-OBS (écart à 1976-2005, ramené à 1850-1900 par
    l'écart médian des modèles entre ces deux périodes), moyenne annuelle et glissante 20 ans.
B : monde, même calcul, sans observations ; repères aux niveaux mondiaux.
Politiques actuelles (GIEC AR6 GT3, résumé pour décideurs B.1.1 : politiques en place fin 2020, 3,2 [2,2 à 3,5] °C
en 2100, confiance moyenne) : un point et sa fourchette en 2100, pas une courbe, le GIEC ne donnant que cette valeur ;
en Europe, converti par la droite Europe = a x monde + b ajustée sur les médianes des modèles (2015-2090, tous
scénarios).

Écrit figures/niveaux/trajectoires.png et trajectoires.csv (médiane et fourchette par année, zone et scénario).
Version publique (20/12/2026) pour la page de documentation : web/static/img/doc_trajectoires.webp, mêmes courbes,
scénarios nommés par leurs émissions comme sur le site, sans nombre de modèles ni note de méthode (la page la
donne).
"""
import sys
import warnings
from pathlib import Path as P

import io

import matplotlib
from PIL import Image

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

ROOT = P(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "figures" / "climat"))
import retard_europe as R  # noqa: E402

warnings.filterwarnings("ignore")
W = pd.Series({"NEU": 0.34, "WCE": 0.41, "EEU": 0.04, "MED": 0.21})
SCENARIOS = {"ssp126": ("SSP1-2.6", "#1d4e89"), "ssp245": ("SSP2-4.5", "#5aa6c9"),
             "ssp370": ("SSP3-7.0", "#e08a2b"), "ssp585": ("SSP5-8.5", "#a3201b")}
NIVEAUX = [1.5, 2.0, 2.5, 3.0, 3.5, 4.0]
FEN = 20
POLITIQUES = (3.2, 2.2, 3.5)  # GIEC AR6 GT3, SPM B.1.1 : médiane et fourchette en 2100, monde
OUT = ROOT / "figures" / "niveaux"
PUBLIC = ROOT / "web" / "static" / "img" / "doc_trajectoires.webp"
EMISSIONS = {"ssp126": "Émissions faibles", "ssp245": "Émissions intermédiaires", "ssp370": "Émissions élevées",
             "ssp585": "Émissions très élevées"}


def webp(fig, path):
    """Une figure en webp sans perte (texte net, fichier léger)."""
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=150)
    Image.open(buf).save(path, "WEBP", lossless=True, method=6)


def series():
    """{scénario: DataFrame (année x modèle)} pour l'Europe et le monde, écarts à 1850-1900."""
    eu, mo = {}, {}
    for scen in SCENARIOS:
        modeles = sorted({f.name.split("_")[1] for f in (R.ATLAS / "CMIP6_tas_land").glob(f"CMIP6_*_{scen}_*.csv")})
        e, m = {}, {}
        for nom in modeles:
            s = R.serie_atlas(nom, scen)
            a = s - s.loc[1850:1900].mean()
            e[nom] = (a[list(W.index)] * W).sum(1)
            m[nom] = a.world
        eu[scen], mo[scen] = pd.DataFrame(e), pd.DataFrame(m)
    return eu, mo


def observe(eu):
    df = pd.read_csv(ROOT / "figures/climat/retard_europe_series.csv", header=[0, 1], index_col=0)
    df.index = df.index.astype(int)
    obs = sum(df[(z, "eobs")] * w for z, w in W.items())
    obs = obs - obs.loc[1976:2005].mean()
    hist = eu["ssp585"]
    decal = hist.loc[1976:2005].mean().median()  # 1850-1900 -> 1976-2005, médiane des modèles
    return obs + decal, decal


def panneau(ax, data, titre, zone, public=False):
    """Médiane et fourchette 17-83 % par scénario, historique en gris ; renvoie le tableau."""
    rows = []
    for scen, (nom, c) in SCENARIOS.items():
        g = data[scen].rolling(FEN, center=True).mean()
        med, lo, hi = g.median(1), g.quantile(0.17, axis=1), g.quantile(0.83, axis=1)
        futur = med.index >= 2005
        ax.fill_between(med.index[futur], lo[futur], hi[futur], color=c, alpha=0.15, lw=0)
        ax.plot(med.index[futur], med[futur], color=c, lw=2,
                label=EMISSIONS[scen] if public else f"{nom} ({data[scen].shape[1]} modèles)")
        rows.append(pd.DataFrame({"zone": zone, "scenario": scen, "mediane": med, "p17": lo, "p83": hi}).dropna())
    g = data["ssp585"].rolling(FEN, center=True).mean()
    hist = g.index < 2015
    ax.plot(g.index[hist], g.median(1)[hist], color="0.3", lw=2,
            label="Passé simulé (médiane des modèles)" if public else "Historique (médiane)")
    ax.axhline(0, color="0.6", lw=0.6)
    ax.set_xlim(1950, 2100)
    ax.set_xlabel("Année (moyenne sur 20 ans)" if public else "Année (centre de la moyenne glissante de 20 ans)")
    ax.set_ylabel(f"Réchauffement {zone} par rapport à 1850-1900 (°C)")
    ax.set_title(titre)
    ax.grid(alpha=0.3)
    return pd.concat(rows)


def politiques(ax, valeurs, texte):
    """Le point des politiques actuelles en 2100 et sa fourchette."""
    med, lo, hi = valeurs
    ax.errorbar([2100], [med], yerr=[[med - lo], [hi - med]], fmt="D", color="#6a3d9a", ms=7, capsize=4, lw=1.6,
                label=texte, zorder=5, clip_on=False)


def main():
    eu, mo = series()
    obs, decal = observe(eu)
    # Europe en fonction du monde : droite sur les médianes 20 ans des modèles, 2015-2090, tous scénarios.
    x = np.concatenate([mo[s].rolling(FEN, center=True).mean().median(1).loc[2015:2090].values for s in SCENARIOS])
    y = np.concatenate([eu[s].rolling(FEN, center=True).mean().median(1).loc[2015:2090].values for s in SCENARIOS])
    pente, origine = np.polyfit(x, y, 1)
    europe = tuple(pente * v + origine for v in POLITIQUES)
    print(f"Europe = {pente:.3f} x monde + {origine:.3f} ; politiques actuelles en Europe : "
          f"{europe[0]:.2f} [{europe[1]:.2f}-{europe[2]:.2f}]")
    fig, (a, b) = plt.subplots(1, 2, figsize=(14, 6.2), sharey=True)

    ta = panneau(a, eu, "A. Europe : réchauffement par scénario", "de l'Europe")
    a.set_xlim(1950, 2103)
    a.plot(obs.index, obs, color="k", lw=0.8, alpha=0.5, label="E-OBS, annuel")
    a.plot(obs.index, obs.rolling(FEN, center=True).mean(), color="k", lw=2.2, label="E-OBS, moyenne 20 ans")
    politiques(a, europe, "Politiques actuelles en 2100 (GIEC, converti)")
    a.legend(loc="upper left", fontsize=9)

    tb = panneau(b, mo, "B. Monde : réchauffement par scénario", "mondial")
    b.yaxis.set_tick_params(labelleft=True)
    for g in NIVEAUX:
        b.axhline(g, color="0.75", lw=0.7, ls="--")
        b.text(1952, g, f"+{g:g}".replace(".", ","), va="center", fontsize=8, color="0.4",
               bbox=dict(fc="white", ec="none", pad=1))
    politiques(b, POLITIQUES, "Politiques actuelles en 2100 (GIEC GT3)")
    b.legend(loc="upper left", fontsize=9, bbox_to_anchor=(0.06, 1))

    fig.text(0.01, 0.01, "Source : Atlas du GIEC AR6 (IPCC-WG1/Atlas), CMIP6, un membre par modèle ; Europe = régions "
             "NEU, WCE, EEU, MED (terres) pondérées ; monde = terres et mers.\nMédiane et fourchette 17-83 % des "
             "modèles. E-OBS ramené à 1850-1900 par l'écart médian des modèles 1850-1900 / 1976-2005 "
             f"(+{decal:.2f} °C).".replace(f"{decal:.2f}", f"{decal:.2f}".replace(".", ",")) +
             "\nPolitiques actuelles : GIEC AR6 GT3, résumé pour décideurs B.1.1 (politiques en place fin 2020), "
             "valeur en 2100 seulement ; Europe convertie par la relation Europe/monde des modèles "
             + f"(Europe = {pente:.2f} × monde {origine:+.2f}).".replace(".", ",")[:-1] + ".",
             fontsize=7.5, color="0.35")
    b.set_xlim(1950, 2103)
    fig.tight_layout(rect=(0, 0.07, 1, 1))
    fig.savefig(OUT / "trajectoires.png", dpi=150)

    publique(eu, mo, obs, europe)

    tab = pd.concat([ta, tb]).rename_axis("annee")
    tab.to_csv(OUT / "trajectoires.csv", float_format="%.3f")
    print("Médiane [17-83 %] (°C / 1850-1900), moyenne 20 ans centrée")
    for an in (2030, 2050, 2070, 2090):
        for zone, t in (("Europe", ta), ("Monde ", tb)):
            lig = [f"{SCENARIOS[s][0]} {r.mediane:.2f} [{r.p17:.2f}-{r.p83:.2f}]"
                   for s in SCENARIOS for _, r in t[(t.scenario == s) & (t.index == an)].iterrows()]
            print(f"  {an} {zone} : " + " ; ".join(lig))


def publique(eu, mo, obs, europe):
    """La figure de la page de documentation : les mêmes deux panneaux, lisibles sans la méthode."""
    fig, (a, b) = plt.subplots(1, 2, figsize=(10.5, 5.2), sharey=True)
    panneau(a, eu, "Europe", "de l'Europe", public=True)
    a.plot(obs.index, obs.rolling(FEN, center=True).mean(), color="k", lw=2.2, label="Observé (moyenne sur 20 ans)")
    politiques(a, europe, "Politiques actuelles, en 2100")
    a.legend(loc="upper left", fontsize=9.5, frameon=False)
    panneau(b, mo, "Monde", "mondial", public=True)
    b.yaxis.set_tick_params(labelleft=True)
    for g in NIVEAUX:
        b.axhline(g, color="0.75", lw=0.7, ls="--")
        b.text(1952, g, f"+{g:g} °C".replace(".", ","), va="center", fontsize=8.5, color="0.35",
               bbox=dict(fc="white", ec="none", pad=1))
    politiques(b, POLITIQUES, "Politiques actuelles, en 2100")
    for ax in (a, b):
        ax.set_xlim(1950, 2103)
        ax.title.set_fontsize(13)
        ax.yaxis.set_major_formatter(lambda v, _: f"{v:+.0f}".replace("+0", "0"))
    fig.tight_layout()
    webp(fig, PUBLIC)
    plt.close(fig)
    print(f"écrit {PUBLIC.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
