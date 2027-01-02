"""Studios (et moteur commun des fiches), sur un faux Stash. Noms inventés."""

import json
import pathlib
import sys
import threading

import pytest

RACINE = pathlib.Path(__file__).parent.parent / "plugin" / "Generique"
sys.path[:0] = [str(RACINE), str(pathlib.Path(__file__).parent)]

import generique  # noqa: E402
from faux import STASHDB, TPDB, Faux, performer, studio  # noqa: E402
from outils import fiches as fi, nettoyage, performers as pf, scrapers as sc  # noqa: E402
from outils.donnees import Donnees  # noqa: E402

RESEAU = {"name": "Grand Réseau", "remote_site_id": "r1", "urls": ["https://reseau.example"], "image": "https://img.example/r1.png", "aliases": ""}


def rep(nom, rid, parent=None, image="https://img.example/logo.png", **autres):
    return {"name": nom, "remote_site_id": rid, "aliases": "Alias A, Alias B", "urls": ["https://www.un.example/"], "image": image, "details": None, "parent": parent, **autres}


@pytest.fixture
def banc(tmp_path, monkeypatch):
    monkeypatch.setattr(fi.time, "sleep", lambda s: None)
    faux = Faux(studios=[studio(1, "Studio Un", 40, "s1"), studio(2, "Studio Deux", 9, "s2", urls=["http://un.example"]), studio(3, "Studio Trois", 5), studio(4, "Inconnu", 1),
                         studio(5, "Alias B", 2, "s5", image_path="http://localhost:9999/studio/5/image?t=1", parent=4)])
    faux.fiches = {("Studio", STASHDB, "s1"): [rep("Studio Un", "s1", RESEAU)], ("Studio", STASHDB, "s2"): [rep("Studio Deux", "s2", RESEAU, image=None)],
                   ("Studio", STASHDB, "Studio Trois"): [rep("Studio Trois", "s3")],
                   ("Studio", STASHDB, "s5"): [rep("Alias B", "s5", {**RESEAU, "remote_site_id": "s1", "name": "Studio Un"})]}
    faux.fichier = lambda chemin: (200, b"ancienne image", "image/png")
    faux.plugins["Generique"] = {"ecritures": True}

    def faire(mode, erreur=False, **args):
        r = generique.principal({"server_connection": faux.connexion(tmp_path), "args": {"mode": mode, "genre": "studio",
                                 **{k: json.dumps(v) if isinstance(v, list) else v for k, v in args.items()}}})
        assert ("error" in r) == erreur, r
        return r.get("error") if erreur else r["output"]
    yield faux, faire, tmp_path
    faux.serveur.shutdown()


def voir(faire, liste="a_remplir", **a):
    return {f["nom"]: f for f in faire("fiches_lire", liste=liste, **a)["fiches"]}


def test_chercher_ne_fait_que_lire(banc):
    faux, faire, _ = banc
    assert "5 fiches cherchées" in faire("fiches_chercher")["message"]
    assert not faux.ecritures and not any(q.startswith("mutation") for q in faux.recus)
    d = faire("fiches_lire")
    assert d["comptes"] == {"a_remplir": 3, "a_lier": 1, "differences": 1, "images": 1, "sans_source": 1, "toutes": 5}
    assert d["a_chercher"] == 0 and "0 fiches" in faire("fiches_chercher")["message"]          # rien à redemander avant trois mois


def test_ce_qui_est_propose(banc):
    _, faire, _ = banc
    faire("fiches_chercher")
    d = voir(faire)
    un = {a["champ"]: a["valeur"] for a in d["Studio Un"]["ajouts"]}
    assert un == {"aliases": "Alias A", "urls": "https://www.un.example/", "image": "https://img.example/logo.png"}          # « Alias B » est le nom d'un autre studio
    assert "urls" not in {a["champ"] for a in d["Studio Deux"]["ajouts"]}                    # même adresse écrite autrement
    e = voir(faire, "differences")["Alias B"]["ecarts"][0]
    assert (e["champ"], e["actuel"], e["montre"]) == ("parent", "Inconnu", "Studio Un")


