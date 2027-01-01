"""
INTÉGRATION DE HAPPY AU SYSTÈME (Windows ; macOS et Linux quand c'est possible)
============================================================
Tout ce qui fait de HAPPY une vraie application toujours disponible :

  * raccourci clavier GLOBAL (par défaut Ctrl+Alt+J) : fonctionne depuis
    n'importe quelle fenêtre, affiche HAPPY et lance l'écoute ;
  * icône dans la barre des tâches (zone de notification), avec menu ;
  * démarrage automatique avec Windows (clé « Run » de l'utilisateur : aucun
    droit administrateur) ; macOS : LaunchAgent ; Linux : ~/.config/autostart ;
  * raccourci global hors Windows : pynput (facultatif) ;
  * instance unique : relancer HAPPY ramène la fenêtre existante au lieu
    d'ouvrir un second HAPPY qui se battrait pour le micro ;
  * préchauffage de la voix Piper pour que la 1re réponse ne traîne pas.

Tout est optionnel et sans danger : si une brique manque (pystray, Windows…),
elle est simplement indisponible, le reste continue de marcher.
"""

import json
import os
import re
import sys
import threading
import urllib.error
import urllib.request

import happy as core
import happy_os

WINDOWS = sys.platform == "win32"
DOSSIER = os.path.dirname(os.path.abspath(sys.executable if getattr(sys, "frozen", False) else __file__))
# D'où vient ce HAPPY : le fichier .AppImage s'il y en a un, car son DOSSIER temporaire change à chaque lancement.
ORIGINE = os.environ.get("APPIMAGE") or DOSSIER
RACCOURCI_DEFAUT = "ctrl+alt+j"

# ============================================================
# RACCOURCI GLOBAL
# ============================================================
_MODIFICATEURS = {"ctrl": 0x0002, "control": 0x0002, "alt": 0x0001, "maj": 0x0004, "shift": 0x0004,
                  "win": 0x0008, "windows": 0x0008, "meta": 0x0008}
_NOMS_MOD = [(0x0002, "Ctrl"), (0x0001, "Alt"), (0x0004, "Maj"), (0x0008, "Win")]
_TOUCHES = {"espace": 0x20, "space": 0x20, "entree": 0x0D, "enter": 0x0D, "tab": 0x09, "retour": 0x08,
            "haut": 0x26, "bas": 0x28, "gauche": 0x25, "droite": 0x27, "inser": 0x2D, "suppr": 0x2E,
            "debut": 0x24, "fin": 0x23, "pageup": 0x21, "pagedown": 0x22}
_LIBELLES_TOUCHES = {0x20: "Espace", 0x0D: "Entrée", 0x09: "Tab", 0x08: "Retour", 0x26: "Haut", 0x28: "Bas",
                     0x25: "Gauche", 0x27: "Droite", 0x2D: "Inser", 0x2E: "Suppr", 0x24: "Début", 0x23: "Fin",
                     0x21: "PageUp", 0x22: "PageDown"}


def _code_touche(nom: str):
    nom = nom.strip().lower()
    if nom in _TOUCHES:
        return _TOUCHES[nom]
    if re.fullmatch(r"[a-z]", nom):
        return ord(nom.upper())
    if re.fullmatch(r"[0-9]", nom):
        return ord(nom)
    m = re.fullmatch(r"f([1-9]|1[0-9]|2[0-4])", nom)
    if m:
        return 0x70 + int(m.group(1)) - 1
    return None


def analyser_combo(texte: str):
    """« Ctrl+Alt+J » -> (modificateurs, code_touche, libellé) ; None si invalide.
    Sécurité : il faut au moins Ctrl, Alt ou Win (Maj seul + lettre bloquerait
    la frappe des majuscules dans toutes les applications)."""
    morceaux = [p for p in re.split(r"\s*\+\s*", (texte or "").strip().lower()) if p]
    mods, code = 0, None
    for p in morceaux:
        if p in _MODIFICATEURS:
            mods |= _MODIFICATEURS[p]
        elif code is None:
            code = _code_touche(p)
            if code is None:
                return None
        else:
            return None
    if code is None or not mods & (0x0002 | 0x0001 | 0x0008):
        return None
    if mods == 0x0002 and code in (0x43, 0x56, 0x58, 0x5A, 0x41, 0x53, 0x59):      # Ctrl+C/V/X/Z/A/S/Y
        return None
    libelle = "+".join([n for bit, n in _NOMS_MOD if mods & bit]
                       + [_LIBELLES_TOUCHES.get(code) or (f"F{code - 0x70 + 1}" if 0x70 <= code <= 0x87 else chr(code))])
    return mods, code, libelle


