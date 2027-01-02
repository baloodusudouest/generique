"""Générique 0.5.1 : mesures, lexique, tags en français, fusions, studios, performers. Écrit dans Stash seulement si le réglage l'autorise.

Bibliothèque standard seule : le script tourne dans le conteneur de Stash, qui le lance avec un JSON sur l'entrée
standard : {"server_connection": {...}, "args": {"mode": …}}."""

from __future__ import annotations

import json
import os
import random
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from outils import empreintes, fiches as fi, fusions as fu, lexique as lx, mesures, performers as pf, scrapers as sc, studios as st, tags as tg, traduction as tr  # noqa: E402
from outils.donnees import Donnees, maintenant, normaliser  # noqa: E402
from outils.lexique_base import CATEGORIES  # noqa: E402
from outils.stash import Injoignable, Refus, Relais, Stash, journal, progression  # noqa: E402

VERSION = "0.5.1"


def relais_de(stash: Stash) -> tuple[Relais, dict]:
    reglages = stash.reglages_des_plugins()
    return Relais(reglages.get("PlexSync") or {}), reglages


def noms_reserves(reglages: dict) -> set[str]:
    b = reglages.get("Bobine") or {}
    return {normaliser(str(b[k])) for k in ("nom_tag_film", "nom_tag_scenes", "nom_tag_collection") if b.get(k)}


def calculer(stash: Stash, d: Donnees, args: dict) -> dict:
    """Stash termine « normalement » une tâche en erreur : l'état est noté ici pour que la page le dise."""
    d.ecrire("calcul", {"etat": "en cours", "date": maintenant()})
    try:
        res = _calculer(stash, d)
    except Exception as e:
        d.ecrire("calcul", {"etat": "erreur", "date": maintenant(), "erreur": f"{type(e).__name__} : {str(e)[:300]}"})
        raise
    d.ecrire("calcul", {"etat": "fini", "date": maintenant()})
    return res


def _calculer(stash: Stash, d: Donnees) -> dict:
    journal("i", f"Générique {VERSION} : calcul à blanc, rien n'est écrit dans Stash")
    scenes = mesures.lire_scenes(stash, lambda f: progression(0.3 * f))
    tags = stash.requete(mesures.REQ_TAGS)["findTags"]["tags"]
    studios = stash.requete(mesures.REQ_STUDIOS)["findStudios"]["studios"]
    performers = stash.requete(mesures.REQ_PERFORMERS)["findPerformers"]["performers"]
    groupes = stash.requete(mesures.REQ_GROUPES)["findGroups"]["groups"]
    cache = d.lire("empreintes", {})
    non_liees = [s for s in scenes if not s.get("stash_ids")]
    ids = {s["id"] for s in non_liees}

    def garder():
        d.ecrire("empreintes", {k: v for k, v in cache.items() if k.rsplit("|", 1)[-1] in ids})
    try:
        trouves, etats = empreintes.chercher(stash, non_liees, cache, lambda f: progression(0.35 + 0.6 * f), garder=garder)
    finally:
        garder()
    resume = mesures.resumer(scenes, tags, studios, performers, groupes, trouves, etats)
    d.ecrire("mesures", {"version": VERSION, "resume": resume, "exemples": mesures.exemples(scenes, trouves)})
    d.ecrire("echantillon", [{"id": s["id"], "titre": s.get("title") or "", "texte": s["details"],
                              "studio": (s.get("studio") or {}).get("name") or "",
                              "noms": [p["name"] for p in s.get("performers") or []]} for s in tr.choisir(scenes)])
    progression(1)
    c = resume["scenes"]["classes"]
    journal("i", f"Générique : {len(scenes)} scènes, {len(non_liees)} sans lien — exactes {c.get('exacte', 0)}, "
                 f"visuelles sûres {c.get('visuelle', 0)}, à voir {c.get('a_voir', 0)}, rien {c.get('rien', 0)}, "
                 f"sans empreinte {c.get('sans_empreinte', 0)}, non vérifiées {c.get('non_verifiee', 0)}")
    return {"message": "calcul terminé"}


def deja_vus(essai: dict) -> set[str]:
    return set(essai.get("vus") or []) | {f["id"] for f in essai.get("fiches") or []}


