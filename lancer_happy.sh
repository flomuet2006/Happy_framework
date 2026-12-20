#!/usr/bin/env bash
# Lance H.A.P.P.Y. sous macOS ou Linux (après ./installer.sh). Arguments transmis : --reduit, etc.
cd "$(dirname "$0")"
if [ -x .venv/bin/python ]; then PY=.venv/bin/python; else PY=python3; fi
exec "$PY" happy_web.py "$@"
