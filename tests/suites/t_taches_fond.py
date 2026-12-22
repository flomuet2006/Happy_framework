import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# Tâches de fond : l'utilisateur confie un travail, HAPPY le fait seul (plan, avancement), demande le « oui » avant
# toute action visible ou irréversible, prévient à la fin. Faux modèle : aucun appel réseau.
import sys, os, time, json, threading
os.environ["HOME"] = os.path.abspath("home_tf_%d" % int(time.time())); os.makedirs(os.environ["HOME"], exist_ok=True)
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE", "JARVIS_SANS_BILAN"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE)
from types import SimpleNamespace as NS
import happy as j
T = j._taches_fond
T.ATTENTE_OUI_S = 30
j._local = None

# ---------------------------------------------------------------- faux modèle : un scénario par tâche
SCENARIOS = {}      # mot-clé de l'objectif -> liste d'actions (dict JSON) jouées dans l'ordre
VUS = []            # résultats d'outils reçus par le modèle (pour vérifier ce qu'il « voit »)


def completion(messages, tache, **k):
    sys_ = messages[0]["content"]
    if "Découpe-la en 2 à 6 étapes" in sys_:
        contenu = json.dumps({"titre": "Fiche " + tache.split()[-1], "etapes": ["Chercher", "Rédiger", "Enregistrer", "Envoyer"]})
    elif "VÉRIFICATEUR" in sys_:
        contenu = json.dumps({"ok": True})
    else:
        cle = next(c for c in SCENARIOS if c in messages[1]["content"])
        n = sum(m["role"] == "assistant" for m in messages)
        if messages[-1]["role"] == "user" and messages[-1]["content"].startswith("RÉSULTAT"):
            VUS.append((cle, messages[-1]["content"][:90].replace("\n", " ")))
        etapes = SCENARIOS[cle]
        contenu = json.dumps(etapes[n] if n < len(etapes) else {"fin": True, "reponse": "Terminé."})
        if SCENARIOS.get("_lent") and cle == SCENARIOS["_lent"]:
            time.sleep(0.4)
    return NS(choices=[NS(message=NS(content=contenu, tool_calls=None), finish_reason="stop")], usage=None), None


j._orchestrateur.completion = completion
APPELS, POUSSES, QUESTIONS, NOTIFS, VOIX, DEPOTS = [], [], [], [], [], []
j.pousser_alerte = lambda t, **k: POUSSES.append(t)
j.pousser_question = lambda t, genre, ref, actions, **k: QUESTIONS.append((genre, ref, [a for a, _ in actions], t)) or "cle"
j.notifier = lambda t, *a, **k: NOTIFS.append(t)
j._alerter = lambda t, **k: VOIX.append(t)
j.parler = lambda t: VOIX.append("parle: " + t)
j._mobile_boite = lambda texte, titre="": DEPOTS.append((titre, texte)) or 1
j.OUTILS_DISPONIBLES["rechercher_web"] = lambda requete="", **_: APPELS.append(("rechercher_web", requete)) or "Le modèle OSI compte 7 couches."
j.OUTILS_DISPONIBLES["lancer_application"] = lambda nom="", **_: APPELS.append(("lancer_application", nom)) or f"{nom} ouvert."
j.OUTILS_DISPONIBLES["supprimer_note"] = lambda numero=0, **_: APPELS.append(("supprimer_note", numero)) or f"Note {numero} supprimée."
j.OUTILS_DISPONIBLES["demander_alimentation"] = lambda **_: APPELS.append(("demander_alimentation",)) or "Extinction programmée."
import happy_agent
happy_agent.rediger = lambda consigne="", donnees="": APPELS.append(("rediger", consigne)) or "# Fiche OSI\n- 7 couches."


def attendre(f, s=8):
    t0 = time.time()
    while time.time() - t0 < s and not f():
        time.sleep(0.03)
    return f()


def etat(n):
    return T.detail(n).get("etat")


