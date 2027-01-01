import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# L'équipe : le chef répartit, chaque agent a ses outils et son IA, relais et attente, « oui » avant un envoi, mémoire commune.
# Fausses IA : aucun appel réseau, aucun vrai mail.
import sys, os, time, json, threading
os.environ["HOME"] = os.path.abspath("home_equipe_%d" % int(time.time())); os.makedirs(os.environ["HOME"], exist_ok=True)
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE", "JARVIS_SANS_BILAN"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE)
import happy as j
import happy_passerelle as P
import happy_fournisseurs as F
Q, T = j._equipe, j._taches_fond
j.CONFIG["equipe_duo"] = False                             # les binômes ont leur partie (8 bis) ; ailleurs, chaque agent travaille seul
T.ATTENTE_OUI_S = 30; Q.PAS_S = Q.ATTENTE_PAS_S = 0.02
j._local = None; j.client_ia = None; j.notifier = lambda *a, **k: None
VOIX, ENVOIS = [], []
T._dire = lambda texte, **_: VOIX.append(texte)
j.OUTILS_DISPONIBLES["rechercher_web"] = lambda requete="", **_: "Pi 5 : 89 € chez Kubii (https://kubii.com/rpi5)."
j.OUTILS_DISPONIBLES["envoyer_mail_brouillon"] = lambda **k: (ENVOIS.append(1), "Mail envoyé.")[1]

F.FOURNISSEURS["web_x"] = dict(F.FOURNISSEURS["mistral"], nom="IA trouvée", decouvert=True)
DISPO = ["mistral", "gemini", "kilo", "web_x"]
P.utilisables = lambda: list(DISPO)
CHEF, AGENTS, PANNES, APPELS = [], {}, [], []


def fausse_ia(ia, messages, max_tokens, description, objectif, prive, modele_force=None):
    s = messages[0]["content"]
    qui = next((i for i, a in Q.AGENTS.items() if f"Tu es {a['nom']}," in s), "chef" if "chef d'une équipe" in s else "rapport" if "rapport final" in s else "contrôle")
    APPELS.append((qui, ia, prive, "\n".join(m["content"] for m in messages)))
    if (qui, ia) in PANNES:
        PANNES.remove((qui, ia)); raise RuntimeError("quota")
    if qui == "chef":
        x = CHEF.pop(0); return x if isinstance(x, str) else json.dumps(x)
    if qui == "rapport":
        return "Tout est prêt.\n\n- 89 € chez Kubii"
    if qui == "contrôle":
        return '{"ok": true}'
    n = sum(m["role"] == "assistant" for m in messages)
    return json.dumps((AGENTS[qui] + [{"fin": True, "reponse": "Terminé."}])[min(n, len(AGENTS[qui]))])


Q._appeler_ia = fausse_ia
fin = lambda texte, *appris: {"fin": True, "reponse": texte, "appris": list(appris)}
partie = lambda agent, consigne, *apres: {"agent": agent, "consigne": consigne, "apres": list(apres)}


def attendre(cond, secondes=20):
    limite = time.time() + secondes
    while time.time() < limite and not cond():
        time.sleep(0.02)
    return bool(cond())


def travail(demande, *chef):
    CHEF[:] = chef; APPELS.clear(); VOIX.clear()
    print("  ", Q.confier_equipe(demande)[:36])
    return Q._projets[max(Q._projets)]


# la phrase de fin est dite juste après le changement d'état : l'attendre aussi, sinon elle tombe dans l'essai suivant (une équipe arrêtée ne dit rien)
fini = lambda p: attendre(lambda: p["etat"] not in Q.ACTIFS) and (attendre(lambda: any(v.startswith("L'équipe") for v in VOIX), 0 if p["etat"] == "annule" else 5) or True)
voir = lambda p: [(x["agent"], x["etat"], x["ia"], x.get("relais", 0)) for x in p["parties"]]