def test_remplir_puis_revenir(banc):
    faux, faire, _ = banc
    faire("fiches_chercher")
    avant = json.loads(json.dumps(faux.studios[0]))
    assert "Sauvegarde" in faire("fiches_appliquer", erreur=True, choix=[{"id": "1", "champs": "tout"}])
    faire("tags_sauvegarder")
    assert faire("fiches_appliquer", choix=[{"id": "1", "champs": "tout"}]) == {"faits": 1, "refuses": []}
    s = faux.studios[0]
    assert s["aliases"] == ["Alias A"] and s["recue"] == "https://img.example/logo.png" and s["parent_studio"] is None
    assert faire("fiches_appliquer", choix=[{"id": "1", "champs": "tout"}])["refuses"][0]["raison"] == "rien à remplir"
    n = faire("fiches_lire")["actifs"]
    assert faire("fiches_annuler", numeros=n)["faits"] == 1
    assert {k: v for k, v in faux.studios[0].items() if k != "recue"} == avant
    assert faire("fiches_annuler", numeros=n)["refuses"][0]["raison"] == "rien à annuler"


def test_remplir_tout_laisse_les_cases_decochees(banc):
    faux, faire, _ = banc
    faire("fiches_chercher")
    faire("tags_sauvegarder")
    liens = list(faux.studios[0]["urls"])
    tous = ["aliases", "urls", "image"]
    avant = json.loads(json.dumps(faux.studios[0]))
    assert faire("fiches_appliquer", choix=[{"id": "1", "champs": "tout", "sauf": tous}]) == {"faits": 0, "refuses": []}
    assert faux.studios[0] == avant
    assert faire("fiches_appliquer", choix=[{"id": "1", "champs": "tout", "sauf": ["urls"]}])["faits"] == 1
    assert faux.studios[0]["urls"] == liens and faux.studios[0]["aliases"] == ["Alias A"]
    assert [a["champ"] for a in voir(faire, "a_remplir")["Studio Un"]["ajouts"]] == ["urls"]


def test_une_difference_seulement_sur_clic(banc):
    faux, faire, _ = banc
    faire("fiches_chercher")
    faire("tags_sauvegarder")
    faire("fiches_appliquer", choix=[{"id": "5", "champs": "tout"}])
    assert faux.studios[4]["parent_studio"] == {"id": "4"}
    faire("fiches_refuser", id="5", champ="parent", valeurs=["Studio Un"])
    assert not voir(faire, "differences")
    (banc[2] / "plugin_data/generique/refus.json").unlink()
    faire("fiches_appliquer", choix=[{"id": "5", "champs": ["parent"]}])
    assert faux.studios[4]["parent_studio"] == {"id": "1"}


def test_image_remplacee_et_rendue(banc):
    faux, faire, _ = banc
    faire("fiches_chercher")
    faire("tags_sauvegarder")
    assert faire("fiches_appliquer", choix=[{"id": "5", "champs": [], "image": "https://ailleurs.example/x.png"}])["refuses"]      # adresse jamais proposée
    faire("fiches_appliquer", choix=[{"id": "5", "champs": [], "image": "https://img.example/logo.png"}])
    faire("fiches_annuler", numeros=faire("fiches_lire")["actifs"])
    assert faux.studios[4]["recue"] == "data:image/png;base64,YW5jaWVubmUgaW1hZ2U="


def test_reseau_cree_puis_relie(banc):
    faux, faire, _ = banc
    faire("fiches_chercher")
    faire("tags_sauvegarder")
    assert faire("fiches_lire")["reseaux"] == [{"id": "r1", "nom": "Grand Réseau", "enfants": ["Studio Un", "Studio Deux"]}]
    assert faire("studios_reseaux", ids=["r1"])["faits"] == 1
    assert faire("studios_reseaux", ids=["r1"])["refuses"][0]["raison"] == "réseau déjà dans Stash"
    nouveau = faux.studios[-1]["id"]
    faire("fiches_appliquer", choix=[{"id": "1", "champs": ["parent"]}, {"id": "2", "champs": ["parent"]}])
    assert [s["parent_studio"] for s in faux.studios[:2]] == [{"id": nouveau}] * 2


