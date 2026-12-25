# Déploiement

Le site en ligne : une instance Scaleway (Paris), Ubuntu 24.04, les stockages sur un volume Block attaché. nginx reçoit les visiteurs (HTTPS, limites par adresse IP) et transmet à uvicorn, qui lit les stockages. Choix du 25/11/2026 : Scaleway, données sur disque ; l'Object Storage est gardé pour le passage au monde. Domaines (26/11/2026, achetés chez Scaleway) : `meteo2100.fr`, adresse principale ; `meteo2100.eu` et les `www.` redirigent vers elle (301, même chemin).

| Fichier | Rôle |
|---|---|
| `deploy/preparer_serveur.sh` | prépare une instance neuve, une seule fois (système, pare-feu, utilisateur `meteo`, Python 3.14, service, nginx) |
| `deploy/meteo2100.service` | service systemd : uvicorn, 2 processus, relancé s'il s'arrête |
| `deploy/nginx.conf`, `deploy/nginx_proxy.conf` | nginx devant uvicorn, limites de requêtes |
| `deploy/envoyer.sh` | envoie le code (dernier commit) et les données depuis le Mac, puis relance |
| `deploy/maintenance.html` | page d'attente, affichée par nginx quand le site est arrêté |
| `deploy/stats.sh` | visites par jour, tirées du journal de nginx |
| `web/pages/legal.html` | mentions légales, `/mentions-legales` |

## Sur le serveur

```
/srv/meteo2100/app       code (src, web, deploy, requirements-server.txt)
/srv/meteo2100/venv      Python 3.14 et dépendances
/srv/meteo2100/python    Python installé par uv
/srv/meteo2100/data      volume Block monté ; WSA_DATA pointe ici
    serve/                 les quatre stockages, places.tsv, geocode.sqlite : ce que lit le site
    serve.next/            envoi en cours (deploy/envoyer.sh donnees)
/srv/meteo2100/maintenance   page d'attente
/root/avant_v3           configuration de nginx et du service avant la V3
```

La V3 est en ligne depuis le 23/12/2026. `serve` reprend `data/serve_v3` : `point.zarr`, `map.zarr`, `point585.zarr`, `map585.zarr`, `places.tsv`, `geocode.sqlite`, soit 81,6 Go (« Passage à la V3 », plus bas) ; il reste 11 Go libres sur le volume.

Le fichier nginx du serveur (`/etc/nginx/sites-available/meteo2100`) est complété par certbot (HTTPS) et a été modifié à la main : ne pas l'écraser avec `deploy/nginx.conf`, y reporter les changements.

## Étapes, la première fois

1. **Console Scaleway** (à faire par le propriétaire du compte) :
   - clé ssh du Mac (`~/.ssh/id_ed25519.pub`) dans Projet, Clés SSH ;
   - instance DEV1-S, Paris, Ubuntu 24.04, IPv4 flexible ;
   - volume Block de 100 Go attaché à l'instance (82 Go de données, et de la place pour les fichiers changés d'une mise à jour) ;
   - alerte de consommation sur le compte.
2. **Monter le volume** (en root sur le serveur ; `mkfs` efface le disque désigné : vérifier avec `lsblk` que c'est bien le volume vide de 100 Go) :
   ```
   lsblk
   mkfs.ext4 -L donnees /dev/sdX
   mkdir -p /srv/meteo2100/data
   echo 'LABEL=donnees /srv/meteo2100/data ext4 defaults,nofail 0 2' >> /etc/fstab
   mount -a && df -h /srv/meteo2100/data
   ```
3. **Préparer le serveur**, depuis le Mac :
   ```
   scp -r deploy root@<adresse>:/root/
   ssh root@<adresse> bash /root/deploy/preparer_serveur.sh meteo2100.fr meteo2100.eu
   ```
4. **Envoyer le site**, depuis le Mac (les données ont pris de 27 min à 10 h selon la connexion ; une coupure se rattrape en relançant) :
   ```
   deploy/envoyer.sh meteo@<adresse> tout
   ```
   Le site est alors visible à `http://<adresse>`.
5. **Domaines** : dans la console Scaleway (Domains & DNS), enregistrements A de `meteo2100.fr`, `www.meteo2100.fr`, `meteo2100.eu` et `www.meteo2100.eu` vers l'adresse IPv4. Une fois pris en compte (`dig +short meteo2100.fr`, de même pour les trois autres) :
   ```
   ssh root@<adresse> certbot --nginx --redirect -d meteo2100.fr -d www.meteo2100.fr -d meteo2100.eu -d www.meteo2100.eu
   ```
   certbot ajoute le HTTPS à nginx, redirige http vers https et renouvelle seul.

## Mises à jour

- Code : commit, puis `deploy/envoyer.sh meteo@<adresse> code`.
- Données : `data/serve_v3` et `data/niveaux` ne sont plus sur le Mac (« Où sont les données »), les recopier d'abord du LaCie. Reconstruire `data/serve` ou `data/niveaux` sur le Mac, supprimer dans `data/serve_v3` les tableaux changés, relancer `python -m src.store.slim`, puis `deploy/envoyer.sh meteo@<adresse> donnees`. Seuls les fichiers changés passent ; le site sert l'ancienne version jusqu'à la bascule. Une reconstruction complète change tous les fichiers et demande deux fois la place : agrandir le volume avant, ou supprimer `serve` (site arrêté pendant l'envoi).

## Arrêter

- Le site seulement : `ssh root@<adresse> systemctl stop meteo2100` (`start` pour le relancer).
- Tout : supprimer l'instance, le volume et l'IP dans la console Scaleway. Une instance éteinte n'est plus facturée pour le calcul, mais le volume et l'IP le restent. Rien n'est perdu : le code est sur GitHub, les données sur le LaCie.