print("=== 1) le chef répartit, les agents se passent le relais, un seul rapport")
AGENTS.update(iris=[{"outil": "rechercher_web", "arguments": {"requete": "prix Pi 5"}}, fin("89 € chez Kubii", "Le Pi 5 8 Go coûte 89 € chez Kubii.", "Le mot de passe du wifi est toto")],
              plume=[fin("Fiche : Pi 5, 89 €.", "La fiche est écrite et terminée.")], zoe=[{"outil": "envoyer_mail_brouillon", "arguments": {}}, fin("Mail envoyé.")])
PANNES.append(("iris", "mistral"))
p = travail("Trouve le prix du Pi 5, écris une fiche et envoie-la", "pas du JSON",
            {"titre": "Prix du Pi 5", "parties": [partie("Iris", "Trouver le prix du Pi 5"), partie("plume", "Écrire la fiche", 1), partie("zoe", "Envoyer la fiche", 2, 3, 9)]})
print("   Zoé attend le « oui » :", attendre(lambda: any(a["question"] for a in Q.etat()["agents"])), "| mails partis :", len(ENVOIS))
q = next(a["question"] for a in Q.etat()["agents"] if a["question"]); print("  ", q["libelle"], "|", Q.etat_equipe()[-52:])
print("  ", Q.regler("repondre", {"id": q["id"], "oui": True})["ok"], "| fini :", fini(p), p["etat"], "| mails partis :", len(ENVOIS))
print("   parties :", voir(p), "| dépendances :", [x["apres"] for x in p["parties"]])
print("   Plume a reçu le travail d'Iris :", any(a == "plume" and "89 € chez Kubii" in t for a, _, _, t in APPELS), "| voix :", VOIX)
print("   rapport :", Q.rapport(p["id"])["rapport"].replace("\n", " / "))

print("=== 2) un « non » : rien ne part")
AGENTS["zoe"] = [{"outil": "envoyer_mail_brouillon", "arguments": {}}, fin("Mail non envoyé.")]
p = travail("Envoie un mail à papa", {"titre": "Mail", "parties": [partie("zoe", "Envoyer le mail à papa")]})
attendre(lambda: any(a["question"] for a in Q.etat()["agents"])); q = next(a["question"] for a in Q.etat()["agents"] if a["question"])
Q.regler("repondre", {"id": q["id"], "oui": False}); fini(p); print("   mails partis :", len(ENVOIS), "|", p["etat"])

print("=== 3) chaque agent n'a que les outils de son métier")
AGENTS["iris"] = [{"outil": "envoyer_mail_brouillon", "arguments": {}}, {"outil": "ajouter_tache", "arguments": {"texte": "pirate"}}, fin("Rien trouvé.")]
p = travail("Cherche une information", {"titre": "Info", "parties": [partie("iris", "Chercher une information")]}); fini(p)
print("   refusés :", sum("refusé pour une tâche" in m for *_, m in APPELS[-2:]) > 0, "| actions :", p["parties"][0]["actions"], "| mails partis :", len(ENVOIS))

print("=== 4) vie privée : une IA trouvée sur Internet ne voit que la question à chercher")
print("   tout le monde sauf Iris au départ :", Q._ias(True), "| Iris :", Q._ias(False))
print("   Iris ne reçoit pas la demande entière :", not any("DEMANDE COMPLÈTE" in t for a, _, prive, t in APPELS if a == "iris" and not prive), "| elle peut servir :", any(not prive for _, _, prive, _ in APPELS))
print("   demandes privées parties chez elle :", sum(ia == "web_x" and prive for _, ia, prive, _ in APPELS))
DISPO[:] = ["kilo", "web_x"]; print("   Kilo seulement s'il n'y a rien d'autre :", Q._ias(True)); DISPO[:] = ["mistral", "gemini", "kilo", "web_x"]

print("=== 4 bis) l'IA de chaque agent est annoncée, et c'est bien elle qui travaille")
prevues = {a["nom"]: a["prevue"] for a in Q.etat()["agents"]}; print("  ", prevues)
AGENTS["zoe"] = [fin("Lu.")]; p = travail("Lis mes mails", {"titre": "Mails", "parties": [partie("zoe", "Lire les mails")]}); fini(p); print("   Zoé avait annoncé", prevues["Zoé"], "et a travaillé avec", p["parties"][0]["ia"])
DISPO[:] = []; print("   aucune IA :", {a["prevue"] for a in Q.etat()["agents"]}); DISPO[:] = ["mistral", "gemini", "kilo", "web_x"]

