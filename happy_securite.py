"""
H.A.P.P.Y. -- PROTOCOLE SÉCURITÉ (surveillance du PC en ton absence)
=====================================================================
« Happy, active le protocole sécurité » (ou depuis le téléphone, Telegram, Réglages) :
après 30 secondes (le temps de partir), HAPPY surveille le PC. Si quelqu'un touche le clavier
ou la souris (et, en option, si la webcam voit du mouvement) :

    1. il prend une photo avec la webcam (et une capture de l'écran) ;
    2. il te l'envoie sur Telegram, avec une notification sur le téléphone ;
    3. il verrouille la session Windows.

Pour l'arrêter : depuis le téléphone ou Telegram (« désactive le protocole sécurité »), le bouton de
Réglages, ou en déverrouillant Windows avec TON mot de passe (HAPPY en déduit que c'est toi).
JAMAIS à la voix : quelqu'un devant le PC pourrait le dire. C'est un contrôle du programme.

Tout reste sur ton PC et sur ton Telegram. Filme seulement chez toi, et préviens les personnes qui
vivent avec toi : on ne filme pas quelqu'un à son insu.
"""
import datetime
import os
import re
import threading
import time
import unicodedata

import happy_camera

_core = None
DELAI_DEPART_S = 30            # le temps de partir après avoir armé
REPOS_ALERTE_S = 120           # pas plus d'une alerte toutes les 2 minutes
_etat = {"arme": False, "depuis": 0.0, "alertes": 0, "derniere": 0.0, "message": "", "verrouille_par_jarvis": False,
         "arret": None, "reference_entree": 0}


def _norm(t: str) -> str:
    t = unicodedata.normalize("NFD", str(t or "").lower())
    return "".join(c for c in t if unicodedata.category(c) != "Mn")


# ------------------------------------------------------------ Windows (ctypes) : activité, verrouillage
def derniere_entree_ms() -> int:
    """Instant (ms depuis le démarrage de Windows) de la dernière touche ou du dernier mouvement de souris."""
    if os.name != "nt":
        import happy_os                          # macOS / Linux : compteur qui change à chaque geste
        return happy_os.compteur_entrees()
    import ctypes

    class LASTINPUTINFO(ctypes.Structure):
        _fields_ = [("cbSize", ctypes.c_uint), ("dwTime", ctypes.c_uint)]
    info = LASTINPUTINFO()
    info.cbSize = ctypes.sizeof(info)
    ctypes.windll.user32.GetLastInputInfo(ctypes.byref(info))
    return int(info.dwTime)


def session_verrouillee() -> bool:
    """Vrai si l'écran de verrouillage de Windows est affiché (on n'a pas accès au bureau)."""
    if os.name != "nt":
        import happy_os
        return happy_os.session_verrouillee()
    import ctypes
    h = ctypes.windll.user32.OpenInputDesktop(0, False, 0x0100)       # DESKTOP_SWITCHDESKTOP
    if not h:
        return True
    ok = ctypes.windll.user32.SwitchDesktop(h)
    ctypes.windll.user32.CloseDesktop(h)
    return not ok


def _verrouiller():
    import happy_os
    happy_os.verrouiller()


# ------------------------------------------------------------ preuves : webcam + écran
def _dossier() -> str:
    d = os.path.join(_core.DOSSIER_DONNEES, "securite")
    os.makedirs(d, exist_ok=True)
    return d


def _voyant(actif: bool):
    """Le voyant « Caméra active » de la page suit aussi la protection du PC ; elle ne se coupe qu'en la désarmant."""
    gestes = getattr(_core, "_gestes", None)
    if gestes is not None:
        gestes.signaler_camera("securite", actif)


def photo_webcam() -> str:
    """Chemin d'une photo prise par la webcam, ou "" ."""
    try:
        import cv2
    except ImportError:
        return ""
    index = int(_core.CONFIG.get("gestes_camera", 0) or 0)
    cam = happy_camera.capture(cv2, index, cv2.CAP_DSHOW if os.name == "nt" else None)
    _voyant(True)
    try:
        if not cam.isOpened():
            return ""
        image = None
        for _ in range(8):                         # les premières images sont souvent sombres (réglage auto)
            ok, image = cam.read()
        if image is None:
            return ""
        chemin = os.path.join(_dossier(), f"intrusion-{datetime.datetime.now():%Y%m%d-%H%M%S}.jpg")
        cv2.imwrite(chemin, image)
        return chemin
    finally:
        cam.release()
        _voyant(False)


def capture_ecran() -> str:
    try:
        from PIL import ImageGrab
        im = ImageGrab.grab()
        im.thumbnail((1600, 1600))
        chemin = os.path.join(_dossier(), f"ecran-{datetime.datetime.now():%Y%m%d-%H%M%S}.jpg")
        im.convert("RGB").save(chemin, "JPEG", quality=70)
        return chemin
    except Exception:
        return ""


