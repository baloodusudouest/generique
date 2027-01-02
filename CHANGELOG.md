# Changements

## 0.5.4 — 02/01/2027
- Poids impossible pour la taille : converti quand une seule lecture est possible (190 pour 183 cm, des livres : 86 kg ; 34 pour 180 cm : 75 kg), sinon écarté. Le poids du groupe Aylo est repris avec la même règle.
- Longueur de 5 à 11 : des pouces, convertis en cm ; hors limites, écartée.

## 0.5.3 — 02/01/2027
Valeurs des sites nettoyées au moment de proposer (pas de nouvelle recherche à faire), après lecture des 500 premiers performers d'un vrai Stash.
- Poids des scrapers du groupe Aylo écarté (divisé deux fois : 34 kg pour 75) ; leurs « mensurations » d'un homme sont en fait une longueur en pouces, convertie en cm dans le bon champ.
- Fin de carrière de moins de deux ans écartée : les sites donnent la dernière année créditée, pas une retraite.
- Pays en code à deux lettres, villes écartées ; « None » parasite et mots collés dans tatouages et piercings ; « faux seins » ignoré pour un homme ; adresses de StashDB jamais ajoutées comme liens.
- Différences : plus rien pour un petit écart (taille, poids, longueur, année) ni pour une date moins précise ; un site remplit les vides mais ne conteste plus que les dates.

## 0.5.2 — 02/01/2027
- Recherche des performers plus rapide : jusqu'à quatre sites lus en même temps pour une fiche ; chaque site garde sa question par seconde.
- Résultats enregistrés chaque minute (avant : tous les 50 performers, soit une vingtaine de minutes perdues si la tâche était arrêtée avant).
- Journal : durée moyenne de chaque site, toutes les 50 lectures.

