import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# L'accueil après le scan du visage : l'essentiel tiré de l'état du PC, dit une fois par heure, jamais par-dessus une discussion.
import sys, os, time, json, socket, threading
os.environ["HOME"] = os.path.abspath("home_accueil_%d" % int(time.time())); os.makedirs(os.environ["HOME"], exist_ok=True)
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE", "JARVIS_SANS_BILAN"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE)
from playwright.sync_api import sync_playwright
from page_test import ouvrir
import requests
import happy as j
import happy_mobile as M
j.notifier = lambda *a, **k: None
DEMANDES = []
j.client_ia = object(); j.repondre_a_distance = lambda texte, contexte=None: (DEMANDES.append(texte), "C'est **noté**.")[1]
MINUTEURS = [{"id": 1, "libelle": "pâtes", "reste_s": 400, "duree_s": 600}]
TACHES = [{"id": "a", "texte": "Exposé", "priorite": "haute"}, {"id": "b", "texte": "Facture", "en_retard": True, "echeance": "2020-01-02"}]


class Ctrl:
    def __init__(self): self._verrou = threading.Lock(); self.traitement_en_cours = False; self.etat = "veille"; self.notifs = []
    def stats(self): return {"ia": True, "modele": "x", "cpu": 1, "ram": 2, "disque": 3, "batterie": None, "minuteurs": MINUTEURS}
    def agenda_donnees(self): return {"agenda": [], "taches": TACHES}
    def routines(self): return []
    def publier(self, *a, **k): pass
    def definir_etat(self, e): self.etat = e
    def _sortie(self, *a): pass
    def _toast(self, *a): pass
    def _terminer_traitement(self): self.traitement_en_cours = False


sk = socket.socket(); sk.bind(("127.0.0.1", 0)); port = sk.getsockname()[1]; sk.close()
j.CONFIG["telephone_port"] = port
T = M.Telephone(Ctrl()); T.demarrer()
B = f"http://localhost:{port}"
jeton = requests.post(B + "/api/appairer", json={"code": T.nouveau_code()["brut"], "nom": "iPhone"}).json()["jeton"]
app = T.appareils.verifier(jeton, "127.0.0.1")["id"]
hier = time.time() - 3 * 86400
T.chats._d[app] = [{"id": "c1", "titre": "Voyage", "cree": hier, "maj": hier, "messages": [m for k in range(12) for m in (
    {"role": "toi", "texte": f"Question {k}", "t": hier}, {"role": "jarvis", "texte": f"**Réponse** {k}, " + "assez longue pour remplir l'écran. " * 4, "t": hier})]}]
ERREURS = []
H = {"Authorization": "Bearer " + jeton}
V = T.verrou_visage
code = lambda r: r.status_code
def poste(chemin, origine=B, **k): return requests.post(B + "/api/" + chemin, headers={**H, "Origin": origine}, json=k)
AVANT = """(() => { const g = navigator.credentials.get.bind(navigator.credentials); window.VUES = [];
  const f = window.fetch; window.fetch = (u, o) => { if (String(u).endsWith("/api/verrou") && o?.body) window.VUES.push(JSON.parse(o.body)); return f(u, o); }; })()"""

