# Générique

Plugin pour **Stash** (0.31 ou plus) qui identifie les scènes et améliore tags, performers et studios. Pensé pour une collection porno gay et pour des fiches en français.

**0.1.0 est une version de mesure : elle n'écrit rien dans Stash.** Elle sert à décider, chiffres en main, avant d'écrire quoi que ce soit.

## Ce que fait la page « Générique »
- **Mesures** : scènes sans lien, celles que StashDB et ThePornDB reconnaissent par leur empreinte (même fichier, ou même image confirmée par plusieurs personnes et de durée proche), champs vides, doublons possibles, volume de textes, temps de validation estimé.
- **Traductions** : vingt résumés traduits par chaque modèle de texte de l'IA locale, à comparer sans voir le nom des modèles ; contrôles automatiques (refus, texte coupé, reste d'anglais, nom disparu).
- **Lexique des tags** : nom français et catégorie proposés pour chaque tag (lexique de départ, sinon IA locale), à valider ligne par ligne ou par page ; les tags qui auraient le même nom sont signalés.

## Installation
1. Stash › Réglages › Plugins › *Available Plugins* › **Add Source** : `https://raw.githubusercontent.com/baloodusudouest/generique/index/index.yml`, puis installer « Générique ».
2. Traductions et lexique : [stash-plex](https://github.com/baloodusudouest/stash-plex) 0.15.0 ou plus, avec `STASH_PLEX_OLLAMA_URL`, et le plugin PlexSync réglé (son adresse et son jeton servent aussi ici). Aucun texte ne part vers un service en ligne.

Les données (mesures, lexique, choix) sont dans `plugin_data/generique`, à côté de la configuration de Stash : une mise à jour du plugin ne les efface pas.

## Développement
`python -m pytest -q` ; page : voir l'en-tête de `tests/ecran.py`. Bibliothèque standard de Python seule. Licence AGPL-3.0.
