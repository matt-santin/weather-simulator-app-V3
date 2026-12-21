"""Données du graphe de la page d'accueil (17/12/2026, maquette) : l'Europe observée et les quatre scénarios.

    ~/Projets_data/VirtualEnv/weather_simulator_v2/bin/python figures/niveaux/accueil_graphe.py

Axe vertical : réchauffement de l'Europe (régions AR6 NEU, WCE, EEU, MED pondérées comme
figures/niveaux/repartition.py) par rapport à 1850-1900.
  - Observé, 1970-2025 : température annuelle du stockage du site (groupe era5 de data/serve/point.zarr, mailles
    E-OBS ; contrôlée contre la série E-OBS de figures/climat/retard_europe_series.csv), écart à 1976-2005, plus
    le décalage 1850-1900 -> 1976-2005 de MPI-ESM1-2-HR (celui des cibles des niveaux, repartition.py).
  - Scénarios : Atlas du GIEC AR6, CMIP6, un membre par modèle, écart de chaque modèle à 1850-1900, niveau de
    chaque année par régression locale sur 21 ans (repartition.niveau_local, comme les années du site), médiane
    et fourchette 17-83 % des modèles ; historique (médiane des modèles SSP5-8.5) avant 2015.
  - Bandes : les crans du site (src/app/niveaux.csv, groupes.py), cible européenne ± 0,35 K, coupée à mi-chemin de
    la cible voisine (20/12/2026), sur le même axe ; années où la médiane de chaque scénario y est.
  - Dates (20/12/2026) : pour chaque niveau mondial et chaque scénario, première année où la médiane des modèles
    atteint le niveau, sur la température mondiale (terres et mers) de chaque modèle, écart à 1850-1900, niveau de
    chaque année par la même régression locale sur 21 ans ; null si la médiane ne l'atteint pas avant 2100. C'est la
    date que le site annonce pour un niveau (web/static/js/kinds.js, levelYears).
  - Correspondance monde : niveau européen médian au premier passage du monde à +1, +1,5 ... +4 °C.
  - Points du futur (18/12/2026) : sur chaque courbe, chaque année de 2026 à 2100 (2050 pour SSP1-2.6, dont le
    plateau reprendrait les mêmes années) reçoit une année servie d'un climat du site (src/app/niveaux.csv) dont
    le niveau (repartition.niveau_local) est le plus proche de la médiane, à TOLERANCE près, sans réemploi sur
    une courbe ; hauteur : sa température annuelle (écart à 1976-2005 du modèle, plus le décalage). Pas de point
    là où aucune année ne convient (fin de SSP5-8.5 : le modèle n'y monte pas).

Écrit web/static/geo/trajectoires.json.
"""
import json
import sys
from pathlib import Path as P

import numpy as np
import pandas as pd
import zarr

ROOT = P(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "figures" / "niveaux"))
sys.path.insert(0, str(ROOT / "figures" / "climat"))
import groupes as G  # noqa: E402
import repartition as RP  # noqa: E402
import retard_europe as R  # noqa: E402

W = RP.W
SCENARIOS = ["ssp126", "ssp245", "ssp370", "ssp585"]
DEMI = RP.DEMI
OUT = ROOT / "web" / "static" / "geo" / "trajectoires.json"
NIVEAUX = ROOT / "src" / "app" / "niveaux.csv"
TOLERANCE = 0.1
FIN = {"ssp126": 2050}
DECALAGE = {"ssp370": 0, "ssp585": 400}  # années servies (store.py, SHIFT)


def points(sc, decal):
    """{scénario: {years, values, served, ids}} : les années du modèle placées sur chaque courbe."""
    mod, _ = RP.modele()
    clim = pd.read_csv(NIVEAUX)[["id", "scenario", "annee"]]
    pool = clim.merge(mod, on=["scenario", "annee"])
    out = {}
    for scen, d in sc.items():
        med = d.median(1).loc[2026:FIN.get(scen, 2100)] - decal
        libres = set(pool.index)
        r = {"years": [], "values": [], "served": [], "ids": []}
        for an, v in med.items():
            if not libres:
                break
            i = min(libres, key=lambda j: abs(pool.niveau[j] - v))
            if abs(pool.niveau[i] - v) > TOLERANCE:
                continue
            libres.discard(i)
            r["years"].append(int(an))
            r["values"].append(round(float(pool.anomalie[i] + decal), 3))
            r["served"].append(int(pool.annee[i] + DECALAGE[pool.scenario[i]]))
            r["ids"].append(pool.id[i])
        out[scen] = r
        print(f"  points {scen} : {len(r['years'])} ({r['years'][0]}-{r['years'][-1]})")
    return out


