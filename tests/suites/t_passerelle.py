import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# 7.1 : passerelle IA. Trois fournisseurs actuels simulés tournent sur 127.0.0.1 ; chacun obéit à un scénario
# (ok, limite 429, clé refusée 401, panne 503). Aucun appel réseau extérieur. Groq est simulé.
import sys, os, time, json, threading, logging, socket
from types import SimpleNamespace as NS
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
os.environ["HOME"] = os.path.abspath("home_passerelle_%d" % int(time.time())); os.makedirs(os.environ["HOME"], exist_ok=True)
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE)
import faux_trousseau; faux_trousseau.installer()      # tests/outils : macOS et Linux

CLES = {"gemini": "cle-gemini-secrete-1", "mistral": "cle-mistral-secrete-3", "openrouter": "cle-openrouter-secrete-4"}
SCENARIO = {k: "ok" for k in CLES}
RECUS = {k: [] for k in CLES}
EPUISES = set()
MODELES = {"gemini": ["gemini-flash-latest"], "mistral": ["mistral-small-latest"], "openrouter": ["x/y:free"]}


def faire_serveur(nom):
    class Faux(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _json(self, code, d, entetes=None):
            b = json.dumps(d).encode()
            self.send_response(code); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(b)))
            for k, v in (entetes or {}).items():
                self.send_header(k, v)
            self.end_headers(); self.wfile.write(b)

        def do_GET(self):
            if self.headers.get("Authorization") != "Bearer " + CLES[nom]:
                return self._json(401, {"error": {"message": "Unauthorized"}})
            self._json(200, {"data": [{"id": m} for m in MODELES[nom]]})

        def do_POST(self):
            corps = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))
            if self.headers.get("Authorization") != "Bearer " + CLES[nom]:
                return self._json(401, {"error": {"message": "Unauthorized"}})
            RECUS[nom].append(corps)
            s = SCENARIO[nom]
            if corps.get("model") in EPUISES:
                return self._json(429, {"error": {"message": "Quota exceeded"}})
            if s == "limite":
                return self._json(429, {"error": {"message": "Quota exceeded"}}, {"retry-after": "1200"})
            if s == "cle":
                return self._json(401, {"error": {"message": "Invalid API Key"}})
            if s == "panne":
                return self._json(503, {"error": {"message": "unavailable"}})
            self._json(200, {"choices": [{"index": 0, "message": {"role": "assistant", "content": "Réponse de " + nom + "."}, "finish_reason": "stop"}],
                             "usage": {"total_tokens": 7}})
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
NOTIFS = []
j.notifier = lambda t, *a, **k: NOTIFS.append(t)
j._REMPLACEMENT["dernier_controle"] = time.time()
j.MODELES_SECOURS_AUTO = []
j.client_ia = None                       # on commence sans Groq du tout

# surveille les journaux : aucune clé ne doit y apparaître
class Capteur(logging.Handler):
    def __init__(self):
        super().__init__(); self.lignes = []

    def emit(self, r):
        self.lignes.append(self.format(r))
CAPTEUR = Capteur(); logging.getLogger().addHandler(CAPTEUR); logging.getLogger().setLevel(logging.DEBUG)

MSG = [{"role": "user", "content": "Bonjour, sers-moi la même demande partout."}]


def demander(**k):
    rep, m = j.creer_completion(j.MODELE_IA, MSG, **k)
    return rep.choices[0].message.content, m


def appels():
    return {k: len(v) for k, v in RECUS.items() if v}


def vider():
    for v in RECUS.values():
        v.clear()
    NOTIFS.clear()


print("=== 1) UN SEUL fournisseur connecté (sans Groq)")
print("  avant connexion : prêt =", P.pret(), "| ia_disponible =", j.ia_disponible(), "| pastille =", P.etat()["pastille"])
print("  mauvaise clé :", P.connecter("gemini", "mauvaise"))
print("  rien d'enregistré :", not P.connecte("gemini"))
r = P.connecter("gemini", CLES["gemini"])
print("  bonne clé :", r, "| modèle choisi :", j.CONFIG["passerelle_modeles"].get("gemini"))
print("  prêt =", P.pret(), "| ia_disponible =", j.ia_disponible(), "| pastille =", P.etat()["pastille"], "| actif =", P.etat()["actif"])
vider()
print("  réponse :", demander())
print("  clé jamais dans les réglages :", CLES["gemini"] not in json.dumps(j.CONFIG))
fichier_cfg = os.path.join(os.environ["HOME"], ".happy", "config.json")
print("  clé jamais dans config.json :", (CLES["gemini"] not in open(fichier_cfg, encoding="utf-8").read()) if os.path.exists(fichier_cfg) else True)
if os.name != "nt":
    mode = os.stat(os.path.join(os.environ["HOME"], ".happy", "coffre.dat")).st_mode & 0o777
    if mode != 0o600:                                    # dit seulement s'il y a un souci : la sortie attendue est la même partout
        print("  coffre lisible par d'autres :", oct(mode))
