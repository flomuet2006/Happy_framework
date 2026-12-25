import os as _os
import re
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# Multiplateforme : HAPPY sous macOS et Linux (happy_os). Aucune commande réelle : le système est simulé, les commandes
# qui seraient lancées sont seulement notées. Le test passe pareil sous Windows, macOS et Linux.
import sys, os, time, plistlib
os.environ["HOME"] = os.path.abspath("home_multi_%d" % int(time.time())); os.makedirs(os.environ["HOME"], exist_ok=True)
os.environ["USERPROFILE"] = os.environ["HOME"]          # Windows lit USERPROFILE (et non HOME) pour « ~ »
os.environ["XDG_DATA_HOME"] = os.path.join(os.environ["HOME"], ".local", "share")
os.environ["XDG_DATA_DIRS"] = os.path.join(os.environ["HOME"], "systeme")
os.environ["XDG_CONFIG_HOME"] = os.path.join(os.environ["HOME"], ".config")
os.environ["XDG_SESSION_ID"] = "7"
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE", "JARVIS_SANS_BILAN"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE)
import happy as j
import happy_os as O
import happy_pc as P
import happy_systeme as S

j.parler = lambda *a, **k: None
P.WINDOWS = False                 # même sous Windows, on teste le chemin macOS / Linux
import threading
for _t in threading.enumerate():  # sous Windows, happy_pc indexe les vraies applis en fond : on attend la fin pour qu'il ne remplace pas l'index simulé
    if _t.name == "jarvis-index-apps":
        _t.join(120)
S.WINDOWS = False
LANCEES = []
OUTILS = set()
REPONSES = {}                     # début de commande -> (code, sortie)


def executer(args, timeout=10, attendre=True):
    LANCEES.append(" ".join(args))
    for debut, rep in REPONSES.items():
        if " ".join(args).startswith(debut):
            return rep
    return 0, ""


O._executer = executer
O._quel = lambda outil: ("/usr/bin/" + outil) if outil in OUTILS else None


def systeme(nom, outils, reponses=None):
    O.SYSTEME = nom
    OUTILS.clear(); OUTILS.update(outils)
    REPONSES.clear(); REPONSES.update(reponses or {})
    LANCEES.clear()


def montrer(titre, resultat):
    print(f"   {titre} -> {resultat}")
    for c in LANCEES:
        print("        $", c)
    LANCEES.clear()


print("=== 1) volume")
systeme("linux", {"wpctl"}, {"wpctl get-volume": (0, "Volume: 0.40")})
montrer("Linux (PipeWire) : règle à 65", P.regler_volume("regler", 65))
montrer("Linux : monte de 10", P.regler_volume("monter", 10))
montrer("Linux : coupe", P.regler_volume("couper"))
systeme("linux", {"pactl"}, {"pactl get-sink-volume": (0, "Volume: front-left: 26214 /  40% / -23,88 dB")})
montrer("Linux (PulseAudio) : baisse", P.regler_volume("baisser"))
systeme("linux", set())
montrer("Linux sans outil", P.regler_volume("regler", 30))
systeme("macos", {"osascript"}, {"osascript -e output volume": (0, "55")})
montrer("macOS : règle à 20", P.regler_volume("regler", 20))
montrer("macOS : monte", P.regler_volume("monter"))

print("\n=== 2) musique")
systeme("linux", {"playerctl"})
montrer("Linux : pause", P.controle_media("pause"))
montrer("Linux : suivant", P.controle_media("suivant"))
systeme("linux", {"playerctl"}, {"playerctl": (1, "No players found")})
montrer("Linux, aucun lecteur", P.controle_media("pause"))
systeme("macos", {"osascript"}, {'osascript -e application "Spotify" is running': (0, "true")})
montrer("macOS, Spotify ouvert : précédent", P.controle_media("precedent"))

print("\n=== 3) luminosité")
systeme("linux", {"brightnessctl"}, {"brightnessctl -m": (0, "intel_backlight,backlight,400,40%,1000")})
sys.modules["screen_brightness_control"] = None          # on teste le repli brightnessctl
montrer("Linux : à 70", P.regler_luminosite(70))
montrer("Linux : baisse de 15", P.regler_luminosite(relatif=-15))
systeme("macos", {"osascript"})
montrer("macOS sans l'outil brightness", P.regler_luminosite(50))

