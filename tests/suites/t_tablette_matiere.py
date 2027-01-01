import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# La matière et la lumière : un panneau se construit en particules, se désagrège, le doigt fait des étincelles, la main passe devant et prend la couleur du panneau.
import os, shutil, sys, time
os.environ["HOME"] = os.path.abspath("home_tablette_matiere"); shutil.rmtree(os.environ["HOME"], ignore_errors=True); os.makedirs(os.environ["HOME"])
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE); sys.path.insert(0, os.path.join(RACINE, "tests", "outils"))
from playwright.sync_api import sync_playwright
from page_test import ouvrir
import webcam_tablette as W
import happy as j
import happy_hologramme as H
import happy_serveur as SRV
j.creer_completion = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("hors ligne")); H.definir_fenetre(lambda oui: None); dire = lambda t: H.traiter_reflexe(t, t); erreurs = []
# des mains simulées : le bout des doigts est à l'endroit demandé, et glisse d'un point à l'autre
OUTILS = """() => { window.EN = (x, y, forme, cote = 'Right') => { const m = MAIN(cote, .5, .5, forme), P = m.points, c = forme === 'pince' ? [(P[4][0] + P[8][0]) / 2, (P[4][1] + P[8][1]) / 2] : [P[9][0], P[9][1]], dx = 1 - x / innerWidth - c[0], dy = y / innerHeight - c[1]; return { ...m, points: P.map(q => [q[0] + dx, q[1] + dy, q[2] || 0]) }; };
  // chaque position attend d'avoir été LUE : le navigateur des tests dessine la 3D à deux images par seconde
  window.LUE = async () => { const t = __holo.MAINS.t; while (__holo.MAINS.t === t) await new Promise(r => setTimeout(r, 4)); };
  window.GLISSER = async (l, ms) => { const t0 = performance.now(), n = Math.ceil(ms / 80); for (let i = 1; i <= n || performance.now() - t0 < ms; i++) { const k = Math.min(1, i / n); FAUSSE.mains = l.map(([a, b, forme, cote]) => EN(a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k, forme, cote)); await LUE(); } await LUE(); }; }"""

