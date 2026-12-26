"""
H.A.P.P.Y. -- LE PC, QUEL QUE SOIT SON SYSTÈME (Windows, macOS, Linux)
=======================================================================
HAPPY est né sous Windows. Ce module donne aux autres systèmes ce que Windows faisait
avec ses API : ouvrir un fichier ou une appli, régler le volume, piloter la musique,
la luminosité, éteindre (après ton « oui »), verrouiller, lister les fenêtres,
démarrer avec la session, jouer un son, afficher une notification.

Sous Windows, les modules gardent leur code d'origine (déjà éprouvé) : ce module ne
sert que sous macOS et Linux, et tout ce qu'il fait passe par des commandes
standard du système :

    macOS  : open, osascript, pmset, afplay, ioreg, launchctl (LaunchAgents)
    Linux  : xdg-open, gtk-launch, wpctl / pactl / amixer, playerctl, brightnessctl,
             systemctl / loginctl, wmctrl / xdotool, notify-send, paplay / aplay,
             ~/.config/autostart

Si un outil manque, la fonction répond par une phrase qui dit lequel installer
(jamais d'exception jusqu'à l'utilisateur).

Sécurité (mêmes règles que happy_pc) :
  * jamais de shell : chaque commande est une LISTE d'arguments, aucun texte libre
    n'est interprété ;
  * les textes passés à AppleScript sont échappés (guillemets, barres obliques) ;
  * ouvrir un fichier = l'appli associée par le système, jamais l'exécution d'un script.
"""
import os
import platform
import plistlib
import re
import shlex
import shutil
import subprocess
import sys
import threading
import unicodedata

# Le système courant. Les tests peuvent le changer (happy_os.SYSTEME = "linux").
if sys.platform.startswith("win"):
    SYSTEME = "windows"
elif sys.platform == "darwin":
    SYSTEME = "macos"
else:
    SYSTEME = "linux"

if SYSTEME == "macos":
    # Python cherche le nom de 127.0.0.1 à l'ouverture de chaque serveur local, sans s'en servir : sur certains Mac, c'est 35 s d'attente.
    import http.server
    import socketserver

    def _ouvrir_sans_nom(serveur):
        socketserver.TCPServer.server_bind(serveur)
        serveur.server_name, serveur.server_port = serveur.server_address[:2]
    http.server.HTTPServer.server_bind = _ouvrir_sans_nom

NOMS = {"windows": "Windows", "macos": "macOS", "linux": "Linux"}


def nom_systeme() -> str:
    return NOMS.get(SYSTEME, SYSTEME)


def windows() -> bool:
    return SYSTEME == "windows"


def macos() -> bool:
    return SYSTEME == "macos"


def linux() -> bool:
    return SYSTEME == "linux"


# ============================================================
# L'APPLI À TÉLÉCHARGER (.dmg sous macOS, .AppImage sous Linux : construire_app.py)
# ============================================================
# Le nom de chaque fichier publié dans happy_release : le même ici, dans la fabrication, les README et le site.
FICHIERS_APPLI = {"macos-arm64": "HAPPY-Mac-Apple-Silicon.dmg", "macos-x86_64": "HAPPY-Mac-Intel.dmg",
                  "linux-x86_64": "HAPPY-Linux-x86_64.AppImage"}


def fichier_appli() -> str:
    """Le nom du fichier à télécharger pour ce PC, ou "" (Windows a son installeur ; autre processeur : pas d'appli)."""
    machine = platform.machine().lower()
    return FICHIERS_APPLI.get(SYSTEME + "-" + {"aarch64": "arm64", "amd64": "x86_64"}.get(machine, machine), "")


def executable() -> str:
    """Ce qu'il faut lancer pour rouvrir HAPPY. Une AppImage s'ouvre dans un dossier temporaire différent à chaque fois :
    seul le chemin du fichier .AppImage reste valable."""
    return os.environ.get("APPIMAGE") or sys.executable


def preparer_appli():
    """À appeler en premier. Dans l'appli fabriquée, l'environnement n'est pas celui d'un terminal :
      * Linux : les programmes du système (xdg-open, paplay…) ne doivent pas charger les bibliothèques de HAPPY ;
      * macOS : le Finder ne donne pas les dossiers de Homebrew ;
      * les deux : les certificats de la machine qui a fabriqué l'appli n'existent pas ici, on prend ceux de certifi."""
    if windows() or not getattr(sys, "frozen", False):
        return
    if linux():
        avant = os.environ.pop("LD_LIBRARY_PATH_ORIG", None)
        if avant:
            os.environ["LD_LIBRARY_PATH"] = avant
        else:
            os.environ.pop("LD_LIBRARY_PATH", None)
        # Ubuntu 23.10 et plus récents interdisent aux applis téléchargées le bac à sable de Chromium, et la fenêtre se ferme
        # aussitôt. On ne s'en passe que là : la fenêtre n'affiche que la page de HAPPY, servie par ce PC.
        try:
            with open("/proc/sys/kernel/apparmor_restrict_unprivileged_userns", encoding="ascii") as f:
                interdit = f.read().strip() == "1"
        except OSError:
            interdit = False
        if interdit:
            os.environ.setdefault("QTWEBENGINE_DISABLE_SANDBOX", "1")
    if macos():
        chemins = os.environ.get("PATH", "/usr/bin:/bin:/usr/sbin:/sbin").split(":")
        os.environ["PATH"] = ":".join(chemins + [c for c in ("/opt/homebrew/bin", "/usr/local/bin") if c not in chemins])
    try:
        import certifi
        os.environ.setdefault("SSL_CERT_FILE", certifi.where())
    except Exception:
        pass


