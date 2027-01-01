"""
H.A.P.P.Y. -- CONTRÔLE PAR GESTES (webcam)
============================================
Des gestes de la main devant la webcam, reconnus SUR LE PC (MediaPipe, modèle de Google de 8 Mo).

    Les cinq essentiels, activés d'office            En plus, à activer un par un
    ✋ paume ouverte   -> pause / lecture              ☝ index levé        -> affiche la fenêtre de HAPPY
    👊 poing fermé     -> HAPPY se tait                🤟 pouce, index et auriculaire -> mode de vie suivant
    ✌ signe V         -> HAPPY t'écoute               👋 main qui balaie  -> morceau suivant / précédent
    👍 / 👎 pouce      -> volume (continue tant que tu le tiens)

Un geste compte s'il est fait DANS LA ZONE (réglable en montrant sa main), main immobile, pendant une demi-seconde.
Désactivé par défaut (Réglages › Système, ou « active le contrôle par gestes »). Les images ne sont ni enregistrées ni
envoyées, même à la page de réglages : elle ne reçoit que 21 points et dessine la main. Sans main devant la webcam,
5 images par seconde suffisent ; dès qu'une main arrive, 15. Il faut les bibliothèques mediapipe et opencv-python
(installées par build_exe.bat) ; le modèle se télécharge au premier usage.
"""
import os
import re
import threading
import time
import unicodedata

import happy_camera
import happy_telecharge

_core = None
_etat = {"thread": None, "arret": None, "message": "", "dernier_geste": "", "actions": 0}
_cameras = set()                       # qui utilise la webcam en ce moment
_guide = {}                            # réglage guidé de la zone en cours
MAINS_A_VOIR = 25                      # images de paume ouverte pour régler la zone (environ 2 s)
MODELE = ("https://storage.googleapis.com/mediapipe-models/gesture_recognizer/gesture_recognizer/float16/1/gesture_recognizer.task",
          "97952348cf6a6a4915c2ea1496b4b37ebabc50cbbf80571435643c455f2b0482", 8_373_440)    # adresse, SHA-256, taille
IMAGES_REPOS, IMAGES_MAIN = 5, 15      # par seconde : personne devant la webcam, puis une main (mode Économie : 4 et 8)

ACTIONS = {   # geste MediaPipe -> (action, libellé affiché)
    "Open_Palm": ("pause", "✋ Pause / lecture"),
    "Closed_Fist": ("silence", "👊 Silence"),
    "Victory": ("ecouter", "✌ Je t'écoute"),
    "Thumb_Up": ("volume+", "👍 Volume +"),
    "Thumb_Down": ("volume-", "👎 Volume −"),
    "Pointing_Up": ("montrer", "☝ HAPPY"),
    "ILoveYou": ("mode", "🤟 Mode suivant"),
}
GESTES = [    # ce qu'on montre dans les réglages : (clé, signe, comment, effet, essentiel)
    ("pause", "✋", "Paume ouverte", "Pause ou lecture", True),
    ("silence", "👊", "Poing fermé", "HAPPY se tait", True),
    ("ecouter", "✌", "Deux doigts en V", "HAPPY t'écoute", True),
    ("volume", "👍 👎", "Pouce levé ou baissé", "Volume, tant que tu tiens", True),
    ("montrer", "☝", "Index levé", "Affiche HAPPY", False),
    ("mode", "🤟", "Pouce, index et auriculaire", "Mode suivant", False),
    ("balayer", "👋", "Main qui balaie", "Morceau suivant ou précédent", False),
]
ZONE = {"x0": 0.08, "x1": 0.92, "y0": 0.04, "y1": 0.96, "min": 0.10, "max": 0.70}     # fraction de l'image ; min/max = taille de la main


def _cle(action: str) -> str:
    return "volume" if action.startswith("volume") else action


def choisis() -> set:
    """Les gestes activés : les essentiels, sauf changement dans les réglages."""
    choix = _core.CONFIG.get("gestes_choix") or {}
    return {g[0] for g in GESTES if choix.get(g[0], g[4])}