def tour(phrase):
    """Un message de l'utilisateur sur le PC (console ou voix) : nouveau tour + réflexes, dans l'ordre de HAPPY."""
    for m in j.MODULES:
        f = getattr(m, "nouveau_tour", None)
        f and f()
    for m in j.MODULES:
        f = getattr(m, "traiter_reflexe", None)
        if f:
            r = f(phrase.lower(), phrase)
            if r:
                return r
    return None


print("=== 0) branchement")
print("   outils pour l'IA :", [n for n in ("confier_tache_fond", "etat_taches_fond", "annuler_tache_fond", "lire_tache_fond")
                                 if n in j.OUTILS_DISPONIBLES and any(t["function"]["name"] == n for t in j.TOOLS)])
print("   réflexes juste après le registre :", j.MODULES.index(T) == j.MODULES.index(j._registre) + 1)
print("   bouton du téléphone branché :", j.ACTIONS_NOTIF.get("tache_fond") is T.action_notification)
print("   permis seul / avec oui :", T._outils_permis(False).get("rechercher_web"), T._outils_permis(False).get("lancer_application"),
      T._outils_permis(False).get("supprimer_note"), "| jamais :", [n for n in ("demander_alimentation", "valider_amelioration", "proteger_pc", "lancer_mission")
                                                                       if n in T._outils_permis(False)])

print("\n=== 1) « en fond : … » : HAPPY travaille seul, le plan avance, il prévient à la fin")
SCENARIOS["OSI"] = [
    {"etape": 1, "pensee": "contenu", "outil": "rechercher_web", "arguments": {"requete": "modèle OSI"}},
    {"etape": 2, "outil": "rediger", "arguments": {"consigne": "fiche courte", "donnees": "7 couches"}},
    {"etape": 3, "outil": "enregistrer_document", "arguments": {"titre": "Fiche OSI", "contenu": "# Fiche OSI\n- 7 couches."}},
    {"etape": 4, "outil": "envoyer_au_telephone", "arguments": {"texte": "# Fiche OSI", "titre": "Fiche OSI"}},
    {"fin": True, "reponse": "Fiche OSI rédigée, enregistrée dans Documents › HAPPY › Plans et envoyée sur ton téléphone."}]
SCENARIOS["_lent"] = "OSI"
r = tour("En fond : prépare-moi une fiche de révision sur le modèle OSI et envoie-la sur mon téléphone")
print("  ", r[:110])
attendre(lambda: (T.detail(1).get("plan") or []) and etat(1) == "en_cours")
d = T.detail(1)
print("   pendant : état", d["etat"], "| titre :", d["titre"], "| plan :", [e["titre"] for e in d["plan"]])
pcts = []
attendre(lambda: pcts.append(T.detail(1)["pct"]) or etat(1) == "terminee")
# La tâche passe à « terminée » AVANT de prévenir puis d'écrire dans la conversation : on attend la dernière de ces étapes.
attendre(lambda: any("[Résultat de la tâche de fond n°1" in m["content"] for m in list(j.historique_conversation)))
d = T.detail(1)
print("   fin : état", d["etat"], "|", d["pct"], "% | plan :", [e["etat"] for e in d["plan"]], "|", d["verification"])
print("   l'avancement a monté pas à pas :", pcts == sorted(pcts) and len(set(pcts)) >= 3)
print("   actions faites seules :", [a[0] for a in APPELS], "| aucune question posée :", QUESTIONS == [])
print("   document :", os.listdir(os.path.join(os.environ["HOME"], "Documents", "HAPPY", "Plans")), "| téléphone :", DEPOTS[-1][0])
print("   prévenu : toast", any("Tâche de fond terminée" in x for x in NOTIFS), "| téléphone", any("Tâche de fond terminée" in x for x in POUSSES),
      "| voix", any("Tâche de fond terminée" in x for x in VOIX))
