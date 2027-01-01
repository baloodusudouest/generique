"""Lexique des tags : proposition (base, sinon IA du PC), collisions, validation par l'utilisateur. Rien n'est écrit dans Stash."""

from __future__ import annotations

from collections import defaultdict

from .donnees import normaliser
from .lexique_base import AMBIGUS, BASE, CATEGORIES, JARGON
from .traduction import CONSIGNE_TAGS, MINEUR, cle, lire_json

PAR_LOT = 20
BASE_N = {normaliser(k): v for k, v in BASE.items()}


def est_reserve(nom: str, reserves: set[str]) -> bool:
    """Tags posés par Bobine et lus par leur nom dans stash-plex : jamais renommés."""
    return normaliser(nom).startswith("bobine ") or normaliser(nom) in reserves


def consigne_tags() -> str:
    return CONSIGNE_TAGS.format(categories=", ".join(CATEGORIES))


def proposer_base(tags: list[dict], lexique: dict, reserves: set[str], categories: set[str] = frozenset()) -> list[dict]:
    """Ajoute les lignes que le lexique de base connaît ; rend les tags qui restent à demander à l'IA (utilisés d'abord)."""
    reste = []
    for t in sorted(tags, key=lambda t: -(t.get("scene_count") or 0)):
        if est_reserve(t["name"], reserves) or t["id"] in categories:
            lexique.pop(t["id"], None)
            continue
        ligne = lexique.get(t["id"])
        connu = BASE_N.get(normaliser(t["name"]))
        if ligne and connu and ligne.get("source") == "base" and not ligne.get("valide"):
            ligne = None                                  # le lexique de départ a pu changer, et personne n'y a touché
        if ligne and ligne.get("fr"):
            if t["name"] not in (ligne["en"], ligne["fr"]):                  # renommé dans Stash : le travail fait est gardé, à revoir
                ligne.update(alerte=f"renommé dans Stash, avant : {ligne['en']}", valide=False, en=t["name"])
                if ligne.get("garder"):
                    ligne["fr"] = t["name"]
            ligne["scenes"] = t.get("scene_count") or 0
            continue
        lexique[t["id"]] = {"en": t["name"], "fr": "", "garder": False, "categorie": "", "source": "",
                            "scenes": t.get("scene_count") or 0, "valide": False}
        if connu:
            fr, categorie = connu
            lexique[t["id"]].update(fr=fr or t["name"], garder=fr is None, categorie=categorie, source="base")
        elif t.get("scene_count"):
            reste.append(t)
    vivants = {t["id"] for t in tags}
    for i in [i for i in lexique if i not in vivants]:
        del lexique[i]
    return reste


def demandes(tags: list[dict], modele: str, essai: int = 0) -> list[dict]:
    res = []
    for i in range(0, len(tags), PAR_LOT):
        lot = tags[i:i + PAR_LOT]
        texte = "\n".join(t["name"] for t in lot)
        c = consigne_tags()
        res.append({"cle": cle(modele, c, f"{essai}|{texte}"), "modele": modele, "consigne": c, "texte": texte, "json": True,
                    "ids": [t["id"] for t in lot]})
    return res


def recevoir(lexique: dict, ids: list[str], texte: str) -> int:
    """Range la réponse de l'IA ; une ligne validée n'est jamais remplacée. Rend le nombre de tags compris."""
    lignes = (lire_json(texte) or {}).get("tags")
    par_nom = {normaliser(str(x.get("en") or "")): x for x in lignes or [] if isinstance(x, dict)}
    n = 0
    for i in ids:
        l = lexique.get(i)
        x = par_nom.get(normaliser(l["en"])) if l else None
        if not l or l.get("valide") or l.get("source") == "main":
            continue
        l["source"] = "ia"
        if not x:
            continue
        fr = " ".join(str(x.get("fr") or "").split())[:80]
        if MINEUR.search(fr):
            l["alerte"] = "mot écarté (âge) : à écrire à la main"
            continue
        garder = bool(x.get("garder"))
        categorie = x.get("categorie") if x.get("categorie") in CATEGORIES else ""
        l.update(fr=l["en"] if garder else fr[:1].upper() + fr[1:], garder=garder, categorie=categorie)
        n += 1
    return n


def collisions(lexique: dict, tags: list[dict]) -> dict[str, list[str]]:
    """{tag: [noms des autres tags]} quand deux tags donneraient le même nom, ou un nom déjà pris (nom ou alias)."""
    par_fr: dict[str, set[str]] = defaultdict(set)
    for i, l in lexique.items():
        if l.get("fr"):
            par_fr[normaliser(l["fr"])].add(i)
    for t in tags:
        for a in t.get("aliases") or []:
            if normaliser(a) in par_fr:
                par_fr[normaliser(a)].add(t["id"])
    noms = {t["id"]: t["name"] for t in tags}
    for t in tags:                                       # un tag qui porte déjà ce nom et ne sera pas renommé
        k = normaliser(t["name"])
        if k in par_fr and not (lexique.get(t["id"]) or {}).get("fr"):
            par_fr[k].add(t["id"])
    res: dict[str, list[str]] = {}
    for ids in par_fr.values():
        if len(ids) > 1:
            for i in ids:
                res[i] = sorted(noms.get(j, j) for j in ids if j != i)
    return res