# ============================================================
# EXÉCUTION DES COMMANDES (remplaçable par les tests)
# ============================================================
def _executer(args, timeout=10, attendre=True):
    """Lance une commande (liste d'arguments, jamais de shell). Renvoie (code, sortie)."""
    if attendre:
        r = subprocess.run(args, capture_output=True, text=True, timeout=timeout,
                           encoding="utf-8", errors="replace")
        return r.returncode, (r.stdout or "").strip()
    subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                     start_new_session=True)
    return 0, ""


def _quel(outil: str):
    """Chemin d'un outil du système, ou None. Remplaçable par les tests."""
    return shutil.which(outil)


def _lancer(args, timeout=10, attendre=True):
    """Comme _executer, mais renvoie (False, raison) si l'outil manque ou échoue."""
    if not _quel(args[0]):
        return False, f"outil « {args[0]} » absent"
    try:
        code, sortie = _executer(args, timeout=timeout, attendre=attendre)
    except Exception as e:                     # délai dépassé, droits…
        return False, str(e)
    return code == 0, sortie


def _premier(*outils):
    for o in outils:
        if _quel(o):
            return o
    return None


def _applescript_texte(texte: str) -> str:
    """Texte sûr entre guillemets AppleScript."""
    return '"' + str(texte).replace("\\", "\\\\").replace('"', '\\"') + '"'


def _osascript(script: str, timeout=10):
    return _lancer(["osascript", "-e", script], timeout=timeout)


def _norm(texte) -> str:
    s = unicodedata.normalize("NFD", str(texte).lower())
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    return re.sub(r"['’`]", " ", s).strip()


# ============================================================
# OUVRIR UN FICHIER, UN DOSSIER, UN LIEN
# ============================================================
# Ce que l'IA peut ouvrir par son nom : une liste de types SÛRS (tout le reste est refusé, même un type encore inconnu).
_EXT_SURES = set("""
.pdf .txt .md .markdown .log .rtf .csv .tsv .json .xml .yaml .yml .ini .toml .tex .srt .vtt .ics .vcf .eml .epub
.doc .docx .dotx .odt .xls .xlsx .xltx .ods .ppt .pptx .ppsx .potx .odp .odg .pages .numbers .key .vsdx .drawio
.png .jpg .jpeg .jfif .gif .webp .bmp .tif .tiff .heic .heif .avif .ico .psd .xcf .ai .raw .cr2 .cr3 .nef .arw .dng
.mp3 .wav .flac .ogg .oga .opus .m4a .aac .wma .aif .aiff .mid .midi .m3u .m3u8
.mp4 .mkv .avi .mov .wmv .webm .m4v .mpg .mpeg .3gp .flv .ts
.zip .7z .rar .tar .gz
.c .h .cpp .hpp .cs .java .kt .go .rs .php .sql .css .scss .jsx .tsx
.stl .obj .3mf .glb .gltf .step .stp .dxf .dwg .pkt .ttf .otf
""".split())
# Peuvent faire tourner du code en s'ouvrant, mais servent souvent : ton « oui » d'abord quand c'est l'IA qui le demande.
_EXT_A_CONFIRMER = {".html", ".htm", ".xhtml", ".svg", ".docm", ".dotm", ".xlsm", ".xltm", ".xlsb", ".pptm", ".ppsm",
                    ".ipynb", ".sln", ".one", ".blend"}


def ouverture(chemin: str) -> str:
    """« oui » (document sûr), « demander » (peut faire tourner du code) ou « non » (programme, script, type inconnu)."""
    nom = os.path.basename(str(chemin or "")).rstrip(". ").lower()     # Windows ignore les points et espaces de fin
    if ":" in nom or any(0x202a <= ord(c) <= 0x202e or 0x2066 <= ord(c) <= 0x2069 for c in nom):
        return "non"                               # flux caché de Windows, ou nom écrit à l'envers pour tromper l'œil
    ext = os.path.splitext(nom)[1]
    return "oui" if ext in _EXT_SURES else "demander" if ext in _EXT_A_CONFIRMER else "non"


def montrer(chemin: str) -> bool:
    """Montre le fichier dans son dossier, sans l'ouvrir."""
    try:
        if windows():
            subprocess.Popen(["explorer", "/select,", os.path.normpath(chemin)])
            return True
        return ouvrir(os.path.dirname(os.path.abspath(chemin)))
    except Exception:
        return False


def refus_ouverture(chemin: str) -> str:
    """Phrase dite quand un fichier n'est pas ouvert par son nom ; son dossier est montré à la place."""
    vu = montrer(chemin)
    nom = os.path.basename(chemin)
    if not vu:
        return f"« {nom} » n'est pas un document sûr (programme, script ou type inconnu) : je ne l'ouvre pas automatiquement."
    return (f"« {nom} » n'est pas un document sûr (programme, script ou type inconnu) : je ne l'ouvre pas automatiquement. "
            "Je te montre son dossier : ouvre-le toi-même si tu lui fais confiance.")