print("\n=== 4) applications")
apps = os.path.join(os.environ["XDG_DATA_HOME"], "applications")
os.makedirs(apps, exist_ok=True)
for ident, contenu in (("org.gnome.Calculator", "[Desktop Entry]\nType=Application\nName=Calculator\nName[fr]=Calculatrice\nExec=gnome-calculator\n"),
                       ("firefox", "[Desktop Entry]\nType=Application\nName=Firefox Web Browser\nName[fr]=Navigateur Web Firefox\nExec=firefox %u\n[Desktop Action new]\nName=Nouvelle fenêtre\nExec=firefox --new-window\n"),
                       ("cache", "[Desktop Entry]\nType=Application\nName=Outil caché\nNoDisplay=true\nExec=cache\n"),
                       ("code", "[Desktop Entry]\nType=Application\nName=Visual Studio Code\nExec=/usr/share/code/code --unity-launch %F\n")):
    with open(os.path.join(apps, ident + ".desktop"), "w", encoding="utf-8") as f:
        f.write(contenu)
systeme("linux", {"gtk-launch", "gnome-calculator"})
print("   index :", sorted(a[0] for a in O.applications_installees()))
P._index_apps["t"] = 0
montrer("Linux : « calculatrice » (nom connu)", P.lancer_application("calculatrice"))
montrer("Linux : « firefox »", P.lancer_application("firefox"))
systeme("linux", set())
P._index_apps["t"] = 0
montrer("Linux sans gtk-launch : « visual studio code »", P.lancer_application("visual studio code"))
montrer("Linux : appli inconnue", P.lancer_application("photoshop"))
print("   Exec nettoyé :", O._exec_desktop('env FOO=1 "/opt/mon appli/bin" --x %U'))

print("\n=== 5) extinction : jamais sans « oui », 30 s pour annuler")
systeme("linux", {"systemctl"})
P.nouveau_tour()
print("   demande :", P.demander_alimentation("éteindre")[:60], "| lancées :", LANCEES)
print("   « oui » au même tour :", P.confirmer_alimentation())
P.nouveau_tour()
montrer("« oui » au tour suivant", P.confirmer_alimentation())
print("   programmée :", O.alimentation_programmee())
print("   annule :", P.annuler_alimentation(), "| programmée :", O.alimentation_programmee())
print("   annule encore :", P.annuler_alimentation())
for phrase in ("éteins le pc dans 30 minutes", "redémarre le pc dans 1h30", "éteins le pc quand le téléchargement est fini",
               "éteins le pc dans 3 jours"):
    P.nouveau_tour()
    reponse, delai = P.traiter_reflexe(phrase, phrase), (P._attente_alim or {}).get("delai")
    print("   «", phrase, "» :", re.sub(r", à \d.*? \?", " ?", reponse), "| délai retenu :", delai)
    P.annuler_alimentation()
P.nouveau_tour()
P.demander_alimentation("veille")
P.nouveau_tour()
montrer("veille confirmée (immédiate)", P.confirmer_alimentation())
systeme("macos", {"osascript", "pmset"})
print("   macOS, hibernation :", P.demander_alimentation("hibernation"))
systeme("linux", set())
print("   Linux sans systemctl :", P.demander_alimentation("redémarrer"))

print("\n=== 6) fichiers : jamais un script par son nom")
docs = os.path.join(os.environ["HOME"], "Documents")
os.makedirs(docs, exist_ok=True)
for nom in ("rapport stage.pdf", "installer.sh"):
    open(os.path.join(docs, nom), "w").close()
systeme("linux", {"xdg-open"})
_acces = os.access                # droit d'exécution simulé comme sous Linux (sous Windows, os.X_OK est vrai pour tout fichier)
os.access = lambda chemin, mode, *a, **k: chemin.endswith(".sh") if mode == os.X_OK else _acces(chemin, mode, *a, **k)
montrer("rapport stage", P.ouvrir_fichier("rapport stage"))
montrer("installer.sh", P.ouvrir_fichier("installer.sh"))
os.access = _acces
systeme("macos", {"open"})
montrer("macOS : lien", O.ouvrir("https://example.org"))

print("\n=== 7) dossiers français de Linux (user-dirs.dirs)")
os.makedirs(os.path.join(os.environ["XDG_CONFIG_HOME"]), exist_ok=True)
with open(os.path.join(os.environ["XDG_CONFIG_HOME"], "user-dirs.dirs"), "w", encoding="utf-8") as f:
    f.write('XDG_DOWNLOAD_DIR="$HOME/Téléchargements"\nXDG_DESKTOP_DIR="$HOME/Bureau"\nXDG_MUSIC_DIR="$HOME"\n')
