"""Niveaux de réchauffement : quelles années du modèle tombent dans chaque niveau ?

    ~/Projets_data/VirtualEnv/weather_simulator_v2/bin/python figures/niveaux/repartition.py

Classement sur l'Europe (régions AR6 NEU, WCE, EEU, MED pondérées par les mailles E-OBS, comme
figures/climat/calendrier_tracc.py), affichage en niveau mondial.

Référence : pour chaque niveau mondial (+1 à +4 °C par rapport à 1850-1900), réchauffement de l'Europe au premier
passage du monde à ce niveau, médiane des modèles CMIP6 de l'Atlas du GIEC AR6 (moyennes glissantes 20 ans
centrées), sous SSP3-7.0 et sous SSP5-8.5 ; ramené à 1976-2005 par MPI-ESM1-2-HR. Retenu : SSP3-7.0 si au moins
15 modèles franchissent le niveau, sinon SSP5-8.5.

Modèle : MPI-ESM1-2-HR / ICON-CLM brut, tas annuelle (cache figures/climat/retard_europe_series.csv), écart à
1976-2005. Niveau d'une année = régression linéaire locale sur 21 ans centrés (fenêtre tronquée aux bords :
sans biais sur une tendance, contrairement à une moyenne tronquée). Une année appartient au groupe d'un niveau si
son niveau est à ±DEMI de la référence ; sa propre anomalie n'intervient pas (variabilité conservée).
Candidats : historique 1976-2014 (une fois), SSP3-7.0 et SSP5-8.5 2015-2100.

Écrit figures/niveaux/repartition.csv (une ligne par année candidate et par niveau), repartition.png, et affiche
les tableaux.
"""
import sys
import warnings
from pathlib import Path as P

import numpy as np
import pandas as pd

ROOT = P(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "figures" / "climat"))
import retard_europe as R  # noqa: E402

warnings.filterwarnings("ignore")
W = pd.Series({"NEU": 0.34, "WCE": 0.41, "EEU": 0.04, "MED": 0.21})
MONDE = [1.0, 1.5, 2.0, 2.5, 3.0, 3.5, 4.0]
TRACC = {1.5: 2030, 2.0: 2050, 3.0: 2100}
DEMI = 0.25
MIN_MODELES = 15
OUT = ROOT / "figures" / "niveaux"


def references():
    """DataFrame indexé par niveau mondial : médiane, p17, p83 Europe (K / 1976-2005), modèles, année médiane."""
    gcm = R.serie_atlas("MPI-ESM1-2-HR", "ssp370")
    decal = ((gcm.loc[1976:2005, list(W.index)].mean() - gcm.loc[1850:1900, list(W.index)].mean()) * W).sum()
    lignes = []
    for scen in ["ssp370", "ssp585"]:
        modeles = sorted({f.name.split("_")[1] for f in (R.ATLAS / "CMIP6_tas_land").glob(f"CMIP6_*_{scen}_*.csv")})
        for mo in modeles:
            s = R.serie_atlas(mo, scen)
            a = s - s.loc[1850:1900].mean()
            eu = (a[list(W.index)] * W).sum(1).rolling(20, center=True).mean()
            mw = a.world.rolling(20, center=True).mean()
            for g in MONDE:
                idx = mw.index[mw >= g]
                if len(idx):
                    lignes.append({"scenario": scen, "modele": mo, "monde": g, "annee": idx[0],
                                   "europe": eu.loc[idx[0]] - decal})
    d = pd.DataFrame(lignes)
    out = []
    for g in MONDE:
        par = {}
        for scen in ["ssp370", "ssp585"]:
            x = d[(d.scenario == scen) & (d.monde == g)]
            par[scen] = x
        scen = "ssp370" if len(par["ssp370"]) >= MIN_MODELES else "ssp585"
        x = par[scen]
        out.append({"monde": g, "scenario_ref": scen, "modeles": len(x),
                    "modeles_ssp370": len(par["ssp370"]), "modeles_ssp585": len(par["ssp585"]),
                    "europe": x.europe.median(), "p17": x.europe.quantile(0.17), "p83": x.europe.quantile(0.83),
                    "europe_ssp585": par["ssp585"].europe.median(),
                    "annee_mediane": x.annee.median(), "tracc": TRACC.get(g, np.nan)})
    return pd.DataFrame(out).set_index("monde"), decal


def niveau_local(s, demi=10):
    """Régression linéaire locale sur 2*demi+1 ans centrés, évaluée à l'année (fenêtre tronquée aux bords)."""
    x = s.index.values.astype(float)
    y = s.values
    out = np.empty(len(y))
    for i in range(len(y)):
        lo, hi = max(0, i - demi), min(len(y), i + demi + 1)
        p = np.polyfit(x[lo:hi], y[lo:hi], 1)
        out[i] = np.polyval(p, x[i])
    return pd.Series(out, index=s.index)


def modele():
    df = pd.read_csv(ROOT / "figures/climat/retard_europe_series.csv", header=[0, 1], index_col=0)
    df.index = df.index.astype(int)
    eu = {c: sum(df[(z, c)] * w for z, w in W.items()) for c in ["ssp370", "ssp585", "eobs"]}
    lignes = []
    for scen in ["ssp370", "ssp585"]:
        a = eu[scen] - eu[scen].loc[1976:2005].mean()
        niv = niveau_local(a)
        for y in a.index:
            if y <= 2014 and scen == "ssp585":
                continue  # historique compté une fois (niveau pris avec la suite SSP3-7.0)
            lignes.append({"scenario": "historical" if y <= 2014 else scen, "annee": y,
                           "anomalie": a.loc[y], "niveau": niv.loc[y]})
    obs = eu["eobs"] - eu["eobs"].loc[1976:2005].mean()
    return pd.DataFrame(lignes), obs


