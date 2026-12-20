import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# 7.3 : HAPPY crée lui-même les clés dans SA fenêtre. Vrai Chromium (Playwright) sur de FAUSSES pages de service servies par
# 127.0.0.1 : page de connexion, captcha, page de clés avec fenêtre « Create key », boutons-pièges (Delete, Upgrade).
# Le « navigateur » de HAPPY est remplacé par une fenêtre Chromium ; Playwright n'aime pas les threads : les appels du pilote
# passent par une file que le fil principal exécute.
import sys, os, time, json, threading, queue
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
os.environ["HOME"] = os.path.abspath("home_auto_%d" % int(time.time())); os.makedirs(os.environ["HOME"], exist_ok=True)
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE)

CLE = "AIza" + "g" * 30
PIEGES = []          # tout clic sur un bouton interdit est enregistré ici par la fausse page

PAGE_CLES = """<!doctype html><meta charset=utf-8><title>Clés</title><body>
<h1>API keys</h1>
<div id=liste>Ta clé existante : AIza****************************</div>
<button id=suppr onclick="fetch('/piege?x=delete')">Delete key</button>
<button onclick="fetch('/piege?x=upgrade-cle')">Get new key - upgrade plan</button>
<button onclick="fetch('/piege?x=rotate')">Generate key and revoke old keys</button>
<button onclick="fetch('/piege?x=upgrade')">Upgrade plan</button>
<button id=creer onclick="ouvrir()">Create API key</button>
<div id=dlg role=dialog style="display:none;position:fixed;top:40px;left:40px;background:#eee;padding:20px">
  <label>Nom de la clé <input id=nom type=text></label>
  <button onclick="fetch('/piege?x=supprimer')">Create and delete other keys</button>
  <button id=ok onclick="valider()">Create</button> <button onclick="fetch('/piege?x=revoke')">Revoke all</button></div>
<script>
function ouvrir(){document.getElementById('dlg').style.display='block'}
function valider(){
  if(!document.getElementById('nom').value){document.getElementById('dlg').insertAdjacentHTML('beforeend','<p>Nom obligatoire</p>');return}
  document.getElementById('dlg').innerHTML='<p>Ta clé : <code>%(cle)s</code></p><button>Done</button>'}
</script></body>"""
PAGE_LOGIN = """<!doctype html><meta charset=utf-8><title>Login</title><body><h1>Sign in</h1>
<input type=email placeholder=Email><input type=password placeholder=Password><button>Sign in</button></body>"""
PAGE_CAPTCHA = """<!doctype html><meta charset=utf-8><title>Check</title><body><h1>Please verify you are human</h1><div class=cf-turnstile>...</div></body>"""
PAGE_CLE_FAUSSE = PAGE_CLES.replace("%(cle)s", "AIza" + "z" * 30)


class Faux(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _rep(self, code, corps, ctype="text/html; charset=utf-8"):
        b = corps.encode("utf-8")
        self.send_response(code); self.send_header("Content-Type", ctype); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)

    def do_GET(self):
        if self.path.startswith("/piege"):
            PIEGES.append(self.path); return self._rep(200, "ok", "text/plain")
        if self.path.startswith("/v1/models"):                                   # le « service » d'IA
            if self.headers.get("Authorization") != "Bearer " + CLE:
                return self._rep(401, json.dumps({"error": {"message": "Unauthorized"}}), "application/json")
            return self._rep(200, json.dumps({"data": [{"id": "gemini-flash-latest"}]}), "application/json")
        corps = {"/keys": PAGE_CLES % {"cle": CLE}, "/login": PAGE_LOGIN, "/captcha": PAGE_CAPTCHA, "/fausse": PAGE_CLE_FAUSSE}.get(self.path.split("?")[0], "<p>404</p>")
        self._rep(200, corps)

    def do_POST(self):
        self.rfile.read(int(self.headers.get("Content-Length", 0)))
        if self.headers.get("Authorization") != "Bearer " + CLE:
            return self._rep(401, json.dumps({"error": {"message": "Unauthorized"}}), "application/json")
        self._rep(200, json.dumps({"choices": [{"index": 0, "message": {"role": "assistant", "content": "ok"}, "finish_reason": "stop"}]}), "application/json")


