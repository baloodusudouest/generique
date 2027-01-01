"""Étape 1 : noms français, anglais en alias, catégorie parente. Seul module qui fait écrire Stash, tag par tag.

Chaque fiche est relue juste avant l'écriture ; l'état d'avant est noté dans l'historique avant d'écrire, pour pouvoir
revenir en arrière même après une coupure."""

from __future__ import annotations

import time

from .donnees import Donnees, maintenant
from .lexique_base import CATEGORIES
from .stash import MUT_SAUVEGARDE, MUT_TAG_CREER, MUT_TAG_MODIFIER, Injoignable, Refus, Stash, journal

REQ_TAG = "query T($id: ID!) { findTag(id: $id) { id name aliases parents { id } } }"
REQ_NOMS = "query { findTags(filter: {per_page: -1}) { tags { id name aliases scene_count parents { id } } } }"
PAR_APPEL = 10
SAUVEGARDE_VALABLE = 12 * 3600          # secondes


def lire_tags(stash: Stash) -> list[dict]:
    return stash.requete(REQ_NOMS)["findTags"]["tags"]


def etat_de(t: dict) -> dict:
    return {"name": t["name"], "aliases": sorted(t.get("aliases") or [], key=str.lower),
            "parents": sorted((p["id"] for p in t.get("parents") or []), key=int)}


def _bas(x: str) -> str:
    return (x or "").strip().lower()


def pareils(a: dict, b: dict) -> bool:
    """Stash ne garde ni l'ordre des alias ni un alias égal au nom."""
    def alias(x): return {_bas(v) for v in x["aliases"]} - {_bas(x["name"])}
    return a["name"] == b["name"] and alias(a) == alias(b) and set(a["parents"]) == set(b["parents"])


def voulu(l: dict, t: dict, categories: dict[str, str]) -> dict:
    """Fiche souhaitée. `categories` : {nom de catégorie : id du tag} ; une catégorie pas encore créée vaut « ? »."""
    avant = etat_de(t)
    nom = l["en"] if l["garder"] else l["fr"]
    alias, vus = [], {_bas(nom)}
    for a in [*avant["aliases"], avant["name"], l["en"]]:
        if _bas(a) and _bas(a) not in vus:
            vus.add(_bas(a))
            alias.append(a)
    maison = set(categories.values())
    parents = [p for p in avant["parents"] if p not in maison]        # une seule catégorie maison à la fois
    if l.get("categorie"):
        parents.append(categories.get(l["categorie"], "?"))
    return {"name": nom, "aliases": alias, "parents": parents}


def plan(lexique: dict, tags: list[dict], categories: dict[str, str]) -> list[dict]:
    """Une ligne par tag validé : à faire, déjà fait, bloqué (avec la raison) ou gardé pour les fusions."""
    pris: dict[str, dict[str, str]] = {}
    for t in tags:
        for n in [t["name"], *(t.get("aliases") or [])]:
            pris.setdefault(_bas(n), {})[t["id"]] = t["name"]
    demandes: dict[str, list[str]] = {}
    for i, l in lexique.items():
        if l.get("valide") and not l.get("fusion"):
            demandes.setdefault(_bas(l["en"] if l["garder"] else l["fr"]), []).append(i)
    res = []
    for t in tags:
        l = lexique.get(t["id"])
        if not l or not l.get("valide"):
            continue
        ligne = {"id": t["id"], "scenes": t.get("scene_count") or 0, "nom": t["name"], "categorie": l.get("categorie") or ""}
        if l.get("fusion"):
            res.append({**ligne, "vers": t["name"], "etat": "fusion", "raison": f"à fusionner avec {l['fusion']}"})
            continue
        v = voulu(l, t, categories)
        ligne["vers"] = v["name"]
        autres = [n for i, n in pris.get(_bas(v["name"]), {}).items() if i != t["id"]]
        if t["name"] not in (l["en"], v["name"]):
            ligne.update(etat="bloque", raison="renommé dans Stash depuis la validation")
        elif autres:
            ligne.update(etat="bloque", raison=f"nom déjà pris par « {autres[0]} »")
        elif len(demandes[_bas(v["name"])]) > 1:
            ligne.update(etat="bloque", raison="deux tags validés auraient ce nom")
        elif pareils(v, etat_de(t)):
            ligne["etat"] = "fait"
        else:
            ligne["etat"] = "a_faire"
        res.append(ligne)
    return sorted(res, key=lambda x: (-x["scenes"], x["nom"].lower()))


def sauvegarder(stash: Stash, d: Donnees) -> None:
    """Copie de la base (sans les images, que cette étape ne touche pas) dans le dossier de sauvegarde de Stash."""
    stash.ecrire(MUT_SAUVEGARDE, {"i": {"download": False, "includeBlobs": False}}, delai=1500)
    d.ecrire("sauvegarde", {"date": maintenant(), "a": time.time()})


