"""Schéma du couple modèle global / modèle régional, pour la documentation (22/12/2026).

    ~/Projets_data/VirtualEnv/weather_simulator_v2/bin/python figures/niveaux/doc_modeles.py

Écrit web/static/img/doc_modeles.webp : température moyenne de juillet 2050 (SSP3-7.0, brute, non corrigée)
1. sur la Terre, vue du modèle global MPI-ESM1-2-HR (mailles d'environ 100 km), avec le domaine européen ;
2. sur l'Europe, vue du modèle régional ICON-CLM (EUR-12, 0,11°), sur sa grille à pôle tourné ;
3. sur les Alpes, les deux modèles côte à côte, chacun avec son propre trait de côte (sftlf à 50 %).

Données dans data/cordex/schema (PROVENANCE.md) : quelques dizaines de Mo, une seule année.
"""
import io
from pathlib import Path as P

import contourpy
import matplotlib.pyplot as plt
import numpy as np
import xarray as xr
from matplotlib.colors import BoundaryNorm
from PIL import Image

ROOT = P(__file__).resolve().parents[2]
D = ROOT / "data" / "cordex" / "schema"
IMG = ROOT / "web" / "static" / "img"
G_TAS = D / "tas_Amon_MPI-ESM1-2-HR_ssp370_r1i1p1f1_gn_205001-205412.nc"
G_MASK = D / "sftlf_fx_MPI-ESM1-2-HR_historical_r1i1p1f1_gn.nc"
R_TAS = D / "tas_EUR-12_MPI-ESM1-2-HR_ssp370_r1i1p1f1_CLMcom-DWD_ICON-CLM-202407-1-1_v1-r1_mon_205001-205012.nc"
R_MASK = D / "sftlf_EUR-12_MPI-ESM1-2-HR_ssp370_r1i1p1f1_CLMcom-DWD_ICON-CLM-202407-1-1_v1-r1_fx.nc"

MOIS = "2050-07"
LON0, LAT0 = 10.0, 30.0           # centre de la Terre vue de l'espace
ALPES = (4.5, 16.5, 43.0, 48.6)   # lon min, lon max, lat min, lat max du zoom
VILLES = {"Lyon": (4.84, 45.76), "Milan": (9.19, 45.46), "Munich": (11.58, 48.14)}
ENCRE, GRIS = "#222222", "#8a8a8a"
BORNES = np.arange(-10, 37.5, 2.5)
CMAP = plt.get_cmap("RdYlBu_r", len(BORNES) + 1)
NORM = BoundaryNorm(BORNES, CMAP.N, extend="both")


def webp(fig, nom):
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=150)
    plt.close(fig)
    Image.open(buf).save(IMG / nom, "WEBP", quality=88)
    print("Écrit", IMG / nom)


def ortho(lon, lat):
    """Projection orthographique centrée sur (LON0, LAT0) : x, y et visibilité."""
    lon, lat = np.radians(lon - LON0), np.radians(lat)
    p0 = np.radians(LAT0)
    x = np.cos(lat) * np.sin(lon)
    y = np.cos(p0) * np.sin(lat) - np.sin(p0) * np.cos(lat) * np.cos(lon)
    vu = np.sin(p0) * np.sin(lat) + np.cos(p0) * np.cos(lat) * np.cos(lon) > 0
    return x, y, vu


def tourne(lon, lat, plon, plat):
    """Géographique vers pôle tourné (vérifié contre lat, lon et rlat, rlon du fichier, écart < 1e-5°)."""
    lon, lat = np.radians(lon), np.radians(lat)
    x, y, z = np.cos(lat) * np.cos(lon), np.cos(lat) * np.sin(lon), np.sin(lat)
    a, b = np.radians(plon), np.radians(90 - plat)
    x1, y1 = x * np.cos(a) + y * np.sin(a), -x * np.sin(a) + y * np.cos(a)
    x2, z2 = x1 * np.cos(b) - z * np.sin(b), x1 * np.sin(b) + z * np.cos(b)
    return np.degrees(np.arctan2(-y1, -x2)), np.degrees(np.arcsin(z2))


def bords(c):
    """Bords des mailles à partir de leurs centres (1D)."""
    m = (c[1:] + c[:-1]) / 2
    return np.concatenate([[c[0] - (m[0] - c[0])], m, [c[-1] + (c[-1] - m[-1])]])


