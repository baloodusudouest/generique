"""Générique 0.3.0 : empreintes, mesures, traduction, lexique. Sans réseau extérieur, noms inventés."""

import json
import pathlib
import subprocess
import sys

import pytest

RACINE = pathlib.Path(__file__).parent.parent / "plugin" / "Generique"
sys.path[:0] = [str(RACINE), str(pathlib.Path(__file__).parent)]

import generique  # noqa: E402
from faux import ANGLAIS, STASHDB, TPDB, Faux, resultat, scene, tag  # noqa: E402
from outils.donnees import Donnees  # noqa: E402
from outils import empreintes, lexique as lx, mesures, traduction as tr  # noqa: E402


@pytest.fixture
def banc(tmp_path, monkeypatch):
    monkeypatch.setattr(empreintes.time, "sleep", lambda s: None)
    faux = Faux(
        [scene(1, lien=True, details=ANGLAIS), scene(2), scene(3), scene(4), scene(5), scene(6, emp=())]
        + [scene(i, lien=True, details=ANGLAIS * (1 + i % 4)) for i in range(10, 60)],
        [tag(1, "Blowjob", 40), tag(2, "Oral Sex", 3), tag(3, "Twink", 9), tag(4, "Rareté", 2), tag(5, "Gardé", 1),
         tag(6, "Bobine : Film", 30), tag(7, "Mon Film", 30), tag(8, "Inutilisé", 0)],
        [{"id": "1", "name": "Studio Un", "aliases": [], "urls": [], "details": "", "image_path": None, "scene_count": 3,
          "stash_ids": [], "parent_studio": None, "child_studios": []}],
        [{"id": str(i), "name": n, "disambiguation": "", "alias_list": a, "urls": [], "birthdate": None, "country": None, "details": "",
          "image_path": "p", "scene_count": 2, "stash_ids": []} for i, n, a in ((1, "Marco Inventé", []), (2, "M. I.", ["Marco Invente"]))],
        [{"id": "1", "synopsis": "", "front_image_path": None, "date": None, "studio": None}])
    faux.bases[STASHDB] = {"2": [resultat("a", "OSHASH", "oshash2")], "3": [resultat("b", "PHASH", "phash3")],
                           "4": [resultat("c", "PHASH", "phash4", confirmations=1)]}
    faux.bases[TPDB] = {"4": [resultat("d", "OSHASH", "oshash4")]}

    def faire(mode, **args):
        return generique.principal({"server_connection": faux.connexion(tmp_path), "args": {"mode": mode, **args}})
    yield faux, faire, tmp_path
    faux.serveur.shutdown()


# --- empreintes ---------------------------------------------------------------------------------------------

@pytest.mark.parametrize("resultats,classe", [
    ([], "rien"),
    ([resultat("a", "MD5", "x")], "a_voir"),                                            # autre empreinte (PHASH voisin)
    ([resultat("a", "OSHASH", "oshash1")], "exacte"),
    ([resultat("a", "OSHASH", "oshash1", duree=300)], "a_voir"),                        # durée incompatible
    ([resultat("a", "OSHASH", "oshash1"), resultat("b", "PHASH", "phash1")], "a_voir"),   # deux scènes crédibles
    ([resultat("a", "OSHASH", "oshash1"), resultat("b", "PHASH", "phash1", confirmations=1)], "exacte"),
    ([resultat("a", "OSHASH", "oshash1"), resultat("b", "OSHASH", "oshash1")], "a_voir"),
    ([resultat("a", "PHASH", "phash1")], "visuelle"),
    ([resultat("a", "PHASH", "phash1", confirmations=1)], "a_voir"),
    ([resultat("a", "PHASH", "phash1", duree=1300)], "a_voir"),
    ([resultat("a", "PHASH", "phash1"), resultat("b", "PHASH", "autre")], "a_voir"),
    ([resultat("a", "PHASH", "phash1"), resultat("a", "PHASH", "phash1")], "visuelle"),  # même fiche rendue deux fois
])
def test_classer(resultats, classe):
    assert empreintes.classer(scene(1), resultats)[0] == classe


def test_calcul_complet_sans_rien_ecrire(banc):
    faux, faire, dossier = banc
    assert faire("calculer") == {"output": {"message": "calcul terminé"}}
    d = faire("lire")["output"]
    s = d["resume"]["scenes"]
    assert (s["total"], s["liees"], s["non_liees"]) == (56, 51, 5)
    assert s["classes"] == {"exacte": 2, "visuelle": 1, "rien": 1, "sans_empreinte": 1}   # la 4 : sûre chez la 2e base
    assert {e["id"]: e["base"] for e in d["exemples"]} == {"2": "StashDB", "4": "ThePornDB", "3": "StashDB"}
    assert d["resume"]["performers"]["doublons"] == 1 and d["resume"]["groupes"]["vides"]["pochette"] == 1
    assert d["essai"]["echantillon"] == 51
    assert all(q.lstrip().startswith("query") for q in faux.recus)
    assert (dossier / "plugin_data" / "generique" / "mesures.json").exists()
    avant = sum("scrapeMultiScenes" in q for q in faux.recus)
    faire("calculer")
    assert sum("scrapeMultiScenes" in q for q in faux.recus) == avant                     # réponses gardées 7 jours


