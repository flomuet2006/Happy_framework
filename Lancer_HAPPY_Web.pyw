r"""Lanceur sans console de HAPPY (interface web). Double-clique dessus.

Si build_exe.bat a créé le Python réservé à HAPPY (.venv), on relance avec lui :
le double-clic marche alors quelle que soit la version de Python associée aux
fichiers .pyw (plus de « No module named 'requests' »)."""
import os
import subprocess
import sys

DOSSIER = os.path.dirname(os.path.abspath(__file__))
os.chdir(DOSSIER)
if DOSSIER not in sys.path:
    sys.path.insert(0, DOSSIER)

_VENV = (os.path.join(DOSSIER, ".venv", "Scripts", "pythonw.exe") if os.name == "nt"
         else os.path.join(DOSSIER, ".venv", "bin", "python"))      # macOS / Linux : installer.sh
if (os.path.exists(_VENV) and os.path.normcase(os.path.abspath(sys.prefix))
        != os.path.normcase(os.path.join(DOSSIER, ".venv")) and not os.environ.get("JARVIS_SANS_VENV")):
    subprocess.Popen([_VENV, os.path.abspath(__file__), *sys.argv[1:]], cwd=DOSSIER,
                     env={**os.environ, "JARVIS_SANS_VENV": "1"})
    sys.exit(0)

import happy_web

if __name__ == "__main__":
    happy_web.lancer()