def cotes(x, y, masque):
    """Traits de côte : isoligne 50 % de la fraction de terre."""
    return contourpy.contour_generator(x, y, masque).lines(50.0)


def globe(ax, g, gm, cadre):
    lon = np.concatenate([g.lon.values, [360.0]])
    val = np.concatenate([g.values, g.values[:, :1]], axis=1)
    lonb = bords(lon)
    latb = np.clip(bords(g.lat.values), -90, 90)
    LO, LA = np.meshgrid(lonb, latb)
    x, y, vu = ortho(LO, LA)
    cache = ~(vu[:-1, :-1] & vu[1:, :-1] & vu[:-1, 1:] & vu[1:, 1:])
    ax.pcolormesh(x, y, np.ma.masked_array(val, cache), cmap=CMAP, norm=NORM, shading="flat",
                  edgecolors="face", linewidth=0.05, rasterized=True)
    mval = np.concatenate([gm.values, gm.values[:, :1]], axis=1)
    for trait in cotes(*np.meshgrid(lon, g.lat.values), mval):
        tx, ty, tv = ortho(trait[:, 0], trait[:, 1])
        tx, ty = np.where(tv, tx, np.nan), np.where(tv, ty, np.nan)
        ax.plot(tx, ty, color=ENCRE, lw=0.45)
    t = np.linspace(0, 2 * np.pi, 400)
    ax.plot(np.cos(t), np.sin(t), color=GRIS, lw=0.8)
    cx, cy, _ = ortho(*cadre)
    ax.plot(cx, cy, color=ENCRE, lw=1.4)
    ax.set_xlim(-1.03, 1.03)
    ax.set_ylim(-1.03, 1.03)


def europe(ax, r, rm, plon, plat):
    rlonb, rlatb = bords(r.rlon.values), bords(r.rlat.values)
    ax.pcolormesh(rlonb, rlatb, r.values, cmap=CMAP, norm=NORM, shading="flat", rasterized=True)
    for trait in cotes(*np.meshgrid(r.rlon.values, r.rlat.values), rm.values):
        ax.plot(trait[:, 0], trait[:, 1], color=ENCRE, lw=0.35)
    lo0, lo1, la0, la1 = ALPES
    s = np.linspace(0, 1, 50)
    blon = np.concatenate([lo0 + (lo1 - lo0) * s, np.full(50, lo1), lo1 - (lo1 - lo0) * s, np.full(50, lo0)])
    blat = np.concatenate([np.full(50, la0), la0 + (la1 - la0) * s, np.full(50, la1), la1 - (la1 - la0) * s])
    bx, by = tourne(blon, blat, plon, plat)
    ax.plot(bx, by, color=ENCRE, lw=1.2)
    ax.set_xlim(rlonb[0], rlonb[-1])
    ax.set_ylim(rlatb[0], rlatb[-1])


def zoom(ax, x, y, val, traits, titre):
    lo0, lo1, la0, la1 = ALPES
    ax.pcolormesh(x, y, val, cmap=CMAP, norm=NORM, shading="flat", edgecolors="face", linewidth=0.05,
                  rasterized=True)
    for trait in traits:
        ax.plot(trait[:, 0], trait[:, 1], color=ENCRE, lw=0.6)
    for nom, (vx, vy) in VILLES.items():
        ax.plot(vx, vy, "o", ms=4, mfc="white", mec=ENCRE, mew=1)
        ax.annotate(nom, (vx, vy), xytext=(4, 3), textcoords="offset points", fontsize=8, color=ENCRE)
    ax.set_xlim(lo0, lo1)
    ax.set_ylim(la0, la1)
    ax.set_aspect(1 / np.cos(np.radians((la0 + la1) / 2)))
    ax.set_title(titre, fontsize=9.5, color=ENCRE, loc="left")