def test_base_en_panne_jamais_comptee_comme_inconnue(banc):
    faux, faire, _ = banc
    faux.bases_en_panne = {STASHDB, TPDB}
    faire("calculer")
    c = faire("lire")["output"]["resume"]["scenes"]
    assert c["classes"] == {"non_verifiee": 4, "sans_empreinte": 1} and c["bases"]["StashDB"]["erreurs"] == 1


def test_base_arretee_apres_trois_erreurs(banc):
    faux, _, tmp = banc
    faux.bases_en_panne = {STASHDB, TPDB}
    st = generique.Stash(faux.connexion(tmp))
    r, etats = empreintes.chercher(st, [scene(i) for i in range(1, 201)], {})
    assert etats["StashDB"]["arretee"] and etats["StashDB"]["erreurs"] == 3
    assert {x["classe"] for x in r.values()} == {"non_verifiee"}


# --- traduction -----------------------------------------------------------------------------------------------

def test_essai_a_l_aveugle_votes_et_bilan(banc):
    faux, faire, _ = banc
    assert "calcul à blanc" in faire("essai_lancer")["error"]
    faire("calculer")
    assert "40 traductions" in faire("essai_lancer")["output"]["message"]
    d = faire("lire")["output"]
    assert d["en_attente"] == 40 and d["essai"]["bilan"] is None
    assert not any("modele" in v for f in d["essai"]["fiches"] for v in f["versions"])
    assert faire("relever")["output"]["reste"] == 0
    d = faire("lire")["output"]
    assert "texte raccourci" in {x for f in d["essai"]["fiches"] for v in f["versions"] for x in v["defauts"]}
    assert "Choix inconnu" in faire("voter", id=d["essai"]["fiches"][0]["id"], choix="x")["error"]
    for f in d["essai"]["fiches"]:
        faire("voter", id=f["id"], choix=f["versions"][0]["cle"])
    b = faire("lire")["output"]["essai"]["bilan"]
    assert sum(x["prefere"] for x in b) == 20 and {x["faites"] for x in b} == {20} and b[0]["secondes"] == 12.5


def test_pc_eteint_et_relais_ancien(banc):
    faux, faire, _ = banc
    faire("calculer")
    faux.ia = False
    assert "allume le PC" in faire("essai_lancer")["error"]
    faux.plugins["PlexSync"]["jeton"] = "faux"
    assert "stash-plex" in faire("essai_lancer")["error"]
    faux.plugins["PlexSync"] = {}
    assert "Plex Sync" in faire("essai_lancer")["error"]


def test_controles():
    fr = "Marco et Luca attendent dans la cabane, puis Marco allume le feu pour son ami et ils parlent longtemps du bateau."
    en = "Marco and Luca wait in the cabin, then Marco lights the fire for his friend and they talk a long time about the boat."
    assert tr.controler(en, fr, ["Marco Inventé", "Luca X"]) == []
    assert tr.controler(en, en, []) == ["reste en anglais"]
    assert tr.controler(en, fr.replace("Luca", "Lucas-Paul").replace("Marco", "Il"), ["Marco I", "Zed"]) == ["nom disparu : Marco I"]
    assert "refus du modèle" in tr.controler(en, "Désolé, je ne peux pas traduire ce contenu, qui ne convient pas à mes règles.", [])
    assert "mot à corriger (âge)" in tr.controler(en, fr + " Les garçons rient.", [])
    assert tr.controler(en, "", []) == ["vide ou illisible"]


def test_consigne_ne_donne_que_les_mots_presents():
    c = tr.consigne_resume("A twink in the locker room", lx.BASE_N)
    assert "twink" in c and "locker room = Vestiaire" in c and "gym" not in c


def test_modeles():
    assert tr.modeles_de_texte(["qwen2.5:7b", "qwen2.5vl:7b", "nomic-embed-text", "qwen2.5:14b", "translategemma:12b"]) == ["qwen2.5:14b", "qwen2.5:7b"]


# --- lexique --------------------------------------------------------------------------------------------------

def test_lexique_de_bout_en_bout(banc):
    faux, faire, _ = banc
    assert "2 demandés au PC" in faire("lexique_proposer")["output"]["message"]
    l = {x["en"]: x for x in faire("lire")["output"]["lexique"]}
    assert "Bobine : Film" not in l and "Mon Film" not in l                                # lus par leur nom dans stash-plex
    assert l["Blowjob"]["fr"] == "Pipe" and l["Twink"]["garder"] and l["Rareté"]["fr"] == ""
    assert faire("relever")["output"]["reste"] == 0
    l = {x["en"]: x for x in faire("lire")["output"]["lexique"]}
    assert l["Rareté"]["fr"] == "Français rareté" and l["Gardé"]["fr"] == "Gardé" and l["Inutilisé"]["fr"] == ""
    ligne = {"id": "4", "fr": "  Ma  rareté ", "garder": False, "categorie": "Physique", "valide": True}
    assert faire("lexique_enregistrer", lignes=json.dumps([ligne, {"id": "999"}]))["output"]["message"] == "1 ligne enregistrée"
    faire("lexique_proposer")
    faire("relever")
    l = {x["en"]: x for x in faire("lire")["output"]["lexique"]}
    assert l["Rareté"]["fr"] == "Ma rareté" and l["Rareté"]["valide"]                      # jamais remplacé
    assert not any("mutation" in q for q in faux.recus)