def test_un_studio_n_est_jamais_son_propre_ancetre(banc):
    faux, faire, _ = banc
    faux.studios[0]["parent_studio"] = {"id": "5"}
    faire("fiches_chercher")
    assert "Alias B" not in voir(faire, "differences")


def test_lien_choisi(banc):
    faux, faire, _ = banc
    faire("fiches_chercher")
    faire("tags_sauvegarder")
    assert voir(faire, "a_lier")["Studio Trois"]["candidats"][0]["indices"] == ["même nom"]
    faire("fiches_lier", erreur=True, id="3", lien="autre")
    faire("fiches_lier", id="3", lien="s3")
    assert faux.studios[2]["stash_ids"] == [{"endpoint": STASHDB, "stash_id": "s3"}]
    assert "Studio Trois" in voir(faire) and not voir(faire, "a_lier")


def test_descriptions_collees_gardees_apres_une_recherche(banc):
    faux, faire, _ = banc
    assert faire("studios_coller", texte="Studio Un | Studio inventé.\nAbsent | x\nStudio Deux |")["message"].startswith("1 descriptions reprises ; 2 refusées")
    faire("fiches_chercher")
    faire("tags_sauvegarder")
    faire("fiches_appliquer", choix=[{"id": "1", "champs": ["details"]}])
    assert faux.studios[0]["details"] == "Studio inventé."


def test_nom_de_studio_avec_une_barre(banc):
    faux, faire, _ = banc
    faux.studios[3]["name"] = "Un | Deux"
    assert faire("studios_coller", texte="Un | Deux | Réseau inventé.")["message"] == "1 descriptions reprises"


def test_base_en_panne_rien_n_est_perdu(banc):
    faux, faire, _ = banc
    faux.bases_en_panne = {STASHDB}
    assert "5 à redemander" in faire("fiches_chercher")["message"]
    faux.bases_en_panne = set()
    assert "5 fiches cherchées" in faire("fiches_chercher")["message"]


@pytest.mark.parametrize("panne,faits", [("avant", 0), ("apres", 1)])
def test_panne_pendant_l_ecriture(banc, panne, faits):
    faux, faire, _ = banc
    faire("fiches_chercher")
    faire("tags_sauvegarder")
    faux.panne_ecriture = panne
    assert faire("fiches_appliquer", choix=[{"id": "1", "champs": ["aliases"]}])["faits"] == faits
    assert len(faire("fiches_lire")["actifs"]) == faits


def test_annuler_refuse_si_la_fiche_a_change(banc):
    faux, faire, _ = banc
    faire("fiches_chercher")
    faire("tags_sauvegarder")
    faire("fiches_appliquer", choix=[{"id": "1", "champs": ["aliases"]}])
    faux.studios[0]["aliases"] = ["À la main"]
    assert "a changé depuis" in faire("fiches_annuler", numeros=faire("fiches_lire")["actifs"])["refuses"][0]["raison"]
    assert faux.studios[0]["aliases"] == ["À la main"]


def test_base_qui_ne_connait_pas_les_identifiants(banc):
    faux, faire, _ = banc
    faux.studios.append(studio(6, "Studio Six", 1, "t6", base=TPDB))
    faux.fiches[("Studio", TPDB, "Studio Six")] = [rep("Homonyme", "autre"), rep("Studio Six", "t6", details="Texte")]
    faire("fiches_chercher")
    assert "description" in {a["libelle"] for a in voir(faire)["Studio Six"]["ajouts"]}


# --- performers ---------------------------------------------------------------------------------------------

BIO = "Acteur inventé pour les essais, né dans une ville qui n'existe pas. "


def pers(nom, rid, **autres):
    return {"name": nom, "remote_site_id": rid, "images": [f"https://img.example/{rid}.jpg"], "urls": [], "aliases": "", **autres}