def main():
    g = xr.open_dataset(G_TAS).tas.sel(time=MOIS).squeeze() - 273.15
    gm = xr.open_dataset(G_MASK).sftlf
    rd = xr.open_dataset(R_TAS)
    r = rd.tas.sel(time=MOIS).squeeze() - 273.15
    rm = xr.open_dataset(R_MASK).sftlf
    assert rm.shape == r.shape
    plat = float(rd.crs.attrs["grid_north_pole_latitude"])
    plon = float(rd.crs.attrs["grid_north_pole_longitude"])
    print("Mailles du modèle global :", g.shape, "pas", float(g.lon[1] - g.lon[0]), "° en longitude")
    print("Mailles du modèle régional :", r.shape, "pas", float(rd.rlon[1] - rd.rlon[0]), "°")

    # Contour du domaine régional, en géographique, pour la Terre.
    la, lo = rd.lat.values, rd.lon.values
    cadre = (np.concatenate([lo[0], lo[:, -1], lo[-1, ::-1], lo[::-1, 0]]),
             np.concatenate([la[0], la[:, -1], la[-1, ::-1], la[::-1, 0]]))

    fig = plt.figure(figsize=(10.5, 9.6))
    gs = fig.add_gridspec(2, 2, height_ratios=[1, 0.78], hspace=0.22, wspace=0.08,
                          left=0.03, right=0.97, top=0.95, bottom=0.11)
    a1, a2 = fig.add_subplot(gs[0, 0]), fig.add_subplot(gs[0, 1])
    a3, a4 = fig.add_subplot(gs[1, 0]), fig.add_subplot(gs[1, 1])

    globe(a1, g, gm, cadre)
    a1.set_aspect("equal")
    a1.set_title("1. Le modèle global : toute la Terre, mailles d'environ 100 km", fontsize=9.5, color=ENCRE,
                 loc="left")
    europe(a2, r, rm, plon, plat)
    a2.set_aspect("equal")
    a2.set_title("2. Le modèle régional : l'Europe, mailles de 12 km", fontsize=9.5, color=ENCRE, loc="left")

    # Zoom : modèle global sur sa grille, modèle régional sur ses mailles en géographique.
    lon = g.lon.values
    gx, gy = bords(lon), np.clip(bords(g.lat.values), -90, 90)
    zoom(a3, gx, gy, g.values, cotes(*np.meshgrid(lon, g.lat.values), gm.values),
         "3. Les Alpes, vues par le modèle global")
    vb = rd.vertices_lon.values if "vertices_lon" in rd else None
    if vb is not None:
        # Coins des mailles : sommets partagés (coin 0 de chaque maille, plus la dernière ligne et colonne).
        clon = np.empty((la.shape[0] + 1, la.shape[1] + 1))
        clat = np.empty_like(clon)
        vlo, vla = rd.vertices_lon.values, rd.vertices_lat.values
        clon[:-1, :-1], clat[:-1, :-1] = vlo[..., 0], vla[..., 0]
        clon[:-1, -1], clat[:-1, -1] = vlo[:, -1, 1], vla[:, -1, 1]
        clon[-1, :-1], clat[-1, :-1] = vlo[-1, :, 3], vla[-1, :, 3]
        clon[-1, -1], clat[-1, -1] = vlo[-1, -1, 2], vla[-1, -1, 2]
    rtraits = cotes(lo, la, rm.values)
    zoom(a4, clon, clat, r.values, rtraits, "4. Les Alpes, vues par le modèle régional")
    for a in (a1, a2, a3, a4):
        a.set_xticks([])
        a.set_yticks([])
        for s in a.spines.values():
            s.set_color("#cccccc")
    a1.axis("off")

    cax = fig.add_axes([0.2, 0.05, 0.6, 0.017])
    cb = fig.colorbar(plt.cm.ScalarMappable(norm=NORM, cmap=CMAP), cax=cax, orientation="horizontal",
                      ticks=np.arange(-10, 36, 5))
    cb.set_label("Température moyenne de juillet 2050 (°C), une simulation brute, avant correction",
                 fontsize=8.5, color=ENCRE)
    cb.ax.tick_params(labelsize=8, colors=ENCRE)
    cb.outline.set_visible(False)

    # Moyenne sur le zoom, pour le texte.
    lo0, lo1, la0, la1 = ALPES
    gz = g.sel(lon=slice(lo0, lo1), lat=slice(la0, la1))
    rz = r.where((lo > lo0) & (lo < lo1) & (la > la0) & (la < la1))
    print("Zoom : mailles du global", gz.size, ", du régional", int(rz.count()))
    print("Zoom : extrêmes global %.1f à %.1f °C, régional %.1f à %.1f °C"
          % (float(gz.min()), float(gz.max()), float(rz.min()), float(rz.max())))
    webp(fig, "doc_modeles.webp")


if __name__ == "__main__":
    main()
