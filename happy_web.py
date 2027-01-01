r"""
H.A.P.P.Y. — version « interface web » (cerveau Python + interface Three.js).

Lance le cerveau et son petit serveur local, puis ouvre l'interface dans une
VRAIE fenêtre d'application (pywebview : moteur WebView2 d'Edge, déjà présent
sous Windows 10/11). Si pywebview n'est pas installé, l'interface s'ouvre dans
le navigateur par défaut (le programme s'arrête quand l'onglet est fermé).

Installation :  pip install pywebview
Lancement    :  Lancer_HAPPY_Web.pyw  (double-clic, sans console)

En cas de plantage au démarrage : %USERPROFILE%\.happy\lancement_erreur.log
"""
import os
import sys
import time
import traceback

if getattr(sys, "frozen", False):
    DOSSIER = os.path.dirname(sys.executable)
else:
    DOSSIER = os.path.dirname(os.path.abspath(__file__))
os.chdir(DOSSIER)
if DOSSIER not in sys.path:
    sys.path.insert(0, DOSSIER)

import happy_os
happy_os.preparer_appli()                 # appli Mac / Linux : bibliothèques, chemins et certificats du système

# pythonw / exe fenêtré : ni stdout ni stderr -> on redirige vers un journal
import happy_chemins                      # 6.5 : renomme ~/.happy en ~/.happy au premier lancement (sinon garde l'ancien)
_DOSSIER_LOG = happy_chemins.dossier_donnees()
os.makedirs(_DOSSIER_LOG, exist_ok=True)
_CHEMIN_LOG = os.path.join(_DOSSIER_LOG, "lancement_erreur.log")
if sys.stdout is None:
    sys.stdout = open(os.devnull, "w", encoding="utf-8")
if sys.stderr is None:
    sys.stderr = open(_CHEMIN_LOG, "a", encoding="utf-8", buffering=1)


def _prevenir(message: str):
    try:
        import happy_os                       # Windows : MessageBox ; macOS : alerte ; Linux : zenity / kdialog
        happy_os.message_erreur(message, "HAPPY")
    except Exception:
        pass


class Pont:
    """Fonctions natives offertes à la page (fenêtre pywebview uniquement).
    Les attributs qui commencent par « _ » ne sont PAS exposés à la page."""

    def __init__(self):
        self._fenetre = None
        self._plein = False            # passe à True dans main() : la fenêtre démarre en plein écran
        self._fermer = None            # branché dans main() : même comportement que la croix native

    def plein_ecran(self, activer=None):
        """Bascule (ou force) le plein écran. Renvoie l'état final : True = plein écran."""
        try:
            if self._fenetre is None:
                return False
            voulu = (not self._plein) if activer is None else bool(activer)
            if voulu != self._plein:
                self._fenetre.toggle_fullscreen()
                self._plein = voulu
        except Exception:
            pass
        return self._plein

    def etat_plein(self):
        """État actuel du plein écran (la page l'interroge au démarrage pour afficher les commandes de fenêtre)."""
        return bool(self._plein)

    def noter_plein(self, etat):
        """La page a constaté que la fenêtre est (ou n'est plus) en plein écran sans passer par nos boutons
        (Win+↑, double-clic…) : on met l'état à jour sans rien basculer."""
        self._plein = bool(etat)
        return self._plein

    def reduire(self):
        """Réduit la fenêtre dans la barre des tâches (bouton « - » du mode plein écran)."""
        try:
            if self._fenetre is not None:
                self._fenetre.minimize()
            return True
        except Exception:
            return False

    def fermer(self):
        """Bouton « × » du mode plein écran : sort du plein écran puis ferme comme la croix native."""
        try:
            if self._plein:
                self.plein_ecran(False)
            if self._fermer is not None:
                self._fermer()
            return True
        except Exception:
            return False

    def choisir_dossier(self):
        """Sélecteur de dossier Windows pour la page Projets. Renvoie le chemin, ou ''."""
        try:
            import webview
            if self._fenetre is None:
                return ""
            type_dossier = (webview.FileDialog.FOLDER if hasattr(webview, "FileDialog")
                            else webview.FOLDER_DIALOG)
            choix = self._fenetre.create_file_dialog(type_dossier)
            return str(choix[0]) if choix else ""
        except Exception:
            return ""

    def choisir_pdf(self):
        """Sélecteur d'un fichier PDF (CV exporté de Canva, pour le portfolio). Renvoie le chemin, ou ''."""
        try:
            import webview
            if self._fenetre is None:
                return ""
            ouvrir = webview.FileDialog.OPEN if hasattr(webview, "FileDialog") else webview.OPEN_DIALOG
            choix = self._fenetre.create_file_dialog(ouvrir, file_types=("PDF (*.pdf)",))
            return str(choix[0]) if choix else ""
        except Exception:
            return ""


