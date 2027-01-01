"""Calcul à blanc : ce qui manque dans Stash, ce qui se trouve tout seul, et le temps que le reste demandera."""

from __future__ import annotations

from collections import defaultdict
from urllib.parse import urlsplit

from .donnees import maintenant, normaliser
from .stash import Stash

PAGE = 500
REQ_SCENES = (
    "query Scenes($p: Int!, $n: Int!) { findScenes(filter: {page: $p, per_page: $n, sort: \"id\", direction: ASC})"
    " { count scenes { id title date details urls studio { id name } performers { id name } tags { id }"
    " paths { screenshot } stash_ids { endpoint stash_id } files { basename duration fingerprints { type value } } } } }"
)
REQ_TAGS = ("query { findTags(filter: {per_page: -1}) { tags { id name description aliases image_path scene_count"
            " stash_ids { endpoint stash_id } parents { id } } } }")
REQ_STUDIOS = ("query { findStudios(filter: {per_page: -1}) { studios { id name aliases urls details image_path"
               " scene_count stash_ids { endpoint stash_id } parent_studio { id } child_studios { id } } } }")
REQ_PERFORMERS = ("query { findPerformers(filter: {per_page: -1}) { performers { id name disambiguation alias_list urls"
                  " birthdate country details image_path scene_count stash_ids { endpoint stash_id } } } }")
REQ_GROUPES = "query { findGroups(filter: {per_page: -1}) { groups { id synopsis front_image_path date studio { id } } } }"

# Secondes de travail humain par décision : une hypothèse, affichée comme telle.
SECONDES = {"scene_a_voir": 15, "doublon": 30, "tag": 5}


def sans_image(chemin: str | None) -> bool:
    return not chemin or "default=true" in chemin


def lire_scenes(stash: Stash, avance=lambda f: None) -> list[dict]:
    scenes: list[dict] = []
    page = 1
    while True:
        d = stash.requete(REQ_SCENES, {"p": page, "n": PAGE}).get("findScenes") or {}
        morceau = d.get("scenes") or []
        scenes += morceau
        avance(len(scenes) / max(1, d.get("count") or 1))
        if len(morceau) < PAGE:
            return scenes
        page += 1


def manques(fiches: list[dict], champs: dict) -> dict[str, int]:
    return {nom: sum(1 for f in fiches if vide(f)) for nom, vide in champs.items()}


def doublons(fiches: list[dict], champ_alias: str, precision: str = "") -> list[dict]:
    """Groupes de fiches qui partagent un lien de base, un nom, ou un nom et un alias."""
    par_cle: dict[str, set[str]] = defaultdict(set)
    motifs: dict[str, str] = {}
    noms = {f["id"]: f for f in fiches}
    for f in fiches:
        suffixe = " " + normaliser(f.get(precision)) if precision and f.get(precision) else ""
        cle_nom = normaliser(f["name"]) + suffixe
        if cle_nom.strip():
            par_cle["nom:" + cle_nom].add(f["id"])
            motifs["nom:" + cle_nom] = "même nom"
        for s in f.get("stash_ids") or []:
            k = f"lien:{s['endpoint']}|{s['stash_id']}"
            par_cle[k].add(f["id"])
            motifs[k] = "même lien"
    for f in fiches:                                     # alias de l'un = nom de l'autre
        for a in f.get(champ_alias) or []:
            k = "nom:" + normaliser(a)
            if normaliser(a) and k in par_cle and f["id"] not in par_cle[k]:
                par_cle[k].add(f["id"])
                motifs[k] = "alias de l'autre"
    vus, res = set(), []
    for k, ids in sorted(par_cle.items(), key=lambda x: (not x[0].startswith("lien"), x[0])):
        cle = tuple(sorted(ids, key=int))
        if len(cle) < 2 or cle in vus:
            continue
        vus.add(cle)
        res.append({"motif": motifs[k], "fiches": [{"id": i, "nom": noms[i]["name"],
                                                     "scenes": noms[i].get("scene_count") or 0} for i in cle]})
    return sorted(res, key=lambda d: -sum(f["scenes"] for f in d["fiches"]))