print("  la clé se relit depuis le coffre :", P.coffre_lire("gemini") == CLES["gemini"])
print("  services non connectés ignorés sans bruit (aucune notification) :", NOTIFS == [])

print("\n=== 2) LIMITE simulée sur le premier : la bascule se fait, même demande, même contexte")
for f in ("openrouter", "mistral"):
    P.connecter(f, CLES[f])
vider(); SCENARIO["gemini"] = "limite"
print("  ordre :", P.ordre()[:4])
print("  réponse :", demander())
relais = next((f for f in ("openrouter", "mistral") if RECUS[f]), None)
print("  relais utilisé :", relais, "| demande identique :",
      bool(relais and RECUS["gemini"][0]["messages"] == RECUS[relais][0]["messages"]))
print("  notification :", NOTIFS)
print("  Gemini en pause (raison, ~durée) :", P._pause["gemini"]["raison"], round(P._restant("gemini") / 60), "min (délai donné par le service)")
print("  état :", [(l["id"], l["etat"]) for l in P.etat()["fournisseurs"] if l["etat"] != "absent"], "| pastille =", P.etat()["pastille"], "| actif =", P.etat()["actif"])
vider()
print("  2e demande : Gemini n'est plus appelé :", demander()[0], appels())

print("\n=== 3) Retour automatique quand le service redevient disponible")
SCENARIO["gemini"] = "ok"; vider()
P._pause["gemini"]["jusqua"] = time.time() - 1
print("  réponse :", demander()[0], appels(), "| pastille =", P.etat()["pastille"])
print("  journal :", [(x["de"], x["vers"], x["raison"]) for x in P.journal(5)])

print("\n=== 4) Clé refusée -> « à reconnecter » + bascule ; la reconnexion remet le service")
SCENARIO["gemini"] = "cle"; vider()
print("  réponse :", demander()[0], "| notification :", NOTIFS)
print("  état Gemini :", [l["etat"] for l in P.etat()["fournisseurs"] if l["id"] == "gemini"], "| marqué dans les réglages :", j.CONFIG["passerelle_reconnecter"])
print("  pas d'acharnement : Gemini appelé", len(RECUS["gemini"]), "fois")
SCENARIO["gemini"] = "ok"
print("  reconnexion :", P.connecter("gemini", CLES["gemini"]), "| état :", [l["etat"] for l in P.etat()["fournisseurs"] if l["id"] == "gemini"])

print("\n=== 5) Panne serveur : un 2e essai, puis bascule")
SCENARIO["gemini"] = "panne"; vider()
print("  réponse :", demander()[0], "| Gemini appelé", len(RECUS["gemini"]), "fois (essai + 1 nouvel essai)")
SCENARIO["gemini"] = "ok"; P._pause.clear()

print("\n=== 6) TOUS en pause : message clair avec le temps estimé")
for f in ("gemini", "openrouter", "mistral"):
    SCENARIO[f] = "limite"
vider(); P._pause.clear()
try:
    demander(); print("  FAUX : une réponse est arrivée")
except Exception as e:
    print("  erreur :", type(e).__name__, "|", getattr(e, "message_utilisateur", str(e)))
print("  notification :", NOTIFS)
print("  pastille =", P.etat()["pastille"], "| actif =", repr(P.etat()["actif"]))
vider()
try:
    demander()
except Exception as e:
    print("  2e demande, aucun service appelé :", appels() == {}, "|", getattr(e, "message_utilisateur", ""))
print("  test depuis la page Mes IA :", P.tester())
for f in ("gemini", "openrouter", "mistral"):
    SCENARIO[f] = "ok"
P._pause.clear()

print("\n=== 7) AUCUNE connexion internet (services injoignables)")
anciennes = {k: F.FOURNISSEURS[k]["url"] for k in CLES}
for k in CLES:
    s = socket.socket(); s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]; s.close()          # port fermé : « connexion refusée »
    F.FOURNISSEURS[k]["url"] = "http://127.0.0.1:%d/v1" % port
vider(); NOTIFS.clear()
err = None
try:
    demander(); print("  FAUX")
except Exception as e:
    err = e
    print("  erreur :", getattr(e, "message_utilisateur", str(e)))
