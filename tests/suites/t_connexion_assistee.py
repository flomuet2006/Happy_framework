import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# 7.3 : « Tout connecter pour moi » (passerelle). Faux services « compatibles OpenAI » sur 127.0.0.1, faux presse-papiers,
# fausse ouverture de navigateur : aucun appel extérieur, aucune vraie clé.
import sys, os, time, json, threading, logging
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
os.environ["HOME"] = os.path.abspath("home_assistee_%d" % int(time.time())); os.makedirs(os.environ["HOME"], exist_ok=True)
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE)
import faux_trousseau; faux_trousseau.installer()      # tests/outils : macOS et Linux

CLES = {"gemini": "AIza" + "g" * 30, "mistral": "mistral-secret-key-0123456789abcdef", "openrouter": "sk-or-v1-" + "a" * 40}
MODELES = {"gemini": ["gemini-flash-latest"], "mistral": ["mistral-small-latest"], "openrouter": ["x/y:free"]}


def faire_serveur(nom):
    class Faux(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _json(self, code, d):
            b = json.dumps(d).encode()
            self.send_response(code); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(b)))
            self.end_headers(); self.wfile.write(b)

        def do_GET(self):
            if self.headers.get("Authorization") != "Bearer " + CLES[nom]:
                return self._json(401, {"error": {"message": "Unauthorized"}})
            self._json(200, {"data": [{"id": m} for m in MODELES[nom]]})

        def do_POST(self):
            self.rfile.read(int(self.headers.get("Content-Length", 0)))
            if self.headers.get("Authorization") != "Bearer " + CLES[nom]:
                return self._json(401, {"error": {"message": "Unauthorized"}})
            self._json(200, {"choices": [{"index": 0, "message": {"role": "assistant", "content": "ok"}, "finish_reason": "stop"}]})
    srv = ThreadingHTTPServer(("127.0.0.1", 0), Faux)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


SERVEURS = {k: faire_serveur(k) for k in CLES}
import happy as j
import happy_fournisseurs as F
import happy_passerelle as P
for k, srv in SERVEURS.items():
    F.FOURNISSEURS[k]["url"] = "http://127.0.0.1:%d/v1" % srv.server_port
j._local = None
j.notifier = lambda *a, **k: None
j.client_ia = None


class Capteur(logging.Handler):
    def __init__(self):
        super().__init__(); self.lignes = []

    def emit(self, r):
        self.lignes.append(self.format(r))
CAPTEUR = Capteur(); logging.getLogger().addHandler(CAPTEUR); logging.getLogger().setLevel(logging.DEBUG)

# --- faux environnement : presse-papiers, navigateur, Windows
PRESSE = {"texte": ""}
OUVERTURES = []
VIDAGES = []
P._presse_dispo = lambda: True
P._presse_lire = lambda: PRESSE["texte"]
P._presse_vider = lambda: (VIDAGES.append(1), PRESSE.update(texte=""))
P._ouvrir_page = lambda url: OUVERTURES.append(url)
P.ASSIST_PAS_S = 0.03


def attendre(cond, secondes=30.0):
    fin = time.time() + secondes
    while time.time() < fin:
        if cond():
            return True
        time.sleep(0.03)
    return False


def copier(texte):
    PRESSE["texte"] = texte


def courant():
    return P.assistant_etat()["courant"]


print("=== 1) forme des clés : seul ce qui ressemble à la clé du service attendu est retenu")
print("  Gemini reconnue          :", P.extraire_cle("gemini", CLES["gemini"]) == CLES["gemini"])
print("  guillemets / espaces     :", P.extraire_cle("gemini", '  "%s" \n' % CLES["gemini"]) == CLES["gemini"])
print("  phrase ignorée           :", P.extraire_cle("mistral", "bonjour tout le monde, voici ma clé") == "")
print("  clé d'un AUTRE service   :", P.extraire_cle("mistral", CLES["gemini"]) == "", P.extraire_cle("gemini", CLES["openrouter"]) == "")
print("  trop court ignoré        :", P.extraire_cle("mistral", "abc123") == "")
print("  trop long ignoré         :", P.extraire_cle("mistral", "a" * 400) == "")

print("\n=== 2) pas d'autorisation, pas d'assistant")
r = P.assistant_demarrer(["gemini"], autorise=False)
print("  sans autorisation :", r["ok"], "|", P.assistant_etat()["actif"])
print("  via l'interface sans autorisation :", P.regler("assistant_demarrer", {"services": ["gemini"]})["ok"], "|", len(OUVERTURES), "page ouverte")
print("  Cloudflare et 9router jamais proposés :", not any(x in P.assistant_etat()["a_connecter"] for x in ("Cloudflare Workers AI", "9router (sur ce PC)")))

