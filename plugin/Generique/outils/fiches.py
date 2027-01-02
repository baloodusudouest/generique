"""Moteur commun aux fiches (studios, performers) : chercher, proposer, écrire, revenir en arrière.

- Chercher (tâche de Stash) ne fait que lire ; les réponses des bases sont gardées dans `sources_<genre>.json`.
- Un champ vide est proposé au remplissage ; un champ déjà rempli n'est changé que par un clic sur sa différence.
- Une source qui n'est pas reliée à la fiche par un lien (trouvée par le nom) ne remplit rien toute seule.
- Chaque fiche est relue juste avant d'écrire, et l'état d'avant est noté avant d'écrire."""

from __future__ import annotations

import base64
import os
import time
from dataclasses import dataclass, field
from typing import Callable
from urllib.parse import urlsplit

from .donnees import Donnees, maintenant, normaliser
from .stash import Injoignable, Refus, Stash, journal
from .tags import exiger_sauvegarde

GARDE = 90 * 86400                       # une fiche est revue chaque trimestre
PAUSE = 0.4                              # secondes entre deux questions à une base
PAR_APPEL = 10
PAR_PAGE = 20
ECHECS = 5                               # erreurs de suite avant de laisser une base de côté


@dataclass
class Genre:
    nom: str                             # « studio »
    requete_toutes: str
    requete_une: str
    mutation: str
    simples: dict[str, str]              # champ de Stash → libellé
    listes: dict[str, str]
    interroger: Callable                 # (stash, adresse de la base, texte ou identifiant) → résultats normalisés
    candidats: Callable                  # (stash, fiche, adresse, toutes) → fiches possibles pour un lien manquant
    ailleurs: Callable | None = None     # (stash, d, fiche, sources, etat) → autres sources
    sans_ecart: tuple = ("details",)
    plus_long: tuple = ("details",)      # entre plusieurs sources, le texte le plus long gagne (choix du 02/01/2027)
    parent: bool = False
    nettoyer: Callable = lambda f, de: de                    # source gardée → source à proposer
    a_trancher: Callable = lambda champ, a, v, de: True      # cette différence mérite-t-elle une question ?
    autres: dict = field(default_factory=dict)

    @property
    def libelles(self) -> dict[str, str]:
        return {**self.simples, **self.listes, "image": self.autres.get("image", "image"), "parent": "réseau", "stash_ids": "lien"}


def vide(v) -> bool:
    return v is None or v == [] or str(v).strip() in ("", "0", "0.0")


def cle_url(u: str) -> str:
    x = urlsplit((u or "").strip())
    return f"{x.netloc.lower().removeprefix('www.')}{x.path.rstrip('/')}{'?' + x.query if x.query else ''}"


def cle_de(champ: str, v) -> str:
    return cle_url(v) if champ == "urls" else str(v).strip().lower()


def pareil(a, b) -> bool:
    try:
        return float(a) == float(b)
    except (TypeError, ValueError):
        return (normaliser(str(a)) or str(a).strip()) == (normaliser(str(b)) or str(b).strip())


def toutes(stash: Stash, g: Genre) -> list[dict]:
    d = next(iter(stash.requete(g.requete_toutes).values()))
    return next(v for v in d.values() if isinstance(v, list))


def une(stash: Stash, g: Genre, i: str) -> dict | None:
    return next(iter(stash.requete(g.requete_une, {"id": i}).values()))


def lien_de(f: dict, adresse: str) -> str:
    return next((s["stash_id"] for s in f.get("stash_ids") or [] if s["endpoint"] == adresse), "")


def image_absente(f: dict) -> bool:
    return not f.get("image_path") or "default=true" in f["image_path"]


# --- chercher -----------------------------------------------------------------------------------------------

def _liens(f: dict) -> list[str]:
    return sorted(f"{s['endpoint']}|{s['stash_id']}" for s in f.get("stash_ids") or [])


def a_chercher(f: dict, s: dict | None) -> bool:
    return not s or time.time() - s["t"] > GARDE or s.get("liens") != _liens(f)