print("  catégorie transmise au reste de HAPPY :", j.classer_erreur_ia(err), "| message affiché :", j.message_erreur_ia(err))
for k, url in anciennes.items():
    F.FOURNISSEURS[k]["url"] = url
    SCENARIO[k] = "ok"
P._pause.clear()

print("\n=== 8) Groq en premier, la passerelle en relais")
class ErreurGroq(Exception):
    def __init__(self, message, status_code=429):
        super().__init__(message); self.status_code = status_code
GROQ = {"panne": None}
def creer(model, messages, **k):
    if GROQ["panne"]:
        raise GROQ["panne"]
    return NS(choices=[NS(message=NS(content="Réponse de Groq.", tool_calls=None), finish_reason="stop")], usage=None)
j.client_ia = NS(chat=NS(completions=NS(create=creer)), models=NS(list=lambda: NS(data=[NS(id=j.MODELE_IA, created=1)])))
vider()
print("  Groq OK :", demander()[0], appels(), "| pastille =", P.etat()["pastille"], "| actif =", P.etat()["actif"])
GROQ["panne"] = ErreurGroq("Rate limit reached. Please try again in 20s.", 429); j._GROQ_SATURE_JUSQUA = 0; vider()
print("  Groq saturé :", demander()[0], appels(), "| pastille =", P.etat()["pastille"], "| actif =", P.etat()["actif"])
GROQ["panne"] = None; j._GROQ_SATURE_JUSQUA = 0

print("\n=== 10) Flux (stream) et outils passent aussi")
vider()
outils = [{"type": "function", "function": {"name": "donner_heure", "description": "h", "parameters": {"type": "object", "properties": {}}}}]
GROQ["panne"] = ErreurGroq("Internal Server Error", 503)
rep, m = j.creer_completion(j.MODELE_IA, MSG, tools=outils, tool_choice="auto")
print("  outils transmis :", bool(RECUS["gemini"][-1].get("tools")), "| via :", m.split(":")[0])
GROQ["panne"] = None

print("\n=== 11) Journal des bascules et sécurité")
tout = open(os.path.join(os.environ["HOME"], ".happy", "passerelle.log"), encoding="utf-8").read()
print("  journal : lignes =", len(tout.splitlines()), "| champs :", sorted(json.loads(tout.splitlines()[0]).keys()))
secrets = list(CLES.values())
print("  aucune clé dans le journal des bascules :", not any(c in tout for c in secrets))
print("  aucune clé dans les logs de HAPPY :", not any(c in l for c in secrets for l in CAPTEUR.lignes))
print("  aucune clé dans l'état envoyé à l'interface :", not any(c in json.dumps(P.etat()) for c in secrets))
src = open(P.__file__, encoding="utf-8").read()
print("  aucun Node, aucun npm, aucun programme lancé en arrière-plan (PC sans Node : rien à installer) :", not any(x in src for x in ("subprocess", "Popen", "npm ", "os.system")))
print("  aucun port ouvert par la passerelle : pas de serveur dans le module :", "HTTPServer" not in open(P.__file__, encoding="utf-8").read())

print("\n=== 12) Déconnexion : la clé est effacée du coffre")
print("=== La plus forte des IA gratuites, en renfort")
for f in CLES: P.coffre_ecrire(f, CLES[f]); SCENARIO[f] = "ok"; P._pause.pop(f, None); P.oublier_echecs(f); P._marquer_reconnecter(f, False)
j.CONFIG["passerelle_connectes"] = {f: True for f in CLES}
def forte():
    avant = {f: len(RECUS[f]) for f in CLES}
    try: rep, modele = P.completion_forte([{"role": "user", "content": "corrige"}])
    except Exception as e: return type(e).__name__, str(e)[:60]
    return modele, rep.choices[0].message.content, {f: [c["model"] for c in RECUS[f][avant[f]:]] for f in CLES if RECUS[f][avant[f]:]}
print("   dans l'ordre :", P.plus_fortes())
print("   la première répond :", forte(), "| longueur :", RECUS["gemini"][-1]["max_tokens"])
EPUISES.add("gemini-4-hydrogen"); print("   épuisée, la suivante :", forte(), "| Gemini sert toujours ailleurs :", "gemini" in P.utilisables())
EPUISES.add("gemini-helium"); print("   OpenRouter ensuite :", forte())
j.CONFIG["passerelle_connectes"] = {}; print("   aucune connectée :", P.plus_fortes(), forte())
j.CONFIG["passerelle_connectes"] = {f: True for f in CLES}
print("  ", P.deconnecter("mistral"), "| clé relue :", repr(P.coffre_lire("mistral")), "| connecté :", P.connecte("mistral"))
