import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# « Scanner » : le PC affiche les deux carrés, l'appareil photo simulé du téléphone regarde CETTE page, et le panneau vient dessus, avec les données du PC et ses boutons.
import sys, os, time, json, io, socket, threading
os.environ["HOME"] = os.path.abspath("home_tel_scanner_%d" % int(time.time())); os.makedirs(os.environ["HOME"], exist_ok=True)
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE", "JARVIS_SANS_BILAN"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE); sys.path.insert(0, os.path.join(RACINE, "tests", "outils"))
from PIL import Image
from playwright.sync_api import sync_playwright
import requests
from page_test import ouvrir
import webcam_tablette as W
import happy as j
import happy_hologramme as H
import happy_mobile as M
import happy_serveur as SRV
j.notifier = lambda *a, **k: None
EVTS, MONTRE = [], []
RDV = [{"id": 1, "titre": "Dentiste", "quand": "2099-01-01T10:00:00", "quand_fr": "demain à 10 h", "passe": False, "avant": 0}, {"id": 2, "titre": "Vieux", "quand": "2020-01-01T10:00:00", "quand_fr": "hier", "passe": True}]


class Ctrl:
    def __init__(self): self._verrou = threading.Lock(); self.traitement_en_cours = False; self.etat = "veille"; self.notifs = []
    def stats(self): return {"ia": True, "modele": "x", "cpu": 41, "ram": 52, "disque": 63, "batterie": "80 %", "minuteurs": []}
    def agenda_donnees(self): return {"agenda": RDV, "taches": [], "cours": []}
    def routines(self): return []
    def publier(self, *a, **k): pass
    def definir_etat(self, e): self.etat = e
    def _sortie(self, *a): pass
    def _toast(self, *a): pass
    def _terminer_traitement(self): pass


sk = socket.socket(); sk.bind(("127.0.0.1", 0)); port = sk.getsockname()[1]; sk.close()
j.CONFIG["telephone_port"] = port
T = M.Telephone(Ctrl()); T.demarrer(); B = f"http://127.0.0.1:{port}"
jeton = requests.post(B + "/api/appairer", json={"code": T.nouveau_code()["brut"], "nom": "iPhone"}).json()["jeton"]
H.mails_tablette = lambda: {"mails": [{"de": "Léa", "sujet": "Vacances <b>"}]}
j.montrer_jarvis = lambda: MONTRE.append(1)
erreurs = []
print("=== 1) la voix et le téléphone")
_ci = H._core.evenement_interface if hasattr(H._core, "evenement_interface") else None
H._core.evenement_interface = lambda type_, **d: (EVTS.append((type_, d)), _ci and _ci(type_, **d))
for p in ("affiche les carrés", "montre-moi les deux carrés sur mon PC", "cache les carrés", "affiche les carrés de couleur"):
    print(f"« {p} » :", H.traiter_reflexe(p.lower(), p), EVTS[-1:] if "couleur" not in p else "")
