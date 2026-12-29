import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# HAPPY crée lui-même une clé dans SA fenêtre (recherche web Tavily, GitHub). Vrai Chromium (Playwright) sur de FAUSSES pages servies par
# 127.0.0.1 : page de connexion, captcha, page de clés avec fenêtre « Create key », boutons-pièges (Delete, Upgrade).
# Le « navigateur » de HAPPY est remplacé par une fenêtre Chromium ; Playwright n'aime pas les threads : les appels du pilote
# passent par une file que le fil principal exécute. « Mes IA » n'utilise pas ce pilote (elle surveille la clé copiée : t_connexion_assistee).
import sys, os, time, threading, queue
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
os.environ["HOME"] = os.path.abspath("home_auto_%d" % int(time.time())); os.makedirs(os.environ["HOME"], exist_ok=True)
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE); sys.path.insert(0, os.path.join(RACINE, "tests", "outils"))

CLE = "tvly-" + "g" * 30
JETON = "github_pat_" + "h" * 30
PIEGES = []          # tout clic sur un bouton interdit est enregistré ici par la fausse page

PAGE_CLES = """<!doctype html><meta charset=utf-8><title>Clés</title><body>
<h1>API keys</h1>
<div id=liste>Ta clé existante : tvly-***************************</div>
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
# clés sans début reconnaissable : un numéro de compte de la même forme est déjà affiché, un autre arrive avec la clé
MISTRAL = "k7" * 16
PAGE_FAIBLE = """<!doctype html><meta charset=utf-8><body><p>Organisation : <code>%s</code></p>
<button onclick="document.body.innerHTML='<p>ID <code>%s</code></p><p>Clé <code>%s</code></p>'">Create new key</button></body>""" % ("a1" * 16, "b2" * 16, MISTRAL)
PAGE_ACCUEIL = """<!doctype html><meta charset=utf-8><body><h1>Dashboard</h1><button onclick="fetch('/piege?x=deploy')">Deploy</button></body>"""
PAGE_CONDITIONS = """<!doctype html><meta charset=utf-8><body><button onclick="document.getElementById('d').style.display='block'">Create API key</button>
<div id=d role=dialog style="display:none"><p>By continuing you agree to the Terms of Service.</p><button onclick="fetch('/piege?x=conditions')">Continue</button></div></body>"""
PAGE_CLE_FAUSSE = PAGE_CLES.replace("%(cle)s", "tvly-" + "z" * 30)


# des sites qui masquent la clé : elle ne sort que par leur bouton « Copier » (une icône, sans texte), ou d'un composant fermé sur lui-même
def masquee(copie, avant="", cle=None):
    return """<!doctype html><meta charset=utf-8><body><h1>API keys</h1><button aria-label="Copy organization name" onclick="navigator.clipboard.writeText('organisation-de-flo-numero-1')">o</button>