def main():
    import happy_lenteurs
    happy_lenteurs.etape("Lancement de Python")
    import happy as core
    happy_lenteurs.etape("Cœur de HAPPY chargé")
    import happy_serveur
    import happy_systeme as sysm

    # Les sons de l'interface (bip d'écoute, alertes) doivent marcher même avant le premier clic
    # (écoute lancée par le raccourci global, par exemple).
    os.environ.setdefault("WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS", "--autoplay-policy=no-user-gesture-required")
    reduit = "--reduit" in sys.argv[1:]          # lancé par Windows : directement dans la barre des tâches

    # Instance unique : relancer HAPPY ramène la fenêtre existante au premier plan.
    existante = sysm.instance_existante()
    if existante and not sysm.ceder_la_place():
        sysm.montrer_instance(*existante)
        return
    if existante:                                # l'autre HAPPY vient de se fermer : la session est maintenant la nôtre
        core.marquer_session_demarree(remplace=True)

    serveur, url = happy_serveur.lancer_serveur()
    presence = None
    try:                                             # statut « Joue à H.A.P.P.Y. » sur Discord (facultatif)
        from happy_discord_presence import HappyDiscordPresence
        presence = HappyDiscordPresence()
        presence.start_async()
    except Exception:
        core.logger.exception("Présence Discord impossible.")
    happy_lenteurs.etape("Serveur de l'interface prêt")
    ctrl = happy_serveur.CTRL
    try:
        import webview
    except Exception:
        webview = None
    if webview is not None and not fenetre_possible():
        core.logger.warning("Fenêtre impossible : la bibliothèque libxcb-cursor0 manque. HAPPY s'ouvre dans le navigateur. "
                            "Pour avoir la fenêtre : sudo apt install libxcb-cursor0")
        webview = None

    if webview is not None:
        try:
            webview.settings["ALLOW_DOWNLOADS"] = True      # export des discussions en Markdown
        except Exception:
            pass
        cacher = reduit and sysm.barre_disponible()         # sans icône, on ne cache pas (injoignable)
        ctrl.demarrage_reduit = cacher
        ctrl._fenetre_montree = not cacher
        etat = {"quitter": False, "prevenu": False}
        pont = Pont()
        plein_au_demarrage = bool(core.CONFIG.get("demarrer_plein_ecran", True))   # réglable dans Réglages
        fenetre = webview.create_window("H.A.P.P.Y.", url, width=1280, height=820, js_api=pont, hidden=cacher,
                                        min_size=(900, 600), background_color="#04070d",
                                        fullscreen=plein_au_demarrage)
        pont._fenetre = fenetre
        pont._plein = plein_au_demarrage

        def montrer():
            for action in (lambda: fenetre.show(), lambda: fenetre.restore()):
                try:
                    action()
                except Exception:
                    pass
            try:                                             # force le premier plan (Windows bloque le vol de focus)
                fenetre.on_top = True
                fenetre.on_top = False
            except Exception:
                pass

        def quitter():
            etat["quitter"] = True
            ctrl.arreter()
            try:
                fenetre.destroy()
            except Exception:
                pass

        barre = sysm.Barre({"ouvrir": ctrl.montrer, "ecouter": ctrl.raccourci_appele,
                            "veille": ctrl.basculer_veille, "quitter": quitter},
                           veille_active=lambda: ctrl.veille_active)

        def a_la_fermeture():
            """La croix réduit dans la barre des tâches (si l'icône existe) au lieu de quitter."""
            if etat["quitter"] or not core.CONFIG.get("reduire_dans_la_barre", True) or not barre.icone:
                return True
            try:
                fenetre.hide()
            except Exception:
                return True
            if not etat["prevenu"]:
                etat["prevenu"] = True
                lib = happy_serveur.SYS.raccourci.libelle if happy_serveur.SYS else ""
                barre.notifier("HAPPY reste actif dans la barre des tâches."
                               + (f" Raccourci : {lib}." if lib else ""))
            return False

        # --- HUD holographique : petite fenêtre sans bordure, toujours au premier plan (happy_hud.py) ---
        hud = {"fenetre": None}

        def style_hud():
            """Windows : à l'écran quoi qu'il arrive, pas de bouton dans la barre des tâches, et l'opacité choisie."""
            opacite_hud(hud_module.opacite())
            f = hud["fenetre"]
            if sys.platform != "win32" or f is None:
                return
            try:
                import ctypes
                from ctypes import wintypes
                u32 = ctypes.windll.user32

                class Ecran(ctypes.Structure):
                    _fields_ = [("taille", wintypes.DWORD), ("tout", wintypes.RECT), ("utile", wintypes.RECT), ("drapeaux", wintypes.DWORD)]
                hwnd = ctypes.c_void_p(int(f.native.Handle.ToInt64()))
                r, e = wintypes.RECT(), Ecran(taille=ctypes.sizeof(Ecran))
                u32.GetWindowRect(hwnd, ctypes.byref(r))
                u32.MonitorFromWindow.restype = ctypes.c_void_p
                u32.GetMonitorInfoW(ctypes.c_void_p(u32.MonitorFromWindow(hwnd, 2)), ctypes.byref(e))       # 2 : l'écran le plus proche
                z = e.utile
                x, y = hud_module.ramener((r.left, r.top, r.right, r.bottom), (z.left, z.top, z.right, z.bottom))
                u32.SetWindowPos(hwnd, ctypes.c_void_p(-1), x, y, 0, 0, 0x0051)      # toujours devant, même taille, visible, sans prendre le clavier
                core.logger.info("HUD affiché en %s, %s (écran %s x %s).", x, y, z.right - z.left, z.bottom - z.top)
            except Exception:
                core.logger.exception("HUD : position impossible à vérifier.")

        def echelle_windows():
            """L'agrandissement choisi dans Windows (1,25 pour 125 %). pywebview donne la taille des écrans en pixels réels, mais
            place les fenêtres en pixels agrandis : sans cette division, le HUD s'ouvrait à droite de l'écran, invisible."""
            if sys.platform != "win32":
                return 1.0
            try:
                import ctypes
                return max(1.0, ctypes.windll.user32.GetDpiForSystem() / 96)
            except Exception:
                return 1.0

        def opacite_hud(pour_cent):
            f = hud["fenetre"]
            if sys.platform != "win32" or f is None:
                return
            try:
                import ctypes
                u32 = ctypes.windll.user32
                try:
                    hwnd = int(f.native.Handle.ToInt64())         # cette fenêtre-ci, même si l'ancienne finit de se fermer
                except Exception:
                    hwnd = u32.FindWindowW(None, "HAPPY HUD")
                if not hwnd:
                    return
                hwnd = ctypes.c_void_p(hwnd)
                ex = u32.GetWindowLongW(hwnd, -20)
                ex = (ex | 0x80) & ~0x40000                      # WS_EX_TOOLWINDOW, sans WS_EX_APPWINDOW
                ex = ex | 0x80000 if pour_cent < 100 or ex & 0x80000 else ex     # WS_EX_LAYERED, seulement s'il sert
                u32.SetWindowLongW(hwnd, -20, ex)
                if ex & 0x80000:
                    u32.SetLayeredWindowAttributes(hwnd, 0, round(255 * pour_cent / 100), 2)      # LWA_ALPHA
            except Exception:
                core.logger.exception("HUD : style de fenêtre impossible.")

        def hud_ferme(f):
            if hud["fenetre"] is f and not etat["quitter"]:      # fermé par Alt+F4, pas par HAPPY
                hud["fenetre"] = None
                hud_module.ferme_a_la_main()

        def basculer_hud(afficher):
            if not afficher:
                f, hud["fenetre"] = hud["fenetre"], None
                core.sauvegarder_config()                        # garde la position du HUD
                if f is not None:
                    try:
                        f.destroy()
                    except Exception:
                        pass
                return
            if hud["fenetre"] is not None:
                return
            larg, haut = hud_module.taille()
            try:
                k = echelle_windows()
                ecrans = [(int(e.x / k), int(e.y / k), int(e.width / k), int(e.height / k)) for e in webview.screens]
            except Exception:
                ecrans = []
            x, y = hud_module.position(ecrans, core.CONFIG.get("hud_x"), core.CONFIG.get("hud_y"))
            f = webview.create_window("HAPPY HUD", url.rstrip("/") + "/hud.html", width=larg, height=haut, x=x, y=y,
                                      frameless=True, on_top=True, easy_drag=True, resizable=False,
                                      background_color="#03080f")
            hud["fenetre"] = f
            try:
                f.events.shown += style_hud
                f.events.moved += lambda nx, ny: core.CONFIG.update(hud_x=int(nx), hud_y=int(ny))
                f.events.closed += lambda: hud_ferme(f)
            except Exception:
                pass

        def fermer_comme_la_croix():
            """Même logique que la croix native : réduit dans la barre si possible, sinon quitte."""
            if a_la_fermeture() is True:
                quitter()
        pont._fermer = fermer_comme_la_croix

        # --- La bulle du réacteur Ark : un clic dessus (ou Ctrl+Alt+H) pour écrire à HAPPY sans ouvrir l'application ---
        bulle = {"fenetre": None, "rect": None}

        def placer_bulle():
            """À côté du réacteur, en pixels réels, avec le clavier dedans."""
            f = bulle["fenetre"]
            if sys.platform != "win32" or f is None:
                return
            try:
                import ctypes
                import happy_mains
                import happy_reacteur
                happy_mains.pixels_reels()
                u32, hwnd = happy_mains._U, int(f.native.Handle.ToInt64())
                ex = (u32.GetWindowLongW(hwnd, -20) | 0x80) & ~0x40000       # pas de bouton dans la barre des tâches
                u32.SetWindowLongW(hwnd, -20, ex)
                g, h, d, b = happy_mains.fenetre(hwnd)["rect"]
                r = bulle["rect"]
                x, y = happy_reacteur.placer_carte(r, (d - g, b - h), happy_mains.zone_utile(r))
                u32.SetWindowPos(ctypes.c_void_p(hwnd), ctypes.c_void_p(-1), x, y, 0, 0, 0x0041)
                happy_mains.activer(hwnd)
                f.evaluate_js("window.prete && window.prete()")
            except Exception:
                core.logger.exception("Bulle du réacteur : position impossible.")

        def ouvrir_bulle(rect):
            f = bulle["fenetre"]
            if rect is None:
                if f is not None:
                    f.hide()
                return
            bulle["rect"] = tuple(rect)
            if f is not None:
                f.show()
                placer_bulle()
                return
            f = webview.create_window("HAPPY Bulle", url.rstrip("/") + "/bulle.html", width=380, height=230, frameless=True, on_top=True,
                                      easy_drag=False, resizable=False, background_color="#071522")
            bulle["fenetre"] = f
            f.events.loaded += placer_bulle
            f.events.closed += lambda: bulle.update(fenetre=None)

        hud_module = getattr(core, "_hud", None)
        if hud_module is not None:
            hud_module.definir_fenetre(basculer_hud, opacite_hud)
            hud_module.definir_bulle(ouvrir_bulle)
            if core.CONFIG.get("hud_actif"):
                hud_module.afficher(True)
            combo = core.CONFIG.get("hud_bulle_raccourci")
            if combo:
                bulle["raccourci"] = sysm.RaccourciGlobal(hud_module.ouvrir_bulle)
                if not bulle["raccourci"].definir(combo):
                    core.logger.warning("Raccourci de la bulle %s : %s", combo, bulle["raccourci"].erreur)

        # --- Hologramme : fenêtre plein écran (happy_hologramme.py) ---
        holo = {"fenetre": None}

        def basculer_holo(afficher):
            if not afficher:
                f, holo["fenetre"] = holo["fenetre"], None
                if f is not None:
                    try:
                        f.destroy()
                    except Exception:
                        pass
                return
            if holo["fenetre"] is not None:
                return
            f = webview.create_window("HAPPY Hologramme", url.rstrip("/") + "/hologramme.html", fullscreen=True,
                                      background_color="#010409")
            holo["fenetre"] = f
            try:
                f.events.closed += lambda: holo.update(fenetre=None)
            except Exception:
                pass

        holo_module = getattr(core, "_hologramme", None)
        if holo_module is not None:
            holo_module.definir_fenetre(basculer_holo)

        # --- HAPPY-DEV : sa propre fenêtre (happy_dev.py) ---
        dev = {"fenetre": None}

        def ouvrir_dev():
            if dev["fenetre"] is not None:
                try:
                    dev["fenetre"].restore()
                    dev["fenetre"].show()
                    return
                except Exception:
                    dev["fenetre"] = None
            f = webview.create_window("HAPPY-DEV", url.rstrip("/") + "/dev.html", width=1280, height=820, min_size=(720, 520),
                                      background_color="#04070d")
            dev["fenetre"] = f
            try:
                f.events.closed += lambda: dev.update(fenetre=None)
            except Exception:
                pass

        dev_module = getattr(core, "_dev", None)
        if dev_module is not None:
            dev_module.definir_fenetre(ouvrir_dev)

        ctrl.fonction_montrer = montrer
        ctrl.sur_fermeture = quitter
        if happy_serveur.SYS is not None:
            happy_serveur.SYS.barre = barre
        barre.demarrer()
        fenetre.events.closing += a_la_fermeture

        def tout_fermer():
            """La fenêtre principale est fermée : le HUD, la bulle, l'hologramme et HAPPY-DEV ne restent pas seuls à l'écran."""
            etat["quitter"] = True
            import happy_reacteur
            happy_reacteur.afficher(False)
            for autre in (hud, holo, bulle, dev):
                f, autre["fenetre"] = autre["fenetre"], None
                if f is not None:
                    try:
                        f.destroy()
                    except Exception:
                        pass
            ctrl.arreter()
        fenetre.events.closed += tout_fermer
        webview.start()                       # bloque jusqu'à la fermeture de la fenêtre
        ctrl.arreter()
        barre.arreter()
        if presence is not None:
            presence.stop()
        return

    # --- repli : navigateur par défaut ---
    import webbrowser
    webbrowser.open(url)
    ctrl.fonction_montrer = lambda: webbrowser.open(url)
    ferme = threading_event()
    ctrl.sur_fermeture = ferme.set
    deja_vu, sans_client = False, None
    while not ferme.is_set():
        time.sleep(1.0)
        if ctrl._abonnes:
            deja_vu, sans_client = True, None
        elif deja_vu:
            sans_client = sans_client or time.time()
            if time.time() - sans_client > 20:        # l'onglet a été fermé
                break
    ctrl.arreter()
    if presence is not None:
        presence.stop()


