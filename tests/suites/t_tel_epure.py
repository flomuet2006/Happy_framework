import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# Le style épuré du téléphone, dans la vraie page : la barre du bas, le geste « retour », tirer vers le bas, les raccourcis au choix, le retour
# au style Jarvis ; et la page 3D : ce que le serveur donne et refuse, un modèle ouvert, démonté, puis refermé.
import sys, os, time, json, socket, threading
os.environ["HOME"] = os.path.abspath("home_epure_%d" % int(time.time())); os.makedirs(os.environ["HOME"], exist_ok=True)
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE", "JARVIS_SANS_BILAN"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE)
from playwright.sync_api import sync_playwright
from page_test import ouvrir
import requests
import happy as j, happy_forge as F, happy_modeles3d as M3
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
B = f"http://127.0.0.1:{port}"
jeton = requests.post(B + "/api/appairer", json={"code": T.nouveau_code()["brut"], "nom": "iPhone"}).json()["jeton"]
app = T.appareils.verifier(jeton, "127.0.0.1")["id"]
hier = time.time() - 3 * 86400
T.chats._d[app] = [{"id": "c1", "titre": "Voyage", "cree": hier, "maj": hier, "messages": [m for k in range(12) for m in (
    {"role": "toi", "texte": f"Question {k}", "t": hier}, {"role": "jarvis", "texte": f"**Réponse** {k}, " + "assez longue pour remplir l'écran. " * 4, "t": hier})]}]
ERREURS = []
H = {"Authorization": "Bearer " + jeton}
lire = lambda p, **k: requests.get(B + "/api/" + p, headers=H, params=k)
faire = lambda **k: (lambda r: (r.status_code, r.json().get("message")))(requests.post(B + "/api/f/modeles", headers=H, json=k))
M3._ranger(F.en_glb(F.fabriquer(F.EXEMPLE), "Lampe"), "Lampe", {"type": "creation", "auteur": "HAPPY", "demande": "une lampe", "pieces": 5, "faces": 900, "plan": F.EXEMPLE})
M3.chercher = lambda t: [{"id": "sketchfab:abc", "nom": "Fusée", "auteur": "Léa", "licence": "CC-BY", "prive": "non"}]

print("=== 1) le serveur de la 3D")
print("  collection :", [(m["nom"], m["modifiable"]) for m in lire("f/modeles").json()["modeles"] if m["type"] == "creation"])
print("  fichier :", lire("3d/fichier", nom="Lampe.glb").content[:4], "| sans jeton :", requests.get(B + "/api/3d/fichier?nom=Lampe.glb").status_code)
print("  hors du dossier :", [lire("3d/fichier", nom=n).status_code for n in ("../happy.py", "..\\happy.py", "/etc/passwd", "absent.glb", "")], "| genre inconnu :", lire("3d/dossier", nom="Lampe.glb").status_code)
print("  chercher :", requests.post(B + "/api/f/modeles", headers=H, json={"action": "chercher", "texte": "fusée"}).json()["resultats"], "| trop court :", faire(action="chercher", texte="a"))
print("  supprimer sans confirmer :", faire(action="supprimer", nom="Lampe.glb"), "| modèle inventé :", faire(action="supprimer", nom="x.glb", confirme=True), "| image fausse :", faire(action="vignette", nom="Lampe.glb", image="data:image/webp;base64,AAAA")[0], lire("3d/vignette", nom="Lampe.glb").status_code)

PETITS = """() => [...document.querySelectorAll("button, input:not([type=checkbox]), select, textarea")].filter(e => { const b = e.getBoundingClientRect(); return b.width && b.bottom > 0 && b.top < innerHeight && (b.height < 40 || b.width < 40); })
  .map(e => e.dataset.a || e.id || e.className)"""
