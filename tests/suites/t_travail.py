import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# 6.0 : mode TRAVAIL (boucle adaptative : agir, regarder, se corriger, vérifier) + bac à sable Python réel.
# Faux modèle qui joue un scénario ; le bac à sable, lui, exécute vraiment le code.
import sys, os, time, json, threading
from types import SimpleNamespace as NS
os.environ["HOME"] = os.path.abspath("home_travail_%d" % int(time.time())); os.makedirs(os.environ["HOME"], exist_ok=True)
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE", "JARVIS_SANS_BILAN"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE)
import happy as j
A, B = j._agent, j._python_isole
j._local = None
SCENARIO, VERIFS, VUS = [], [], []


def creer(model, messages, **k):
    sys_ = messages[0]["content"]
    if "MODE TRAVAIL" in sys_:
        VUS.append(messages[-1]["content"][:160])
        return NS(choices=[NS(message=NS(content=json.dumps(SCENARIO.pop(0), ensure_ascii=False), tool_calls=None))], usage=None)
    if "VÉRIFICATEUR" in sys_:
        return NS(choices=[NS(message=NS(content=json.dumps(VERIFS.pop(0)), tool_calls=None))], usage=None)
    return NS(choices=[NS(message=NS(content="ok", tool_calls=None))], usage=None)


j.client_ia = NS(chat=NS(completions=NS(create=creer)), models=NS(list=lambda: NS(data=[])))
j._REMPLACEMENT["dernier_controle"] = time.time()
j.pousser_alerte = lambda t, **k: None; j.notifier = lambda *a, **k: None
QUESTIONS = []
j.pousser_question = lambda t, *a, **k: QUESTIONS.append(t)
OUVERTS = []
j.OUTILS_DISPONIBLES["lancer_application"] = lambda nom="", **_: OUVERTS.append(nom) or f"{nom} ouvert."
d = B.dossier_travail()
open(os.path.join(d, "notes.csv"), "w").write("matiere,note\nreseau,14\nsql,9\nmaths,16\n")


def attendre(cond, s=20):
    t0 = time.time()
    while time.time() - t0 < s and not cond():
        time.sleep(0.05)


def tour(phrase):
    for m in j.MODULES:
        f = getattr(m, "nouveau_tour", None)
        f and f()
    return A.traiter_reflexe(A._norm(phrase), phrase)


print("=== 1) le bac à sable est là pour l'IA")
print("  ", B.executer_python("print(2**100)"))
print("   dossier de travail :", os.path.basename(d), "|", B.lister_travail().splitlines()[1])

print("\n=== 2) un travail : proposé, rien ne démarre sans le « oui »")
SCENARIO[:] = [
    {"pensee": "Je regarde ce qu'il y a.", "outil": "lister_travail", "arguments": {}},
    {"pensee": "Je calcule la moyenne exacte.", "outil": "executer_python",
     "arguments": {"code": "import pandas as pd\ndf = pd.read_csv('notes.csv')\nprint(round(df.note.mean(), 2))\nprint(df.loc[df.note.idxmin(), 'matiere'])"}},
    {"pensee": "J'essaie d'envoyer le bilan par mail.", "outil": "envoyer_mail_brouillon", "arguments": {}},
    {"pensee": "J'écris le rapport.", "outil": "ecrire_fichier_travail", "arguments": {"nom": "rapport.md", "contenu": "# Bilan\nMoyenne : 13.0\nÀ travailler : sql"}},
    {"pensee": "J'ouvre le rapport dans le Bloc-notes.", "outil": "lancer_application", "arguments": {"nom": "notepad"}},
    {"fin": True, "reponse": "Moyenne 13.0 ; matière la plus faible : SQL ; rapport.md créé."},
    {"pensee": "Je relis le rapport pour vérifier.", "outil": "lire_fichier_travail", "arguments": {"nom": "rapport.md"}},
    {"pensee": "Maintenant je l'ouvre vraiment.", "outil": "lancer_application", "arguments": {"nom": "notepad"}},
    {"fin": True, "reponse": "Moyenne 13.0 ; matière la plus faible : SQL ; rapport.md créé et relu."}]