def threading_event():
    import threading
    return threading.Event()


def page_dans_une_fenetre(url: str) -> bool:
    """La page s'affiche-t-elle dans une vraie fenêtre ? (30 secondes au plus)"""
    import threading
    import webview
    vue = threading.Event()
    fenetre = webview.create_window("HAPPY", url, width=900, height=600)

    def attendre():
        if fenetre.events.loaded.wait(30) and fenetre.evaluate_js("document.title"):
            vue.set()
        fenetre.destroy()
    webview.start(attendre)
    return vue.is_set()


def verifier_appli() -> int:
    """« HAPPY --verifier-appli » : l'appli fabriquée démarre-t-elle vraiment ? Le cœur, le serveur et la page, sans fenêtre.
    construire_app.py la lance avant de livrer : une appli qui ne démarre pas n'est jamais publiée."""
    import importlib
    import urllib.request
    import happy as core
    import happy_serveur
    absents = []
    for nom in ["webview", "groq", "numpy", "PIL", "speech_recognition", "pyaudio", "cryptography"] + (
            [] if sys.platform == "win32" else ["keyring"]) + [            # sous Windows, les clés sont gardées par Windows (DPAPI)
            m for m in os.environ.get("HAPPY_MODULES_ATTENDUS", "").split(",") if m]:
        try:
            importlib.import_module(nom)
        except Exception as e:
            if isinstance(e, ModuleNotFoundError) and e.name in os.environ.get("HAPPY_MODULES_PRIVES", "").split(","):
                continue                            # fabriqué depuis le code public : ce module-ci s'appuie sur un module privé
            absents.append(f"{nom} ({type(e).__name__}: {e})")
    _, url = happy_serveur.lancer_serveur()
    with urllib.request.urlopen(url, timeout=20) as r:
        page = r.status == 200 and b"<html" in r.read().lower()
    if os.environ.get("HAPPY_VERIFIER_FENETRE"):
        if not page_dans_une_fenetre(url):
            absents.append("la fenêtre")
    bilan = f"HAPPY {core.VERSION_JARVIS} | page : {'ok' if page else 'ABSENTE'} | modules absents : {', '.join(absents) or 'aucun'}"
    print(bilan, flush=True)
    if os.environ.get("HAPPY_VERIFIER_RAPPORT"):    # sous Windows, l'appli n'a pas de console où écrire (publier_windows.py)
        with open(os.environ["HAPPY_VERIFIER_RAPPORT"], "w", encoding="utf-8") as f:
            f.write(bilan)
    return 0 if page and not absents else 1