def essai_lancer(stash: Stash, d: Donnees, args: dict) -> dict:
    reserve = d.lire("echantillon", [])
    if not reserve:
        raise Refus("Aucun résumé à essayer : lance d'abord le calcul à blanc.")
    choisis = tr.piocher(reserve, deja_vus(d.lire("essai", {})))
    if not choisis:
        raise Refus("Plus assez de textes neufs : clique sur Calculer, attends la fin, puis recommence.")
    relais, _ = relais_de(stash)
    presents = relais.etat().get("modeles") or []
    modeles, manquants = tr.modeles_de_l_essai(presents)
    if not presents:
        raise Refus("L'IA du PC ne répond pas ou n'a aucun modèle : allume le PC, puis relance l'essai.")
    if manquants:
        raise Refus(f"Il manque sur le PC : {', '.join(manquants)}. Dans une fenêtre de commande du PC : ollama pull {manquants[0]}")
    vocabulaire = lx.pour_traduire(d.lire("lexique", {}))
    demandes, fiches = [], []
    for e in choisis:
        ordre = list(modeles)
        random.Random(e["id"]).shuffle(ordre)                 # lu sans savoir quel modèle a écrit quoi
        siennes = {m: tr.demande(m, e["titre"], e["texte"], vocabulaire) for m in modeles}
        fiches.append({**e, "versions": [{"modele": m, "cle": siennes[m]["cle"], "json": siennes[m]["json"]} for m in ordre]})
        demandes += siennes.values()
    relais.deposer(demandes)
    with d.verrou():
        d.ecrire("essai", {"date": maintenant(), "modeles": modeles, "fiches": fiches, "votes": {},
                           "vus": sorted(deja_vus(d.lire("essai", {})))})
    return {"message": f"{len(demandes)} traductions demandées au PC ({len(choisis)} résumés neufs, {len(modeles)} modèles)"}


def reveler(stash: Stash, d: Donnees, args: dict) -> dict:
    """Montre les modèles et leurs temps sans attendre les vingt votes."""
    with d.verrou():
        essai = d.lire("essai", {})
        if not essai.get("fiches"):
            raise Refus("Aucun essai à montrer.")
        d.ecrire("essai", {**essai, "revele": True})
    return {"message": "modèles affichés"}


def lexique_proposer(stash: Stash, d: Donnees, args: dict) -> dict:
    tags = stash.requete(mesures.REQ_TAGS)["findTags"]["tags"]
    relais, reglages = relais_de(stash)
    with d.verrou():
        lexique = d.lire("lexique", {})
        reste = lx.proposer_base(tags, lexique, noms_reserves(reglages), set(d.lire("categories", {}).values()))
        d.ecrire("lexique", lexique)
    message = f"{sum(1 for l in lexique.values() if l.get('fr'))} tags proposés par le lexique de départ"
    if not reste:
        return {"message": message}
    modeles = tr.modeles_de_texte(relais.etat().get("modeles") or [])
    if not modeles:
        raise Refus(f"{message}. Pour les {len(reste)} autres, l'IA du PC ne répond pas : allume le PC, puis recommence.")
    with d.verrou():
        numero = d.lire("lexique_essais", 0) + 1                  # une réponse illisible n'est pas rendue une seconde fois
        d.ecrire("lexique_essais", numero)
    demandes = lx.demandes(reste, modeles[0], numero)
    relais.deposer([{k: v for k, v in x.items() if k != "ids"} for x in demandes])
    with d.verrou():
        d.ecrire("lexique_attente", [{"cle": x["cle"], "ids": x["ids"]} for x in demandes])
    return {"message": f"{message} ; {len(reste)} demandés au PC ({modeles[0]})"}


PERDUE = {"etat": "echec", "texte": "demande perdue par stash-plex : à relancer", "secondes": 0}


def a_relever(v: dict) -> bool:
    """Pas encore reçue, ou reçue vide par la 0.1.0, qui ne lisait que la clé « resume »."""
    return "etat" not in v or (v["etat"] == "fait" and not v.get("resume") and not v.get("relue"))


