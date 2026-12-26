import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# « Mes IA » en un clic : services sans compte, autorisation OpenRouter, puis enchaînement des services avec compte.
# Faux services sur 127.0.0.1, faux navigateur, fausse fenêtre : aucun appel extérieur, aucune vraie clé.
import sys, os, time, json, threading, urllib.request, urllib.parse, base64, hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
os.environ["HOME"] = os.path.abspath("home_clic_%d" % int(time.time())); os.makedirs(os.environ["HOME"], exist_ok=True)
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE)
import faux_trousseau; faux_trousseau.installer()

CLE_OR = "sk-or-v1-" + "a" * 40
VUS = []                 # (chemin, en-tête Authorization) des demandes de chat
ECHANGES = []            # corps reçus par la fausse page d'échange d'OpenRouter


class Faux(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _json(self, code, d):
        b = json.dumps(d).encode()
        self.send_response(code); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(b)))
        self.end_headers(); self.wfile.write(b)

    def do_GET(self):
        ids = {"kilo": ["cher/modele", "autre/x:free", "kilo-auto/free"], "openrouter": ["x/y:free"]}.get(self.path.split("/")[1], ["m"])
        self._json(200, {"data": [{"id": i} for i in ids]})

    def do_POST(self):
        corps = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))
        if self.path == "/echange":
            ECHANGES.append(corps)
            return self._json(200, {"key": CLE_OR}) if corps["code"] == "bon" else self._json(403, {"error": "Invalid code"})
        VUS.append((self.path.split("/")[1], self.headers.get("Authorization"), corps["model"]))
        self._json(200, {"choices": [{"index": 0, "message": {"role": "assistant", "content": "ok"}, "finish_reason": "stop"}]})


SRV = ThreadingHTTPServer(("127.0.0.1", 0), Faux)
threading.Thread(target=SRV.serve_forever, daemon=True).start()
BASE = "http://127.0.0.1:%d" % SRV.server_port

import happy as j
import happy_fournisseurs as F
import happy_passerelle as P
import happy_connexion_auto as X
import happy_cles_auto as A
for k in F.FOURNISSEURS:
    F.FOURNISSEURS[k]["url"] = BASE + "/" + k
j._local = None; j.client_ia = None; j.notifier = lambda *a, **k: None
P.TOUT_PAS_S = X.PAS_S = 0.02
X.OPENROUTER_ECHANGE = BASE + "/echange"
PAGES = []
X._ouvrir_navigateur = PAGES.append


def attendre(cond, secondes=20):
    fin = time.time() + secondes
    while time.time() < fin:
        if cond():
            return True
        time.sleep(0.02)
    return False


def retour(url, code):                       # l'utilisateur clique sur « Authorize » : le navigateur revient chez HAPPY
    q = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)
    try:
        return urllib.request.urlopen(q["callback_url"][0] + ("?code=" + code if code else "")).status
    except urllib.error.HTTPError as e:
        return e.code


etapes = lambda: [(e["id"], e["etat"]) for e in P.tout_etat()["etapes"]]

print("=== 1) un clic, sans compte : tout est branché, sans clé ni page ouverte")
print("  proposés :", P.tout_etat()["sans_compte"])
print("  démarrage :", P.regler("tout_demarrer"), "| fini :", attendre(lambda: not P.tout_etat()["actif"]), "|", etapes())
print("  aucune page ouverte :", PAGES == [], "| aucune clé envoyée :", all(a is None for _, a, _ in VUS))
print("  modèles :", sorted(j.CONFIG["passerelle_modeles"].items()))
print("  une demande passe :", P.completion([{"role": "user", "content": "salut"}]).choices[0].message.content, "| un second clic :", P.regler("tout_demarrer"))