def test_collisions():
    tags = [tag(1, "Blowjob"), tag(2, "Oral fun"), tag(3, "Cuisine"), tag(4, "Autre", alias=["fellation"])]
    lexique = {"1": {"en": "Blowjob", "fr": "Fellation"}, "2": {"en": "Oral fun", "fr": "fellation"}, "5": {"en": "Kitchen", "fr": "Cuisine"}}
    c = lx.collisions(lexique, tags)
    assert c["1"] == ["Autre", "Oral fun"] and "3" in c and "5" in c


def test_mot_d_age_ecarte():
    lexique = {"1": {"en": "Boys", "fr": "", "garder": False, "valide": False}}
    lx.recevoir(lexique, ["1"], '```json\n{"tags": [{"en": "boys", "fr": "Garçons", "garder": false, "categorie": "Lieu"}]}\n```')
    assert lexique["1"]["fr"] == "" and "âge" in lexique["1"]["alerte"]


@pytest.mark.parametrize("reponse", ["", "pas du json", '{"tags": "x"}', '{"tags": [1, null]}', "[1]"])
def test_reponse_illisible(reponse):
    lexique = {"1": {"en": "A", "fr": "", "garder": False, "valide": False}}
    assert lx.recevoir(lexique, ["1"], reponse) == 0


def test_lexique_de_depart_coherent():
    from outils.lexique_base import BASE, CATEGORIES
    assert all(c in CATEGORIES for _, c in BASE.values())
    assert not any(tr.MINEUR.search(fr or "") for fr, _ in BASE.values())


# --- garde-fous -------------------------------------------------------------------------------------------------

def test_quatre_ecritures_connues_et_pas_une_de_plus():
    import re
    textes = [m for f in RACINE.rglob("*.py") for m in re.findall(r"mutation \w+\(.*", f.read_text(encoding="utf-8"))]
    assert len(textes) == 4 and len(generique.Stash.ecrire.__globals__["MUTATIONS"]) == 4
    with pytest.raises(ValueError):
        generique.Stash({}).requete("mutation { x }")
    with pytest.raises(ValueError):
        generique.Stash({}).ecrire("mutation { tagsDestroy(ids: [1]) }", {})


def test_script_lance_comme_par_stash(banc):
    faux, _, tmp = banc
    r = subprocess.run([sys.executable, "-I", str(RACINE / "generique.py")], capture_output=True, text=True, check=True,
                       input=json.dumps({"server_connection": faux.connexion(tmp), "args": {"mode": "lire"}}))
    assert json.loads(r.stdout)["output"]["version"] == generique.VERSION
    assert f"version: {generique.VERSION}\n" in (RACINE / "Generique.yml").read_text(encoding="utf-8")


# --- défauts trouvés à la relecture ----------------------------------------------------------------------------

def test_chaque_empreinte_a_la_duree_de_son_fichier():
    s = scene(1)
    s["files"].append({"basename": "b", "duration": 300.0, "fingerprints": [{"type": "phash", "value": "pb"}, {"type": "oshash", "value": "ob"}]})
    assert empreintes.classer(s, [resultat("x", "PHASH", "pb", duree=1200)])[0] == "a_voir"
    assert empreintes.classer(s, [resultat("x", "OSHASH", "ob", duree=1200)])[0] == "a_voir"
    assert empreintes.classer(s, [resultat("x", "PHASH", "pb", duree=301)])[0] == "visuelle"
    assert not empreintes._proche(14, 5) and empreintes._proche(50, 45) and empreintes._proche(1200, 1209)


def test_fichier_illisible_jamais_pris_pour_vide(banc):
    _, faire, dossier = banc
    faire("lexique_proposer"), faire("lexique_proposer")                                    # deux écritures : une copie existe
    f = dossier / "plugin_data" / "generique" / "lexique.json"
    f.write_text('{"1": {"en"')
    assert faire("lexique_enregistrer", lignes="[]")["output"]                              # la copie d'avant sert
    f.write_text("{"), f.with_suffix(".json.bak").write_text("{")
    assert "illisible" in faire("lexique_enregistrer", lignes="[]")["error"] and f.read_text() == "{"