with sync_playwright() as pw:
    nav = ouvrir(pw); p = nav.new_page(viewport={"width": 1280, "height": 720}); p.set_default_timeout(20_000); p.on("pageerror", lambda e: erreurs.append(str(e).split("\n")[0]))
    _srv, url = SRV.lancer_serveur(); base = url.split("?")[0].rstrip("/"); p.add_init_script(W.PAGE.replace("ips: 30", "ips: 12")); dire("montre la tablette"); p.goto(base + "/hologramme.html"); p.wait_for_function("window.__holo && __holo.TABLETTE.ouverte")
    # sans photo, rien n'est dessiné : les mains sont lues aussi vite que sur un vrai PC
    p.evaluate("() => { __holo.S.qualiteFixe = true; __holo.FX.actif = false; %s }" % ("" if os.environ.get("PHOTOS") else "__holo.rendu.render = () => {};")); p.evaluate("() => {" + open(os.path.join(RACINE, "tests", "outils", "mains.js"), encoding="utf-8").read() + "}"); p.evaluate(OUTILS)
    if not os.environ.get("PHOTOS"): p.add_style_tag(content="*, *::before, *::after { backdrop-filter: none !important; filter: none !important; animation: none !important; box-shadow: none !important; text-shadow: none !important; }")
    feuille = lambda x=.48, y=.54, l=.42: (p.evaluate("l => FAUSSE.charger(l)", [W.adresse(W.image(W.coins(x, y, l), graine=i)) for i in range(2)]), p.wait_for_selector("#tablette.la"), time.sleep(.8)); vide = lambda: (p.evaluate("l => FAUSSE.charger(l)", [W.adresse(W.image())]), time.sleep(1.6))
    g = lambda *l, ms=300: p.evaluate("([l, ms]) => GLISSER(l, ms)", [l, ms]); photo = lambda n: p.screenshot(path=f"{os.environ['PHOTOS']}/{n}.png") if os.environ.get("PHOTOS") else None
    vols = lambda: p.evaluate("__holo.VOLS.liste.filter(v => !v.fin).map(v => v.T?.page || 'modèle 3D')"); lieu = lambda i=-1: p.evaluate("i => { const v = __holo.VOLS.liste.at(i); return [v.x, v.y, v.l]; }", i); mere = lambda: p.evaluate("__holo.TABLETTE.page"); rien = lambda: (p.evaluate("FAUSSE.mains = []"), time.sleep(.5))
    def tirer(a, b, ms=600, pause=400):
        g([a, a, "ouverte"], ms=350); g([a, a, "pince"], ms=250); g([a, b, "pince"], ms=ms); g([b, b, "pince"], ms=pause); g([b, b, "ouverte"], ms=350); rien()
    pres = lambda a, b, d=45: abs(a[0] - b[0]) < d and abs(a[1] - b[1]) < d
    # une main peinte dans l'image de la webcam, là où elle est annoncée
    PEAU = """async ([x, y, forme]) => { FAUSSE.base ||= FAUSSE.images[0]; const m = EN(x, y, forme), c = document.createElement('canvas'); c.width = 1280; c.height = 720; const g = c.getContext('2d'); g.drawImage(FAUSSE.base, 0, 0); g.lineCap = g.lineJoin = 'round'; const P = m.points.map(p => [p[0] * 1280, p[1] * 720]), pm = Math.hypot(P[0][0] - P[9][0], P[0][1] - P[9][1]);
      g.strokeStyle = g.fillStyle = '#c98f6e'; for (const [l, w] of [[[0, 1, 2, 3, 4], .24], [[5, 6, 7, 8], .22], [[9, 10, 11, 12], .22], [[13, 14, 15, 16], .21], [[17, 18, 19, 20], .18], [[0, 5, 9, 13, 17, 0], .3]]) { g.lineWidth = pm * w; g.beginPath(); l.forEach((i, n) => n ? g.lineTo(...P[i]) : g.moveTo(...P[i])); g.stroke(); if (l[0] === 0) g.fill(); }
      FAUSSE.images = [await createImageBitmap(c)]; FAUSSE.mains = [m]; for (let i = 0; i < 6; i++) await LUE(); }"""
    COULEUR = "([q, x, y]) => { const c = document.querySelector(q), k = c.width / innerWidth, d = c.getContext('2d').getImageData(x * k, y * k, 6, 6).data; return c.hidden ? null : [0, 1, 2, 3].map(j => { let s = 0; for (let i = j; i < d.length; i += 4) s += d[i]; return Math.round(s / 36); }); }"
    COMPTER = "() => { const M = __holo.MATIERE; window.NE = 0; window.PARTI = 0; for (const [n, k] of [['naitre', 'NE'], ['partir', 'PARTI']]) { const f = M[n]; M[n] = (...a) => { window[k]++; return f(...a); }; } }"
    p.evaluate(COMPTER); compte = lambda: p.evaluate("[NE, PARTI]"); grains = lambda: p.evaluate("__holo.MATIERE.grains.length")
    print("=== 1) la matière"); image = lambda oui: p.evaluate("l => FAUSSE.charger(l)", [W.adresse(W.image(W.coins(.48, .54, .42), graine=0) if oui else W.image())])
    image(True); p.wait_for_function("NE > 0"); print("la feuille apparaît, le panneau se construit :", compte(), p.evaluate("!document.querySelector('#matiere').hidden")); p.wait_for_function("!__holo.MATIERE.grains.length"); time.sleep(.2); print("puis plus rien à dessiner :", p.evaluate("document.querySelector('#matiere').hidden"))
    p.evaluate("() => { const M = __holo.MATIERE, a = __holo.TABLETTE, c = a.coins, t = performance.now(); NE = PARTI = 0; M.vider(); M.suivre([{ cle: 'x', coins: c }], t); M.suivre([], t + 150); window.R1 = PARTI; M.suivre([{ cle: 'x', coins: c }], t + 200); window.R2 = NE; M.suivre([], t + 600); window.R3 = PARTI; M.suivre([], t + 700); window.R4 = PARTI; M.vider(); }"); print("mal vue un instant, rien ne bouge ; vraiment partie, une seule fois :", p.evaluate("[R1, R2, R3, R4]"))
    p.wait_for_selector("#tablette.la"); p.evaluate("NE = PARTI = 0"); image(False); p.wait_for_function("PARTI > 0"); print("la feuille s'en va, il se désagrège :", grains() > 100); image(True); p.wait_for_selector("#tablette.la"); time.sleep(1)
    print("=== 2) le doigt"); dire("détache la page"); time.sleep(1); p.evaluate("__holo.MATIERE.vider()"); p.evaluate(PEAU, [330, 330, "ouverte"]); p.wait_for_function("__holo.MATIERE.grains.length > 0"); print("posé sur un panneau, il fait des étincelles : True")
    p.evaluate("(() => { __holo.MATIERE.presser(400, 300); })()"); print("un bouton pressé, un anneau doré :", p.evaluate("[__holo.MATIERE.ondes.length, __holo.MATIERE.grains.some(g => g.or)]"))
    print("=== 3) la lumière"); X, Y = 330, 330; time.sleep(.4); main = p.evaluate(COULEUR, ["#tablette-devant", X, Y]); print("la main passe devant le panneau en vol :", main and main[3] > 240, "| dans l'image, elle a pris du bleu :", main and main[2] - main[0] > -60)
    fond = lambda: p.evaluate(COULEUR, ["#fond-ar-page", 640, 150]); loin = lambda: p.evaluate(COULEUR, ["#fond-ar-page", 1255, 60]); a, l1 = fond(), loin(); p.evaluate("__holo.MATIERE.nuit = 1e12"); time.sleep(.5); b, l2 = fond(), loin(); sans = p.evaluate(COULEUR, ["#tablette-devant", X, Y]); print("près du panneau, l'image est plus bleue que sans lumière :", (a[2] - a[0]) - (b[2] - b[0]) > 15, "| loin, elle garde sa couleur :", abs((l1[2] - l1[0]) - (l2[2] - l2[0])) < 12, "| la main sans lumière est plus chaude :", (sans[0] - sans[2]) - (main[0] - main[2]) > 15)
    p.evaluate("__holo.MATIERE.nuit = 0; FAUSSE.mains = []"); image(True)
    print("=== 4) moins de mouvement"); p.emulate_media(reduced_motion="reduce"); p.evaluate("__holo.MATIERE.vider()"); dire("range les panneaux"); dire("ferme la tablette"); time.sleep(.6); print("aucun grain :", grains()); print("erreurs :", erreurs); nav.close()
sys.stdout.flush(); os._exit(0)