print("\n=== 3) parcours complet : Gemini -> Mistral (mauvaise clé d'abord) -> OpenRouter passé")
copier(CLES["gemini"])                      # un vieux presse-papiers : ne doit PAS être utilisé tout seul
r = P.regler("assistant_demarrer", {"services": ["gemini", "mistral", "openrouter"], "autorise": True})
print("  démarrage :", r)
print("  page de Gemini ouverte :", attendre(lambda: len(OUVERTURES) >= 1), "|", OUVERTURES[:1] == [F.FOURNISSEURS["gemini"]["cle_url"]])
time.sleep(0.4)
print("  vieux presse-papiers ignoré :", not P.connecte("gemini"), "| courant =", courant())
copier("pas une clé")
time.sleep(0.3)
print("  texte quelconque ignoré :", not P.connecte("gemini"))
copier(CLES["gemini"] + "x")                # forme correcte mais clé fausse : refusée par le service
print("  clé fausse -> message, on attend encore :", attendre(lambda: bool(P.assistant_etat()["message"])), "| courant =", courant())
copier("")
copier(CLES["gemini"])
print("  bonne clé Gemini -> connecté :", attendre(lambda: P.connecte("gemini")))
print("  presse-papiers vidé :", attendre(lambda: PRESSE["texte"] == ""), "| vidages =", len(VIDAGES))
print("  on passe à Mistral :", attendre(lambda: courant() == "mistral"), "| page ouverte :", OUVERTURES[-1] == F.FOURNISSEURS["mistral"]["cle_url"])
copier(CLES["gemini"])                      # la clé de Gemini ne doit pas partir chez Mistral
time.sleep(0.4)
print("  clé de Gemini jamais envoyée à Mistral :", not P.connecte("mistral"), "| courant =", courant())
copier(CLES["mistral"])
print("  bonne clé Mistral -> connecté :", attendre(lambda: P.connecte("mistral")))
print("  on passe à OpenRouter :", attendre(lambda: courant() == "openrouter"))
print("  bouton « Passer ce service » :", P.regler("assistant_passer")["ok"])
print("  assistant terminé :", attendre(lambda: not P.assistant_etat()["actif"]))
e = P.assistant_etat()
print("  bilan :", [(x["id"], x["etat"]) for x in e["resultats"]], "| total =", e["total"])
print("  Gemini et Mistral utilisables par la passerelle :", P.connecte("gemini") and P.connecte("mistral") and not P.connecte("openrouter"))

print("\n=== 4) délai dépassé : on passe au suivant tout seul")
P.ASSIST_DELAI_S = 0.4
copier("")
P.assistant_demarrer(["openrouter"], autorise=True)
print("  rien reçu -> terminé :", attendre(lambda: not P.assistant_etat()["actif"]), "|", [(x["id"], x["etat"]) for x in P.assistant_etat()["resultats"]])
P.ASSIST_DELAI_S = 300

print("\n=== 5) arrêt à tout moment, et rien ne tourne ensuite")
P.assistant_demarrer(["openrouter"], autorise=True)
attendre(lambda: courant() == "openrouter")
print("  arrêt :", P.regler("assistant_arreter")["ok"], "| actif =", P.assistant_etat()["actif"])
copier(CLES["openrouter"])
time.sleep(0.4)
print("  clé copiée après l'arrêt : ignorée :", not P.connecte("openrouter"))
copier("")

print("\n=== 6) Groq : même geste, clé testée avant d'être gardée")
GROQ_OK = "gsk_" + "G" * 30
class FauxGroq(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        ok = self.headers.get("Authorization") == "Bearer " + GROQ_OK
        b = json.dumps({"data": []} if ok else {"error": {"message": "invalid"}}).encode()
        self.send_response(200 if ok else 401); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
sg = ThreadingHTTPServer(("127.0.0.1", 0), FauxGroq); threading.Thread(target=sg.serve_forever, daemon=True).start()
P.GROQ_API = "http://127.0.0.1:%d/openai/v1" % sg.server_port
GARDEES = []
j.definir_cle_api = lambda c: GARDEES.append(c) or True
print("  clé Groq refusée :", P._connecter_groq("gsk_" + "X" * 30)["ok"], "| gardée :", GARDEES == [])
print("  clé Groq valide :", P._connecter_groq(GROQ_OK)["ok"], "| gardée :", GARDEES == [GROQ_OK])
print("  Groq proposé en premier :", P._services_assistables()[0] == "groq")

print("\n=== 7) sécurité : aucune clé dans l'état, les réglages ni les journaux")
tout = json.dumps(P.etat(), ensure_ascii=False) + json.dumps(j.CONFIG, ensure_ascii=False) + "\n".join(CAPTEUR.lignes)
fichier_cfg = os.path.join(os.environ["HOME"], ".happy", "config.json")
if os.path.exists(fichier_cfg):
    tout += open(fichier_cfg, encoding="utf-8").read()
journal = os.path.join(os.environ["HOME"], ".happy", "passerelle.log")
if os.path.exists(journal):
    tout += open(journal, encoding="utf-8").read()
print("  aucune clé visible :", not any(c in tout for c in list(CLES.values()) + [GROQ_OK]))
print("  les clés se relisent depuis le coffre :", P.coffre_lire("gemini") == CLES["gemini"] and P.coffre_lire("mistral") == CLES["mistral"])
print("  rien ne tourne en tâche de fond :", not P.assistant_etat()["actif"])
