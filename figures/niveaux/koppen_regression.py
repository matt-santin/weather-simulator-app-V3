"""Cartes de Köppen par régression sur le niveau européen, et leurs contrôles (17/12/2026, essai).

    caffeinate -i ~/Projets_data/VirtualEnv/weather_simulator_v2/bin/python figures/niveaux/koppen_regression.py

Pour chaque maille et chaque mois, sur les 211 années du modèle (historique 1976-2014, SSP3-7.0 et SSP5-8.5
2015-2100), dont le niveau européen x est celui de figures/niveaux/repartition.py (régression locale 21 ans) :
  - température moyenne mensuelle T = a + b x (moindres carrés) ;
  - pluie mensuelle P = exp(a + b x) (régression de Poisson, lien log : évolution en pourcentage, jamais négative,
    les mois sans pluie admis).
On lit T et P au niveau européen de chaque cran du curseur (monde +1,6 à +4,0 °C, médiane CMIP6 de l'Atlas du
GIEC, interpolée), puis on classe comme src/store/koppen.py (température de la maille de 0,1°, pluie de la maille
de 0,25° la plus proche ; maille de 0,25° seule là où il n'y a pas de maille fine, sur terre).

Contrôles, aux crans +2,0, +2,6 et +3,2 °C, en part des mailles de terre de même classe :
  - régression contre moyenne des 30 années les plus proches (et des 20, méthode actuelle du site) ;
  - droite contre courbe du second degré (T et log P) ;
  - droite ajustée sur historique + SSP3-7.0 contre historique + SSP5-8.5 ;
et, sur tous les crans, les retours en arrière (une maille reprend une classe quittée) : régression contre 20 ans.

Écrit dans data/niveaux/koppen_regression/ : koppen_w16.png ... koppen_w40.png (même codage que
web/static/geo), meta.json, controles.txt, controles.png (cartes des désaccords). Ne touche pas au site.
"""
import json
import sys
import time
from calendar import monthrange
from datetime import date
from pathlib import Path as P

import matplotlib
import numpy as np
import zarr
from PIL import Image

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = P(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "figures" / "niveaux"))
import repartition as RP  # noqa: E402
from src.store import koppen as K  # noqa: E402
from src.store.outlines import BOX  # noqa: E402

OUT = ROOT / "data" / "niveaux" / "koppen_regression"
CRANS = np.round(np.arange(1.6, 4.0 + 1e-9, 0.2), 1)
CONTROLES = [2.0, 2.6, 3.2]
BANDE = 2  # lignes lues à la fois : les blocs des stockages (toute la période, 2 x 2 mailles)
METHODES = ["lin", "quad", "s370", "s585", "n30", "n20"]


# --- les années ----------------------------------------------------------------------------------------------

def annees():
    """(store, première année, dernière année) à lire, et la table des années : source, année, niveau."""
    cand, _ = RP.modele()
    rows = []
    for r in cand.itertuples():
        store = "point585" if r.scenario == "ssp585" else "point"
        rows.append((store, r.scenario, int(r.annee), float(r.niveau)))
    return rows


def cibles():
    ref, _ = RP.references()
    monde, europe = np.array(ref.index), ref.europe.values
    return {g: float(np.interp(g, monde, europe)) for g in CRANS}


# --- lecture : moyennes mensuelles de chaque année -----------------------------------------------------------

class Lecteur:
    """Moyennes mensuelles par année d'une variable, sur une bande de lignes, pour une liste d'années."""

    def __init__(self, store: P, groupe: str):
        g = zarr.open_group(store, mode="r")[groupe]
        self.g = g
        self.debut = K.origin(g["time"])
        self.n = g["time"].shape[0]

    def mensuel(self, nom: str, rows: slice, cols: slice, ans: list[int]) -> np.ndarray:
        """(len(ans), 12, lignes, colonnes) float64, NaN sans valeur."""
        a = self.g[nom]
        brut = a[:, rows, cols]
        ok = brut != a.attrs["_FillValue"]
        val = np.where(ok, brut.astype("float32") * a.attrs["scale_factor"], 0.0)
        # Bornes de chaque mois de chaque année demandée, en jours depuis le début du stockage.
        out = np.full((len(ans), 12) + brut.shape[1:], np.nan)
        for i, y in enumerate(ans):
            for m in range(12):
                k0 = (date(y, m + 1, 1) - self.debut).days
                k1 = k0 + monthrange(y, m + 1)[1]
                c = ok[k0:k1].sum(0)
                with np.errstate(invalid="ignore", divide="ignore"):
                    out[i, m] = np.where(c > 0, val[k0:k1].sum(0, dtype="float64") / np.maximum(c, 1), np.nan)
        return out


