"""
H.A.P.P.Y. -- L'ACCÈS À LA CAMÉRA
==================================
Avant d'ouvrir la webcam (gestes, visage, hologramme, « regarde-moi »), HAPPY lit si Windows l'y autorise.

    * Windows ne montre pas de question « autoriser ? » aux applications classiques : il bloque sans rien dire. HAPPY pose donc
      la question lui-même (événement « camera_acces »), et son bouton ouvre la bonne page des Paramètres ;
    * c'est toi qui changes le réglage : HAPPY le LIT, il ne l'écrit jamais et ne contourne jamais un refus ;
    * dès que l'accès est donné, ce qui attendait la caméra repart tout seul ;
    * si l'accès est bon et que la webcam ne s'ouvre pas, HAPPY dit la vraie raison quand il la connaît (une autre application
      s'en sert, ou HAPPY lui-même). Chaque essai est noté dans son journal : un échec s'explique après coup.

La version du Microsoft Store a son propre réglage, à son nom, et Windows pose la question lui-même à la première ouverture.
"""
import os
import threading
import time
import types

import happy_os

# Sans ce réglage, Media Foundation peut mettre plus de dix secondes à ouvrir certaines webcams. Ici, donc avant le 1er import de cv2.
os.environ.setdefault("OPENCV_VIDEOIO_MSMF_ENABLE_HW_TRANSFORMS", "0")

_core = None
REGLAGES = "ms-settings:privacy-webcam"
ATTENTE_S, PAS_S = 300.0, 1.0          # après la question : combien de temps HAPPY guette ton changement de réglage
_BASE = r"SOFTWARE\Microsoft\Windows\CurrentVersion\CapabilityAccessManager\ConsentStore\webcam"
_STRATEGIE = r"SOFTWARE\Policies\Microsoft\Windows\AppPrivacy"
_verrou = threading.Lock()
essais = []                          # les derniers essais d'ouverture, pour le journal
_attente = {"fil": None, "suites": {}, "question": None, "tard": float("-inf")}     # suites : {qui: ce qui repart une fois l'accès donné}
TARD_S = 600.0                       # « Plus tard » : l'hologramme, qui réessaie tout seul, ne redemande pas avant

MSG = {
    "pc": "Windows bloque la caméra pour tout ce PC. Active « Accès à la caméra » dans les Paramètres Windows.",
    "compte": "Windows bloque la caméra pour toutes tes applications. Active « Autoriser les applications à accéder à la caméra ».",
    "bureau": "Windows bloque la caméra pour HAPPY. Active « Autoriser les applications de bureau à accéder à la caméra ».",
    "store": "Windows bloque la caméra pour HAPPY. Active H.A.P.P.Y dans la liste des applications de la page Caméra.",
    "organisation": "La caméra est bloquée par l'organisation qui gère ce PC (école ou entreprise). Seul son administrateur peut l'autoriser.",
}


# ------------------------------------------------------------------ lire Windows (jamais écrire)
def _registre(ruche: str, chemin: str, nom: str):
    """Une valeur du registre, ou None."""
    try:
        import winreg
        with winreg.OpenKey(getattr(winreg, ruche), chemin) as cle:
            return winreg.QueryValueEx(cle, nom)[0]
    except (ImportError, OSError):
        return None


def _sous_cles(ruche: str, chemin: str) -> list:
    try:
        import winreg
        with winreg.OpenKey(getattr(winreg, ruche), chemin) as cle:
            return [winreg.EnumKey(cle, n) for n in range(winreg.QueryInfoKey(cle)[0])]
    except (ImportError, OSError):
        return []


def _lisible() -> bool:
    """Les tests ne dépendent pas des réglages du PC qui les lance."""
    return happy_os.windows() and not os.environ.get("JARVIS_TEST")


def _famille() -> str:
    """Le nom de HAPPY pour Windows dans la version du Store, ou ""."""
    if not happy_os.paquet_store():
        return ""
    try:
        import ctypes
        taille = ctypes.c_uint32(256)
        nom = ctypes.create_unicode_buffer(256)
        return nom.value if ctypes.windll.kernel32.GetCurrentPackageFamilyName(ctypes.byref(taille), nom) == 0 else ""
    except (AttributeError, OSError):
        return ""