def controles_a_jour(essai: dict) -> dict:
    """Les contrôles de cette version, appliqués aussi aux traductions déjà reçues."""
    for f in essai.get("fiches") or []:
        for v in f["versions"]:
            if v.get("etat") == "fait":
                v["defauts"] = tr.controler(f["texte"], v.get("resume") or "", f["noms"], v.get("titre") or "")
    return essai


def relever(stash: Stash, d: Donnees, args: dict) -> dict:
    """Va chercher chez stash-plex les traductions terminées."""
    with d.verrou():
        essai, attente = d.lire("essai", {}), d.lire("lexique_attente", [])
        a_lire = [v["cle"] for f in essai.get("fiches") or [] for v in f["versions"] if a_relever(v)]
        a_lire += [x["cle"] for x in attente]
        if not a_lire:
            return {"reste": 0}
        res = relais_de(stash)[0].resultats(a_lire)
        for f in essai.get("fiches") or []:
            for v in f["versions"]:
                if not a_relever(v):
                    continue
                r = res.get(v["cle"]) or PERDUE
                if r["etat"] == "attente":
                    continue
                v.update(etat=r["etat"], secondes=r["secondes"])
                if r["etat"] == "fait":
                    v["titre"], v["resume"] = tr.lire_fiche(r["texte"]) if v.get("json", True) else tr.lire_texte(r["texte"], f["titre"])
                    v["relue"] = True
                    v["defauts"] = tr.controler(f["texte"], v["resume"], f["noms"], v["titre"])
                else:
                    v["titre"], v["resume"], v["defauts"] = "", "", [r["texte"] or "échec"]
        if essai:
            d.ecrire("essai", essai)
        if attente:
            lexique, encore = d.lire("lexique", {}), []
            for x in attente:
                r = res.get(x["cle"]) or PERDUE
                if r["etat"] == "fait":
                    lx.recevoir(lexique, x["ids"], r["texte"])
                elif r["etat"] == "attente":
                    encore.append(x)
            d.ecrire("lexique", lexique)
            d.ecrire("lexique_attente", encore)
            attente = encore
    return {"reste": sum(1 for f in essai.get("fiches") or [] for v in f["versions"] if a_relever(v)) + len(attente)}


def voter(stash: Stash, d: Donnees, args: dict) -> dict:
    with d.verrou():
        essai = d.lire("essai", {})
        fiche = next((f for f in essai.get("fiches") or [] if f["id"] == str(args.get("id"))), None)
        if not fiche:
            raise Refus("Cet essai n'existe plus : recharge la page.")
        choix = str(args.get("choix"))
        if choix != "aucune" and choix not in {v["cle"] for v in fiche["versions"]}:
            raise Refus("Choix inconnu.")
        essai["votes"][fiche["id"]] = choix
        d.ecrire("essai", essai)
    return {"message": "choix enregistré"}


def bilan(essai: dict) -> list[dict]:
    """Par modèle : préféré, défauts vus par les contrôles, temps moyen."""
    res = {m: {"modele": m, "prefere": 0, "avec_defaut": 0, "faites": 0, "secondes": 0.0} for m in essai.get("modeles") or []}
    for f in essai.get("fiches") or []:
        for v in f["versions"]:
            b = res[v["modele"]]
            if v.get("etat"):
                b["faites"] += 1
                b["secondes"] += v.get("secondes") or 0
                b["avec_defaut"] += bool(v.get("defauts"))
            b["prefere"] += (essai.get("votes") or {}).get(f["id"]) == v["cle"]
    return [{**b, "secondes": round(b["secondes"] / max(1, b["faites"]), 1)} for b in res.values()]


def lexique_enregistrer(stash: Stash, d: Donnees, args: dict) -> dict:
    lignes = args.get("lignes")
    if isinstance(lignes, str):
        lignes = json.loads(lignes)
    with d.verrou():
        lexique = d.lire("lexique", {})
        n = lx.enregistrer(lexique, lignes)
        d.ecrire("lexique", lexique)
    return {"message": f"{n} ligne{'s' if n > 1 else ''} enregistrée{'s' if n > 1 else ''}"}


def lexique_copier(stash: Stash, d: Donnees, args: dict) -> dict:
    return {"texte": lx.copier(d.lire("lexique", {}))}


