"""
H.A.P.P.Y. -- MODÈLES TÉLÉCHARGÉS ET CONTRÔLÉS
==============================================
Les gestes, le suivi des mains et la reconnaissance de la voix ouvrent un modèle téléchargé une seule fois.
Son adresse, sa taille et son empreinte SHA-256 sont connues d'avance : le fichier est contrôlé quand il
arrive ET avant chaque usage. Un fichier abîmé, incomplet ou remplacé n'est jamais ouvert ; il est
retéléchargé, et si ce n'est toujours pas le bon, la fonction reste éteinte et HAPPY le dit.
"""
import hashlib
import os
import threading
import urllib.request

_verrous = {}                       # un par fichier : deux fonctions ne téléchargent pas le même en même temps


def conforme(chemin: str, sha256: str, taille: int) -> bool:
    """Vrai si ce fichier est exactement celui attendu."""
    try:
        if os.path.getsize(chemin) != taille:
            return False
        h = hashlib.sha256()
        with open(chemin, "rb") as f:
            for bloc in iter(lambda: f.read(1 << 20), b""):
                h.update(bloc)
        return h.hexdigest() == sha256
    except OSError:
        return False


def obtenir(chemin: str, url: str, sha256: str, taille: int, avant=None) -> str:
    """Renvoie `chemin`, présent et contrôlé. `avant()` est appelé juste avant un téléchargement (pour l'annoncer)."""
    with _verrous.setdefault(chemin, threading.Lock()):
        if conforme(chemin, sha256, taille):
            return chemin
        if avant:
            avant()
        os.makedirs(os.path.dirname(chemin), exist_ok=True)
        partiel = chemin + ".part"
        try:
            _telecharger(url, partiel, taille)
            if not conforme(partiel, sha256, taille):
                raise RuntimeError("le fichier reçu n'est pas celui attendu (incomplet ou remplacé), il n'a pas été ouvert")
            os.replace(partiel, chemin)
        finally:
            if os.path.exists(partiel):
                os.remove(partiel)
        return chemin


def _telecharger(url: str, partiel: str, taille: int):
    requete = urllib.request.Request(url, headers={"User-Agent": "HAPPY"})
    recu = 0
    with urllib.request.urlopen(requete, timeout=60) as r, open(partiel, "wb") as f:
        while recu <= taille:                   # au-delà, ce n'est pas le bon fichier : inutile d'aller au bout
            bloc = r.read(1 << 18)
            if not bloc:
                break
            f.write(bloc)
            recu += len(bloc)
