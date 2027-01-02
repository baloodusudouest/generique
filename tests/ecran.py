"""Page Générique dans un vrai navigateur, sur un faux Stash : PC et iPhone, aucune erreur ni débordement.
Usage : python tests/ecran.py <node_modules avec react@17 react-dom@17 react-router-dom@5 bootstrap@4> <dossier des captures>"""

import json
import pathlib
import sys
import tempfile

ICI = pathlib.Path(__file__).parent
PLUGIN = ICI.parent / "plugin" / "Generique"
sys.path[:0] = [str(PLUGIN), str(ICI)]

import generique  # noqa: E402
from faux import ANGLAIS, STASHDB, Faux, performer, resultat, scene, studio, tag  # noqa: E402
from outils import empreintes, fiches, scrapers  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

MODULES, SORTIE = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
empreintes.time.sleep = scrapers.time.sleep = fiches.time.sleep = lambda s: None
PAGE = """<!doctype html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><base href="/">
<link rel="stylesheet" href="/m/bootstrap/dist/css/bootstrap.min.css"><link rel="stylesheet" href="/p/generique.css">
<style>body{background:#202b33;color:#f5f8fa}a{color:#48aff0}.nav-tabs{border-color:#394b59}.text-input,.input-control{background:#30404d;color:#f5f8fa;border:0}</style></head>
<body><nav id="barre"></nav><div id="racine"></div>
<script src="/m/react/umd/react.production.min.js"></script><script src="/m/react-dom/umd/react-dom.production.min.js"></script>
<script src="/m/react-router-dom/umd/react-router-dom.min.js"></script>
<script>window.PluginApi={React,libraries:{ReactRouterDOM},register:{route:(r,C)=>{window.P=C}},patch:{before:(n,f)=>{window.N=f}}}</script>
<script src="/p/generique.js"></script>
<script>const R=ReactRouterDOM;ReactDOM.render(React.createElement(R.MemoryRouter,null,React.createElement("div",{className:"d-flex justify-content-end"},N({})[0].children),React.createElement(P)),document.getElementById("racine"))</script></body></html>"""


