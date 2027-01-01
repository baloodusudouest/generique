# Générique

Plugin pour **Stash** (0.31 ou plus) qui identifie les scènes et améliore tags, performers et studios. Pensé pour une collection porno gay et pour des fiches en français.

**Les écritures sont coupées par défaut** : sans le réglage « Autoriser les écritures », le plugin ne fait que lire.

## Ce que fait la page « Générique »
- **Mesures** : scènes sans lien, celles que StashDB et ThePornDB reconnaissent par leur empreinte (même fichier, ou même image confirmée par plusieurs personnes et de durée proche), champs vides, doublons possibles, temps de validation estimé.
- **Lexique des tags** : nom français et catégorie proposés pour chaque tag (lexique de départ, sinon IA locale), à valider ligne par ligne ou par page ; les tags qui auraient le même nom sont signalés. Tout le lexique se copie et se recolle en texte.
- **Tags** : écrit dans Stash les lignes validées (nom français, anglais en alias, catégorie en tag parent), après une sauvegarde, avec retour en arrière.

## Installation
1. Stash › Réglages › Plugins › *Available Plugins* › **Add Source** : `https://raw.githubusercontent.com/baloodusudouest/generique/index/index.yml`, puis installer « Générique ».
2. Lexique : [stash-plex](https://github.com/baloodusudouest/stash-plex) 0.15.0 ou plus, avec `STASH_PLEX_OLLAMA_URL`, et le plugin PlexSync réglé (son adresse et son jeton servent aussi ici). Aucun texte ne part vers un service en ligne.

Les données (mesures, lexique, choix) sont dans `plugin_data/generique`, à côté de la configuration de Stash : une mise à jour du plugin ne les efface pas.

## Développement
`python -m pytest -q` ; page : voir l'en-tête de `tests/ecran.py`. Bibliothèque standard de Python seule. Licence AGPL-3.0.
