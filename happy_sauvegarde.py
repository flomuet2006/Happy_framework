"""
H.A.P.P.Y. -- sauvegarde et restauration de tes données (mémoire, profils, modes, agenda, réglages…).

  - Une sauvegarde = un .zip dans ~/.happy/sauvegardes/ ; automatique une fois par semaine (on garde les 8 dernières
    automatiques), ou à la demande (Réglages › Système › Sauvegarde).
  - Restaurer : remet les fichiers du .zip ; une sauvegarde « avant-restauration » est faite juste avant, pour pouvoir
    revenir en arrière. HAPPY doit ensuite être relancé.
  - Pour restaurer sur un autre PC : copie le .zip dans le dossier de sauvegardes (bouton « Ouvrir le dossier »).
Attention : la sauvegarde contient tes clés API et tes mots de passe d'application (config.json) : garde-la pour toi.
Exclus (inutiles ou volumineux) : voix Piper, mises à jour téléchargées, fichiers audio temporaires, journal.
"""
import datetime
import os
import re
import threading
import time
import zipfile

_core = None
_verrou = threading.Lock()
GARDER_AUTO = 8
INTERVALLE_AUTO = 7 * 86400
TAILLE_MAX_FICHIER = 25 * 1024 * 1024
_DOSSIERS_EXCLUS = {"sauvegardes", "voix", "maj", "pj_tmp", "__pycache__", "cache"}
_EXT_EXCLUES = (".wav", ".mp3", ".onnx", ".log", ".tmp", ".exe", ".lock")
_RE_NOM = re.compile(r"^jarvis-[0-9]{4}-[0-9]{2}-[0-9]{2}_[0-9]{4}(?:-[a-z]+)*\.zip$")


def _donnees() -> str:
    return _core.DOSSIER_DONNEES


def dossier() -> str:
    d = os.path.join(_donnees(), "sauvegardes")
    os.makedirs(d, exist_ok=True)
    return d


def _fichiers():
    racine = _donnees()
    for chemin, sous, noms in os.walk(racine):
        sous[:] = [d for d in sous if d.lower() not in _DOSSIERS_EXCLUS]
        for nom in noms:
            if nom.lower().endswith(_EXT_EXCLUES):
                continue
            complet = os.path.join(chemin, nom)
            try:
                if os.path.getsize(complet) > TAILLE_MAX_FICHIER:
                    continue
            except OSError:
                continue
            yield complet, os.path.relpath(complet, racine).replace("\\", "/")


def creer(etiquette: str = "") -> dict:
    """Crée une sauvegarde. étiquette : "", "auto" ou "avant-restauration"."""
    with _verrou:
        base = "jarvis-" + datetime.datetime.now().strftime("%Y-%m-%d_%H%M") + (f"-{etiquette}" if etiquette else "")
        chemin = os.path.join(dossier(), base + ".zip")
        while os.path.exists(chemin):                      # deux sauvegardes dans la même minute
            base += "-b"
            chemin = os.path.join(dossier(), base + ".zip")
        n = 0
        tmp = chemin + ".tmp"
        try:
            with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
                for complet, rel in _fichiers():
                    try:
                        z.write(complet, rel)
                        n += 1
                    except OSError:
                        continue
            os.replace(tmp, chemin)
        except Exception as e:
            try:
                os.remove(tmp)
            except OSError:
                pass
            return {"ok": False, "message": f"Sauvegarde impossible : {e}"}
    if etiquette == "auto":
        _purger_auto()
    return {"ok": True, "nom": os.path.basename(chemin), "fichiers": n, "message": f"Sauvegarde créée ({n} fichiers)."}


def lister() -> list:
    res = []
    for nom in sorted(os.listdir(dossier()), reverse=True):
        if not _RE_NOM.match(nom):
            continue
        p = os.path.join(dossier(), nom)
        try:
            res.append({"nom": nom, "taille": os.path.getsize(p), "date": os.path.getmtime(p),
                        "type": "auto" if "-auto" in nom else "avant" if "-avant" in nom else "manuelle"})
        except OSError:
            pass
    return res


def _purger_auto():
    autos = [s for s in lister() if s["type"] == "auto"]
    for s in autos[GARDER_AUTO:]:
        try:
            os.remove(os.path.join(dossier(), s["nom"]))
        except OSError:
            pass


def supprimer(nom: str) -> dict:
    if not _RE_NOM.match(nom or ""):
        return {"ok": False, "message": "Nom de sauvegarde invalide."}
    try:
        os.remove(os.path.join(dossier(), nom))
        return {"ok": True, "message": "Sauvegarde supprimée."}
    except OSError:
        return {"ok": False, "message": "Sauvegarde introuvable."}


def restaurer(nom: str) -> dict:
    if not _RE_NOM.match(nom or ""):
        return {"ok": False, "message": "Nom de sauvegarde invalide."}
    chemin = os.path.join(dossier(), nom)
    if not os.path.isfile(chemin):
        return {"ok": False, "message": "Sauvegarde introuvable."}
    racine = os.path.realpath(_donnees())
    try:
        with zipfile.ZipFile(chemin) as z:
            membres = []
            for info in z.infolist():
                if info.is_dir():
                    continue
                cible = os.path.realpath(os.path.join(racine, info.filename))
                if not cible.startswith(racine + os.sep) or info.filename.startswith(("/", "\\")) or ".." in info.filename.split("/"):
                    return {"ok": False, "message": "Sauvegarde refusée : chemin suspect dans l'archive."}
                partie = info.filename.split("/")[0].lower()
                if partie in _DOSSIERS_EXCLUS or info.file_size > TAILLE_MAX_FICHIER or info.filename.lower().endswith(_EXT_EXCLUES):
                    continue
                membres.append((info, cible))
            if not membres:
                return {"ok": False, "message": "Cette sauvegarde est vide."}
            sec = creer("avant-restauration")
            if not sec.get("ok"):
                return {"ok": False, "message": "Restauration annulée : impossible de faire la sauvegarde de sécurité."}
            for info, cible in membres:
                os.makedirs(os.path.dirname(cible), exist_ok=True)
                with z.open(info) as src, open(cible + ".tmp", "wb") as dst:
                    dst.write(src.read())
                os.replace(cible + ".tmp", cible)
    except zipfile.BadZipFile:
        return {"ok": False, "message": "Fichier de sauvegarde corrompu."}
    except Exception as e:
        return {"ok": False, "message": f"Restauration impossible : {e}"}
    return {"ok": True, "relancer": True, "fichiers": len(membres),
            "message": f"{len(membres)} fichiers restaurés. Ferme puis relance HAPPY pour tout recharger "
                       f"(sauvegarde de sécurité : {sec['nom']})."}


def verifier_auto():
    """Appelé au démarrage : une sauvegarde automatique si la dernière date de plus d'une semaine."""
    try:
        if not _core.CONFIG.get("sauvegarde_auto", True):
            return
        autos = [s for s in lister() if s["type"] == "auto"]
        if autos and time.time() - autos[0]["date"] < INTERVALLE_AUTO:
            return
        r = creer("auto")
        _core.logger.info("Sauvegarde automatique : %s", r.get("message"))
    except Exception:
        _core.logger.exception("Sauvegarde automatique en échec")


def etat() -> dict:
    return {"dispo": True, "sauvegardes": lister(), "auto": bool(_core.CONFIG.get("sauvegarde_auto", True)),
            "dossier": dossier()}


def enregistrer(core):
    global _core
    _core = core