def ouvrir(chemin: str) -> bool:
    """Ouvre un fichier, un dossier ou une URL avec l'application associée. Lève OSError en cas d'échec
    (même contrat que os.startfile, que les modules utilisaient)."""
    if windows():
        os.startfile(chemin)                   # noqa: S606 -- chemin vérifié par l'appelant
        return True
    outil = "open" if macos() else _premier("xdg-open", "gio")
    if not outil:
        raise OSError("Installe « xdg-utils » pour ouvrir les fichiers (sudo apt install xdg-utils).")
    args = [outil, "open", chemin] if outil == "gio" else [outil, chemin]
    ok, raison = _lancer(args, attendre=False)
    if not ok:
        raise OSError(raison)
    return True


def ouvrir_reduit(chemin: str) -> bool:
    """Comme ouvrir(), en demandant à l'application de démarrer réduite (Windows)."""
    if windows():
        os.startfile(chemin, show_cmd=7)       # noqa: S606 -- adresse fixée par HAPPY
        return True
    return ouvrir(chemin)


_XDG = {"Desktop": "XDG_DESKTOP_DIR", "Documents": "XDG_DOCUMENTS_DIR", "Downloads": "XDG_DOWNLOAD_DIR",
        "Pictures": "XDG_PICTURES_DIR", "Music": "XDG_MUSIC_DIR", "Videos": "XDG_VIDEOS_DIR"}


def dossier_utilisateur(nom_anglais: str) -> str:
    """Chemin réel d'un dossier courant (« Desktop », « Downloads »…). Sous Linux en français, ils
    s'appellent souvent Bureau, Téléchargements, Images : on lit ~/.config/user-dirs.dirs."""
    maison = os.path.expanduser("~")
    defaut = os.path.join(maison, nom_anglais)
    if not linux() or nom_anglais not in _XDG:
        return defaut
    config = os.environ.get("XDG_CONFIG_HOME") or os.path.join(maison, ".config")
    try:
        with open(os.path.join(config, "user-dirs.dirs"), "r", encoding="utf-8") as f:
            for ligne in f:
                m = re.match(r'\s*' + _XDG[nom_anglais] + r'\s*=\s*"(.*)"', ligne)
                if m:
                    chemin = m.group(1).replace("$HOME", maison)
                    if os.path.isabs(chemin) and os.path.normpath(chemin) != os.path.normpath(maison):
                        return chemin
    except OSError:
        pass
    return defaut


# ============================================================
# APPLICATIONS INSTALLÉES
# ============================================================
# Les noms français que HAPPY connaît déjà (happy.APPLICATIONS), et ce qu'ils deviennent ailleurs.
APPS_COURANTES = {
    "macos": {
        "bloc-notes": ["TextEdit"], "notepad": ["TextEdit"], "calculatrice": ["Calculator"],
        "explorateur": ["Finder"], "finder": ["Finder"], "cmd": ["Terminal"], "terminal": ["Terminal", "iTerm"],
        "paint": ["Preview"], "parametres": ["System Settings", "System Preferences"],
        "reglages": ["System Settings", "System Preferences"],
        "gestionnaire des taches": ["Activity Monitor"], "moniteur d activite": ["Activity Monitor"],
        "navigateur": ["Safari"], "musique": ["Music"], "mail": ["Mail"], "calendrier": ["Calendar"],
    },
    "linux": {
        "bloc-notes": ["gnome-text-editor", "gedit", "kate", "kwrite", "mousepad", "xed", "pluma"],
        "notepad": ["gnome-text-editor", "gedit", "kate", "kwrite", "mousepad", "xed", "pluma"],
        "calculatrice": ["gnome-calculator", "kcalc", "galculator", "qalculate-gtk", "mate-calc"],
        "explorateur": ["nautilus", "dolphin", "thunar", "nemo", "pcmanfm", "caja"],
        "fichiers": ["nautilus", "dolphin", "thunar", "nemo", "pcmanfm", "caja"],
        "cmd": ["gnome-terminal", "konsole", "xfce4-terminal", "kitty", "alacritty", "xterm"],
        "terminal": ["gnome-terminal", "konsole", "xfce4-terminal", "kitty", "alacritty", "xterm"],
        "paint": ["pinta", "kolourpaint", "drawing", "gimp"],
        "parametres": ["gnome-control-center", "systemsettings", "xfce4-settings-manager"],
        "reglages": ["gnome-control-center", "systemsettings", "xfce4-settings-manager"],
        "gestionnaire des taches": ["gnome-system-monitor", "plasma-systemmonitor", "ksysguard", "xfce4-taskmanager"],
    },
}


def _dossiers_applis_mac():
    maison = os.path.expanduser("~")
    return ["/Applications", "/Applications/Utilities", "/System/Applications",
            "/System/Applications/Utilities", os.path.join(maison, "Applications")]