def refus() -> str:
    """Pourquoi Windows refuse la caméra à HAPPY (une clé de MSG), ou "" : autorisée, ou Windows n'en dit rien."""
    if not _lisible():
        return ""
    non = lambda ruche, suite="": str(_registre(ruche, _BASE + suite, "Value") or "").lower() == "deny"
    if _registre("HKEY_LOCAL_MACHINE", _STRATEGIE, "LetAppsAccessCamera") == 2:
        return "organisation"
    if non("HKEY_LOCAL_MACHINE"):
        return "pc"
    if non("HKEY_CURRENT_USER"):
        return "compte"
    famille = _famille()
    if famille:
        return "store" if non("HKEY_CURRENT_USER", "\\" + famille) else ""
    return "bureau" if non("HKEY_CURRENT_USER", r"\NonPackaged") else ""


def occupee_par() -> str:
    """L'application qui se sert de la webcam en ce moment, d'après Windows, ou ""."""
    if not _lisible():
        return ""
    import sys
    moi = {os.path.normcase(x) for x in (sys.executable, getattr(sys, "_base_executable", "") or "")}
    for suite in ("\\NonPackaged", ""):
        for nom in _sous_cles("HKEY_CURRENT_USER", _BASE + suite):
            chemin = f"{_BASE}{suite}\\{nom}"
            if nom == "NonPackaged" or nom == _famille() or _registre("HKEY_CURRENT_USER", chemin, "LastUsedTimeStop") != 0 \
                    or not _registre("HKEY_CURRENT_USER", chemin, "LastUsedTimeStart"):
                continue
            if suite:
                fichier = nom.replace("#", "\\")
                # msedgewebview2 : la fenêtre de HAPPY elle-même, ou celle d'une autre appli, Windows ne dit pas laquelle
                if os.path.normcase(fichier) in moi or "msedgewebview2" in fichier.lower():
                    continue
                return os.path.splitext(fichier.rsplit("\\", 1)[-1])[0]
            return nom.split("_", 1)[0].rsplit(".", 1)[-1]
    return ""


# ------------------------------------------------------------------ demander, attendre, reprendre
def _evenement(**d):
    _attente["question"] = d if d.get("demande") else None
    try:
        _core.evenement_interface("camera_acces", **d)
    except Exception:
        pass


def question():
    """La question encore posée, pour une page ouverte après elle (HAPPY démarre avant son écran)."""
    return _attente["question"]


def verifier(qui: str, reprendre=None, rappel: bool = False) -> str:
    """À appeler AVANT d'ouvrir la webcam. "" : HAPPY peut l'ouvrir. Sinon la raison, et la question est posée à l'écran ;
    `reprendre` est appelée une fois quand l'accès est donné. `rappel` : un essai fait tout seul, qui ne repose pas la question."""
    cause = refus()
    if not cause:
        return ""
    if rappel and (_attente["question"] or time.monotonic() - _attente["tard"] < TARD_S):
        return MSG[cause]
    _evenement(demande=True, message=MSG[cause], reglable=cause != "organisation")
    if cause != "organisation":
        with _verrou:
            _attente["suites"][qui] = reprendre
            if _attente["fil"] is None:
                _attente["fil"] = threading.Thread(target=_guetter, daemon=True, name="happy-camera-acces")
                _attente["fil"].start()
    return MSG[cause]


def _guetter():
    fin = time.monotonic() + ATTENTE_S
    while time.monotonic() < fin and refus():
        with _verrou:
            if not _attente["suites"]:                       # « Plus tard » : plus personne n'attend
                _attente["fil"] = None
                return
        time.sleep(PAS_S)
    accorde = not refus()
    with _verrou:
        suites, _attente["suites"], _attente["fil"] = _attente["suites"], {}, None
    if not accorde or not suites:
        if not accorde:
            _evenement(demande=False)
        return
    _evenement(demande=False, accorde=True)
    try:
        _core.notifier("La caméra est autorisée : je reprends.", "succes")
    except Exception:
        pass
    for f in suites.values():
        if f is not None:
            try:
                f()
            except Exception:
                _core.logger.exception("Caméra : reprise impossible.")


