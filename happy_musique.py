"""
H.A.P.P.Y. 10.2 -- LA MUSIQUE DE LA PRÉSENTATION
================================================
« Happy, présente-toi » se joue sur « Back in Black » d'AC/DC. Le morceau est protégé : HAPPY ne le contient pas et ne le
télécharge pas. Il prend, dans l'ordre :
    1. ton appli Spotify, sur ce PC : pilotée par ton compte Premium s'il est connecté (Réglages › Spotify), sinon simplement
       ouverte sur le morceau, sans rien configurer (Windows) (happy_spotify) ;
    2. ton fichier (« Back in Black.mp3 »), choisi dans Réglages › Audio ou posé dans Musique, Téléchargements ou le Bureau ;
    3. un rock original, composé par une IA pour HAPPY (web/sons/atelier_rock.ogg).
La page de la présentation joue 2 et 3 (web/holo-presentation.js). Dans tous les cas, la musique baisse quand HAPPY parle.
"""
import mimetypes
import os
import re
import threading
import time
import unicodedata

_core = None
TITRE = "Back in Black"
PISTE = "spotify:track:08mG3Y1vljYA6bvDt4Wqkj"            # open.spotify.com/track/08mG3Y1vljYA6bvDt4Wqkj
CHOIX = ("auto", "originale", "aucune")
FORMATS = {".mp3": "audio/mpeg", ".m4a": "audio/mp4", ".aac": "audio/aac", ".wav": "audio/wav", ".ogg": "audio/ogg", ".opus": "audio/ogg", ".flac": "audio/flac"}
TAILLE_MAX = 120 * 1024 * 1024
ORIGINALE = "/sons/atelier_rock.ogg"
_etat = {"fichier": "", "spotify": None, "souci": ""}


def _norm(t: str) -> str:
    t = unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", " ", t).strip()


def _dossiers() -> list:
    chez = os.path.expanduser("~")
    r = [os.path.join(_core.DOSSIER_DONNEES, "musique")]
    for base in (chez, os.environ.get("OneDrive") or os.path.join(chez, "OneDrive")):
        r += [os.path.join(base, d) for d in ("Music", "Musique", "Downloads", "Téléchargements", "Desktop", "Bureau")]
    return [d for d in dict.fromkeys(r) if os.path.isdir(d)]


def chercher(delai: float = 2.0) -> str:
    """Le fichier « Back in Black » de ce PC, ou "". Quatre niveaux de sous-dossiers, deux secondes au plus : la présentation n'attend pas."""
    fin, voulu, trouves = time.time() + delai, _norm(TITRE), []
    for racine in _dossiers():
        for dossier, sous, fichiers in os.walk(racine):
            if time.time() > fin:
                break
            if dossier[len(racine):].count(os.sep) >= 4:
                sous[:] = []
            for f in fichiers:
                nom, ext = os.path.splitext(f)
                if ext.lower() in FORMATS and voulu in _norm(nom):
                    chemin = os.path.join(dossier, f)
                    try:
                        if 10_000 < os.path.getsize(chemin) <= TAILLE_MAX:
                            trouves.append(chemin)
                    except OSError:
                        pass
        if trouves:
            break
    # « AC DC - Back in Black.mp3 » plutôt que « Back in Black (cover piano).mp3 »
    return min(trouves, key=lambda c: (bool(re.search(r"cover|karaoke|live|remix|piano|tribute", _norm(os.path.basename(c)))), len(os.path.basename(c))), default="")


def choix() -> str:
    c = str(_core.CONFIG.get("presentation_musique", "auto"))
    return c if c in CHOIX else "auto"


def _spotify():
    """Le module Spotify s'il est connecté à un compte qui peut lancer la lecture (Premium), sinon None."""
    try:
        import happy_spotify
        e = happy_spotify.etat()
        return happy_spotify if e["connecte"] and e["premium"] is not False else None
    except Exception:
        _core.logger.exception("Musique de la présentation : Spotify.")
        return None


def _fonds() -> list:
    """Les façons de faire jouer Spotify sur ce PC, la plus sûre d'abord."""
    import happy_spotify
    sp = _spotify()
    return ([sp.FondSonore(PISTE)] if sp is not None else []) + ([happy_spotify.FondAppli(PISTE, TITRE)] if happy_spotify.FondAppli.possible() else [])