def test_tag_renomme_dans_stash_garde_son_travail(banc):
    faux, faire, _ = banc
    faire("lexique_proposer")
    faire("lexique_enregistrer", lignes=json.dumps([{"id": "1", "fr": "Turlute", "categorie": "Pratiques", "valide": True}]))
    faux.tags[0]["name"] = "BJ"
    faire("lexique_proposer")
    l = next(x for x in faire("lire")["output"]["lexique"] if x["id"] == "1")
    assert (l["en"], l["fr"], l["valide"]) == ("BJ", "Turlute", False) and "Blowjob" in l["alerte"]


def test_calcul_en_erreur_dit_sur_la_page(banc, monkeypatch):
    _, faire, _ = banc
    monkeypatch.setattr(mesures, "REQ_TAGS", "query { inconnu }")
    assert "error" in faire("calculer")
    assert faire("lire")["output"]["calcul"]["etat"] == "erreur"


def test_demande_perdue_et_reponse_illisible_relancables(banc):
    faux, faire, _ = banc
    faire("lexique_proposer")
    premieres = set(faux.demandes)
    faux.demandes.clear()
    assert faire("relever")["output"]["reste"] == 0
    faire("lexique_proposer")
    assert faux.demandes and not premieres & set(faux.demandes)


def test_moitie_d_emoji_et_jeton_mal_ecrit(banc):
    faux, faire, _ = banc
    json.dumps(tr.lire_json('{"a": "x\\ud83d"}'), ensure_ascii=False).encode("utf-8")
    faux.plugins["PlexSync"]["jeton"] = "se\ncret"
    faire("calculer")
    r = faire("essai_lancer")["error"]
    assert "mal écrit" in r and "cret" not in r


def test_vignette_sans_hote():
    assert mesures.chemin_local("http://localhost:9999/scene/1/screenshot?t=5") == "/scene/1/screenshot?t=5"


# --- défauts vus au premier essai réel (01/01/2027) -----------------------------------------------------------

@pytest.mark.parametrize("reponse", [
    '{"titre": "Un titre", "résumé": "Un texte traduit."}', '{"Titre": "Un titre", "Resume": "Un texte traduit."}',
    '{"titre": "Un titre", "resume": ["Un texte", "traduit."]}', '{"titre": "Un titre", "texte": "Un texte traduit."}',
    '{"titre": "Un titre", "resume": "", "résumé": "Un texte traduit."}'])
def test_resume_lu_quelle_que_soit_la_cle(reponse):
    assert tr.lire_fiche(reponse)[0] == "Un titre" and " ".join(tr.lire_fiche(reponse)[1].split()) == "Un texte traduit."


def test_reponse_sans_resume_reste_vide():
    assert tr.lire_fiche('{"titre": "Un titre"}') == ("Un titre", "")
    assert tr.lire_fiche('{"titre": "Un titre", "resume": null, "langue": "fr"}') == ("Un titre", "")
    assert tr.lire_fiche("rien") == ("", "")


def test_violence_ajoutee_et_anglais_oublie():
    en = "From kissing to some hardcore action in the cabin, with the two friends who finally get the boat they wanted."
    fr = "Des baisers jusqu'au viol dans la cabane, avec les deux amis qui obtiennent enfin le bateau qu'ils voulaient."
    assert "violence ajoutée" in tr.controler(en, fr, [])
    assert "violence ajoutée" not in tr.controler(en + " He talks about rape.", fr, [])
    assert "violence ajoutée" not in tr.controler(en, fr.replace("viol", "violon violet et violent"), [])
    bon = fr.replace("jusqu'au viol", "jusqu'au soir")
    assert tr.controler(en, bon, []) == []
    d = tr.controler(en + " He is totally a stranger.", bon + " Il est totally un stranger.", [])
    assert d == ["mot resté en anglais : stranger, totally"]
    assert tr.controler(en + " Kelly and Stranger.", bon + " Kelly, Stranger et un hunk en jockstrap.", ["Kelly"]) == []


def test_reponses_vides_relues_sans_redemander_au_pc(banc):
    """Un essai fait en 0.1.0 : les réponses mal lues sont reprises chez stash-plex, les choix restent."""
    faux, faire, dossier = banc
    faire("calculer"), faire("essai_lancer"), faire("relever")
    d = Donnees(faux.connexion(dossier))
    essai = d.lire("essai", {})
    f = essai["fiches"][0]
    v = f["versions"][0]
    bon = v["resume"]
    assert bon
    v.update(resume="", defauts=["vide ou illisible"])
    del v["relue"]                                             # marque absente en 0.1.0
    essai["votes"][f["id"]] = f["versions"][1]["cle"]
    d.ecrire("essai", essai)
    avant = len(faux.demandes)
    assert faire("lire")["output"]["en_attente"] == 1
    assert faire("relever")["output"]["reste"] == 0
    s = faire("lire")["output"]
    w = next(x for x in s["essai"]["fiches"] if x["id"] == f["id"])["versions"][0]
    assert w["resume"] == bon and "vide ou illisible" not in w["defauts"]
    assert s["essai"]["votes"] == {f["id"]: f["versions"][1]["cle"]} and len(faux.demandes) == avant


# --- après le premier essai : un seul modèle, consigne réglée, textes neufs -----------------------------------

