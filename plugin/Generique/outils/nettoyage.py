"""Valeurs des sources de performers, nettoyées au moment de proposer : une règle corrigée ici n'oblige pas à relancer la recherche.

Erreurs vues sur une vraie installation le 02/01/2027, avec les scrapers de CommunityScrapers."""

from __future__ import annotations

import re
import time

from .donnees import normaliser

# Scrapers bâtis sur AyloAPI : « measurements » d'un homme = longueur du pénis en pouces.
AYLO = {"men.com", "bromo", "sean cody", "reality dudes", "gay wire", "czech hunter (bigstr)", "why not bi", "trans angels", "nextdoorhobby", "blackmaleme", "squirted",
        "mile high media (gay)", "mile high media (bi and trans)", "mile high media (straight)", "babes", "bangbros", "brazzers", "deviante", "digital playground", "erito",
        "fakehub", "hentai pros", "killergram", "letsdoeit", "metro hd", "mofos", "mypervyfamily", "property sex", "reality kings", "sexy hub", "touchmywife",
        "true amateurs", "tube8vip", "twistys", "voyr"}
PAYS = {"american": "US", "united states": "US", "usa": "US", "canadian": "CA", "canada": "CA", "british": "GB", "english": "GB", "scottish": "GB", "welsh": "GB",
        "united kingdom": "GB", "uk": "GB", "england": "GB", "scotland": "GB", "irish": "IE", "ireland": "IE", "french": "FR", "france": "FR", "german": "DE", "germany": "DE",
        "spanish": "ES", "spain": "ES", "portuguese": "PT", "portugal": "PT", "italian": "IT", "italy": "IT", "czech": "CZ", "czech republic": "CZ", "slovak": "SK",
        "slovakia": "SK", "hungarian": "HU", "hungary": "HU", "polish": "PL", "poland": "PL", "russian": "RU", "russia": "RU", "ukrainian": "UA", "ukraine": "UA",
        "brazilian": "BR", "brazil": "BR", "argentinian": "AR", "argentine": "AR", "argentina": "AR", "colombian": "CO", "colombia": "CO", "venezuelan": "VE",
        "venezuela": "VE", "mexican": "MX", "mexico": "MX", "cuban": "CU", "cuba": "CU", "puerto rican": "PR", "puerto rico": "PR", "australian": "AU", "australia": "AU",
        "dutch": "NL", "netherlands": "NL", "belgian": "BE", "belgium": "BE", "swiss": "CH", "switzerland": "CH", "austrian": "AT", "austria": "AT", "swedish": "SE",
        "sweden": "SE", "norwegian": "NO", "norway": "NO", "danish": "DK", "denmark": "DK", "finnish": "FI", "finland": "FI", "greek": "GR", "greece": "GR",
        "romanian": "RO", "romania": "RO", "bulgarian": "BG", "bulgaria": "BG", "serbian": "RS", "serbia": "RS", "croatian": "HR", "croatia": "HR", "turkish": "TR",
        "turkey": "TR", "israeli": "IL", "israel": "IL", "lebanese": "LB", "lebanon": "LB", "moroccan": "MA", "morocco": "MA", "algerian": "DZ", "algeria": "DZ",
        "tunisian": "TN", "tunisia": "TN", "south african": "ZA", "south africa": "ZA", "japanese": "JP", "japan": "JP", "thai": "TH", "thailand": "TH",
        "filipino": "PH", "philippines": "PH", "vietnamese": "VN", "vietnam": "VN", "latvian": "LV", "latvia": "LV", "lithuanian": "LT", "lithuania": "LT",
        "estonian": "EE", "estonia": "EE", "belarusian": "BY", "belarus": "BY"}
ETHNIES = {"white": "Caucasian", "white people": "Caucasian", "white americans": "Caucasian", "olive": None}
MARGES = {"height_cm": 3, "weight": 5, "penis_length": 2, "career_start": 1, "career_end": 1}      # en deçà, deux sources disent la même chose
DATES = ("birthdate", "death_date")


def pays(v) -> str | None:
    """Code à deux lettres, comme dans Stash ; une ville ou un nom inconnu n'est pas proposé."""
    v = str(v or "").strip()
    return v.upper() if re.fullmatch(r"[A-Za-z]{2}", v) and v.lower() != "uk" else PAYS.get(normaliser(v))