def preparer():
    """Avant que la présentation s'ouvre : trouve la musique. Spotify a le temps de démarrer ; rien ne joue encore."""
    _etat.update(fichier="", spotify=None, souci="")
    if choix() != "auto":
        return
    for fond in _fonds():
        try:
            if fond.preparer():
                _etat.update(spotify=fond, souci="")
                return
        except Exception:
            _core.logger.exception("Musique de la présentation : Spotify.")
        _etat["souci"] = fond.souci or "Spotify n'a pas pu lancer la musique."
        _core.logger.warning("Musique de la présentation : %s", _etat["souci"])
    _etat["fichier"] = chercher()


def lancer() -> str:
    """La présentation commence : Spotify joue (réponse ""), ou voici l'adresse de ce que la page doit jouer. "" aussi si tu n'en veux pas."""
    if choix() == "aucune":
        return ""
    fond = _etat["spotify"]
    if fond is not None:
        try:
            if fond.lancer():
                return ""
        except Exception:
            _core.logger.exception("Musique de la présentation : Spotify.")
        _etat.update(spotify=None, souci=fond.souci, fichier=chercher())
    return "/api/holo/musique" if _etat["fichier"] else ORIGINALE


def souci() -> str:
    """Pourquoi Spotify n'a pas joué pendant cette présentation, si rien d'autre n'a joué « Back in Black » à sa place."""
    return "" if _etat["fichier"] or _etat["spotify"] is not None else _etat["souci"]


def par_spotify() -> bool:
    return _etat["spotify"] is not None


def parle(oui: bool):
    """Baisse Spotify pendant une phrase. (La page baisse elle-même ce qu'elle joue.)"""
    if _etat["spotify"] is not None:
        _etat["spotify"].parle(oui)


def arreter():
    fond, _etat["spotify"] = _etat["spotify"], None
    if fond is not None:
        threading.Thread(target=fond.arreter, daemon=True, name="jarvis-musique-fin").start()


def garder(nom: str, donnees: bytes) -> dict:
    """Le fichier choisi dans Réglages › Audio, copié dans ~/.happy/musique : il reste sur ce PC et remplace le précédent."""
    ext = os.path.splitext(nom)[1].lower()
    if ext not in FORMATS:
        return {"ok": False, "message": "Choisis un fichier audio (mp3, m4a, wav, ogg ou flac)."}
    if not 10_000 < len(donnees) <= TAILLE_MAX:
        return {"ok": False, "message": "Ce fichier est vide ou trop lourd."}
    d = os.path.join(_core.DOSSIER_DONNEES, "musique")
    os.makedirs(d, exist_ok=True)
    cible = os.path.join(d, TITRE + ext)
    with open(cible + ".part", "wb") as f:
        f.write(donnees)
    for autre in FORMATS:
        if autre != ext and os.path.isfile(os.path.join(d, TITRE + autre)):
            os.remove(os.path.join(d, TITRE + autre))
    os.replace(cible + ".part", cible)
    _core.CONFIG["presentation_musique"] = "auto"
    _core.sauvegarder_config()
    return {"ok": True, "message": "Musique enregistrée : elle accompagnera la présentation."}


def servir(handler):
    """GET /api/holo/musique : le fichier trouvé par preparer(), et lui seul."""
    chemin = _etat["fichier"]
    if not chemin or not os.path.isfile(chemin):
        return handler._json({"erreur": "introuvable"}, 404)
    with open(chemin, "rb") as f:
        donnees = f.read()
    return handler._repondre(200, donnees, FORMATS.get(os.path.splitext(chemin)[1].lower()) or mimetypes.guess_type(chemin)[0] or "audio/mpeg")


def etat() -> dict:
    """Pour Réglages › Audio."""
    c = choix()
    if c == "aucune":
        texte = "La présentation se fera sans musique."
    elif c == "originale":
        texte = "Un rock original, composé par une IA pour HAPPY."
    else:
        spotify = bool(_fonds())
        fichier = "" if spotify and not _etat["souci"] else chercher(1.0)
        texte = (_etat["souci"] or "Ton Spotify la jouera sur ce PC pendant la présentation." if spotify and not fichier else
                 f"Trouvée sur ton PC : {os.path.basename(fichier)}" if fichier else
                 "Installe l'appli Spotify sur ce PC, ou choisis ton fichier. En attendant, HAPPY joue un rock original.")
    return {"choix": c, "texte": texte}


def enregistrer(core):
    global _core
    _core = core
