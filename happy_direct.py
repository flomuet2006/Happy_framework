"""
ÉCRAN DU PC EN DIRECT SUR LE TÉLÉPHONE (jusqu'à 60 images par seconde)
======================================================================
Le PC envoie les images à la suite dans UNE seule réponse HTTP (au lieu d'une requête par image).
Format de chaque image : 4 octets (taille) + 4 octets (numéro) + le JPEG. Taille 0 = « je suis là ».

Le téléphone dit au fur et à mesure quelle image il a affichée. S'il prend du retard, le PC attend
(pas de file d'images périmées) et baisse la qualité, puis la remonte quand le réseau suit.

Capture : dxcam (la plus rapide) > mss > Pillow. Compression : OpenCV, sinon Pillow.
"""

import io
import struct
import threading
import time

IPS_MAX = 60
FENETRE = 12                     # images envoyées mais pas encore affichées, au plus
DELAI_SANS_NOUVELLES_S = 10      # le téléphone n'affiche plus rien : on arrête de filmer
# (plus grand côté, qualité JPEG), du plus léger au plus net
NIVEAUX = [(640, 35), (854, 40), (960, 45), (1280, 50), (1280, 65)]
NIVEAU_DEPART = 2


class Suivi:
    """Où en est le téléphone."""

    def __init__(self, appareil: str, ident: str):
        self.appareil, self.ident = appareil, ident
        self.vu = 0
        self.stop = False
        self.nouvelles = threading.Condition()

    def accuser(self, numero: int):
        with self.nouvelles:
            self.vu = max(self.vu, numero)
            self.nouvelles.notify_all()

    def arreter(self):
        with self.nouvelles:
            self.stop = True
            self.nouvelles.notify_all()


_verrou = threading.Lock()
_courant = None                  # un seul direct à la fois : la capture d'écran n'est pas partageable


def ouvrir(appareil: str, ident: str) -> Suivi:
    global _courant
    with _verrou:
        if _courant is not None:
            _courant.arreter()
        _courant = Suivi(appareil, ident)
        return _courant


def trouver(appareil: str, ident: str):
    s = _courant
    return s if s is not None and s.appareil == appareil and s.ident == ident and not s.stop else None


def _curseur():
    """Position de la souris en pixels réels (les captures ne la contiennent pas)."""
    try:
        import ctypes
        from ctypes import wintypes
        p = wintypes.POINT()
        if ctypes.windll.user32.GetPhysicalCursorPos(ctypes.byref(p)):
            return p.x, p.y
    except Exception:
        pass
    return None


class Capture:
    """grab() renvoie ("bgr", tableau) ou ("pil", image), ou None si l'écran n'a pas changé."""

    def __init__(self):
        self.nom, self._camera, self._mss = "", None, None
        try:
            import cv2  # noqa: F401  (nécessaire pour compresser les tableaux)
        except Exception:
            self.nom = "pillow"
            return
        try:
            import dxcam
            self._camera = dxcam.create(output_color="BGR")
            if self._camera is not None:
                self.nom = "dxcam"
                self._derniere = None
                return
        except Exception:
            self._camera = None          # fréquent sur les portables à deux cartes graphiques
        try:
            import mss
            self._mss = mss.mss()
            self.nom = "mss"
        except Exception:
            self.nom = "pillow"

    def grab(self):
        if self.nom == "dxcam":
            image = self._camera.grab()
            if image is not None:
                self._derniere = image
            # écran immobile : on garde la dernière image, la souris a pu bouger
            return None if self._derniere is None else ("bgr", self._derniere)
        if self.nom == "mss":
            import numpy as np
            return "bgr", np.asarray(self._mss.grab(self._mss.monitors[1]))[:, :, :3]
        from PIL import ImageGrab
        return "pil", ImageGrab.grab()

    def secours(self) -> bool:
        """La méthode en cours ne donne rien : on passe à la suivante (dxcam > mss > Pillow)."""
        if self.nom == "pillow":
            return False
        ancien = self.nom
        self.fermer()
        self.nom = "pillow"
        if ancien == "dxcam":
            try:
                import mss
                self._mss = mss.mss()
                self.nom = "mss"
            except Exception:
                pass
        return True

    def fermer(self):
        try:
            if self._camera is not None:
                self._camera.release()
            if self._mss is not None:
                self._mss.close()
        except Exception:
            pass
        self._camera = self._mss = None