def zone() -> dict:
    z = _core.CONFIG.get("gestes_zone")
    return {**ZONE, **z} if isinstance(z, dict) else dict(ZONE)


def mesurer_main(points, rapport: float = 4 / 3) -> tuple:
    """(centre x, centre y, taille) de la main : du poignet à la base du majeur, en fraction de la hauteur de l'image."""
    p, m = points[0], points[9]
    return (p[0] + m[0]) / 2, (p[1] + m[1]) / 2, (((p[0] - m[0]) * rapport) ** 2 + (p[1] - m[1]) ** 2) ** 0.5


def place(main: tuple, z: dict) -> str:
    """« » si la main est dans la zone, sinon ce qu'il faut faire."""
    x, y, taille = main
    if taille < z["min"]:
        return "loin"
    if taille > z["max"]:
        return "pres"
    return "" if z["x0"] <= x <= z["x1"] and z["y0"] <= y <= z["y1"] else "dehors"


def zone_depuis(mains: list) -> dict:
    """Réglage guidé : une zone confortable autour de l'endroit où tu as montré ta main."""
    x, y, taille = (sorted(m[k] for m in mains)[len(mains) // 2] for k in range(3))
    large, haut = max(0.20, min(0.42, 2.0 * taille)), max(0.25, min(0.46, 2.4 * taille))
    return {"x0": round(max(0.0, x - large), 3), "x1": round(min(1.0, x + large), 3), "y0": round(max(0.0, y - haut), 3),
            "y1": round(min(1.0, y + haut), 3), "min": round(max(0.05, 0.6 * taille), 3), "max": round(min(0.95, 1.8 * taille), 3)}


class Interprete:
    """Transforme un flux de gestes reconnus (image par image) en actions, sans faux déclenchements :
    un geste doit être tenu `tenue` secondes, main immobile ; une image ratée ne remet pas le compteur à zéro. Après une
    action, pause de `repos` secondes, et le même geste ne revient qu'après avoir baissé la main ou changé de geste
    (sauf le volume, qui continue). Un balayage = la main traverse plus de 30 % de l'image en moins d'une demi-seconde."""
    TOLERANCE = 0.2                # secondes sans voir le geste avant de l'oublier
    VITESSE = 0.6                  # largeurs d'image par seconde : au-delà, la main bouge
    REPETER = 0.5                  # secondes entre deux crans de volume

    def __init__(self, tenue: float = 0.5, repos: float = 1.0, seuil: float = 0.6, permis: set = None):
        self.tenue, self.repos, self.seuil, self.permis = tenue, repos, seuil, permis
        self.courant, self.depuis, self.vu, self.bloque = "", 0.0, 0.0, ""
        self.derniere_action = -1e9
        self.positions = []                       # [(t, x du poignet)]
        self.progres = 0.0                        # 0 à 1 : l'anneau qui se remplit à l'écran

    def _permis(self, cle: str) -> bool:
        return self.permis is None or cle in self.permis

    def ajouter(self, geste: str, score: float, x, t: float):
        """Renvoie une action (« pause », « suivant »…) ou None."""
        if x is not None:
            self.positions = [(tt, xx) for tt, xx in self.positions if t - tt <= 0.5] + [(t, x)]
        else:
            self.positions = []
        repos = t - self.derniere_action < self.repos          # juste après une action : on suit, sans agir
        # balayage (n'importe quelle main ouverte qui traverse vite l'image)
        if len(self.positions) >= 4 and self._permis("balayer"):
            xs = [xx for _, xx in self.positions]
            dx = xs[-1] - xs[0]
            pas = [b - a for a, b in zip(xs, xs[1:])]
            continu = all(p <= 0.02 for p in pas) or all(p >= -0.02 for p in pas)      # un seul sens
            if abs(dx) >= 0.30 and continu and not repos:
                self.positions, self.derniere_action, self.courant, self.bloque, self.progres = [], t, "", "", 0.0
                return "suivant" if dx < 0 else "precedent"     # image non miroir : ta droite = vers la gauche de l'image
        if not geste or score < self.seuil or geste not in ACTIONS or not self._permis(_cle(ACTIONS[geste][0])):
            if t - self.vu > self.TOLERANCE:
                self.courant, self.bloque, self.progres = "", "", 0.0                 # main baissée : le geste bloqué est libéré
            return None
        self.vu = t
        if geste != self.courant:
            self.courant, self.depuis, self.progres = geste, t, 0.0
            return None
        recents = [(tt, xx) for tt, xx in self.positions if t - tt <= 0.25]
        if len(recents) >= 2 and abs(recents[-1][1] - recents[0][1]) > self.VITESSE * (recents[-1][0] - recents[0][0]):
            self.depuis, self.progres = t, 0.0                 # la main passe : ce n'est pas une demande
            return None
        action = ACTIONS[geste][0]
        if geste == self.bloque:
            self.progres = 0.0
            if _cle(action) == "volume" and t - self.derniere_action >= self.REPETER:
                self.derniere_action = t
                return action
            return None
        self.progres = min(1.0, (t - self.depuis) / self.tenue)
        if self.progres >= 1.0 and not repos:
            self.derniere_action, self.bloque, self.progres = t, geste, 0.0
            return action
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
        _core.evenement_interface("geste_fait", libelle=_etat["dernier_geste"])    # le noyau, le HUD et l'hologramme réagissent
    except Exception:
        pass
    return _etat["dernier_geste"]


def _modele() -> str:
    return happy_telecharge.obtenir(os.path.join(_core.DOSSIER_DONNEES, "modeles", "gesture_recognizer.task"), *MODELE,
                                 avant=lambda: _etat.update(message="Téléchargement du modèle de gestes (8 Mo)…"))


def signaler_camera(qui: str, active: bool):
    """Le voyant « caméra active » de l'interface : allumé dès que HAPPY ouvre la webcam, éteint quand il la rend."""
    if active:
        _cameras.add(qui)
    else:
        _cameras.discard(qui)
    try:
        _core.evenement_interface("camera", qui=sorted(_cameras))
    except Exception:
        pass


def _montrer(interprete, points, ou: str, geste: str, dernier: dict):
    """Retour visuel : l'anneau du geste tenu, partout ; la main dessinée (21 points), seulement dans les réglages."""
    apercu = time.time() < _etat.get("apercu", 0.0)
    signe = ACTIONS[interprete.courant][1] if interprete.courant and interprete.progres else ""
    vu = (signe, round(interprete.progres, 2))
    if not apercu and vu == dernier.get("vu"):
        return
    dernier["vu"] = vu
    donnees = {"signe": signe, "progres": vu[1]}
    if apercu:
        donnees.update(apercu=True, points=[[round(x, 3), round(y, 3)] for x, y in points], place=ou if points else "aucune", zone=zone(),
                       vu=ACTIONS[geste][1] if geste in ACTIONS else "", guide=_etat_guide())
    try:
        _core.evenement_interface("geste", **donnees)
    except Exception:
        pass


def _etat_guide() -> dict:
    return {"en_cours": bool(_guide), "vues": min(100, round(100 * len(_guide.get("mains", [])) / MAINS_A_VOIR))}


def _guider(geste: str, main):
    """Réglage guidé : la paume ouverte, tenue là où tu commanderas HAPPY, donne la zone."""
    if main is not None and geste == "Open_Palm":
        _guide["mains"].append(main)
    if len(_guide["mains"]) >= MAINS_A_VOIR:
        _core.CONFIG["gestes_zone"] = zone_depuis(_guide["mains"])
        _core.sauvegarder_config()
        _guide.clear()
        _etat["message"] = "Zone réglée autour de ta main."
    elif time.time() > _guide["fin"]:
        _guide.clear()
        _etat["message"] = "Je n'ai pas assez vu ta main, rien n'a changé. Ajoute de la lumière ou rapproche-toi."


def _boucle(arret: threading.Event):
    try:
        import cv2
        import mediapipe as mp
        from mediapipe.tasks.python import BaseOptions
        from mediapipe.tasks.python import vision
        from happy_hologramme import LecteurWebcam, Lumiere
    except Exception as e:
        _etat["message"] = f"Bibliothèques manquantes (mediapipe, opencv-python) : relance build_exe.bat. ({str(e)[:60]})"
        return
    try:
        options = vision.GestureRecognizerOptions(base_options=BaseOptions(model_asset_path=_modele()),
                                                  running_mode=vision.RunningMode.VIDEO, num_hands=1)
        reco = vision.GestureRecognizer.create_from_options(options)
    except Exception as e:
        _etat["message"] = f"Modèle de gestes indisponible : {str(e)[:140]}"
        return
    if arret.is_set():
        reco.close()
        return
    refus = happy_camera.verifier("gestes", lambda: _core.CONFIG.get("gestes_actif") and activer(True))
    if refus:
        reco.close()
        _etat["message"] = refus
        return
    index = int(_core.CONFIG.get("gestes_camera", 0) or 0)
    camera = happy_camera.ouvrir(cv2, index)
    if not camera.isOpened():
        camera.release()
        reco.close()
        _etat["message"] = happy_camera.raison("Webcam introuvable ou déjà utilisée par une autre application.", "gestes")
        return
    camera.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
    camera.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
    signaler_camera("gestes", True)
    lecteur = LecteurWebcam(camera)                            # toujours l'image la plus récente : aucun retard qui s'accumule
    lumiere = Lumiere()                                        # une pièce sombre : l'image est éclaircie avant de chercher la main
    interprete, dernier, numero, derniere_main = Interprete(), {}, 0, -1e9
    _etat["message"] = "Contrôle par gestes actif."
    debut = time.monotonic()
    try:
        while not arret.is_set():
            t0 = time.monotonic()
            r = lecteur.attendre(numero)
            if r is None:
                if not lecteur.fil.is_alive():
                    _etat["message"] = "La webcam ne donne plus d'image."
                    break
                continue
            numero, image, instant = r
            _etat["vue"] = (image, time.time())                    # « regarde-moi » (happy_vision) s'en sert : la webcam n'est qu'à un seul à la fois
            rgb = cv2.cvtColor(lumiere.preparer(cv2, image), cv2.COLOR_BGR2RGB)
            res = reco.recognize_for_video(mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb), int((instant - debut) * 1000) + 1)
            geste, score, points, main, ou = "", 0.0, [], None, ""
            lumiere.retour([[(p.x, p.y) for p in m] for m in res.hand_landmarks or []])
            if res.hand_landmarks:
                points = [(float(p.x), float(p.y)) for p in res.hand_landmarks[0]]
                main, derniere_main = mesurer_main(points, image.shape[1] / image.shape[0]), t0
                ou = place(main, zone())
            if res.gestures:
                geste, score = res.gestures[0][0].category_name, float(res.gestures[0][0].score)
            interprete.permis = choisis()
            if _guide:
                _guider(geste if score >= 0.5 else "", main)
                action = None
            else:
                dedans = main is not None and not ou
                action = interprete.ajouter(geste if dedans else "", score, main[0] if dedans else None, instant)
            _montrer(interprete, points, ou, geste if score >= interprete.seuil else "", dernier)
            if action:
                threading.Thread(target=executer, args=(action,), daemon=True).start()
            eco = _core.CONFIG.get("effets_reduits", False)    # mode Économie : moins d'images
            ips = (8 if eco else IMAGES_MAIN) if t0 - derniere_main < 2 else (4 if eco else IMAGES_REPOS)
            arret.wait(max(0.0, 1 / ips - (time.monotonic() - t0)))
    except Exception as e:
        _core.logger.exception("Gestes : la reconnaissance s'est arrêtée.")
        _etat["message"] = f"Gestes arrêtés : {str(e)[:100]}"
    finally:
        lecteur.fermer()
        camera.release()
        reco.close()
        _guide.clear()
        signaler_camera("gestes", False)
        _montrer(Interprete(), [], "", "", {})


def _demarrer():
    arret = threading.Event()
    _etat["arret"] = arret
    _etat["thread"] = threading.Thread(target=_boucle, args=(arret,), daemon=True, name="jarvis-gestes")
    _etat["thread"].start()


def pause() -> bool:
    """Rend la webcam un instant (scan du visage, photo) sans toucher au réglage. True s'il faut la reprendre ensuite."""
    fil = _etat["thread"]
    if _etat["arret"] is None or fil is None or not fil.is_alive():
        return False
    _etat["arret"].set()
    _etat["arret"] = None
    fil.join(timeout=5)
    return True


def reprendre():
    if _core.CONFIG.get("gestes_actif") and _etat["arret"] is None:      # coupés entre-temps : ils le restent
        _demarrer()


def activer(actif: bool) -> dict:
    _core.CONFIG["gestes_actif"] = bool(actif)
    _core.sauvegarder_config()
    if _etat["arret"] is not None:
        _etat["arret"].set()
        _etat["arret"] = None
        if _etat["thread"] is not None and _etat["thread"] is not threading.current_thread():
            _etat["thread"].join(timeout=2)                    # la webcam est rendue avant qu'on la redemande
    if actif:
        _demarrer()
        time.sleep(0.3)
    else:
        _etat["message"] = ""
    return etat()


def etat() -> dict:
    permis = choisis()
    return {"actif": bool(_core.CONFIG.get("gestes_actif", False)), "message": _etat["message"],
            "dernier": _etat["dernier_geste"], "actions": _etat["actions"], "camera": sorted(_cameras), "guide": _etat_guide(), "acces": happy_camera.question(),
            "zone": zone(), "zone_personnelle": bool(_core.CONFIG.get("gestes_zone")),
            "gestes": [{"cle": c, "signe": s, "comment": q, "effet": e, "essentiel": x, "actif": c in permis} for c, s, q, e, x in GESTES]}


def regler(cle: str, valeur) -> dict:
    if cle in ("camera_reglages", "camera_plus_tard"):
        return happy_camera.regler(cle)
    if cle == "actif":
        return activer(bool(valeur))
    if cle == "camera":
        _core.CONFIG["gestes_camera"] = max(0, min(9, int(valeur or 0)))
        _core.sauvegarder_config()
        if _core.CONFIG.get("gestes_actif"):
            return activer(True)
    elif cle == "apercu":                                      # la page affiche l'aperçu : elle le redit toutes les 2 s
        _etat["apercu"] = time.time() + 5
    elif cle == "choix" and isinstance(valeur, dict) and valeur.get("geste") in {g[0] for g in GESTES}:
        _core.CONFIG["gestes_choix"] = {**(_core.CONFIG.get("gestes_choix") or {}), valeur["geste"]: bool(valeur.get("actif"))}
        _core.sauvegarder_config()
    elif cle == "calibrer" and _core.CONFIG.get("gestes_actif"):
        _guide.update(mains=[], fin=time.time() + 15)
    elif cle == "oublier":
        _core.CONFIG["gestes_zone"] = None
        _core.sauvegarder_config()
        _etat["message"] = "Zone d'origine remise."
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
            "poing fermé pour que je me taise."
            if oui else "Contrôle par gestes désactivé.")


def enregistrer(core):
    import sys
    global _core
    _core = core
    happy_camera.brancher(core)
    core.CONFIG.setdefault("gestes_actif", False)
    core.CONFIG.setdefault("gestes_choix", {})                  # gestes activés ou non, quand ce n'est pas le choix d'origine
    core.CONFIG.setdefault("gestes_zone", None)                 # zone réglée avec ta main (fractions de l'image)
    if isinstance(getattr(core, "MODULES", None), list):
        core.MODULES.append(sys.modules[__name__])
    if core.CONFIG.get("gestes_actif") and not os.environ.get("JARVIS_TEST"):
        activer(True)
