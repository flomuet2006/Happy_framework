import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# Le téléphone au pouce, dans la vraie page : ouvrir une discussion l'affiche, on revient à l'accueil, les minuteurs et les tâches
# sont sur l'accueil, le minuteur demande sa durée, une feuille se ferme à la croix ou au doigt, rien n'est trop petit ni ne déborde.
import sys, os, time, json, socket, threading
os.environ["HOME"] = os.path.abspath("home_pouce_%d" % int(time.time())); os.makedirs(os.environ["HOME"], exist_ok=True)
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
B = f"http://127.0.0.1:{port}"
jeton = requests.post(B + "/api/appairer", json={"code": T.nouveau_code()["brut"], "nom": "iPhone"}).json()["jeton"]
app = T.appareils.verifier(jeton, "127.0.0.1")["id"]
hier = time.time() - 3 * 86400
T.chats._d[app] = [{"id": "c1", "titre": "Voyage", "cree": hier, "maj": hier, "messages": [m for k in range(12) for m in (
    {"role": "toi", "texte": f"Question {k}", "t": hier}, {"role": "jarvis", "texte": f"**Réponse** {k}, " + "assez longue pour remplir l'écran. " * 4, "t": hier})]}]
ERREURS = []
PETITS = """() => [...document.querySelectorAll("button, input:not([type=checkbox]), select, textarea")].filter(e => { const b = e.getBoundingClientRect(); return b.width && b.bottom > 0 && b.top < innerHeight && (b.width < 40 || b.height < 40); })
  .map(e => (e.id || e.className || e.textContent) + " " + Math.round(b = e.getBoundingClientRect().height))"""

with sync_playwright() as pw:
    nav = ouvrir(pw)
    ctx = nav.new_context(viewport={"width": 360, "height": 640}, has_touch=True, is_mobile=True, locale="fr-FR", service_workers="block",
                          user_agent="Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 Mobile/15E148 Safari/604.1")
    ctx.add_init_script(f"localStorage.setItem('jarvis_jeton', {json.dumps(jeton)});localStorage.setItem('happy.m.style', 'futuriste')")     # le style épuré a sa suite : t_tel_epure
    page = ctx.new_page(); page.set_default_timeout(10_000); page.on("pageerror", lambda e: ERREURS.append(str(e).split("\n")[0]))
    visible = lambda s: page.locator(s).is_visible()

    def attendre(vrai):
        fin = time.time() + 10
        while time.time() < fin:
            if vrai():
                return True
            time.sleep(.1)
        return False

    def petits():
        return page.evaluate(PETITS.replace("Math.round(b = e", "Math.round(e")), page.evaluate("document.documentElement.scrollWidth <= innerWidth")

    page.goto(B); page.locator("#demarrage-happy").wait_for(state="detached", timeout=30_000)
    print("=== 1) l'accueil")
    print("  minuteur en cours :", attendre(lambda: visible("#hb-minuteurs")), page.inner_text("#hb-minuteurs small"), "| à réviser, sans carte :", visible("#t-revision"))
    print("  à faire :", page.inner_text("#t-taches-n"), page.inner_text("#t-taches-une"), "|", page.inner_text("#t-taches-info"), "| à reprendre :", visible("#hb-reprendre"))
    print("  trop petits, sans débordement :", *petits())
    print("  zone vide : vocal ou envoyer, jamais les deux :", visible("#btn-conv") and visible("#btn-envoyer"))
    print("=== 2) une discussion")
    page.tap("[data-nav=chats]"); page.locator("#liste-chats .corps").wait_for()
    print("  aperçu sans étoiles :", "*" not in page.inner_text("#liste-chats .corps small"))
    page.tap("#liste-chats .corps")
    print("  elle s'ouvre :", attendre(lambda: visible("#page-chat")), page.inner_text("#hb-fil-titre"), "| messages :", page.locator("#fil .bulle").count())
    attendre(lambda: not visible("#panneau-chats")); time.sleep(.5)
    reste = lambda: page.evaluate("(f => f.scrollHeight - f.scrollTop - f.clientHeight)(document.querySelector('#fil'))")
    print("  en bas :", reste() < 3, "| boutons sous la dernière réponse seulement :", page.locator(".hb-actes:visible").count())
    print("  trop petits, sans débordement :", *petits())
    page.evaluate("document.querySelector('#fil').scrollTop = 0")
    print("  retour en bas :", attendre(lambda: visible("#hb-bas")), end=" "); page.tap("#hb-bas"); print(attendre(lambda: reste() < 3))
    page.fill("#saisie", "Bonjour")
    print("  en écrivant : envoyer", visible("#btn-envoyer"), "vocal", visible("#btn-conv"))
    page.tap("#btn-envoyer"); print("  réponse :", attendre(lambda: "noté" in page.inner_text("#fil")), DEMANDES, "| toujours en bas :", attendre(lambda: reste() < 3))
    page.evaluate("document.activeElement.blur()"); attendre(lambda: visible("#hb-retour"))
    page.tap("#hb-retour"); print("  retour à l'accueil :", visible("#page-accueil"), "| à reprendre :", visible("#hb-reprendre"))
    page.tap("#hb-reprendre"); print("  reprise :", visible("#page-chat")); page.tap("#hb-retour")
    print("=== 3) les feuilles")
    page.tap("#t-taches"); print("  à faire ouvre les tâches :", visible("#liste-taches"))
    page.tap("#page-etat .hb-croix"); print("  la croix ferme :", not visible("#page-etat"))
    page.tap("[data-nav=pc]"); time.sleep(.5); print("  PC, trop petits, sans débordement :", *petits())
    GLISSER = """d => { const t = document.querySelector("#page-etat .hb-feuille-tete p"), y = t.getBoundingClientRect().y, e = (n, dy) => { const p = new Touch({ identifier: 1, target: t, clientX: 50, clientY: y + dy });
      t.dispatchEvent(new TouchEvent(n, { touches: n === "touchend" ? [] : [p], changedTouches: [p], bubbles: true, cancelable: true })); }; e("touchstart", 0); e("touchmove", d); e("touchend", d); }"""
    page.evaluate(GLISSER, 30); time.sleep(.3); print("  glisser un peu :", "ouverte" if visible("#page-etat") else "fermée", end=" | ")
    page.evaluate(GLISSER, 120); time.sleep(.3); print("beaucoup :", "ouverte" if visible("#page-etat") else "fermée")
    page.evaluate("document.querySelector('#page-accueil [data-dire*=minuteur]').click()"); time.sleep(.5)
    print("  minuteur, rien n'est lancé :", len(DEMANDES) == 1, "| trop petits, sans débordement :", *petits())
    page.tap("#hb-minuteur [data-min='10']"); print("  10 minutes :", attendre(lambda: len(DEMANDES) == 2), DEMANDES[-1])
    page.evaluate("HAPPY_M.allerPage('reglages')"); time.sleep(.5)
    print("  réglages :", page.locator("#hb-sommaire button").all_inner_texts())
    page.locator("#hb-sommaire button", has_text="Langue").tap(); time.sleep(1)
    print("  aller à la langue :", page.evaluate("(() => { const c = document.querySelector('#opt-langue').closest('.carte').getBoundingClientRect(), t = document.querySelector('#page-reglages .hb-feuille-tete').getBoundingClientRect(); return Math.abs(c.top - t.bottom) < 30; })()"))
    print("  erreurs :", ERREURS)
    nav.close()
print("fini")
sys.stdout.flush()
os._exit(0)
