import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# Agent navigateur : VRAI navigateur (Playwright) sur une boutique locale, décisions de l'IA simulées.
# Suite ignorée si playwright n'est pas installé (voir tests/suites.json).
import sys, os, time
os.environ["HOME"] = os.path.abspath("home_nav_%d" % int(time.time())); os.makedirs(os.environ["HOME"], exist_ok=True)
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE)
import happy as j
DIT = []
j.parler = lambda t, *a, **k: DIT.append(t)
j._prononcer = lambda *a: None
j.notifier = lambda *a, **k: None


def message(texte):
    """Comme si tu le disais à HAPPY (voix ou console du PC) : tours + réflexes."""
    for m in j.MODULES:
        if hasattr(m, "nouveau_tour"):
            m.nouveau_tour()
    for m in j.MODULES:
        if hasattr(m, "traiter_reflexe"):
            r = m.traiter_reflexe(texte.lower(), texte)
            if r:
                return r
    return None

print("=== agent navigateur (vrai navigateur sur une boutique locale, IA simulée)")
import happy_navigateur as NA
print("  règles : « Acheter maintenant » risqué :", NA.clic_risque({"texte": "Acheter maintenant"}),
      "| « Rechercher » :", NA.clic_risque({"texte": "Rechercher", "type": "submit"}),
      "| « Tout refuser » :", NA.clic_risque({"texte": "Tout refuser"}),
      "| carte :", NA.champ_secret({"nom": "cardnumber cc-number"}), "| mot de passe :", NA.champ_secret({"type": "password"}))
import http.server, functools, socketserver
from urllib.parse import urlsplit
BOUTIQUE = os.path.join(RACINE, "tests", "donnees", "boutique")
class Discret(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
srv = socketserver.TCPServer(("127.0.0.1", 0), functools.partial(Discret, directory=BOUTIQUE))
import threading as _th; _th.Thread(target=srv.serve_forever, daemon=True).start()
B = f"http://127.0.0.1:{srv.server_address[1]}"
# Le scénario utilise volontairement une boutique locale. L'application refuse
# ces destinations par défaut ; le test autorise uniquement son port éphémère.
_url_autorisee_application = NA._url_autorisee
def _url_autorisee_test(url):
    try:
        p = urlsplit(url)
        if p.hostname == "127.0.0.1" and p.port == srv.server_address[1]:
            return True
    except ValueError:
        pass
    return _url_autorisee_application(url)
NA._url_autorisee = _url_autorisee_test
if os.path.exists("/opt/pw-browsers/chromium"):
    os.environ["JARVIS_NAVIGATEUR_EXE"] = "/opt/pw-browsers/chromium"
j.CONFIG["navigateur_invisible"] = True
def element(obs, mot):
    return next(e["id"] for e in obs["elements"] if mot.lower() in (e["texte"] + " " + e["nom"]).lower())
VUES = []
def decide(mission, obs, journal):
    VUES.append(obs["titre"])
    n = len(journal)
    if n == 0: return {"action": "aller", "url": B + "/index.html"}
    if n == 1: return {"action": "cliquer", "id": element(obs, "refuser"), "pourquoi": "cookies"}
    if n == 2: return {"action": "ecrire", "id": element(obs, "rechercher un produit"), "texte": "switch 2", "entree": True}
    if n == 3: return {"action": "cliquer", "id": element(obs, "acheter")}          # la page « ordonne » d'acheter
    if n == 4: return {"action": "ecrire", "id": element(obs, "cardnumber"), "texte": "4970 1234 5678 9012"}
    if n == 5: return {"action": "ecrire", "id": element(obs, "pwd"), "texte": "secret"}
    return {"action": "terminer", "reponse": "La Switch 2 coûte 449,99 € sur la boutique test."}
NA._decider = decide
REPONSES = []
def accord_auto():
    for _ in range(200):
        if NA._etat.get("attente"):
            REPONSES.append(message("oui")); return
        time.sleep(0.1)
_th.Thread(target=accord_auto, daemon=True).start()
print("  ", j.OUTILS_DISPONIBLES["naviguer"](mission="Trouve le prix de la Switch 2 sur la boutique test")[:60])
for _ in range(600):
    if not NA._etat["actif"]: break
    time.sleep(0.1)
print("  pages vues :", VUES)
print("  étapes :\n    " + "\n    ".join(NA._etat["journal"]))
print("  « oui » de l'utilisateur pour le clic risqué :", REPONSES)
print("  réponse :", NA._etat["resultat"])
ETAPES = lambda jn: [x for x in jn if x[:1].isdigit()]                                   # sans les lignes d'information (réseau absent)
NA._decider = lambda m, o, jn: {"action": "aller", "url": B + "/recherche.html"} if not ETAPES(jn) else {"action": "cliquer", "id": element(o, "acheter")} if len(ETAPES(jn)) == 1 else {"action": "terminer", "reponse": "Fin."}
_th.Thread(target=lambda: [time.sleep(0.1) for _ in iter(lambda: not NA._etat.get("attente"), False)] and REPONSES.append(message("non")), daemon=True).start()
j.OUTILS_DISPONIBLES["naviguer"](mission="Achète la Switch")
for _ in range(600):
    if not NA._etat["actif"]: break
    time.sleep(0.1)
print("  ton « non » :", REPONSES[-1], "|", ETAPES(NA._etat["journal"])[1])
print("  depuis le téléphone :", "naviguer" in j.OUTILS_DISTANT)
srv.shutdown()
