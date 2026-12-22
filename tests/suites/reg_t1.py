import os as _os, sys as _sys
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
SUITES = _os.path.dirname(_os.path.abspath(__file__))
DONNEES = _os.path.join(SUITES, "..", "donnees")
import sys, os, time, json, threading
sys.path.insert(0, RACINE)
os.environ["HOME"] = os.path.abspath("home_reg"); os.makedirs(os.environ["HOME"], exist_ok=True)
os.makedirs(os.environ["HOME"], exist_ok=True)
import happy as j
dits = []
j.sortie_callback = lambda m: dits.append(m)
j._prononcer = lambda a: None
print("version", j.VERSION_JARVIS)
# durées
for t, att in [("minuteur de 30 secondes", 30), ("rappelle-moi dans 2 heures", 7200), ("minuteur 1h30", 5400),
               ("minuteur de 2,5 minutes", 150), ("minuteur d'une demi-heure", 1800), ("minuteur 5", 300),
               ("minuteur de 1 heure et demie", 5400), ("minuteur de 1 minute 30", 90), ("minuteur d'un quart d'heure", 900)]:
    r = j.analyser_duree(t); print(("OK " if r == att else "KO ") + t, r)
# minuteurs
print(j.lancer_minuteur(secondes=1, libelle="thé"))
print(j.lancer_minuteur(minutes=10, libelle="pâtes"))
print(j.lister_minuteurs())
print(j.annuler_minuteur())  # ambigu
print(j.annuler_minuteur(libelle="pât"))
def jusqua(f, s=30):                       # attend un résultat au lieu d'un temps fixe (serveur de tests parfois très lent)
    fin = time.time() + s
    while time.time() < fin and not f():
        time.sleep(0.03)


jusqua(lambda: not j.minuteurs_actifs() and "terminé" in str(dits[-1]))
print("restants", j.minuteurs_actifs())
print("dernier dit:", dits[-1])
# routeur local
dits.clear(); j.traiter_commande("minuteur de 45 secondes pour les oeufs"); print(dits[-1], j.minuteurs_actifs())
dits.clear(); j.traiter_commande("combien de temps reste-t-il sur le minuteur ?"); print(dits[-1])
dits.clear(); j.traiter_commande("annule le minuteur"); print(dits[-1], j.minuteurs_actifs())
# push branché
print("push hooks:", j.HOOKS_PUSH, "core ok:", j._push is not None and j._push._core is j)
print("cle publique:", j._push.cle_publique()[:20])
print("au moins 68 outils :", len(j.TOOLS) >= 68, [t["function"]["name"] for t in j.TOOLS if t["function"]["name"] in ("prevision_meteo","convertir_devise","annuler_minuteur")])