print("   résultat gardé dans la conversation :", "[Résultat de la tâche de fond n°1" in j.historique_conversation[-1]["content"])
print("   aucune parole d'outil pendant la tâche :", not any(x.startswith("parle:") for x in VOIX))

print("\n=== 2) action irréversible : la tâche attend TON « oui », les autres continuent")
APPELS.clear(); VOIX.clear()
SCENARIOS["ménage"] = [
    {"etape": 1, "outil": "lire_notes", "arguments": {}},
    {"etape": 2, "outil": "supprimer_note", "arguments": {"numero": 3}},
    {"fin": True, "reponse": "Note 3 supprimée."}]
SCENARIOS["météo"] = [{"etape": 1, "outil": "obtenir_meteo", "arguments": {"ville": "Paris"}}, {"fin": True, "reponse": "Il fait beau."}]
j.OUTILS_DISPONIBLES["lire_notes"] = lambda **_: "1. courses 2. sport 3. vieux brouillon"
j.OUTILS_DISPONIBLES["obtenir_meteo"] = lambda ville="", **_: f"{ville} : 12 °C, soleil."
print("  ", T.confier_tache_fond("fais le ménage dans mes notes et supprime le vieux brouillon")[:60])
attendre(lambda: etat(2) == "attend_oui" and bool(QUESTIONS) and any("je peux supprimer une note" in x for x in VOIX))   # question et voix partent juste après
d = T.detail(2)
print("   état :", d["etat"], "| question :", d["question"]["libelle"], "|", d["question"]["genre"])
print("   rien supprimé :", ("supprimer_note", 3) not in APPELS, "| notification à boutons :", QUESTIONS[-1][:3],
      "| dit à voix haute :", any("je peux supprimer une note" in x for x in VOIX))
print("  ", T.confier_tache_fond("regarde la météo à Paris")[:60])
print("   l'autre tâche avance pendant l'attente :", attendre(lambda: etat(3) == "terminee"), "| la 2 attend toujours :", etat(2))
print("   « oui » de l'IA impossible : aucun outil pour répondre :", not any("repondre" in n for n in j.OUTILS_DISPONIBLES if "tache" in n))
T.nouveau_tour(); T.nouveau_tour()          # tu as parlé d'autre chose entre-temps
print("   un « oui » tout court qui ne répond pas à la question ne compte pas :", T.traiter_reflexe("oui", "oui"), "| état :", etat(2))
print("   « oui pour la tâche 2 » :", tour("oui pour la tâche 2"))
attendre(lambda: etat(2) == "terminee")
print("   exécuté une fois :", APPELS.count(("supprimer_note", 3)), "| état :", etat(2))

print("\n=== 3) « non » : la tâche continue sans l'action")
APPELS.clear()
SCENARIOS["Chrome"] = [{"etape": 1, "outil": "lancer_application", "arguments": {"nom": "Chrome"}},
                       {"fin": True, "reponse": "Je n'ai pas ouvert Chrome."}]
T.confier_tache_fond("ouvre Chrome pour préparer ma recherche")
attendre(lambda: etat(4) == "attend_oui")
print("   action visible :", T.detail(4)["question"]["genre"], "|", T.detail(4)["question"]["libelle"])
print("   « non » juste après la question :", tour("non"))
attendre(lambda: etat(4) == "terminee")
print("   rien ouvert :", APPELS == [], "| le modèle l'a su :", any(c == "Chrome" and "Refusé" in v for c, v in VUS))

print("\n=== 4) bouton du téléphone ; voix inconnue refusée")
APPELS.clear()
SCENARIOS["brouillon 2"] = [{"etape": 1, "outil": "supprimer_note", "arguments": {"numero": 2}}, {"fin": True, "reponse": "Supprimée."}]
T.confier_tache_fond("supprime le brouillon 2 de mes notes")
attendre(lambda: etat(5) == "attend_oui")
j._locuteurs = NS(voix_inconnue_recente=lambda: True, confirmation_vocale=lambda: "")
print("   voix inconnue :", tour("oui"), "| état :", etat(5))
j._locuteurs = None
print("   bouton Oui du téléphone :", T.action_notification("5", "oui"))
attendre(lambda: etat(5) == "terminee")
print("   exécuté :", APPELS)