def main():
    noms = ["Blowjob", "Oral Sex", "Twink", "Un nom de tag particulièrement long qui ne tient pas sur une ligne", "Gym", "Fellation"] + [f"Tag {i}" for i in range(70)]
    faux = Faux([scene(i) for i in range(1, 9)] + [scene(i, lien=True, details=ANGLAIS * (1 + i % 3)) for i in range(20, 80)],
                [tag(i, n, 90 - i) for i, n in enumerate(noms, 1)])
    IMG = f"http://127.0.0.1:{faux.port}/image.svg"
    faux.studios = [studio(1, "Studio Un", 40, "s1"), studio(2, "Un studio au nom vraiment très long pour un téléphone", 9, "s2", image_path="http://x/image.svg"), studio(3, "Studio Trois", 5)]
    reseau = {"name": "Grand Réseau", "remote_site_id": "r1", "urls": [], "image": None, "aliases": ""}
    faux.fiches = {("Studio", STASHDB, q): [{"name": n, "remote_site_id": r, "aliases": "Alias A, Alias B", "urls": ["https://www.un-site-au-nom-interminable.example/avec/un/chemin/sans/espace"],
                                             "image": IMG, "details": None, "parent": reseau}]
                   for q, n, r in (("s1", "Studio Un", "s1"), ("s2", "Deux", "s2"), ("Studio Trois", "Studio Trois", "s3"))}
    faux.performers = [performer(1, "Marco Inventé", 30, "p1", hair_color="Black"), performer(2, "Luca Faux", 8), performer(3, "Autre Inventé", 2, "p3", image_path="http://x/image.svg")]
    bio = "Acteur inventé pour les essais, né dans une ville qui n'existe pas. " * 6
    for q, n, r in (("p1", "Marco Inventé", "p1"), ("p2", "Lucas F.", "p2"), ("p3", "Autre Inventé", "p3")):
        faux.fiches[("Performer", STASHDB, q)] = [{"name": n, "remote_site_id": r, "images": [IMG, IMG + "?2", IMG + "?3"], "aliases": "Luca Faux", "urls": ["https://site-a.example/marco"], "height": "180",
                                                   "hair_color": "Brunette", "tattoos": "Left arm: rose, compass; Chest: eagle; Back: whole back piece with a dragon"}]
    faux.scrapers = [{"id": f"Site{i}", "name": f"Site {i}", "performer": {"urls": ["site-a.example"] if i == 1 else [], "supported_scrapes": ["URL", "NAME"]}} for i in range(1, 9)]
    faux.pages = {"https://site-a.example/marco": {"name": "M", "details": bio, "weight": "80", "penis_length": "18", "circumcised": "Cut"}}
    faux.scenes_de = {"2": [{"id": str(i), "title": f"Une scène au titre assez long {i}", "date": "2020-01-01", "studio": {"name": "Studio Un"}, "paths": {"screenshot": "http://x/image.svg"}, "files": [],
                             "stash_ids": [{"endpoint": STASHDB, "stash_id": f"x{i}"}], "performers": [{"id": "2", "name": "Luca Faux", "stash_ids": []}]} for i in (50, 51, 52)]}
    scrapers._lire_json = lambda url: {}
    faux.taches = {"Générique : chercher les performers": {"mode": "fiches_chercher", "genre": "performer"}, "Générique : chercher les studios": {"mode": "fiches_chercher", "genre": "studio"}}
    faux.bases[STASHDB] = {"1": [resultat("a", "OSHASH", "oshash1")], "2": [resultat("b", "PHASH", "phash2")],
                           **{str(i): [{"title": "Officielle", "remote_site_id": f"x{i}", "performers": [{"name": "Lucas F.", "remote_site_id": "p2"}]}] for i in (50, 51, 52)},
                           "3": [resultat("c", "PHASH", "phash3", confirmations=1), resultat("d", "PHASH", "x")]}
    with tempfile.TemporaryDirectory() as dossier, sync_playwright() as pw:
        faux.operation = lambda a: generique.principal({"server_connection": faux.connexion(dossier), "args": a}).get("output") \
            or {"error": "refusé"}

        def fichier(chemin):
            if "image" in chemin:
                return 200, b'<svg xmlns="http://www.w3.org/2000/svg" width="200" height="120"><rect width="200" height="120" fill="#7d5125"/></svg>', "image/svg+xml"
            if chemin == "/":
                return 200, PAGE.encode(), "text/html; charset=utf-8"
            f = MODULES / chemin[3:] if chemin.startswith("/m/") else PLUGIN / chemin[3:] if chemin.startswith("/p/") else None
            if not f or not f.is_file():
                return 404, b"", "text/plain"
            return 200, f.read_bytes(), "text/css" if f.suffix == ".css" else "text/javascript"
        faux.fichier = fichier
        nav = pw.chromium.launch()
        for nom, taille in (("pc", (1280, 900)), ("iphone", (390, 844))):
            p = nav.new_page(viewport={"width": taille[0], "height": taille[1]})
            erreurs = []
            p.on("dialog", lambda x: x.accept())
            p.on("pageerror", lambda e: erreurs.append(str(e)))
            p.on("console", lambda m: m.type == "error" and "favicon" not in str(m.location) and erreurs.append(m.text))

            def voir(quoi):
                p.wait_for_timeout(300)
                large = p.evaluate("document.documentElement.scrollWidth - innerWidth")
                assert large <= 0, f"{nom} {quoi} : débordement de {large} px"
                p.screenshot(path=str(SORTIE / f"{nom}-{quoi}.png"), full_page=True)
            p.goto(f"http://127.0.0.1:{faux.port}/")
            p.get_by_role("button", name="Calculer").click()
            p.get_by_text("8 scènes sans lien").wait_for()
            voir("mesures")
            p.get_by_role("tab", name="Lexique").click()
            if nom == "pc":
                p.get_by_role("button", name="Proposer le lexique").click()
                p.wait_for_timeout(5000)
            voir("lexique")
            p.get_by_text("Copier ou coller tout").click()
            p.get_by_role("button", name="Copier le lexique").click()
            p.get_by_text("ligne").first.wait_for()
            p.wait_for_function("document.querySelector('.gen-relecture textarea').value.includes('Blowjob | Pipe')")
            voir("relecture")
            p.get_by_role("button", name="Reprendre les lignes").click()
            p.get_by_text("reprises comme propositions").wait_for()
            p.get_by_text("Copier ou coller tout").click()
            if nom == "pc":
                champ = p.get_by_label("Nom français de Gym")
                champ.fill("Salle de sport !")
                champ.locator("xpath=ancestor::li").get_by_role("button", name="Valider").click()
                p.get_by_role("button", name="Validés (1)").click()
                assert p.get_by_label("Nom français de Gym").input_value() == "Salle de sport !"
                p.get_by_role("button", name="Même nom").click()
                voir("collisions")
            p.get_by_role("tab", name="Tags", exact=True).click()
            if nom == "pc":
                p.get_by_text("Écritures coupées").wait_for()
                assert p.get_by_role("button", name="Sauvegarder Stash").is_disabled()
                faux.plugins["Generique"] = {"ecritures": True}
                p.get_by_role("tab", name="Mesures").click()
                p.get_by_role("tab", name="Tags", exact=True).click()
                p.get_by_role("button", name="Sauvegarder Stash").click()
                p.get_by_text("sauvegarde faite, dans le").wait_for()
                p.get_by_role("button", name="Appliquer tout (1)").click()
                p.get_by_text("1 tag modifié.").wait_for()
                assert any(t["name"] == "Salle de sport !" and t["aliases"] == ["Gym"] for t in faux.tags)
            p.get_by_role("button", name="Faits (1)" if nom == "pc" else "À faire (1)", exact=True).click()
            p.get_by_text("Historique : 1 changement").click()
            voir("tags")
            n = 10 if nom == "pc" else 20                         # un doublon par écran
            faux.operation({"mode": "lexique_coller", "texte": f"? | Tag {n} | Tag {n} | Lieu | fusion : Tag {n + 1}"})
            i = next(t["id"] for t in faux.tags if t["name"] == f"Tag {n}")
            faux.operation({"mode": "lexique_enregistrer", "lignes": json.dumps([{"id": i, "garder": True, "categorie": "Lieu", "valide": True}])})
            p.get_by_role("tab", name="Mesures").click()
            p.get_by_role("tab", name="Tags", exact=True).click()
            p.get_by_text("Coller des descriptions").click()
            p.get_by_label("Descriptions en texte").fill("Gym | La scène se passe dans une salle de sport.")
            p.get_by_role("button", name="Reprendre les descriptions").click()
            p.get_by_text("1 descriptions reprises").wait_for()
            p.get_by_text("Doublons à fusionner : 1").click()
            voir("fusions")
            p.get_by_role("button", name="Fusionner le tag coché").click()
            p.get_by_text("1 tag fusionné.").wait_for()
            assert not any(t["name"] == f"Tag {n}" for t in faux.tags)
            p.get_by_role("tab", name="Studios").click()
            if nom == "pc":
                p.get_by_role("button", name="Chercher 3 studios").click()
                p.get_by_text("3 studios cherchés sur 3").wait_for()
            p.get_by_text("Réseaux absents de Stash : 1").click()
            voir("studios")
            for liste in ("Lien à choisir", "Images"):
                p.get_by_role("button", name=liste).click()
                p.locator(".gen-cartes li").first.wait_for()
                voir("studios-" + liste.split()[0].lower())
            if nom == "pc":
                p.get_by_role("button", name="À remplir").click()
                case = p.locator(".gen-cartes li", has_text="Studio Un").locator("input[type=checkbox]").nth(1)
                case.uncheck()
                p.get_by_role("button", name="Images").click()
                p.get_by_role("button", name="À remplir").click()
                assert not case.is_checked()                 # le choix reste d'une liste à l'autre
                p.get_by_role("button", name="Remplir tout (2)").click()
                p.get_by_text("2 studios modifiés.").wait_for()
                p.get_by_role("button", name="À remplir (1)").wait_for()
                p.get_by_role("button", name="Lien à choisir").click()
                p.get_by_role("button", name="C'est lui").click()
                p.get_by_text("« Studio Trois » est lié").wait_for()
                faux.studios[2]["stash_ids"] = []
                faux.operation({"mode": "fiches_chercher", "genre": "studio", "id": "3"})
            p.get_by_role("tab", name="Performers").click()
            if nom == "pc":
                p.get_by_role("button", name="Chercher 3 performers").click()
                p.get_by_text("3 performers cherchés sur 3").wait_for()
            p.get_by_text("Sites interrogés").click()
            p.get_by_text("Site 8").wait_for()
            voir("performers")
            for liste in ("Lien à choisir", "Différences", "Images"):
                p.get_by_role("button", name=liste).click()
                p.locator(".gen-cartes li").first.wait_for()
                voir("performers-" + liste.split()[0].lower())
            if nom == "pc":
                p.get_by_role("button", name="Différences").click()
                p.get_by_role("button", name="Changer cheveux de Marco Inventé").click()
                p.get_by_text("1 performer modifié.").wait_for()
                faux.performers[0]["hair_color"] = "Black"
                p.get_by_role("button", name="Toutes").click()
                p.get_by_role("button", name="Chercher ailleurs par le nom").first.click()
                p.get_by_text("rien trouvé ailleurs").wait_for()
            assert not erreurs, erreurs
            p.close()
        nav.close()
    faux.serveur.shutdown()
    print("page : PC et iPhone, aucune erreur, aucun débordement")


main()