def observe():
    """Europe annuelle 1970-2025, écart à 1976-2005, des mailles E-OBS du stockage du site."""
    g = zarr.open_group(ROOT / "data" / "serve" / "point.zarr", mode="r")
    lat, lon = g["latitude"][:], g["longitude"][:]
    LON, LAT = np.meshgrid(lon, lat)
    ok = g["eobs"][:] == 1
    polys = R.polygones()
    zones = {z: R.masque(polys[z], LAT, LON) & ok for z in W.index}
    tas = g["era5"]["tas"]
    jours = pd.to_datetime(g["era5"]["time"][:], unit="D", origin="1970-01-01")
    ans = jours.year.values
    somme = {z: np.zeros(ans.max() - ans.min() + 1) for z in W.index}
    nombre = {z: np.zeros_like(somme[z]) for z in W.index}
    for i in range(0, len(lat), 8):
        if not ok[i:i + 8].any():
            continue
        x = tas[:, i:i + 8, :].astype("float64")
        bad = x == tas.attrs["_FillValue"]
        x *= tas.attrs["scale_factor"]
        x[bad] = np.nan
        annuel = np.stack([np.nanmean(x[ans == y], 0) for y in range(ans.min(), ans.max() + 1)])
        for z in W.index:
            m = zones[z][i:i + 8]
            if m.any():
                v = annuel[:, m]
                somme[z] += np.nansum(v, 1)
                nombre[z] += np.isfinite(v).sum(1)
    years = np.arange(ans.min(), ans.max() + 1)
    eu = sum((pd.Series(somme[z] / nombre[z], index=years)) * w for z, w in W.items())
    eu = eu.loc[1970:2025]
    # Contrôle contre la série E-OBS du cache (1976-2025).
    df = pd.read_csv(ROOT / "figures/climat/retard_europe_series.csv", header=[0, 1], index_col=0)
    df.index = df.index.astype(int)
    cache = sum(df[(z, "eobs")] * w for z, w in W.items())
    commun = cache.index.intersection(eu.index)
    ecart = (eu.loc[commun] - eu.loc[1976:2005].mean()) - (cache.loc[commun] - cache.loc[1976:2005].mean())
    print(f"Contrôle observé : écart au cache E-OBS {commun.min()}-{commun.max()}, max {ecart.abs().max():.3f} K")
    return eu - eu.loc[1976:2005].mean()


def scenarios():
    """{scénario: DataFrame (année, modèle)} : niveau européen / 1850-1900, régression locale 21 ans."""
    out = {}
    for scen in SCENARIOS:
        modeles = sorted({f.name.split("_")[1] for f in (R.ATLAS / "CMIP6_tas_land").glob(f"CMIP6_*_{scen}_*.csv")})
        cols = {}
        for mo in modeles:
            s = R.serie_atlas(mo, scen)
            a = s - s.loc[1850:1900].mean()
            eu = (a[list(W.index)] * W).sum(1).loc[1950:2100]
            cols[mo] = RP.niveau_local(eu)
        out[scen] = pd.DataFrame(cols)
    return out


def dates():
    """{niveau mondial: {scénario: première année où la médiane des modèles l'atteint, ou None}}."""
    out = {}
    for scen in SCENARIOS:
        modeles = sorted({f.name.split("_")[1] for f in (R.ATLAS / "CMIP6_tas_land").glob(f"CMIP6_*_{scen}_*.csv")})
        cols = {}
        for mo in modeles:
            s = R.serie_atlas(mo, scen)
            a = (s.world - s.world.loc[1850:1900].mean()).loc[1950:2100]
            cols[mo] = RP.niveau_local(a)
        med = pd.DataFrame(cols).median(1).loc[2015:2100]
        for g in [1.5, *G.NIVEAUX]:
            atteint = med.index[med >= g]
            out.setdefault(g, {})[scen] = int(atteint[0]) if len(atteint) else None
    return out