## Où sont les données (25/12/2026)

| Données | Serveur | LaCie | Mac |
|---|---|---|---|
| `serve_v3` (V3 en ligne) | oui | oui | non |
| `niveaux` (SSP5-8.5 d'origine) | non | oui | non |
| `serve` (stockages d'origine, V2) | non | oui | oui |

Sauvegarde du LaCie : dossier `meteo2100_sauvegarde_20261223` ; `data/`, 161 428 fichiers relus et comparés (MD5, `md5.txt`), et le code avec son historique git (`code_V2.tar`, `code_V3.tar`). Une fois `serve` supprimé du Mac, c'est la seule copie de `serve` et de `niveaux`.

Deux disques externes s'appellent « LaCie » : l'archive (4 To, exFAT) et le disque Time Machine (2 To, APFS). La sauvegarde est sur l'archive.

Le site local lit par défaut `data/serve` et `data/niveaux` : il ne marche plus depuis la suppression de `niveaux`. Soit recopier `niveaux` du LaCie dans `data/`, soit lire `serve_v3` sur le LaCie avec `WSA_STORE`, `WSA_MAP_STORE`, `WSA_STORE585` et `WSA_MAP_STORE585` (et `WSA_PLACES`, `WSA_GEOCODE` quand `serve` sera supprimé).

## Passage à la V3 (décennies), 23/12/2026

La V3 (`docs/application.md`, sections 28 et 29) lit deux stockages de plus, SSP5-8.5. Tels quels, les stockages pèsent 128 Go, plus que le volume. `src/store/slim.py` en écrit des copies allégées dans `data/serve_v3`, 81,6 Go :

- pas de 0,1 °C (Tx et Tn), 1 % (nébulosité, humidité), 0,1 m/s (vent) ; température moyenne, pluie, rayonnement, pression et eau du sol inchangés ;
- séries de la simulation à partir de 1990 (SSP3-7.0) et 2026 (SSP5-8.5) ;
- sans la pression au niveau de la mer de `point.zarr` et `point585.zarr`, jamais lue.

La température moyenne et le rayonnement gardent leur pas d'origine : à 0,1 °C, un jour à 0,46 °C voyait sa neige comptée en pluie, et l'eau du sol d'un lieu pouvait s'écarter de 80 points pendant quelques jours ; à 1 W/m², elle s'écartait de 40 points près du cercle polaire en décembre et janvier.

Écarts mesurés avec le code du site, toutes les années servies, 60 lieux (1 500 pour l'eau du sol) :

| Grandeur | Écart entre stockages allégés et d'origine |
|---|---|
| Type de ciel | 0,5 à 0,6 % des jours changent de classe ; ciel clair -0,3 point, couvert +0,3 point |
| Jours à 25, 30 et 35 °C ou plus | +0,2 à +0,6 % |
| Jours de gel (Tn ≤ 0 °C) | +0,6 à +0,9 % |
| Neige au sol | aucun |
| Eau du sol | 0,02 point en moyenne, 1 point au plus |
| Classe de Köppen des décennies | aucun changement (180 diagrammes) |
| Étés frais, normaux, chauds | 0,1 % des années reclassées |
| Cartes de l'été (3 années) | identiques, sauf la nébulosité (0,5 point au plus) |

L'ancienne et la nouvelle version ne tiennent pas ensemble sur le volume. Le site étant peu visité, les données ont été remplacées sur place, site arrêté pendant l'envoi, plutôt que sur un second volume payant :

1. comparer (MD5) les données du serveur à celles du Mac, pour pouvoir y revenir ;
2. en root : page d'attente (`deploy/maintenance.html`, `error_page` de `deploy/nginx.conf`), nouveau `meteo2100.service`, puis `systemctl stop meteo2100` ;
3. supprimer `/srv/meteo2100/data/serve` ;
4. depuis le Mac, sur `main` : `deploy/envoyer.sh meteo@<adresse> tout`, qui relance le site à la fin ; après une coupure, relancer la même commande.

Déroulé du 23/12/2026 : envoi en 27 min (environ 60 Mo/s, trois `rsync` en parallèle, contre 2 Mo/s le 05/12/2026), V3 en ligne à 11 h 36. Contrôles : même nombre de fichiers sur le serveur et le Mac, 79 requêtes sans erreur et réponses identiques à celles de la V3 locale, 0,34 s en médiane et 3,3 s au plus ; mémoire du serveur entre 790 et 980 Mo sur 1 960.

Retour à la V2 (site arrêté, `serve` du serveur supprimé avant l'envoi) : repère git `v2-en-ligne` (commit 6cc6be1, le code en ligne jusqu'au 23/12/2026) et `data/serve` du Mac, ou sa copie du LaCie (`meteo2100_sauvegarde_20261223`), sans `era5/psl` ni `cordex/psl` de `point.zarr`. Son renvoi prend d'une demi-heure à une dizaine d'heures selon la connexion. L'ancienne configuration est dans `/root/avant_v3`.

## Limites et journal

- nginx : API 10 appels par seconde et par adresse IP (rafale de 40), cartes 2 par seconde (rafale de 12), 20 connexions à la fois ; au-delà, réponse 429.
- Journal des visites : celui de nginx (`/var/log/nginx/access.log`), un fichier par jour, 14 jours, comme le disent les mentions légales. uvicorn n'en écrit pas.
- Statistiques de visites : `deploy/stats.sh root@<adresse>`, depuis le Mac. Lit ce journal, affiche visiteurs et résultats par jour et ajoute les totaux quotidiens, sans adresse IP, à `data/stats/visites.csv` (hors git). À lancer au moins tous les 14 jours.
- Journal du site : `journalctl -u meteo2100`.