def lexique_coller(stash: Stash, d: Donnees, args: dict) -> dict:
    with d.verrou():
        lexique = d.lire("lexique", {})
        b = lx.coller(lexique, args.get("texte"))
        if b["reprises"]:
            d.ecrire("lexique", lexique)
    message = f"{b['reprises']} lignes reprises comme propositions, à valider"
    if b["validees"]:
        message += f" ; {b['validees']} déjà validées, laissées"
    if b["refusees"]:
        message += f" ; {len(b['refusees'])} refusées : {' — '.join(b['refusees'][:5])}"
    return {"message": message}


def _liste(args: dict, cle: str) -> list:
    v = args.get(cle)
    v = json.loads(v) if isinstance(v, str) else v
    if not isinstance(v, list):
        raise Refus("Demande illisible.")
    return v


def tags_lire(stash: Stash, d: Donnees, args: dict) -> dict:
    """Onglet Tags : ce qui serait écrit, et l'historique."""
    s = d.lire("sauvegarde", {})
    historique, lexique, liens = d.lire("historique", []), d.lire("lexique", {}), d.lire("liens", {})
    tags, endpoint = tg.lire_tags(stash), stashdb(stash)
    return {"a_lier": tg.sans_lien(lexique, tags, liens, endpoint) if endpoint else [], "stashdb": bool(endpoint), "ecritures": stash.ecritures_autorisees(), "par_appel": tg.PAR_APPEL, "sauvegarde": s.get("date"),
            "sauvegarde_valable": time.time() - (s.get("a") or 0) <= tg.SAUVEGARDE_VALABLE,
            "plan": tg.plan(lexique, tags, d.lire("categories", {}), liens), "fusions": fu.prevues(lexique, tags),
            "fusionnes": [{"date": f["date"], "de": f["de"]["name"], "vers": f["vers"]["name"], "id": f["vers"]["id"]} for f in reversed(d.lire("fusions", []))],
            "historique": [{"n": e["n"], "date": e["date"], "id": e["id"], "avant": e["avant"]["name"], "apres": e["apres"]["name"], "etat": e["etat"]}
                           for e in reversed(historique)]}


def stashdb(stash: Stash) -> str:
    return next((b["endpoint"] for b in empreintes.bases(stash) if "stashdb.org" in (b.get("endpoint") or "")), "")


def tags_liens(stash: Stash, d: Donnees, args: dict) -> dict:
    endpoint = stashdb(stash)
    if not endpoint:
        raise Refus("StashDB n'est pas configurée dans Stash : Réglages › Fournisseurs de métadonnées.")
    with d.verrou():
        return tg.chercher_liens(stash, d, [str(i) for i in _liste(args, "ids")], endpoint)


def tags_fusionner(stash: Stash, d: Donnees, args: dict) -> dict:
    with d.verrou():
        return fu.fusionner(stash, d, [str(i) for i in _liste(args, "ids")])


def descriptions_coller(stash: Stash, d: Donnees, args: dict) -> dict:
    with d.verrou():
        lexique = d.lire("lexique", {})
        b = lx.coller_descriptions(lexique, args.get("texte"))
        if b["reprises"]:
            d.ecrire("lexique", lexique)
    refus = f" ; {len(b['refusees'])} refusées : {' — '.join(b['refusees'][:5])}" if b["refusees"] else ""
    return {"message": f"{b['reprises']} descriptions reprises{refus}"}


GENRES = {"studio": st.STUDIO, "performer": pf.PERFORMER}


def _genre(args: dict) -> fi.Genre:
    if args.get("genre") not in GENRES:
        raise Refus("Genre de fiche inconnu.")
    return GENRES[args["genre"]]


def fiches_chercher(stash: Stash, d: Donnees, args: dict) -> dict:
    """Tâche de Stash, ou une seule fiche demandée par la page. Ne fait que lire."""
    g = _genre(args)
    b = fi.chercher(stash, d, g, empreintes.bases(stash), progression, int(args.get("limite") or 0), [str(args["id"])] if args.get("id") else None)
    message = f"{b['faites']} fiches cherchées ({g.nom})" + (f", {b['reste']} à redemander" if b["reste"] else "") \
        + "".join(f" ; {n} : {e} erreurs" for n, e in b["erreurs"].items())
    journal("i", f"Générique : {message}")
    return {"message": message}


