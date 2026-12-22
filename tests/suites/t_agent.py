import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# 6.0 : l'agent (tâches en plusieurs étapes). L'IA PROPOSE un plan ; rien ne s'exécute sans le « oui » de l'utilisateur ;
# liste blanche d'outils, plan figé, contrôle téléphone / voix inconnue. Faux modèle : aucun appel réseau.
import sys, os, time, json, threading
from types import SimpleNamespace as NS
os.environ["HOME"] = os.path.abspath("home_agent_%d" % int(time.time())); os.makedirs(os.environ["HOME"], exist_ok=True)
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE", "JARVIS_SANS_BILAN"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE)
import happy as j
A = j._agent
j._local = None
PLANS = []          # plans que le faux modèle va proposer, dans l'ordre
APPELS = []


def creer(model, messages, **k):
    sys_ = messages[0]["content"]
    if "planificateur de HAPPY" in sys_:
        contenu = json.dumps(PLANS.pop(0)) if PLANS else "{}"
    else:
        APPELS.append(("rediger", messages[-1]["content"][:400]))
        contenu = "# Fiche OSI\n- 7 couches : physique, liaison, réseau, transport, session, présentation, application."
    return NS(choices=[NS(message=NS(content=contenu, tool_calls=None), finish_reason="stop")], usage=None)


j.client_ia = NS(chat=NS(completions=NS(create=creer)), models=NS(list=lambda: NS(data=[])))
j._REMPLACEMENT["dernier_controle"] = time.time()
POUSSES, NOTIFS, DEPOTS = [], [], []
j.pousser_alerte = lambda t, **k: POUSSES.append(t)
j.pousser_question = lambda t, *a, **k: POUSSES.append(t)          # (notification à boutons : voir t_tel6)
j.notifier = lambda t, *a, **k: NOTIFS.append(t)
j._mobile_boite = lambda texte, titre="": DEPOTS.append((titre, texte)) or 1
j.OUTILS_DISPONIBLES["rechercher_web"] = lambda requete="", **_: (APPELS.append(("rechercher_web", requete)) or
                                                                  "Le modèle OSI compte 7 couches (source : cours).")
j.OUTILS_DISPONIBLES["lancer_application"] = lambda nom="", **_: APPELS.append(("lancer_application", nom)) or f"{nom} ouvert."


def jusqua(f, s=30):                       # attend un résultat au lieu d'un temps fixe (serveur de tests parfois très lent)
    fin = time.time() + s
    while time.time() < fin and not f():
        time.sleep(0.03)


def attendre_fin(s=30):
    t0 = time.time()
    while time.time() - t0 < s and A.etat_plan().get("etat") == "en_cours":
        time.sleep(0.05)


def tour(phrase):
    """Un message de l'utilisateur (comme la console ou la voix) : nouveau tour + réflexes."""
    for m in j.MODULES:
        f = getattr(m, "nouveau_tour", None)
        f and f()
    return A.traiter_reflexe(A._norm(phrase), phrase)


BON = {"titre": "Fiche OSI sur le téléphone", "etapes": [
    {"outil": "rechercher_web", "arguments": {"requete": "modèle OSI 7 couches"}, "pourquoi": "trouver le contenu"},
    {"outil": "rediger", "arguments": {"consigne": "fiche de révision courte", "donnees": "{{1}}"}},
    {"outil": "enregistrer_document", "arguments": {"titre": "Fiche OSI", "contenu": "{{2}}"}},
    {"outil": "envoyer_au_telephone", "arguments": {"texte": "{{2}}", "titre": "Fiche OSI"}}]}

print("=== 1) l'IA propose : rien n'est exécuté")
PLANS.append(BON)
r = A.proposer_plan("prépare une fiche de révision sur le modèle OSI et envoie-la sur mon téléphone")
print("  ", r.splitlines()[0])
print("   étapes :", [(e["outil"], e["niveau"]) for e in A.etat_plan()["etapes"]])
print("   rien d'exécuté :", APPELS == [], "| notification « à valider » :", any("Plan à valider" in p for p in POUSSES))
print("   l'IA n'a aucun outil pour valider :", not any(n in j.OUTILS_DISPONIBLES for n in ("valider_plan", "lancer_plan", "executer_plan")))

print("\n=== 2) « oui » dans le MÊME message ne compte pas ; au message suivant, oui")
A._tour[0] = A._plan["tour"]
print("   même tour :", A.traiter_reflexe("oui", "oui"), "| état :", A.etat_plan()["etat"])
print("   tour suivant :", tour("oui vas-y"))
attendre_fin()
p = A.etat_plan()
print("   état :", p["etat"], "| étapes :", [e["etat"] for e in p["etapes"]])
print("   {{1}} remplacé par le résultat de la recherche :", any(a[0] == "rediger" and "7 couches (source" in a[1] for a in APPELS))
doc = os.path.join(os.environ["HOME"], "Documents", "HAPPY", "Plans")
print("   document créé :", [f.split("_", 1)[1] for f in os.listdir(doc)], "| contenu = la fiche :",
      open(os.path.join(doc, os.listdir(doc)[0]), encoding="utf-8").read().startswith("# Fiche OSI\n\n# Fiche OSI"))