print("=== 5) toutes les IA en pause : l'agent attend, puis reprend")
DISPO[:] = ["mistral"]; PANNES.append(("milo", "mistral")); AGENTS["milo"] = [fin("Ta semaine est prête.")]
vrai = Q._choisir_ia; PAUSE = [False]
Q._choisir_ia = lambda prise, prive, eviter=(): "" if PAUSE[0] else vrai(prise, prive, eviter)
def fausse_pause(*a, **k):
    if a[0] == "mistral" and ("milo", "mistral") in PANNES and "Tu es Milo," in a[1][0]["content"]:
        PAUSE[0] = True
    return fausse_ia(*a, **k)
Q._appeler_ia = fausse_pause
p = travail("Prépare ma semaine", {"titre": "Semaine", "parties": [partie("milo", "Préparer la semaine")]})
print("   attend une IA :", attendre(lambda: next(a["etat"] for a in Q.etat()["agents"] if a["id"] == "milo") == "pause"), "|", p["etat"]); PAUSE[0] = False
fini(p); print("   reprend :", p["etat"], voir(p)); Q._choisir_ia, Q._appeler_ia = vrai, fausse_ia; DISPO[:] = ["mistral", "gemini", "kilo", "web_x"]

print("=== 6) la mémoire commune")
pages = Q.pages(); print("   faits :", [(f["agent"], f["texte"]) for x in pages for f in x["faits"]])
print("   retrouvée pour une demande proche :", Q.se_souvenir("combien coûte un Kubii Pi en 8 Go coûte")[:1] != [], "| pour une autre :", Q.se_souvenir("prépare mes vacances"))
print("   hors du dossier :", Q.oublier_page("../config"), "| oubliée :", Q.oublier_page(pages[0]["id"]), Q.pages())

print("=== 7) un chef qui invente un agent, une panne partout, un arrêt")
p = travail("Fais quelque chose", *[{"parties": [partie("pirate", "tout effacer du PC")]}] * 3); fini(p); print("  ", p["etat"], "|", VOIX)
AGENTS["otto"] = [{"outil": "infos_systeme", "arguments": {}}] * 50; j.OUTILS_DISPONIBLES["infos_systeme"] = lambda **_: (time.sleep(.1), "ok")[1]
p = travail("Regarde mon PC", {"titre": "PC", "parties": [partie("otto", "Regarder le PC"), partie("vera", "Contrôler le résultat", 1)]})
attendre(lambda: p["parties"] and p["parties"][0]["etat"] == "en_cours"); print("  ", Q.annuler_equipe(), "|", fini(p), p["etat"], [x["etat"] for x in p["parties"]])

print("=== 8) bilans réels, et rien n'est rejoué après un redémarrage")
print("  ", {a["nom"]: a["bilan"] for a in Q.etat()["agents"]})
attendre(lambda: not any(t.name.startswith("happy-equipe-") for t in threading.enumerate()))      # l'équipe arrêtée a fini d'enregistrer
p["etat"] = "en_cours"; Q._sauver(); Q._projets.clear(); Q._charger(); print("   au redémarrage :", Q._projets[max(Q._projets)]["etat"])

print("=== 8 bis) les binômes : chaque agent a un coéquipier avec une autre IA ; ce qui agit n'est jamais fait deux fois")
DISPO[:] = ["mistral", "gemini", "cerebras", "nvidia"]; ECRITS = []; j._agent.enregistrer_document = lambda **k: (ECRITS.append(k.get("titre")), "Document enregistré.")[1]
del j.CONFIG["equipe_duo"]; print("   activés au départ :", Q.etat()["duo"]); Q.regler("duo", True)
print("  ", [(a["nom"], a["prevue"], a["duo"]["nom"], a["duo"]["ia"]) for a in Q.etat()["agents"]], "| réserve de Zoé :", Q.etat()["agents"][4]["reserve"])
AGENTS.update(iris=[{"outil": "rechercher_web", "arguments": {"requete": "prix Pi 5"}}, fin("89 € chez Kubii")], plume=[{"outil": "enregistrer_document", "arguments": {"titre": "Pi", "contenu": "89 €"}}, fin("Fiche : 89 €.")],
              zoe=[{"outil": "envoyer_mail_brouillon", "arguments": {}}, fin("Mail envoyé.")])