aut = {"Authorization": "Bearer " + jeton}
print("sans jeton :", requests.get(B + "/api/f/tablette").status_code, requests.post(B + "/api/f/tablette", json={"action": "carres", "actif": True}).status_code)
print("agenda :", requests.get(B + "/api/f/tablette?quoi=agenda", headers=aut).json()); print("mails :", requests.get(B + "/api/f/tablette?quoi=mails", headers=aut).json()["mails"])
print("autre action :", requests.post(B + "/api/f/tablette", json={"action": "effacer"}, headers=aut).status_code)
with sync_playwright() as pw:
    nav = ouvrir(pw)
    print("=== 2) les carrés sur le PC")
    _srv, url = SRV.lancer_serveur(); p = nav.new_page(viewport={"width": 1280, "height": 720}); p.set_default_timeout(30_000); p.on("pageerror", lambda e: erreurs.append(str(e).split("\n")[0]))
    p.goto(url.split("?")[0].rstrip("/") + "/hologramme.html"); p.evaluate("() => import('/carres.js').then(m => { window.C = m; m.montrerCarres(true); m.montrerCarres(true); })")
    print("une seule page, plein écran :", p.evaluate("(() => { const l = document.querySelectorAll('#vue-carres'), b = l[0].getBoundingClientRect(); return l.length === 1 && b.width === innerWidth && b.height === innerHeight; })()"), "|", p.inner_text("#vue-carres p"))
    pc = Image.open(io.BytesIO(p.screenshot())).convert("RGB")
    p.keyboard.press("Escape"); ferme = p.locator("#vue-carres").count() == 0; p.evaluate("C.montrerCarres(true)"); p.click("#vue-carres button"); print("Échap et la croix la ferment :", ferme, p.locator("#vue-carres").count() == 0); p.close()
    print("la page principale la connaît :", 'm.type === "carres"' in open(os.path.join(RACINE, "web", "app.js"), encoding="utf-8").read())

    print("=== 3) dans le téléphone")
    ctx = nav.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, has_touch=True, is_mobile=True, locale="fr-FR", service_workers="block")
    ctx.add_init_script(f"localStorage.setItem('jarvis_jeton', {json.dumps(jeton)}); localStorage.setItem('happy.m.style', 'epure')"); ctx.add_init_script(W.PAGE)
    t = ctx.new_page(); t.set_default_timeout(20_000); t.on("pageerror", lambda e: erreurs.append(str(e).split("\n")[0])); t.goto(B + "/"); t.wait_for_function("window.HAPPY_FONCTIONS && window.HAPPY_M")
    t.wait_for_function("!document.querySelector('#demarrage-happy')?.offsetParent")
    W.L, W.H = 720, 1280; vide = [W.adresse(W.image())]; t.evaluate("async l => { FAUSSE.taille = [720, 1280]; await FAUSSE.charger(l); }", vide)
    ouvre = lambda: (t.evaluate("HAPPY_FONCTIONS.tout()"), t.tap("#hf [data-page=scanner]"), t.wait_for_selector("#vue-scanner"))
    ouvre(); time.sleep(1); print("l'appareil photo de derrière :", t.evaluate("FAUSSE.demandes[0].video.facingMode.ideal"), "| sans le son :", t.evaluate("FAUSSE.demandes[0].audio === false"))
    print("rien en vue :", t.inner_text("#tablette-aide b"), "|", t.inner_text("#tablette-aide span")); cliche = lambda n: os.environ.get("CLICHES") and t.screenshot(path=os.path.join(os.environ["CLICHES"], n + ".png")); cliche("tel_aide")
    EVTS.clear(); t.tap("[data-carres]"); time.sleep(.5); print("le bouton les affiche sur le PC :", EVTS, len(MONTRE) >= 1)

    def pose(nom, taille, ry=0., rx=0., rz=0., sens=(720, 1280), vue=None, cy=.45):
        W.L, W.H = sens; l, h = pc.size; c = W.coins(.5, cy, taille, rx, ry, rz, haut=2.97 * h / l)
        k = min(l / 320, h / 198.4); a, b = (l - 320 * k) / 2, (h - 198.4 * k) / 2; q = W._plan([(0, 0), (l, 0), (l, h), (0, h)], c)
        v = [((q[0] * x + q[1] * y + q[2]) / (q[6] * x + q[7] * y + 1), (q[3] * x + q[4] * y + q[5]) / (q[6] * x + q[7] * y + 1)) for x, y in ((a, b), (l - a, b), (l - a, h - b), (a, h - b))]
        L, H_ = t.viewport_size["width"], t.viewport_size["height"]; e = max(L / W.L, H_ / W.H); vrai = [[L / 2 + (x - W.L / 2) * e, H_ / 2 + (y - W.H / 2) * e] for x, y in v]
        t.evaluate("async l => FAUSSE.charger(l)", [W.adresse(W.image(c, graine=i, photo=pc, **(vue or {}))) for i in range(6)])
        t.wait_for_selector("#tablette.la"); time.sleep(1.2)
        lire = "() => { const b = document.querySelector('#tablette'), m = new DOMMatrix(getComputedStyle(b).transform); return [[0, 0], [b.offsetWidth, 0], [b.offsetWidth, b.offsetHeight], [0, b.offsetHeight]].map(([x, y]) => { const p = m.transformPoint(new DOMPoint(x, y)); return [p.x / p.w, p.y / p.w]; }); }"
        ms = [(time.sleep(.05), t.evaluate(lire))[1] for _ in range(15)]; ec = lambda a, b: max(abs(u - w) for p_, q_ in zip(a, b) for u, w in zip(p_, q_))
        loin, bouge = max(ec(m, vrai) for m in ms), max(ec(x, y) for x, y in zip(ms, ms[1:]))
        print(f"{nom} : le panneau recouvre l'écran du PC, à l'endroit :", loin < 8, "| immobile :", bouge < 2); cliche("tel_" + nom.split(",")[0].replace(" ", "_"))

    pose("debout, de face", .8); print("l'aide s'en va :", not t.locator("#tablette-aide").is_visible())
    print("les carrés sont effacés de l'image du téléphone, le verre est transparent :", t.evaluate("document.querySelector('#tablette').classList.contains('verre')")); t.screenshot(path=os.environ["PHOTOS"] + "/tel_vfx.png") if os.environ.get("PHOTOS") else None
    print("les vraies données :", t.inner_text("#tablette .tb-ligne").replace("\n", " "), "|", t.locator("#tablette .tb-jauge b").all_inner_texts(), "| pages :", t.locator("#tablette nav button").all_inner_texts())
    t.tap("#tablette nav [data-page=mails]", force=True); t.wait_for_selector("#tablette .tb-ligne:has-text('Léa')"); print("un doigt sur « Mails » :", t.inner_text("#tablette .tb-corps").replace("\n", " ")); cliche("tel_mails")
    AG = []; dom = getattr(j, "_domotique", None); dom.happy_appareils.vue = lambda: {"appareils": [{"id": "light.a", "type": "light", "nom": "Lampe", "allume": bool(AG), "lu": True}], "pieces": []}
    dom.happy_appareils.agir = lambda i, q, v="": AG.append((i, q)) or {"ok": True, "message": "Fait."}; j.OUTILS_DISPONIBLES["controle_media"] = lambda action: AG.append(action) or "Lecture / pause basculée."; T.ctrl.media_en_cours = lambda: {"titre": "Around the World", "source": "Spotify"}
    t.tap("#tablette [data-rang]", force=True); t.tap("#tablette nav [data-page=maison]", force=True); t.tap(".tb-app", force=True); t.wait_for_selector(".tb-app.on"); t.tap("#tablette nav [data-page=musique]", force=True); t.wait_for_selector(".tb-titre:has-text('Around')"); t.tap(".tb-lecteur .grand", force=True); time.sleep(.6); cliche("tel_musique")
    print("du doigt, la lampe et la musique du PC :", AG); t.tap("#tablette nav [data-page=minuteurs]", force=True); t.tap(".tb-lecteur button", force=True); time.sleep(.6); print("un minuteur de 5 minutes :", [round(m["duree_s"]) for m in j.minuteurs_actifs()], "| une autre durée :", requests.post(B + "/api/f/minuteurs", json={"action": "lancer", "minutes": 999}, headers=aut).json()["message"])
    pose("de travers, PC qui brille", .7, ry=.5, rx=.2, rz=.12, vue={"lumiere": 1.3, "flou": 1.2})
    t.evaluate("l => FAUSSE.charger(l)", vide); t.wait_for_selector("#tablette:not(.la)", state="attached"); t.wait_for_selector("#tablette-aide.la"); print("carrés perdus de vue, le panneau s'en va et l'aide revient : True")
    EVTS.clear(); t.evaluate("history.back()"); time.sleep(.8); print("retour : fermé, caméra rendue, carrés du PC rangés :", t.locator("#vue-scanner").count() == 0, EVTS)
    t.evaluate("FAUSSE.taille = [1280, 720]"); t.set_viewport_size({"width": 844, "height": 390}); ouvre(); pose("couché, de près", .85, sens=(1280, 720), cy=.5); EVTS.clear(); t.tap("#vue-scanner .sc-fin"); time.sleep(.5); print("la croix ferme, sans rien demander au PC :", t.locator("#vue-scanner").count() == 0, EVTS)
    t.set_viewport_size({"width": 390, "height": 844}); t.evaluate("FAUSSE.refus = true"); ouvre(); t.wait_for_selector("#tablette-aide b:has-text('ouvre pas')"); time.sleep(3); print("appareil photo refusé :", t.inner_text("#tablette-aide b"), "|", t.inner_text("#tablette-aide span")); t.tap("#vue-scanner .sc-fin")
    print("erreurs :", erreurs); nav.close()
sys.stdout.flush(); os._exit(0)
