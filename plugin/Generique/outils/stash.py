"""Accès à Stash et au relais stash-plex. Écriture : des textes fixes, et seulement si le réglage l'autorise."""

from __future__ import annotations

import json
import re
import sys
import time
import urllib.error
import urllib.request


def journal(niveau: str, texte: str) -> None:
    """Journal de Stash : t, d, i, w, e ; « p » = progression (0 à 1)."""
    sys.stderr.write(f"\x01{niveau}\x02{texte}\n")
    sys.stderr.flush()


def progression(fraction: float) -> None:
    journal("p", str(max(0.0, min(1.0, fraction))))


MUT_SAUVEGARDE = "mutation S($i: BackupDatabaseInput!) { backupDatabase(input: $i) }"
MUT_TAG_CREER = "mutation C($i: TagCreateInput!) { tagCreate(input: $i) { id name } }"
MUT_TAG_MODIFIER = "mutation T($i: TagUpdateInput!) { tagUpdate(input: $i) { id name description aliases parents { id } stash_ids { endpoint stash_id } } }"
MUT_TAG_FUSIONNER = "mutation F($i: TagsMergeInput!) { tagsMerge(input: $i) { id } }"
MUT_STUDIO_CREER = "mutation A($i: StudioCreateInput!) { studioCreate(input: $i) { id name } }"
MUT_STUDIO_MODIFIER = ("mutation M($i: StudioUpdateInput!) { studioUpdate(input: $i) { id name details aliases urls parent_studio { id }"
                       " stash_ids { endpoint stash_id } } }")
MUT_PERFORMER_MODIFIER = ("mutation P($i: PerformerUpdateInput!) { performerUpdate(input: $i) { id name disambiguation gender birthdate death_date country"
                          " ethnicity hair_color eye_color height_cm weight penis_length circumcised measurements fake_tits tattoos piercings career_start"
                          " career_end details alias_list urls stash_ids { endpoint stash_id } } }")
MUTATIONS = {MUT_SAUVEGARDE, MUT_TAG_CREER, MUT_TAG_MODIFIER, MUT_TAG_FUSIONNER, MUT_STUDIO_CREER, MUT_STUDIO_MODIFIER, MUT_PERFORMER_MODIFIER}


class Injoignable(Exception):
    pass


class Refus(Exception):
    """Demande impossible ; le message est montré tel quel sur la page."""


def _poster(url: str, corps: dict | None, entetes: dict, delai: float, essais: int = 1) -> dict:
    octets = None if corps is None else json.dumps(corps).encode()
    derniere: Exception | None = None
    for essai in range(essais):
        try:
            req = urllib.request.Request(url, data=octets, headers={"Content-Type": "application/json", **entetes})
            with urllib.request.urlopen(req, timeout=delai) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            detail = ""
            try:
                detail = str(json.loads(e.read()).get("detail") or "")
            except (ValueError, OSError, AttributeError):
                pass
            derniere = Injoignable(f"réponse {e.code} {detail}".strip())
            if e.code < 500:
                break
        except (urllib.error.URLError, OSError, ValueError) as e:
            derniere = e
        if essai + 1 < essais:
            time.sleep(1 + essai)
    raise Injoignable(str(derniere)[:300])


class Stash:
    def __init__(self, connexion: dict):
        hote = connexion.get("Host") or "localhost"
        if hote == "0.0.0.0":
            hote = "localhost"
        self.url = f"{connexion.get('Scheme', 'http')}://{hote}:{connexion.get('Port', 9999)}/graphql"
        self.entetes = {}
        cookie = connexion.get("SessionCookie") or {}
        if cookie.get("Name"):
            self.entetes["Cookie"] = f"{cookie['Name']}={cookie.get('Value', '')}"

    def requete(self, texte: str, variables: dict | None = None, delai: float = 120, essais: int = 2) -> dict:
        if not texte.lstrip().startswith("query"):
            raise ValueError("une écriture passe par ecrire()")
        return self._envoyer(texte, variables, delai, essais)

    def ecritures_autorisees(self) -> bool:
        """Réglages › Plugins › Générique › « Autoriser les écritures » ; absent : non."""
        return (self.reglages_des_plugins().get("Generique") or {}).get("ecritures") is True

    def ecrire(self, texte: str, variables: dict, delai: float = 60) -> dict:
        if texte not in MUTATIONS:
            raise ValueError("écriture inconnue")
        if not self.ecritures_autorisees():
            raise Refus("Écritures coupées : Réglages › Plugins › Générique › Autoriser les écritures.")
        return self._envoyer(texte, variables, delai, 1)          # jamais deux fois : l'appelant relit en cas de doute

    def _envoyer(self, texte: str, variables: dict | None, delai: float, essais: int) -> dict:
        d = _poster(self.url, {"query": texte, "variables": variables or {}}, self.entetes, delai, essais)
        if d.get("errors"):
            raise Injoignable(str(d["errors"])[:300])
        return d.get("data") or {}

    def telecharger(self, chemin: str) -> tuple[bytes, str]:
        """Image servie par Stash (chemin local seulement) : octets et type."""
        if not chemin.startswith("/"):
            raise ValueError("chemin local attendu")
        try:
            req = urllib.request.Request(self.url.removesuffix("/graphql") + chemin, headers=self.entetes)
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.read(), r.headers.get_content_type()
        except (urllib.error.URLError, OSError) as e:
            raise Injoignable(f"image illisible : {str(e)[:120]}") from None

    def reglages_des_plugins(self) -> dict:
        return ((self.requete("query { configuration { plugins } }").get("configuration") or {}).get("plugins")) or {}


class Relais:
    """Traduction par l'IA du PC, relayée par stash-plex (0.15.0 ou plus). Adresse et jeton : réglages de PlexSync."""

    def __init__(self, reglages_plexsync: dict):
        self.adresse = str(reglages_plexsync.get("adresse") or "").strip().rstrip("/")
        self.jeton = str(reglages_plexsync.get("jeton") or "").strip()
        if not self.adresse or not self.jeton:
            raise Refus("Adresse ou jeton de stash-plex absent : Réglages › Plugins › Plex Sync.")
        if not re.fullmatch(r"[\x21-\x7e]+", self.jeton) or not re.match(r"https?://", self.adresse):
            raise Refus("Adresse ou jeton de stash-plex mal écrit : Réglages › Plugins › Plex Sync.")

    def _appel(self, chemin: str, corps: dict | None = None, delai: float = 30) -> dict:
        try:
            return _poster(self.adresse + chemin, corps, {"X-Stash-Plex-Jeton": self.jeton}, delai)
        except Injoignable as e:
            if "404" in str(e):
                raise Refus("stash-plex est trop ancien : il faut la version 0.15.0.") from None
            raise Refus(f"stash-plex ne répond pas comme prévu ({e}).") from None

    def etat(self) -> dict:
        return self._appel("/traduire/etat")

    def deposer(self, demandes: list[dict]) -> None:
        for i in range(0, len(demandes), 100):
            self._appel("/traduire", {"demandes": demandes[i:i + 100]})

    def resultats(self, cles: list[str]) -> dict:
        res: dict = {}
        for i in range(0, len(cles), 1000):
            res.update(self._appel("/traduire/resultats", {"cles": cles[i:i + 1000]}).get("resultats") or {})
        return res