VERIFS[:] = [{"ok": False, "manque": "le rapport n'a pas été relu"}, {"ok": True, "manque": ""}]
print("  ", A.proposer_travail("analyse mes notes et fais-moi un rapport").splitlines()[0][:80])
print("   état :", A.etat_plan()["etat"], "| aucun appel au modèle avant le oui :", VUS == [])
tour("oui")

print("\n=== 3) il agit, regarde, se corrige ; il demande avant une action visible")
attendre(lambda: A.etat_plan().get("autorisation"))
p = A.etat_plan()
print("   en pause pour :", p["autorisation"]["libelle"], "| notification :", QUESTIONS[-1])
print("   étapes jusque-là :", [(e["outil"], e["etat"]) for e in p["etapes"]])
calc = next(e for e in p["etapes"] if e["outil"] == "executer_python")
print("   résultat RÉEL du bac à sable :", calc["resultat"].replace("\n", " | "))
print("   outil interdit refusé, le travail continue :", any("Action refusée par les contrôles" in v for v in VUS))
t_avant = p["autorisation"]["t"]
tour("non")
attendre(lambda: (A.etat_plan().get("autorisation") or {}).get("t", 0) > t_avant or A.etat_plan()["etat"] != "en_cours")
print("   refusé -> rien ouvert :", OUVERTS == [], "| le vérificateur a recalé la 1re fin :", any("VÉRIFICATION" in v for v in VUS))
print("   2e demande :", A.etat_plan()["autorisation"]["libelle"] if A.etat_plan().get("autorisation") else None)
print("  ", A.autoriser(True))
attendre(lambda: A.etat_plan()["etat"] != "en_cours")
p = A.etat_plan()
print("   fin :", p["etat"], "|", p["message"], "|", p["verification"])
print("   ouvert après autorisation :", OUVERTS, "| fichier réel :", open(os.path.join(d, "rapport.md")).read().splitlines()[0])
print("   étapes :", [(e["outil"], e["etat"]) for e in p["etapes"]])

print("\n=== 4) budget, arrêt, téléphone")
SCENARIO[:] = [{"pensee": "encore", "outil": "lister_travail", "arguments": {}}] * 20
A.BUDGET_TRAVAIL = 3
A.proposer_travail("boucle"); tour("oui"); attendre(lambda: A.etat_plan()["etat"] != "en_cours")
print("   budget :", A.etat_plan()["message"][:60], "| étapes :", len(A.etat_plan()["etapes"]))
A.BUDGET_TRAVAIL = 15
lent = lambda **_: time.sleep(0.4) or "liste"
j.OUTILS_DISPONIBLES["lister_travail"] = lent
SCENARIO[:] = [{"pensee": "encore", "outil": "lister_travail", "arguments": {}}] * 20
A.proposer_travail("long"); tour("oui"); time.sleep(0.3); print("  ", tour("stop le travail"))
attendre(lambda: A.etat_plan()["etat"] != "en_cours"); print("   arrêté :", A.etat_plan()["message"][:40])
j._local_lecteur.distant = True
SCENARIO[:] = [{"pensee": "code", "outil": "executer_python", "arguments": {"code": "print(1)"}}, {"fin": True, "reponse": "ok"}]
VERIFS[:] = [{"ok": True}]
A.proposer_travail("depuis le téléphone"); j._local_lecteur.distant = False; tour("oui")
attendre(lambda: A.etat_plan()["etat"] != "en_cours")
print("   depuis le téléphone, pas de code exécuté :", A.etat_plan()["etapes"] == [] and any("pas permis depuis le téléphone" in v or "Action refusée par les contrôles" in v for v in VUS))
print("   l'IA ne peut ni démarrer ni autoriser :", not any(n in j.OUTILS_DISPONIBLES for n in ("demarrer_travail", "autoriser", "valider_travail")))
