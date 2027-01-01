"""Fusion des tags en double, notés « fusion : X » dans le lexique.

Une fusion est définitive : seule la sauvegarde de Stash la défait. La fiche absorbée est donc exportée avant, avec la
liste de tout ce qui la portait."""

from __future__ import annotations

from .donnees import Donnees, maintenant
from .lexique import normaliser
from .stash import MUT_TAG_FUSIONNER, Injoignable, Stash, journal
from .tags import PAR_APPEL, REQ_NOMS, exiger_sauvegarde

REQ_FICHE = ("query F($id: ID!) { findTag(id: $id) { id name description aliases parents { id } children { id }"
             " stash_ids { endpoint stash_id } } }")
PORTEURS = {"scenes": "findScenes(scene_filter: $f, filter: {per_page: -1}) { scenes { id } }",
            "groups": "findGroups(group_filter: $f, filter: {per_page: -1}) { groups { id } }",
            "performers": "findPerformers(performer_filter: $f, filter: {per_page: -1}) { performers { id } }",
            "studios": "findStudios(studio_filter: $f, filter: {per_page: -1}) { studios { id } }"}
TYPES = {"scenes": "SceneFilterType", "groups": "GroupFilterType", "performers": "PerformerFilterType", "studios": "StudioFilterType"}


def prevues(lexique: dict, tags: list[dict]) -> list[dict]:
    """Une ligne par doublon validé. La cible est cherchée par son nom anglais d'origine, gardé dans le lexique."""
    par_id = {t["id"]: t for t in tags}
    par_en: dict[str, list[str]] = {}
    for i, l in lexique.items():
        if i in par_id and not l.get("fusion"):
            par_en.setdefault(l["en"], []).append(i)
            if normaliser(l["en"]) != l["en"]:
                par_en.setdefault("~" + normaliser(l["en"]), []).append(i)
    res = []
    for i, l in lexique.items():
        if not l.get("fusion") or not l.get("valide") or i not in par_id:
            continue
        cibles = par_en.get(l["fusion"]) or par_en.get("~" + normaliser(l["fusion"])) or []
        ligne = {"id": i, "nom": par_id[i]["name"], "scenes": par_id[i].get("scene_count") or 0}
        if len(cibles) == 1:
            c = par_id[cibles[0]]
            ligne.update(cible=c["id"], vers=c["name"], scenes_cible=c.get("scene_count") or 0)
        else:
            ligne.update(cible="", vers=l["fusion"], raison="tag cible introuvable" if not cibles else "plusieurs tags cibles possibles")
        res.append(ligne)
    return sorted(res, key=lambda x: (-x["scenes"], x["nom"].lower()))


def _exporter(stash: Stash, fiche: dict) -> dict:
    f = {"tags": {"value": [fiche["id"]], "modifier": "INCLUDES", "depth": 0}}
    porteurs = {}
    for nom, texte in PORTEURS.items():
        r = stash.requete(f"query P($f: {TYPES[nom]}) {{ {texte} }}", {"f": f})
        porteurs[nom] = [x["id"] for x in next(iter(r.values()))[nom]]
    return {**fiche, "porteurs": porteurs}


def fusionner(stash: Stash, d: Donnees, ids: list[str]) -> dict:
    exiger_sauvegarde(d)
    lexique, faites = d.lire("lexique", {}), d.lire("fusions", [])
    faits, refuses = 0, []
    for i in ids[:PAR_APPEL]:
        ligne = next((x for x in prevues(lexique, stash.requete(REQ_NOMS)["findTags"]["tags"]) if x["id"] == i), None)
        if not ligne or not ligne["cible"]:
            refuses.append({"id": i, "raison": (ligne or {}).get("raison") or "plus à fusionner"})
            continue
        source = stash.requete(REQ_FICHE, {"id": i}).get("findTag")
        cible = stash.requete(REQ_FICHE, {"id": ligne["cible"]}).get("findTag")
        if not source or not cible:
            refuses.append({"id": i, "raison": "tag supprimé entre-temps"})
            continue
        entree = {"date": maintenant(), "de": _exporter(stash, source), "vers": {"id": cible["id"], "name": cible["name"]}, "etat": "en cours"}
        faites.append(entree)
        d.ecrire("fusions", faites)                                    # exporté sur disque avant de fusionner
        demande = {"source": [i], "destination": cible["id"]}
        # Stash oublie les sous-tags de la fiche absorbée : ils passent à la cible.
        enfants = {x["id"] for x in source["children"]} - {cible["id"], *(x["id"] for x in cible["children"]), *(p["id"] for p in cible["parents"])}
        if enfants:
            demande["values"] = {"id": cible["id"], "child_ids": sorted({x["id"] for x in cible["children"] if x["id"] != i} | enfants, key=int)}
        erreur = ""
        try:
            stash.ecrire(MUT_TAG_FUSIONNER, {"i": demande}, delai=300)
        except Injoignable as e:
            erreur = str(e)[:160]
        if erreur and stash.requete(REQ_FICHE, {"id": i}).get("findTag"):      # toujours là : rien n'a été fusionné
            faites.pop()
            refuses.append({"id": i, "raison": erreur})
        else:
            entree["etat"] = "fait"
            lexique.pop(i, None)
            d.ecrire("lexique", lexique)
            faits += 1
        d.ecrire("fusions", faites)
    journal("i", f"Générique : {faits} tags fusionnés, {len(refuses)} laissés")
    return {"faits": faits, "refuses": refuses}