with sync_playwright() as pw:
    nav = ouvrir(pw)
    ctx = nav.new_context(viewport={"width": 360, "height": 640}, has_touch=True, is_mobile=True, locale="fr-FR", service_workers="block",
                          user_agent="Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 Mobile/15E148 Safari/604.1")
    page = ctx.new_page(); page.set_default_timeout(10_000); page.on("pageerror", lambda e: ERREURS.append(str(e).split("\n")[0]))
    page.goto(B); page.evaluate("j => { localStorage.setItem('jarvis_jeton', j); localStorage.setItem('happy.m.style', 'epure'); }", jeton); page.goto(B)
    visible = lambda s: page.locator(s).is_visible()

    def attendre(vrai, delai=10):
        fin = time.time() + delai
        while time.time() < fin:
            try:
                if vrai():
                    return True
            except Exception:
                pass
            time.sleep(.1)
        return False

    allume = lambda: page.evaluate("document.querySelector('#hb-nav [aria-current]')?.dataset.nav")
    aller = lambda k: page.tap(f"[data-nav={k}]")
    def retour(vrai): time.sleep(.4); page.evaluate("history.back()"); return attendre(vrai)
    page.locator("#demarrage-happy").wait_for(state="detached", timeout=30_000)
    print("=== 2) la barre du bas et le retour")
    print("  style épuré :", page.evaluate("document.documentElement.classList.contains('epure')"), "| barre :", page.locator("#hb-nav button").all_inner_texts())
    print("  accueil, trop petits, sans débordement :", page.evaluate(PETITS), page.evaluate("document.documentElement.scrollWidth <= innerWidth"))
    for k, s in (("chats", "#panneau-chats"), ("modeles", "#hf"), ("pc", "#page-etat"), ("tout", "#hf")):
        aller(k); print(f"  {k} :", attendre(lambda: visible(s) and allume() == k), "| barre visible :", visible("#hb-nav"), "| trop petits :", page.evaluate(PETITS), "| retour :", retour(lambda: not visible(s) and allume() == "accueil"))
    aller("tout"); aller("pc"); aller("chats"); print("  d'une page à l'autre :", attendre(lambda: visible("#panneau-chats") and not visible("#page-etat") and not visible("#hf")))
    page.locator("#liste-chats .chat").first.tap(); print("  discussion :", attendre(lambda: visible("#page-chat") and not visible("#hb-nav")), "| retour :", retour(lambda: visible("#page-accueil") and visible("#hb-nav")))
    cdp = ctx.new_cdp_session(page)
    def glisser(a, b):
        cdp.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [{"x": 180, "y": a}]})
        for i in range(1, 9):
            cdp.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [{"x": 180, "y": a + (b - a) * i / 8}]}); time.sleep(.02)
        cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []}); time.sleep(.5)
    aller("tout"); time.sleep(.4); glisser(200, 240); un = visible("#hf"); glisser(200, 480); print("  tirer un peu : ouverte", un, "| beaucoup : fermée", not visible("#hf"))
    aller("tout"); time.sleep(.4); glisser(450, 200); bas = page.evaluate("document.querySelector('#hf').scrollTop"); print("  faire défiler ne ferme pas :", bas > 20 and visible("#hf"))
    page.locator("[data-choix]").tap(); page.locator("#hf [data-page=musique]").tap(); page.locator("[data-choix]").tap(); aller("accueil")
    print("  raccourcis choisis :", page.locator(".hf-racc").all_inner_texts()); page.locator("[data-raccourci=musique]").tap()
    print("  raccourci ouvert :", attendre(lambda: page.inner_text("#hf-titre") == "Musique"), "| retour droit à l'accueil :", retour(lambda: not visible("#hf")))
    print("=== 3) la page 3D")
    aller("modeles"); page.locator('[data-id="Lampe.glb"]').tap()
    print("  modèle ouvert :", attendre(lambda: visible("#hf-3d") and page.inner_text(".t3-etat") == "" and page.locator("[data-t=demonter]").is_enabled(), 30))
    page.tap("[data-t=demonter]"); print("  démonté :", attendre(lambda: page.evaluate("HAPPY_FONCTIONS.vue3d.etat.pieces") > 1 and visible(".t3-ecart"), 20))
    print("  son image est gardée :", attendre(lambda: lire("3d/vignette", nom="Lampe.glb").content[8:12] == b"WEBP", 15))
    print("  retour à la collection :", retour(lambda: visible("#hf") and not visible("#hf-3d")), "| puis à l'accueil :", retour(lambda: not visible("#hf")))
    print("=== 4) l'autre style")
    page.tap("#hb-roue"); page.locator("#opt-style").select_option("futuriste"); print("  Jarvis, même barre :", attendre(lambda: page.evaluate("document.documentElement.className.includes('hud') && !document.documentElement.classList.contains('epure') && document.querySelectorAll('#hb-nav button').length === 5 && !!window.HAPPY_FONCTIONS"), 20))
    page.evaluate("localStorage.removeItem('happy.m.style')"); page.goto(B); print("  sans choix, Jarvis :", page.evaluate("document.documentElement.className.includes('hud') && !document.documentElement.classList.contains('epure')"))
    print("  erreurs :", ERREURS)
    nav.close()
print("fini")
sys.stdout.flush()
os._exit(0)