def _dossiers_desktop_linux():
    maison = os.path.expanduser("~")
    donnees = os.environ.get("XDG_DATA_HOME") or os.path.join(maison, ".local", "share")
    autres = (os.environ.get("XDG_DATA_DIRS") or "/usr/local/share:/usr/share").split(":")
    bases = [donnees] + autres + ["/var/lib/flatpak/exports/share",
                                  os.path.join(donnees, "flatpak", "exports", "share"),
                                  "/var/lib/snapd/desktop"]
    vus, sortie = set(), []
    for b in bases:
        d = os.path.join(b, "applications")
        if b and d not in vus:
            vus.add(d)
            sortie.append(d)
    return sortie


def _lire_desktop(chemin: str):
    """(nom affiché, Exec) d'un fichier .desktop, ou None s'il est caché / pas une application."""
    nom = nom_fr = exe = None
    type_ok, cache, section = True, False, False
    try:
        with open(chemin, "r", encoding="utf-8", errors="replace") as f:
            for ligne in f:
                ligne = ligne.strip()
                if ligne.startswith("["):
                    section = ligne == "[Desktop Entry]"
                    continue
                if not section or "=" not in ligne:
                    continue
                cle, val = ligne.split("=", 1)
                if cle == "Name":
                    nom = val
                elif cle in ("Name[fr]", "Name[fr_FR]") and not nom_fr:
                    nom_fr = val
                elif cle == "Exec":
                    exe = val
                elif cle == "Type":
                    type_ok = val == "Application"
                elif cle in ("NoDisplay", "Hidden") and val.lower() == "true":
                    cache = True
    except OSError:
        return None
    if cache or not type_ok or not (nom or nom_fr):
        return None
    return (nom_fr or nom), exe


def applications_installees():
    """[(nom, nom_normalisé, type, cible)], comme l'index de happy_pc sous Windows.
    type : « app_mac » (chemin d'un .app) ou « desktop » (identifiant d'un .desktop)."""
    apps, vus = [], set()
    if macos():
        for base in _dossiers_applis_mac():
            try:
                noms = os.listdir(base)
            except OSError:
                continue
            for f in sorted(noms):
                if f.endswith(".app"):
                    nom = f[:-4]
                    if _norm(nom) not in vus:
                        vus.add(_norm(nom))
                        apps.append((nom, _norm(nom), "app_mac", os.path.join(base, f)))
    elif linux():
        for base in _dossiers_desktop_linux():
            try:
                noms = os.listdir(base)
            except OSError:
                continue
            for f in sorted(noms):
                if not f.endswith(".desktop"):
                    continue
                lu = _lire_desktop(os.path.join(base, f))
                if lu and _norm(lu[0]) not in vus:
                    vus.add(_norm(lu[0]))
                    apps.append((lu[0], _norm(lu[0]), "desktop", os.path.join(base, f)))
    return apps


def _exec_desktop(ligne: str):
    """La commande d'un champ Exec=, sans les codes %f %u… (liste d'arguments, pas de shell)."""
    try:
        morceaux = shlex.split(ligne or "")
    except ValueError:
        return []
    return [m for m in morceaux if not re.fullmatch(r"%[a-zA-Z]", m)]


def lancer_cible(type_: str, cible: str) -> bool:
    """Lance une application trouvée par applications_installees(). Lève OSError en cas d'échec."""
    if type_ == "app_mac":
        ok, raison = _lancer(["open", "-a", cible], attendre=False)
    elif type_ == "desktop":
        ident = os.path.basename(cible)[:-len(".desktop")]
        if _quel("gtk-launch"):
            ok, raison = _lancer(["gtk-launch", ident], attendre=False)
        else:
            lu = _lire_desktop(cible)
            args = _exec_desktop(lu[1] if lu else "")
            if not args:
                raise OSError("commande de lancement introuvable")
            ok, raison = _lancer(args, attendre=False)
    else:
        raise OSError(f"type d'application inconnu : {type_}")
    if not ok:
        raise OSError(raison)
    return True


def lancer_app_courante(nom_fr: str):
    """« calculatrice » -> l'appli équivalente du système. Renvoie le nom lancé, ou None."""
    candidats = APPS_COURANTES.get(SYSTEME, {}).get(_norm(nom_fr), [])
    for c in candidats:
        if macos():
            if any(os.path.isdir(os.path.join(b, c + ".app")) for b in _dossiers_applis_mac()):
                ok, _ = _lancer(["open", "-a", c], attendre=False)
                if ok:
                    return c
        elif linux() and _quel(c):
            ok, _ = _lancer([c], attendre=False)
            if ok:
                return c
    return None


def quitter_app(nom: str) -> bool:
    """macOS : demande poliment à une appli de se fermer (comme Cmd+Q)."""
    if not macos():
        return False
    ok, _ = _osascript(f"tell application {_applescript_texte(nom)} to quit")
    return ok


