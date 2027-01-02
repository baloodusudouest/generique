"""Performers : tous les champs de la fiche, photo, lien manquant avec les scènes où il apparaît.

StashDB ne donne ni biographie, ni poids, ni longueur, ni circoncision : ces champs viennent des scrapers."""

from __future__ import annotations

import html
import re
from concurrent.futures import ThreadPoolExecutor

from . import nettoyage
from .donnees import Donnees, normaliser
from .fiches import Genre, cle_url, lien_de
from .mesures import chemin_local
from .scrapers import demander, lister, scraper_de, wikipedia
from .stash import MUT_PERFORMER_MODIFIER, Stash

ENSEMBLE = 4                             # sites interrogés en même temps pour une fiche
SIMPLES = {"disambiguation": "désambiguïsation", "gender": "genre", "birthdate": "date de naissance", "death_date": "date du décès", "country": "pays",
           "ethnicity": "ethnicité", "hair_color": "cheveux", "eye_color": "yeux", "height_cm": "taille (cm)", "weight": "poids (kg)",
           "penis_length": "longueur du pénis (cm)", "circumcised": "circoncis", "measurements": "mensurations", "fake_tits": "faux seins",
           "tattoos": "tatouages", "piercings": "piercings", "career_start": "début de carrière", "career_end": "fin de carrière", "details": "biographie"}
CHAMPS = f"id name {' '.join(SIMPLES)} alias_list urls image_path scene_count stash_ids {{ endpoint stash_id }}"
LUS = ("name disambiguation gender urls birthdate death_date ethnicity country eye_color hair_color height weight measurements fake_tits penis_length"
       " circumcised career_start career_end tattoos piercings aliases images details remote_site_id")
REQ = f"query S($e: String!, $q: String!) {{ scrapeSinglePerformer(source: {{stash_box_endpoint: $e}}, input: {{query: $q}}) {{ {LUS} }} }}"
REQ_URL = f"query U($u: String!) {{ scrapePerformerURL(url: $u) {{ {LUS} }} }}"
REQ_NOM = "query N($s: ID!, $q: String!) { scrapeSinglePerformer(source: {scraper_id: $s}, input: {query: $q}) { name urls } }"
REQ_SCENES = ("query V($f: SceneFilterType) { findScenes(scene_filter: $f, filter: {per_page: 12, sort: \"date\", direction: DESC}) { scenes { id title date"
              " studio { name } paths { screenshot } files { basename } stash_ids { endpoint stash_id } performers { id name stash_ids { endpoint stash_id } } } } }")
REQ_DISTRIBUTION = ("query D($e: String!, $ids: [ID!]) { scrapeMultiScenes(source: {stash_box_endpoint: $e}, input: {scene_ids: $ids})"
                    " { title remote_site_id performers { name remote_site_id } } }")


def _nombre(x, entier: bool = True):
    m = re.search(r"\d+(?:[.,]\d+)?", str(x or ""))
    v = float(m.group().replace(",", ".")) if m else 0
    return (round(v) if entier else v) or None


def _date(x) -> str | None:
    return x if re.fullmatch(r"\d{4}(-\d\d(-\d\d)?)?", str(x or "")) else None


def _texte(x) -> str:
    """Biographie lisible : sans balises ; trop courte, ce n'en est pas une."""
    t = html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?i)<br\s*/?>|</p>", "\n", str(x or ""))))
    t = re.sub(r"\n{3,}", "\n\n", re.sub(r"[ \t]+", " ", t)).strip()
    return t[:5000] if len(t) >= 40 else ""


