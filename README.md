# Dans le coin

Application web pour trouver des activités près de chez soi, en Île-de-France.

## Comment ça marche

1. Chaque nuit, GitHub lance `donnees/importer.py` : téléchargement, nettoyage, retrait des événements passés et des doublons.
2. Le résultat est publié avec le dossier `site/` sur GitHub Pages.
3. Si une source est en panne, sa dernière version en ligne est reprise.

## Essayer sur son ordinateur

    pip install osmium==4.4.0
    python donnees/importer.py
    python -m http.server 8000 --directory site

Puis ouvrir http://localhost:8000

## Tester

    python -m unittest discover tests
    node --test tests/*.test.mjs

## Mettre en ligne

Dans le dépôt GitHub : Settings, Pages, Source : « GitHub Actions ». Puis Actions, « Mise à jour quotidienne », Run workflow.

## Ajouter une activité de niche

Ouvrir `regions/ile-de-france-niche.csv` sur GitHub, cliquer sur le crayon, ajouter une ligne, puis « Commit changes ».
Le site se met à jour tout seul en quelques minutes. Une ligne = une activité, les colonnes sont séparées par des points-virgules.

| Colonne | Obligatoire | Exemple de format |
|---|---|---|
| titre | oui | Nom de l'activité |
| lien | oui | https://… (la page où l'information se vérifie) |
| ville ou code_postal | oui, l'un des deux | Vincennes, 94300 |
| adresse | non | 12 rue … (sert à placer le point sur la carte) |
| description | non | Une ou deux phrases |
| debut, fin | non | 31/01/2027. Laisser vide pour un lieu permanent |
| horaires | non | sam. 14 h à 18 h |
| prix | non | gratuit, payant, ou 5 € |
| public | non | En famille |
| themes | non | Nature, Atelier (séparés par des virgules) |
| latitude, longitude | non | 48.8472 et 2.4393, pour un lieu sans adresse |
| verifie_le | non | 28/12/2026 |

Une information inconnue se laisse vide : l'application affiche « non renseigné ». Si un texte contient un point-virgule, l'entourer de guillemets.
Une ligne fautive est ignorée et signalée dans l'onglet Actions. Le fichier est public : ne rien y mettre de personnel.

## Sources et licences

| Source | Licence |
|---|---|
| Que faire à Paris (Ville de Paris) | ODbL |
| DATAtourisme (offices de tourisme), via data.gouv.fr | Licence Ouverte 2.0 |
| Lieux OpenStreetMap, extrait d'OpenStreetMap France | ODbL, © les contributeurs d'OpenStreetMap |
| Communes et codes postaux (geo.api.gouv.fr) | Licence Ouverte 2.0 |
| Fond de carte OpenStreetMap | ODbL, © les contributeurs d'OpenStreetMap |

Le fichier de données publié est sous licence ODbL. Leaflet et la police Overpass ont leur licence dans `site/vendor/`.
Aucune clé API ne doit être écrite dans ce dépôt, qui est public : elles iront dans Settings, Secrets and variables, Actions.
