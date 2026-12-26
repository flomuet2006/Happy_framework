import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# « Mes IA » : HAPPY crée la clé dans un vrai navigateur à lui, dont le profil garde la connexion. Vrai Chromium sans fenêtre, FAUX service
# (localhost) et FAUSSE page Google (127.0.0.1). L'utilisateur est joué par une seconde liaison au même navigateur.
import sys, os, time, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
os.environ["HOME"] = os.path.abspath("home_nav_%d" % int(time.time())); os.makedirs(os.environ["HOME"], exist_ok=True)
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE); sys.path.insert(0, os.path.join(RACINE, "tests", "outils"))
from playwright.sync_api import sync_playwright
import page_test

CLE = "gsk_" + "g" * 52
PAGES_VUES, PIEGES = [], []
# le site : sa politique interdit eval(), la clé est masquée et ne sort que par « Copier »
CLES = """<title>Clés</title><h1>API keys</h1><button id=c>Create API key</button><button id=s>Delete</button>
<div id=d role=dialog hidden><p>gsk_gg••••</p><button id=k aria-label=Copy></button></div>
<script nonce=n>c.onclick=()=>setTimeout(()=>d.hidden=false,80);k.onclick=()=>navigator.clipboard.writeText("%s");s.onclick=()=>fetch("/piege")</script>""" % CLE
CONNEXION = """<title>Connexion</title><h1>Log in</h1><input type=password><button id=g>Continue with Google</button>
<script nonce=n>g.onclick=()=>open("http://127.0.0.1:%d/google","g","width=400,height=500");
addEventListener("message",()=>location="/entree")</script>"""
GOOGLE = """<title>Google</title><input type=password><button id=o>Oui</button><script nonce=n>o.onclick=()=>{opener.postMessage("ok","*");close()}</script>"""


class Site(BaseHTTPRequestHandler):
    def log_message(self, *a): pass

    def do_GET(self):
        if self.path == "/favicon.ico":
            self.send_response(404); self.end_headers(); return
        PAGES_VUES.append(self.path); connecte = "session=1" in (self.headers.get("Cookie") or "")
        if self.path == "/piege": PIEGES.append(1)
        page, cookie, vers = "", "", ""
        if self.path == "/entree": cookie, vers = "session=1; Max-Age=9999; Path=/", "/accueil"
        elif self.path == "/google": page = GOOGLE
        elif self.path == "/accueil": page = "<title>Accueil</title><h1>Welcome</h1>"
        elif self.path == "/keys": page = CLES if connecte else CONNEXION % PORT
        corps = ("<!doctype html><meta charset=utf-8>" + page).encode()
        self.send_response(302 if vers else 200)
        if vers: self.send_header("Location", vers)
        if cookie: self.send_header("Set-Cookie", cookie)
        self.send_header("Content-Security-Policy", "script-src 'nonce-n'"); self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(corps))); self.end_headers(); self.wfile.write(corps)


srv = ThreadingHTTPServer(("0.0.0.0", 0), Site); PORT = srv.server_port
threading.Thread(target=srv.serve_forever, daemon=True).start()
URL = "http://localhost:%d/keys" % PORT


def attendre(cond, s=25):
    fin = time.time() + s
    while time.time() < fin:
        if cond(): return True
        time.sleep(.05)
    return False


