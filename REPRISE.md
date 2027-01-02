# Reprise — Générique

À lire en premier. L'installation réelle est décrite dans le coffre « Maison » (privé) ; cadrage : projet Claude `claude/generique-dossier.md` et `claude/generique-conseil.md`.

## État (02/01/2027) : 0.5.4 publiée, à essayer ; 0.4.0 essayée sur le vrai Stash (99 studios remplis)
- `outils/fiches.py` : moteur commun (chercher, proposer, écrire, annuler) ; un `Genre` par type dans `studios.py` et `performers.py`. `scrapers.py` : sites et Wikipédia.
- `nettoyage.py` : règles sur les valeurs des sources, appliquées en proposant.
- Historique en ajout seul (`historique_<genre>.jsonl`).
- `scrapeMultiPerformers` de Stash 0.32.1 ne rend rien (condition inversée) : les performers sont demandés un par un.
- **Jamais essayé sur un vrai Stash** : 0.5.4.

## Étape 1 : tags (0.3.0)
- `generique.py` : opérations de la page (`MODES`). `outils/` : `stash` (lecture, relais), `empreintes`, `mesures`, `traduction`, `lexique`, `lexique_base`, `tags` et `fusions` (seules écritures), `donnees`.
- Les clés des bases ne sont jamais lues : Stash interroge lui-même StashDB et ThePornDB (`scrapeMultiScenes`).
- Traductions : déposées chez stash-plex 0.15.0 (`/traduire`), relevées par la page toutes les dix secondes.
- Tags de Bobine (« Bobine : … » et les noms choisis dans ses réglages) : jamais dans le lexique, stash-plex les lit par leur nom.
- Vrai Stash, 01/01/2027 : calcul réussi (les deux bases répondent), essai de traduction commencé. Vu : un « viol » inventé, des mots laissés en anglais, des réponses sous une autre clé que « resume ».
- mistral-nemo retenu (lecture de Claude, pas encore confirmée par Julien) ; consigne réécrite en 0.1.2 : vocabulaire meilleur, mais contresens ou mot faux dans 6 textes sur 20. 0.1.3 : comparaison avec TranslateGemma 12B (choix de Julien), jamais essayé sur ces textes.
- **Jamais essayé sur un vrai Stash** : relecture des réponses vides (0.1.1), propositions de tags.

- **Décision du 01/01/2027 : les résumés ne sont pas traduits** (mistral-nemo 14 textes préférés sur 20, TranslateGemma 6, encore trop de contresens). Onglet Traductions retiré en 0.1.4 (le code Python reste pour les biographies, à trancher) ; le relais sert au lexique.

## Ensuite
1. Étape 1 : 747 tags renommés sur le vrai Stash le 01/01/2027 ; descriptions, liens et 76 fusions à essayer d'abord sur la copie (`stash-essai`).
2. Ensuite, à choisir par Julien : studios, scènes sans tag, performers.