## 0.5.1 — 02/01/2027
- « Chercher ailleurs par le nom » : sept bases généralistes au plus, au lieu de tous les scrapers installés (plus d'une centaine sur une vraie installation, à une question par seconde).
- Les outils qui ne sont pas des sites et les images truquées ne sont plus jamais interrogés.

## 0.5.0 — 02/01/2027
Onglet Performers, sur le moteur de la 0.4.0.
- Tous les champs de la fiche Stash : StashDB, puis ThePornDB, puis les sites. Poids, longueur, circoncision et biographie ne viennent que des sites ; entre plusieurs biographies, la plus longue.
- Sites : les scrapers installés dans Stash, à partir des adresses de la fiche ou de StashDB, et Wikipédia (API publique). Chacun peut être décoché ; une question par seconde, arrêt d'un site après trois erreurs.
- « Chercher ailleurs par le nom » : à la demande, jamais en lot, tout passe dans « Différences ».
- « Remplir tout » et « Essayer 5 » respectent les cases décochées, sur toutes les pages (vu le 02/01/2027 sur le vrai Stash : elles étaient ignorées).
- Lien manquant : candidats classés d'après les scènes où StashDB les crédite, montrées à côté ; un lien déjà porté par une autre fiche est signalé comme doublon probable.

## 0.4.0 — 02/01/2027
Onglet Studios (moteur commun, prêt pour les performers).
- Recherche dans une tâche de Stash, qui ne fait que lire : logo, réseau, liens, autres noms (StashDB, ThePornDB). Une fiche est revue chaque trimestre.
- Champs vides : par lot ou fiche par fiche, avec des cases. Champ déjà rempli : différence à changer ou à garder, le choix est retenu. Logo en place : galerie ; l'ancien est conservé et revient avec « Annuler ».
- Réseau absent de Stash : proposé, jamais créé sans case cochée. Un studio n'est jamais son propre ancêtre ; un autre nom déjà pris est laissé.
- Studio sans lien : proposé un par un. Descriptions collées en texte (« nom du studio | description »).
- Historique en ajout seul, un fichier par genre. Six écritures possibles en tout.
- Onglet Tags : le bloc « Liens StashDB » dit pourquoi il n'y a rien à chercher au lieu de disparaître.

## 0.3.0 — 01/01/2027
- Descriptions : collées en texte (« nom anglais | description »), écrites seulement dans une fiche qui n'en a pas.
- Liens StashDB : cherchés par le nom anglais exact, un même lien jamais donné à deux tags, un lien déjà posé jamais changé.
- Fusion des doublons notés dans le lexique : liste à cocher, sauvegarde exigée, fiche absorbée exportée avant avec tout ce qui la portait, sous-tags repris par la cible. Une fusion ne s'annule que par la sauvegarde.
- Quatre écritures possibles en tout (la fusion s'ajoute aux trois de la 0.2.0).

## 0.2.0 — 01/01/2027
Étape 1 : première version qui peut écrire dans Stash.
- Onglet Tags : nom français, nom anglais en alias, catégorie en tag parent. Seules les lignes validées du lexique sont écrites.
- Écritures coupées par défaut (Réglages › Plugins › Générique) ; sauvegarde de la base exigée, de moins de douze heures ; essai sur cinq petits tags ; arrêt possible ; historique avec retour en arrière, tag par tag ou en entier.
- Fiche relue juste avant d'écrire ; nom déjà pris, tag renommé entre-temps ou doublon à fusionner : jamais écrit. Un parent posé à la main reste.
- Trois écritures possibles en tout : sauvegarder, créer un tag de catégorie, modifier un tag (un test le prouve).

## 0.1.5 — 01/01/2027
- Lexique collé : « ? » à la place du numéro retrouve le tag par son nom exact ; « fusion : X » note un doublon à fusionner plus tard, affiché sur la ligne.

## 0.1.4 — 01/01/2027
- Lexique : « Copier ou coller tout le lexique » pour le relire hors de la page ; les lignes collées redeviennent des propositions, une ligne validée ne change jamais.
- Lexique de départ : registre cru, « Anal » laissé tel quel (fusion plus tard avec « Anal Sex »), « Suit » = Costume-cravate, « Costume » = Déguisement. Les propositions de départ non touchées se mettent à jour avec « Compléter les propositions ».
- Onglet Traductions retiré : les résumés et les titres restent en anglais.

## 0.1.3 — 01/01/2027
- Essai à l'aveugle de mistral-nemo contre TranslateGemma 12B, un modèle fait pour traduire (sa propre consigne, réponse en texte simple). S'il manque sur le PC, la page donne la commande à taper.
- « Essayer vingt textes neufs » : le calcul garde 200 résumés en réserve, et un essai ne reprend jamais un texte déjà montré. En 0.1.2, un essai lancé pendant le calcul reprenait les mêmes.
- « Voir les modèles sans voter » : noms et temps par texte.
- Contrôle des mots anglais : « Certainly » avec une majuscule et « straight » sont vus.

## 0.1.2 — 01/01/2027
- Essai suivant avec le seul modèle mistral-nemo (meilleur sur 17 textes sur 20 au premier essai) ; les autres ne servent que s'il manque.
- Consigne réécrite : registre cru, « bottom » = passif, « top » = actif, qui fait quoi à qui, jamais de violence ajoutée, aucun mot anglais, titres traduits sauf séries et noms. Jargon des résumés séparé des noms de tags.
- Vingt textes neufs après un nouveau calcul : la consigne n'est pas jugée sur les textes qui ont servi à la régler.
- Nouveau contrôle « nom modifié » ; « mot resté en anglais » vu aussi après une apostrophe ; le titre est contrôlé (âge, violence).
- Corrigé : la page affichait la version du dernier calcul au lieu de celle du plugin.

## 0.1.1 — 01/01/2027
Premier essai réel de traduction.
- Corrigé : un résumé rendu sous la clé « résumé » (avec accent), « Titre », en liste ou sous un autre nom était pris pour « vide ou illisible ». Les réponses déjà reçues vides sont relues chez stash-plex, sans nouvelle traduction ; les choix restent.
- Nouveaux contrôles, appliqués aussi aux traductions déjà reçues : « violence ajoutée » (un mot de violence sexuelle absent du texte anglais), « mot resté en anglais ».
- Consigne de traduction inchangée, pour que l'essai en cours reste comparable.

## 0.1.0 — 01/01/2027
Étape 0b du projet (dossier et arbitrages : projet Claude `claude/generique-dossier.md`, `-conseil.md`) : mesurer avant d'écrire.
- Tâche « Générique : calculer (à blanc) » et page à trois onglets : Mesures, Traductions, Lexique des tags.
- Aucune écriture dans Stash : le script n'a aucune fonction pour cela (un test le prouve).
- Relecture avant publication, corrigé : scène à plusieurs fichiers ou à deux candidats crédibles classée « sûre » à tort, fichier illisible réécrit vide, validations perdues si un tag est renommé dans Stash, choix effacés en refaisant l'essai, calcul en erreur non signalé, vignettes cassées.
