"""Faux Stash et faux relais stash-plex, sur un vrai petit serveur HTTP. Données inventées (dépôt public)."""

from __future__ import annotations

import json
import re
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

STASHDB, TPDB = "https://stashdb.org/graphql", "https://theporndb.net/graphql"
ANGLAIS = ("Marco and his friend Luca are at the lake when the rain starts. They run to the cabin and wait for the storm to pass, "
           "and then Marco lights the fire while Luca looks for dry towels. The two men talk for hours about the old boat, the "
           "neighbours and the long winter that is coming, until the sun is back over the water. ")


def scene(i, lien=False, emp=(("oshash", None), ("phash", None)), **autres):
    i = str(i)
    return {"id": i, "title": f"Titre {i}", "date": "2024-05-06", "details": "", "urls": [], "paths": {"screenshot": None},
            "studio": {"id": str(int(i) % 7 + 1), "name": f"Studio {int(i) % 7 + 1}"},
            "performers": [{"id": "1", "name": "Marco Inventé"}], "tags": [{"id": "1"}],
            "stash_ids": [{"endpoint": STASHDB, "stash_id": f"lien-{i}"}] if lien else [],
            "files": [{"basename": f"f{i}.mp4", "duration": 1200.0,
                       "fingerprints": [{"type": t, "value": v or f"{t}{i}"} for t, v in emp]}], **autres}


def resultat(rid, algo, hash_, duree=1200, confirmations=5, **autres):
    return {"title": f"Trouvé {rid}", "date": "2024-05-06", "remote_site_id": rid, "duration": duree,
            "studio": {"name": "Studio Trouvé"},
            "fingerprints": [{"algorithm": algo, "hash": hash_, "duration": duree, "submissions": confirmations}], **autres}


def tag(i, nom, scenes=3, alias=()):
    return {"id": str(i), "name": nom, "description": "", "aliases": list(alias), "image_path": "x?default=true",
            "scene_count": scenes, "stash_ids": [], "parents": []}


def studio(i, nom, scenes=3, lien="", parent=None, base=STASHDB, **autres):
    return {"id": str(i), "name": nom, "details": "", "aliases": [], "urls": [], "image_path": f"http://localhost:9999/studio/{i}/image?default=true",
            "scene_count": scenes, "parent_studio": {"id": str(parent)} if parent else None, "child_studios": [],
            "stash_ids": [{"endpoint": base, "stash_id": lien}] if lien else [], **autres}


def performer(i, nom, scenes=3, lien="", **autres):
    vides = dict.fromkeys(("disambiguation", "gender", "birthdate", "death_date", "country", "ethnicity", "hair_color", "eye_color", "height_cm", "weight",
                           "penis_length", "circumcised", "measurements", "fake_tits", "tattoos", "piercings", "career_start", "career_end", "details"))
    return {"id": str(i), "name": nom, **vides, "alias_list": [], "urls": [], "image_path": f"http://localhost:9999/performer/{i}/image?default=true",
            "scene_count": scenes, "stash_ids": [{"endpoint": STASHDB, "stash_id": lien}] if lien else [], **autres}


