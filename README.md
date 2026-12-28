# Dans le coin

Application web pour trouver des activités près de chez soi, en Île-de-France.

## Comment ça marche

1. Chaque nuit, GitHub lance `donnees/importer.py` : téléchargement, nettoyage, retrait des événements passés et des doublons.
2. Le résultat est publié avec le dossier `site/` sur GitHub Pages.
3. Si une source est en panne, sa dernière version en ligne est reprise.

## Essayer sur son ordinateur

    python donnees/importer.py
    python -m http.server 8000 --directory site

Puis ouvrir http://localhost:8000

## Tester

    python -m unittest discover tests
    node --test tests/*.test.mjs

## Mettre en ligne

Dans le dépôt GitHub : Settings, Pages, Source : « GitHub Actions ». Puis Actions, « Mise à jour quotidienne », Run workflow.

## Sources et licences

| Source | Licence |
|---|---|
| Que faire à Paris (Ville de Paris) | ODbL |
| DATAtourisme (offices de tourisme), via data.gouv.fr | Licence Ouverte 2.0 |
| Communes et codes postaux (geo.api.gouv.fr) | Licence Ouverte 2.0 |
| Fond de carte OpenStreetMap | ODbL, © les contributeurs d'OpenStreetMap |

Le fichier de données publié est sous licence ODbL. Leaflet et la police Overpass ont leur licence dans `site/vendor/`.
Aucune clé API ne doit être écrite dans ce dépôt, qui est public : elles iront dans Settings, Secrets and variables, Actions.