def _norme(r: dict) -> dict:
    sexe = re.sub(r"[^A-Z]+", "_", str(r.get("gender") or "").upper()).strip("_")
    coupe = normaliser(r.get("circumcised"))
    faux_seins = r.get("fake_tits") if normaliser(r.get("fake_tits")) not in ("", "na", "n a", "none", "no") else None
    taille = _nombre(r.get("height"))
    return {"id": r.get("remote_site_id") or "", "nom": r.get("name") or "", "precision": r.get("disambiguation") or "", "parent": None,
            "images": [u for u in r.get("images") or [] if str(u).startswith("http")][:24],
            "champs": {"disambiguation": r.get("disambiguation"), "gender": sexe if sexe in ("MALE", "FEMALE", "TRANSGENDER_MALE", "TRANSGENDER_FEMALE", "INTERSEX", "NON_BINARY") else None,
                       "birthdate": _date(r.get("birthdate")), "death_date": _date(r.get("death_date")), "country": r.get("country"), "ethnicity": r.get("ethnicity"),
                       "hair_color": r.get("hair_color"), "eye_color": r.get("eye_color"), "height_cm": taille if taille and 120 <= taille <= 230 else None,
                       "weight": _nombre(r.get("weight")), "penis_length": _nombre(r.get("penis_length"), False),
                       "circumcised": "UNCUT" if coupe.startswith("unc") else "CUT" if coupe.startswith(("cut", "circ")) else None,
                       "measurements": r.get("measurements"), "fake_tits": faux_seins, "tattoos": r.get("tattoos"), "piercings": r.get("piercings"),
                       "career_start": _date(r.get("career_start")), "career_end": _date(r.get("career_end")), "details": _texte(r.get("details")),
                       "alias_list": [a.strip() for a in str(r.get("aliases") or "").split(",") if a.strip()], "urls": r.get("urls") or []}}


def interroger(stash: Stash, adresse: str, question: str) -> list[dict]:
    return [_norme(r) for r in stash.requete(REQ, {"e": adresse, "q": question}).get("scrapeSinglePerformer") or [] if r]


def candidats(stash: Stash, f: dict, adresse: str, toutes: list[dict]) -> list[dict]:
    """Cinq fiches StashDB au plus. L'indice le plus fort : StashDB le crédite dans des scènes où il apparaît chez toi."""
    trouves = {r["id"]: r for r in interroger(stash, adresse, f["name"]) if r["id"]}
    siennes = stash.requete(REQ_SCENES, {"f": {"performers": {"value": [f["id"]], "modifier": "INCLUDES"}}})["findScenes"]["scenes"]
    liees = [s for s in siennes if lien_de(s, adresse)]
    credits: dict[str, list[dict]] = {}
    if liees:
        for s, res in zip(liees, stash.requete(REQ_DISTRIBUTION, {"e": adresse, "ids": [s["id"] for s in liees]}).get("scrapeMultiScenes") or []):
            r = next((r for r in res or [] if r.get("remote_site_id") == lien_de(s, adresse)), None)
            deja = {lien_de(p, adresse) for p in s["performers"]}              # les autres acteurs, déjà reconnus
            seul = [p for p in (r or {}).get("performers") or [] if p.get("remote_site_id") and p["remote_site_id"] not in deja]
            for p in seul:
                credits.setdefault(p["remote_site_id"], []).append(
                    {"id": s["id"], "titre": s.get("title") or (s.get("files") or [{}])[0].get("basename") or f"scène {s['id']}", "base": f"StashDB : {r.get('title') or '?'}",
                     "studio": (s.get("studio") or {}).get("name") or "", "date": s.get("date") or "", "image": chemin_local((s.get("paths") or {}).get("screenshot")) or "", "nom": p["name"]})
    for i, scenes in sorted(credits.items(), key=lambda x: -len(x[1]))[:5]:
        if i not in trouves:
            trouves.update({r["id"]: r for r in interroger(stash, adresse, i) if r["id"] == i})
    res = []
    for i, r in trouves.items():
        scenes, c, indices, poids = credits.get(i) or [], r["champs"], [], 0
        if scenes:
            indices.append(f"crédité dans {len(scenes)} de tes {len(liees)} scènes reconnues")
            poids += 10 * len(scenes)
        if normaliser(r["nom"]) == normaliser(f["name"]):
            indices.append("même nom")
            poids += 3
        elif normaliser(f["name"]) in map(normaliser, c["alias_list"]) or normaliser(r["nom"]) in map(normaliser, f.get("alias_list") or []):
            indices.append("même nom parmi les autres noms")
            poids += 2
        if c["birthdate"] and f.get("birthdate"):
            meme = c["birthdate"] == f["birthdate"]
            indices.append("même date de naissance" if meme else "autre date de naissance")
            poids += 5 if meme else -5
        if {cle_url(u) for u in c["urls"]} & {cle_url(u) for u in f.get("urls") or []}:
            indices.append("adresse en commun")
            poids += 8
        if poids > 0:
            res.append((poids, {**r, "indices": indices, "scenes": scenes[:6]}))
    return [r for _, r in sorted(res, key=lambda x: -x[0])[:5]]