def _nettoyer_preuves():
    """Garde les 30 dernières photos."""
    try:
        d = _dossier()
        fichiers = sorted((os.path.join(d, f) for f in os.listdir(d)), key=os.path.getmtime)
        for f in fichiers[:-30]:
            os.remove(f)
    except OSError as e:
        _core.logger.warning("Les vieilles photos du protocole sécurité n'ont pas été effacées : %s", e)


# ------------------------------------------------------------ détection
class DetecteurMouvement:
    """Mouvement à la webcam : différence entre deux images floutées en niveaux de gris."""

    def __init__(self, seuil: float = 0.02):
        self.seuil, self.precedente = seuil, None

    def ajouter(self, gris) -> bool:
        import numpy as np
        if self.precedente is None:
            self.precedente = gris
            return False
        diff = np.abs(gris.astype(np.int16) - self.precedente.astype(np.int16))
        self.precedente = gris
        return float((diff > 25).mean()) > self.seuil


def intrusion(raison: str):
    """Quelqu'un est là : preuves, alerte, verrouillage. Appelée par la surveillance."""
    if time.time() - _etat["derniere"] < REPOS_ALERTE_S:
        return
    _etat["derniere"] = time.time()
    _etat["alertes"] += 1
    if _core.CONFIG.get("securite_verrouiller", True):
        _verrouiller()
        _etat["verrouille_par_jarvis"] = True
    photo = photo_webcam() if _core.CONFIG.get("securite_photo", True) else ""
    ecran = capture_ecran()
    heure = datetime.datetime.now().strftime("%H:%M")
    texte = f"🚨 Protocole sécurité : {raison} sur ton PC à {heure}." + (" PC verrouillé." if _etat["verrouille_par_jarvis"] else "")
    _core.logger.warning(texte)
    envoyes = 0
    tg = getattr(_core, "_telegram", None)
    if tg is not None and hasattr(tg, "envoyer_photo"):
        for chemin, legende in ((photo, texte), (ecran, "Écran au moment de l'alerte")):
            if chemin:
                envoyes += tg.envoyer_photo(chemin, legende)
    if hasattr(_core, "pousser_alerte"):
        _core.pousser_alerte(texte + ("" if envoyes else " (photo gardée sur le PC)"))
    _etat["message"] = texte
    _nettoyer_preuves()


def _surveiller(arret: threading.Event):
    debut = time.time()
    while not arret.is_set() and time.time() - debut < DELAI_DEPART_S:
        arret.wait(1)
    if arret.is_set():
        return
    _etat["reference_entree"] = derniere_entree_ms()
    _etat["message"] = "Protocole actif : je surveille le PC."
    cam, mouvement = None, None
    if _core.CONFIG.get("securite_webcam", False):
        try:
            import cv2
            index = int(_core.CONFIG.get("gestes_camera", 0) or 0)
            cam = happy_camera.capture(cv2, index, cv2.CAP_DSHOW if os.name == "nt" else None)
            _voyant(True)
            mouvement = DetecteurMouvement()
        except Exception:
            cam = None
    try:
        while not arret.is_set():
            if _etat["verrouille_par_jarvis"]:
                # HAPPY a verrouillé : si la session est de nouveau ouverte, quelqu'un a tapé TON mot de passe
                if not session_verrouillee():
                    desarmer("session déverrouillée avec ton mot de passe")
                    return
            else:
                entree = derniere_entree_ms()
                if entree and entree != _etat["reference_entree"]:
                    _etat["reference_entree"] = entree
                    threading.Thread(target=intrusion, args=("quelqu'un utilise le clavier ou la souris",), daemon=True).start()
                if cam is not None:
                    import cv2
                    ok, image = cam.read()
                    if ok:
                        gris = cv2.GaussianBlur(cv2.cvtColor(cv2.resize(image, (160, 120)), cv2.COLOR_BGR2GRAY), (9, 9), 0)
                        if mouvement.ajouter(gris):
                            cam.release()
                            cam = None
                            _voyant(False)
                            intrusion("mouvement devant la webcam")
            arret.wait(0.5)
    finally:
        if cam is not None:
            cam.release()
            _voyant(False)


def armer() -> str:
    if _etat["arme"]:
        return "Le protocole sécurité est déjà actif."
    if os.name != "nt":
        import happy_os
        if happy_os.inactivite() is None:
            return ("Le protocole sécurité a besoin de savoir quand le clavier ou la souris bougent : "
                    + ("installe « xprintidle » (sudo apt install xprintidle)." if happy_os.linux()
                       else f"ce n'est pas possible sous {happy_os.nom_systeme()}."))
    arret = threading.Event()
    _etat.update(arme=True, depuis=time.time(), alertes=0, derniere=0.0, verrouille_par_jarvis=False, arret=arret,
                 message=f"Activation dans {DELAI_DEPART_S} secondes.")
    threading.Thread(target=_surveiller, args=(arret,), daemon=True, name="jarvis-securite").start()
    tg = bool(getattr(_core, "_telegram", None) and _core.CONFIG.get("telegram_jeton"))
    return (f"Protocole sécurité activé dans {DELAI_DEPART_S} secondes. "
            + ("En cas d'intrusion, je t'envoie une photo sur Telegram et je verrouille le PC. " if tg else
               "Relie Telegram pour recevoir les photos ; en attendant, tu auras une notification. ")
            + "Pour l'arrêter : depuis ton téléphone, ou en déverrouillant ta session.")