def resumer(scenes, tags, studios, performers, groupes, trouves: dict, etats: dict) -> dict:
    liees = [s for s in scenes if s.get("stash_ids")]
    non_liees = [s for s in scenes if not s.get("stash_ids")]
    classes: dict[str, int] = defaultdict(int)
    for t in trouves.values():
        classes[t["classe"]] += 1
    champs_scene = {
        "titre": lambda s: not s.get("title"), "date": lambda s: not s.get("date"),
        "studio": lambda s: not s.get("studio"), "performers": lambda s: not s.get("performers"),
        "tags": lambda s: not s.get("tags"), "resume": lambda s: not (s.get("details") or "").strip(),
    }
    textes = [s["details"] for s in scenes if (s.get("details") or "").strip()]
    d_tags, d_studios = doublons(tags, "aliases"), doublons(studios, "aliases")
    d_perf = doublons(performers, "alias_list", "disambiguation")
    temps = {
        "scenes": classes.get("a_voir", 0) * SECONDES["scene_a_voir"],
        "doublons": (len(d_tags) + len(d_studios) + len(d_perf)) * SECONDES["doublon"],
        "tags": sum(1 for t in tags if t.get("scene_count")) * SECONDES["tag"],
    }
    return {
        "date": maintenant(),
        "scenes": {"total": len(scenes), "liees": len(liees), "non_liees": len(non_liees),
                   "vides": manques(scenes, champs_scene), "vides_liees": manques(liees, champs_scene),
                   "sans_phash": sum(1 for s in non_liees if not any(
                       e.get("type") == "phash" for f in s.get("files") or [] for e in f.get("fingerprints") or [])),
                   "classes": dict(classes), "bases": etats},
        "textes": {"resumes": len(textes), "caracteres": sum(map(len, textes)),
                   "groupes": sum(1 for g in groupes if (g.get("synopsis") or "").strip()),
                   "performers": sum(1 for p in performers if (p.get("details") or "").strip()),
                   "studios": sum(1 for s in studios if (s.get("details") or "").strip()),
                   "tags": sum(1 for t in tags if (t.get("description") or "").strip())},
        "tags": {"total": len(tags), "utilises": sum(1 for t in tags if t.get("scene_count")),
                 "doublons": len(d_tags), "vides": manques(tags, {
                     "lien": lambda t: not t.get("stash_ids"), "description": lambda t: not t.get("description"),
                     "image": lambda t: sans_image(t.get("image_path")), "parent": lambda t: not t.get("parents")})},
        "performers": {"total": len(performers), "doublons": len(d_perf), "vides": manques(performers, {
            "lien": lambda p: not p.get("stash_ids"), "photo": lambda p: sans_image(p.get("image_path")),
            "naissance": lambda p: not p.get("birthdate"), "pays": lambda p: not p.get("country"),
            "biographie": lambda p: not p.get("details"), "adresses": lambda p: not p.get("urls")})},
        "studios": {"total": len(studios), "doublons": len(d_studios), "vides": manques(studios, {
            "lien": lambda s: not s.get("stash_ids"), "logo": lambda s: sans_image(s.get("image_path")),
            "reseau": lambda s: not s.get("parent_studio") and not s.get("child_studios"),
            "description": lambda s: not s.get("details"), "adresses": lambda s: not s.get("urls")})},
        "groupes": {"total": len(groupes), "vides": manques(groupes, {
            "resume": lambda g: not g.get("synopsis"), "pochette": lambda g: sans_image(g.get("front_image_path")),
            "date": lambda g: not g.get("date"), "studio": lambda g: not g.get("studio")})},
        "listes_doublons": {"tags": d_tags[:200], "studios": d_studios[:200], "performers": d_perf[:200]},
        "temps_humain": {**temps, "hypothese": SECONDES},
    }


def chemin_local(adresse: str | None) -> str | None:
    """Stash fabrique l'adresse avec l'hôte de la demande (ici localhost) : la page n'a besoin que du chemin."""
    if not adresse:
        return None
    u = urlsplit(adresse)
    return u.path + (f"?{u.query}" if u.query else "")


def exemples(scenes: list[dict], trouves: dict, par_classe: int = 12) -> list[dict]:
    """Quelques scènes de chaque classe, réparties dans la collection, pour juger les règles à l'œil."""
    par_id = {s["id"]: s for s in scenes}
    res = []
    for classe in ("exacte", "visuelle", "a_voir"):
        ids = [i for i, t in trouves.items() if t["classe"] == classe]
        for i in ids[::max(1, len(ids) // par_classe)][:par_classe]:
            s, t = par_id[i], trouves[i]
            fichier = (s.get("files") or [{}])[0]
            res.append({
                "id": i, "classe": classe, "base": t["base"], "image": chemin_local((s.get("paths") or {}).get("screenshot")),
                "titre": s.get("title") or fichier.get("basename"), "studio": (s.get("studio") or {}).get("name"),
                "date": s.get("date"), "duree": fichier.get("duration"),
                "trouves": [{"titre": r.get("title"), "studio": (r.get("studio") or {}).get("name"), "date": r.get("date"),
                             "duree": r.get("duration")} for r in t["resultats"][:3]]})
    return res
