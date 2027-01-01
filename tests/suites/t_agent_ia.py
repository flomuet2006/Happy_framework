import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# Garde-fou du navigateur : Entrée n'envoie pas un formulaire sans ton « oui », et lance une recherche sans rien demander.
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
import ipaddress
NA._adresses_hote = lambda hote, port: (ipaddress.ip_address("93.184.215.14"),) if not hote.startswith(("127.", "localhost")) else (ipaddress.ip_address("127.0.0.1"),)   # sites simulés : aucune vraie demande DNS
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

# Le pilotage par l'IA (happy_cerveau_ia) n'est plus branché : HAPPY navigue avec son cerveau local. Reste ici le garde-fou.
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
NA._attendre_accord = lambda d, a: demandes.append(d) or True
print("  ", NA._executer(page, {"action": "ecrire", "id": 1, "texte": "salut", "entree": True}, obs, threading.Event()), "| avec ton « oui » :", "ENVOYÉ" in demandes)
for nom in ("q", "sb_form_q", "Rechercher un produit", "search", "message", "Questions", "email"):
    print("   champ", repr(nom), ": recherche" if NA.champ_de_recherche({"nom": nom}) else ": formulaire")
srv.shutdown()