# ============================================================
# FENÊTRES (Linux : wmctrl / xdotool sous X11 ; macOS : System Events)
# ============================================================
def fenetres():
    """[(identifiant, titre, pid, nom_processus)], de la plus récente à la plus ancienne si possible."""
    sortie = []
    if linux():
        ok, txt = _lancer(["wmctrl", "-lp"])
        if not ok:
            return []
        for ligne in txt.splitlines():
            parties = ligne.split(None, 4)
            if len(parties) < 5:
                continue
            ident, bureau, pid, _hote, titre = parties
            if bureau == "-1":                 # barres, panneaux, fonds d'écran
                continue
            try:
                pid = int(pid)
            except ValueError:
                pid = 0
            sortie.append((ident, titre.strip(), pid, _nom_processus(pid)))
        sortie.reverse()                       # wmctrl liste de la plus ancienne à la plus récente
    elif macos():
        script = ('set out to ""\n'
                  'tell application "System Events"\n'
                  '  repeat with p in (every process whose background only is false)\n'
                  '    set n to name of p\n'
                  '    set i to unix id of p\n'
                  '    try\n'
                  '      repeat with w in windows of p\n'
                  '        set out to out & i & tab & n & tab & (name of w) & linefeed\n'
                  '      end repeat\n'
                  '    end try\n'
                  '  end repeat\n'
                  'end tell\n'
                  'return out')
        ok, txt = _osascript(script, timeout=15)
        if not ok:
            return []
        for ligne in txt.splitlines():
            parties = ligne.split("\t")
            if len(parties) == 3 and parties[2].strip():
                try:
                    pid = int(parties[0])
                except ValueError:
                    pid = 0
                sortie.append((parties[1], parties[2].strip(), pid, parties[1]))
    return sortie


def _nom_processus(pid: int) -> str:
    try:
        import psutil
        return psutil.Process(pid).name()
    except Exception:
        return ""


def action_fenetre(action: str, ident) -> bool:
    """action : premier_plan, minimiser, maximiser, fermer. `ident` vient de fenetres()."""
    if linux():
        if action == "premier_plan":
            return _lancer(["wmctrl", "-ia", ident])[0]
        if action == "fermer":
            return _lancer(["wmctrl", "-ic", ident])[0]
        if action == "maximiser":
            return _lancer(["wmctrl", "-ir", ident, "-b", "add,maximized_vert,maximized_horz"])[0]
        if action == "minimiser":
            return _lancer(["xdotool", "windowminimize", str(int(ident, 16))])[0]
        return False
    if macos():
        app = _applescript_texte(ident)
        if action == "premier_plan":
            return _osascript(f"tell application {app} to activate")[0]
        if action == "fermer":
            return quitter_app(ident)
        if action == "minimiser":
            return _osascript(f'tell application "System Events" to tell process {app} to '
                              'set value of attribute "AXMinimized" of every window to true')[0]
        if action == "maximiser":
            return _osascript(f'tell application "System Events" to tell process {app} to '
                              'set value of attribute "AXFullScreen" of window 1 to true')[0]
    return False


def afficher_bureau() -> bool:
    if linux():
        return _lancer(["wmctrl", "-k", "on"])[0] or _lancer(["xdotool", "key", "super+d"])[0]
    if macos():                                # F11 / Mission Control « afficher le bureau »
        return _osascript('tell application "System Events" to key code 103')[0]
    return False


def fenetre_active():
    """(titre, nom_processus) de la fenêtre au premier plan, ou None."""
    if linux():
        ok, titre = _lancer(["xdotool", "getactivewindow", "getwindowname"])
        if not ok:
            return None
        ok2, pid = _lancer(["xdotool", "getactivewindow", "getwindowpid"])
        try:
            proc = _nom_processus(int(pid)) if ok2 else ""
        except ValueError:
            proc = ""
        return titre, proc
    if macos():
        ok, txt = _osascript('tell application "System Events"\n'
                             '  set p to first process whose frontmost is true\n'
                             '  set t to ""\n'
                             '  try\n    set t to name of front window of p\n  end try\n'
                             '  return (name of p) & tab & t\n'
                             'end tell')
        if not ok or "\t" not in txt:
            return None
        proc, titre = txt.split("\t", 1)
        return (titre or proc), proc
    return None


def inactivite():
    """Secondes depuis le dernier geste clavier / souris, ou None si le système ne le dit pas."""
    try:
        if linux():
            ok, ms = _lancer(["xprintidle"])
            return int(ms) / 1000.0 if ok else None
        if macos():
            ok, txt = _lancer(["ioreg", "-c", "IOHIDSystem", "-d", "4"])
            m = re.search(r'"HIDIdleTime"\s*=\s*(\d+)', txt or "") if ok else None
            return int(m.group(1)) / 1e9 if m else None
    except (ValueError, TypeError):
        pass
    return None


def inactivite_secondes() -> float:
    """Secondes depuis le dernier geste clavier / souris (0 si inconnu)."""
    return inactivite() or 0.0


_entrees = {"compteur": 0, "inactif": None}


def compteur_entrees() -> int:
    """Un nombre qui change à chaque fois que quelqu'un touche le clavier ou la souris (0 si inconnu).
    Même usage que GetLastInputInfo sous Windows (happy_securite compare deux valeurs)."""
    inactif = inactivite()
    if inactif is None:
        return 0
    precedent = _entrees["inactif"]
    if precedent is not None and inactif + 0.5 < precedent:      # le temps d'inactivité est reparti de zéro
        _entrees["compteur"] += 1
    _entrees["inactif"] = inactif
    return _entrees["compteur"] + 1