print("\n=== 5) outils interdits, même proposés par l'IA")
APPELS.clear()
SCENARIOS["éteins"] = [{"etape": 1, "outil": "demander_alimentation", "arguments": {"action": "eteindre"}},
                       {"fin": True, "reponse": "Je ne peux pas éteindre le PC dans une tâche de fond."}]
T.confier_tache_fond("quand tu as fini, éteins le PC")
attendre(lambda: etat(6) == "terminee")
print("   extinction jamais appelée :", APPELS == [], "| tâche :", etat(6), "| journal :", T.detail(6)["journal"])

print("\n=== 6) une seule place : la deuxième tâche attend son tour ; « arrête la tâche de fond »")
j.CONFIG["taches_fond_max"] = 1
SCENARIOS["longue"] = [{"etape": 1, "outil": "supprimer_note", "arguments": {"numero": 9}}]
SCENARIOS["courte"] = [{"fin": True, "reponse": "Faite."}]
T.confier_tache_fond("une tâche longue qui attend")
attendre(lambda: etat(7) == "attend_oui")
print("   en attendant le « oui », la place est libre :", T.confier_tache_fond("une tâche courte")[:40], "->", attendre(lambda: etat(8) == "terminee"))
SCENARIOS["bloque"] = [{"etape": 1, "outil": "lire_notes", "arguments": {}}, {"fin": True, "reponse": "ok"}]
SCENARIOS["_lent"] = "bloque"
T.confier_tache_fond("une tâche qui bloque la place")
T.confier_tache_fond("une tâche courte après")
attendre(lambda: etat(9) == "en_cours")
print("   file d'attente :", etat(9), etat(10))
attendre(lambda: etat(10) == "terminee")
print("   puis :", etat(9), etat(10))
print("   où en sont-elles :", tour("où en sont mes tâches de fond ?")[:70])
print("   arrêt :", tour("arrête la tâche de fond 7"))
attendre(lambda: etat(7) == "annulee")
print("   état :", etat(7), "| supprimer_note 9 jamais fait :", ("supprimer_note", 9) not in APPELS)
print("   « annule la tâche 99 » (liste de choses à faire ?) n'est pas pris :", T.traiter_reflexe("annule la tache 99", "annule la tâche 99"))
j.CONFIG["taches_fond_max"] = 2

print("\n=== 7) depuis le téléphone : outils distants seulement")
j._local_lecteur.distant = True
print("   permis à distance :", "lancer_application" in T._outils_permis(True), "rechercher_web" in T._outils_permis(True),
      "confier_tache_fond" in j.OUTILS_DISTANT)
j._local_lecteur.distant = False

print("\n=== 8) HAPPY fermé pendant une tâche : jamais rejouée toute seule")
# Les tâches d'avant ont fini d'écrire leur fichier : sinon l'une d'elles pourrait effacer la tâche ajoutée ici.
attendre(lambda: not any(f.name.startswith("happy-tache-fond-") for f in threading.enumerate()))
liste = json.load(open(T._chemin(), encoding="utf-8"))
liste.append({"id": 50, "objectif": "envoie le mail au prof", "etat": "attend_oui", "plan": [], "journal": [], "debut": time.time()})
open(T._chemin(), "w", encoding="utf-8").write(json.dumps(liste))
T._taches.clear(); T._charger()
d = T.detail(50)
print("   état :", d["etat"], "|", d["erreur"][:60])
print("   relancer :", T.relancer(50)[:40])
print("   interface :", sorted(T.pour_interface()[0].keys())[:6])