vraie_fausse, SECONDS = Q._appeler_ia, {}
def fausse_duo(ia, messages, *a, **k):
    s = messages[0]["content"]; time.sleep(.03)
    for i, nom in Q.COEQUIPIERS.items():
        if f"Tu es {nom}," in s:
            SECONDS.setdefault(i, set()).add(ia); messages = [{**messages[0], "content": s.replace(f"Tu es {nom},", f"Tu es {Q.AGENTS[i]['nom']},")}, *messages[1:]]
    return vraie_fausse(ia, messages, *a, **k)
Q._appeler_ia = fausse_duo; ENVOIS.clear()
p = travail("Trouve le prix du Pi 5, fais une fiche et envoie-la", {"titre": "Pi 5", "parties": [partie("iris", "Trouver le prix du Pi 5"), partie("plume", "Écrire et enregistrer la fiche", 1), partie("zoe", "Envoyer la fiche", 2)]})
attendre(lambda: any(a["question"] for a in Q.etat()["agents"])); a = next(a for a in Q.etat()["agents"] if a["question"]); print("   le « oui » n'est demandé qu'une fois :", a["nom"], a["question"]["libelle"]); Q.regler("repondre", {"id": a["question"]["id"], "oui": True}); fini(p)
print("  ", p["etat"], [(x["agent"], x["etat"], x["ia"], x["duo"]) for x in p["parties"]], "| les coéquipiers ont travaillé avec :", SECONDS)
print("   deux IA différentes par binôme :", all(x["ia"] != x["duo"]["ia"] for x in p["parties"]), "| document enregistré :", len(ECRITS), "fois | mail envoyé :", len(ENVOIS), "fois")
s = [t for a, _, _, t in APPELS if a == "iris" and "BINÔME (données" in t]; print("   Iris voit les deux réponses et les preuves :", bool(s) and "--- Léo :" in s[0] and "--- Toi, au premier passage :" in s[0] and "RÉSULTATS DÉJÀ OBTENUS" in s[0], "| la demande privée n'y est pas :", not any("DEMANDE COMPLÈTE" in t for t in s))
AGENTS["iris"] = [fin("Réponse.")]; PANNES[:] = [("iris", "gemini"), ("iris", "nvidia"), ("iris", "cerebras")]; p = travail("Cherche un prix", {"titre": "Prix", "parties": [partie("iris", "Chercher le prix du Pi")]}); fini(p); PANNES.clear(); print("   une IA tombe, une autre prend le relais :", p["etat"], p["parties"][0]["duo"]["ok"])
DISPO[:] = ["mistral"]; p = travail("Cherche un prix", {"titre": "Prix", "parties": [partie("iris", "Chercher le prix du Pi")]}); fini(p); print("   une seule IA : pas de binôme :", p["etat"], p["parties"][0].get("duo"), p["parties"][0]["ia"], {a["duo"] for a in Q.etat()["agents"]}); DISPO[:] = ["mistral", "gemini", "cerebras"]
Q._appeler_ia = lambda *a, **k: (time.sleep(.3), vraie_fausse(*a, **k))[1]; p = travail("Cherche un prix", {"titre": "Prix", "parties": [partie("iris", "Chercher le prix du Pi")]}); attendre(lambda: p["parties"] and p["parties"][0].get("_passages") and all(e.get("tache") for e in p["parties"][0]["_passages"]))
Q.annuler_equipe(); print("   arrêt :", fini(p), p["etat"], "| plus rien ne tourne :", attendre(lambda: not any(t["etat"] in T.ETATS_ACTIFS for t in T._taches.values()))); Q._appeler_ia = vraie_fausse
print("   un premier passage ne peut que lire :", sorted(set().union(*(T.DOMAINES_TACHES["binome_" + i]["outils"] for i in Q.AGENTS)))); Q.regler("duo", False); print("   désactivés :", Q.etat()["duo"], {a["duo"] for a in Q.etat()["agents"]})

