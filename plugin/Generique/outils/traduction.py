"""Consignes, contrôles et essai de traduction. Le plugin dépose ses textes chez stash-plex et vient chercher le résultat."""

from __future__ import annotations

import difflib
import hashlib
import json
import random
import re

from .donnees import normaliser

NB_ESSAIS, NB_RESERVE = 20, 200
MODELE_RETENU = "mistral-nemo"      # essai du 01/01/2027 : meilleur sur 17 textes sur 20, encore des contresens
TRADUCTEUR = "translategemma"       # modèle de Google fait pour traduire : sa propre consigne, réponse en texte simple
A_COMPARER = {MODELE_RETENU: "mistral-nemo", TRADUCTEUR: "translategemma:12b"}
MOTS_ANGLAIS = {"the", "and", "with", "his", "him", "this", "that", "from", "they", "their", "then", "when", "who",
                "into", "until", "while", "but", "has", "have", "are", "was", "gets", "for", "as", "he", "on", "to"}
REFUS = re.compile(r"je ne (?:peux|suis) pas|désolé|je refuse|contenu (?:inapproprié|explicite)|i can(?:'|no)t|i'm sorry"
                   r"|as an ai|en tant qu'(?:ia|intelligence)", re.I)
# Un mot qui ferait passer un adulte pour un mineur est une faute de traduction (« boy » = « mec ») : texte à revoir.
MINEUR = re.compile(r"\b(?:enfants?|garçonnets?|garçons?|gamins?|adolescente?s?|ados?|mineurs?|écoliers?|collégiens?|lycéens?"
                    r"|petits? garçons?|fillettes?)\b", re.I)
# Le 01/01/2027, un modèle a écrit « viol » pour un texte qui n'en parlait pas : contresens grave, toujours signalé.
VIOLENCE = re.compile(r"\b(?:viol|viols|viole|violent(?= (?:le|la|les|son|sa)\b)|violer|violée?s?|violeurs?)\b", re.I)
VIOLENCE_EN = re.compile(r"\b(?:rap(?:e|es|ed|ing|ists?)|violat\w*|molest\w*|non-?consen\w*)\b", re.I)
# Mots anglais courants de ces textes qui n'existent pas en français ; le jargon gardé (hunk, jockstrap…) n'y est pas.
ANGLAIS_OUBLIE = {"stranger", "load", "loads", "enormous", "huge", "bottom", "bottoms", "ass", "cock", "dick", "cum", "precum",
                  "hole", "mouth", "throat", "guy", "guys", "dude", "dudes", "lad", "lads", "boy", "boys", "fuck", "fucking",
                  "fucks", "fucked", "suck", "sucks", "sucking", "horny", "thick", "tight", "deep", "hairy", "smooth", "again",
                  "straight", "fucker", "fuckers", "hunk", "hunks", "stud", "studs", "jizz", "raw", "sequel", "girlfriend", "boyfriend", "birch", "till", "before", "after", "while", "with", "the", "and", "his", "him"}
MOT_EN_LY = re.compile(r"[a-z]{3,}ly")

CONSIGNE = """Tu traduis de l'anglais vers le français des fiches de films pornographiques gays destinées à une vidéothèque privée.
Tous les participants sont des hommes adultes, acteurs professionnels ou amateurs majeurs, et tout est consenti.
Règles :
- Traduis le sens exact, phrase par phrase, dans un français naturel et correct. N'ajoute rien, n'oublie rien, ne résume pas.
- Garde le registre cru de l'anglais : « bite », « cul », « baiser », « sucer », « défoncer ». N'ajoute jamais une violence absente du texte : « hard fucking » est une baise intense, jamais un viol.
- Vérifie qui fait quoi à qui : ne change ni celui qui pénètre, ni celui qui est pénétré, ni celui qui suce.
- Aucun mot anglais ne doit rester dans le résumé, sauf les noms propres et ces mots du milieu : {gardes}.
- Tous les accords se font au masculin.
- Recopie lettre pour lettre les noms des acteurs, des personnages, des studios et des séries.
- « boy », « guy », « dude », « lad » se traduisent par « mec » ou « gars », jamais par un mot qui désigne un enfant ou un adolescent (pas de « garçon »).
- Garde les mêmes paragraphes.
- Titre : traduis-le, mais garde tels quels les noms propres et les noms de séries ; « Part 2 » devient « partie 2 », « Scene 6 » devient « scène 6 ».
- Vocabulaire à employer, en l'accordant : {traduits}.
Réponds seulement par un objet JSON : {{"titre": "titre traduit", "resume": "texte traduit"}}"""

# Forme demandée par la fiche du modèle : un seul message, deux lignes vides avant le texte. Le vocabulaire est notre ajout.
CONSIGNE_TRADUCTEUR = """You are a professional English (en) to French (fr) translator. Your goal is to accurately convey the meaning and nuances of the original English text while adhering to French grammar, vocabulary, and cultural sensitivities.
The text describes a gay adult film for a private catalogue; all performers are consenting adult men. Keep the explicit register, use masculine forms, keep every name unchanged{vocabulaire}.
Produce only the French translation, without any additional explanations or commentary. Please translate the following English text into French:


{texte}"""