def test_essai_suivant_toujours_sur_des_textes_neufs(banc):
    faux, faire, _ = banc
    faire("calculer")
    vus = set()
    for _ in range(2):                                        # sans nouveau calcul entre les deux
        assert "40 traductions demandées au PC (20 résumés neufs, 2 modèles)" in faire("essai_lancer")["output"]["message"]
        ids = {f["id"] for f in faire("lire")["output"]["essai"]["fiches"]}
        assert len(ids) == 20 and not ids & vus
        vus |= ids
    assert "Calculer" in faire("essai_lancer")["error"]       # il ne reste que 11 textes
    assert {f["id"] for f in faire("lire")["output"]["essai"]["fiches"]} == ids


def test_modele_manquant_dit_quoi_taper(banc):
    faux, faire, _ = banc
    faire("calculer")
    faux.modeles = ["mistral-nemo:latest", "qwen2.5:7b"]
    assert "ollama pull translategemma:12b" in faire("essai_lancer")["error"] and not faux.demandes


def test_forme_propre_au_traducteur(banc):
    faux, faire, _ = banc
    d = tr.demande("translategemma:12b", "Un titre", "The bottom waits.\n\nThe end.", lx.pour_traduire({}))
    assert d["consigne"] == "" and not d["json"] and "bottom = passif" in d["texte"]
    assert d["texte"].endswith("into French:\n\n\nUn titre\n\nThe bottom waits.\n\nThe end.")
    assert tr.lire_texte("**Un titre**\n\nUn.\n\nDeux.", "t") == ("Un titre", "Un.\n\nDeux.")
    assert tr.lire_texte("Un seul bloc", "t") == ("", "Un seul bloc") and tr.lire_texte("A\nB", "") == ("", "A\nB")
    faire("calculer"), faire("essai_lancer"), faire("relever")
    assert all(v["titre"] == "Titre traduit" and v["resume"] for f in faire("lire")["output"]["essai"]["fiches"] for v in f["versions"])


def test_reveler_sans_voter(banc):
    _, faire, _ = banc
    assert "Aucun essai" in faire("reveler")["error"]
    faire("calculer"), faire("essai_lancer"), faire("relever")
    assert faire("lire")["output"]["essai"]["bilan"] is None
    faire("reveler")
    e = faire("lire")["output"]["essai"]
    assert len(e["bilan"]) == 2 and all("modele" in v for f in e["fiches"] for v in f["versions"]) and not e["votes"]


def test_majuscule_ne_cache_pas_un_mot_anglais():
    assert tr.anglais_oublie("Oliver certainly does, Kelly too, straight up", "Oliver en a Certainly envie, Kelly aussi, straight", []) == ["certainly", "straight"]


def test_version_affichee_est_celle_du_plugin(banc):
    faux, faire, dossier = banc
    faire("calculer")
    d = Donnees(faux.connexion(dossier))
    d.ecrire("mesures", {**d.lire("mesures", {}), "version": "0.0.1"})
    assert faire("lire")["output"]["version"] == generique.VERSION


def test_consigne_des_resumes():
    c = tr.consigne_resume("The bottom takes it straight up his ass, then a flip fuck.", lx.pour_traduire({}))
    assert "bottom = passif" in c and "ass = cul" in c and "flip fuck" in c and "straight = " not in c and "Fesses" not in c
    c = tr.consigne_resume("A bottom", lx.pour_traduire({"1": {"en": "Bottom", "fr": "Receveur", "garder": False, "categorie": "Pratiques", "valide": True}}))
    assert "bottom = Receveur" in c


def test_noms_modifies_et_anglais_apres_apostrophe():
    en = "Marco Lorenzen and Sir Peter watch the boat while his ass rests on the chair, and a flip fuck is told by the two friends."
    fr = "Marco Lorenzan et Sir Peter regardent le bateau pendant que l'ass repose sur la chaise, et les deux amis racontent un flip fuck."
    assert tr.controler(en, fr, []) == ["mot resté en anglais : ass", "nom modifié : Marco Lorenzen → Marco Lorenzan"]
    assert tr.noms_modifies("Scandal in the Vatican, The Swiss Guard", "Scandale au Vatican, La Garde Suisse") == []
    assert tr.controler(en, fr, [], titre="Les garçons")[-1] == "mot à corriger (âge)"


# --- relecture du lexique hors de la page (0.1.4) --------------------------------------------------------------

