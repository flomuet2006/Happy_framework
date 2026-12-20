import os as _os, sys as _sys
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
SUITES = _os.path.dirname(_os.path.abspath(__file__))
DONNEES = _os.path.join(SUITES, "..", "donnees")
exec(open(_os.path.join(SUITES, "t_rapide.py"), encoding="utf-8").read().split("print(\"1) PETITE")[0])
import happy_local as L                       # le cerveau local n'est plus branché par défaut (routeur_ia_actif)
L.enregistrer(j); j._local = L
GROQ = {"n": 0}
def creer(**kw):
    GROQ["n"] += 1
    return NS(choices=[NS(message=NS(content="Lima, Monsieur.", tool_calls=None), finish_reason="stop")], usage=NS(total_tokens=900))
j.client_ia = NS(chat=NS(completions=NS(create=creer)))
appels_locaux = []
def vide(modele, messages, **kw):
    appels_locaux.append(modele)
    return NS(model=modele, usage=NS(total_tokens=300), choices=[NS(finish_reason="length", message=NS(content="", tool_calls=None))])
L.completion = vide
L.choisir = lambda texte, images=False: (L.nom(), "test")
L.mode = lambda: "local"                      # le routeur privilégie sinon le modèle en ligne pour cette question
for flux in (False, True):
    j.CONFIG["voix_streaming"] = flux; appels_locaux.clear(); GROQ["n"] = 0
    r = j.demander_a_lia("Quelle est la capitale du Pérou ?", on_phrase=(lambda p: None) if flux else None)
    print(f"{'flux' if flux else 'direct'}: {r!r} | appels locaux: {len(appels_locaux)} | Groq: {GROQ['n']}")
