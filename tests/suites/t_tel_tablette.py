import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# La tablette hologramme sans imprimer : le téléphone affiche les marqueurs (droit ou couché), et la webcam simulée du PC, qui regarde CETTE page, pose l'écran autour.
import sys, os, time, json, io, socket, threading
os.environ["HOME"] = os.path.abspath("home_tel_tablette_%d" % int(time.time())); os.makedirs(os.environ["HOME"], exist_ok=True)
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


class Ctrl:
    def __init__(self): self._verrou = threading.Lock(); self.traitement_en_cours = False; self.etat = "veille"; self.notifs = []
    def stats(self): return {"ia": True, "modele": "x", "cpu": 1, "ram": 2, "disque": 3, "batterie": None, "minuteurs": []}
    def agenda_donnees(self): return {"agenda": [], "taches": []}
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
miroir = lambda c: [[1280 - x, y] for x, y in (c[1], c[0], c[3], c[2])]
ecart = lambda a, b: max(abs(u - v) for p, q in zip(a, b) for u, v in zip(p, q))
erreurs = []
with sync_playwright() as pw:
    nav = ouvrir(pw)
    print("=== 1) sur le téléphone")
    ctx = nav.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, has_touch=True, is_mobile=True, locale="fr-FR", service_workers="block")
    ctx.add_init_script(f"localStorage.setItem('jarvis_jeton', {json.dumps(jeton)}); localStorage.setItem('happy.m.style', 'epure')")
    t = ctx.new_page(); t.set_default_timeout(20_000); t.on("pageerror", lambda e: erreurs.append(str(e).split("\n")[0])); t.goto(B + "/"); t.wait_for_function("window.HAPPY_FONCTIONS && window.HAPPY_M")
    t.wait_for_function("!document.querySelector('#demarrage-happy')?.offsetParent"); t.evaluate("HAPPY_FONCTIONS.tout()"); t.tap("#hf [data-page=tablette]"); t.wait_for_selector("#vue-tablette")
    print("« Tout », « Tablette » :", t.inner_text(".tb-conseil b")); print("  ", t.inner_text(".tb-conseil span"))
    t.tap(".tb-conseil"); print("un doigt, le conseil s'efface :", t.locator(".tb-conseil").is_visible())
    time.sleep(.6); droit = Image.open(io.BytesIO(t.screenshot())).convert("RGB").rotate(90, expand=True)
    print("tenu droit, la planche se couche toute seule :", t.evaluate("(() => { const b = document.querySelector('#vue-tablette svg').getBoundingClientRect(); return b.height > 1.9 * Math.min(b.width, 390) && b.left >= 0 && b.right <= innerWidth; })()"))
    t.set_viewport_size({"width": 844, "height": 390}); time.sleep(.4); couche = Image.open(io.BytesIO(t.screenshot())).convert("RGB")
    t.tap("#vue-tablette button"); print("la croix la ferme :", t.locator("#vue-tablette").count() == 0)
    t.evaluate("HAPPY_FONCTIONS.tout()"); t.tap("#hf [data-page=tablette]"); t.wait_for_selector("#vue-tablette"); time.sleep(1); t.evaluate("history.back()"); time.sleep(.6)
    print("le geste « retour » la ferme, sans quitter l'appli :", t.locator("#vue-tablette").count() == 0 and t.evaluate("!!window.HAPPY_M"))
    print("=== 2) devant la webcam du PC")
    p = nav.new_page(viewport={"width": 1280, "height": 720}); p.set_default_timeout(30_000); p.on("pageerror", lambda e: erreurs.append(str(e).split("\n")[0]))
    _srv, url = SRV.lancer_serveur(); H.definir_fenetre(lambda oui: None); p.add_init_script(W.PAGE); print(H.traiter_reflexe("montre la tablette", "montre la tablette"))
    p.goto(url.split("?")[0].rstrip("/") + "/hologramme.html"); p.wait_for_function("window.__holo && __holo.TABLETTE.ouverte"); p.evaluate("() => { __holo.S.qualiteFixe = true; __holo.FX.actif = false; }")
    p.wait_for_selector("#tablette-aide.la"); print("l'aide :", p.inner_text("#tablette-aide b"), "|", p.inner_text("#tablette-aide button"))
    for nom, photo, pose, vue in (("couché, à 50 cm", couche, {"taille": .27, "ry": .3, "rx": .15}, {}), ("à 1 m", couche, {"taille": .14}, {}), ("appli restée droite", droit, {"taille": .27, "rz": .1}, {}), ("dans le noir, écran éblouissant", couche, {"taille": .27}, {"lumiere": 1.35, "flou": 2})):
        l, h = photo.size; c = W.coins(.5, .56, haut=2.97 * h / l, **pose); vrai = miroir(W.ecran_telephone(c, l, h))
        p.evaluate("async l => { await FAUSSE.charger(l); await new Promise(r => setTimeout(r, 400)); }", [W.adresse(W.image(c, graine=i, photo=photo, **vue)) for i in range(6)])
        p.wait_for_function("v => { const c = __holo.TABLETTE.coins; return c && Math.max(...c.map((q, i) => Math.hypot(q[0] - v[i][0], q[1] - v[i][1]))) < 60; }", arg=vrai); time.sleep(.8)
        mesures = p.evaluate("async () => { const r = []; for (let i = 0; i < 20; i++) { await new Promise(f => setTimeout(f, 50)); r.push(__holo.TABLETTE.coins); } return r; }")
        loin = max(ecart(m, vrai) for m in mesures if m); tremble = max(ecart(a, b) for a, b in zip(mesures, mesures[1:]) if a and b)
        print(f"{nom} : écran autour du téléphone, à sa place :", loin < 12, "| immobile :", tremble < 2.5, "| plus grand que lui :", round((vrai[1][0] - vrai[0][0]) / (c[1][0] - c[0][0]), 1))
        if os.environ.get("CLICHES"): p.screenshot(path=os.path.join(os.environ["CLICHES"], nom.split(",")[0].replace(" ", "_") + ".png"))
    if os.environ.get("CLICHES"): couche.save(os.environ["CLICHES"] + "/couche.png"); droit.save(os.environ["CLICHES"] + "/droit.png")
    print("erreurs :", erreurs); nav.close()
sys.stdout.flush(); os._exit(0)