def encoder(sorte: str, image, cote: int, qualite: int, souris) -> bytes:
    if sorte == "bgr":
        import cv2
        h, l = image.shape[:2]
        r = min(1.0, cote / max(h, l))
        petite = cv2.resize(image, (int(l * r), int(h * r)), interpolation=cv2.INTER_LINEAR) if r < 1 else image.copy()
        if souris:
            point = (int(souris[0] * r), int(souris[1] * r))
            cv2.circle(petite, point, 5, (255, 255, 255), -1)
            cv2.circle(petite, point, 5, (0, 0, 0), 1)
        ok, jpg = cv2.imencode(".jpg", petite, [cv2.IMWRITE_JPEG_QUALITY, qualite])
        if not ok:
            raise RuntimeError("compression impossible")
        return jpg.tobytes()
    from PIL import ImageDraw
    l = image.width
    petite = image.convert("RGB")
    petite.thumbnail((cote, cote))
    if souris:
        r = petite.width / l
        x, y = souris[0] * r, souris[1] * r
        ImageDraw.Draw(petite).ellipse((x - 5, y - 5, x + 5, y + 5), fill="white", outline="black")
    tampon = io.BytesIO()
    petite.save(tampon, "JPEG", quality=qualite)
    return tampon.getvalue()


def diffuser(suivi: Suivi, ecrire, toujours_autorise=lambda: True, capture=None, journal=None):
    """Envoie les images avec `ecrire(octets)` jusqu'à l'arrêt, la coupure ou la révocation du téléphone."""
    capture = capture or Capture()
    if journal:
        journal.info("Écran en direct : capture « %s ».", capture.nom)
    niveau, numero, precedente = NIVEAU_DEPART, 0, None
    dernier_envoi = dernier_controle = dernier_reglage = dernier_freinage = time.monotonic()
    prochaine = depart = time.monotonic()
    try:
        while not suivi.stop:
            maintenant = time.monotonic()
            if maintenant - dernier_controle > 1:
                dernier_controle = maintenant
                if not toujours_autorise():
                    break
            # le téléphone est en retard : on attend qu'il rattrape
            with suivi.nouvelles:
                if numero - suivi.vu >= FENETRE:
                    dernier_freinage = maintenant
                    if maintenant - dernier_reglage > 1 and niveau > 0:
                        niveau, dernier_reglage = niveau - 1, maintenant
                    if not suivi.nouvelles.wait_for(lambda: suivi.stop or numero - suivi.vu < FENETRE,
                                                    DELAI_SANS_NOUVELLES_S):
                        break
                    continue
            if maintenant - dernier_freinage > 5 and maintenant - dernier_reglage > 5 and niveau < len(NIVEAUX) - 1:
                niveau, dernier_reglage = niveau + 1, maintenant
            if prochaine > maintenant:
                time.sleep(prochaine - maintenant)
            prochaine = max(prochaine + 1 / IPS_MAX, time.monotonic())
            try:
                vue = capture.grab()
                jpg = encoder(*vue, *NIVEAUX[niveau], _curseur()) if vue else None
                # aucune première image au bout d'une seconde : cette méthode ne marche pas ici
                muette = jpg is None and numero == 0 and time.monotonic() - depart > 1
                panne = "aucune image" if muette else ""
            except Exception as e:
                jpg, panne = None, f"{type(e).__name__}: {e}"
            if panne:
                ancien = capture.nom
                if not capture.secours():
                    raise RuntimeError(f"capture impossible ({panne})")
                if journal:
                    journal.warning("Écran en direct : « %s » en échec (%s), essai avec « %s ».", ancien, panne, capture.nom)
                depart = time.monotonic()
                continue
            if jpg is None or jpg == precedente:          # rien n'a changé : on n'envoie pas
                if time.monotonic() - dernier_envoi > 1:
                    ecrire(struct.pack(">II", 0, numero))
                    dernier_envoi = time.monotonic()
                time.sleep(1 / IPS_MAX)
                continue
            numero += 1
            ecrire(struct.pack(">II", len(jpg), numero) + jpg)
            precedente, dernier_envoi = jpg, time.monotonic()
    except OSError:
        pass                                              # le téléphone a fermé la connexion
    finally:
        suivi.stop = True
        capture.fermer()