def fenetre_possible() -> bool:
    """Linux sous X11 : sans libxcb-cursor0, Qt arrête tout le programme au lieu de lever une erreur. On le sait donc avant."""
    if not sys.platform.startswith("linux") or os.environ.get("WAYLAND_DISPLAY") or os.environ.get("QT_QPA_PLATFORM"):
        return True
    if getattr(sys, "frozen", False):               # l'appli à télécharger apporte la sienne
        return True
    import ctypes.util
    return bool(ctypes.util.find_library("xcb-cursor"))


def lancer():
    try:
        main()
    except Exception:
        detail = traceback.format_exc()
        try:
            with open(_CHEMIN_LOG, "a", encoding="utf-8") as f:
                f.write(detail + "\n")
        except Exception:
            pass
        _prevenir("HAPPY n'a pas pu démarrer.\n\n" + detail.strip().splitlines()[-1]
                  + f"\n\nDétail : {_CHEMIN_LOG}")


if __name__ == "__main__":
    if "--jarvis-bac-a-sable" in sys.argv:          # 6.0 : processus isolé du bac à sable Python (pas d'interface)
        import happy_python_isole
        happy_python_isole.point_entree()
    if "--verifier-appli" in sys.argv:
        try:
            code_retour = verifier_appli()
        except BaseException:
            traceback.print_exc()
            code_retour = 1
        sys.stdout.flush()
        os._exit(code_retour)                       # sans attendre les fils de HAPPY
    lancer()
