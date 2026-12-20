"""
H.A.P.P.Y. -- CONTRÔLE PAR GESTES (webcam)
============================================
Des gestes de la main devant la webcam, reconnus SUR LE PC (MediaPipe, modèle de Google de 8 Mo) :

    ✋ paume ouverte (tenue ~1 s)   -> pause / lecture de la musique ou de la vidéo
    👊 poing fermé                   -> HAPPY se tait
    ✌ signe V                       -> HAPPY t'écoute (comme le bouton Parler)
    👍 pouce levé / 👎 pouce baissé   -> volume plus fort / moins fort
    ☝ index levé                    -> affiche la fenêtre de HAPPY
    🤟 pouce, index et auriculaire   -> mode de vie suivant (Perso, Travail, Concentration, Silence, Nuit)
    main qui balaie vers la droite / la gauche -> morceau suivant / précédent

Désactivé par défaut (Réglages › Système, ou « active le contrôle par gestes »). Les images de la webcam
ne sont ni enregistrées ni envoyées : elles sont analysées puis oubliées, environ 8 fois par seconde,
en petite résolution (peu de processeur). Il faut les bibliothèques mediapipe et opencv-python
(installées par build_exe.bat) ; le modèle se télécharge au premier usage.
"""
import os
import re
import threading
import time
import unicodedata
import urllib.request

_core = None
_etat = {"thread": None, "arret": None, "message": "", "dernier_geste": "", "actions": 0}
MODELE_URL = ("https://storage.googleapis.com/mediapipe-models/gesture_recognizer/gesture_recognizer/"
              "float16/latest/gesture_recognizer.task")
IMAGES_PAR_SECONDE = 8

ACTIONS = {   # geste MediaPipe -> (action, libellé affiché)
    "Open_Palm": ("pause", "✋ Pause / lecture"),
    "Closed_Fist": ("silence", "👊 Silence"),
    "Victory": ("ecouter", "✌ Je t'écoute"),
    "Thumb_Up": ("volume+", "👍 Volume +"),
    "Thumb_Down": ("volume-", "👎 Volume −"),
    "Pointing_Up": ("montrer", "☝ HAPPY"),
    "ILoveYou": ("mode", "🤟 Mode suivant"),
}


class Interprete:
    """Transforme un flux de gestes reconnus (image par image) en actions, sans faux déclenchements :
    un geste doit être tenu `tenue` secondes ; après une action, pause de `repos` secondes, et le même
    geste ne se redéclenche qu'après avoir baissé la main ou changé de geste. Un balayage = la main
    traverse plus de 30 % de l'image en moins d'une demi-seconde."""

    def __init__(self, tenue: float = 0.7, repos: float = 1.5, seuil: float = 0.6):
        self.tenue, self.repos, self.seuil = tenue, repos, seuil
        self.courant, self.depuis, self.bloque = "", 0.0, ""
        self.derniere_action = -1e9
        self.positions = []                       # [(t, x du poignet)]

    def ajouter(self, geste: str, score: float, x, t: float):
        """Renvoie une action (« pause », « suivant »…) ou None."""
        if x is not None:
            self.positions = [(tt, xx) for tt, xx in self.positions if t - tt <= 0.5] + [(t, x)]
        else:
            self.positions = []
        repos = t - self.derniere_action < self.repos          # juste après une action : on suit, sans agir
        # balayage (n'importe quelle main ouverte qui traverse vite l'image)
        if len(self.positions) >= 4:
            xs = [xx for _, xx in self.positions]
            dx = xs[-1] - xs[0]
            pas = [b - a for a, b in zip(xs, xs[1:])]
            continu = all(p <= 0.02 for p in pas) or all(p >= -0.02 for p in pas)      # un seul sens
            if abs(dx) >= 0.30 and continu and not repos:
                self.positions, self.derniere_action, self.courant, self.bloque = [], t, "", ""
                return "suivant" if dx < 0 else "precedent"     # image non miroir : ta droite = vers la gauche de l'image
        if not geste or geste == "None" or score < self.seuil or geste not in ACTIONS:
            self.courant, self.bloque = "", ""                 # main baissée : le geste bloqué est libéré
            return None
        if geste != self.courant:
            self.courant, self.depuis = geste, t
            return None
        if geste != self.bloque and t - self.depuis >= self.tenue and not repos:
            self.derniere_action, self.bloque = t, geste
            return ACTIONS[geste][0]
        return None


def executer(action: str) -> str:
    """Lance l'action ; renvoie le libellé affiché."""
    o = _core.OUTILS_DISPONIBLES
    libelles = {a: l for a, l in ACTIONS.values()}
    libelles.update(suivant="👉 Morceau suivant", precedent="👈 Morceau précédent")
    try:
        if action == "pause" and "controle_media" in o:
            o["controle_media"](action="lecture")
        elif action == "suivant" and "controle_media" in o:
            o["controle_media"](action="suivant")
        elif action == "precedent" and "controle_media" in o:
            o["controle_media"](action="precedent")
        elif action in ("volume+", "volume-") and "regler_volume" in o:
            o["regler_volume"](action="monter" if action == "volume+" else "baisser")
        elif action == "silence" and hasattr(_core, "arreter_parole"):
            _core.arreter_parole()
        elif action == "ecouter" and callable(getattr(_core, "demander_ecoute", None)):
            _core.demander_ecoute()
        elif action == "montrer" and callable(getattr(_core, "montrer_jarvis", None)):
            _core.montrer_jarvis()
        elif action == "mode" and getattr(_core, "_modes", None) is not None:
            m = _core._modes
            suivant = m.ORDRE[(m.ORDRE.index(m.actuel()) + 1) % len(m.ORDRE)]
            m.choisir(suivant)
            libelles["mode"] = f"🤟 Mode {m.MODES[suivant]['nom']}"
    except Exception:
        _core.logger.exception("Geste : action « %s » en échec.", action)
    _etat["actions"] += 1
    _etat["dernier_geste"] = libelles.get(action, action)
    try:
        _core.notifier(_etat["dernier_geste"], "info")
    except Exception:
        pass
    return _etat["dernier_geste"]


