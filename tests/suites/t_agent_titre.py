import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# Titre exact et pluriel : « les abeilles » doit choisir « Abeille », pas « Les Abeilles (entreprise) ».
import sys, os, tempfile
os.environ["HOME"] = tempfile.mkdtemp(); os.environ["JARVIS_TEST"] = "1"
sys.path.insert(0, RACINE)
import happy_cerveau_agent as C

W = "https://fr.wikipedia.org"
mission = "les abeilles"
C.demarrer(mission)
liens = [("Les Abeilles (entreprise)", "/wiki/Les_Abeilles_(entreprise)"), ("Abeille", "/wiki/Abeille")]
obs = {"url": W + "/w/index.php?search=abeilles",
       "elements": [{"id": i, "tag": "a", "href": u, "texte": t, "resultat": True} for i, (t, u) in enumerate(liens, 1)]}
print("ordre :", [c["label"] for c in C._ordonner(C._candidats(obs, mission), mission)])
texte = "Les abeilles forment un groupe d'insectes qui butinent les fleurs et produisent parfois du miel. " * 6
print("page Abeille acceptee :", C._verifier_page(W + "/wiki/Abeille", "Abeille — Wikipédia", texte, mission)[0])
print("entreprise = douteux :", C._homonyme_douteux("Les Abeilles (entreprise) — Wikipédia", mission))
print("demandee expres = pas douteux :", C._homonyme_douteux("Les Abeilles (entreprise)", "l'entreprise les abeilles"))