def chercher_une(stash: Stash, d: Donnees, g: Genre, f: dict, bases: list[dict], touche: list[dict], etat: dict) -> dict | None:
    """Ce que disent les sources d'une fiche ; None si une base n'a pas répondu (la fiche sera redemandée)."""
    res = {"t": time.time(), "liens": _liens(f), "de": [], "candidats": []}
    complet = True
    for b in bases:
        adresse, nom = b["endpoint"], b.get("name") or b["endpoint"]
        e = etat.setdefault(nom, {"suite": 0, "erreurs": 0})
        lien = lien_de(f, adresse)
        principale = "stashdb.org" in adresse
        if not lien and not principale:
            continue
        if e["suite"] >= ECHECS:
            complet = False
            continue
        try:
            if lien:
                # Par identifiant ; une base qui ne sait chercher que par nom est relue par le nom, à identifiant égal.
                trouve = None
                for question in (lien, f["name"]):
                    trouve = next((r for r in g.interroger(stash, adresse, question) if r["id"] == lien), None)
                    time.sleep(PAUSE)
                    if trouve:
                        break
                if trouve:
                    res["de"].append({**trouve, "base": nom, "adresse": adresse, "sur": True})
            else:
                res["candidats"] = g.candidats(stash, f, adresse, touche)
                time.sleep(PAUSE)
            e["suite"] = 0
        except Injoignable as x:
            e["suite"] += 1
            e["erreurs"] += 1
            complet = False
            journal("w", f"Générique : {nom}, {g.nom} {f['id']} — {str(x)[:160]}")
            if e["suite"] == ECHECS:
                journal("w", f"Générique : {nom} laissée de côté après {ECHECS} erreurs de suite")
    if g.ailleurs:
        res["de"] += g.ailleurs(stash, d, f, res["de"], etat)
    return res if complet else None


def chercher(stash: Stash, d: Donnees, g: Genre, bases: list[dict], avance=lambda f: None, limite: int = 0, ids: list[str] | None = None) -> dict:
    fichier = f"sources_{g.nom}"
    fiches = toutes(stash, g)
    connues = d.lire(fichier, {})
    if ids:
        reste = [f for f in fiches if f["id"] in ids]
    else:
        reste = sorted((f for f in fiches if a_chercher(f, connues.get(f["id"]))),
                       key=lambda f: ((connues.get(f["id"]) or {"t": 0})["t"], -(f.get("scene_count") or 0)))
        reste = reste[:limite] if limite else reste
    etat: dict = {}
    neuves: dict[str, dict] = {}
    presentes = {f["id"] for f in fiches}

    def garder():
        """La page peut avoir écrit entre-temps : on relit, on ajoute, on réécrit."""
        if neuves:
            with d.verrou():
                d.ecrire(fichier, {k: v for k, v in {**d.lire(fichier, {}), **neuves}.items() if k in presentes})
            neuves.clear()
    faites, dernier = 0, time.time()
    try:
        for n, f in enumerate(reste, 1):
            s = chercher_une(stash, d, g, f, bases, fiches, etat)
            if s:
                s["de"] += [x for x in (connues.get(f["id"]) or {}).get("de") or [] if x.get("garde")]
                neuves[f["id"]] = s
                faites += 1
            if len(neuves) >= 50 or time.time() - dernier > 60:
                dernier = time.time()
                garder()                                 # tâche annulée : Stash tue le script sans prévenir
            avance(n / len(reste))
    finally:
        garder()
    return {"faites": faites, "reste": len(reste) - faites, "erreurs": {k: v["erreurs"] for k, v in etat.items() if v["erreurs"]}}


# --- proposer -----------------------------------------------------------------------------------------------

def cle_refus(g: Genre, i: str, champ: str, valeur) -> str:
    return f"{g.nom}:{i}:{champ}:{normaliser(str(valeur))[:80]}"