def session_verrouillee() -> bool:
    """Vrai si l'écran de verrouillage est affiché."""
    if linux():
        session = os.environ.get("XDG_SESSION_ID")
        args = ["loginctl", "show-session", session, "-p", "LockedHint"] if session else None
        if args:
            ok, txt = _lancer(args)
            return ok and txt.strip().lower().endswith("=yes")
        return False
    if macos():
        ok, txt = _lancer(["ioreg", "-n", "Root", "-d1"])
        return ok and re.search(r'"CGSSessionScreenIsLocked"\s*=\s*Yes', txt or "") is not None
    return False


# ============================================================
# MÉDIAS
# ============================================================
_PLAYERCTL = {"play_pause": "play-pause", "suivant": "next", "precedent": "previous", "stop": "stop"}
_APPLESCRIPT_MEDIA = {"play_pause": "playpause", "suivant": "next track", "precedent": "previous track",
                      "stop": "pause"}


def media(cle: str):
    """cle : play_pause, suivant, precedent, stop. Renvoie (ok, message d'échec)."""
    if linux():
        if _quel("playerctl"):
            ok, _ = _lancer(["playerctl", _PLAYERCTL[cle]])
            return (True, "") if ok else (False, "Aucun lecteur de musique ou de vidéo n'est ouvert.")
        touche = {"play_pause": "XF86AudioPlay", "suivant": "XF86AudioNext",
                  "precedent": "XF86AudioPrev", "stop": "XF86AudioStop"}[cle]
        if _lancer(["xdotool", "key", touche])[0]:
            return True, ""
        return False, "Installe « playerctl » pour piloter la musique (sudo apt install playerctl)."
    if macos():
        for appli in ("Spotify", "Music"):
            ok, actif = _osascript(f'application {_applescript_texte(appli)} is running')
            if ok and actif.strip() == "true":
                if _osascript(f"tell application {_applescript_texte(appli)} to {_APPLESCRIPT_MEDIA[cle]}")[0]:
                    return True, ""
        return False, "Aucun lecteur (Musique ou Spotify) n'est ouvert."
    return False, "Système non pris en charge."


# ============================================================
# VOLUME
# ============================================================
def volume_lire():
    """Volume de la sortie son en % (0-100), ou None si inconnu."""
    if macos():
        ok, txt = _osascript("output volume of (get volume settings)")
        try:
            return int(txt) if ok else None
        except ValueError:
            return None
    if linux():
        if _quel("wpctl"):
            ok, txt = _lancer(["wpctl", "get-volume", "@DEFAULT_AUDIO_SINK@"])
            m = re.search(r"([\d.]+)", txt or "") if ok else None
            if m:
                return round(float(m.group(1)) * 100)
        if _quel("pactl"):
            ok, txt = _lancer(["pactl", "get-sink-volume", "@DEFAULT_SINK@"])
            m = re.search(r"(\d+)%", txt or "") if ok else None
            if m:
                return int(m.group(1))
        if _quel("amixer"):
            ok, txt = _lancer(["amixer", "get", "Master"])
            m = re.search(r"\[(\d+)%\]", txt or "") if ok else None
            if m:
                return int(m.group(1))
    return None


def volume_regler(niveau: int) -> bool:
    n = max(0, min(100, int(niveau)))
    if macos():
        return _osascript(f"set volume output volume {n} without output muted")[0]
    if linux():
        if _quel("wpctl"):
            _lancer(["wpctl", "set-mute", "@DEFAULT_AUDIO_SINK@", "0"])
            return _lancer(["wpctl", "set-volume", "@DEFAULT_AUDIO_SINK@", f"{n / 100:.2f}"])[0]
        if _quel("pactl"):
            _lancer(["pactl", "set-sink-mute", "@DEFAULT_SINK@", "0"])
            return _lancer(["pactl", "set-sink-volume", "@DEFAULT_SINK@", f"{n}%"])[0]
        if _quel("amixer"):
            return _lancer(["amixer", "-q", "set", "Master", f"{n}%", "unmute"])[0]
    return False


def volume_muet(couper: bool) -> bool:
    if macos():
        return _osascript("set volume with output muted" if couper else "set volume without output muted")[0]
    if linux():
        v = "1" if couper else "0"
        if _quel("wpctl"):
            return _lancer(["wpctl", "set-mute", "@DEFAULT_AUDIO_SINK@", v])[0]
        if _quel("pactl"):
            return _lancer(["pactl", "set-sink-mute", "@DEFAULT_SINK@", v])[0]
        if _quel("amixer"):
            return _lancer(["amixer", "-q", "set", "Master", "mute" if couper else "unmute"])[0]
    return False


def conseil_volume() -> str:
    if linux():
        return "Installe « wireplumber », « pulseaudio-utils » ou « alsa-utils » pour régler le son."
    return "Le réglage du son a échoué."


# ============================================================
# LUMINOSITÉ (en plus de screen_brightness_control, qui marche aussi sous Linux)
# ============================================================
def luminosite_lire():
    if linux() and _quel("brightnessctl"):
        ok, txt = _lancer(["brightnessctl", "-m"])         # intel_backlight,backlight,400,40%,1000
        m = re.search(r",(\d+)%,", txt or "") if ok else None
        return int(m.group(1)) if m else None
    if macos() and _quel("brightness"):
        ok, txt = _lancer(["brightness", "-l"])
        m = re.search(r"brightness\s+([\d.]+)", txt or "") if ok else None
        return round(float(m.group(1)) * 100) if m else None
    return None


