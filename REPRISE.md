# Reprise — Générique

À lire en premier. L'installation réelle est décrite dans le coffre « Maison » (privé) ; cadrage : projet Claude `claude/generique-dossier.md` et `claude/generique-conseil.md`.

## État (01/01/2027) : 0.1.0, étape 0b
- `generique.py` : opérations de la page (`MODES`). `outils/` : `stash` (lecture, relais), `empreintes`, `mesures`, `traduction`, `lexique`, `lexique_base`, `donnees`.
- Les clés des bases ne sont jamais lues : Stash interroge lui-même StashDB et ThePornDB (`scrapeMultiScenes`).
- Traductions : déposées chez stash-plex 0.15.0 (`/traduire`), relevées par la page toutes les dix secondes.
- Tags de Bobine (« Bobine : … » et les noms choisis dans ses réglages) : jamais dans le lexique, stash-plex les lit par leur nom.
- **Jamais essayé sur un vrai Stash** : durée du calcul, réponse de ThePornDB, qualité des traductions et des propositions de tags.

## Ensuite
1. Lire les mesures, voter les traductions, valider le lexique.
2. Étape 1, tags : seulement après une restauration réussie de Stash (GEN-06 du plan de tests). Écritures désactivées par défaut, sauvegarde avant, historique par champ, annulation.
