"""Fichiers de Générique, hors du dossier du plugin : une mise à jour par la source de plugins ne les efface pas."""

from __future__ import annotations

import contextlib
import json
import os
import re
import time
import unicodedata

from .stash import Refus

try:
    import fcntl
except ImportError:                       # Windows : pas de verrou, un seul utilisateur
    fcntl = None


def normaliser(texte: str | None) -> str:
    """Comparable : sans accents, casse, ponctuation ni espaces multiples."""
    sans = unicodedata.normalize("NFKD", texte or "").encode("ascii", "ignore").decode().lower()
    return " ".join(re.sub(r"[^a-z0-9+]+", " ", sans.replace("&", " and ")).split())


def maintenant() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S")


class Donnees:
    def __init__(self, connexion: dict):
        base = connexion.get("Dir") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        self.dossier = os.path.join(base, "plugin_data", "generique")
        os.makedirs(self.dossier, exist_ok=True)

    def lire(self, nom: str, defaut):
        """`defaut` seulement si le fichier n'existe pas : un fichier illisible n'est jamais pris pour un fichier vide
        (il serait réécrit vide). La copie d'avant sert alors de secours."""
        chemin = os.path.join(self.dossier, nom + ".json")
        for c in (chemin, chemin + ".bak"):
            try:
                with open(c, encoding="utf-8") as f:
                    return json.load(f)
            except FileNotFoundError:
                if c == chemin and not os.path.exists(chemin + ".bak"):
                    return defaut
            except (OSError, ValueError):
                continue
        raise Refus(f"Le fichier {nom}.json de Générique est illisible : rien n'a été modifié.")

    def ecrire(self, nom: str, valeur) -> None:
        chemin = os.path.join(self.dossier, nom + ".json")
        temporaire = f"{chemin}.{os.getpid()}.tmp"
        with open(temporaire, "w", encoding="utf-8") as f:
            json.dump(valeur, f, ensure_ascii=False)
            f.flush()
            os.fsync(f.fileno())
        if os.path.exists(chemin):
            os.replace(chemin, chemin + ".bak")
        os.replace(temporaire, chemin)

    @contextlib.contextmanager
    def verrou(self):
        """Une opération de la page à la fois pour lire, modifier et réécrire un fichier."""
        with open(os.path.join(self.dossier, "verrou"), "w") as f:
            if fcntl:
                fcntl.flock(f, fcntl.LOCK_EX)
            yield