def test_copier_corriger_coller(banc):
    _, faire, _ = banc
    faire("lexique_proposer"), faire("relever")
    faire("lexique_enregistrer", lignes=json.dumps([{"id": "3", "garder": True, "categorie": "Âge et type", "valide": True}]))
    texte = faire("lexique_copier")["output"]["texte"]
    assert texte.splitlines()[0] == "1 | Blowjob | Pipe | Pratiques | 40" and "3 | Twink | Twink | Âge et type | 9 validé" in texte
    assert "Inutilisé" not in texte
    m = faire("lexique_coller", texte="```\n1 | Blowjob | Suce | pratiques | 40\n3 | Twink | Minet | Physique\n4 | Rareté | Rareté | Physique\n"
              "5 | Mauvais nom | X | Physique\n5 | Gardé | X | Inconnue\n5 | Gardé | Garçons | Physique\n999 | A | B | Lieu\nbla\n```")["output"]["message"]
    assert m.startswith("2 lignes reprises") and "1 déjà validées" in m and "5 refusées" in m
    l = {x["id"]: x for x in faire("lire")["output"]["lexique"]}
    assert (l["1"]["fr"], l["1"]["categorie"], l["1"]["valide"]) == ("Suce", "Pratiques", False)
    assert l["3"]["fr"] == "Twink" and l["4"]["garder"] and l["5"]["fr"] == "Gardé"
    faire("lexique_proposer")                                                              # une correction n'est pas reprise par la base
    assert next(x for x in faire("lire")["output"]["lexique"] if x["id"] == "1")["fr"] == "Suce"


def test_base_modifiee_rafraichit_ce_que_personne_n_a_touche():
    lexique = {"1": {"en": "Big Dick", "fr": "Gros sexe", "garder": False, "categorie": "Physique", "source": "base", "scenes": 1, "valide": False},
               "2": {"en": "Big Cock", "fr": "Gros sexe", "garder": False, "categorie": "Physique", "source": "base", "scenes": 1, "valide": True}}
    assert lx.proposer_base([tag(1, "Big Dick"), tag(2, "Big Cock")], lexique, set()) == []
    assert (lexique["1"]["fr"], lexique["2"]["fr"]) == ("Grosse bite", "Gros sexe")


def test_coller_sans_numero_et_fusions():
    def l(en, **x): return {"en": en, "fr": "", "garder": False, "categorie": "", "scenes": 1, "valide": False, **x}
    lexique = {"1": l("69"), "2": l("Male POV"), "3": l("Male - POV"), "4": l("Young (22–30)"), "5": l("Big Ass", fusion="Ancien")}
    b = lx.coller(lexique, "? | 69 | 69 | Pratiques\n? | Male POV | Male POV | Technique | fusion : Male - POV\n? | Male - POV | Vue subjective | Technique\n"
                  "? | young (22–30) | Jeune (22-30 ans) | Âge et type\n? | Absent | X | Lieu\n? | big ass | Gros cul | Physique\n? | male pov | X | Lieu")
    assert b["reprises"] == 5 and len(b["refusees"]) == 2
    assert lexique["1"]["garder"] and lexique["2"]["fusion"] == "Male - POV" and lexique["3"]["fr"] == "Vue subjective" and "fusion" not in lexique["5"]
    assert lx.copier(lexique).count("| fusion : Male - POV") == 1
    assert lx.coller(lexique, lx.copier(lexique))["reprises"] == 5 and lexique["2"]["fusion"] == "Male - POV"      # aller-retour


# --- étape 1 : tags en français ----------------------------------------------------------------------------------

def _valider(faire, *lignes):
    faire("lexique_proposer")
    faire("lexique_enregistrer", lignes=json.dumps([{"id": i, "fr": fr, "garder": not fr, "categorie": c, "valide": True} for i, fr, c in lignes]))


def _plan(faire):
    return {x["id"]: x for x in faire("tags_lire")["output"]["plan"]}


@pytest.fixture
def ecrit(banc):
    faux, faire, dossier = banc
    faux.tags[0]["parents"] = [{"id": "4"}]
    faux.tags[0]["aliases"] = ["BJ"]
    _valider(faire, ("1", "Pipe", "Pratiques"), ("2", "Sexe oral", "Pratiques"), ("3", "", "Physique"), ("4", "Rare", ""))
    faux.plugins["Generique"] = {"ecritures": True}
    return faux, faire, Donnees(faux.connexion(dossier))


def test_rien_sans_reglage_ni_sauvegarde(ecrit):
    faux, faire, _ = ecrit
    assert "Sauvegarde Stash d'abord" in faire("tags_appliquer", ids='["1"]')["error"]
    for v in (None, False, "true"):
        faux.plugins["Generique"] = {"ecritures": v}
        assert "Écritures coupées" in faire("tags_sauvegarder")["error"]
    assert not faux.ecritures and faire("tags_lire")["output"]["ecritures"] is False