_NOMS_PYNPUT = {0x20: "<space>", 0x0D: "<enter>", 0x09: "<tab>", 0x08: "<backspace>", 0x26: "<up>", 0x28: "<down>",
                0x25: "<left>", 0x27: "<right>", 0x2D: "<insert>", 0x2E: "<delete>", 0x24: "<home>", 0x23: "<end>",
                0x21: "<page_up>", 0x22: "<page_down>"}

_garde_fin_session = []          # garde en vie la fonction de rappel ctypes (sinon elle est libérée)


def surveiller_fin_de_session(rappel) -> bool:
    """Prévient `rappel()` quand Windows s'éteint, redémarre ou ferme la session.

    HAPPY reste dans la barre des tâches : il est donc arrêté PAR Windows, sans passer
    par « Quitter ». Avant, chaque extinction du PC était comptée comme un plantage, et
    au bout de trois, HAPPY démarrait en mode sans échec (IA coupée). Une fenêtre
    invisible reçoit WM_ENDSESSION, envoyé par Windows juste avant l'arrêt (y compris
    avec le démarrage rapide)."""
    if not WINDOWS:
        # macOS / Linux : le système envoie SIGTERM (puis SIGHUP pour un terminal) avant l'arrêt.
        try:
            import signal

            def sur_signal(numero, _cadre):
                try:
                    core.logger.info("Le système s'arrête (signal %s) : session HAPPY fermée proprement.", numero)
                    rappel()
                except Exception:
                    pass
                raise SystemExit(0)
            for sig in (signal.SIGTERM, signal.SIGHUP):
                signal.signal(sig, sur_signal)
            return True
        except Exception:                      # pas dans le fil principal : rien de grave
            return False
    try:
        import ctypes
        from ctypes import wintypes
        user32 = ctypes.WinDLL("user32", use_last_error=True)
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        LRESULT = ctypes.c_ssize_t
        WNDPROC = ctypes.WINFUNCTYPE(LRESULT, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)

        class WNDCLASSW(ctypes.Structure):
            _fields_ = [("style", wintypes.UINT), ("lpfnWndProc", WNDPROC), ("cbClsExtra", ctypes.c_int),
                        ("cbWndExtra", ctypes.c_int), ("hInstance", wintypes.HINSTANCE), ("hIcon", wintypes.HANDLE),
                        ("hCursor", wintypes.HANDLE), ("hbrBackground", wintypes.HANDLE),
                        ("lpszMenuName", wintypes.LPCWSTR), ("lpszClassName", wintypes.LPCWSTR)]

        user32.DefWindowProcW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
        user32.DefWindowProcW.restype = LRESULT
        user32.RegisterClassW.argtypes = [ctypes.POINTER(WNDCLASSW)]
        user32.RegisterClassW.restype = wintypes.ATOM
        user32.CreateWindowExW.argtypes = [wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD,
                                           ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wintypes.HWND,
                                           wintypes.HMENU, wintypes.HINSTANCE, wintypes.LPVOID]
        user32.CreateWindowExW.restype = wintypes.HWND
        user32.GetMessageW.argtypes = [ctypes.POINTER(wintypes.MSG), wintypes.HWND, wintypes.UINT, wintypes.UINT]
        user32.GetMessageW.restype = wintypes.BOOL
        user32.TranslateMessage.argtypes = [ctypes.POINTER(wintypes.MSG)]
        user32.DispatchMessageW.argtypes = [ctypes.POINTER(wintypes.MSG)]
        user32.DispatchMessageW.restype = LRESULT
        kernel32.GetModuleHandleW.argtypes = [wintypes.LPCWSTR]
        kernel32.GetModuleHandleW.restype = wintypes.HMODULE
        WM_QUERYENDSESSION, WM_ENDSESSION = 0x0011, 0x0016

        def procedure(hwnd, message, wparam, lparam):
            if message == WM_QUERYENDSESSION:
                return 1                                   # on ne bloque jamais l'arrêt de Windows
            if message == WM_ENDSESSION and wparam:
                try:
                    core.logger.info("Windows s'arrête : session HAPPY fermée proprement.")
                    rappel()
                except Exception:
                    pass
                return 0
            return user32.DefWindowProcW(hwnd, message, wparam, lparam)

        def fil():
            try:
                rappel_c = WNDPROC(procedure)
                _garde_fin_session.append(rappel_c)
                instance = kernel32.GetModuleHandleW(None)
                classe = WNDCLASSW()
                classe.lpfnWndProc = rappel_c
                classe.hInstance = instance
                classe.lpszClassName = "JarvisFinDeSession"
                _garde_fin_session.append(classe)
                user32.RegisterClassW(ctypes.byref(classe))
                # fenêtre de premier niveau, jamais affichée (une fenêtre « message-only »
                # ne recevrait PAS les messages de fin de session)
                fenetre = user32.CreateWindowExW(0, "JarvisFinDeSession", "HAPPY", 0, 0, 0, 0, 0,
                                                 None, None, instance, None)
                if not fenetre:
                    core.logger.warning("Surveillance de l'arrêt de Windows indisponible.")
                    return
                msg = wintypes.MSG()
                while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
                    user32.TranslateMessage(ctypes.byref(msg))
                    user32.DispatchMessageW(ctypes.byref(msg))
            except Exception:
                core.logger.exception("Surveillance de l'arrêt de Windows en échec.")

        threading.Thread(target=fil, daemon=True, name="jarvis-fin-de-session").start()
        return True
    except Exception:
        core.logger.exception("Surveillance de l'arrêt de Windows impossible.")
        return False