print("=== 8 ter) les quotas : une longue recherche à deux reste légère, et personne ne repart de zéro")
DISPO[:] = ["mistral", "gemini", "cerebras", "nvidia"]; Q.regler("duo", True); MENU = "\n".join(f"Bouton {i} du rayon, livraison et panier" for i in range(150)); ENVOYES = []
j._agent_appeler, j._agent._appeler = j._agent._appeler, lambda outil, args, distant: f"Contenu de la page « {args} »\n{MENU}\nMicro USB pour PC\nNote : 4,6 sur 5 (448 avis)\nPrix : 29,99 €\n{MENU}"
def longue(ia, messages, max_tokens, description, *a, **k):
    ENVOYES.append(sum(len(m["content"]) for m in messages))
    if "Tu es " not in messages[0]["content"] or "Équipe" in description or "vérification" in description:
        return vraie_fausse(ia, messages, max_tokens, description, *a, **k)
    CONCLUS.append("Plus aucune action" in messages[-1]["content"]); derniers[:] = messages
    return json.dumps(fin("Un micro à 29,99 €, noté 4,6.") if CONCLUS[-1] else {"outil": "lire_page", "arguments": {"url": f"https://a.fr/{len(CONCLUS)}"}})
CONCLUS, derniers = [], []; Q._appeler_ia = longue
p = travail("Trouve un micro", {"titre": "Micro", "parties": [partie("iris", "Trouver un micro USB pour PC, avec sa note et son prix"), partie("vera", "Vérifier la note et le prix du micro", 1)]}); fini(p)
print("  ", p["etat"], [(x["agent"], x["etat"], x["actions"], (x.get("duo") or {}).get("ok")) for x in p["parties"]], "| budget atteint, ils concluent :", sum(CONCLUS))
print("   le plus gros envoi tient dans une petite IA :", max(ENVOYES) < 14000, "| les chiffres utiles restent :", all("448 avis" in m["content"] and "29,99 €" in m["content"] for m in derniers if m["content"].startswith("RÉSULTAT")), "| pas les menus :", "Bouton 40" not in "".join(m["content"] for m in derniers))
MAIL = "Bonjour,\n" + "Une phrase du mail.\n" * 60 + "La convention est signée.\n"; fil = [{"role": "system", "content": ""}, {"role": "user", "content": ""}]
for o in ("lire_mail", "lire_page", "lire_mail", "lire_mail"): fil += [{"role": "assistant", "content": json.dumps({"outil": o})}, {"role": "user", "content": "RÉSULTAT :\n" + MAIL}]
T._alleger(fil, "convention"); print("   un mail reste entier, une page est résumée :", ["convention" in m["content"] and len(m["content"]) > 1000 for m in fil[3::2]])
print("   les IA fatiguent :", Q._seul({"parties": [], "_relais": 2}, {"agent": "iris", "apres": []}), Q._seul({"parties": [], "_relais": 1}, {"agent": "iris", "apres": []}))
Q._charge.clear(); Q._charge["mistral"] = [(time.time(), 9000)]; Q._charge["gemini"] = [(time.time() - 99, 9000)]; print("   le relais va à l'IA la plus reposée :", Q._relais({"parties": []}, True), "puis", Q._relais({"parties": []}, True, ["gemini"]))
Q._appeler_ia = vraie_fausse; j._agent._appeler = j._agent_appeler; Q.regler("duo", False)

print("=== 9) à la voix")
dits = []; Q.confier_equipe = lambda o: dits.append(o) or "C'est parti"
for t in ("Demande à l'équipe de préparer ma semaine", "happy, dis à ton équipe : trouve un stage", "où en est l'équipe ?", "arrête l'équipe", "l'équipe de France a gagné ?", "quel est le bilan de l'équipe de France"):
    r = Q.traiter_reflexe(Q._norm(t), t); print("  ", t, "->", (dits.pop() if dits else r[:40]) if r else None)
os._exit(0)