def morceaux(annees, trou=5, court=3):
    """Les années où la médiane est dans la bande, en morceaux [début, fin] : deux morceaux séparés de moins de
    `trou` ans sont réunis (la médiane frôle la limite), un morceau de moins de `court` ans est écarté (sauf s'il
    touche 2100)."""
    out = []
    for y in annees:
        if out and y - out[-1][1] <= trou:
            out[-1][1] = y
        else:
            out.append([y, y])
    return [m for m in out if m[1] - m[0] + 1 >= court or m[1] == 2100]


def main():
    ref, decal = RP.references()
    obs = observe() + decal
    sc = scenarios()
    print(f"Décalage 1850-1900 -> 1976-2005 (MPI-ESM1-2-HR) : {decal:+.2f} K")

    def resume(d):
        return {"median": d.median(1).round(3).tolist(), "low": d.quantile(0.17, axis=1).round(3).tolist(),
                "high": d.quantile(0.83, axis=1).round(3).tolist()}

    years = list(range(1950, 2101))
    hist = sc["ssp585"].loc[1950:2014]
    data = {
        "source": "figures/niveaux/accueil_graphe.py",
        "observed": {"years": obs.index.tolist(), "values": obs.round(3).tolist()},
        "historical": {"years": list(range(1950, 2015)), **resume(hist)},
        "scenarios": {},
        "world": [{"world": g, "europe": round(float(ref.loc[g, "europe"] + decal), 3)} for g in ref.index],
        "bands": [],
        "future": points(sc, decal),
    }
    for scen, d in sc.items():
        f = d.loc[2015:2100]
        data["scenarios"][scen] = {"years": list(range(2015, 2101)), "models": d.shape[1], **resume(f)}

    actuel = float(obs.loc[2016:2025].mean())
    cible = lambda g: float(ref.loc[g, "europe"] + decal)  # noqa: E731
    # Les crans du curseur (groupes.py) : une année va à la cible la plus proche, à G.LARGE au plus ; une bande
    # s'arrête donc à mi-chemin de sa voisine.
    centres = [("actuel", actuel), *((G.IDS[f"+{g:g}"], cible(g)) for g in G.NIVEAUX)]
    bandes = []
    for k, (id_, c) in enumerate(centres):
        bas = c - G.LARGE if k == 0 else max(c - G.LARGE, (centres[k - 1][1] + c) / 2)
        haut = c + G.LARGE if k == len(centres) - 1 else min(c + G.LARGE, (c + centres[k + 1][1]) / 2)
        bandes.append((id_, bas, haut))
    quand_monde = dates()
    data["dates"] = {G.IDS[f"+{g:g}"]: quand_monde[g] for g in G.NIVEAUX}
    for g, d in quand_monde.items():
        print(f"  monde +{g:g} °C atteint (médiane) : " + " ; ".join(f"{s} {y or 'non'}" for s, y in d.items()))
    for id_, bas, haut in bandes:
        quand = {}
        for scen, d in sc.items():
            med = d.median(1).loc[2015:2100]
            dans = med[(med >= bas) & ((med < haut) if haut is not None else True)].index.tolist()
            quand[scen] = morceaux(dans)
        data["bands"].append({"id": id_, "low": round(bas, 3), "high": None if haut is None else round(haut, 3),
                              "years": quand})
        print(f"  {id_:6s} {bas:.2f} à {'...' if haut is None else f'{haut:.2f}'} : "
              + " ; ".join(f"{s} {v}" if v else f"{s} jamais" for s, v in quand.items()))
    OUT.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")))
    print(f"Écrit {OUT}, {OUT.stat().st_size // 1024} ko ; observé 2016-2025 {actuel:.2f} (Europe / 1850-1900)")
    del years


if __name__ == "__main__":
    main()