class RaccourciGlobal:
    """Enregistre un raccourci clavier valable dans tout Windows (RegisterHotKey)
    dans un thread dédié qui possède sa boucle de messages."""

    def __init__(self, rappel):
        self._rappel = rappel
        self._thread = None
        self._tid = None
        self.libelle = ""
        self.erreur = ""

    @property
    def actif(self) -> bool:
        return bool(self._thread and self._thread.is_alive() and self._tid)

    def definir(self, combo: str) -> bool:
        self.arreter()
        self.libelle, self.erreur = "", ""
        if not combo:
            return True                                    # désactivé volontairement
        analyse = analyser_combo(combo)
        if not analyse:
            self.erreur = "Combinaison invalide (utilise Ctrl, Alt ou Win avec une lettre, un chiffre ou une touche F)."
            return False
        if not WINDOWS:
            return self._definir_pynput(analyse)
        mods, code, libelle = analyse
        pret, resultat = threading.Event(), {}

        def boucle():
            import ctypes
            from ctypes import wintypes
            user32, kernel32 = ctypes.windll.user32, ctypes.windll.kernel32
            msg = wintypes.MSG()
            user32.PeekMessageW(ctypes.byref(msg), None, 0, 0, 0)          # crée la file de messages du thread
            resultat["tid"] = kernel32.GetCurrentThreadId()
            resultat["ok"] = bool(user32.RegisterHotKey(None, 1, mods | 0x4000, code))   # 0x4000 = pas de répétition
            pret.set()
            if not resultat["ok"]:
                return
            try:
                while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) != 0:
                    if msg.message == 0x0312:                                # WM_HOTKEY
                        threading.Thread(target=self._appeler, daemon=True).start()
            finally:
                user32.UnregisterHotKey(None, 1)

        self._thread = threading.Thread(target=boucle, daemon=True, name="jarvis-raccourci")
        self._thread.start()
        pret.wait(3)
        if not resultat.get("ok"):
            self.erreur = "Ce raccourci est déjà utilisé par une autre application : choisis-en un autre."
            self._thread, self._tid = None, None
            return False
        self._tid, self.libelle = resultat["tid"], libelle
        return True

    def _definir_pynput(self, analyse) -> bool:
        """macOS / Linux (X11) : même raccourci, par pynput s'il est installé."""
        mods, code, libelle = analyse
        try:
            from pynput import keyboard
        except Exception:
            self.erreur = "Installe « pynput » pour le raccourci global (pip install pynput)."
            return False
        parties = [nom for bit, nom in ((0x0002, "<ctrl>"), (0x0001, "<alt>"), (0x0004, "<shift>"),
                                        (0x0008, "<cmd>")) if mods & bit]
        if 0x70 <= code <= 0x87:
            touche = f"<f{code - 0x70 + 1}>"
        elif code in _NOMS_PYNPUT:
            touche = _NOMS_PYNPUT[code]
        else:
            touche = chr(code).lower()
        try:
            ecouteur = keyboard.GlobalHotKeys({"+".join(parties + [touche]): lambda: threading.Thread(
                target=self._appeler, daemon=True).start()})
            ecouteur.daemon = True
            ecouteur.start()
        except Exception as e:
            self.erreur = f"Raccourci global impossible ici : {e}"[:200]
            return False
        self._thread, self._tid, self.libelle = ecouteur, -1, libelle.replace("Win", "Cmd" if sys.platform == "darwin" else "Super")
        return True

    def _appeler(self):
        try:
            self._rappel()
        except Exception:
            core.logger.exception("Raccourci global : erreur dans l'action.")

    def arreter(self):
        if self._thread is not None and self._tid == -1:          # pynput
            try:
                self._thread.stop()
            except Exception:
                pass
            self._thread, self._tid = None, None
            return
        if self._thread and self._tid and WINDOWS:
            try:
                import ctypes
                ctypes.windll.user32.PostThreadMessageW(self._tid, 0x0012, 0, 0)     # WM_QUIT
                self._thread.join(timeout=2)
            except Exception:
                pass
        self._thread, self._tid = None, None


