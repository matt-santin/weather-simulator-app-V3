# Plan : le futur par décennie (21/12/2026)

Projet de refonte, non commencé. Remplace, pour le visiteur, le choix d'un niveau de réchauffement par le choix d'une décennie. Les niveaux restent la structure interne des données servies.

## Principe

Le visiteur choisit une décennie (années 2030 à années 2090). Une saison de cette décennie est tirée parmi les années servies, avec un poids qui combine les deux incertitudes :
- la réponse du climat : réchauffement mondial du scénario Medium de ScenarioMIP-CMIP7 au milieu de la décennie (FaIR, 841 membres, `figures/niveaux/cmip7_medium.py`), coupé à 5-95 % ;
- la variabilité d'une année à l'autre : les années servies elles-mêmes.

Tirage : pour chaque membre de FaIR, les années servies dont l'équivalent mondial est à ±0,15 K de son réchauffement (la plus proche à défaut) se partagent un poids égal. Équivalent mondial d'une année : son niveau européen lissé sur 21 ans (`data/niveaux/groupes.csv`, `niveau_annee`), converti par la correspondance Europe / monde des cibles des niveaux (Atlas du GIEC, médiane CMIP6).

Contrôle du 21/12/2026 (tolérance ±0,15 K ; ±0,1 et ±0,25 K donnent des chiffres voisins) :

| Décennie | Monde 5 / 50 / 95 % (°C) | Années possibles | Nombre effectif | Origine des tirages (%) |
|---|---|---|---|---|
| 2030 | 1,30 / 1,67 / 2,11 | 61 | 55 | actuel 72, +2 28 |
| 2040 | 1,46 / 1,93 / 2,48 | 89 | 68 | actuel 37, +2 46, +2,5 17 |
| 2050 | 1,64 / 2,14 / 2,85 | 102 | 73 | actuel 15, +2 42, +2,5 39, +3 4 |
| 2060 | 1,77 / 2,35 / 3,13 | 93 | 78 | actuel 5, +2 31, +2,5 46, +3 19 |
| 2070 | 1,91 / 2,57 / 3,45 | 98 | 77 | +2 21, +2,5 43, +3 31, +3,5 5 |
| 2080 | 2,03 / 2,75 / 3,74 | 94 | 77 | +2 11, +2,5 38, +3 35, +3,5 14, +4 1 |
| 2090 | 2,11 / 2,91 / 4,04 | 97 | 78 | +2 5, +2,5 33, +3 36, +3,5 20, +4 6 |

Nombre effectif : 1 / somme des poids au carré. Aujourd'hui, un niveau compte 12 à 37 années.

## Étapes

Chaque étape se termine par les tests et un commit sur la branche `niveaux`.

### 1. Table des décennies

- `figures/niveaux/decennies.py` (nouveau) : écrit `src/app/decennies.csv` (`id`, `scenario`, `annee`, `poids`, `niveau`), une ligne par année servie et par décennie où son poids est non nul ; `id` de `d2030` à `d2090` ; 2100 rattachée aux années 2090. Écrit aussi une figure de contrôle (poids par année et par décennie) et, pour chaque décennie, la médiane et les bornes 17-83 % du réchauffement mondial (pour les textes).
- Déterministe : pas de tirage aléatoire, les poids viennent de l'ensemble FaIR entier.

### 2. Serveur

- `src/app/levels.py` : lit aussi `decennies.csv` ; une décennie = `id`, années, poids, réchauffement médian et fourchette.
- `src/app/api/kinds.py` :
  - `EPOCHS` : l'ancien climat, puis les décennies (les niveaux sortent de la liste servie au visiteur) ;
  - classement pondéré : « frais » = années les plus fraîches jusqu'à 20 % du poids cumulé, « chaud » = les plus chaudes jusqu'à 20 %, le reste « normal » ;
  - écart à 1976-2005 (`shift`) : moyenne pondérée ;
  - poids renvoyés au navigateur (`KindsEpoch`, `src/app/api/contract.py`).
- `src/app/api/app.py` (`/api/config`) : les décennies avec leurs poids et leur réchauffement.
- `src/app/api/share.py` : titre des liens partagés, « années 2070 » au lieu de « monde à +2,5 °C ».

### 3. Tirage dans le navigateur

- `web/static/js/kinds.js` : `draw` tire une année selon son poids dans la catégorie demandée ; `isLevel` devient « est une décennie » (ou une fonction voisine).

### 4. Accueil

- Curseur de décennies (2030 à 2090) à la place des niveaux, même dessin coloré.
- En gros : « Années 2070 ». Dessous : « Avec les politiques climatiques actuelles, un monde à +2,6 °C environ (entre +2,1 et +3,1 °C). » ; derrière le « ? » : scénario, modèle, centiles, et le fait que la saison tirée combine la réponse du climat et la variabilité d'une année à l'autre.

### 5. Page de résultats

- Phrase : « Un été chaud des années 2070, tiré ici dans un monde à +2,5 °C. » (le niveau de l'année tirée, `decennies.csv`, `niveau`).
- Menu du titre (passé ou climat) et boutons « la même saison dans une autre période » : les décennies au lieu des niveaux.
- Graphe « Une autre période » et classement des trois saisons extrêmes (`/api/summary`) : à revoir pour une décennie.
- Adresse : `epoque=d2070` et l'année servie, comme aujourd'hui pour un niveau.

### 6. Page des cartes

À décider (voir plus bas). Par défaut, inchangée : curseur des niveaux.

### 7. Documentation et notes

- `web/pages/documentation.html` : section « Le futur par niveau de réchauffement » réécrite (décennies, tirage pondéré), figure du scénario Medium.
- `docs/application.md` : nouvelle section ; ce plan y est résumé puis supprimé.

## Décisions (21/12/2026)

1. **Cartes** : décennies partout, cartes comprises.
2. **Records** : gardés sur toute la décennie, même une année de poids faible.
3. **Climat actuel** : plus de cran propre ; le premier cran est « 2030 » (années 2030). Plus aucune saison de 2027 à 2029 proposée au visiteur.
4. **+4 °C** : dernier cran après les années 2090, présenté comme le climat durable du monde vers lequel tend le scénario (formulation à valider, voir ci-dessous).
5. **Pas du curseur** : décennies.

Curseur : 2030, 2040, 2050, 2060, 2070, 2080, 2090, puis le cran +4 °C.

### Cran +4 °C : ce que disent les données

Dans le code de l'article, le scénario Medium est prolongé au-delà de 2100 par convention : émissions de CO2 fossile en baisse linéaire de 32,9 Gt en 2100 à zéro vers 2250, méthane constant. Réchauffement mondial (FaIR, médiane et 17-83 %) : 2,98 (2,45 à 3,68) en 2100, 3,64 (2,93 à 4,55) en 2150, 3,99 (3,14 à 5,05) en 2200, 4,12 (3,13 à 5,40) en 2300 ; la médiane reste vers 4,1 °C jusqu'en 2500. Le palier médian est donc bien +4 °C, sous cette hypothèse de prolongement, avec une fourchette large.

## Hors champ

- Données servies : inchangées (mêmes années de MPI / ICON SSP3-7.0 et SSP5-8.5, mêmes stockages).
- Déploiement : la branche `niveaux` n'est pas en ligne ; pas d'anciennes adresses de niveaux à préserver.