def regler(cle: str) -> dict:
    """Les boutons de la question."""
    if cle == "camera_plus_tard":
        with _verrou:
            _attente.update(suites={}, tard=time.monotonic())
        _evenement(demande=False)
        return {"ok": True}
    if not happy_os.windows():
        return {"ok": False, "message": "Ouvre les réglages de confidentialité de ton ordinateur, puis autorise la caméra."}
    try:
        happy_os.ouvrir(REGLAGES)                              # une page fixe des Paramètres : c'est toi qui cliques
        if _attente["question"]:
            _attente["question"] = {**_attente["question"], "ouverte": True}      # la page le lit dans la réponse de /api/gestes
        return {"ok": True}
    except OSError:
        return {"ok": False, "message": "Ouvre Paramètres Windows › Confidentialité et sécurité › Caméra."}


# ------------------------------------------------------------------ ouvrir, et dire pourquoi ça n'a pas marché
class _Fermee:
    """Une webcam qui ne s'est pas ouverte."""
    def isOpened(self): return False
    def read(self): return False, None
    def set(self, *_): return False
    def release(self): pass


def capture(cv2, index: int, api=None):
    """Le seul endroit de HAPPY qui ouvre la webcam. Pendant les tests, jamais la vraie : seulement celle qu'un test simule."""
    if os.environ.get("JARVIS_TEST") and isinstance(cv2, types.ModuleType):
        return _Fermee()
    return cv2.VideoCapture(index, api) if api is not None else cv2.VideoCapture(index)


def ouvrir(cv2, index: int):
    """La webcam, ouverte ou non (isOpened). Sous Windows : DirectShow, puis Media Foundation si elle ne répond pas."""
    essais.clear()
    camera = None
    for nom, api in modes(cv2):
        if camera is not None:
            camera.release()
        debut = time.monotonic()
        camera = capture(cv2, index, api)
        if camera.isOpened():
            break
        essais.append(f"{nom} : refusée en {time.monotonic() - debut:.1f} s")
    return camera


def modes(cv2) -> list:
    """Les façons d'ouvrir la webcam, dans l'ordre : [(nom, mode d'OpenCV)]."""
    if os.name != "nt":
        return [("système", None)]
    return [("DirectShow", cv2.CAP_DSHOW)] + ([("Media Foundation", cv2.CAP_MSMF)] if hasattr(cv2, "CAP_MSMF") else [])


def raison(sinon: str, moi: str = "") -> str:
    """Après un échec : la vraie raison si on la connaît, `sinon` autrement. `moi` : la fonction qui voulait la webcam."""
    r = _raison(sinon, moi)
    try:
        _core.logger.warning("Caméra (%s) : pas ouverte. Windows : %s. Essais : %s. Dit : %s", moi, refus() or "autorisée",
                             " ; ".join(essais) or "aucun", r[:80])
    except Exception:
        pass
    return r


def _raison(sinon: str, moi: str) -> str:
    cause = refus()
    if cause:
        return MSG[cause]
    gestes = getattr(_core, "_gestes", None)
    prises = set(getattr(gestes, "_cameras", ())) - {moi}
    if "hologramme" in prises:
        return "L'hologramme se sert déjà de la caméra. Ferme-le, puis réessaie."
    if "securite" in prises:
        return "La protection du PC se sert déjà de la caméra. Désarme-la, puis réessaie."
    autre = occupee_par()
    if autre:
        return f"La caméra est déjà prise par {autre}. Ferme cette application, puis réessaie."
    return sinon


class gestes_en_pause:
    """Une webcam ne sert qu'à un seul à la fois : les gestes la rendent le temps d'un scan ou d'une photo, puis la reprennent."""

    def __enter__(self):
        gestes = getattr(_core, "_gestes", None)
        self.gestes = gestes if gestes is not None and hasattr(gestes, "pause") and gestes.pause() else None
        return self

    def __exit__(self, *_):
        if self.gestes is not None:
            self.gestes.reprendre()
        return False


def brancher(core):
    global _core
    _core = core
