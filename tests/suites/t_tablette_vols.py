import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# Les panneaux en vol : une page arrachée à la feuille avec deux doigts, posée, agrandie, jetée, remise ; le modèle 3D sorti de la vitre, posé sur la main.
import os, shutil, sys, time
os.environ["HOME"] = os.path.abspath("home_tablette_vols"); shutil.rmtree(os.environ["HOME"], ignore_errors=True); os.makedirs(os.environ["HOME"])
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
# Le temps de la page ne saute jamais : quand le PC s'arrête un instant sur une image, l'horloge l'attend. Sinon une main immobile trop longtemps passe
# pour une main revenue d'ailleurs, et le geste repart de zéro : c'est le PC qu'on testerait, pas HAPPY.
HORLOGE = """(() => { const vrai = performance.now.bind(performance), image = requestAnimationFrame.bind(window); let avant = vrai(), ici = avant;
  performance.now = () => { const t = vrai(); ici += Math.min(t - avant, 40); avant = t; return ici; }; window.requestAnimationFrame = f => image(() => f(performance.now()));
  Object.defineProperty(AnimationTimeline.prototype, "currentTime", { configurable: true, get: () => performance.now() }); })()"""
OUTILS = """() => { window.EN = (x, y, forme, cote = 'Right') => { const m = MAIN(cote, .5, .5, forme), P = m.points, c = forme === 'pince' ? [(P[4][0] + P[8][0]) / 2, (P[4][1] + P[8][1]) / 2] : [P[9][0], P[9][1]], dx = 1 - x / innerWidth - c[0], dy = y / innerHeight - c[1]; return { ...m, points: P.map(q => [q[0] + dx, q[1] + dy, q[2] || 0]) }; };
  // chaque position attend d'avoir été LUE : le navigateur des tests dessine la 3D à deux images par seconde
  window.LUE = async () => { const t = __holo.MAINS.t; while (__holo.MAINS.t === t) await new Promise(r => setTimeout(r, 4)); };
  window.GLISSER = async (l, ms) => { const t0 = performance.now(), n = Math.ceil(ms / 80); for (let i = 1; i <= n || performance.now() - t0 < ms; i++) { const k = Math.min(1, i / n); FAUSSE.mains = l.map(([a, b, forme, cote]) => EN(a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k, forme, cote)); await LUE(); } await LUE(); }; }"""