class Contexte:
    """Les autres fiches du même genre : noms pris, liens pris, réseaux."""

    def __init__(self, g: Genre, fiches: list[dict]):
        self.par_id = {f["id"]: f for f in fiches}
        self.par_lien = {(s["endpoint"], s["stash_id"]): f["id"] for f in fiches for s in f.get("stash_ids") or []}
        self.par_nom: dict[str, str] = {}
        for f in fiches:
            for n in [f["name"], *(f.get("aliases") or [])]:
                self.par_nom.setdefault(n.strip().lower(), f["id"])
        self.g = g

    def ancetres(self, i: str) -> set[str]:
        vus: set[str] = set()
        while i and i not in vus:
            vus.add(i)
            i = ((self.par_id.get(i) or {}).get("parent_studio") or {}).get("id")
        return vus

    def trouver(self, adresse: str, p: dict) -> str | None:
        """Fiche de Stash qui correspond à un réseau d'une base : par lien, sinon par nom si elle n'est liée à rien d'autre."""
        i = self.par_lien.get((adresse, p["id"]))
        if i:
            return i
        i = self.par_nom.get(p["nom"].strip().lower())
        return i if i and not lien_de(self.par_id[i], adresse) else None


def proposer(g: Genre, f: dict, s: dict | None, refus: dict, ctx: Contexte) -> dict:
    """{ajouts: {champ: {valeur, de}}, ecarts: [...], images: [...], reseau: {...} ou None}"""
    ajouts: dict[str, dict] = {}
    ecarts: list[dict] = []
    images: list[dict] = []
    reseau = None

    def ecart(champ, actuel, valeur, de, montre=None):
        if not any(e["champ"] == champ for e in ecarts) and cle_refus(g, f["id"], champ, montre or valeur) not in refus:
            ecarts.append({"champ": champ, "actuel": actuel, "valeur": valeur, "montre": montre or valeur, "de": de})

    for de in (s or {}).get("de") or []:
        de = g.nettoyer(f, de)
        nom, sur = de["base"], de.get("sur")
        for champ in g.simples:
            v, a = de["champs"].get(champ), f.get(champ)
            if vide(v) or (champ in ajouts and not (sur and champ in g.plus_long and len(str(v)) > len(str(ajouts[champ]["valeur"])))):
                continue
            if vide(a) and sur:
                if cle_refus(g, f["id"], champ, v) not in refus:
                    ajouts[champ] = {"valeur": v, "de": nom}
            elif vide(a) or (champ not in g.sans_ecart and not pareil(a, v) and g.a_trancher(champ, a, v, de)):
                ecart(champ, a, v, nom)
        if sur:
            for champ in g.listes:
                deja = {cle_de(champ, x) for x in [*(f.get(champ) or []), *ajouts.get(champ, {}).get("valeur", [])]}
                if champ != "urls":
                    deja.add(f["name"].strip().lower())
                for x in de["champs"].get(champ) or []:
                    k = cle_de(champ, x)
                    pris = g.parent and champ != "urls" and ctx.par_nom.get(k, f["id"]) != f["id"]     # alias de studio : unique dans Stash
                    if k and k not in deja and not pris and cle_refus(g, f["id"], champ, x) not in refus:
                        deja.add(k)
                        ajouts.setdefault(champ, {"valeur": [], "de": nom})["valeur"].append(x)
        images += [{"url": u, "de": nom} for u in de.get("images") or [] if u not in {x["url"] for x in images}]
        p = de.get("parent")
        if g.parent and sur and p and "parent" not in ajouts and not reseau:
            i, actuel = ctx.trouver(de["adresse"], p), (f.get("parent_studio") or {}).get("id")
            if not i:
                if not actuel:
                    reseau = {**p, "adresse": de["adresse"]}
            elif i != actuel and f["id"] not in ctx.ancetres(i):
                if actuel:
                    ecart("parent", ctx.par_id[actuel]["name"] if actuel in ctx.par_id else "?", i, nom, ctx.par_id[i]["name"])
                else:
                    ajouts["parent"] = {"valeur": i, "montre": ctx.par_id[i]["name"], "de": nom}
    sures = [x for x in images if any(de["base"] == x["de"] and de.get("sur") for de in s["de"])] if s else []
    if image_absente(f) and sures and cle_refus(g, f["id"], "image", "toutes") not in refus:
        ajouts["image"] = {"valeur": sures[0]["url"], "de": sures[0]["de"]}
    return {"ajouts": ajouts, "ecarts": ecarts, "images": images, "reseau": reseau}