def fiches_lire(stash: Stash, d: Donnees, args: dict) -> dict:
    g, s = _genre(args), d.lire("sauvegarde", {})
    historique = d.journal(f"historique_{g.nom}")
    return {**fi.ecran(stash, d, g, stashdb(stash), str(args.get("liste") or "a_remplir"), max(0, int(args.get("page") or 0)),
                       str(args.get("cherche") or ""), mesures.chemin_local),
            "stashdb": bool(stashdb(stash)), "ecritures": stash.ecritures_autorisees(), "sauvegarde": s.get("date"),
            "sauvegarde_valable": time.time() - (s.get("a") or 0) <= tg.SAUVEGARDE_VALABLE,
            "actifs": [e["n"] for e in historique if e["etat"] in ("fait", "en cours")][::-1],
            "historique": [{"n": e["n"], "date": e["date"], "id": e["id"], "nom": e["nom"], "etat": e["etat"],
                            "quoi": "réseau créé" if e.get("creation") else ", ".join(g.libelles[c] for c in [*e["avant"], *(["image"] if "image" in e else [])])}
                           for e in historique[::-1][:100]]}


def fiches_appliquer(stash: Stash, d: Donnees, args: dict) -> dict:
    with d.verrou():
        return fi.appliquer(stash, d, _genre(args), _liste(args, "choix"), mesures.chemin_local)


def fiches_annuler(stash: Stash, d: Donnees, args: dict) -> dict:
    with d.verrou():
        return fi.annuler(stash, d, _genre(args), [int(n) for n in _liste(args, "numeros")], mesures.chemin_local)


def fiches_lier(stash: Stash, d: Donnees, args: dict) -> dict:
    with d.verrou():
        nom = fi.lier(stash, d, _genre(args), str(args.get("id")), str(args.get("lien")), stashdb(stash), mesures.chemin_local)
    return {"message": f"« {nom} » est lié. Ce que StashDB en dit est maintenant dans « À remplir »."}


def fiches_refuser(stash: Stash, d: Donnees, args: dict) -> dict:
    with d.verrou():
        fi.refuser(d, _genre(args), str(args.get("id")), str(args.get("champ")), _liste(args, "valeurs"))
    return {"message": "refus retenu"}


def performers_par_nom(stash: Stash, d: Donnees, args: dict) -> dict:
    """Bouton « Chercher ailleurs » d'une fiche : scrapers et Wikipédia, par le nom. Rien n'est sûr, tout va dans « Différences »."""
    g, i = pf.PERFORMER, str(args.get("id"))
    f = fi.une(stash, g, i)
    if not f:
        raise Refus("Cette fiche n'existe plus : recharge la page.")
    trouves = pf.par_nom(stash, d, f)
    with d.verrou():
        sources = d.lire("sources_performer", {})
        s = sources.setdefault(i, {"t": 0, "liens": [], "de": [], "candidats": []})
        s["de"] = [x for x in s["de"] if not x.get("garde")] + trouves
        d.ecrire("sources_performer", sources)
    return {"message": f"« {f['name']} » : {', '.join(x['base'] for x in trouves)}. À regarder dans « Différences »." if trouves else f"« {f['name']} » : rien trouvé ailleurs."}


def scrapers_lire(stash: Stash, d: Donnees, args: dict) -> dict:
    return {"scrapers": sc.lister(stash, d, "scene" if args.get("genre") == "scene" else "performer")}


def scrapers_choisir(stash: Stash, d: Donnees, args: dict) -> dict:
    with d.verrou():
        d.ecrire("scrapers", {**d.lire("scrapers", {}), str(args.get("id")): args.get("coche") in (True, "true")})
    return {}


def studios_coller(stash: Stash, d: Donnees, args: dict) -> dict:
    with d.verrou():
        b = st.coller(stash, d, args.get("texte"))
    refus = f" ; {len(b['refusees'])} refusées : {' — '.join(b['refusees'][:5])}" if b["refusees"] else ""
    return {"message": f"{b['reprises']} descriptions reprises{refus}"}


def studios_reseaux(stash: Stash, d: Donnees, args: dict) -> dict:
    with d.verrou():
        return st.creer_reseaux(stash, d, [str(i) for i in _liste(args, "ids")], stashdb(stash))