def _modele() -> str:
    d = os.path.join(_core.DOSSIER_DONNEES, "modeles")
    os.makedirs(d, exist_ok=True)
    chemin = os.path.join(d, "gesture_recognizer.task")
    if not os.path.isfile(chemin) or os.path.getsize(chemin) < 1_000_000:
        _etat["message"] = "Téléchargement du modèle de gestes (8 Mo)…"
        partiel = chemin + ".part"
        with urllib.request.urlopen(MODELE_URL, timeout=60) as r, open(partiel, "wb") as f:
            f.write(r.read())
        os.replace(partiel, chemin)
    return chemin


def _boucle(arret: threading.Event):
    try:
        import cv2
        import mediapipe as mp
        from mediapipe.tasks.python import BaseOptions
        from mediapipe.tasks.python import vision
    except Exception as e:
        _etat["message"] = f"Bibliothèques manquantes (mediapipe, opencv-python) : relance build_exe.bat. ({str(e)[:60]})"
        return
    try:
        options = vision.GestureRecognizerOptions(base_options=BaseOptions(model_asset_path=_modele()),
                                                  running_mode=vision.RunningMode.VIDEO, num_hands=1)
        reco = vision.GestureRecognizer.create_from_options(options)
    except Exception as e:
        _etat["message"] = f"Modèle de gestes indisponible : {str(e)[:100]}"
        return
    index = int(_core.CONFIG.get("gestes_camera", 0) or 0)
    camera = cv2.VideoCapture(index, cv2.CAP_DSHOW) if os.name == "nt" else cv2.VideoCapture(index)
    if not camera.isOpened():
        _etat["message"] = "Webcam introuvable ou déjà utilisée par une autre application."
        return
    camera.set(cv2.CAP_PROP_FRAME_WIDTH, 320)
    camera.set(cv2.CAP_PROP_FRAME_HEIGHT, 240)
    interprete = Interprete()
    _etat["message"] = "Contrôle par gestes actif."
    debut = time.monotonic()
    try:
        while not arret.is_set():
            t0 = time.monotonic()
            ok, image = camera.read()
            if not ok:
                arret.wait(0.5)
                continue
            rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
            res = reco.recognize_for_video(mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb),
                                           int((t0 - debut) * 1000))
            geste, score, x = "", 0.0, None
            if res.gestures:
                geste, score = res.gestures[0][0].category_name, float(res.gestures[0][0].score)
            if res.hand_landmarks:
                x = float(res.hand_landmarks[0][0].x)
            action = interprete.ajouter(geste, score, x, t0)
            if action:
                threading.Thread(target=executer, args=(action,), daemon=True).start()
            ips = min(IMAGES_PAR_SECONDE, 5) if _core.CONFIG.get("effets_reduits", False) else IMAGES_PAR_SECONDE   # mode Économie : moins d'images
            arret.wait(max(0.0, 1 / ips - (time.monotonic() - t0)))
    finally:
        camera.release()
        reco.close()


def activer(actif: bool) -> dict:
    _core.CONFIG["gestes_actif"] = bool(actif)
    _core.sauvegarder_config()
    if _etat["arret"] is not None:
        _etat["arret"].set()
        _etat["arret"] = None
    if actif:
        arret = threading.Event()
        _etat["arret"] = arret
        _etat["thread"] = threading.Thread(target=_boucle, args=(arret,), daemon=True, name="jarvis-gestes")
        _etat["thread"].start()
        time.sleep(0.3)
    else:
        _etat["message"] = ""
    return etat()


def etat() -> dict:
    return {"actif": bool(_core.CONFIG.get("gestes_actif", False)), "message": _etat["message"],
            "dernier": _etat["dernier_geste"], "actions": _etat["actions"]}


def regler(cle: str, valeur) -> dict:
    if cle == "actif":
        return activer(bool(valeur))
    if cle == "camera":
        _core.CONFIG["gestes_camera"] = max(0, min(9, int(valeur or 0)))
        _core.sauvegarder_config()
        if _core.CONFIG.get("gestes_actif"):
            return activer(True)
    return etat()


_RE = re.compile(r"\b(active|allume|lance|desactive|coupe|eteins|arrete)(?: le)? (?:controle|pilotage) (?:par|avec les) gestes?\b")


def traiter_reflexe(t: str, original: str = ""):
    n = unicodedata.normalize("NFD", str(original or t).lower())
    n = "".join(c for c in n if unicodedata.category(c) != "Mn")
    m = _RE.search(n)
    if not m:
        return None
    oui = m.group(1) in ("active", "allume", "lance")
    activer(oui)
    return ("Contrôle par gestes activé : paume ouverte pour la pause, signe V pour me parler, pouces pour le volume, "
            "et 🤟 pour changer de mode."
            if oui else "Contrôle par gestes désactivé.")


def enregistrer(core):
    import sys
    global _core
    _core = core
    core.CONFIG.setdefault("gestes_actif", False)
    if isinstance(getattr(core, "MODULES", None), list):
        core.MODULES.append(sys.modules[__name__])
    if core.CONFIG.get("gestes_actif") and not os.environ.get("JARVIS_TEST"):
        activer(True)
