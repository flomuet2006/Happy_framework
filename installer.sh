#!/usr/bin/env bash
# H.A.P.P.Y. -- installation sous macOS et Linux (l'équivalent de build_web.bat sous Windows).
#
#   ./installer.sh            crée .venv, installe les modules, ajoute HAPPY au menu des applications
#   ./lancer_happy.sh         lance HAPPY ensuite (ou l'icône « H.A.P.P.Y. » du menu)
#
# Aucun droit administrateur : tout va dans ce dossier et dans ton dossier personnel.
# Les modules facultatifs qui échouent désactivent seulement leur fonction.
set -u
cd "$(dirname "$0")"
DOSSIER="$(pwd)"
SYSTEME="$(uname -s)"

PY=""
for candidat in python3.12 python3.11 python3.10 python3.13 python3; do
    if command -v "$candidat" >/dev/null 2>&1; then
        if "$candidat" -c 'import sys; sys.exit(0 if (3, 10) <= sys.version_info[:2] <= (3, 13) else 1)' 2>/dev/null; then
            PY="$candidat"; break
        fi
    fi
done
if [ -z "$PY" ]; then
    echo "Python 3.10 à 3.13 est introuvable."
    if [ "$SYSTEME" = "Darwin" ]; then echo "  -> brew install python@3.12   (ou python.org)"
    else echo "  -> sudo apt install python3 python3-venv   (Debian, Ubuntu)"; fi
    exit 1
fi
echo "Python : $("$PY" --version)"

if [ ! -x .venv/bin/python ]; then
    echo "Création de l'environnement .venv ..."
    "$PY" -m venv .venv || { echo "Échec : installe python3-venv (sudo apt install python3-venv)."; exit 1; }
fi
VPY="$DOSSIER/.venv/bin/python"
"$VPY" -m pip install --upgrade pip >/dev/null
# Une version déjà compilée plutôt qu'une plus récente à compiler ici. Mac Intel : « cryptography » n'est plus fournie compilée depuis la 49.
export PIP_PREFER_BINARY=1

echo "Modules obligatoires ..."
"$VPY" -m pip install -r requirements.txt || { echo "Échec de l'installation des modules obligatoires."; exit 1; }

# La fenêtre : WebKit (pyobjc) sous macOS, Qt sous Linux. Sans elle, HAPPY s'ouvre dans le navigateur.
if [ "$SYSTEME" = "Linux" ]; then
    echo "Fenêtre de l'application (Qt) ..."
    "$VPY" -m pip install "pywebview[qt]" >/dev/null 2>&1 || echo "  (fenêtre Qt indisponible : HAPPY s'ouvrira dans le navigateur)"
fi

# Modules propres à Windows : inutiles ici.
SAUTER=" pycaw comtypes dxcam winrt-runtime winrt-Windows.Foundation winrt-Windows.Security.Credentials.UI "
ECHECS=""
echo "Modules facultatifs (voix, micro, Whisper...) ..."
while IFS= read -r ligne || [ -n "$ligne" ]; do
    ligne="${ligne%%#*}"; ligne="$(echo "$ligne" | tr -d '\r' | xargs)"     # fins de ligne Windows
    [ -z "$ligne" ] && continue
    nom="${ligne%%[=<>\[]*}"
    case "$SAUTER" in *" $nom "*) continue ;; esac
    printf '  %s ... ' "$ligne"
    if "$VPY" -m pip install "$ligne" >/dev/null 2>&1; then echo "ok"; else echo "ignoré"; ECHECS="$ECHECS $nom"; fi
done < requirements-options.txt
echo "  pynput (raccourci clavier global) ..."
"$VPY" -m pip install pynput >/dev/null 2>&1 || ECHECS="$ECHECS pynput"
echo "  keyring (clés des IA rangées dans le trousseau du système) ..."
"$VPY" -m pip install keyring >/dev/null 2>&1 || ECHECS="$ECHECS keyring"

# Raccourci dans le menu des applications
if [ "$SYSTEME" = "Linux" ]; then
    APPS="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
    mkdir -p "$APPS"
    cat > "$APPS/happy.desktop" <<FIN
[Desktop Entry]
Type=Application
Name=H.A.P.P.Y.
Comment=Assistant personnel HAPPY
Exec="$DOSSIER/lancer_happy.sh"
Icon=$DOSSIER/happy.png
Terminal=false
Categories=Utility;
FIN
    echo "HAPPY est dans le menu des applications."
elif [ "$SYSTEME" = "Darwin" ]; then
    APP="$HOME/Applications/HAPPY.command"
    mkdir -p "$HOME/Applications"
    printf '#!/bin/bash\nexec "%s/lancer_happy.sh"\n' "$DOSSIER" > "$APP"
    chmod +x "$APP"
    echo "Lanceur créé : ~/Applications/HAPPY.command"
fi
chmod +x lancer_happy.sh 2>/dev/null

echo
[ -n "$ECHECS" ] && echo "Fonctions désactivées (module absent) :$ECHECS"
if [ "$SYSTEME" = "Linux" ]; then
    echo "Pour piloter tout le PC, ces outils du système sont utiles (facultatifs) :"
    echo "  sudo apt install xdg-utils playerctl brightnessctl wmctrl xdotool xprintidle libnotify-bin espeak-ng portaudio19-dev libxcb-cursor0"
    echo "  (la fenêtre a besoin de libxcb-cursor0 ; sans elle, HAPPY s'ouvre dans le navigateur)"
    echo "  (le micro a besoin de portaudio19-dev AVANT l'installation de pyaudio : relance ./installer.sh après)"
else
    echo "Micro : si pyaudio a échoué, fais « brew install portaudio » puis relance ./installer.sh."
fi
echo
echo "Terminé. Lance HAPPY avec : ./lancer_happy.sh"
