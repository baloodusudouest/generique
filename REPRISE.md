# Reprise — Générique

À lire en premier. L'installation réelle est décrite dans le coffre « Maison » (privé) ; cadrage : projet Claude `claude/generique-dossier.md` et `claude/generique-conseil.md`.

## État (01/01/2027) : 0.2.0, étape 1
- `generique.py` : opérations de la page (`MODES`). `outils/` : `stash` (lecture, relais), `empreintes`, `mesures`, `traduction`, `lexique`, `lexique_base`, `tags` (seules écritures), `donnees`.
- Les clés des bases ne sont jamais lues : Stash interroge lui-même StashDB et ThePornDB (`scrapeMultiScenes`).
- Traductions : déposées chez stash-plex 0.15.0 (`/traduire`), relevées par la page toutes les dix secondes.
- Tags de Bobine (« Bobine : … » et les noms choisis dans ses réglages) : jamais dans le lexique, stash-plex les lit par leur nom.
- Vrai Stash, 01/01/2027 : calcul réussi (les deux bases répondent), essai de traduction commencé. Vu : un « viol » inventé, des mots laissés en anglais, des réponses sous une autre clé que « resume ».
- mistral-nemo retenu (lecture de Claude, pas encore confirmée par Julien) ; consigne réécrite en 0.1.2 : vocabulaire meilleur, mais contresens ou mot faux dans 6 textes sur 20. 0.1.3 : comparaison avec TranslateGemma 12B (choix de Julien), jamais essayé sur ces textes.
- **Jamais essayé sur un vrai Stash** : relecture des réponses vides (0.1.1), propositions de tags.

- **Décision du 01/01/2027 : les résumés ne sont pas traduits** (mistral-nemo 14 textes préférés sur 20, TranslateGemma 6, encore trop de contresens). Onglet Traductions retiré en 0.1.4 (le code Python reste pour les biographies, à trancher) ; le relais sert au lexique.

## Ensuite
1. Valider le lexique.
2. Étape 1, tags : seulement après une restauration réussie de Stash (GEN-06 du plan de tests). Écritures désactivées par défaut, sauvegarde avant, historique par champ, annulation.