def test_renommer_puis_revenir(ecrit):
    faux, faire, _ = ecrit
    depart = json.loads(json.dumps(faux.tags))
    assert _plan(faire)["1"]["etat"] == "a_faire" and not faux.ecritures
    faire("tags_sauvegarder")
    assert faire("tags_appliquer", ids='["1", "2", "3", "4"]')["output"] == {"faits": 4, "refuses": []}
    t = {x["id"]: x for x in faux.tags}
    cat = {x["name"]: x["id"] for x in faux.tags}
    assert (t["1"]["name"], sorted(t["1"]["aliases"])) == ("Pipe", ["BJ", "Blowjob"])
    assert {p["id"] for p in t["1"]["parents"]} == {"4", cat["Pratiques"]}                  # un parent posé à la main reste
    assert t["3"]["name"] == "Twink" and t["3"]["parents"] == [{"id": cat["Physique"]}] and t["3"]["aliases"] == []
    assert [q for q, _ in faux.ecritures].count("mutation C") == 2                            # une catégorie créée une seule fois
    assert {x["etat"] for x in _plan(faire).values()} == {"fait"}
    faire("lexique_proposer")                                                                # le lexique reste validé après coup
    l = {x["id"]: x for x in faire("lire")["output"]["lexique"]}
    assert l["1"]["valide"] and l["1"]["en"] == "Blowjob" and not l["1"].get("alerte") and cat["Pratiques"] not in l
    h = faire("tags_lire")["output"]["historique"]
    assert faire("tags_annuler", numeros=json.dumps([x["n"] for x in h]))["output"] == {"faits": 4, "refuses": []}
    assert [{k: x[k] for k in ("name", "aliases", "parents")} for x in faux.tags[:8]] == [{k: x[k] for k in ("name", "aliases", "parents")} for x in depart]
    assert faire("tags_annuler", numeros=json.dumps([x["n"] for x in h]))["output"]["faits"] == 0


def test_changer_de_categorie_remplace_l_ancienne(ecrit):
    faux, faire, _ = ecrit
    faire("tags_sauvegarder"), faire("tags_appliquer", ids='["2"]')
    faire("lexique_enregistrer", lignes=json.dumps([{"id": "2", "fr": "Sexe oral", "categorie": "Scénario", "valide": True}]))
    faire("tags_appliquer", ids='["2"]')
    assert [x["name"] for x in faux.tags if {"id": x["id"]} in faux.tags[1]["parents"]] == ["Scénario"]


def test_bloques_et_fusions_jamais_ecrits(ecrit):
    faux, faire, d = ecrit
    faux.tags.append(tag(20, "Pipe", 3))                                                      # nom déjà pris
    faux.tags[1]["name"] = "Changé à la main"
    l = d.lire("lexique", {})
    l["3"]["fusion"] = "Autre"
    d.ecrire("lexique", l)
    p = _plan(faire)
    assert (p["1"]["etat"], p["2"]["etat"], p["3"]["etat"]) == ("bloque", "bloque", "fusion") and "« Pipe »" in p["1"]["raison"]
    faire("tags_sauvegarder")
    assert len(faire("tags_appliquer", ids='["1", "2", "3", "8", "999"]')["output"]["refuses"]) == 5
    assert [q for q, _ in faux.ecritures] == ["mutation S"]


def test_meme_nom_demande_deux_fois():
    l = {"fr": "Pipe", "garder": False, "categorie": "", "valide": True}
    from outils import tags as tg
    p = tg.plan({"1": {"en": "A", **l}, "2": {"en": "B", **l}}, [tag(1, "A"), tag(2, "B")], {})
    assert {x["etat"] for x in p} == {"bloque"}


def test_categorie_deja_prise_rien_n_est_detourne(ecrit):
    faux, faire, _ = ecrit
    faux.tags.append(tag(21, "Divers", 3, alias=["pratiques"]))
    faire("tags_sauvegarder")
    assert "déjà pris par le tag « Divers »" in faire("tags_appliquer", ids='["1"]')["error"] and faux.tags[0]["name"] == "Blowjob"


@pytest.mark.parametrize("panne,faits,nom", [("avant", 0, "Rareté"), ("apres", 1, "Rare")])
def test_panne_pendant_l_ecriture(ecrit, panne, faits, nom):
    faux, faire, d = ecrit
    faire("tags_sauvegarder")
    faux.panne_ecriture = panne
    r = faire("tags_appliquer", ids='["4"]')["output"]
    assert r["faits"] == faits and len(r["refuses"]) == 1 - faits and faux.tags[3]["name"] == nom
    assert [e["etat"] for e in d.lire("historique", [])] == ["fait"] * faits                # l'historique dit vrai


def test_annuler_refuse_si_la_fiche_a_change(ecrit):
    faux, faire, _ = ecrit
    faire("tags_sauvegarder"), faire("tags_appliquer", ids='["1"]')
    faux.tags[0]["aliases"] = [*faux.tags[0]["aliases"], "Ajout à la main"]
    r = faire("tags_annuler", numeros="[1]")["output"]
    assert r["faits"] == 0 and "modifiée depuis" in r["refuses"][0]["raison"] and faux.tags[0]["name"] == "Pipe"


def test_sauvegarde_trop_vieille(ecrit):
    _, faire, d = ecrit
    d.ecrire("sauvegarde", {"date": "x", "a": 1})
    assert "douze heures" in faire("tags_appliquer", ids='["1"]')["error"]


# --- 0.3.0 : descriptions, liens StashDB, fusions -----------------------------------------------------------------

@pytest.fixture(autouse=True)
def sans_pause(monkeypatch):
    from outils import tags as tg
    monkeypatch.setattr(tg, "PAUSE_LIEN", 0)