# ============================================================
# DÉMARRAGE AVEC WINDOWS
# ============================================================
_CLE_RUN = r"Software\Microsoft\Windows\CurrentVersion\Run"
_NOM_RUN = "HAPPY"
_ANCIENS_NOMS_RUN = ("JARVIS",)          # 6.5 : ancien nom de la valeur, pointant vers l'ancien JarvisWeb.exe


def commande_demarrage_liste() -> list:
    """macOS / Linux : la commande de démarrage en liste d'arguments (pas de console à cacher)."""
    if getattr(sys, "frozen", False):
        return [happy_os.executable(), "--reduit"]
    script = os.path.join(DOSSIER, "Lancer_HAPPY_Web.pyw")
    if not os.path.isfile(script):
        script = os.path.join(DOSSIER, "happy_web.py")
    return [sys.executable, script, "--reduit"]


def commande_demarrage() -> str:
    """Commande lancée à l'ouverture de session. `--reduit` : HAPPY démarre
    directement dans la barre des tâches, sans fenêtre ni salutation."""
    if getattr(sys, "frozen", False):
        return f'"{sys.executable}" --reduit'
    exe = sys.executable
    if exe.lower().endswith("python.exe"):
        exe = exe[:-len("python.exe")] + "pythonw.exe"              # pas de console noire
    script = os.path.join(DOSSIER, "Lancer_HAPPY_Web.pyw")
    if not os.path.isfile(script):
        script = os.path.join(DOSSIER, "happy_web.py")
    return f'"{exe}" "{script}" --reduit'


TACHE_STORE = "HappyDemarrage"           # StartupTask déclarée dans le manifeste du paquet (store/AppxManifest.xml)


def _tache_store(actif: bool = None) -> bool:
    """Version du Microsoft Store : le registre y est privé au paquet, Windows ne lirait pas notre clé « Run ». Renvoie si
    HAPPY démarre avec Windows, après l'avoir réglé si `actif` est donné. Un refus fait dans les Paramètres Windows est respecté."""
    import asyncio
    from winrt.windows.applicationmodel import StartupTask, StartupTaskState

    async def travail():
        tache = await StartupTask.get_async(TACHE_STORE)
        if actif:
            await tache.request_enable_async()
        elif actif is False:
            tache.disable()
        return tache.state in (StartupTaskState.ENABLED, StartupTaskState.ENABLED_BY_POLICY)
    return asyncio.run(travail())