with sync_playwright() as pw:
    nav = ouvrir(pw); p = nav.new_page(viewport={"width": 1280, "height": 720}); p.set_default_timeout(20_000); p.on("pageerror", lambda e: erreurs.append(str(e).split("\n")[0]))
    _srv, url = SRV.lancer_serveur(); base = url.split("?")[0].rstrip("/"); p.add_init_script(HORLOGE); dormir = lambda s: p.evaluate("async ms => { const t = performance.now(); while (performance.now() - t < ms) await new Promise(r => setTimeout(r, 4)); }", s * 1000); p.add_init_script(W.PAGE.replace("ips: 30", "ips: 12")); dire("montre la tablette"); p.goto(base + "/hologramme.html"); p.wait_for_function("window.__holo && __holo.TABLETTE.ouverte")
    # sans photo, rien n'est dessiné : les mains sont lues aussi vite que sur un vrai PC
    p.evaluate("() => { __holo.S.qualiteFixe = true; __holo.FX.actif = false; %s }" % ("" if os.environ.get("PHOTOS") else "__holo.rendu.render = () => {};")); p.evaluate("() => {" + open(os.path.join(RACINE, "tests", "outils", "mains.js"), encoding="utf-8").read() + "}"); p.evaluate(OUTILS)
    if not os.environ.get("PHOTOS"): p.add_style_tag(content="*, *::before, *::after { backdrop-filter: none !important; filter: none !important; animation: none !important; box-shadow: none !important; text-shadow: none !important; }")
    feuille = lambda x=.48, y=.54, l=.42: (p.evaluate("l => FAUSSE.charger(l)", [W.adresse(W.image(W.coins(x, y, l), graine=i)) for i in range(2)]), p.wait_for_selector("#tablette.la"), dormir(.8)); vide = lambda: (p.evaluate("l => FAUSSE.charger(l)", [W.adresse(W.image())]), dormir(1.6))
    g = lambda *l, ms=300: p.evaluate("([l, ms]) => GLISSER(l, ms)", [l, ms]); photo = lambda n: p.screenshot(path=f"{os.environ['PHOTOS']}/{n}.png") if os.environ.get("PHOTOS") else None
    vols = lambda: p.evaluate("__holo.VOLS.liste.filter(v => !v.fin).map(v => v.T?.page || 'modèle 3D')"); lieu = lambda i=-1: p.evaluate("i => { const v = __holo.VOLS.liste.at(i); return [v.x, v.y, v.l]; }", i); mere = lambda: p.evaluate("__holo.TABLETTE.page"); rien = lambda: (p.evaluate("FAUSSE.mains = []"), dormir(.5))
    def tirer(a, b, ms=600, pause=400):
        g([a, a, "ouverte"], ms=350); g([a, a, "pince"], ms=250); g([a, b, "pince"], ms=ms); g([b, b, "pince"], ms=pause); g([b, b, "ouverte"], ms=350); rien()
    pres = lambda a, b, d=45: abs(a[0] - b[0]) < d and abs(a[1] - b[1]) < d
    feuille(); dire("mon agenda"); dormir(.5); C = [660, 330]
    print("=== 1) prendre et poser"); g([C, C, "ouverte"]); g([C, C, "pince"], ms=250); print("pincée, elle s'allume sans partir :", p.evaluate("document.querySelector('#tablette').classList.contains('tenu')"), vols()); g([C, C, "ouverte"]); rien(); print("lâchée sur place :", vols(), mere())
    tirer(C, [260, 190]); print("tirée, elle flotte :", vols(), "| là où la main l'a laissée :", pres(lieu(), [262, 221], 60), "| la feuille repart de l'accueil :", mere()); a = lieu(); dormir(.5); print("immobile :", pres(a, lieu(), 1)); photo("vol_pose")
    x, y, l = lieu(); vide(); print("feuille rangée, elle reste, sans message d'aide :", vols(), p.is_visible("#tablette"), p.evaluate("document.querySelector('#tablette-aide').classList.contains('la')"))
    print("=== 2) la main qui tient la feuille ne prend rien"); feuille(); g([[640, 380], [640, 380], "pince"], ms=600); p.evaluate("l => FAUSSE.charger(l)", [W.adresse(W.image(W.coins(.62, .54, .42), graine=1))]); g([[640, 380], [460, 380], "pince"], ms=500); dormir(.3); print("déjà fermée quand elle arrive :", vols()); rien(); feuille()
    g([C, C, "ouverte"], ms=350); g([C, C, "pince"], ms=250); cs = [W.adresse(W.image(W.coins(.48 + k * .025, .54, .42), graine=k)) for k in range(6)]
    for k, c in enumerate(cs): q = [C[0] - k * 32, C[1]]; p.evaluate("l => FAUSSE.charger(l)", [c]); g([q, q, "pince"], ms=140)
    print("fermée ensuite, elle bouge avec la feuille :", vols()); rien(); feuille()
    print("=== 3) à deux mains"); q, r = [x - 60, y], [x + 60, y]; g([q, q, "ouverte", "Left"], [r, r, "ouverte"], ms=350); g([q, q, "pince", "Left"], [r, r, "pince"], ms=300); q2, r2 = [x - 110, y + 20], [x + 110, y + 20]; g([q, q2, "pince", "Left"], [r, r2, "pince"], ms=500); g([q2, q2, "pince", "Left"], [r2, r2, "pince"], ms=500)
    l2 = lieu()[2]; print("mains écartées de moitié en plus, le panneau aussi :", 1.4 < l2 / l < 2.2); q3, r3 = [120, 360], [900, 360]; g([q2, q3, "pince", "Left"], [r2, r3, "pince"], ms=500); g([q3, q3, "ouverte", "Left"], [r3, r3, "ouverte"], ms=400); rien(); dormir(.6)
    print("très grand, il remplit l'écran, bien droit :", [round(v) for v in lieu()], p.evaluate("(() => { const c = __holo.VOLS.liste[0].coins; return Math.abs(c[0][1] - c[1][1]) < 2 && c.every(([x, y]) => x > 0 && y > 40 && x < innerWidth && y < innerHeight); })()")); photo("vol_geant")
    vise = lambda t: p.evaluate("""t => { const b = [...document.querySelectorAll('.tb-vol nav button')].find(b => b.textContent === t).getBoundingClientRect(), P = MAIN("Right", .5, .5, "poing"), O = MAIN("Right", .5, .5, "ouverte"); for (const i of [5, 6, 7, 8]) { P.points[i] = O.points[i]; P.monde[i] = O.monde[i]; }
      const dx = 1 - (b.x + b.width / 2) / innerWidth - P.points[8][0], dy = (b.y + b.height / 2) / innerHeight - P.points[8][1]; FAUSSE.mains = [{ ...P, points: P.points.map(q => [q[0] + dx, q[1] + dy, 0]) }]; }""", t)
    vise("PC"); p.wait_for_function("__holo.VOLS.liste[0].T.page === 'systeme'"); rien(); print("l'index y clique aussi, la feuille dessous ne change pas :", vols(), mere())
    q, r = [500, 330], [800, 330]; q2, r2 = [555, 330], [745, 330]; g([q, q, "ouverte", "Left"], [r, r, "ouverte"], ms=350); g([q, q, "pince", "Left"], [r, r, "pince"], ms=300); g([q, q2, "pince", "Left"], [r, r2, "pince"], ms=500); g([q2, q2, "pince", "Left"], [r2, r2, "pince"], ms=400); g([q2, q2, "ouverte", "Left"], [r2, r2, "ouverte"], ms=400); rien(); print("refermé sur la feuille, il y retourne :", vols(), mere())
    print("=== 4) jeter"); tirer(C, [260, 190]); b = lieu(); b = [b[0], b[1]]; g([b, b, "ouverte"], ms=350); g([b, b, "pince"], ms=300); g([b, [b[0] + 900, b[1] - 60], "pince"], ms=240); g([[b[0] + 900, b[1] - 60]] * 2 + ["ouverte"], ms=300); print("d'un geste vif, il part :", vols()); dormir(.9); print("et disparaît :", p.locator(".tb-vol").count()); rien()
    print("=== 5) à la souris et à la voix"); m = p.mouse; m.move(660, 330); m.down(); m.move(500, 250, steps=5); m.move(300, 200, steps=5); dormir(.5); m.up(); print("la souris la décroche aussi :", vols()); v = lieu()[2]; m.move(300, 200); m.wheel(0, -300); dormir(.6); print("la molette l'agrandit :", lieu()[2] > v * 1.2)
    print("« détache la page » :", dire("détache la page")); dormir(.5); [(dire("détache le panneau"), dormir(.5)) for _ in range(4)]; print("jamais plus de quatre :", len(vols())); print("« agrandis le panneau » :", dire("agrandis le panneau")); dormir(.8); print(max(p.evaluate("__holo.VOLS.liste.map(v => v.l)")) > 800)
    print("« range les panneaux » :", dire("range les panneaux")); dormir(.7); print(vols(), "| pas un ordre :", dire("j'ai rangé les panneaux solaires"))
    print("=== 6) le modèle sort de la vitre"); dire("affiche la turbine"); p.wait_for_function("__holo.TABLETTE.page === 'modele' && __holo.S.objetNom === 'turbine'"); dormir(1.2); o = p.evaluate("(() => { const c = __holo.TABLETTE.coins; return [(c[0][0] + c[2][0]) / 2, (c[0][1] + c[2][1]) / 2 - 20]; })()")
    tirer(o, [300, 260]); print("tiré, seul :", vols(), mere()); ecran = lambda: p.evaluate("(() => { const q = __holo.objets.position.clone().project(__holo.camera); return [(q.x + 1) / 2 * innerWidth, (1 - q.y) / 2 * innerHeight]; })()"); dormir(.4); print("dessiné où il flotte :", p.evaluate("__holo.objets.visible"), pres(ecran(), lieu(), 6)); photo("modele_sorti")
    x, y, _ = lieu(); g([[x, y + 190]] * 2 + ["ouverte"], ms=700); g([[x, y + 190], [860, 520], "ouverte"], ms=700); g([[860, 520]] * 2 + ["ouverte"], ms=500); s = lieu(); print("posé sur la main ouverte, il la suit :", abs(s[0] - 860) < 110 and s[1] < 420); photo("modele_main"); rien(); dormir(.3); print("main partie, il reste :", pres(s, lieu(), 25), vols())
    r0 = p.evaluate("__holo.objets.children.at(-1).rotation.y"); q, r = [560, 420], [720, 420]; g([q, q, "poing", "Left"], [r, r, "poing"], ms=400); g([q, [360, 420], "poing", "Left"], [r, [920, 420], "poing"], ms=700); g([[360, 420]] * 2 + ["poing", "Left"], [[920, 420]] * 2 + ["poing"], ms=300); print("deux poings écartés, ses pièces se séparent :", p.evaluate("[...__holo.objets.children].some(o => o.userData.cible > .4)")); dormir(.8); photo("modele_eclate"); rien()
    dire("range les panneaux"); dormir(.7); print("rangé :", vols(), p.evaluate("__holo.objets.visible")); dire("montre la tablette"); print("« ferme la tablette » emporte tout :", (dire("détache la page"), dormir(.5), dire("ferme la tablette"), dormir(.6))[2], p.locator(".tb-vol").count(), p.evaluate("__holo.TABLETTE.ouverte"))
    print("erreurs :", erreurs); nav.close()
sys.stdout.flush(); os._exit(0)