O.SYSTEME = "linux"
for nom in ("Downloads", "Desktop", "Music", "Pictures"):
    print(f"   {nom} ->", os.path.relpath(O.dossier_utilisateur(nom), os.environ["HOME"]))

print("\n=== 8) démarrage avec la session")
for nom in ("linux", "macos"):
    systeme(nom, set())
    print(f"   {nom} actif avant :", S.demarrage_actif(), "| activer :", S.definir_demarrage(True), "| après :", S.demarrage_actif())
    chemin = O._chemin_autostart()
    if nom == "linux":
        lignes = open(chemin, encoding="utf-8").read().splitlines()
        print("     ", [l for l in lignes if l.startswith(("Type", "Name", "X-GNOME"))],
              "| --reduit :", lignes[[l.startswith("Exec") for l in lignes].index(True)].endswith("--reduit"))
    else:
        with open(chemin, "rb") as f:
            d = plistlib.load(f)
        print("      ", d["Label"], d["RunAtLoad"], d["ProgramArguments"][-1])
    print("     désactiver :", S.definir_demarrage(False), "| après :", S.demarrage_actif())

print("\n=== 9) fenêtres (Linux : wmctrl)")
systeme("linux", {"wmctrl", "xdotool"}, {"wmctrl -lp": (0, "0x01a00003 -1 1200 pc Bureau\n"
                                                         "0x03c00007  0 2222 pc Rapport.odt - LibreOffice Writer\n"
                                                         "0x04400004  0 3333 pc Firefox — Mozilla Firefox\n")})
P._nom_processus = O._nom_processus = lambda pid: {2222: "soffice.bin", 3333: "firefox"}.get(pid, "")
print("  ", P.gerer_fenetre("lister").replace("\n", " | "))
LANCEES.clear()
montrer("premier plan « rapport »", P.gerer_fenetre("premier_plan", "rapport"))
montrer("minimise (la plus récente)", P.gerer_fenetre("minimiser"))
montrer("ferme firefox (poliment)", P.fermer_programme("firefox"))

print("\n=== 10) AppleScript : un titre piégé reste du texte")
systeme("macos", {"osascript"})
O.notifier('Fini" & do shell script "rm -rf ~', 'HAPPY')
montrer("notification", "")

print("\n=== 11) protocole sécurité : quelqu'un touche le clavier")
INACTIF = {"s": 120.0}
O.inactivite = lambda: INACTIF["s"]
a = O.compteur_entrees(); INACTIF["s"] = 125.0; b = O.compteur_entrees(); INACTIF["s"] = 0.3; c = O.compteur_entrees()
print("   personne :", a == b, "| quelqu'un :", c != b)
O.inactivite = lambda: None
print("   sans xprintidle :", O.compteur_entrees())
systeme("linux", {"loginctl"}, {"loginctl show-session 7 -p LockedHint": (0, "LockedHint=yes")})
print("   session verrouillée :", O.session_verrouillee())

print("\n=== 12) son : le lecteur du système")
systeme("linux", {"paplay", "aplay"})
print("   Linux wav :", O.lecteur_audio("/tmp/a.wav"), "| mp3 :", O.lecteur_audio("/tmp/a.mp3"))
systeme("macos", {"afplay"})
print("   macOS mp3 :", O.lecteur_audio("/tmp/a.mp3"))
print("FIN")

print("\n=== sans libxcb-cursor0, HAPPY s'ouvre dans le navigateur au lieu de s'arrêter net")
import ctypes.util, happy_web
from unittest import mock
for plateforme, lib, env in (("linux", None, {}), ("linux", "libxcb-cursor.so.0", {}), ("linux", None, {"WAYLAND_DISPLAY": "wayland-0"}), ("win32", None, {})):
    with mock.patch("sys.platform", plateforme), mock.patch("ctypes.util.find_library", return_value=lib), mock.patch.dict("os.environ", env):
        if not env:
            os.environ.pop("WAYLAND_DISPLAY", None); os.environ.pop("QT_QPA_PLATFORM", None)
        print("  ", plateforme, lib or "sans", " ".join(env) or "X11", "-> fenêtre", happy_web.fenetre_possible())