def luminosite_regler(niveau: int) -> bool:
    n = max(0, min(100, int(niveau)))
    if linux() and _quel("brightnessctl"):
        return _lancer(["brightnessctl", "-q", "set", f"{n}%"])[0]
    if macos() and _quel("brightness"):
        return _lancer(["brightness", f"{n / 100:.2f}"])[0]
    return False


def conseil_luminosite() -> str:
    if linux():
        return "Installe « brightnessctl » (sudo apt install brightnessctl) pour régler la luminosité."
    if macos():
        return "Installe l'outil « brightness » (brew install brightness) pour régler la luminosité."
    return ""


# ============================================================
# ALIMENTATION ET SESSION
# ============================================================
# Les commandes ne partent qu'après le « oui » de l'utilisateur (vérifié par happy_pc / happy_routines).
# Sous Windows, « shutdown /t 30 » laisse 30 s pour annuler ; ici, HAPPY tient lui-même ce délai.
_programme = {"minuteur": None, "action": None}
_verrou = threading.Lock()


def _commande_alim(action: str):
    if macos():
        return {
            "eteindre": ["osascript", "-e", 'tell application "System Events" to shut down'],
            "redemarrer": ["osascript", "-e", 'tell application "System Events" to restart'],
            "veille": ["pmset", "sleepnow"],
            "deconnexion": ["osascript", "-e", 'tell application "System Events" to log out'],
        }.get(action)
    if linux():
        if action == "deconnexion":
            session = os.environ.get("XDG_SESSION_ID")
            return ["loginctl", "terminate-session", session] if session else None
        return {"eteindre": ["systemctl", "poweroff"], "redemarrer": ["systemctl", "reboot"],
                "veille": ["systemctl", "suspend"], "hibernation": ["systemctl", "hibernate"]}.get(action)
    return None


def alimentation_possible(action: str) -> bool:
    commande = _commande_alim(action)
    return bool(commande and _quel(commande[0]))


def pourquoi_pas_alimentation(action: str, libelle: str) -> str:
    commande = _commande_alim(action)
    if commande:
        return f"Je ne peux pas {libelle} : l'outil « {commande[0]} » manque sur ce {nom_systeme()}."
    return f"Je ne peux pas {libelle} sous {nom_systeme()}."


def alimentation(action: str, delai: int = 0):
    """Exécute (ou programme dans `delai` secondes, annulable) : eteindre, redemarrer, veille,
    hibernation, deconnexion. Renvoie (ok, message d'échec)."""
    commande = _commande_alim(action)
    if not commande:
        return False, f"« {action} » n'existe pas sous {nom_systeme()}."
    if not _quel(commande[0]):
        return False, f"L'outil « {commande[0]} » est absent de ce {nom_systeme()}."

    def partir():
        with _verrou:
            _programme.update(minuteur=None, action=None)
        try:
            _executer(commande, attendre=False)
        except Exception:
            pass

    with _verrou:
        if _programme["minuteur"] is not None:
            _programme["minuteur"].cancel()
        if delai and delai > 0:
            t = threading.Timer(delai, partir)
            t.daemon = True
            _programme.update(minuteur=t, action=action)
            t.start()
            return True, ""
    try:
        _executer(commande, attendre=False)
    except Exception as e:
        return False, str(e)
    return True, ""


def annuler_alimentation() -> bool:
    """Annule une extinction / un redémarrage programmé par HAPPY. True s'il y en avait un."""
    with _verrou:
        t = _programme["minuteur"]
        _programme.update(minuteur=None, action=None)
    if t is not None:
        t.cancel()
        return True
    return False


def alimentation_programmee():
    return _programme["action"]


def verrouiller() -> bool:
    """Verrouille la session (écran de connexion)."""
    if windows():
        import ctypes
        return bool(ctypes.windll.user32.LockWorkStation())
    if macos():
        # Ctrl+Cmd+Q : raccourci officiel « Verrouiller l'écran »
        return _osascript('tell application "System Events" to keystroke "q" using {control down, command down}')[0]
    if linux():
        session = os.environ.get("XDG_SESSION_ID")
        if session and _lancer(["loginctl", "lock-session", session])[0]:
            return True
        for args in (["loginctl", "lock-session"], ["xdg-screensaver", "lock"],
                     ["gnome-screensaver-command", "-l"], ["xscreensaver-command", "-lock"]):
            if _lancer(args)[0]:
                return True
    return False


# ============================================================
# NOTIFICATIONS, SON, BOÎTE D'ERREUR
# ============================================================
def notifier(message: str, titre: str = "H.A.P.P.Y.") -> bool:
    message, titre = str(message)[:240], str(titre)[:80]
    if macos():
        return _osascript(f"display notification {_applescript_texte(message)} "
                          f"with title {_applescript_texte(titre)}")[0]
    if linux():
        return _lancer(["notify-send", "-a", "HAPPY", titre, message])[0]
    return False


def lecteur_audio(chemin: str):
    """La commande qui joue ce fichier avec le lecteur du système, ou None s'il n'y en a pas.
    .wav partout ; .mp3 seulement là où le lecteur sait le lire (afplay, pw-play / paplay récents)."""
    wav = chemin.lower().endswith(".wav")
    if macos():
        return ["afplay", chemin] if _quel("afplay") else None
    if linux():
        for outil in ("pw-play", "paplay", "aplay"):
            if _quel(outil) and (wav or outil == "pw-play"):
                return [outil, "-q", chemin] if outil == "aplay" else [outil, chemin]
    return None


