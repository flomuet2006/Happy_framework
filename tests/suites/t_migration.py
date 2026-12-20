import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# 6.5 : les dossiers JARVIS deviennent HAPPY au premier lancement (renommage, rien n'est copié ni effacé ; repli si refusé).
import sys, os, time, json, importlib, stat
sys.path.insert(0, RACINE)
import happy_chemins as C


def maison(nom):
    h = os.path.abspath(f"home_migr_{nom}_{int(time.time())}"); os.makedirs(h, exist_ok=True)
    os.environ["HOME"] = h; C._cache.clear(); return h


print("=== 1) installation existante : ~/.jarvis et Documents/JARVIS sont renommés, le contenu est intact")
h = maison("existant")
os.makedirs(os.path.join(h, ".jarvis", "evo")); os.makedirs(os.path.join(h, "Documents", "JARVIS", "Notes de cours"))
json.dump({"cle_api_groq": "x", "prenom_utilisateur": "Alex"}, open(os.path.join(h, ".jarvis", "config.json"), "w"))
open(os.path.join(h, "Documents", "JARVIS", "Notes de cours", "osi.md"), "w").write("# OSI")
print("   données :", os.path.relpath(C.dossier_donnees(), h).replace(os.sep, "/"), "| documents :", os.path.relpath(C.dossier_documents(), h).replace(os.sep, "/"))
print("   config retrouvée :", json.load(open(os.path.join(C.dossier_donnees(), "config.json")))["prenom_utilisateur"],
      "| fiche retrouvée :", open(os.path.join(C.dossier_documents(), "Notes de cours", "osi.md")).read())
print("   anciens dossiers partis :", not os.path.exists(os.path.join(h, ".jarvis")), not os.path.exists(os.path.join(h, "Documents", "JARVIS")))
print("   état :", {k: (os.path.relpath(v, h).replace(os.sep, "/") if isinstance(v, str) else v) for k, v in C.migration().items()})

print("\n=== 2) nouvelle installation : directement ~/.happy")
h = maison("neuf")
print("   données :", os.path.relpath(C.dossier_donnees(), h).replace(os.sep, "/"), "| documents :", os.path.relpath(C.dossier_documents(), h).replace(os.sep, "/"))

print("\n=== 3) renommage refusé (dossier verrouillé) : on garde l'ancien, rien n'est perdu, nouvel essai au lancement suivant")
h = maison("refus")
os.makedirs(os.path.join(h, ".jarvis")); open(os.path.join(h, ".jarvis", "souvenirs.json"), "w").write("[]")
vrai = os.rename
os.rename = lambda a, b: (_ for _ in ()).throw(PermissionError("fichier ouvert"))
print("   données :", os.path.relpath(C.dossier_donnees(), h).replace(os.sep, "/"), "| en attente :", C.migration()["en_attente"])
os.rename = vrai; C._cache.clear()
print("   lancement suivant :", os.path.relpath(C.dossier_donnees(), h).replace(os.sep, "/"), "| souvenirs là :", os.path.exists(os.path.join(C.dossier_donnees(), "souvenirs.json")))

print("\n=== 4) les deux existent déjà : on garde ~/.happy, on ne touche pas à l'ancien")
h = maison("deux")
os.makedirs(os.path.join(h, ".jarvis")); os.makedirs(os.path.join(h, ".happy"))
print("   données :", os.path.relpath(C.dossier_donnees(), h).replace(os.sep, "/"), "| ancien laissé :", os.path.isdir(os.path.join(h, ".jarvis")),
      "| signalé :", C.migration()["ancien_donnees_restant"])

print("\n=== 5) HAPPY lui-même range tout au nouvel endroit")
h = maison("happy")
os.makedirs(os.path.join(h, ".jarvis")); open(os.path.join(h, ".jarvis", "taches.json"), "w").write("[]")
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE", "JARVIS_SANS_BILAN"):
    os.environ[v] = "1"
import happy as j
print("   DOSSIER_DONNEES :", os.path.relpath(j.DOSSIER_DONNEES, h), "| journal :", os.path.exists(os.path.join(j.DOSSIER_DONNEES, "happy.log")))
print("   tes tâches ont suivi :", os.path.exists(os.path.join(j.DOSSIER_DONNEES, "taches.json")), "| ancien dossier parti :", not os.path.exists(os.path.join(h, ".jarvis")))