def ecran(stash: Stash, d: Donnees, g: Genre, adresse: str, liste: str, page: int, cherche: str, chemin: Callable) -> dict:
    """Une page de propositions, le compte de chaque liste et les numéros à remplir en lot."""
    fiches, sources, refus = toutes(stash, g), d.lire(f"sources_{g.nom}", {}), d.lire("refus", {})
    ctx = Contexte(g, fiches)
    listes: dict[str, list] = {"a_remplir": [], "a_lier": [], "differences": [], "images": [], "sans_source": [], "toutes": []}
    reseaux: dict[str, dict] = {}
    for f in sorted(fiches, key=lambda f: (-(f.get("scene_count") or 0), f["name"].lower())):
        s = sources.get(f["id"])
        p = proposer(g, f, s, refus, ctx)
        listes["toutes"].append((f, p))
        if p["ajouts"]:
            listes["a_remplir"].append((f, p))
        if p["ecarts"]:
            listes["differences"].append((f, p))
        if p["images"] and not image_absente(f):
            listes["images"].append((f, p))
        if s and not lien_de(f, adresse):
            cands = [c for c in s.get("candidats") or [] if cle_refus(g, f["id"], "stash_ids", c["id"]) not in refus]
            listes["a_lier" if cands else "sans_source"].append((f, {**p, "candidats": [
                {**c, "pris": ctx.par_id[ctx.par_lien[(adresse, c["id"])]]["name"] if (adresse, c["id"]) in ctx.par_lien else ""} for c in cands]}))
        if p["reseau"]:
            r = reseaux.setdefault(p["reseau"]["id"], {**p["reseau"], "enfants": []})
            r["enfants"].append(f["name"])
    c = normaliser(cherche)
    voulues = [(f, p) for f, p in listes.get(liste) or [] if not c or c in normaliser(f["name"])]

    def montrer(f, p):
        return {"id": f["id"], "nom": f["name"], "precision": f.get("disambiguation") or "", "scenes": f.get("scene_count") or 0,
                "image": "" if image_absente(f) else chemin(f["image_path"]),
                "ajouts": [{"champ": k, "libelle": g.libelles[k], "valeur": ", ".join(map(str, v["valeur"])) if isinstance(v["valeur"], list) else v.get("montre") or v["valeur"],
                            "de": v["de"]} for k, v in p["ajouts"].items()],
                "ecarts": [{**e, "libelle": g.libelles[e["champ"]]} for e in p["ecarts"]],
                "images": p["images"][:24], "candidats": p.get("candidats") or []}
    return {"comptes": {k: len(v) for k, v in listes.items()}, "total": len(fiches), "cherchees": sum(1 for f in fiches if f["id"] in sources),
            "a_chercher": sum(1 for f in fiches if a_chercher(f, sources.get(f["id"]))),
            "lot": [f["id"] for f, _ in listes["a_remplir"]], "voulues": len(voulues), "par_page": PAR_PAGE, "par_appel": PAR_APPEL,
            "fiches": [montrer(f, p) for f, p in voulues[page * PAR_PAGE:(page + 1) * PAR_PAGE]],
            "reseaux": sorted(({k: r[k] for k in ("id", "nom", "enfants")} for r in reseaux.values()), key=lambda r: (-len(r["enfants"]), r["nom"].lower()))}


# --- écrire -------------------------------------------------------------------------------------------------