def migrer_demarrage() -> bool:
    """6.5 : si le démarrage automatique était activé sous l'ancien nom (« JARVIS » -> JarvisWeb.exe, qui n'existe plus
    après la mise à jour), il est réécrit sous « HAPPY » avec la commande actuelle. Renvoie True si quelque chose a changé."""
    if not WINDOWS or happy_os.paquet_store():
        return False
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _CLE_RUN, 0, winreg.KEY_QUERY_VALUE | winreg.KEY_SET_VALUE) as cle:
            trouve = False
            for ancien in _ANCIENS_NOMS_RUN:
                try:
                    winreg.QueryValueEx(cle, ancien)
                except OSError:
                    continue
                winreg.DeleteValue(cle, ancien)
                trouve = True
            if not trouve:                                       # démarrage avec Windows : il doit lancer CETTE version
                try:
                    trouve = winreg.QueryValueEx(cle, _NOM_RUN)[0] != commande_demarrage()
                except OSError:
                    pass
            if trouve:
                winreg.SetValueEx(cle, _NOM_RUN, 0, winreg.REG_SZ, commande_demarrage())
                core.logger.info("Démarrage automatique : ancienne entrée remplacée par cette version.")
            return trouve
    except OSError:
        core.logger.exception("Démarrage automatique : migration de l'ancienne entrée impossible.")
        return False


def demarrage_actif() -> bool:
    if not WINDOWS:
        return happy_os.demarrage_actif()
    if happy_os.paquet_store():
        try:
            return _tache_store()
        except Exception:
            core.logger.exception("Démarrage automatique (Store) : lecture impossible.")
            return False
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _CLE_RUN) as cle:
            winreg.QueryValueEx(cle, _NOM_RUN)
        return True
    except OSError:
        return False


def definir_demarrage(actif: bool) -> bool:
    if not WINDOWS:
        ok = happy_os.definir_demarrage(actif, commande_demarrage_liste())
        if not ok:
            core.logger.warning("Démarrage automatique : écriture impossible sous %s.", happy_os.nom_systeme())
        return ok
    if happy_os.paquet_store():
        try:
            return _tache_store(bool(actif)) == bool(actif)
        except Exception:
            core.logger.exception("Démarrage automatique (Store) : réglage impossible.")
            return False
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _CLE_RUN, 0, winreg.KEY_SET_VALUE) as cle:
            if actif:
                winreg.SetValueEx(cle, _NOM_RUN, 0, winreg.REG_SZ, commande_demarrage())
            else:
                try:
                    winreg.DeleteValue(cle, _NOM_RUN)
                except FileNotFoundError:
                    pass
        return True
    except OSError:
        core.logger.exception("Démarrage automatique : écriture du registre impossible.")
        return False


# ============================================================
# ICÔNE DE LA BARRE DES TÂCHES
# ============================================================
def barre_disponible() -> bool:
    try:
        import pystray        # noqa: F401
        from PIL import Image  # noqa: F401
        # macOS : pystray exige le fil principal, déjà pris par la fenêtre pywebview -> pas d'icône
        return WINDOWS or sys.platform.startswith("linux")
    except Exception:
        return False


def _image_icone():
    from PIL import Image, ImageDraw
    for nom in ("happy.ico", "logo.png"):
        for base in (DOSSIER, getattr(sys, "_MEIPASS", DOSSIER)):
            chemin = os.path.join(base, nom)
            if os.path.isfile(chemin):
                try:
                    img = Image.open(chemin).convert("RGBA")
                    return img.resize((64, 64))
                except Exception:
                    pass
    img = Image.new("RGBA", (64, 64), (0, 0, 0, 0))                    # repli : anneau cyan + noyau
    d = ImageDraw.Draw(img)
    d.ellipse((4, 4, 60, 60), outline=(90, 216, 255, 255), width=5)
    d.ellipse((20, 20, 44, 44), fill=(205, 243, 255, 255))
    return img


