import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# Mes projets : création, reprise d'un dossier, ouverture, tri, voix. Un dossier n'est jamais effacé.
import json, os, shutil, sys, time
os.environ["HOME"] = os.path.abspath("home_projets"); shutil.rmtree(os.environ["HOME"], ignore_errors=True); os.makedirs(os.environ["HOME"])
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE); sys.path.insert(0, os.path.join(RACINE, "tests", "outils"))
import happy as j
import happy_code as C
import happy_projets as P
MAISON = os.environ["HOME"]
court = lambda c: str(c).replace(MAISON, "~").replace("\\", "/")
noms = lambda: [(p["nom"], p["statut"], p["actif"], p["present"]) for p in P.etat()["projets"]]
VU = []
j.HOOKS_INTERFACE.append(lambda t, d: VU.append(d.get("vue")) if t == "projets" else None)

print("=== 1) reprise du dossier choisi avant")
ancien = os.path.join(MAISON, "ancien"); os.makedirs(os.path.join(ancien, "src")); os.makedirs(os.path.join(ancien, "node_modules"))
for f in ("src/a.py", "src/b.py", "page.html", "node_modules/x.js"):
    open(os.path.join(ancien, f), "w").close()
C.definir_dossier_projet(ancien); print(noms())
p = P.etat()["projets"][0]; print("contenu :", p["fichiers"], p["langages"])

print("\n=== 2) créer")
for nom in ("Site du lycée", "Site du lycée", "  ", "../../évasion", "CON", "a" * 200):
    r = P.regler("creer", nom); print(repr(nom[:20]), ":", r["ok"], "|", r["message"][:90], "|", court(r.get("dossier", ""))[:60])
print("tout est dans Documents :", sorted(os.listdir(P.racine()))[:2], "| ouvert :", os.path.basename(C.dossier_projet())[:5])

print("\n=== 3) ajouter, ouvrir, modifier")
print(P.regler("ajouter", os.path.join(MAISON, "absent")), "|", P.regler("ajouter", j.DOSSIER_DONNEES)["message"])
n = len(P.etat()["projets"]); P.regler("ajouter", ancien + os.sep); print("pas de doublon :", len(P.etat()["projets"]) == n)
site = next(p for p in P.etat()["projets"] if p["nom"] == "Site du lycée")
print(P.regler("ouvrir", site["id"])["message"], court(C.dossier_projet()))
for champs in ({"statut": "pause", "echeance": "2027-01-15", "note": "BDE", "nom": "Site BDE"}, {"statut": "x"}, {"echeance": "demain"}, {"nom": " "}):
    print(champs, ":", P.regler("modifier", {"id": site["id"], **champs})["message"])
site = next(p for p in P.etat()["projets"] if p["id"] == site["id"]); print({k: site[k] for k in ("nom", "statut", "echeance", "note")})

print("\n=== 4) à la voix")
for phrase in ("montre mes projets", "crée un projet appelé Jeu en Python", "ouvre le projet site bde", "ouvre le projet inconnu", "crée un projet python qui trie des photos"):
    print("«", phrase, "» :", P.traiter_reflexe(phrase, phrase))
print("la page suit :", VU)

print("\n=== 5) retirer, dossier disparu, fichier abîmé")
print(P.regler("retirer", site["id"])["message"], "| dossier toujours là :", os.path.isdir(site["chemin"]))
shutil.rmtree(ancien); a = next(p for p in P.etat()["projets"] if p["nom"] == "ancien"); print("présent :", a["present"], "|", P.regler("ouvrir", a["id"])["message"])
open(P._chemin(), "w").write("{cassé"); C.definir_dossier_projet(""); print("fichier abîmé :", noms())
os._exit(0)