def _wiki(f: dict, texte: str, sur: bool) -> list[dict]:
    texte = _texte(texte)
    return [{"id": "", "nom": f["name"], "images": [], "parent": None, "adresse": "", "base": "Wikipédia" + ("" if sur else " (trouvé par le nom)"),
             "sur": sur, "champs": {"details": texte}}] if texte else []


def ailleurs(stash: Stash, d: Donnees, f: dict, sources: list[dict], etat: dict) -> list[dict]:
    """Scrapers cochés, à partir des adresses de la fiche et de celles que donne StashDB : c'est donc bien lui."""
    scrapers = etat.setdefault("", {"suite": 0, "erreurs": 0, "liste": None})
    if scrapers["liste"] is None:
        scrapers["liste"] = lister(stash, d, "performer")
    wiki, a_lire, vues = "", [], set()
    for u in [*(f.get("urls") or []), *(u for s in sources for u in s["champs"]["urls"])]:
        if ".wikipedia.org/wiki/" in u and "wikipedia" not in vues:
            vues.add("wikipedia")
            wiki = u
            continue
        s = scraper_de(u, scrapers["liste"])
        if not s or s["id"] in vues:
            continue
        vues.add(s["id"])
        a_lire.append((s["nom"], u))

    def lire(x):
        nom, u = x
        r = demander(stash, etat, nom, REQ_URL, {"u": u}) if nom else wikipedia(url=u)
        if not nom:
            return _wiki(f, r, True)
        if not r:
            return []
        n = _norme(r)
        n["champs"].update(alias_list=[], urls=[])                          # noms et adresses : seulement ceux des bases
        return [{**n, "base": nom, "adresse": "", "sur": True}]

    # Des sites différents en même temps ; chaque site garde sa question par seconde. L'ordre des réponses reste celui des adresses.
    taches = ([("", wiki)] if wiki else []) + a_lire
    if not taches:
        return []
    with ThreadPoolExecutor(ENSEMBLE) as pool:
        return [y for r in pool.map(lire, taches) for y in r]


def par_nom(stash: Stash, d: Donnees, f: dict) -> list[dict]:
    """À la demande, sur les sites qui savent chercher un nom. Jamais sûr : tout passe dans « Différences »."""
    etat: dict = {}
    res = [{**x, "garde": True} for x in _wiki(f, wikipedia(nom=f["name"]), False)]
    for s in lister(stash, d, "performer"):
        if not (s["coche"] and s["par_nom"]):
            continue
        memes = [r for r in demander(stash, etat, s["nom"], REQ_NOM, {"s": s["id"], "q": f["name"]}) or [] if normaliser(r.get("name")) == normaliser(f["name"]) and r.get("urls")]
        if len(memes) != 1:                                                  # homonymes : on ne choisit pas au hasard
            continue
        r = demander(stash, etat, s["nom"], REQ_URL, {"u": memes[0]["urls"][0]})
        if r:
            res.append({**_norme(r), "base": f"{s['nom']} (trouvé par le nom)", "adresse": "", "sur": False, "garde": True})
    return res


PERFORMER = Genre("performer", f"query {{ findPerformers(filter: {{per_page: -1}}) {{ performers {{ {CHAMPS} }} }} }}",
                  f"query U($id: ID!) {{ findPerformer(id: $id) {{ {CHAMPS} }} }}", MUT_PERFORMER_MODIFIER,
                  SIMPLES, {"alias_list": "autres noms", "urls": "liens"}, interroger, candidats, ailleurs, autres={"image": "photo"},
                  nettoyer=nettoyage.nettoyer, a_trancher=lambda champ, a, v, de: nettoyage.a_trancher(champ, de) and not nettoyage.proches(champ, a, v))