class Barre:
    """Icône de notification. `actions` : dict de fonctions sans argument
    (ouvrir, ecouter, veille, quitter) et `veille_active()` -> bool."""

    def __init__(self, actions: dict, veille_active=lambda: False):
        self._actions = actions
        self._veille_active = veille_active
        self.icone = None

    def demarrer(self) -> bool:
        if not barre_disponible():
            return False
        try:
            import pystray
            appel = lambda nom: (lambda icone=None, item=None: self._actions[nom]())
            menu = pystray.Menu(
                pystray.MenuItem("Ouvrir H.A.P.P.Y.", appel("ouvrir"), default=True),
                pystray.MenuItem("Écouter", appel("ecouter")),
                pystray.MenuItem("Mode veille", appel("veille"), checked=lambda item: bool(self._veille_active())),
                pystray.Menu.SEPARATOR,
                pystray.MenuItem("Quitter", appel("quitter")))
            self.icone = pystray.Icon("HAPPY", _image_icone(), "H.A.P.P.Y.", menu)
            self.icone.run_detached()
            return True
        except Exception:
            core.logger.exception("Icône de la barre des tâches impossible.")
            self.icone = None
            return False

    def notifier(self, message: str, titre: str = "H.A.P.P.Y."):
        try:
            if self.icone is not None:
                self.icone.notify(message[:240], titre)
        except Exception:
            pass

    def arreter(self):
        try:
            if self.icone is not None:
                self.icone.stop()
        except Exception:
            pass
        self.icone = None


# ============================================================
# INSTANCE UNIQUE
# ============================================================
CHEMIN_INSTANCE = os.path.join(core.DOSSIER_DONNEES, "instance.json")


def enregistrer_instance(port: int, jeton: str):
    try:
        os.makedirs(core.DOSSIER_DONNEES, exist_ok=True)
        with open(CHEMIN_INSTANCE, "w", encoding="utf-8") as f:
            json.dump({"port": port, "jeton": jeton, "pid": os.getpid(), "livraison": core.LIVRAISON, "dossier": ORIGINE}, f)
    except OSError:
        core.logger.exception("Impossible d'écrire instance.json")


def oublier_instance():
    try:
        with open(CHEMIN_INSTANCE, "r", encoding="utf-8") as f:
            if json.load(f).get("pid") == os.getpid():
                os.remove(CHEMIN_INSTANCE)
    except Exception:
        pass


def _appel_instance(port: int, jeton: str, chemin: str, corps=None, delai: float = 2.0):
    requete = urllib.request.Request(
        f"http://127.0.0.1:{int(port)}/api/{chemin}", method="POST" if corps is not None else "GET",
        data=None if corps is None else json.dumps(corps).encode("utf-8"),
        headers={"X-Jarvis-Token": jeton, "Content-Type": "application/json"})
    with urllib.request.urlopen(requete, timeout=delai) as r:
        return json.loads(r.read() or b"{}")


def instance_existante():
    """(port, jeton) d'un HAPPY déjà lancé et qui répond, sinon None. La
    réponse est VÉRIFIÉE : un instance.json oublié après un plantage est ignoré."""
    try:
        with open(CHEMIN_INSTANCE, "r", encoding="utf-8") as f:
            d = json.load(f)
        if d.get("pid") == os.getpid():
            return None
        _appel_instance(d["port"], d["jeton"], "etat")
        return int(d["port"]), str(d["jeton"])
    except Exception:
        return None


def ceder_la_place() -> bool:
    """Un HAPPY d'une autre livraison (ou d'un autre dossier) tourne encore, souvent caché près de l'horloge : on le quitte, pour
    que ce que tu viens de lancer soit bien ce qui s'ouvre. Avant, l'ancienne fenêtre revenait simplement au premier plan.
    True si la place est libre."""
    try:
        with open(CHEMIN_INSTANCE, "r", encoding="utf-8") as f:
            d = json.load(f)
        if d.get("livraison") == core.LIVRAISON and os.path.normcase(str(d.get("dossier"))) == os.path.normcase(ORIGINE):
            return False
        core.logger.info("HAPPY d'une autre version encore ouvert (%s) : je le ferme.", d.get("dossier") or "dossier inconnu")
        _appel_instance(d["port"], d["jeton"], "quitter", {}, 5.0)
        import psutil
        try:
            ancien = psutil.Process(int(d["pid"]))
            try:
                ancien.wait(8)
            except psutil.TimeoutExpired:                       # il a répondu avec son jeton : c'est bien lui
                ancien.terminate()
                ancien.wait(5)
        except psutil.NoSuchProcess:
            pass
        return True
    except Exception:
        core.logger.exception("L'ancien HAPPY n'a pas pu être fermé.")
        return False


