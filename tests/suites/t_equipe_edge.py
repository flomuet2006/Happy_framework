import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# L'équipe pilote Edge : VRAI navigateur (Playwright) sur une boutique locale, IA et choix de navigation simulés.
# Suite ignorée si playwright n'est pas installé (voir tests/suites.json).
import sys, os, time, json, threading, http.server, functools, socketserver
from urllib.parse import urlsplit
os.environ["HOME"] = os.path.abspath("home_eq_edge_%d" % int(time.time())); os.makedirs(os.environ["HOME"], exist_ok=True)
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE", "JARVIS_SANS_BILAN"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE)
import happy as j
import happy_navigateur as NA
import happy_passerelle as P
Q, T = j._equipe, j._taches_fond
Q.PAS_S = Q.ATTENTE_PAS_S = 0.02
j._local = None; j.client_ia = None; j.notifier = lambda *a, **k: None
VOIX = []
j.parler = lambda t, *a, **k: VOIX.append(t); j._prononcer = lambda *a: None; T._dire = lambda t, **_: VOIX.append(t)
P.utilisables = lambda: ["mistral", "gemini"]


class Discret(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass


srv = socketserver.ThreadingTCPServer(("127.0.0.1", 0), functools.partial(Discret, directory=os.path.join(RACINE, "tests", "donnees", "boutique")))
threading.Thread(target=srv.serve_forever, daemon=True).start()
PORT = srv.server_address[1]; B = f"http://127.0.0.1:{PORT}"
_vraie_regle = NA._url_autorisee                       # l'application refuse les adresses locales ; le test n'ouvre que son port
NA._url_autorisee = lambda url: (urlsplit(url).hostname, urlsplit(url).port) == ("127.0.0.1", PORT) or _vraie_regle(url)
if os.path.exists("/opt/pw-browsers/chromium"):
    os.environ["JARVIS_NAVIGATEUR_EXE"] = "/opt/pw-browsers/chromium"
j.CONFIG["navigateur_invisible"] = True
PAS = []


def element(obs, mot):
    return next(e["id"] for e in obs["elements"] if mot in (e["texte"] + " " + e["nom"]).lower())


def decide(mission, obs, journal):
    PAS.append(obs["titre"])
    if "sans fin" in mission or len(PAS) == 1:
        return {"action": "aller", "url": B + "/recherche.html"}
    if len(PAS) == 2:
        return {"action": "cliquer", "id": element(obs, "acheter")}
    return {"action": "terminer", "reponse": "La Switch 2 coûte 449,99 €."}


NA._decider = decide
AGENTS, RECUS = {}, []


def fausse_ia(ia, messages, max_tokens, description, objectif, prive, modele_force=None):
    s = messages[0]["content"]
    qui = next((i for i, a in Q.AGENTS.items() if f"Tu es {a['nom']}," in s), "")
    if "chef d'une équipe" in s:
        return json.dumps(CHEF)
    if "rapport final" in s:
        return "Prix trouvé : 449,99 €."
    if not qui:
        return '{"ok": true}'
    RECUS.append((qui, messages[-1]["content"]))
    n = sum(m["role"] == "assistant" for m in messages)
    return json.dumps((AGENTS[qui] + [{"fin": True, "reponse": "Terminé."}])[min(n, len(AGENTS[qui]))])


Q._appeler_ia = fausse_ia
naviguer = lambda mission: {"outil": "naviguer", "arguments": {"mission": mission}}


def attendre(cond, secondes=60):
    limite = time.time() + secondes
    while time.time() < limite and not cond():
        time.sleep(0.02)
    return bool(cond())


def lancer(agent, mission):
    global CHEF
    CHEF = {"titre": "Boutique", "parties": [{"agent": agent, "consigne": mission, "apres": []}]}
    AGENTS[agent] = [naviguer(mission), {"fin": True, "reponse": "449,99 €."}]
    PAS.clear(); RECUS.clear(); VOIX.clear()
    Q.confier_equipe(mission)
    return Q._projets[max(Q._projets)]


fini = lambda p: attendre(lambda: p["etat"] not in Q.ACTIFS)
question = lambda: next((a["question"] for a in Q.etat()["agents"] if a["id"] == "iris" and a["question"]), None)
clic = lambda: next((x.split(". ", 1)[1] for x in NA._etat["journal"] if "clic" in x), "aucun clic")
rapport = lambda: any("449,99 €" in m for a, m in RECUS if a == "iris")

print("=== 1) Iris pilote Edge, s'arrête avant l'achat, et repart avec ton « oui »")
p = lancer("iris", "Trouve le prix de la Switch 2 sur la boutique test")
print("   Edge attend :", attendre(lambda: question() is not None)); q = question()
print("  ", q["id"], "|", q["libelle"].split(" (")[0], "|", q["genre"], "|", Q.etat_equipe().split(" (")[0][-60:])
print("  ", Q.regler("repondre", {"id": "edge", "oui": True})["message"], "| fini :", fini(p), p["etat"], "|", clic())
print("   Iris a reçu le rapport d'Edge :", rapport(), "| Edge ne parle pas à la place de l'équipe :", not any(v.startswith("La Switch 2") for v in VOIX))
print("   plus rien à répondre :", Q.regler("repondre", {"id": "edge", "oui": True}))

print("=== 2) ton « non » : pas de clic")
p = lancer("iris", "Achète la Switch"); attendre(lambda: question() is not None)
print("  ", Q.regler("repondre", {"id": "edge", "oui": False})["message"], "|", fini(p), p["etat"], "|", clic())

print("=== 3) arrêter l'équipe arrête Edge")
p = lancer("iris", "Mission sans fin"); attendre(lambda: len(PAS) >= 2)
print("   Edge travaille :", NA._etat["actif"], "|", Q.annuler_equipe(), "|", fini(p), p["etat"], "| Edge arrêté :", attendre(lambda: not NA._etat["actif"], 20))

print("=== 4) les autres agents et les tâches de fond n'y ont pas droit")
p = lancer("otto", "Ouvre la boutique"); fini(p)
print("   Otto refusé :", any("refusé pour une tâche" in m for _, m in RECUS), "| Edge ouvert :", bool(PAS))
print("   tâche de fond ordinaire :", "naviguer" in T._permis_tache({"objectif": "x"}, False), "| Iris depuis le téléphone :", "naviguer" in T._permis_tache({"objectif": "x", "domaine": "equipe_iris"}, True))

print("=== 5) Edge déjà pris : Iris est prévenue, rien n'est cassé")
NA._etat["actif"], NA._etat["mission"] = True, "autre"
p = lancer("iris", "Cherche un prix"); print("  ", fini(p), p["etat"], "|", any("déjà occupé" in m for _, m in RECUS)); NA._etat["actif"] = False
os._exit(0)