def desarmer(raison: str = "") -> str:
    if not _etat["arme"]:
        return "Le protocole sécurité n'était pas actif."
    if _etat["arret"] is not None:
        _etat["arret"].set()
    _etat.update(arme=False, arret=None, verrouille_par_jarvis=False)
    texte = "Protocole sécurité désactivé" + (f" ({raison})" if raison else "") + \
        (f". {_etat['alertes']} alerte(s) pendant ton absence." if _etat["alertes"] else ". Rien à signaler.")
    _etat["message"] = texte
    if raison and hasattr(_core, "pousser_alerte"):
        _core.pousser_alerte(texte)
    return texte


_RE_ARMER = re.compile(r"\b(?:active|lance|enclenche|demarre|arme)(?: le)? (?:protocole (?:de )?securite|mode (?:securite|surveillance)|surveillance du pc)\b"
                       r"|\bsurveille (?:le|mon) (?:pc|ordinateur|ordi)\b")
_RE_DESARMER = re.compile(r"\b(?:desactive|arrete|coupe|stoppe|desarme)(?: le)? (?:protocole (?:de )?securite|mode (?:securite|surveillance)|surveillance du pc)\b")


def traiter_reflexe(t: str, original: str = ""):
    n = _norm(original or t)
    if _RE_ARMER.search(n):
        return armer()
    if _RE_DESARMER.search(n):
        # À la voix, devant le PC : refusé (ce pourrait être l'intrus)
        return ("Par sécurité, je ne désactive pas le protocole à la voix. Fais-le depuis ton téléphone, "
                "Telegram, ou déverrouille ta session avec ton mot de passe.") if _etat["arme"] else "Le protocole sécurité n'est pas actif."
    return None


def etat() -> dict:
    return {"arme": _etat["arme"], "depuis": _etat["depuis"], "alertes": _etat["alertes"], "message": _etat["message"],
            "verrouiller": bool(_core.CONFIG.get("securite_verrouiller", True)),
            "photo": bool(_core.CONFIG.get("securite_photo", True)), "webcam": bool(_core.CONFIG.get("securite_webcam", False))}


def regler(cle: str, valeur) -> dict:
    if cle == "arme":
        armer() if valeur else desarmer("depuis l'écran du PC")
    elif cle in ("verrouiller", "photo", "webcam"):
        _core.CONFIG["securite_" + cle] = bool(valeur)
        _core.sauvegarder_config()
    return etat()


def _outil(action: str = "etat", **_) -> str:
    if action == "activer":
        return armer()
    if action == "desactiver":
        # Seulement depuis le téléphone ou Telegram (appareil appairé = toi). Devant le PC, ce pourrait être l'intrus.
        lecteur = getattr(_core, "_local_lecteur", None)
        if not getattr(lecteur, "distant", False):
            return ("Refusé : le protocole sécurité ne se désactive pas depuis le PC à la voix. "
                    "Utilise ton téléphone, Telegram, ou déverrouille ta session avec ton mot de passe.")
        return desarmer("depuis ton téléphone")
    return (f"Protocole sécurité {'ACTIF' if _etat['arme'] else 'inactif'}. " + _etat["message"]).strip()


def enregistrer(core):
    import sys
    global _core
    _core = core
    for cle, defaut in (("securite_verrouiller", True), ("securite_photo", True), ("securite_webcam", False)):
        core.CONFIG.setdefault(cle, defaut)
    if isinstance(getattr(core, "MODULES", None), list):
        core.MODULES.append(sys.modules[__name__])
    # Outils pour le TÉLÉPHONE et Telegram (là où c'est vraiment toi) : armer, désarmer, état.
    outils = {
        "proteger_pc": (_outil,
                        "Protocole sécurité du PC (surveillance en ton absence) : activer, desactiver ou etat.",
                        {"action": {"type": "string", "enum": ["activer", "desactiver", "etat"]}}),
    }
    for nom, (fonction, description, props) in outils.items():
        core.OUTILS_DISPONIBLES[nom] = fonction
        if nom not in {t["function"]["name"] for t in core.TOOLS}:
            core.TOOLS.append({"type": "function", "function": {"name": nom, "description": description,
                               "parameters": {"type": "object", "properties": props, "required": ["action"]}}})
    if isinstance(getattr(core, "GROUPES_OUTILS_MODULES", None), list):
        core.GROUPES_OUTILS_MODULES.append((r"protocole|s[ée]curit[ée]|surveill|intrus", {"proteger_pc"}))
