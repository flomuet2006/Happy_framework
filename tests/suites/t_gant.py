import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# Le gant d'armure : il se pose sur la main plaque par plaque, sait si c'est le dos ou la paume, se charge, tire, et revient sans se remonter quand la main revient.
import os, shutil, sys, time
os.environ["HOME"] = os.path.abspath("home_gant"); shutil.rmtree(os.environ["HOME"], ignore_errors=True); os.makedirs(os.environ["HOME"])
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
    nav = ouvrir(pw); p = nav.new_page(viewport={"width": 1280, "height": 720}); p.set_default_timeout(60_000); p.on("pageerror", lambda e: erreurs.append(str(e).split("\n")[0]))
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
    PEAU = """async ([x, y, forme, cote = 'Right']) => { FAUSSE.base ||= FAUSSE.images[0]; const m = EN(x, y, forme, cote), c = document.createElement('canvas'); c.width = 1280; c.height = 720; const g = c.getContext('2d'); g.drawImage(FAUSSE.base, 0, 0); g.lineCap = g.lineJoin = 'round'; const P = m.points.map(p => [p[0] * 1280, p[1] * 720]), pm = Math.hypot(P[0][0] - P[9][0], P[0][1] - P[9][1]);
      g.strokeStyle = g.fillStyle = '#c98f6e'; for (const [l, w] of [[[0, 1, 2, 3, 4], .24], [[5, 6, 7, 8], .22], [[9, 10, 11, 12], .22], [[13, 14, 15, 16], .21], [[17, 18, 19, 20], .18], [[0, 5, 9, 13, 17, 0], .3]]) { g.lineWidth = pm * w; g.beginPath(); l.forEach((i, n) => n ? g.lineTo(...P[i]) : g.moveTo(...P[i])); g.stroke(); if (l[0] === 0) g.fill(); }
      FAUSSE.images = [await createImageBitmap(c)]; FAUSSE.mains = [m]; for (let i = 0; i < 6; i++) await LUE(); }"""
    gants = lambda: p.evaluate("[...__holo.GANT.mains.values()].filter(h => h.g.visible).map(h => [h.cote, h.k >= 1, h.charge > .9])"); tirs = "() => { const f = __holo.MATIERE.presser; window.TIRS = 0; __holo.MATIERE.presser = (x, y) => { window.TIRS++; f(x, y); }; }"
    p.evaluate("l => FAUSSE.charger(l)", [W.adresse(W.image())]); dire("ferme la tablette"); p.evaluate(tirs); print("=== 1) à la voix"); print("sans gant, « tire » n'est pas pour lui :", dire("tire")); print("« mets le gant » :", dire("mets le gant")); p.wait_for_function("__holo.GANT.actif"); print("le modèle et l'aide s'effacent :", p.evaluate("[getComputedStyle(document.querySelector('#scene')).visibility, getComputedStyle(document.querySelector('#aide')).display]"), "| la croix reste dans l'écran :", p.evaluate("document.querySelector('#b-fermer').getBoundingClientRect().right <= innerWidth"))
    # la pose dure une seconde : notée dans la page à l'image même où elle est à moitié, sinon un PC chargé la regarde trop tard
    p.evaluate("""() => { const G = __holo.GANT, f = G.animer; window.POSE = null; G.animer = (...a) => { f(...a); const h = [...G.mains.values()][0]; if (POSE || !h || h.k <= .3 || h.k >= .7) return;
      const t = [...h.pieces].sort((a, b) => a.userData.ordre - b.userData.ordre); POSE = [t[0].visible, t.at(-1).visible]; G.animer = f; }; }""")
    print("=== 2) il se pose"); p.evaluate(PEAU, [640, 380, "ouverte", "Left"]); p.wait_for_function("POSE"); v = p.evaluate("POSE"); print("le poignet d'abord, le réacteur à la fin :", v); p.wait_for_function("[...__holo.GANT.mains.values()][0].k >= 1"); print("complet :", gants()[0][:2])
    print("il couvre la main :", p.evaluate("(() => { const h = [...__holo.GANT.mains.values()][0], m = __holo.MAINS.liste[0]; return [8, 12, 16, 20].every(i => h.P[i].distanceTo({ x: (1 - m.p[i][0]) * innerWidth, y: innerHeight - m.p[i][1] * innerHeight, z: h.P[i].z }) < 12); })()"), "| ses pixels :", p.evaluate("(() => { __holo.GANT.animer(0); const c = document.querySelector('#gant'), t = document.createElement('canvas'); t.width = 60; t.height = 60; t.getContext('2d').drawImage(c, 610 / 1280 * c.width, 400 / 720 * c.height, 60 / 1280 * c.width, 60 / 720 * c.height, 0, 0, 60, 60); const d = t.getContext('2d').getImageData(0, 0, 60, 60).data; let r = 0, a = 0; for (let i = 0; i < d.length; i += 4) { r += d[i] - d[i + 2]; a += d[i + 3]; } return [a / 3600 > 240, r / 3600 > 20]; })()"))
    print("=== 3) le dos ou la paume"); voir = "([cote]) => { const h = [...__holo.GANT.mains.values()][0], a = h.P[5].clone().sub(h.P[0]), b = h.P[17].clone().sub(h.P[0]); return a.x * b.y - a.y * b.x > 0 === (cote === 'Right') ? 'dos' : 'paume'; }"; c1 = p.evaluate(voir, [gants()[0][0]]); print("vue :", c1); time.sleep(1.6); print("chargé seulement si c'est la paume :", gants()[0][2] == (c1 == "paume"))
    autre = "Right" if c1 == "dos" else "Left"
    for k in range(3): p.evaluate(PEAU, [640, 380, "ouverte", "Left"]); p.evaluate("c => { FAUSSE.mains = FAUSSE.mains.map(m => ({ ...m, cote: c })); }", autre if c1 == "dos" else "Left"); time.sleep(.5)
    p.wait_for_function("[...__holo.GANT.mains.values()].some(h => h.charge > .97)"); print("la paume vers la webcam, le réacteur se charge :", gants()[0][2], "| il éclaire l'image :", p.evaluate("__holo.GANT.lampes().length"))
    print("=== 4) il tire"); print("« tire » :", dire("tire")); p.wait_for_function("TIRS > 0"); print("le coup part, le réacteur se vide :", p.evaluate("TIRS"), not gants()[0][2]); p.wait_for_function("[...__holo.GANT.mains.values()].some(h => h.charge > .97)")
    # une vraie main avance en un tiers de seconde, que le PC soit rapide ou non ; moins de six images lues pendant le geste (PC chargé) : on refait le geste, comme toi
    p.evaluate("""async () => { const m = FAUSSE.mains[0], c = [m.points[9][0], m.points[9][1]], fin = performance.now() + 20000;
      for (;;) { const t0 = performance.now(); let n = 0, t = 0; while (t < 500 && TIRS < 2) { const k = 1 + .42 * Math.min(1, t / 300); FAUSSE.mains = [{ ...m, points: m.points.map(q => [c[0] + (q[0] - c[0]) * k, c[1] + (q[1] - c[1]) * k, q[2]]) }]; await LUE(); n++; t = performance.now() - t0; }
        if (TIRS > 1 || n >= 6 || performance.now() > fin) return; FAUSSE.mains = [m]; await new Promise(r => setTimeout(r, 600)); } }"""); time.sleep(.4); print("la main poussée en avant, il tire tout seul :", p.evaluate("TIRS") > 1)
    dire("montre la tablette"); dire("détache la page"); time.sleep(.9); p.evaluate("(() => { const v = __holo.VOLS.liste[0]; window.SOUFFLE = __holo.VOLS.souffler(v.x, v.y); })()"); time.sleep(1.2); print("un panneau touché s'envole :", p.evaluate("[SOUFFLE, __holo.VOLS.liste.length]")); dire("ferme la tablette")
    print("=== 5) la main s'en va"); cle = p.evaluate("[...__holo.GANT.mains.keys()][0]"); garde = p.evaluate("FAUSSE.mains"); p.evaluate("FAUSSE.mains = []"); time.sleep(1); print("plus de gant à l'écran :", gants(), p.evaluate("document.querySelector('#gant').hidden")); p.evaluate("m => { FAUSSE.mains = m; }", garde); p.wait_for_function("[...__holo.GANT.mains.values()].some(h => h.g.visible)"); print("elle revient vite, il est déjà mis :", gants()[0][1])
    print("« enlève le gant » :", dire("enlève le gant")); p.wait_for_function("!__holo.GANT.mains.size"); print("il s'en va :", p.evaluate("[__holo.GANT.actif, document.querySelector('#gant').hidden, document.body.classList.contains('ar-seul')]")); print("erreurs :", erreurs); nav.close()
sys.stdout.flush(); os._exit(0)