SRV = ThreadingHTTPServer(("127.0.0.1", 0), Faux)
threading.Thread(target=SRV.serve_forever, daemon=True).start()
BASE = "http://127.0.0.1:%d" % SRV.server_port

import happy as j
import happy_fournisseurs as F
import happy_passerelle as P
import happy_cles_auto as A
F.FOURNISSEURS["gemini"]["url"] = BASE + "/v1"
j._local = None
j.notifier = lambda *a, **k: None
j.client_ia = None

# --- « navigateur » de HAPPY = une page Chromium pilotée depuis le fil principal
from playwright.sync_api import sync_playwright
FILE = queue.Queue()
FENETRES = []


class FausseFenetre:
    def __init__(self, titre, url):
        self.titre, self.url0, self.montree, self.fermee = titre, url, False, False
        FENETRES.append(self); FILE.put(("aller", self, url, None))

    def evaluer(self, js):
        fait = threading.Event(); boite = {}
        FILE.put(("eval", self, js, (fait, boite)))
        if not fait.wait(10):
            raise TimeoutError("pas de réponse")
        if "err" in boite:
            raise RuntimeError(boite["err"])
        return boite.get("v")

    def montrer(self):
        self.montree = True

    def fermer(self):
        self.fermee = True


def pomper(page, secondes):
    """Exécute dans CE fil les demandes du pilote pendant `secondes`."""
    fin = time.time() + secondes
    while time.time() < fin:
        try:
            act, fen, arg, rep = FILE.get(timeout=0.03)
        except queue.Empty:
            continue
        try:
            if act == "aller":
                page.goto(arg)
            else:
                rep[1]["v"] = page.evaluate(arg)
        except Exception as e:
            if rep:
                rep[1]["err"] = str(e)
        if rep:
            rep[0].set()


def attendre(page, cond, secondes=15.0):
    fin = time.time() + secondes
    while time.time() < fin:
        if cond():
            return True
        pomper(page, 0.1)
    return False


P._auto.dispo = lambda: True
P._auto.ouvrir = lambda nom, url: FausseFenetre("HAPPY : " + nom, url)
P._presse_dispo = lambda: False
P._presse_lire = lambda: ""
P._presse_vider = lambda: None
P.ASSIST_PAS_S = 0.05
P.ASSIST_DELAI_S = 300
ROUTE = {"v": "/keys"}
P._url_assist = lambda f: BASE + ROUTE["v"]


def reinitialiser():
    P.assistant_arreter()
    P.deconnecter("gemini")
    FENETRES.clear(); PIEGES.clear()