class Faux:
    def __init__(self, scenes=(), tags=(), studios=(), performers=(), groupes=()):
        self.scenes, self.tags = list(scenes), list(tags)
        self.studios, self.performers, self.groupes = list(studios), list(performers), list(groupes)
        self.bases = {STASHDB: {}, TPDB: {}}                   # base → {scène : résultats}
        self.bases_en_panne: set[str] = set()
        self.recus: list[str] = []
        self.demandes: dict[str, dict] = {}
        self.ia = True
        self.modeles = ["translategemma:12b", "mistral-nemo:latest", "qwen2.5:14b", "qwen2.5:7b", "qwen2.5vl:7b"]
        self.plugins = {"PlexSync": {"adresse": "", "jeton": "j"}, "Bobine": {"nom_tag_film": "Mon Film"}}
        self.ecritures: list = []
        self.stashdb: dict = {}                                # nom cherché → tags de StashDB
        self.fiches: dict = {}                                 # ("Studio" ou "Performer", base, question) → réponses
        self.scrapers: list = []
        self.pages: dict = {}                                  # adresse → réponse du scraper (None : en erreur)
        self.par_nom: dict = {}                                # (scraper, nom) → réponses
        self.scenes_de: dict = {}                              # performer → ses scènes
        self.taches: dict = {}                                 # nom de tâche → arguments
        self.panne_ecriture = ""
        self.operation = None                                  # pour la page : fonction(args) → sortie du script
        faux = self

        class Porte(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, *a):
                pass

            def rendre(self, code, corps, type_="application/json"):
                octets = corps if isinstance(corps, bytes) else json.dumps(corps).encode()
                self.send_response(code)
                self.send_header("Content-Type", type_)
                self.send_header("Content-Length", str(len(octets)))
                self.end_headers()
                self.wfile.write(octets)

            def do_GET(self):
                if self.path == "/traduire/etat":
                    return self.relais({})
                code, corps, type_ = faux.fichier(self.path)
                self.rendre(code, corps, type_)

            def do_POST(self):
                corps = json.loads(self.rfile.read(int(self.headers["Content-Length"])) or b"{}")
                if self.path.startswith("/traduire"):
                    return self.relais(corps)
                faux.recus.append(corps["query"])
                self.rendre(200, faux.graphql(corps["query"], corps.get("variables") or {}))

            def relais(self, corps):
                if self.headers.get("X-Stash-Plex-Jeton") != "j":
                    return self.rendre(403, {"detail": "jeton refusé"})
                self.rendre(200, faux.relais(self.path, corps))

        self.serveur = ThreadingHTTPServer(("127.0.0.1", 0), Porte)
        self.port = self.serveur.server_port
        self.plugins["PlexSync"]["adresse"] = f"http://127.0.0.1:{self.port}"
        threading.Thread(target=self.serveur.serve_forever, daemon=True).start()

    def fichier(self, chemin):
        return 404, b"", "text/plain"

    def connexion(self, dossier):
        return {"Scheme": "http", "Host": "0.0.0.0", "Port": self.port, "Dir": str(dossier)}

    def ecrire(self, q, v):
        """Mêmes règles que Stash : nom et alias uniques (sans casse), alias égal au nom ignoré."""
        self.ecritures.append((q.split("(")[0], v["i"]))
        if self.panne_ecriture == "avant":
            return {"errors": [{"message": "base verrouillée"}]}
        i = v["i"]
        if "backupDatabase" in q:
            return {"data": {"backupDatabase": None}}
        for genre, liste in (("studio", self.studios), ("performer", self.performers)):
            if f"{genre}Create" in q:
                liste.append(studio(900 + len(liste), i["name"], 0, stash_ids=i["stash_ids"], urls=i["urls"]))
                return {"data": {f"{genre}Create": liste[-1]}}
            if f"{genre}Update" in q:
                f = next(x for x in liste if x["id"] == i["id"])
                for k, x in i.items():
                    if k == "parent_id":
                        f["parent_studio"] = {"id": x} if x else None
                    elif k == "image":
                        f["image_path"] = f"http://localhost:9999/{genre}/{i['id']}/image" + ("" if x else "?default=true")
                        f["recue"] = x
                    else:
                        f[k] = x
                return {"errors": [{"message": "réponse perdue"}]} if self.panne_ecriture == "apres" else {"data": {f"{genre}Update": f}}
        if "tagsMerge" in q:
            s = next(t for t in self.tags if t["id"] == i["source"][0])
            c = next(t for t in self.tags if t["id"] == i["destination"])
            self.tags.remove(s)
            c.update(aliases=[*c["aliases"], s["name"], *s["aliases"]], scene_count=c["scene_count"] + s["scene_count"])
            c["stash_ids"] = c["stash_ids"] or s["stash_ids"]
            for t in self.tags:
                t["parents"] = [p for p in t["parents"] if p["id"] != s["id"]]
                if t["id"] in (i.get("values") or {}).get("child_ids", []) and {"id": c["id"]} not in t["parents"]:
                    t["parents"].append({"id": c["id"]})
            return {"errors": [{"message": "réponse perdue"}]} if self.panne_ecriture == "apres" else {"data": {"tagsMerge": {"id": c["id"]}}}
        noms = [i["name"], *i.get("aliases", [])]
        for t in self.tags:
            if t["id"] != i.get("id") and {n.lower() for n in noms} & {n.lower() for n in [t["name"], *t["aliases"]]}:
                return {"errors": [{"message": f"tag with name '{t['name']}' already exists"}]}
        if "tagCreate" in q:
            self.tags.append(tag(900 + len(self.tags), i["name"], 0))
            return {"data": {"tagCreate": self.tags[-1]}}
        t = next(t for t in self.tags if t["id"] == i["id"])
        t.update(name=i["name"], aliases=[a for a in i["aliases"] if a.lower() != i["name"].lower()], parents=[{"id": p} for p in i["parent_ids"]])
        t.update({k: i[k] for k in ("description", "stash_ids") if k in i})
        return {"errors": [{"message": "réponse perdue"}]} if self.panne_ecriture == "apres" else {"data": {"tagUpdate": t}}

    def graphql(self, q, v):
        if q.startswith("mutation") and "runPlugin" not in q:
            return self.ecrire(q, v)
        for genre, liste in (("Studio", self.studios), ("Performer", self.performers)):
            if f"find{genre}(" in q:
                return {"data": {f"find{genre}": next((x for x in liste if x["id"] == v["id"]), None)}}
            if f"scrapeSingle{genre}(" in q and "$e" in q:
                if v["e"] in self.bases_en_panne:
                    return {"errors": [{"message": "base en panne"}]}
                return {"data": {f"scrapeSingle{genre}": self.fiches.get((genre, v["e"], v["q"]), [])}}
        if "listScrapers" in q:
            return {"data": {"listScrapers": self.scrapers}}
        if "scrapePerformerURL" in q or "scrapeSceneURL" in q:
            r = self.pages.get(v["u"])
            return {"data": {"x": r}} if r else {"errors": [{"message": "site en erreur"}]}
        if "scraper_id" in q:
            return {"data": {"x": self.par_nom.get((v["s"], v["q"]), [])}}
        if q.startswith("query V("):
            return {"data": {"findScenes": {"scenes": self.scenes_de.get(v["f"]["performers"]["value"][0], [])}}}
        if "findTag(" in q:
            t = next((t for t in self.tags if t["id"] == v["id"]), None)
            return {"data": {"findTag": t and {**t, "children": [{"id": x["id"]} for x in self.tags if {"id": t["id"]} in x["parents"]]}}}
        if "scrapeSingleTag" in q:
            return {"data": {"scrapeSingleTag": self.stashdb.get(v["q"], [])}}
        if q.startswith("query P("):
            champ = q.split("{ ")[1].split("(")[0]
            liste = champ[4:].lower()
            return {"data": {champ: {liste: [{"id": "77"}] if liste == "scenes" else []}}}
        if "scrapeMultiScenes" in q:
            if v["e"] in self.bases_en_panne:
                return {"errors": [{"message": "base en panne"}]}
            return {"data": {"scrapeMultiScenes": [self.bases[v["e"]].get(i, []) for i in v["ids"]]}}
        if "stashBoxes" in q:
            assert "api_key" not in q
            return {"data": {"configuration": {"general": {"stashBoxes": [
                {"name": "ThePornDB", "endpoint": TPDB}, {"name": "StashDB", "endpoint": STASHDB}]}}}}
        if "configuration { plugins" in q:
            return {"data": {"configuration": {"plugins": self.plugins}}}
        if "findScenes" in q:
            d = (v["p"] - 1) * v["n"]
            return {"data": {"findScenes": {"count": len(self.scenes), "scenes": self.scenes[d:d + v["n"]]}}}
        for champ, liste in (("findTags", "tags"), ("findStudios", "studios"), ("findPerformers", "performers"), ("findGroups", "groups")):
            if champ in q:
                return {"data": {champ: {liste: self.groupes if liste == "groups" else getattr(self, liste)}}}
        if "runPluginOperation" in q:
            return {"data": {"runPluginOperation": self.operation(v["a"])}}
        if "runPluginTask" in q:
            self.operation(self.taches.get(v["t"], {"mode": "calculer"}))
            return {"data": {"runPluginTask": "1"}}
        if "findJob" in q:
            return {"data": {"findJob": {"status": "FINISHED", "progress": 1, "error": None}}}
        return {"errors": [{"message": "requête inconnue"}]}

    def relais(self, chemin, corps):
        if chemin == "/traduire/etat":
            return {"modeles": self.modeles if self.ia else [], "ia_joignable": self.ia}
        if chemin == "/traduire":
            for d in corps["demandes"]:
                assert re.fullmatch(r"[0-9a-f]{16,64}", d["cle"]) and 0 < len(d["texte"]) <= 12000 and len(d["consigne"]) <= 12000
                self.demandes[d["cle"]] = d
            return {"deposees": len(corps["demandes"])}
        return {"resultats": {c: self.repondre(self.demandes[c]) for c in corps["cles"] if c in self.demandes}}

    def repondre(self, d):
        if not self.ia:
            return {"etat": "attente", "texte": "", "secondes": 0}
        if "lexique" in d["consigne"][:60]:
            r = {"tags": [{"en": n, "fr": f"français {n.lower()}", "garder": n == "Gardé", "categorie": "Lieu"} for n in d["texte"].split("\n")]}
        else:
            r = {"titre": "Titre traduit", "resume": ("Marco et son ami Luca sont au bord du lac quand la pluie commence. Ils courent jusqu'à la "
                 "cabane et attendent la fin de l'orage, puis Marco allume le feu pendant que Luca cherche des serviettes sèches. ") * 2}
        texte = json.dumps(r, ensure_ascii=False) if d["json"] else f"{r['titre']}\n\n{r['resume']}"
        return {"etat": "fait", "texte": texte, "secondes": 12.5}