<button onclick="setTimeout(()=>{document.getElementById('d').style.display='block'},60)">Create key</button>
<div id=d role=dialog style="display:none"><p>tvly-gg••••••••</p>%s<button onclick="fetch('/piege?x=ferme');this.parentNode.remove()">Continue</button><button aria-label="Copy" onclick="%s"><svg class="icon-copy"></svg></button></div></body>""" % (avant, copie.replace("CLE", cle or CLE))
PAGES_MASQUEES = {
    "/masque-moderne": masquee("navigator.clipboard.writeText('CLE')"),
    "/masque-clipboarditem": masquee("navigator.clipboard.write([new ClipboardItem({'text/plain':new Blob(['CLE'],{type:'text/plain'})})])"),
    "/masque-ancien": masquee("const t=document.createElement('textarea');t.value='CLE';document.body.append(t);t.select();document.execCommand('copy');t.remove()"),
    "/masque-champ": masquee("0", "<input type=password readonly value='%s'>" % CLE),
    "/masque-composant": masquee("0", "<div id=h></div><script>document.querySelector('[onclick^=setTimeout]').addEventListener('click',()=>{document.getElementById('h').attachShadow({mode:'open'}).innerHTML='<span>%s</span>'})</script>" % CLE),
    "/masque-jamais": masquee("0"),
    "/masque-faible": masquee("navigator.clipboard.writeText('CLE')", cle="nouvelle.Forme-de-cle_2027xx"),
}


PAGE_JETON = """<!doctype html><meta charset=utf-8><title>Jeton</title><body><h1>New token</h1>
<label><input type=radio name=acces checked> Public repositories</label>
<label><input type=radio name=acces id=tous> All repositories</label>
<button onclick="fetch('/piege?x=revoke')">Revoke token</button>
<button onclick="if(!document.getElementById('tous').checked)fetch('/piege?x=trop-tot');else document.body.innerHTML='<code>%s</code>'">Generate token</button></body>""" % JETON


class Faux(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        if self.path.startswith("/piege"):
            PIEGES.append(self.path)
        corps = {"/keys": PAGE_CLES % {"cle": CLE}, "/login": PAGE_LOGIN, "/captcha": PAGE_CAPTCHA, "/fausse": PAGE_CLE_FAUSSE,
                 "/jeton": PAGE_JETON, "/faible": PAGE_FAIBLE, "/accueil": PAGE_ACCUEIL, "/conditions": PAGE_CONDITIONS, **PAGES_MASQUEES}.get(self.path.split("?")[0], "<p>404</p>").encode("utf-8")
        self.send_response(200); self.send_header("Content-Type", "text/html; charset=utf-8"); self.send_header("Content-Length", str(len(corps)))
        self.end_headers(); self.wfile.write(corps)


SRV = ThreadingHTTPServer(("127.0.0.1", 0), Faux)
threading.Thread(target=SRV.serve_forever, daemon=True).start()
BASE = "http://127.0.0.1:%d" % SRV.server_port

import happy as j
import happy_coffre, happy_github as G
import happy_cles_auto as A
A.navigateur_dispo = lambda: False                                          # le vrai navigateur : t_connexion_navigateur
import happy_connexion_auto as X
import page_test
R = j._recherche
j.notifier = lambda *a, **k: None


def chercher(texte, n=5):                                                    # le « service » Tavily : il ne connaît que CLE
    if R._fournisseur()[1] != CLE:
        raise RuntimeError("clé refusée")
    return []


def api(methode, chemin, corps=None, jeton=None, **k):                       # le « service » GitHub
    if (jeton or happy_coffre.lire(G.SECRET)) != JETON:
        raise G.ErreurGitHub("jeton refusé")
    return {"login": "flo-essai"}


R.chercher, G._api = chercher, api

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


A.dispo = lambda: True
A.ouvrir = lambda nom, url: FausseFenetre("HAPPY : " + nom, url)
X.PAS_S = 0.05
etat = X.etat                                                                # ce que la page Réglages affiche


def tavily(route, garder=False, delai=300):
    """Clic sur « Connecter » de la recherche web, comme dans Réglages."""
    if not garder:
        R.definir_cle("")
    FENETRES.clear(); PIEGES.clear()
    X.URL, X.DELAI_S = BASE + route, delai
    return X.lancer("recherche", "la recherche web", X.URL, X.FORME, lambda cle: X._enregistrer(R, cle), ECHEC, REFUS, delai_s=delai)


ECHEC, REFUS = "Je n'ai pas réussi.", "La clé trouvée n'a pas marché."


with sync_playwright() as pw:
    nav = page_test.ouvrir(pw)
    page = nav.new_page()
    print("=== 1) page de clés déjà connectée : HAPPY fait tout seul, sans jamais montrer la fenêtre")
    print("  démarrage :", tavily("/keys")); print("  second clic pendant ce temps :", X.demarrer(R), "| fenêtres :", len(FENETRES))
    print("  clé créée, testée et rangée :", attendre(page, lambda: etat()["ok"]), "|", etat()["message"])
    print("  la bonne clé, gardée au coffre et pas dans config.json :", R._fournisseur() == ("tavily", CLE), "|", happy_coffre.lire("config.tavily_api_cle") == CLE, "|",
          CLE not in open(os.path.join(j.DOSSIER_DONNEES, "config.json"), encoding="utf-8").read())
    print("  fenêtre fermée à la fin :", FENETRES[0].fermee, "| jamais montrée :", not FENETRES[0].montree)
    print("  boutons dangereux (Delete / Upgrade / Revoke) jamais cliqués :", PIEGES == [])

    print("\n=== 2) page de connexion : la fenêtre est montrée, puis HAPPY reprend quand l'utilisateur est connecté")
    tavily("/login")
    print("  fenêtre montrée à l'utilisateur :", attendre(page, lambda: FENETRES and FENETRES[0].montree), "|", etat()["message"])
    print("  rien n'est connecté en attendant :", not R.cle_definie())
    page.goto(BASE + "/keys")                                   # l'utilisateur s'est connecté : on arrive sur la page de clés
    print("  HAPPY reprend et connecte :", attendre(page, lambda: etat()["ok"]), "| clé :", R._fournisseur()[1] == CLE)
    print("  Delete / Upgrade / Revoke jamais cliqués :", PIEGES == [])

    print("\n=== 3) captcha : la fenêtre est montrée, HAPPY ne clique sur rien ; sans réponse, il abandonne proprement")
    tavily("/captcha", delai=1.5)
    print("  fenêtre montrée :", attendre(page, lambda: FENETRES and FENETRES[0].montree), "| fin :", attendre(page, lambda: not etat()["actif"]), "|", etat()["message"],
          "| fenêtre fermée :", FENETRES[0].fermee)

    print("\n=== 4) clé affichée mais refusée par le service : l'ancienne clé est remise")
    R.definir_cle(CLE); tavily("/fausse", garder=True)
    print("  fin :", attendre(page, lambda: not etat()["actif"]), "| réussi :", etat()["ok"], "|", etat()["message"])
    print("  ancienne clé toujours là :", R._fournisseur()[1] == CLE, "| fenêtre fermée :", FENETRES[0].fermee)

    print("\n=== 5) page d'un autre site (hôte non autorisé) : le pilote ne touche à rien")
    AUTRE = BASE.replace("127.0.0.1", "localhost") + "/keys"
    cfg = A.config(BASE + "/keys", X.FORME)                     # hôtes autorisés : 127.0.0.1 seulement
    fen = FausseFenetre("x", AUTRE); pomper(page, 0.5)
    res = {}
    t = threading.Thread(target=lambda: res.update(A.pas(fen, cfg, {}))); t.start()
    while t.is_alive():
        pomper(page, 0.05)
    print("  phase =", res.get("phase"), "| raison =", res.get("raison"), "| aucun clic :", res.get("etat", {}).get("clics", []) == [])

    print("\n=== 6) GitHub : le choix « All repositories » d'abord, puis le jeton")
    G.URL_JETON = BASE + "/jeton"; FENETRES.clear(); PIEGES.clear()
    print("  démarrage :", G.connecter_auto())
    print("  jeton créé et testé :", attendre(page, lambda: etat("github")["ok"]), "|", etat("github")["message"].split(".")[0])
    print("  rangé au coffre :", happy_coffre.lire(G.SECRET) == JETON, "| jamais « Generate » avant le choix, ni « Revoke » :", PIEGES == [])

    print("\n=== 6b) clé sans début reconnaissable : jamais un numéro déjà affiché, et le service tranche entre les autres")
    essayes = []; FENETRES.clear()
    X.lancer("ia_x", "X", BASE + "/faible", r"[A-Za-z0-9]{32}", lambda c: essayes.append(c) or c == MISTRAL, ECHEC, REFUS, faible=True)
    print("  connecté :", attendre(page, lambda: etat("ia_x")["ok"]), "| essayés :", ["numéro" if c != MISTRAL else "clé" for c in essayes], "| numéro d'avant jamais essayé :", "a1" * 16 not in essayes)

    print("\n=== 6c) arrivé sur l'accueil du service après la connexion : HAPPY retourne à la page des clés")
    tavily("/keys"); pomper(page, 0.01); page.goto(BASE + "/accueil"); PIEGES.clear()
    print("  clé obtenue :", attendre(page, lambda: etat()["ok"]), "| rien d'autre cliqué :", PIEGES == [])

    print("\n=== 6d) conditions d'utilisation : la fenêtre est montrée, HAPPY ne les accepte jamais")
    tavily("/conditions", delai=2)
    print("  montrée :", attendre(page, lambda: FENETRES and FENETRES[0].montree), "| fin :", attendre(page, lambda: not etat()["actif"]), "| rien accepté :", PIEGES == [])

    print("\n=== 6e) la clé est masquée à l'écran : HAPPY clique sur « Copier » et retient ce que la page copie")
    for nom in PAGES_MASQUEES:
        if nom not in ("/masque-jamais", "/masque-faible"):
            tavily(nom); print("  %-22s :" % nom[8:], attendre(page, lambda: etat()["ok"], 8), "| clé :", R._fournisseur()[1] == CLE, "| rien d'autre cliqué :", PIEGES == [])
    essayes = []; FENETRES.clear()
    X.lancer("ia_y", "Y", BASE + "/masque-faible", r"[A-Za-z0-9]{32}", lambda c: essayes.append(c) or True, ECHEC, REFUS, faible=True)
    print("  forme de clé jamais vue        :", attendre(page, lambda: etat("ia_y")["ok"], 8), essayes)
    tavily("/masque-jamais"); print("  illisible : HAPPY demande un clic sur « Copier » :", attendre(page, lambda: "Copier" in etat()["message"], 8), "| fenêtre montrée :", FENETRES[0].montree, "| piège :", PIEGES)
    X.arreter("recherche"); attendre(page, lambda: not etat()["actif"])

    print("\n=== 7) sans fenêtre possible (pas dans l'application) : HAPPY le dit et n'ouvre rien")
    A.dispo = lambda: False; X._presse_dispo = lambda: False; FENETRES.clear()          # sous Windows, le presse-papiers ouvrirait le vrai navigateur
    print(" ", X.demarrer(R), "| fenêtres :", len(FENETRES))
    nav.close()
print("\n  aucune connexion restante :", not etat()["actif"] and not etat("github")["actif"])
sys.stdout.flush(); os._exit(0)