@pytest.fixture
def acteurs(banc, monkeypatch):
    faux, faire, dossier = banc
    monkeypatch.setattr(sc.time, "sleep", lambda s: None)
    monkeypatch.setattr(sc, "BASES_NOM", {"site b"})
    monkeypatch.setattr(sc, "_lire_json", lambda url: {"query": {"pages": {"1": {"extract": BIO * 2, "categories": [{"title": "Category:Gay pornographic film actors"}]}}}})
    faux.performers = [performer(1, "Marco Inventé", 30, "p1", hair_color="Black"), performer(2, "Luca Faux", 8), performer(3, "Sans Rien", 1)]
    faux.fiches.update({("Performer", STASHDB, "p1"): [pers("Marco Inventé", "p1", birthdate="1990-01-02", height="180", hair_color="Brunette", gender="Male", country="FR",
                                                            tattoos="Left arm", fake_tits="Na", aliases="Marc I., Marco Inventé", urls=["https://site-a.example/marco", "https://en.wikipedia.org/wiki/Marco"])],
                        ("Performer", STASHDB, "Luca Faux"): [pers("Luca Faux", "h1", birthdate="1970-01-01")],
                        ("Performer", STASHDB, "p2"): [pers("Lucas F.", "p2", aliases="Luca Faux")]})
    faux.scrapers = [{"id": "SiteA", "name": "Site A", "performer": {"urls": ["site-a.example"], "supported_scrapes": ["URL"]}},
                     {"id": "SiteB", "name": "Site B", "performer": {"urls": ["site-b.example"], "supported_scrapes": ["URL", "NAME"]}},
                     {"id": "builtin_autotag", "name": "Auto Tag", "performer": {"urls": [], "supported_scrapes": ["FRAGMENT"]}}]
    faux.pages = {"https://site-a.example/marco": pers("Autre graphie", None, details="<p>" + BIO + "</p>", weight="80 kg", penis_length="18,5", circumcised="Uncut", height="175"),
                  "https://site-b.example/luca": pers("Luca Faux", None, weight="70", details=BIO * 3)}
    faux.par_nom = {("SiteB", "Luca Faux"): [{"name": "Luca Faux", "urls": ["https://site-b.example/luca"]}]}
    faux.scenes_de = {"2": [{"id": str(i), "title": f"Scène {i}", "date": "2020-01-01", "studio": {"name": "S"}, "paths": {"screenshot": "http://localhost:9999/scene/1/screenshot?t=1"}, "files": [],
                             "stash_ids": [{"endpoint": STASHDB, "stash_id": f"x{i}"}],
                             "performers": [{"id": "2", "name": "Luca Faux", "stash_ids": []}, {"id": "1", "name": "M", "stash_ids": [{"endpoint": STASHDB, "stash_id": "p1"}]}]} for i in (50, 51)]}
    faux.bases[STASHDB] = {str(i): [{"title": f"Officielle {i}", "remote_site_id": f"x{i}", "performers": [{"name": "Marco", "remote_site_id": "p1"}, {"name": "Lucas F.", "remote_site_id": "p2"}]}] for i in (50, 51)}

    def agir(mode, erreur=False, **args):
        return faire(mode, erreur, **{"genre": "performer", **args})
    return faux, agir


def champs(f):
    return {a["champ"]: (a["valeur"], a["de"]) for a in f["ajouts"]}


def test_performer_tous_les_champs(acteurs):
    faux, faire = acteurs
    faire("fiches_chercher")
    assert not faux.ecritures
    c = champs(voir(faire)["Marco Inventé"])
    assert c["height_cm"] == (180, "StashDB") and c["weight"] == (80, "Site A") and c["penis_length"] == (18.5, "Site A") and c["circumcised"] == ("UNCUT", "Site A")
    assert c["gender"] == ("MALE", "StashDB") and "fake_tits" not in c and "hair_color" not in c
    assert c["details"] == ((BIO * 2).strip(), "Wikipédia")                                   # la plus longue
    assert c["alias_list"] == ("Marc I.", "StashDB")                                          # jamais le nom vu sur un site
    assert voir(faire, "differences")["Marco Inventé"]["ecarts"][0]["actuel"] == "Black"


