#!/usr/bin/env bash
# Visites du site par jour, depuis le Mac (docs/deploiement.md) :
#
#     deploy/stats.sh root@<adresse>
#
# Lit les journaux de nginx sur le serveur (14 jours), sans rien y écrire ni
# installer. Seuls des totaux reviennent : aucune adresse IP ne quitte le
# serveur. Les totaux quotidiens s'ajoutent à data/stats/visites.csv ; à lancer
# au moins tous les 14 jours pour ne pas avoir de trou.
#
# Un visiteur est un couple adresse IP et navigateur qui a exécuté la page
# (/api/config), hors robots déclarés : ordre de grandeur, vos visites comprises.
# « résultats » : ceux qui ont affiché une saison (/api/days).

set -euo pipefail

HOTE="${1:?usage : stats.sh root@<adresse>}"
DEPOT="$(cd "$(dirname "$0")/.." && pwd)"
HISTORIQUE="$DEPOT/data/stats/visites.csv"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

ssh -o ConnectTimeout=10 "$HOTE" "nice python3 -I -" >"$TMP/totaux.json" <<'SERVEUR'
import collections, datetime, glob, gzip, json, re

LIGNE = re.compile(r'(\S+) \S+ \S+ \[([^:]+):[^\]]*\] "(\S+) (\S+)[^"]*" (\d+) \S+ "([^"]*)" "([^"]*)"')
ROBOT = re.compile(r"bot|crawl|spider|curl|python|wget|scan|headless|http|go-|monitor|preview|facebookexternal|whatsapp", re.I)
jours = collections.defaultdict(lambda: {"requetes": 0, "visiteurs": set(), "resultats": set(), "series": 0})
referents = collections.defaultdict(set)
fichiers = glob.glob("/var/log/nginx/access.log*")
if not fichiers:
    raise SystemExit("Aucun journal lisible dans /var/log/nginx")
for nom in fichiers:
    with (gzip.open if nom.endswith(".gz") else open)(nom, "rt", errors="replace") as journal:
        for texte in journal:
            m = LIGNE.match(texte)
            if not m:
                continue
            ip, jour, _, url, statut, referent, agent = m.groups()
            jour = jours[datetime.datetime.strptime(jour, "%d/%b/%Y").date().isoformat()]
            jour["requetes"] += 1
            if ROBOT.search(agent) or agent in ("-", "Mozilla/5.0") or statut not in ("200", "304"):
                continue
            qui, chemin = (ip, agent), url.split("?")[0]
            if chemin == "/api/config":
                jour["visiteurs"].add(qui)
            elif chemin == "/api/days":
                jour["resultats"].add(qui)
                jour["series"] += 1
            site = re.match(r"https?://([\w.-]+)", referent)
            if site and "meteo2100" not in site[1] and not re.fullmatch(r"[\d.]+", site[1]):
                referents[site[1]].add(qui)
vus = set().union(*(j["visiteurs"] for j in jours.values()))
print(json.dumps({
    "jours": {d: {k: len(v) if isinstance(v, set) else v for k, v in j.items()} for d, j in jours.items()},
    # Seulement les visiteurs qui ont exécuté la page : écarte le spam de référents.
    "referents": {s: len(q & vus) for s, q in referents.items() if q & vus},
    "distincts": len(vus),
}))
SERVEUR

python3 -I - "$TMP/totaux.json" "$HISTORIQUE" <<'MAC'
import csv, json, os, pathlib, sys

CHAMPS = ["jour", "visiteurs", "resultats", "series", "requetes"]
lu = json.load(open(sys.argv[1]))
fichier = pathlib.Path(sys.argv[2])
histoire = {}
if fichier.exists():
    with fichier.open(newline="") as f:
        histoire = {r["jour"]: {k: int(r[k]) for k in CHAMPS[1:]} for r in csv.DictReader(f)}
for jour, totaux in lu["jours"].items():
    # Un jour ne fait que croître : un journal tronqué n'efface pas un total complet.
    if jour not in histoire or totaux["requetes"] >= histoire[jour]["requetes"]:
        histoire[jour] = {k: totaux[k] for k in CHAMPS[1:]}
fichier.parent.mkdir(parents=True, exist_ok=True)
neuf = fichier.with_suffix(".tmp")
with neuf.open("w", newline="") as f:
    sortie = csv.DictWriter(f, CHAMPS)
    sortie.writeheader()
    sortie.writerows({"jour": j, **histoire[j]} for j in sorted(histoire))
os.replace(neuf, fichier)

print(f"{'jour':<12}{'visiteurs':>10}{'résultats':>11}{'séries':>8}")
for jour in sorted(histoire)[-30:]:
    t = histoire[jour]
    print(f"{jour:<12}{t['visiteurs']:>10}{t['resultats']:>11}{t['series']:>8}  {'#' * min(t['visiteurs'], 60)}")
print(f"\nVisiteurs distincts, journaux du serveur : {lu['distincts']}")
print("Venus de : " + (", ".join(f"{s} ({n})" for s, n in sorted(lu["referents"].items(), key=lambda x: -x[1])[:10]) or "aucun site"))
print(f"Historique : {len(histoire)} jours dans {fichier}")
MAC