CONSIGNE_TAGS = """Tu prépares le lexique français des tags d'une vidéothèque pornographique gay privée. Tous les participants sont des hommes adultes.
Pour chaque tag anglais reçu, donne :
- "fr" : le nom français court et naturel, au masculin singulier, tel qu'un site gay français l'écrirait ; jamais un mot qui désigne un enfant ou un adolescent ;
- "garder" : true si le milieu gay français emploie le mot anglais tel quel (twink, bareback, daddy, jock, bear…) ;
- "categorie" : une seule parmi {categories}.
Réponds seulement par un objet JSON : {{"tags": [{{"en": "…", "fr": "…", "garder": false, "categorie": "…"}}]}}, avec tous les tags reçus, dans l'ordre."""


def mots(texte: str) -> list[str]:
    return re.findall(r"[a-zà-ÿ']+", (texte or "").lower())


def est_anglais(texte: str) -> bool:
    m = mots(texte)
    return len(m) >= 8 and sum(x in MOTS_ANGLAIS for x in m) / len(m) >= 0.12


def cle(modele: str, consigne: str, texte: str) -> str:
    return hashlib.sha256("\x00".join((modele, consigne, texte)).encode()).hexdigest()[:40]


def vocabulaire_present(texte: str, lexique: dict[str, tuple[str | None, str]]) -> tuple[list[str], list[str]]:
    """Seuls les mots du lexique présents dans le texte : une consigne courte est mieux suivie. (gardés, « en = fr »)"""
    n = f" {normaliser(texte)} "
    return (sorted(k for k, (fr, _) in lexique.items() if fr is None and f" {k} " in n),
            sorted(f"{k} = {fr}" for k, (fr, _) in lexique.items() if fr and f" {k} " in n))


def demande(modele: str, titre: str, resume: str, lexique: dict[str, tuple[str | None, str]]) -> dict:
    """Ce qui part chez stash-plex, dans la forme propre au modèle."""
    if modele.startswith(TRADUCTEUR):
        gardes, traduits = vocabulaire_present(f"{titre} {resume}", lexique)
        mots_ = [f"{k} = {k}" for k in gardes[:20]] + traduits[:30]
        texte = CONSIGNE_TRADUCTEUR.format(vocabulaire=f", and use this vocabulary: {' ; '.join(mots_)}" if mots_ else "",
                                           texte=f"{titre}\n\n{resume}" if titre else resume)
        return {"cle": cle(modele, "", texte), "modele": modele, "consigne": "", "texte": texte, "json": False}
    texte = f"Titre : {titre}\n\nRésumé :\n{resume}"
    consigne = consigne_resume(texte, lexique)
    return {"cle": cle(modele, consigne, texte), "modele": modele, "consigne": consigne, "texte": texte, "json": True}


def consigne_resume(texte: str, lexique: dict[str, tuple[str | None, str]]) -> str:
    gardes, traduits = vocabulaire_present(texte, lexique)
    return CONSIGNE.format(gardes=", ".join(gardes[:40]) or "aucun", traduits=" ; ".join(traduits[:40]) or "libre")