print("   déposé sur le téléphone :", DEPOTS[0][0], "|", DEPOTS[0][1][:30])
print("   fin signalée :", NOTIFS[-1], "|", POUSSES[-1][:40])

print("\n=== 3) plans refusés en entier (liste blanche, appliquée par le code)")
for nom_cas, plan in [("envoi de mail", {"etapes": [{"outil": "rediger_mail", "arguments": {}}, {"outil": "envoyer_mail_brouillon", "arguments": {}}]}),
                      ("extinction", {"etapes": [{"outil": "demander_alimentation", "arguments": {"action": "eteindre"}}]}),
                      ("suppression", {"etapes": [{"outil": "supprimer_note", "arguments": {"numero": "tout"}}]}),
                      ("outil inventé", {"etapes": [{"outil": "pirater", "arguments": {}}]}),
                      ("référence future", {"etapes": [{"outil": "rediger", "arguments": {"donnees": "{{2}}"}}, {"outil": "rechercher_web", "arguments": {}}]}),
                      ("9 étapes", {"etapes": [{"outil": "donner_heure", "arguments": {}}] * 9})]:
    PLANS[:] = [plan, plan]
    print(f"   {nom_cas:16} ->", A.proposer_plan("x")[:95])

print("\n=== 4) plan modifié après sa proposition -> refusé à la validation")
PLANS.append(BON); A.proposer_plan("fiche OSI")
A._plan["etapes"][3]["arguments"]["texte"] = "autre chose"
tour("ok")
print("  ", A.etat_plan()["etat"], "|", A.etat_plan()["message"])

print("\n=== 5) « non » annule ; expiration après 15 minutes")
PLANS.append(BON); A.proposer_plan("fiche OSI"); print("  ", tour("non merci"), "|", A.etat_plan()["etat"])
PLANS.append(BON); A.proposer_plan("fiche OSI"); A._plan["t"] -= 16 * 60
print("   expiré :", tour("oui"), "|", A.etat_plan()["etat"])

print("\n=== 6) une étape échoue -> le plan s'arrête, la suite n'est pas exécutée")
j.OUTILS_DISPONIBLES["rechercher_web"] = lambda **_: "Erreur : pas de réseau."
APPELS.clear(); PLANS.append(BON); A.proposer_plan("fiche OSI"); tour("oui"); attendre_fin()
p = A.etat_plan()
print("  ", p["etat"], "|", [e["etat"] for e in p["etapes"]], "| rédaction lancée quand même :", any(a[0] == "rediger" for a in APPELS))

print("\n=== 7) « stop » pendant l'exécution")
lent, CHERCHE = threading.Event(), threading.Event()
j.OUTILS_DISPONIBLES["rechercher_web"] = lambda **_: (CHERCHE.set(), lent.wait(0.6), "résultat")[2]
PLANS.append(BON); A.proposer_plan("fiche OSI"); tour("oui"); jusqua(CHERCHE.is_set)
print("  ", tour("stop le plan")); attendre_fin()
print("  ", A.etat_plan()["etat"], "|", [e["etat"] for e in A.etat_plan()["etapes"]])

print("\n=== 8) depuis le téléphone : seulement les outils permis à distance")
j._local_lecteur.distant = True
PLANS[:] = [{"etapes": [{"outil": "lancer_application", "arguments": {"nom": "Spotify"}}]}] * 2
print("   ouvrir une appli sur le PC :", A.proposer_plan("ouvre spotify")[:90])
PLANS[:] = [{"titre": "Météo", "etapes": [{"outil": "prevision_meteo", "arguments": {"jour": "demain"}},
                                          {"outil": "envoyer_au_telephone", "arguments": {"texte": "{{1}}"}}]}]
print("   météo + envoi :", A.proposer_plan("météo de demain sur mon téléphone").splitlines()[0])
j._local_lecteur.distant = False
print("   le plan garde son origine (contrôle à l'exécution) :", A._plan["distant"])
A.annuler()

print("\n=== 9) voix inconnue (mode invité) : pas de plan")
class Loc:
    voix_inconnue_recente = staticmethod(lambda: True)
j._locuteurs = Loc()
print("  ", A.proposer_plan("fiche OSI"))
j._locuteurs = None

print("\n=== 10) l'outil proposer_plan est donné à l'IA pour les demandes en plusieurs étapes")
print("   dans TOOLS :", any(t["function"]["name"] == "proposer_plan" for t in j.TOOLS),
      "| autorisé depuis le téléphone :", "proposer_plan" in j.OUTILS_DISTANT)