def etat_de(f: dict, champs) -> dict:
    res = {}
    for c in champs:
        if c == "parent":
            res[c] = (f.get("parent_studio") or {}).get("id") or ""
        elif c == "stash_ids":
            res[c] = sorted([s["endpoint"], s["stash_id"]] for s in f.get("stash_ids") or [])
        elif c != "image":
            v = f.get(c)
            res[c] = sorted(v, key=str.lower) if isinstance(v, list) else ("" if vide(v) else v)
    return res


def _entree(champs: dict) -> dict:
    """Valeurs voulues → champs de la mutation."""
    res = {}
    for c, v in champs.items():
        if c == "parent":
            res["parent_id"] = v or None
        elif c == "stash_ids":
            res[c] = [{"endpoint": e, "stash_id": s} for e, s in v]
        else:
            res[c] = v if isinstance(v, list) or not vide(v) else None
    return res


def _garder_image(stash: Stash, d: Donnees, g: Genre, f: dict, chemin: Callable) -> str:
    """Copie l'image en place dans les données du plugin ; rend son nom de fichier."""
    octets, type_ = stash.telecharger(chemin(f["image_path"]))
    dossier = os.path.join(d.dossier, "images")
    os.makedirs(dossier, exist_ok=True)
    nom = f"{g.nom}-{f['id']}-{int(time.time() * 1000)}"
    with open(os.path.join(dossier, nom), "wb") as x:
        x.write(type_.encode() + b"\n" + octets)
    return nom


def _image_gardee(d: Donnees, nom: str) -> str:
    with open(os.path.join(d.dossier, "images", os.path.basename(nom)), "rb") as x:
        type_, octets = x.read().split(b"\n", 1)
    return f"data:{type_.decode()};base64,{base64.b64encode(octets).decode()}"


def ecrire_fiche(stash: Stash, d: Donnees, g: Genre, f: dict, champs: dict, chemin: Callable, image: str = "") -> str:
    """Écrit les champs voulus dans une fiche relue à l'instant ; rend la raison d'un refus, ou « »."""
    avant = etat_de(f, champs)
    entree = {"n": d.numero(f"historique_{g.nom}"), "date": maintenant(), "id": f["id"], "nom": f["name"], "avant": avant, "apres": champs, "etat": "en cours"}
    voulu = {"id": f["id"], **_entree(champs)}
    if image:
        entree["image_avant"] = "" if image_absente(f) else _garder_image(stash, d, g, f, chemin)
        entree["image"] = image
        voulu["image"] = image
    d.ajouter(f"historique_{g.nom}", entree)
    try:
        rendu = next(iter(stash.ecrire(g.mutation, {"i": voulu}, delai=120).values()))
    except Injoignable as x:
        rendu = une(stash, g, f["id"])
        if not rendu or not champs or etat_de(rendu, champs) == avant:          # rien n'a changé : refus franc
            d.ajouter(f"historique_{g.nom}", {"n": entree["n"], "etat": "échec"})
            return str(x)[:160]
    d.ajouter(f"historique_{g.nom}", {"n": entree["n"], "etat": "fait", "apres": etat_de(rendu, champs)})
    return ""


def appliquer(stash: Stash, d: Donnees, g: Genre, choix: list[dict], chemin: Callable) -> dict:
    """choix : [{id, champs: "tout" ou liste, image: adresse facultative}]. « tout » = les champs vides, moins ceux de « sauf » (décochés à l'écran)."""
    exiger_sauvegarde(d)
    sources, refus = d.lire(f"sources_{g.nom}", {}), d.lire("refus", {})
    ctx = Contexte(g, toutes(stash, g)) if g.parent else None
    faits, refuses = 0, []
    for c in choix[:PAR_APPEL]:
        i = str(c["id"])
        f = une(stash, g, i)
        if not f:
            refuses.append({"id": i, "raison": "fiche supprimée entre-temps"})
            continue
        p = proposer(g, f, sources.get(i), refus, ctx or Contexte(g, [f]))
        tout = c.get("champs") == "tout"
        demandes = set(p["ajouts"]) - set(c.get("sauf") or []) if tout else set(c.get("champs") or [])
        champs = {}
        for champ in demandes:
            v = (p["ajouts"].get(champ) or next((e for e in p["ecarts"] if e["champ"] == champ), None) or {}).get("valeur")
            if champ == "image" or vide(v):
                continue
            champs[champ] = sorted([*(f.get(champ) or []), *v], key=str.lower) if champ in g.listes else v
        image = str(c.get("image") or "") or ((p["ajouts"].get("image") or {}).get("valeur", "") if "image" in demandes else "")
        if image and image not in {x["url"] for x in p["images"]}:
            refuses.append({"id": i, "raison": "image inconnue : relance la recherche"})
            continue
        if not champs and not image and tout and p["ajouts"]:
            continue                                        # tout est décoché : rien à écrire, rien à signaler
        if not champs and not image:
            refuses.append({"id": i, "raison": "rien à remplir"})
            continue
        raison = ecrire_fiche(stash, d, g, f, champs, chemin, image)
        if raison:
            refuses.append({"id": i, "raison": raison})
        else:
            faits += 1
            if ctx:
                ctx = Contexte(g, toutes(stash, g))
    return {"faits": faits, "refuses": refuses}