def jours(ans):
    return np.array([[monthrange(y, m)[1] for m in range(1, 13)] for y in ans], dtype=float)


# --- ajustements ---------------------------------------------------------------------------------------------

def plan(x, degre):
    return np.vstack([x ** k for k in range(degre + 1)]).T  # (n, p)


def moindres_carres(D, Y):
    """Y (n, M) -> coefficients (p, M)."""
    return np.linalg.lstsq(D, Y, rcond=None)[0]


def poisson(D, Y, iterations=12):
    """Régression de Poisson, lien log, colonne par colonne : Y (n, M) >= 0 -> coefficients (p, M), NaN si Y nul."""
    n, M = Y.shape
    p = D.shape[1]
    moy = Y.mean(0)
    beta = np.zeros((p, M))
    beta[0] = np.log(np.maximum(moy, 1e-6))
    for _ in range(iterations):
        eta = D @ beta
        mu = np.exp(np.clip(eta, -30, 30))
        z = eta + (Y - mu) / mu
        A = np.einsum("np,nm,nq->mpq", D, mu, D)
        b = np.einsum("np,nm->mp", D, mu * z)
        beta = np.linalg.solve(A + 1e-9 * np.eye(p), b[..., None])[..., 0].T
    beta[:, moy <= 0] = np.nan
    return beta


def lire_t(coef, x, degre):
    return (plan(np.array([x]), degre) @ coef)[0]


def lire_p(coef, x, degre):
    v = np.exp((plan(np.array([x]), degre) @ np.nan_to_num(coef, nan=-50.0))[0])
    return np.where(np.isnan(coef[0]), 0.0, v)


def champs(T, Pm, table, cible):
    """{méthode: {cran: (T (12, ...), P (12, ...))}} à partir des moyennes par année T, Pm (n, 12, ...)."""
    n = T.shape[0]
    forme = T.shape[1:]
    x = np.array([r[3] for r in table])
    scen = np.array([r[1] for r in table])
    Tf, Pf = T.reshape(n, -1), Pm.reshape(n, -1)
    # Les NaN (mailles hors domaine) : remplacés par 0, la classe y est mise à 0 ensuite.
    trou = np.isnan(Tf).any(0) | np.isnan(Pf).any(0)
    Tf, Pf = np.where(np.isnan(Tf), 0.0, Tf), np.where(np.isnan(Pf), 0.0, Pf)
    out = {m: {} for m in METHODES}

    def ajuste(masque, degre):
        D = plan(x[masque], degre)
        return moindres_carres(D, Tf[masque]), poisson(D, Pf[masque]), degre

    fits = {"lin": ajuste(np.ones(n, bool), 1), "quad": ajuste(np.ones(n, bool), 2),
            "s370": ajuste(scen != "ssp585", 1), "s585": ajuste(scen != "ssp370", 1)}
    for g, c in cible.items():
        for m, (ct, cp, d) in fits.items():
            if m != "lin" and g not in CONTROLES:
                continue
            t, p = lire_t(ct, c, d), lire_p(cp, c, d)
            t[trou], p[trou] = np.nan, np.nan
            out[m][g] = (t.reshape(forme), p.reshape(forme))
        if g in CONTROLES:
            for m, N in (("n30", 30), ("n20", 20)):
                sel = np.argsort(np.abs(x - c))[:N]
                t, p = Tf[sel].mean(0), Pf[sel].mean(0)
                t[trou], p[trou] = np.nan, np.nan
                out[m][g] = (t.reshape(forme), p.reshape(forme))
    return out


# --- la carte entière ------------------------------------------------------------------------------------------