def tags_sauvegarder(stash: Stash, d: Donnees, args: dict) -> dict:
    tg.sauvegarder(stash, d)
    return {"message": "sauvegarde faite, dans le dossier de sauvegarde de Stash"}


def tags_appliquer(stash: Stash, d: Donnees, args: dict) -> dict:
    with d.verrou():
        return tg.appliquer(stash, d, [str(i) for i in _liste(args, "ids")])


def tags_annuler(stash: Stash, d: Donnees, args: dict) -> dict:
    with d.verrou():
        return tg.annuler(stash, d, [int(n) for n in _liste(args, "numeros")])


def lire(stash: Stash, d: Donnees, args: dict) -> dict:
    """Tout ce que montre la page."""
    lexique = d.lire("lexique", {})
    tags = stash.requete(mesures.REQ_TAGS)["findTags"]["tags"] if lexique else []
    heurts = lx.collisions(lexique, tags)
    essai = controles_a_jour(d.lire("essai", {}))
    votes = essai.get("votes") or {}
    tout_vote = bool(essai.get("fiches")) and (essai.get("revele") or len(votes) >= len(essai["fiches"]))
    return {
        **d.lire("mesures", {"resume": None, "exemples": []}), "version": VERSION, "calcul": d.lire("calcul", None),
        "essai": {"date": essai.get("date"), "votes": votes, "nombre": len(essai.get("fiches") or []),
                  "seul": len(essai.get("modeles") or []) == 1,
                  "echantillon": len(d.lire("echantillon", [])),
                  "neufs": sum(1 for e in d.lire("echantillon", []) if e["id"] not in deja_vus(essai)),
                  "fiches": [{**f, "versions": [{k: x for k, x in v.items() if k != "modele" or tout_vote}
                                                for v in f["versions"]]} for f in essai.get("fiches") or []],
                  "bilan": bilan(essai) if tout_vote else None},
        "lexique": sorted(({"id": i, **l, "collisions": heurts.get(i) or []} for i, l in lexique.items()),
                          key=lambda l: (-l["scenes"], l["en"].lower())),
        "categories": CATEGORIES,
        "en_attente": sum(1 for f in essai.get("fiches") or [] for v in f["versions"] if a_relever(v))
        + len(d.lire("lexique_attente", [])),
    }


MODES = {"fiches_chercher": fiches_chercher, "fiches_lire": fiches_lire, "fiches_appliquer": fiches_appliquer, "fiches_annuler": fiches_annuler,
         "fiches_lier": fiches_lier, "fiches_refuser": fiches_refuser, "studios_coller": studios_coller, "studios_reseaux": studios_reseaux,
         "performers_par_nom": performers_par_nom, "scrapers_lire": scrapers_lire, "scrapers_choisir": scrapers_choisir,
         "calculer": calculer, "lire": lire, "essai_lancer": essai_lancer, "relever": relever, "voter": voter, "reveler": reveler, "tags_lire": tags_lire, "tags_sauvegarder": tags_sauvegarder,
         "tags_appliquer": tags_appliquer, "tags_annuler": tags_annuler, "tags_liens": tags_liens, "tags_fusionner": tags_fusionner,
         "descriptions_coller": descriptions_coller,
         "lexique_proposer": lexique_proposer, "lexique_enregistrer": lexique_enregistrer, "lexique_copier": lexique_copier, "lexique_coller": lexique_coller}


def principal(entree: dict) -> dict:
    args = entree.get("args") or {}
    mode = args.get("mode") or "calculer"
    connexion = entree.get("server_connection") or {}
    if mode not in MODES:
        return {"error": f"opération inconnue : {mode}"}
    try:
        return {"output": MODES[mode](Stash(connexion), Donnees(connexion), args)}
    except Refus as e:
        journal("w", f"Générique : {e}")
        return {"error": str(e)}
    except Injoignable as e:
        journal("e", f"Générique : Stash en erreur — {e}")
        return {"error": f"Stash en erreur : {e}"}


if __name__ == "__main__":
    print(json.dumps(principal(json.loads(sys.stdin.read() or "{}")), ensure_ascii=False))
