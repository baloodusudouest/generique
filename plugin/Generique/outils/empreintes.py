"""Reconnaissance des scènes sans lien par leur empreinte, avec l'API de Stash (qui interroge StashDB et ThePornDB).

Classes :
- exacte : même MD5 ou OSHASH (le même fichier) et durée compatible, aucune autre scène crédible ..... sûre
- visuelle : même PHASH, durée proche, au moins 2 confirmations, un seul résultat .................. sûre
Chaque empreinte est comparée à la durée de SON fichier : une scène de Stash peut en avoir plusieurs, différents.
- a_voir : un ou plusieurs résultats, sans ces garanties ........................................... une par une
- rien : aucune base ne connaît l'empreinte ;  sans_empreinte : Stash n'en a pas calculé."""

from __future__ import annotations

import time

from .stash import Injoignable, Stash, journal

PAR_LOT = 25
GARDE_JOURS = 7
CONFIRMATIONS = 2
SURES = ("exacte", "visuelle")
REQ_BASES = "query { configuration { general { stashBoxes { name endpoint } } } }"
REQ_RECHERCHE = (
    "query Empreintes($e: String!, $ids: [ID!]) { scrapeMultiScenes(source: {stash_box_endpoint: $e},"
    " input: {scene_ids: $ids}) { title date remote_site_id duration studio { name }"
    " fingerprints { algorithm hash duration submissions } } }"
)


def bases(stash: Stash) -> list[dict]:
    """Bases configurées dans Stash, StashDB d'abord, ThePornDB ensuite. Les clés ne sont jamais demandées."""
    liste = ((stash.requete(REQ_BASES).get("configuration") or {}).get("general") or {}).get("stashBoxes") or []
    def rang(b):
        e = b.get("endpoint") or ""
        return 0 if "stashdb.org" in e else 1 if "theporndb.net" in e else 2
    return sorted(liste, key=rang)


def empreintes(scene: dict) -> dict[tuple[str, str], list[float]]:
    """{(algorithme, valeur): durées des fichiers qui la portent}."""
    res: dict[tuple[str, str], list[float]] = {}
    for f in scene.get("files") or []:
        for e in f.get("fingerprints") or []:
            if e.get("value"):
                res.setdefault((str(e.get("type") or "").lower(), str(e["value"]).lower()), []).append(float(f.get("duration") or 0))
    return res


def _proche(a: float, b: float) -> bool:
    """3 % d'écart, 10 secondes au moins ; pour un clip de moins d'une minute, un sixième de sa durée."""
    grand = max(a, b)
    return bool(a and b) and abs(a - b) <= max(min(10.0, grand / 6), 0.03 * grand)


def classer(scene: dict, resultats: list[dict]) -> tuple[str, list[dict]]:
    """(classe, résultats du plus probable au moins probable)."""
    uniques: dict[str, dict] = {}
    for r in resultats or []:
        uniques.setdefault(str(r.get("remote_site_id") or r.get("title")), r)
    miennes = empreintes(scene)
    if not miennes:
        return "sans_empreinte", []
    if not uniques:
        return "rien", []
    exacts, visuels, autres = [], [], []
    for r in uniques.values():
        exact = visuel = False
        for e in r.get("fingerprints") or []:
            algo, valeur = str(e.get("algorithm") or "").lower(), str(e.get("hash") or "").lower()
            durees = miennes.get((algo, valeur))
            if not durees:
                continue
            d = float(e.get("duration") or r.get("duration") or 0)
            if algo in ("md5", "oshash"):
                exact = exact or any(not (x and d) or _proche(x, d) for x in durees)
            elif algo == "phash":
                visuel = visuel or (any(_proche(x, d) for x in durees) and int(e.get("submissions") or 0) >= CONFIRMATIONS)
        (exacts if exact else visuels if visuel else autres).append(r)
    ranges = exacts + visuels + autres
    if len(exacts) == 1 and not visuels:                 # une autre scène aussi crédible : à trancher
        return "exacte", ranges
    if not exacts and len(visuels) == 1 and not autres:
        return "visuelle", ranges
    return "a_voir", ranges