def enregistrer(lexique: dict, lignes: list[dict]) -> int:
    n = 0
    for x in lignes if isinstance(lignes, list) else []:
        l = lexique.get(str(x.get("id")))
        if not l:
            continue
        garder = bool(x.get("garder"))
        fr = l["en"] if garder else " ".join(str(x.get("fr") or "").split())[:80]
        l.update(fr=fr, garder=garder, categorie=x.get("categorie") if x.get("categorie") in CATEGORIES else "",
                 valide=bool(x.get("valide")) and bool(fr), source="main")
        l.pop("alerte", None)
        n += 1
    return n


def copier(lexique: dict) -> str:
    """Le lexique en texte, pour le relire ailleurs : « numéro | anglais | français | catégorie | scènes »."""
    lignes = sorted(((i, l) for i, l in lexique.items() if l.get("scenes") or l.get("fr")), key=lambda x: (-x[1]["scenes"], x[1]["en"].lower()))
    net = lambda x: str(x or "").replace("|", "/")
    return "\n".join(" | ".join((i, net(l["en"]), net(l.get("fr")), net(l.get("categorie")), str(l["scenes"]) + (" validé" if l.get("valide") else ""))
                                + ((f"fusion : {net(l['fusion'])}",) if l.get("fusion") else ()))
                     for i, l in lignes)


def coller(lexique: dict, texte: str) -> dict:
    """Reprend des lignes corrigées, comme propositions : rien n'est validé, et une ligne déjà validée ne change pas.
    Français égal à l'anglais : le mot anglais est gardé. Le nom anglais doit correspondre au numéro ; « ? » à la place du
    numéro : tag retrouvé par son nom exact. « fusion : X » en plus : à fusionner plus tard avec le tag X."""
    par_nom: dict[str, list[str]] = defaultdict(list)
    for i, l in lexique.items():
        par_nom[l["en"]].append(i)
        if normaliser(l["en"]) != l["en"]:
            par_nom["~" + normaliser(l["en"])].append(i)
    bilan = {"reprises": 0, "validees": 0, "refusees": []}
    categories = {normaliser(c): c for c in CATEGORIES}
    for brute in str(texte or "").splitlines():
        p = [x.strip() for x in brute.strip().strip("`").split("|")]
        if len(p) < 4 or not (p[0].isdigit() or p[0] == "?"):
            if brute.strip().strip("`"):
                bilan["refusees"].append(brute.strip()[:60])
            continue
        if p[0] == "?":
            trouves = par_nom.get(p[1]) or par_nom.get("~" + normaliser(p[1])) or []
            p[0] = trouves[0] if len(trouves) == 1 else "?"
        l, fr, categorie = lexique.get(p[0]), " ".join(p[2].split())[:80], categories.get(normaliser(p[3]))
        if not l or normaliser(l["en"]) != normaliser(p[1]) or not fr or not categorie or MINEUR.search(fr) and fr != l["en"]:
            bilan["refusees"].append(" | ".join(p[:4])[:60])
        elif l.get("valide"):
            bilan["validees"] += 1
        else:
            garder = normaliser(fr) == normaliser(l["en"])
            l.update(fr=l["en"] if garder else fr, garder=garder, categorie=categorie, source="main")
            l.pop("alerte", None)
            l.pop("fusion", None)
            fusion = next((x.split(":", 1)[1].strip()[:80] for x in p[4:] if x.lower().startswith("fusion") and ":" in x), "")
            if fusion:
                l["fusion"] = fusion
            bilan["reprises"] += 1
    return bilan


def coller_descriptions(lexique: dict, texte: str) -> dict:
    """Une ligne par tag : « anglais | description ». Le tag est retrouvé par son nom anglais d'origine."""
    par_nom: dict[str, list[str]] = defaultdict(list)
    for i, l in lexique.items():
        par_nom[l["en"]].append(i)
        if normaliser(l["en"]) != l["en"]:
            par_nom["~" + normaliser(l["en"])].append(i)
    bilan = {"reprises": 0, "refusees": []}
    for brute in str(texte or "").splitlines():
        en, barre, desc = brute.strip().strip("`").partition("|")
        en, desc = en.strip(), " ".join(desc.split())[:500]
        if not en and not barre:
            continue
        trouves = par_nom.get(en) or par_nom.get("~" + normaliser(en)) or []
        if len(trouves) != 1 or not desc or MINEUR.search(desc):
            bilan["refusees"].append(brute.strip()[:60])
            continue
        lexique[trouves[0]]["description"] = desc
        bilan["reprises"] += 1
    return bilan


def pour_traduire(lexique: dict) -> dict[str, tuple[str | None, str]]:
    """Lexique donné aux traductions : la base, corrigée par ce qui a été validé."""
    res = {k: v for k, v in BASE_N.items() if k not in AMBIGUS}
    res.update({k: (fr, "") for k, fr in JARGON.items()})
    for l in lexique.values():
        if l.get("valide") and normaliser(l["en"]) not in AMBIGUS:
            res[normaliser(l["en"])] = (None if l["garder"] else l["fr"], l["categorie"])
    return res
