import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# Panneaux de la conversation : chaque outil appelé sur le PC envoie à l'interface un début puis une fin
# avec le VRAI résultat ; rien pour le téléphone, une mission de fond ou un outil sensible.
import sys, os, time, types
os.environ["HOME"] = os.path.abspath("home_panneaux_%d" % int(time.time())); os.makedirs(os.environ["HOME"], exist_ok=True)
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE", "JARVIS_SANS_BRIEF"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE)
import happy as j

j._prononcer = lambda texte: None
j.parler = lambda *a, **k: None
EVTS = []
j.HOOKS_INTERFACE.append(lambda t, d: EVTS.append(dict(d)) if t == "outil" else None)


def appel(nom, args="{}"):
    return types.SimpleNamespace(function=types.SimpleNamespace(name=nom, arguments=args))


r = j._executer_appel_outil(appel("donner_heure"))
print("résultat :", bool(r))
print("événements :", [(e["phase"], e["nom"]) for e in EVTS])
fin = EVTS[-1]
print("même id début/fin :", EVTS[0]["id"] == fin["id"], "| ok :", fin["ok"], "| durée mesurée :", isinstance(fin["ms"], int),
      "| extrait = vrai résultat :", fin["extrait"] == str(r)[:900])
EVTS.clear()
j.OUTILS_DISPONIBLES["outil_qui_plante"] = lambda: 1 / 0
r = j._executer_appel_outil(appel("outil_qui_plante"))
print("outil en échec :", [(e["phase"], e.get("ok")) for e in EVTS])
EVTS.clear()
j._local_lecteur.distant = True
j._executer_appel_outil(appel("donner_heure"))
j._local_lecteur.distant = False
print("depuis le téléphone :", EVTS)
j._local_lecteur.orchestration_role = "agent"
j._executer_appel_outil(appel("donner_heure"))
del j._local_lecteur.orchestration_role
print("mission de fond :", EVTS)
j.OUTILS_DISPONIBLES["lire_mot_de_passe"] = lambda: "x"
j._executer_appel_outil(appel("lire_mot_de_passe"))
print("outil sensible :", EVTS)