def _marques(v) -> str | None:
    """Tatouages, piercings : « None » parasite et mots collés (« EarNipple »)."""
    t = re.sub(r"^\s*none(?=[A-Z]|\W|$)[\s,;]*", "", str(v or ""), flags=re.I) if not re.match(r"\s*None[A-Z]", str(v or "")) else re.sub(r"^\s*None", "", str(v))
    return re.sub(r"(Ear|Nipple|Lip|Nose|Tongue|Navel|Eyebrow|Septum|Genital)(?=[A-Z])", r"\1, ", t).strip() or None


def _nombre(v) -> float:
    m = re.search(r"\d+(?:[.,]\d+)?", str(v or ""))
    return float(m.group().replace(",", ".")) if m else 0


def poids(kilos: float, taille: float) -> float | None:
    """Poids en kilos. Erreur d'unité corrigée seulement si la taille ne laisse qu'une lecture possible ; sinon rien.

    190 pour 183 cm : des livres prises pour des kilos (86). 34 pour 180 cm : des kilos divisés comme des livres (75)."""
    if not taille:
        return kilos if 45 <= kilos <= 130 else None
    def imc(k):
        return k / (taille / 100) ** 2
    if 17.5 <= imc(kilos) <= 40:
        return kilos
    autre = kilos / 2.2046 if imc(kilos) > 45 else kilos * 2.2046 if 0 < imc(kilos) < 16 else 0      # entre les deux : douteux
    return round(autre) if 18.5 <= imc(autre) <= 35 else None


def longueur(v: float) -> float | None:
    """En centimètres ; de 5 à 11, ce sont des pouces."""
    return round(v * 2.54, 1) if 5 <= v < 11 else v if 11 <= v <= 35 else None


def nettoyer(f: dict, de: dict) -> dict:
    """Une source, prête à proposer. L'original gardé sur disque n'est pas touché."""
    c, aylo = dict(de["champs"]), str(de.get("base") or "").split(" (trouvé")[0].strip().lower() in AYLO
    homme = (f.get("gender") or c.get("gender")) not in ("FEMALE", "TRANSGENDER_FEMALE")
    if homme:
        c["fake_tits"] = None
        if c.get("measurements") and not re.search(r"\d{2}\D+\d{2}", str(c["measurements"])):
            pouces = _nombre(c["measurements"])
            if aylo and not c.get("penis_length") and 4 <= pouces <= 14:
                c["penis_length"] = round(pouces * 2.54, 1)
            c["measurements"] = None
    c["weight"] = poids(_nombre(c.get("weight")), _nombre(f.get("height_cm") or c.get("height_cm")))
    c["penis_length"] = longueur(_nombre(c.get("penis_length")))
    fin = str(c.get("career_end") or "")[:4]
    if fin.isdigit() and int(fin) >= time.localtime().tm_year - 2 and not (f.get("death_date") or c.get("death_date")):
        c["career_end"] = None                       # les sites donnent la dernière année créditée, pas une retraite
    if c.get("country"):
        c["country"] = pays(c["country"])
    if c.get("ethnicity"):
        c["ethnicity"] = ETHNIES.get(normaliser(c["ethnicity"]), c["ethnicity"])
    for champ, mot in (("eye_color", "eyed"), ("eye_color", "eyes"), ("hair_color", "hair")):
        v = str(c.get(champ) or "")
        if v.lower().endswith(" " + mot):
            v = v[:-len(mot)].strip()
        c[champ] = v[:1].upper() + v[1:] or None
    for champ in ("tattoos", "piercings"):
        if c.get(champ):
            c[champ] = _marques(c[champ])
    c["urls"] = [u for u in c.get("urls") or [] if not re.match(r"https?://(www\.)?(stashdb\.org|fansdb\.cc)/", u)]
    return {**de, "champs": c}


def proches(champ: str, a, b) -> bool:
    """Écart trop petit, ou valeur seulement moins précise : ce n'est pas une différence à trancher."""
    if champ in MARGES:
        return abs(_nombre(a) - _nombre(b)) <= MARGES[champ]
    return champ in DATES and str(a).startswith(str(b))


def a_trancher(champ: str, de: dict) -> bool:
    """Un site remplit les vides ; il ne conteste une valeur déjà là que pour une date (ou s'il a été demandé par le nom)."""
    return bool(de.get("adresse") or de.get("garde") or champ in DATES)