def main():
    ref, decal = references()
    cand, obs = modele()
    print(f"Europe, écart à 1976-2005 (décalage 1850-1900 -> 1976-2005 de MPI-ESM1-2-HR : {decal:.2f} K)")
    print(f"Observé E-OBS 2016-2025 : {obs.loc[2016:2025].mean():+.2f} K\n")
    print("Référence CMIP6 (Atlas) : Europe au premier passage du monde au niveau")
    with pd.option_context("display.width", 200, "display.float_format", "{:.2f}".format):
        print(ref.to_string())

    rows = []
    for g, r in ref.iterrows():
        m = cand[(cand.niveau - r.europe).abs() <= DEMI].copy()
        m["monde"] = g
        m["cible"] = r.europe
        rows.append(m)
    grp = pd.concat(rows)
    grp.round(3).to_csv(OUT / "repartition.csv", index=False)

    print(f"\nGroupes : niveau de l'année du modèle à ±{DEMI} K de la référence")
    lignes = []
    for g, r in ref.iterrows():
        m = grp[grp.monde == g]
        d = {"monde": f"+{g}", "europe": round(r.europe, 2), "total": len(m)}
        for s in ["historical", "ssp370", "ssp585"]:
            x = m[m.scenario == s].annee
            d[s] = f"{len(x)} ({x.min()}-{x.max()})" if len(x) else "0"
        e = m.anomalie - m.niveau
        d["écart-type an/niveau"] = round(e.std(), 2) if len(m) > 1 else np.nan
        d["plus froide"] = round(m.anomalie.min(), 2) if len(m) else np.nan
        d["plus chaude"] = round(m.anomalie.max(), 2) if len(m) else np.nan
        lignes.append(d)
    with pd.option_context("display.width", 250):
        print(pd.DataFrame(lignes).to_string(index=False))

    maxi = cand.groupby("scenario").niveau.max()
    print(f"\nNiveau maximal atteint (Europe) : SSP3-7.0 {maxi['ssp370']:+.2f} K, SSP5-8.5 {maxi['ssp585']:+.2f} K")
    tracer(ref, cand, grp, obs)


def tracer(ref, cand, grp, obs):
    import matplotlib.pyplot as plt

    INK, MUTED, GRID = "#0b0b0b", "#52514e", "#e5e4e0"
    COUL = {"historical": "#8a8985", "ssp370": "#00b894", "ssp585": "#f47230"}
    NOM = {"historical": "Historique", "ssp370": "SSP3-7.0", "ssp585": "SSP5-8.5"}
    fig, (ax, bx) = plt.subplots(1, 2, figsize=(16, 7.5), gridspec_kw={"width_ratios": [1.5, 1], "wspace": 0.25})

    for g, r in ref.iterrows():
        ax.axhspan(r.europe - DEMI, r.europe + DEMI, color="#f1f0ec", zorder=0)
        lab = f"monde +{g:g} °C" + (f" (TRACC {int(r.tracc)})" if np.isfinite(r.tracc) else "")
        ax.text(1977, r.europe, lab, va="center", fontsize=8, color=MUTED)
    for s in ["historical", "ssp370", "ssp585"]:
        x = cand[cand.scenario == s]
        ax.scatter(x.annee, x.anomalie, s=10, color=COUL[s], alpha=0.45, lw=0)
        ax.plot(x.annee, x.niveau, color=COUL[s], lw=2, label=f"{NOM[s]} (niveau, régression 21 ans)")
    ax.plot(obs.index, obs, color="#257de0", lw=1, alpha=0.8, label="Observé E-OBS (année)")
    ax.set_xlim(1975, 2102)
    ax.set_ylabel("Europe, tas annuelle, écart à 1976-2005 (K)", color=MUTED)
    ax.set_title("Niveau européen des années de MPI / ICON et bandes des niveaux mondiaux (±0,25 K)",
                 loc="left", fontsize=11, color=INK)
    ax.legend(frameon=False, fontsize=8, loc="lower right")

    niveaux = list(ref.index)
    for k, g in enumerate(niveaux):
        m = grp[grp.monde == g]
        for s in ["historical", "ssp370", "ssp585"]:
            x = m[m.scenario == s]
            dy = {"historical": 0, "ssp370": -0.12, "ssp585": 0.12}[s]
            bx.scatter(x.annee, np.full(len(x), k + dy), s=14, color=COUL[s], lw=0)
        bx.text(2103, k, f"{len(m)}", va="center", fontsize=9, color=INK)
    bx.set_yticks(range(len(niveaux)), [f"+{g:g}" for g in niveaux])
    bx.set_ylabel("Niveau mondial (°C / 1850-1900)", color=MUTED)
    bx.set_xlim(1975, 2110)
    bx.set_title("Années candidates par niveau (nombre à droite)", loc="left", fontsize=11, color=INK)
    for a in (ax, bx):
        a.grid(axis="y", color=GRID, lw=0.8)
        a.spines[["top", "right"]].set_visible(False)
        a.tick_params(colors=MUTED, labelsize=8)
    fig.savefig(OUT / "repartition.png", dpi=130, bbox_inches="tight")


if __name__ == "__main__":
    main()