def test_performer_ecrit_puis_rendu(acteurs):
    faux, faire = acteurs
    faire("fiches_chercher")
    faire("tags_sauvegarder")
    avant = json.loads(json.dumps(faux.performers[0]))
    assert faire("fiches_appliquer", choix=[{"id": "1", "champs": "tout"}])["faits"] == 1
    assert faux.performers[0]["penis_length"] == 18.5 and faux.performers[0]["hair_color"] == "Black"
    assert faire("fiches_annuler", numeros=faire("fiches_lire")["actifs"])["faits"] == 1
    assert {k: v for k, v in faux.performers[0].items() if k != "recue"} == avant


def test_candidat_par_les_scenes_communes(acteurs):
    """L'homonyme exact passe derrière celui que StashDB crédite dans les mêmes scènes, sous un autre nom."""
    faux, faire = acteurs
    faire("fiches_chercher")
    un, deux = voir(faire, "a_lier")["Luca Faux"]["candidats"]
    assert un["id"] == "p2" and un["indices"][0] == "crédité dans 2 de tes 2 scènes reconnues" and un["scenes"][0]["base"] == "StashDB : Officielle 50"
    assert un["scenes"][0]["image"].startswith("/scene/") and deux["id"] == "h1"
    assert "Sans Rien" in voir(faire, "sans_source")
    faire("fiches_refuser", id="2", champ="stash_ids", valeurs=["p2", "h1"])
    assert not voir(faire, "a_lier")


def test_trouve_par_le_nom_jamais_en_lot(acteurs):
    faux, faire = acteurs
    faire("fiches_chercher")
    faire("performers_par_nom", id="2")
    assert "Luca Faux" not in voir(faire)
    e = {x["champ"]: x for x in voir(faire, "differences")["Luca Faux"]["ecarts"]}
    assert e["weight"]["de"] == "Site B (trouvé par le nom)" and e["details"]["de"] == "Wikipédia (trouvé par le nom)"
    faire("tags_sauvegarder")
    faire("fiches_appliquer", choix=[{"id": "2", "champs": ["weight"]}])
    assert faux.performers[1]["weight"] == 70


def test_site_decoche_ou_en_panne(acteurs):
    faux, faire = acteurs
    assert [s["nom"] for s in faire("scrapers_lire")["scrapers"]] == ["Site A", "Site B"]
    faire("scrapers_choisir", id="SiteA", coche=False)
    faire("fiches_chercher")
    assert "weight" not in champs(voir(faire)["Marco Inventé"])
    faire("scrapers_choisir", id="SiteA", coche=True)
    faux.pages = {}
    assert "Site A : 1 erreurs" in faire("fiches_chercher", id="1")["message"]


def test_sites_lus_ensemble_et_enregistrement_chaque_minute(acteurs, monkeypatch):
    faux, faire = acteurs
    faux.performers[0]["urls"] = ["https://site-b.example/luca"]
    barriere = threading.Barrier(2, timeout=5)                # ne passe que si les deux sites sont demandés en même temps
    vraie = pf.demander
    monkeypatch.setattr(pf, "demander", lambda *a: barriere.wait() is not None and vraie(*a))
    temps = iter(range(0, 10**6, 61))
    monkeypatch.setattr(fi.time, "time", lambda: float(next(temps)))
    ecrits, ecrire = [], Donnees.ecrire
    monkeypatch.setattr(Donnees, "ecrire", lambda self, nom, x: (ecrits.append(nom), ecrire(self, nom, x))[1])
    faire("fiches_chercher")
    assert ecrits.count("sources_performer") >= 3              # trois fiches, une par « minute »
    m = champs(voir(faire)["Marco Inventé"])
    assert m["weight"] and m["details"][0].startswith(BIO.strip()[:20])