with sync_playwright() as pw:
    nav = ouvrir(pw)
    ctx = nav.new_context(viewport={"width": 360, "height": 640}, has_touch=True, is_mobile=True, locale="fr-FR", service_workers="block",
                          user_agent="Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 Mobile/15E148 Safari/604.1")
    page = ctx.new_page(); page.set_default_timeout(10_000); page.on("pageerror", lambda e: ERREURS.append(str(e).split("\n")[0])); page.add_init_script(AVANT)
    cdp = ctx.new_cdp_session(page); cdp.send("WebAuthn.enable")
    capteur = cdp.send("WebAuthn.addVirtualAuthenticator", {"options": {"protocol": "ctap2", "transport": "internal", "hasResidentKey": True, "hasUserVerification": True, "isUserVerified": True, "automaticPresenceSimulation": True}})["authenticatorId"]
    visage = lambda oui: cdp.send("WebAuthn.setUserVerified", {"authenticatorId": capteur, "isUserVerified": oui})
    page.goto(B); page.evaluate("j => localStorage.setItem('jarvis_jeton', j)", jeton)
    visible = lambda s: page.locator(s).is_visible()

    def attendre(vrai, delai=12):
        fin = time.time() + delai
        while time.time() < fin:
            try:
                if vrai():
                    return True
            except Exception:
                pass
            time.sleep(.1)
        return False

    def entrer(): page.goto(B); page.locator("#demarrage-happy").wait_for(state="detached", timeout=30_000)
    dedans = lambda: not visible("#hb-verrou") and "Facture" in page.inner_text("#page-accueil")
    entrer()
    print("=== 1) sans verrou, puis avec")
    attendre(dedans); print("  sans verrou, pas de mot d'accueil :", not visible("#hb-mot"))
    page.tap("#hb-roue"); case = page.locator("#opt-verrou"); case.scroll_into_view_if_needed(); case.check(); print("  posé :", attendre(lambda: page.evaluate("HAPPY_VERROU.actif()")), "| encore ouvert :", code(requests.get(B + "/api/etat", headers=H)))
    print("=== 2) l'accueil après le scan")
    page.add_init_script("window.DIT = []; speechSynthesis.speak = u => { DIT.push(u.text); setTimeout(() => u.onend?.(), 40); }")
    def accueil(): entrer(); attendre(lambda: visible("#hb-mot")); return page.locator("#hb-mot span").all_inner_texts()
    page.evaluate("localStorage.removeItem('happy.m.dit'); localStorage.setItem('happy.m.vu', Date.now() / 1000 - 7200)")
    T.ctrl.notifs = [{"texte": "Vieille", "heure": "08:00", "t": time.time() - 9000}, {"texte": "Sauvegarde faite", "heure": "12:03", "t": time.time() - 600}, {"texte": "Minuteur fini", "heure": "12:09", "t": time.time() - 300}, {"texte": "Sans date", "heure": "12:10"}]
    M.core.prenom_utilisateur = lambda: "Alex"
    mots = accueil(); print("  à l'écran, ce que l'agenda ne montre pas déjà :", mots)
    print("  le prénom réglé sur le PC :", attendre(lambda: page.text_content("#hb-salut").endswith(", Alex")))
    print("  l'écran de scan est parti :", attendre(lambda: not visible("#hb-verrou")), "| dit une fois :", attendre(lambda: page.evaluate("DIT.filter(t => /^Bon/.test(t)).length") == 1), "|", page.evaluate("DIT.join(' ').trim()").split(" ", 1)[0].strip(",.") in ("Bonjour", "Bonsoir", "Bonne", "Bon"), "|", page.evaluate("DIT.join(' ').trim()").split(". ", 1)[1])
    mots = accueil(); time.sleep(1); print("  rouvert aussitôt : plus d'alerte neuve, et sans parler :", "absence" not in " ".join(mots), page.evaluate("DIT.filter(t => /^Bon/.test(t)).length"))
    page.tap("#hb-mot"); print("  toucher pour l'entendre :", attendre(lambda: page.evaluate("DIT.filter(t => /^Bon/.test(t)).length") == 1))
    page.evaluate("localStorage.removeItem('happy.m.dit'); localStorage.setItem('happy.m.bonjour', '0')"); accueil(); time.sleep(1); print("  voix coupée dans les réglages :", page.evaluate("DIT.filter(t => /^Bon/.test(t)).length"), page.is_checked("#opt-bonjour"))
    page.route("**/api/etat", lambda r: r.abort()); page.evaluate("() => { HAPPY_VERROU.demander(); }"); print("  PC éteint :", attendre(lambda: "ne répond pas" in page.inner_text("#hb-mot"))); page.unroute("**/api/etat")
    page.evaluate("() => { HAPPY_VERROU.demander(); }"); attendre(lambda: page.evaluate("document.querySelector('#hb-verrou').className") == "envol")
    page.evaluate("() => { HAPPY_M.allerPage('chat'); HAPPY_VERROU.demander(); }"); print("  redemandé pendant l'animation, il recommence :", attendre(lambda: page.evaluate("VUES.filter(v => v.action === 'ouvrir').length") >= 4))
    print("  revenu dans une discussion, il n'interrompt pas :", attendre(lambda: not visible("#hb-verrou")), not visible("#hb-mot"))
    entrer(); page.evaluate("CACHE = false; Object.defineProperty(document, 'hidden', { get: () => window.CACHE, configurable: true }); void HAPPY_VERROU.demander()"); attendre(lambda: page.evaluate("document.querySelector('#hb-verrou').className") == "envol")
    page.evaluate("CACHE = true; document.dispatchEvent(new Event('visibilitychange'))"); time.sleep(1.2); print("  parti pendant l'animation, l'aperçu reste caché :", visible("#hb-verrou"), repr(page.evaluate("document.querySelector('#hb-verrou').className")))
    print("  erreurs :", ERREURS)
    nav.close()
print("fini")
sys.stdout.flush()
os._exit(0)