def montrer_instance(port: int, jeton: str) -> bool:
    try:
        _appel_instance(port, jeton, "montrer", {})
        return True
    except Exception:
        return False


# ============================================================
# ORCHESTRATION (utilisée par happy_serveur)
# ============================================================
class Systeme:
    """Réunit raccourci, démarrage auto et réglages, face à la page web."""

    CLES_BOOL = {"reduire_dans_la_barre": True, "interruption_vocale": True, "voix_streaming": True,
                 "maj_verifier_au_demarrage": True, "demarrer_plein_ecran": True}

    def __init__(self, ctrl):
        self.ctrl = ctrl
        self.raccourci = RaccourciGlobal(ctrl.raccourci_appele)
        self.barre = None
        self._demarre = False

    def demarrer(self):
        if self._demarre:
            return
        self._demarre = True
        combo = core.CONFIG.get("raccourci_global", RACCOURCI_DEFAUT)
        if combo and not self.raccourci.definir(combo):
            core.logger.warning("Raccourci global « %s » : %s", combo, self.raccourci.erreur)
            self.ctrl._toast(f"Raccourci global indisponible : {self.raccourci.erreur}", "alerte")
        threading.Thread(target=self.prechauffer_voix, daemon=True, name="jarvis-prechauffage").start()

    def arreter(self):
        self.raccourci.arreter()
        if self.barre is not None:
            self.barre.arreter()
        oublier_instance()

    @staticmethod
    def prechauffer_voix():
        """Charge le modèle Piper et fait une première synthèse : sans cela, la
        toute première réponse parlée attend ~1 à 2 secondes de plus."""
        try:
            if core.CONFIG.get("voix_prechauffage", True) and core._piper_utilisable():
                chemin = os.path.join(core.DOSSIER_DONNEES, "prechauffage.wav")
                core._synthese_piper_vers("Systèmes prêts.", chemin)
                try:
                    os.remove(chemin)
                except OSError:
                    pass
        except Exception:
            core.logger.exception("Préchauffage de la voix impossible.")

    # -- page Réglages ------------------------------------------------
    def etat(self) -> dict:
        cfg = core.CONFIG
        return {
            "windows": WINDOWS,
            "raccourci": cfg.get("raccourci_global", RACCOURCI_DEFAUT),
            "raccourci_libelle": self.raccourci.libelle or (analyser_combo(cfg.get("raccourci_global", "")) or (0, 0, ""))[2],
            "raccourci_actif": self.raccourci.actif, "raccourci_erreur": self.raccourci.erreur,
            "demarrage_windows": demarrage_actif(),
            "barre_disponible": barre_disponible(), "barre_active": bool(self.barre and self.barre.icone),
            **{k: bool(cfg.get(k, d)) for k, d in self.CLES_BOOL.items()},
        }

    def definir_raccourci(self, combo: str) -> dict:
        combo = (combo or "").strip().lower()
        ok = self.raccourci.definir(combo)
        if not ok and core.CONFIG.get("raccourci_global"):
            self.raccourci.definir(core.CONFIG.get("raccourci_global"))      # on remet l'ancien
        elif ok:
            core.CONFIG["raccourci_global"] = combo
            core.sauvegarder_config()
        return {"ok": ok, "erreur": self.raccourci.erreur if not ok else "", **self.etat()}

    def regler(self, cle: str, valeur: bool) -> dict:
        valeur = bool(valeur)
        if cle == "demarrage_windows":
            ok = definir_demarrage(valeur)
            return {"ok": ok, **self.etat()}
        if cle in self.CLES_BOOL:
            core.CONFIG[cle] = valeur
            core.sauvegarder_config()
            return {"ok": True, **self.etat()}
        return {"ok": False, **self.etat()}