def main():
    t0 = time.time()
    OUT.mkdir(parents=True, exist_ok=True)
    table = annees()
    cible = cibles()
    print(f"{len(table)} années ; cibles Europe : " + ", ".join(f"+{g:g}:{c:.2f}" for g, c in cible.items()), flush=True)
    par_store = {s: [r[2] for r in table if r[0] == s] for s in ("point", "point585")}
    ordre = [(s, y) for s in ("point", "point585") for y in par_store[s]]
    rang = {key: i for i, key in enumerate(ordre)}
    table = sorted(table, key=lambda r: rang[(r[0], r[2])])

    point = zarr.open_group(K.POINT, mode="r")
    lat, lon = point["latitude"][:], point["longitude"][:]
    lat10, lon10 = point["latitude010"][:], point["longitude010"][:]
    fine = point["domain010"][:].astype(bool)
    land = zarr.open_group(K.MAP, mode="r")["land"][:].astype(bool)
    r0 = int(np.argmin(np.abs(lat10 - BOX["north"])))
    r1 = int(np.argmin(np.abs(lat10 - BOX["south"]))) + 1
    c0 = int(np.argmin(np.abs(lon10 - BOX["west"])))
    c1 = int(np.argmin(np.abs(lon10 - BOX["east"]))) + 1
    rows, cols = r1 - r0, c1 - c0
    ci = np.clip(np.rint((lat[0] - lat10[r0:r1]) / 0.25).astype(int), 0, lat.size - 1)
    cj = np.clip(np.rint((lon10[c0:c1] - lon[0]) / 0.25).astype(int), 0, lon.size - 1)
    cr = slice(int(ci.min()), int(ci.max()) + 1)
    cc = slice(int(cj.min()), int(cj.max()) + 1)
    crows, ccols = cr.stop - cr.start, cc.stop - cc.start

    lect = {(s, grp): Lecteur(K.STORES["ssp370" if s == "point" else "ssp585"], grp)
            for s in ("point", "point585") for grp in ("cordex", "cordex010")}
    nj = jours([r[2] for r in table])  # (n, 12)

    def par_annee(grp, nom, rws, cls):
        return np.concatenate([lect[(s, grp)].mensuel(nom, rws, cls, par_store[s]) for s in ("point", "point585")])

    # 1. La grille de 0,25° : pluie partout, température des mailles sans maille fine.
    print("Grille de 0,25° ...", flush=True)
    Pc = {m: {} for m in METHODES}
    Tc = {m: {} for m in METHODES}
    for r in range(cr.start, cr.stop, BANDE):
        b = slice(r, min(r + BANDE, cr.stop))
        T = par_annee("cordex", "tas", b, cc)
        Pm = par_annee("cordex", "pr", b, cc) * nj[:, :, None, None]
        for m, d in champs(T, Pm, table, cible).items():
            for g, (t, p) in d.items():
                Pc[m].setdefault(g, np.full((12, crows, ccols), np.nan))[:, b.start - cr.start:b.stop - cr.start] = p
                Tc[m].setdefault(g, np.full((12, crows, ccols), np.nan))[:, b.start - cr.start:b.stop - cr.start] = t
        if (r - cr.start) % 20 == 0:
            print(f"  lignes {b.stop - cr.start}/{crows}, {time.time() - t0:.0f} s", flush=True)

    # 2. La grille de 0,1° : température de la maille, pluie de la maille de 0,25° la plus proche.
    print("Grille de 0,1° ...", flush=True)
    cartes = {m: {g: np.zeros((rows, cols), np.uint8) for g in Pc[m]} for m in METHODES}
    for r in range(r0 - r0 % BANDE, r1, BANDE):
        b = slice(max(r, r0), min(r + BANDE, r1))
        if not fine[b, c0:c1].any():
            continue
        T = par_annee("cordex010", "tas", b, slice(c0, c1))
        Pm = np.zeros_like(T)  # la pluie n'est pas ajustée ici : prise de la grille de 0,25°
        d = champs(T, Pm + 1.0, table, cible)  # (pluie fictive : seule la température sert)
        ii = ci[b.start - r0:b.stop - r0, None] - cr.start
        jj = cj[None, :] - cc.start
        for m in METHODES:
            for g, (t, _) in d[m].items():
                p = Pc[m][g][:, ii, jj]
                cl = K.classes(np.nan_to_num(t, nan=0.0), np.nan_to_num(p, nan=0.0))
                cl[np.isnan(t).any(0) | np.isnan(p).any(0)] = 0
                cartes[m][g][b.start - r0:b.stop - r0] = cl
        if (r - r0) % 40 == 0:
            print(f"  lignes {b.stop - r0}/{rows}, {time.time() - t0:.0f} s", flush=True)

    # Sans maille fine : la classe de 0,25°, sur terre.
    hors = ~fine[r0:r1, c0:c1]
    trous = hors & land[ci[:, None], cj[None, :]]
    for m in METHODES:
        for g in cartes[m]:
            grosse = K.classes(np.nan_to_num(Tc[m][g]), np.nan_to_num(Pc[m][g]))
            grosse[np.isnan(Tc[m][g]).any(0) | np.isnan(Pc[m][g]).any(0)] = 0
            cartes[m][g][hors] = 0
            cartes[m][g][trous] = grosse[ci[:, None] - cr.start, cj[None, :] - cc.start][trous]

    # 3. Écrire les cartes de la régression.
    meta = {"north": float(lat10[r0]), "west": float(lon10[c0]), "step": 0.1, "rows": rows, "cols": cols,
            "codes": K.CODES, "source": "figures/niveaux/koppen_regression.py", "periods": []}
    for g in CRANS:
        nom = f"koppen_w{round(g * 10)}.png"
        Image.fromarray(cartes["lin"][g], mode="L").save(OUT / nom, optimize=True)
        meta["periods"].append({"label": f"w{round(g * 10)}", "file": nom, "origin": "simulated", "world": float(g),
                                "europe": round(cible[g], 3), "method": "regression"})
    (OUT / "meta.json").write_text(json.dumps(meta, ensure_ascii=False))

    # 4. Contrôles.
    terre = cartes["lin"][CRANS[0]] > 0
    lignes = [f"Contrôles ({terre.sum()} mailles de terre), part des mailles de même classe que la régression :"]
    for g in CONTROLES:
        ref = cartes["lin"][g]
        acc = {m: (cartes[m][g][terre] == ref[terre]).mean() for m in METHODES if m != "lin"}
        lignes.append(f"  +{g:.1f} : " + " ; ".join(f"{m} {v:.1%}" for m, v in acc.items())
                      + f" ; s370 contre s585 {(cartes['s370'][g][terre] == cartes['s585'][g][terre]).mean():.1%}")
    # Retours en arrière le long du curseur : régression, et 20 ans (cartes du site, web/static/geo).
    pile = np.array([cartes["lin"][g][terre] for g in CRANS[CRANS <= 3.8]])
    site = np.array([np.array(Image.open(ROOT / "web/static/geo" / f"koppen_w{round(g * 10)}.png"))[terre]
                     for g in CRANS[CRANS <= 3.8]])

    def retours(p):
        r = np.zeros(p.shape[1], int)
        for k in range(2, len(p)):
            vu = (p[:k - 1] == p[k]).any(0)
            r += (p[k] != p[k - 1]) & vu
        return r

    for nom, p in (("régression", pile), ("20 ans (site)", site)):
        ch = (np.diff(p, axis=0) != 0).sum(0)
        rt = retours(p)
        lignes.append(f"  {nom} de +1,6 à +3,8 °C : {ch.mean():.2f} changements par maille, "
                      f"{(rt > 0).mean():.1%} des mailles avec un retour en arrière")
    texte = "\n".join(lignes)
    print(texte)
    (OUT / "controles.txt").write_text(texte + "\n")

    # Cartes des désaccords.
    fig, axes = plt.subplots(len(CONTROLES), 4, figsize=(18, 4.2 * len(CONTROLES)))
    titres = {"n30": "30 années les plus proches", "n20": "20 années (site)", "quad": "second degré",
              "s585": "SSP3-7.0 contre SSP5-8.5"}
    for i, g in enumerate(CONTROLES):
        for j, m in enumerate(["n30", "n20", "quad", "s585"]):
            a = cartes["s370"][g] if m == "s585" else cartes["lin"][g]
            diff = np.where(~terre, np.nan, (cartes[m][g] != a).astype(float))
            ax = axes[i, j]
            ax.imshow(diff, cmap=matplotlib.colors.ListedColormap(["#e8e4dc", "#c0392b"]), interpolation="nearest")
            ax.set_title(f"+{g:.1f} °C : {titres[m]} ({np.nanmean(diff):.1%} différent)".replace(".", ",", 1),
                         fontsize=9)
            ax.set_xticks([])
            ax.set_yticks([])
    fig.suptitle("En rouge : mailles dont la classe diffère de la régression (droite, deux scénarios)", fontsize=11)
    fig.tight_layout()
    fig.savefig(OUT / "controles.png", dpi=90)
    print(f"Écrit {OUT}, {time.time() - t0:.0f} s")


if __name__ == "__main__":
    main()
