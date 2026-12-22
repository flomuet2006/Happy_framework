import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# Garde-fou : pendant les tests, aucune boucle de fond de HAPPY ne tourne (bilan du soir, point du matin, nuit
# automatique, veilles...). Sinon une phrase dite « toute seule » à certaines heures fait échouer un test au hasard.
# Un nouveau module qui lance une boucle doit la garder derrière : if not os.environ.get("JARVIS_TEST").
import sys, os, threading, time
os.environ["HOME"] = os.path.abspath("home_ho_%d" % int(time.time())); os.makedirs(os.environ["HOME"], exist_ok=True)
sys.path.insert(0, RACINE)
import happy as j

PERMISES = {"_boucle_rappels"}      # minuteurs et rappels de l'agenda : seulement ceux que le test crée lui-même
boucles = sorted({f"{getattr(f._target, '__module__', '?')}.{f._target.__name__}" for f in threading.enumerate()
                  if getattr(getattr(f, "_target", None), "__name__", "").startswith("_boucle")
                  and f._target.__name__ not in PERMISES})
print("modules chargés :", len(j.MODULES) > 20)
print("boucles de fond pendant les tests :", boucles or "aucune")