print("\n=== 2) OpenRouter : la page d'autorisation, un clic, la clé arrive")
print("  possible même hors de l'appli :", not A.dispo() and P.creation_etat("openrouter")["possible"], "|", P.creer_cle("openrouter"))
q = {k: v[0] for k, v in urllib.parse.parse_qs(urllib.parse.urlparse(PAGES[-1]).query).items()}
print("  retour sur ce PC seulement :", q["callback_url"].startswith("http://localhost:"), "|", q["code_challenge_method"], "| secret absent de la page :", "verifier" not in PAGES[-1])
mauvais = PAGES[-1].replace("retour%2F", "retour%2Fx")
print("  autre adresse refusée :", retour(mauvais, "vole"), "| rien d'échangé :", ECHANGES == [])
print("  autorisé :", retour(PAGES[-1], "bon"), "| connecté :", attendre(lambda: P.connecte("openrouter")), "| clé au coffre :", P.coffre_lire("openrouter") == CLE_OR)
defi = base64.urlsafe_b64encode(hashlib.sha256(ECHANGES[0]["code_verifier"].encode()).digest()).rstrip(b"=").decode()
print("  le secret correspond au défi :", defi == q["code_challenge"], "| clé absente de l'état :", CLE_OR not in json.dumps(P.etat()))
attendre(lambda: not X.etat("ia_openrouter")["actif"]); P.deconnecter("openrouter")
P.creer_cle("openrouter"); retour(PAGES[-1], "")
print("  refusé par l'utilisateur :", attendre(lambda: not X.etat("ia_openrouter")["actif"]), "|", X.etat("ia_openrouter")["message"])
P.creer_cle("openrouter"); retour(PAGES[-1], "faux")
print("  code refusé :", attendre(lambda: not X.etat("ia_openrouter")["actif"]), "|", X.etat("ia_openrouter")["message"])

print("\n=== 3) plus d'IA, avec compte : HAPPY enchaîne, « Passer » et « Arrêter » marchent")
FENETRES = []


class Fenetre:
    def __init__(self, nom, url):
        self.nom, self.ouverte = nom, True; FENETRES.append(self)
    def montrer(self): pass
    def fermer(self): self.ouverte = False


CLES = {"Mistral": "M1" * 16}
A.dispo = lambda: True; A.navigateur_dispo = lambda: False
X._presse_dispo = lambda: False; A.ouvrir = Fenetre
A.pas = lambda nav, cfg, etat: {"phase": "cle", "cle": CLES[nav.nom], "etat": etat} if nav.nom in CLES else {"phase": "humain", "etat": etat}
print("  proposés :", P.tout_etat()["avec_compte"])
print("  démarrage :", P.regler("tout_demarrer", "comptes")["ok"], "| le premier :", attendre(lambda: ("openrouter", "encours") in etapes()))
P.regler("tout_passer")
print("  passé, puis Groq :", attendre(lambda: ("groq", "encours") in etapes()), "| à l'utilisateur :", attendre(lambda: "À toi" in X.etat("ia_groq")["message"]))
P.regler("tout_passer"); attendre(lambda: ("gemini", "encours") in etapes()); P.regler("tout_passer")
print("  Mistral se connecte seul :", attendre(lambda: P.connecte("mistral")), "| suivant :", attendre(lambda: ("ollamacloud", "encours") in etapes()))
P.regler("tout_arreter")
print("  arrêt :", attendre(lambda: not P.tout_etat()["actif"]), "|", etapes())
print("  fenêtres toutes fermées :", attendre(lambda: not any(f.ouverte for f in FENETRES)), "| Mistral reste connecté :", P.connecte("mistral"))

print("\n=== 4) formes des clés")
print("  Gemini, nouvelle et ancienne :", bool(P.extraire_cle("gemini", "AQ.Ab8" + "x" * 40)), bool(P.extraire_cle("gemini", "AIza" + "g" * 35)))
print("  une clé Gemini n'est jamais envoyée ailleurs :", P.extraire_cle("mistral", "AQ.Ab8" + "x" * 40) == "")
sys.stdout.flush(); os._exit(0)