def test_nettoyage_des_valeurs_des_sites():
    f = {"gender": "MALE"}
    def net(base="Site", fiche=f, **c):
        return nettoyage.nettoyer(fiche, {"base": base, "champs": c})["champs"]
    an = nettoyage.time.localtime().tm_year
    x = net("Men.com", fiche={**f, "height_cm": 180}, weight=34, measurements='8.5"', career_end=str(an - 1))
    assert x["weight"] == 75 and x["measurements"] is None and x["penis_length"] == 21.6 and x["career_end"] is None
    # livres converties, valeurs justes gardées, zone douteuse et absurde écartées
    assert [net(fiche={**f, "height_cm": 183}, weight=p)["weight"] for p in (190, 160, 145, 120, 86, 55, 500)] == [86, 73, None, 120, 86, None, None]
    assert [net(weight=p)["weight"] for p in (190, 90, 34)] == [None, 90, None]                  # taille inconnue : on ne devine pas
    assert [net(penis_length=p)["penis_length"] for p in (8.5, 20, 60, 2)] == [21.6, 20, None, None]
    assert net("IAFD", career_end=str(an - 3))["career_end"] and net("IAFD", fiche={**f, "death_date": "2025"}, career_end=str(an - 1))["career_end"]
    assert [net(piercings=v)["piercings"] for v in ("NoneEar", "None", "None, Ear", "EarNipple", "Lower lip")] == ["Ear", None, "Ear", "Ear, Nipple", "Lower lip"]
    assert net(tattoos="None, Calf left calf: two figures")["tattoos"] == "Calf left calf: two figures"
    assert [net(country=v)["country"] for v in ("Portuguese", "Montreal, QC", "FR", "UK")] == ["PT", None, "FR", "GB"]
    assert net(eye_color="blue eyed")["eye_color"] == "Blue" and net(ethnicity="white people")["ethnicity"] == "Caucasian"
    assert net(urls=["https://stashdb.org/performers/1", "https://a.example"])["urls"] == ["https://a.example"]
    assert net(fake_tits="Natural")["fake_tits"] is None and net(fiche={"gender": "FEMALE"}, fake_tits="Natural")["fake_tits"] == "Natural"
    assert nettoyage.proches("height_cm", 178, 177) and not nettoyage.proches("height_cm", 173, 165)
    assert nettoyage.proches("birthdate", "1981-01-25", "1981") and not nettoyage.proches("birthdate", "1984-10-21", "1986-10-21")


def test_un_site_remplit_mais_ne_conteste_que_les_dates(acteurs):
    faux, faire = acteurs
    faux.performers[0].update(weight=60, eye_color="Blue", birthdate="1991-05-05")
    faux.pages["https://site-a.example/marco"].update(eye_color="Brown", birthdate="1990-01-02", hair_color="Red")
    faire("fiches_chercher")
    assert {e["champ"] for e in voir(faire, "differences")["Marco Inventé"]["ecarts"]} == {"birthdate", "hair_color"}


def test_par_nom_seulement_les_bases_utiles(acteurs):
    faux, faire = acteurs
    modele = next(s for s in faux.scrapers if s["name"] == "Site B")
    faux.scrapers += [{**modele, "id": n, "name": n} for n in ("Javbus", "MrDeepFakes", "stash sqlite")]
    vus = {s["nom"]: s["par_nom"] for s in faire("scrapers_lire")["scrapers"]}
    assert vus == {"Javbus": False, "Site A": False, "Site B": True}


def test_wikipedia_par_nom_seulement_un_acteur_porno(monkeypatch):
    monkeypatch.setattr(sc.time, "sleep", lambda s: None)
    monkeypatch.setattr(sc, "_lire_json", lambda url: {"query": {"pages": {"1": {"extract": BIO, "categories": [{"title": "Category:Footballers"}]}}}})
    assert sc.wikipedia(nom="Marco Inventé") == "" and sc.wikipedia(url="https://en.wikipedia.org/wiki/Marco") == BIO
    assert sc.wikipedia(url="https://ailleurs.example/wiki/Marco") == ""