def lier(stash: Stash, d: Donnees, g: Genre, i: str, lien: str, adresse: str, chemin: Callable) -> str:
    """Pose un lien choisi à l'écran. Ce que la base dit de cette fiche devient aussitôt proposé."""
    exiger_sauvegarde(d)
    fichier = f"sources_{g.nom}"
    sources = d.lire(fichier, {})
    cand = next((c for c in (sources.get(i) or {}).get("candidats") or [] if c["id"] == lien), None)
    f = une(stash, g, i)
    if not cand or not f:
        raise Refus("Cette proposition n'existe plus : recharge la page.")
    if lien_de(f, adresse):
        raise Refus("Cette fiche a déjà un lien.")
    raison = ecrire_fiche(stash, d, g, f, {"stash_ids": sorted([*etat_de(f, ["stash_ids"])["stash_ids"], [adresse, lien]])}, chemin)
    if raison:
        raise Refus(raison)
    f = une(stash, g, i)
    sources[i] = {**sources[i], "liens": _liens(f), "candidats": [],
                  "de": [{k: cand[k] for k in ("id", "nom", "champs", "images", "parent")} | {"base": "StashDB", "adresse": adresse, "sur": True}, *sources[i]["de"]]}
    d.ecrire(fichier, sources)
    return f["name"]


def refuser(d: Donnees, g: Genre, i: str, champ: str, valeurs: list) -> None:
    refus = d.lire("refus", {})
    for v in valeurs:
        refus[cle_refus(g, i, champ, v)] = maintenant()
    d.ecrire("refus", refus)


def annuler(stash: Stash, d: Donnees, g: Genre, numeros: list[int], chemin: Callable) -> dict:
    entrees = {e["n"]: e for e in d.journal(f"historique_{g.nom}")}
    faits, refuses = 0, []
    for n in numeros[:PAR_APPEL]:
        e = entrees.get(n)
        if not e or e["etat"] not in ("fait", "en cours") or e.get("creation"):
            refuses.append({"id": str(n), "raison": "rien à annuler"})
            continue
        f = une(stash, g, e["id"])
        if not f or etat_de(f, e["avant"]) != etat_de_apres(e):
            refuses.append({"id": e["id"], "raison": f"« {e['nom']} » a changé depuis : rien n'est touché"})
            continue
        voulu = {"id": f["id"], **_entree(e["avant"])}
        if "image" in e:
            voulu["image"] = _image_gardee(d, e["image_avant"]) if e["image_avant"] else None
        stash.ecrire(g.mutation, {"i": voulu}, delai=120)
        d.ajouter(f"historique_{g.nom}", {"n": n, "etat": "annulé"})
        faits += 1
    return {"faits": faits, "refuses": refuses}


def etat_de_apres(e: dict) -> dict:
    return {k: sorted(v, key=lambda x: x if isinstance(x, list) else x.lower()) if isinstance(v, list) else ("" if vide(v) else v) for k, v in e["apres"].items()}