def jouer_wav(chemin: str, attendre: bool = True) -> bool:
    """Joue un .wav avec le lecteur du système. Renvoie False si aucun lecteur n'est là."""
    if macos():
        lecteur = ["afplay", chemin]
    else:
        outil = _premier("pw-play", "paplay", "aplay")
        if not outil:
            return False
        lecteur = [outil, "-q", chemin] if outil == "aplay" else [outil, chemin]
    try:
        if attendre:
            _executer(lecteur, timeout=600)
        else:
            _executer(lecteur, attendre=False)
        return True
    except Exception:
        return False


def arreter_sons():
    """Coupe un son joué par jouer_wav (le bouton « stop » de HAPPY)."""
    try:
        import psutil
        moi = os.getpid()
        for p in psutil.Process(moi).children(recursive=True):
            if p.name() in ("afplay", "pw-play", "paplay", "aplay"):
                p.terminate()
    except Exception:
        pass


def message_erreur(message: str, titre: str = "HAPPY"):
    """Boîte d'erreur au démarrage (quand l'interface n'a pas pu s'ouvrir)."""
    try:
        if windows():
            import ctypes
            ctypes.windll.user32.MessageBoxW(0, message, titre, 0x10)
        elif macos():
            _osascript(f"display alert {_applescript_texte(titre)} message {_applescript_texte(message)} "
                       "as critical", timeout=600)
        elif linux():
            outil = _premier("zenity", "kdialog")
            if outil == "zenity":
                _lancer(["zenity", "--error", "--title", titre, "--text", message], timeout=600)
            elif outil == "kdialog":
                _lancer(["kdialog", "--title", titre, "--error", message], timeout=600)
            else:
                notifier(message, titre)
    except Exception:
        pass
    try:
        sys.stderr.write(f"{titre} : {message}\n")
    except Exception:
        pass


# ============================================================
# DÉMARRAGE AVEC LA SESSION
# ============================================================
ID_MAC = "fr.happy.assistant"


def _chemin_autostart():
    maison = os.path.expanduser("~")
    if macos():
        return os.path.join(maison, "Library", "LaunchAgents", ID_MAC + ".plist")
    if linux():
        config = os.environ.get("XDG_CONFIG_HOME") or os.path.join(maison, ".config")
        return os.path.join(config, "autostart", "happy.desktop")
    return None


def demarrage_actif() -> bool:
    chemin = _chemin_autostart()
    return bool(chemin and os.path.isfile(chemin))


def definir_demarrage(actif: bool, commande: list) -> bool:
    """commande : liste d'arguments (python, script, --reduit)."""
    chemin = _chemin_autostart()
    if not chemin:
        return False
    try:
        if not actif:
            if os.path.isfile(chemin):
                os.remove(chemin)
            return True
        os.makedirs(os.path.dirname(chemin), exist_ok=True)
        if macos():
            with open(chemin, "wb") as f:
                plistlib.dump({"Label": ID_MAC, "ProgramArguments": list(commande),
                               "RunAtLoad": True, "ProcessType": "Interactive"}, f)
        else:
            ligne = " ".join(shlex.quote(a) for a in commande)
            with open(chemin, "w", encoding="utf-8") as f:
                f.write("[Desktop Entry]\nType=Application\nName=H.A.P.P.Y.\n"
                        "Comment=Assistant personnel HAPPY\n"
                        f"Exec={ligne}\nX-GNOME-Autostart-enabled=true\nTerminal=false\n")
        return True
    except OSError:
        return False


# ============================================================
# RÉSUMÉ (diagnostic, page Réglages)
# ============================================================
_OUTILS_UTILES = {
    "linux": [("xdg-open", "ouvrir fichiers et liens", "xdg-utils"),
              ("wpctl", "volume (PipeWire)", "wireplumber"),
              ("pactl", "volume (PulseAudio)", "pulseaudio-utils"),
              ("playerctl", "musique : pause, suivant", "playerctl"),
              ("brightnessctl", "luminosité", "brightnessctl"),
              ("wmctrl", "fenêtres", "wmctrl"),
              ("xdotool", "fenêtre active, bureau", "xdotool"),
              ("xprintidle", "temps d'inactivité", "xprintidle"),
              ("notify-send", "notifications", "libnotify-bin"),
              ("paplay", "sons", "pulseaudio-utils"),
              ("espeak-ng", "voix de secours", "espeak-ng")],
    "macos": [("osascript", "volume, musique, fenêtres, notifications", "intégré"),
              ("afplay", "sons", "intégré"),
              ("brightness", "luminosité", "brew install brightness")],
}


def diagnostic() -> dict:
    """Ce qui marche sur ce système, et ce qu'il faudrait installer."""
    outils = []
    for outil, role, paquet in _OUTILS_UTILES.get(SYSTEME, []):
        outils.append({"outil": outil, "role": role, "paquet": paquet, "present": bool(_quel(outil))})
    return {"systeme": nom_systeme(), "outils": outils,
            "manquants": [o["paquet"] for o in outils if not o["present"]]}
