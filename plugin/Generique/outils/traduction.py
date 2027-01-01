"""Consignes, contrôles et essai de traduction. Le plugin dépose ses textes chez stash-plex et vient chercher le résultat."""

from __future__ import annotations

import hashlib
import json
import random
import re

from .donnees import normaliser

NB_ESSAIS = 20
MOTS_ANGLAIS = {"the", "and", "with", "his", "him", "this", "that", "from", "they", "their", "then", "when", "who",
                "into", "until", "while", "but", "has", "have", "are", "was", "gets", "for", "as", "he", "on", "to"}
REFUS = re.compile(r"je ne (?:peux|suis) pas|désolé|je refuse|contenu (?:inapproprié|explicite)|i can(?:'|no)t|i'm sorry"
                   r"|as an ai|en tant qu'(?:ia|intelligence)", re.I)
# Un mot qui ferait passer un adulte pour un mineur est une faute de traduction (« boy » = « mec ») : texte à revoir.
MINEUR = re.compile(r"\b(?:enfants?|garçonnets?|garçons?|gamins?|adolescente?s?|ados?|mineurs?|écoliers?|collégiens?|lycéens?"
                    r"|petits? garçons?|fillettes?)\b", re.I)

CONSIGNE = """Tu traduis de l'anglais vers le français des fiches de films pornographiques gays destinées à une vidéothèque privée.
Tous les participants sont des hommes adultes, acteurs professionnels ou amateurs majeurs.
Règles :
- Traduis fidèlement, phrase par phrase. N'ajoute rien, ne résume pas, n'explique pas, n'adoucis pas le registre : un texte cru reste cru.
- Tous les accords se font au masculin.
- Garde exactement les noms des acteurs, des studios et des séries.
- « boy », « boys », « guy », « dude », « lad » se traduisent par « mec », « gars » ou « jeune homme », jamais par un mot qui désigne un enfant ou un adolescent.
- Garde en anglais ces mots du milieu : {gardes}.
- Traduis ainsi : {traduits}.
Réponds seulement par un objet JSON : {{"titre": "titre traduit", "resume": "texte traduit"}}"""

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


def consigne_resume(texte: str, lexique: dict[str, tuple[str | None, str]]) -> str:
    """Seuls les mots du lexique présents dans le texte : une consigne courte est mieux suivie."""
    n = f" {normaliser(texte)} "
    gardes = sorted(k for k, (fr, _) in lexique.items() if fr is None and f" {k} " in n)
    traduits = sorted(f"{k} = {fr}" for k, (fr, _) in lexique.items() if fr and f" {k} " in n)
    return CONSIGNE.format(gardes=", ".join(gardes[:40]) or "aucun", traduits=" ; ".join(traduits[:40]) or "libre")


def choisir(scenes: list[dict], nombre: int = NB_ESSAIS) -> list[dict]:
    """Vingt résumés anglais de longueurs et de studios variés ; toujours les mêmes pour une même collection."""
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
    bons = [m for m in modeles if not re.search(r"vl|vision|llava|embed|bge|minilm|coder", m, re.I)]
    def rang(m):
        return next((i for i, p in enumerate(("qwen2.5:14b", "mistral-nemo", "qwen2.5:7b")) if m.startswith(p)), 9), m
    return sorted(bons, key=rang)[:3]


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


def controler(source: str, traduit: str, noms: list[str]) -> list[str]:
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
    n_source, n_traduit = f" {normaliser(source)} ", f" {normaliser(traduit)} "
    perdus = sorted({nom for nom in noms for p in [normaliser(nom).split(" ")[0]]
                     if len(p) > 2 and f" {p} " in n_source and p not in n_traduit})
    if perdus:
        d.append("nom disparu : " + ", ".join(perdus))
    if MINEUR.search(traduit):
        d.append("mot à corriger (âge)")
    return d