with sync_playwright() as pw:
    nav = page_test.ouvrir(pw); canal = nav.browser_type.executable_path; nav.close()
    if os.path.isfile(canal): os.environ["JARVIS_NAVIGATEUR_EXE"] = canal          # sinon Edge ou Chrome du PC
    import happy as j, happy_passerelle as P, happy_connexion_auto as X, happy_cles_auto as A, happy_sauvegarde as V
    A.ARGS_NAVIGATEUR = A.ARGS_NAVIGATEUR + ["--headless=new", *page_test.ARGS]
    A.dispo = lambda: True; X.PAS_S = .1; X.RETOUR_S = 1; X._presse_dispo = lambda: False
    P._url_assist = lambda f: URL
    RECUES = []; P._connecter_groq = lambda c: (RECUES.append(c), {"ok": True, "message": "Groq est connecté."})[1]
    NAVS = []; vraie = A.FenetreNavigateur
    A.FenetreNavigateur = lambda url: (NAVS.append(vraie(url)), NAVS[-1])[1]
    etat = lambda: P.creation_etat("groq")
    profil = os.path.join(j.DOSSIER_DONNEES, A.PROFIL)

    print("=== 1) première fois : l'utilisateur se connecte avec Google, HAPPY fait la suite")
    print("  Connecter :", P.creer_cle("groq"), "| la main demandée :", attendre(lambda: etat()["message"] == X.A_TOI_NAVIGATEUR))
    def humain():
        port = open(os.path.join(profil, "DevToolsActivePort")).readline().strip()
        return pw.chromium.connect_over_cdp("http://127.0.0.1:" + port)
    h = humain(); page = h.contexts[0].pages[0]
    with page.expect_popup() as pop: page.click("#g")
    time.sleep(1); print("  fenêtre Google ouverte, HAPPY n'y touche pas :", pop.value.title(), not pop.value.is_closed(), etat()["actif"])
    pop.value.click("#o")
    print("  connecté :", attendre(lambda: etat()["ok"]), "|", etat()["message"], "| clé :", RECUES == [CLE], "| pièges :", PIEGES)
    print("  le site l'avait renvoyé à l'accueil, HAPPY est revenu aux clés :", PAGES_VUES)
    print("  navigateur fermé :", attendre(lambda: NAVS[0]._proc.poll() is not None))

    print("=== 2) ensuite, il est déjà connecté : rien à faire")
    PAGES_VUES.clear(); RECUES.clear(); messages = set()
    P.creer_cle("groq"); print("  connecté :", attendre(lambda: (messages.add(etat()["message"]), etat()["ok"])[1]), "| clé :", RECUES == [CLE], "| pages :", PAGES_VUES,
                               "| la main demandée :", X.A_TOI_NAVIGATEUR in messages)
    print("  navigateur fermé :", attendre(lambda: NAVS[1]._proc.poll() is not None))

    print("=== 3) il ferme la fenêtre, ou annule")
    CLES = CLES.replace("Create API key", "Rien ici")
    P.creer_cle("groq"); attendre(lambda: "/keys" in PAGES_VUES[1:]); h = humain()
    attendre(lambda: NAVS[2]._page is not None); h.new_browser_cdp_session().send("Browser.close")
    print("  fermée :", attendre(lambda: "Fenêtre fermée" in etat()["message"]), "| toujours en attente d'une clé copiée :", etat()["actif"])
    X.arreter("ia_groq"); print("  annulé :", attendre(lambda: not etat()["actif"]), etat()["message"])
    P.creer_cle("groq"); attendre(lambda: NAVS[3]._page is not None); X.arreter("ia_groq")
    print("  annulé pendant l'essai, navigateur fermé :", attendre(lambda: NAVS[3]._proc.poll() is not None and not etat()["actif"]))

    print("=== 4) la connexion gardée reste sur ce PC")
    with open(os.path.join(profil, "temoin.txt"), "w") as f: f.write("x")
    import zipfile
    V.enregistrer(j); r = V.creer()
    with zipfile.ZipFile(os.path.join(V.dossier(), r["nom"])) as z: print("  dans la sauvegarde :", [n for n in z.namelist() if A.PROFIL in n])

    print("=== 5) sans Edge ni Chrome : la page s'ouvre dans son navigateur, comme avant")
    os.environ["JARVIS_NAVIGATEUR_EXE"] = ""; import happy_portfolio; happy_portfolio._navigateur_exe = lambda: ""
    X._presse_dispo = lambda: True; X._presse_numero = lambda: 1; ouvertes = []; X._ouvrir_navigateur = ouvertes.append
    print(" ", P.creer_cle("groq")["message"] == X.DANS_NAVIGATEUR, ouvertes == [URL], "| fenêtres :", len(NAVS)); X.arreter("ia_groq"); attendre(lambda: not etat()["actif"])
sys.stdout.flush(); os._exit(0)