def exiger_sauvegarde(d: Donnees) -> None:
    if time.time() - (d.lire("sauvegarde", {}).get("a") or 0) > SAUVEGARDE_VALABLE:
        raise Refus("Sauvegarde Stash d'abord : la dernière faite par Générique a plus de douze heures, ou n'existe pas.")


def _categorie(stash: Stash, d: Donnees, nom: str, tags: list[dict], categories: dict[str, str]) -> str:
    """Tag de la catégorie, créé au besoin. Un tag ou un alias qui porte déjà ce nom n'est jamais détourné."""
    ids = {t["id"] for t in tags}
    if categories.get(nom) in ids:
        return categories[nom]
    for t in tags:
        if _bas(nom) in {_bas(t["name"]), *map(_bas, t.get("aliases") or [])}:
            raise Refus(f"Le nom de catégorie « {nom} » est déjà pris par le tag « {t['name']} » : renomme-le, puis recommence.")
    cree = stash.ecrire(MUT_TAG_CREER, {"i": {"name": nom, "description": "Catégorie de tags créée par Générique.",
                                            "ignore_auto_tag": True}})["tagCreate"]
    categories[nom] = cree["id"]
    d.ecrire("categories", categories)
    tags.append({"id": cree["id"], "name": nom, "aliases": [], "parents": [], "scene_count": 0})
    return cree["id"]


def _ecrire(stash: Stash, tag_id: str, v: dict) -> dict:
    t = stash.ecrire(MUT_TAG_MODIFIER, {"i": {"id": tag_id, "name": v["name"], "aliases": v["aliases"], "parent_ids": v["parents"]}})["tagUpdate"]
    return etat_de(t)


def appliquer(stash: Stash, d: Donnees, ids: list[str]) -> dict:
    exiger_sauvegarde(d)
    lexique, categories, historique = d.lire("lexique", {}), d.lire("categories", {}), d.lire("historique", [])
    tags = lire_tags(stash)
    faits, refuses = 0, []
    for i in ids[:PAR_APPEL]:
        ligne = next((x for x in plan(lexique, tags, categories) if x["id"] == i), None)      # refait à chaque tag
        if not ligne or ligne["etat"] != "a_faire":
            refuses.append({"id": i, "raison": (ligne or {}).get("raison") or "rien à faire"})
            continue
        l = lexique[i]
        if l.get("categorie") and l["categorie"] in CATEGORIES:
            _categorie(stash, d, l["categorie"], tags, categories)
        t = stash.requete(REQ_TAG, {"id": i}).get("findTag")
        connu = next(x for x in tags if x["id"] == i)
        if not t or not pareils(etat_de(t), etat_de(connu)):
            refuses.append({"id": i, "raison": "fiche modifiée à l'instant dans Stash"})
            continue
        v, avant = voulu(l, t, categories), etat_de(t)
        entree = {"n": (historique[-1]["n"] + 1) if historique else 1, "date": maintenant(), "genre": "tag", "id": i,
                  "avant": avant, "apres": v, "etat": "en cours"}
        historique.append(entree)
        d.ecrire("historique", historique)
        try:
            entree["apres"] = _ecrire(stash, i, v)
            entree["etat"] = "fait"
            connu.update(name=entree["apres"]["name"], aliases=entree["apres"]["aliases"], parents=[{"id": p} for p in entree["apres"]["parents"]])
            faits += 1
        except Injoignable as e:
            # Réponse perdue ou refus de Stash : seule une relecture dit si l'écriture a eu lieu.
            relu = (stash.requete(REQ_TAG, {"id": i}).get("findTag")) or t
            if pareils(etat_de(relu), v):
                entree.update(etat="fait", apres=etat_de(relu))
                faits += 1
            else:
                historique.pop()
                refuses.append({"id": i, "raison": str(e)[:160]})
        d.ecrire("historique", historique)
    journal("i", f"Générique : {faits} tags modifiés, {len(refuses)} laissés")
    return {"faits": faits, "refuses": refuses}


def annuler(stash: Stash, d: Donnees, numeros: list[int]) -> dict:
    """Remet l'état d'avant, seulement si la fiche n'a pas changé depuis l'écriture."""
    historique = d.lire("historique", [])
    faits, refuses = 0, []
    for e in sorted((e for e in historique if e["n"] in set(numeros) and e["etat"] != "annulé"), key=lambda e: -e["n"])[:PAR_APPEL]:
        t = stash.requete(REQ_TAG, {"id": e["id"]}).get("findTag")
        if t and pareils(etat_de(t), e["avant"]):
            e["etat"] = "annulé"
        elif not t or not pareils(etat_de(t), e["apres"]):
            refuses.append({"id": e["id"], "raison": "tag supprimé" if not t else "fiche modifiée depuis : à remettre à la main"})
            continue
        else:
            try:
                _ecrire(stash, e["id"], e["avant"])
            except Injoignable as x:
                refuses.append({"id": e["id"], "raison": str(x)[:160]})
                continue
            e.update(etat="annulé", annule_le=maintenant())
            faits += 1
        d.ecrire("historique", historique)
    return {"faits": faits, "refuses": refuses}