def chercher(stash: Stash, scenes: list[dict], cache: dict, avance=lambda f: None, pause: float = 0.2,
             garder=lambda: None) -> tuple[dict, dict]:
    """{scène: {classe, base, resultats}} et l'état de chaque base. Une base qui échoue trois fois de suite est laissée
    de côté ; les scènes qu'elle n'a pas pu regarder sont comptées « non vérifiées », jamais « rien »."""
    trouves: dict[str, dict] = {}
    etats: dict[str, dict] = {}
    perime = time.time() - GARDE_JOURS * 86400
    liste_bases = bases(stash)
    reste = []
    for s in scenes:
        if not empreintes(s):
            trouves[s["id"]] = {"classe": "sans_empreinte", "base": "", "resultats": []}
        else:
            reste.append(s)
    total = max(1, len(reste) * max(1, len(liste_bases)))
    fait = 0
    incertaines: set[str] = set()
    for b in liste_bases:
        nom, adresse = b.get("name") or b["endpoint"], b["endpoint"]
        etat = etats[nom] = {"demandees": 0, "trouvees": 0, "erreurs": 0, "arretee": False}
        suite, a_demander = [], []
        for s in reste:
            c = cache.get(f"{adresse}|{s['id']}")
            (suite if c and c["t"] > perime and c["e"] == _signature(s) else a_demander).append(s)
        reponses = {s["id"]: cache[f"{adresse}|{s['id']}"]["r"] for s in suite}
        echecs = 0
        for i in range(0, len(a_demander), PAR_LOT):
            lot = a_demander[i:i + PAR_LOT]
            if etat["arretee"]:
                incertaines |= {s["id"] for s in lot}
                continue
            try:
                r = stash.requete(REQ_RECHERCHE, {"e": adresse, "ids": [s["id"] for s in lot]}, essais=1)\
                    .get("scrapeMultiScenes") or []
                if len(r) != len(lot):
                    raise Injoignable(f"{len(r)} réponses pour {len(lot)} scènes")
                echecs = 0
                for s, res in zip(lot, r):
                    reponses[s["id"]] = res or []
                    cache[f"{adresse}|{s['id']}"] = {"t": time.time(), "e": _signature(s), "r": res or []}
            except Injoignable as e:
                etat["erreurs"] += 1
                echecs += 1
                incertaines |= {s["id"] for s in lot}
                journal("w", f"Générique : {nom}, lot en erreur — {str(e)[:160]}")
                if echecs >= 3:
                    etat["arretee"] = True
                    journal("w", f"Générique : {nom} laissée de côté après trois erreurs de suite")
            etat["demandees"] += len(lot)
            if (i // PAR_LOT) % 10 == 9:
                garder()                                  # calcul annulé : Stash tue le script sans prévenir
            avance((fait + i + len(lot)) / total)
            time.sleep(pause)
        fait += len(reste)
        prochaines = []
        for s in reste:
            classe, res = classer(s, reponses.get(s["id"], []))
            deja = trouves.get(s["id"])
            if classe != "rien" and (not deja or classe in SURES):
                etat["trouvees"] += 1
                trouves[s["id"]] = {"classe": classe, "base": nom, "resultats": res[:5]}
            if classe not in SURES:                       # une autre base peut être plus sûre
                prochaines.append(s)
        reste = prochaines
    for s in reste:
        trouves.setdefault(s["id"], {"classe": "non_verifiee" if s["id"] in incertaines or not liste_bases else "rien",
                                     "base": "", "resultats": []})
    return trouves, etats


def _signature(scene: dict) -> str:
    return "|".join(sorted(f"{a}:{v}:{round(d)}" for (a, v), ds in empreintes(scene).items() for d in ds))
