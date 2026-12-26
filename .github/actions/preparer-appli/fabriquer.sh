#!/usr/bin/env bash
# Fabrique l'appli sur une machine de GitHub (arguments transmis à construire_app.py). Linux n'y a pas d'écran : xvfb en simule un.
set -eu
if [ "$RUNNER_OS" = "Linux" ]; then
    xvfb-run -a -s "-screen 0 1360x860x24" .venv/bin/python construire_app.py --appimagetool "$RUNNER_TEMP/appimagetool" "$@"
else
    .venv/bin/python construire_app.py "$@"
fi