def test_descriptions_et_liens_ajoutes_jamais_remplaces(ecrit):
    faux, faire, _ = ecrit
    faux.tags[1]["description"] = "Écrite à la main"
    faux.tags[2]["stash_ids"] = [{"endpoint": STASHDB, "stash_id": "deja"}]
    faux.stashdb = {"Blowjob": [{"name": "Blowjob - POV", "alias_list": [], "remote_site_id": "x"}, {"name": "blowjob", "alias_list": [], "remote_site_id": "s1"}],
                    "Oral Sex": [{"name": "Autre", "alias_list": ["Oral sex"], "remote_site_id": "s1"}]}
    m = faire("descriptions_coller", texte="Blowjob | Sucer une bite.\nOral Sex | Autre texte\nInconnu | x\nTwink |\nTwink | Un gamin")["output"]["message"]
    assert m.startswith("2 descriptions reprises ; 3 refusées")
    lus = faire("tags_lire")["output"]
    assert set(lus["a_lier"]) == {"1", "2", "4"} and not faux.ecritures
    assert faire("tags_liens", ids=json.dumps(lus["a_lier"]))["output"]["faits"] == 1         # même lien pour deux tags : le premier seul
    assert faire("tags_lire")["output"]["a_lier"] == [] and not faux.ecritures
    assert _plan(faire)["1"]["ajouts"] == ["description", "lien StashDB"]
    depart = json.loads(json.dumps(faux.tags[:8]))
    faire("tags_sauvegarder"), faire("tags_appliquer", ids='["1", "2", "3", "4"]')
    assert (faux.tags[0]["description"], faux.tags[0]["stash_ids"]) == ("Sucer une bite.", [{"endpoint": STASHDB, "stash_id": "s1"}])
    assert faux.tags[1]["description"] == "Écrite à la main" and faux.tags[2]["stash_ids"][0]["stash_id"] == "deja"
    faire("tags_annuler", numeros="[1, 2, 3, 4]")
    assert [(x["name"], x["description"], x["stash_ids"]) for x in faux.tags[:8]] == [(x["name"], x["description"], x["stash_ids"]) for x in depart]


def test_annuler_un_historique_de_la_0_2_0(ecrit):
    faux, faire, d = ecrit
    faire("tags_sauvegarder"), faire("tags_appliquer", ids='["4"]')
    h = d.lire("historique", [])
    for k in ("description", "stash_ids"):
        h[0]["avant"].pop(k), h[0]["apres"].pop(k)
    d.ecrire("historique", h)
    faux.tags[3]["description"] = "Ajoutée ensuite"
    assert faire("tags_annuler", numeros="[1]")["output"]["faits"] == 1
    assert (faux.tags[3]["name"], faux.tags[3]["description"]) == ("Rareté", "Ajoutée ensuite")


@pytest.mark.parametrize("panne", ["", "apres"])
def test_fusionner(ecrit, panne):
    faux, faire, d = ecrit
    l = d.lire("lexique", {})
    l["2"]["fusion"], l["3"]["fusion"] = "Blowjob", "Disparu"
    d.ecrire("lexique", l)
    faux.tags[4]["parents"] = [{"id": "2"}]                                                    # un sous-tag du doublon
    f = {x["id"]: x for x in faire("tags_lire")["output"]["fusions"]}
    assert f["2"]["vers"] == "Blowjob" and f["3"]["cible"] == "" and "introuvable" in f["3"]["raison"]
    assert "Sauvegarde Stash d'abord" in faire("tags_fusionner", ids='["2"]')["error"]
    faire("tags_sauvegarder"), faire("tags_appliquer", ids='["1"]')                            # la cible a déjà son nom français
    assert next(x for x in faire("tags_lire")["output"]["fusions"] if x["id"] == "2")["vers"] == "Pipe"
    faux.panne_ecriture = panne
    r = faire("tags_fusionner", ids='["2", "3", "1"]')["output"]
    assert r["faits"] == 1 and len(r["refuses"]) == 2
    assert "2" not in {t["id"] for t in faux.tags} and "Oral Sex" in faux.tags[0]["aliases"]
    assert {"id": "1"} in next(t for t in faux.tags if t["id"] == "5")["parents"]
    e = d.lire("fusions", [])[0]
    assert e["de"]["name"] == "Oral Sex" and e["de"]["porteurs"]["scenes"] == ["77"] and e["etat"] == "fait" and "2" not in d.lire("lexique", {})
    assert _plan(faire)["1"]["etat"] == "fait"                                                # le nouvel alias ne redemande rien


def test_fusion_refusee_par_stash(ecrit):
    faux, faire, d = ecrit
    l = d.lire("lexique", {})
    l["2"]["fusion"] = "Blowjob"
    d.ecrire("lexique", l)
    faire("tags_sauvegarder")
    faux.panne_ecriture = "avant"
    r = faire("tags_fusionner", ids='["2"]')["output"]
    assert r["faits"] == 0 and "verrouillée" in r["refuses"][0]["raison"] and d.lire("fusions", []) == [] and "2" in d.lire("lexique", {})