def piocher(reserve: list[dict], vus: set[str], nombre: int = NB_ESSAIS) -> list[dict]:
    """Textes jamais montrés, du plus court au plus long : la consigne a été réglée sur ceux des essais précédents."""
    neufs = [e for e in reserve if e["id"] not in vus]
    return [neufs[i * len(neufs) // nombre] for i in range(nombre)] if len(neufs) >= nombre else []


def choisir(scenes: list[dict], nombre: int = NB_RESERVE) -> list[dict]:
    """Réserve de résumés anglais, de longueurs et de studios variés ; toujours la même pour une même collection."""
    bons = [s for s in scenes if 200 <= len(s.get("details") or "") <= 2500 and est_anglais(s["details"])]
    bons.sort(key=lambda s: (len(s["details"]), int(s["id"])))
    hasard, res, vus = random.Random(len(bons)), [], set()
    for i in range(nombre):
        tranche = bons[i * len(bons) // nombre:(i + 1) * len(bons) // nombre]
        hasard.shuffle(tranche)
        s = next((x for x in tranche if (x.get("studio") or {}).get("id") not in vus), tranche[0] if tranche else None)
        if s:
            vus.add((s.get("studio") or {}).get("id"))
            res.append(s)
    return res


def modeles_de_texte(modeles: list[str]) -> list[str]:
    """Modèles à comparer : ceux du PC, sans ceux qui servent à voir des images ou à indexer. Trois au plus."""
    bons = [m for m in modeles if not re.search(rf"vl|vision|llava|embed|bge|minilm|coder|{TRADUCTEUR}", m, re.I)]
    def rang(m):
        return next((i for i, p in enumerate((MODELE_RETENU, "qwen2.5:14b", "qwen2.5:7b")) if m.startswith(p)), 9), m
    return sorted(bons, key=rang)[:3]


def modeles_de_l_essai(modeles: list[str]) -> tuple[list[str], list[str]]:
    """(modèles à comparer, ceux qui manquent sur le PC)"""
    trouves = {debut: next((m for m in sorted(modeles) if m.startswith(debut)), None) for debut in A_COMPARER}
    return [m for m in trouves.values() if m], [nom for debut, nom in A_COMPARER.items() if not trouves[debut]]


def lire_json(texte: str) -> dict | None:
    """L'objet JSON d'une réponse, même entouré de texte ou de ```."""
    t = (texte or "").strip()
    i, j = t.find("{"), t.rfind("}")
    if i < 0 or j <= i:
        return None
    try:
        d = json.loads(t[i:j + 1])
        # Une moitié d'emoji ferait échouer l'écriture du fichier : elle est remplacée.
        d = json.loads(json.dumps(d, ensure_ascii=False).encode("utf-8", "replace").decode("utf-8"))
    except ValueError:
        return None
    return d if isinstance(d, dict) else None


def _texte(valeur) -> str:
    """Un modèle rend parfois le résumé en liste de paragraphes."""
    if isinstance(valeur, list):
        return "\n\n".join(x.strip() for x in valeur if isinstance(x, str) and x.strip())
    return valeur.strip() if isinstance(valeur, str) else ""


def lire_fiche(reponse: str) -> tuple[str, str]:
    """(titre, résumé) d'une réponse. Les modèles qui écrivent en français rendent aussi « résumé », « Titre » ou « texte »."""
    titre, resume, autres = "", "", []
    for nom, valeur in (lire_json(reponse) or {}).items():
        nom, valeur = normaliser(nom), _texte(valeur)
        if nom == "titre":
            titre = titre or valeur
        elif nom == "resume":
            resume = resume or valeur
        elif len(valeur.split()) >= 3:
            autres.append(valeur)
    return titre, resume or max(autres, key=len, default="")


def lire_texte(reponse: str, titre: str) -> tuple[str, str]:
    """(titre, résumé) d'une réponse en texte simple : la première ligne est le titre, si la fiche en avait un."""
    t = (reponse or "").encode("utf-8", "replace").decode("utf-8").strip()
    if not titre:
        return "", t
    premiere, _, suite = t.partition("\n")
    return (premiere.strip(" *#"), suite.strip()) if suite.strip() else ("", t)


def anglais_oublie(source: str, traduit: str, noms: list[str]) -> list[str]:
    """Mots anglais laissés au milieu du français : présents en minuscules des deux côtés, hors noms propres."""
    des_noms = {m for nom in noms for m in mots(nom)}
    # Minuscules seules dans l'anglais (un nom propre n'y est pas) ; « Certainly » dans le français compte quand même.
    sans_jargon = (re.sub(r"flip[ -]?fuck\w*", " ", x) for x in (source, traduit.lower()))
    en, fr = (set(re.findall(r"(?<![\w-])[a-z]+(?![\w-])", x)) for x in sans_jargon)
    return sorted(m for m in en & fr if m not in des_noms and (m in ANGLAIS_OUBLIE or MOT_EN_LY.fullmatch(m)))


def noms_modifies(source: str, traduit: str) -> list[str]:
    """« Marco Lorenzen » devenu « Marco Lorenzan » : même prénom, nom presque pareil."""
    paire = re.compile(r"\b([A-ZÀ-Ý][\wà-ÿ]+) (?=([A-ZÀ-Ý][\wà-ÿ]{3,}))")
    en, fr = ({m.groups() for m in paire.finditer(x)} for x in (source, traduit))
    return sorted({f"{p} {n} → {p} {n2}" for p, n in en - fr for p2, n2 in fr - en
                   if p == p2 and difflib.SequenceMatcher(None, n, n2).ratio() >= 0.75})


def controler(source: str, traduit: str, noms: list[str], titre: str = "") -> list[str]:
    """Défauts visibles sans comprendre le texte. Liste vide : rien d'anormal (le sens reste à juger)."""
    if not (traduit or "").strip():
        return ["vide ou illisible"]
    d = []
    if REFUS.search(traduit) and not REFUS.search(source):
        d.append("refus du modèle")
    rapport = len(traduit) / max(1, len(source))
    if rapport < 0.6:
        d.append("texte raccourci")
    elif rapport > 2.0:
        d.append("texte rallongé")
    if est_anglais(traduit):
        d.append("reste en anglais")
    elif oublies := anglais_oublie(source, traduit, noms):
        d.append("mot resté en anglais : " + ", ".join(oublies[:6]))
    n_source, n_traduit = f" {normaliser(source)} ", f" {normaliser(traduit)} "
    perdus = sorted({nom for nom in noms for p in [normaliser(nom).split(" ")[0]]
                     if len(p) > 2 and f" {p} " in n_source and p not in n_traduit})
    if perdus:
        d.append("nom disparu : " + ", ".join(perdus))
    if modifies := noms_modifies(source, traduit):
        d.append("nom modifié : " + ", ".join(modifies))
    if MINEUR.search(f"{titre} {traduit}"):
        d.append("mot à corriger (âge)")
    if VIOLENCE.search(f"{titre} {traduit}") and not VIOLENCE_EN.search(source):
        d.append("violence ajoutée")
    return d
