"""Scrapers installés dans Stash : interrogés à partir d'adresses déjà présentes sur une fiche, ou par nom à la demande.

Aucune page n'est lue par Générique lui-même : Stash lance son scraper. Une question par seconde, arrêt d'un site après
trois erreurs de suite, aucun contournement d'un blocage."""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.parse
import urllib.request

from .donnees import Donnees
from .stash import Injoignable, Stash, journal

PAUSE = 1.0
ECHECS = 3
AGENT = "Generique/1.0 (plugin Stash personnel ; https://github.com/baloodusudouest/generique)"
# Recherche par nom : seulement des bases généralistes où un acteur de porno gay a sa fiche. Les autres sites ne sont lus que par une adresse.
BASES_NOM = {"gevi", "iafd", "cocksuckers guide", "waybig", "adultempire", "hotmovies", "freeones"}
# Outils d'une autre nature (base locale, essais) et images truquées : jamais interrogés.
ECARTES = {"multiscrape", "stash sqlite", "jellyfin", "performer image by scene cover", "mrdeepfakes"}
REQ_LISTE = "query L($t: [ScrapeContentType!]!) { listScrapers(types: $t) { id name performer { urls supported_scrapes } scene { urls supported_scrapes } } }"


def lister(stash: Stash, d: Donnees, sorte: str) -> list[dict]:
    """sorte : « performer » ou « scene ». Tous cochés au départ, sauf les outils écartés."""
    choix = d.lire("scrapers", {})
    res = []
    for s in stash.requete(REQ_LISTE, {"t": [sorte.upper()]}).get("listScrapers") or []:
        spec = s.get(sorte) or {}
        modes = spec.get("supported_scrapes") or []
        nom = s["name"].strip().lower()
        par_nom = "NAME" in modes and (sorte != "performer" or nom in BASES_NOM)
        if s["id"].startswith("builtin_autotag") or nom in ECARTES or not ("URL" in modes or par_nom):
            continue
        res.append({"id": s["id"], "nom": s["name"], "urls": spec.get("urls") or [], "par_nom": par_nom, "par_url": "URL" in modes,
                    "coche": choix.get(s["id"], True)})
    return sorted(res, key=lambda s: s["nom"].lower())


def scraper_de(url: str, scrapers: list[dict]) -> dict | None:
    """Stash choisit lui-même le scraper d'une adresse : on ne demande que si tous ceux qui la reconnaissent sont cochés."""
    siens = [s for s in scrapers if s["par_url"] and any(u.lower() in url.lower() for u in s["urls"])]
    return siens[0] if siens and all(s["coche"] for s in siens) else None


def demander(stash: Stash, etat: dict, nom: str, texte: str, variables: dict):
    """Réponse du scraper, ou None s'il échoue ou s'il est laissé de côté."""
    e = etat.setdefault(nom, {"suite": 0, "erreurs": 0})
    if e["suite"] >= ECHECS:
        return None
    debut = time.time()
    try:
        r = next(iter(stash.requete(texte, variables, delai=60, essais=1).values()))
        e["suite"] = 0
        return r
    except Injoignable as x:
        e["suite"] += 1
        e["erreurs"] += 1
        journal("w", f"Générique : scraper {nom} — {str(x)[:160]}" + (" ; laissé de côté" if e["suite"] == ECHECS else ""))
        return None
    finally:
        e["fois"], e["duree"] = e.get("fois", 0) + 1, e.get("duree", 0) + time.time() - debut
        if e["fois"] % 50 == 0:
            journal("i", f"Générique : {nom}, {e['fois']} lectures, {e['duree'] / e['fois']:.1f} s en moyenne")
        time.sleep(PAUSE)


def _lire_json(url: str) -> dict:
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": AGENT}), timeout=20) as r:
        return json.load(r)


def wikipedia(url: str = "", nom: str = "") -> str:
    """Introduction d'une page de Wikipédia, par l'API publique. Par nom : seulement si la page parle d'un acteur porno."""
    langue, titre = "en", nom
    if url:
        x = urllib.parse.urlsplit(url)
        langue, titre = x.netloc.split(".")[0], urllib.parse.unquote(x.path.partition("/wiki/")[2])
        if not x.netloc.endswith(".wikipedia.org") or not langue.isalpha():
            return ""
    if not titre:
        return ""
    q = urllib.parse.urlencode({"action": "query", "format": "json", "redirects": 1, "prop": "extracts|categories", "exintro": 1, "explaintext": 1,
                                "cllimit": "max", "titles": titre})
    try:
        pages = (_lire_json(f"https://{langue}.wikipedia.org/w/api.php?{q}").get("query") or {}).get("pages") or {}
    except (urllib.error.URLError, OSError, ValueError) as e:
        journal("w", f"Générique : Wikipédia — {str(e)[:120]}")
        return ""
    finally:
        time.sleep(PAUSE)
    p = next(iter(pages.values()), {})
    if nom and "porn" not in " ".join(c.get("title", "") for c in p.get("categories") or []).lower():
        return ""
    return p.get("extract") or ""
