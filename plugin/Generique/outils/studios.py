"""Studios : logo, réseau, liens, autres noms. StashDB ne donne pas de description : elles sont collées à la main."""

from __future__ import annotations

from .donnees import Donnees, maintenant
from .fiches import Contexte, Genre, toutes
from .stash import MUT_STUDIO_CREER, MUT_STUDIO_MODIFIER, Stash
from .tags import exiger_sauvegarde

CHAMPS = "id name details aliases urls image_path scene_count parent_studio { id } stash_ids { endpoint stash_id }"
REQ = ("query S($e: String!, $q: String!) { scrapeSingleStudio(source: {stash_box_endpoint: $e}, input: {query: $q})"
       " { name details aliases urls image remote_site_id parent { name aliases urls image remote_site_id } } }")
COLLEES = "Descriptions collées"


def decouper(x) -> list[str]:
    return [a.strip() for a in str(x or "").split(",") if a.strip()]


def _norme(r: dict) -> dict:
    p = r.get("parent")
    return {"id": r.get("remote_site_id") or "", "nom": r["name"], "images": [r["image"]] if str(r.get("image") or "").startswith("http") else [],
            "champs": {"details": r.get("details"), "aliases": decouper(r.get("aliases")), "urls": r.get("urls") or []},
            "parent": {"id": p["remote_site_id"], "nom": p["name"], "urls": p.get("urls") or [], "image": p.get("image") or ""} if p and p.get("remote_site_id") else None}


def interroger(stash: Stash, adresse: str, question: str) -> list[dict]:
    return [_norme(r) for r in stash.requete(REQ, {"e": adresse, "q": question}).get("scrapeSingleStudio") or [] if r]


def candidats(stash: Stash, f: dict, adresse: str, _toutes) -> list[dict]:
    """StashDB ne rend un studio que si le nom est exact."""
    return [{**r, "indices": ["même nom"] + ([f"réseau : {r['parent']['nom']}"] if r["parent"] else []), "scenes": []} for r in interroger(stash, adresse, f["name"])]


STUDIO = Genre("studio", f"query {{ findStudios(filter: {{per_page: -1}}) {{ studios {{ {CHAMPS} }} }} }}",
               f"query U($id: ID!) {{ findStudio(id: $id) {{ {CHAMPS} }} }}", MUT_STUDIO_MODIFIER,
               {"details": "description"}, {"aliases": "autres noms", "urls": "liens"}, interroger, candidats, parent=True, autres={"image": "logo"})


def coller(stash: Stash, d: Donnees, texte: str) -> dict:
    """« nom du studio | description » : gardées comme une source, écrites seulement dans une fiche sans description."""
    fiches = toutes(stash, STUDIO)
    par_nom = {f["name"].strip().lower(): f for f in fiches}
    sources = d.lire("sources_studio", {})
    reprises, refusees = 0, []
    for ligne in str(texte or "").splitlines():
        if not ligne.strip():
            continue
        nom, _, description = (x.strip() for x in ligne.rpartition("|"))          # un nom de studio peut contenir une barre
        f = par_nom.get(nom.lower())
        if not f or not description or len(description) > 1000:
            refusees.append(f"{nom[:40]} : {'studio inconnu' if not f else 'description vide ou trop longue'}")
            continue
        s = sources.setdefault(f["id"], {"t": 0, "liens": [], "de": [], "candidats": []})
        s["de"] = [x for x in s["de"] if x["base"] != COLLEES] + [
            {"base": COLLEES, "sur": True, "garde": True, "adresse": "", "id": "", "nom": f["name"], "images": [], "parent": None, "champs": {"details": description}}]
        reprises += 1
    d.ecrire("sources_studio", sources)
    return {"reprises": reprises, "refusees": refusees}


def creer_reseaux(stash: Stash, d: Donnees, ids: list[str], adresse: str) -> dict:
    """Crée les réseaux cochés. Les studios ne sont pas reliés ici : leur réseau devient une ligne « à remplir »."""
    exiger_sauvegarde(d)
    sources = d.lire("sources_studio", {})
    connus = {de["parent"]["id"]: de["parent"] for s in sources.values() for de in s["de"] if de.get("parent")}
    faits, refuses = 0, []
    for i in ids[:10]:
        ctx, p = Contexte(STUDIO, toutes(stash, STUDIO)), connus.get(i)
        if not p or ctx.trouver(adresse, p):
            refuses.append({"id": i, "raison": "réseau déjà dans Stash" if p else "réseau inconnu : relance la recherche"})
            continue
        nom = p["nom"] if p["nom"].strip().lower() not in ctx.par_nom else f"{p['nom']} (Network)"
        if nom.strip().lower() in ctx.par_nom:
            refuses.append({"id": i, "raison": f"le nom « {nom} » est déjà pris"})
            continue
        cree = stash.ecrire(MUT_STUDIO_CREER, {"i": {"name": nom, "urls": p["urls"], "stash_ids": [{"endpoint": adresse, "stash_id": i}],
                                                     **({"image": p["image"]} if p["image"].startswith("http") else {})}}, delai=120)["studioCreate"]
        d.ajouter("historique_studio", {"n": d.numero("historique_studio"), "date": maintenant(), "id": cree["id"], "nom": nom,
                                        "avant": {}, "apres": {}, "etat": "créé", "creation": True})
        faits += 1
    return {"faits": faits, "refuses": refuses}