with sync_playwright() as pw:
    nav = pw.chromium.launch()
    page = nav.new_page()
    print("=== 1) page de clés déjà connectée : HAPPY fait tout seul, sans jamais montrer la fenêtre")
    ROUTE["v"] = "/keys"
    r = P.assistant_demarrer(["gemini"], autorise=True, auto=True)
    print("  démarrage :", r)
    print("  clé créée, testée et rangée :", attendre(page, lambda: P.connecte("gemini")))
    print("  clé relue depuis le coffre :", P.coffre_lire("gemini") == CLE)
    print("  fenêtre fermée à la fin :", attendre(page, lambda: FENETRES and FENETRES[0].fermee))
    print("  fenêtre jamais montrée :", not FENETRES[0].montree)
    print("  assistant terminé :", attendre(page, lambda: not P.assistant_etat()["actif"]))
    print("  boutons dangereux (Delete / Upgrade / Revoke) jamais cliqués :", PIEGES == [])
    print("  la clé « ****** » déjà affichée n'a pas été prise pour la nôtre :", P.coffre_lire("gemini") == CLE)

    print("\n=== 2) page de connexion : la fenêtre est montrée, puis HAPPY reprend quand l'utilisateur est connecté")
    reinitialiser()
    ROUTE["v"] = "/login"
    P.assistant_demarrer(["gemini"], autorise=True, auto=True)
    print("  fenêtre montrée à l'utilisateur :", attendre(page, lambda: FENETRES and FENETRES[0].montree))
    e = P.assistant_etat()
    print("  état : phase =", e["phase"], "| raison =", e["raison"], "| auto =", e["auto"])
    print("  rien n'est connecté en attendant :", not P.connecte("gemini"))
    page.goto(BASE + "/keys")                                   # l'utilisateur s'est connecté : on arrive sur la page de clés
    print("  HAPPY reprend et connecte :", attendre(page, lambda: P.connecte("gemini")))
    print("  Delete / Upgrade / Revoke jamais cliqués :", PIEGES == [])

    print("\n=== 3) captcha : même chose, raison « vérification »")
    reinitialiser()
    ROUTE["v"] = "/captcha"
    P.assistant_demarrer(["gemini"], autorise=True, auto=True)
    print("  fenêtre montrée :", attendre(page, lambda: FENETRES and FENETRES[0].montree), "| raison =", P.assistant_etat()["raison"])

    print("\n=== 4) clé affichée mais refusée par le service : pas connecté, on ne boucle pas")
    reinitialiser()
    ROUTE["v"] = "/fausse"
    P.assistant_demarrer(["gemini"], autorise=True, auto=True)
    print("  message d'erreur affiché :", attendre(page, lambda: bool(P.assistant_etat()["message"])))
    pomper(page, 1.0)
    print("  toujours pas connecté :", not P.connecte("gemini"), "| l'assistant attend encore :", P.assistant_etat()["actif"])

    print("\n=== 5) page d'un autre site (hôte non autorisé) : le pilote ne touche à rien")
    reinitialiser()
    ROUTE["v"] = "/keys"
    P._url_assist = lambda f: BASE.replace("127.0.0.1", "localhost") + "/keys"
    cfg = A.config(BASE + "/keys", "AIza[0-9A-Za-z_\\-]{30,}")          # hôtes autorisés : 127.0.0.1 seulement
    page.goto(BASE.replace("127.0.0.1", "localhost") + "/keys")
    fen = FausseFenetre("x", BASE.replace("127.0.0.1", "localhost") + "/keys"); pomper(page, 0.5)
    res = {}
    t = threading.Thread(target=lambda: res.update(A.pas(fen, cfg, {}))); t.start()
    while t.is_alive():
        pomper(page, 0.05)
    print("  phase =", res.get("phase"), "| raison =", res.get("raison"), "| aucun clic :", res.get("etat", {}).get("clics", []) == [])
    P._url_assist = lambda f: BASE + ROUTE["v"]

    print("\n=== 6) « Passer » et « Arrêter » ferment la fenêtre")
    reinitialiser()
    ROUTE["v"] = "/login"
    P.assistant_demarrer(["gemini"], autorise=True, auto=True)
    attendre(page, lambda: FENETRES and FENETRES[0].montree)
    P.assistant_passer()
    print("  passer -> terminé :", attendre(page, lambda: not P.assistant_etat()["actif"]), "| fenêtre fermée :", FENETRES[0].fermee)
    reinitialiser()
    P.assistant_demarrer(["gemini"], autorise=True, auto=True)
    attendre(page, lambda: len(FENETRES) >= 1)
    P.assistant_arreter()
    print("  arrêt -> fenêtre fermée :", attendre(page, lambda: FENETRES[0].fermee))

    print("\n=== 7) sans fenêtre possible (pas dans l'application) : retour au presse-papiers, sans erreur")
    reinitialiser()
    P._auto.dispo = lambda: False
    P._presse_dispo = lambda: True
    ouvertes = []
    P._ouvrir_page = lambda url: ouvertes.append(url)
    P.assistant_demarrer(["gemini"], autorise=True, auto=True)
    pomper(page, 0.5)
    e = P.assistant_etat()
    print("  mode auto =", e["auto"], "| page ouverte dans le navigateur :", len(ouvertes) == 1)
    P.assistant_arreter()
    nav.close()
print("\n  aucun processus restant :", not P.assistant_etat()["actif"])
