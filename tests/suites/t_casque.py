import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# Le casque vu de l'intérieur : les mâchoires se ferment, le visage est cadré en gros plan, les données de HAPPY s'écrivent autour et suivent la tête.
import os, re, shutil, sys, time
os.environ["HOME"] = os.path.abspath("home_casque"); shutil.rmtree(os.environ["HOME"], ignore_errors=True); os.makedirs(os.environ["HOME"])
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
    # un visage simulé : 478 points sur un ovale, à la place demandée, et la matrice de la tête tournée de `lacet` degrés
    VISAGE = """([x, y, h, lacet = 0]) => { const P = Array.from({ length: 478 }, (_, i) => { const a = i * 2.4, r = Math.sqrt((i % 97) / 97); return [x + Math.cos(a) * r * h * .2, y + Math.sin(a) * r * h * .42, 0]; }); P[10] = [x, y - h / 2, 0]; P[152] = [x, y + h / 2, 0]; P[234] = [x - h * .21, y, 0]; P[454] = [x + h * .21, y, 0]; P[33] = [x - h * .12, y - h * .1, 0]; P[263] = [x + h * .12, y - h * .1, 0]; P[468] = [x - h * .07, y - h * .1, 0];
      const a = -lacet * Math.PI / 180, c = Math.cos(a), s = Math.sin(a); FAUSSE.visage = { points: P, matrice: [c, 0, -s, 0, 0, 1, 0, 0, s, 0, c, 0, 0, 0, 0, 1] }; }"""
    la = lambda: p.evaluate("[__holo.CASQUE.actif, document.querySelector('#casque').className.trim().split(' ').sort().join(' '), document.querySelector('#casque').hidden]")
    p.evaluate("l => FAUSSE.charger(l)", [W.adresse(W.image())]); dire("ferme la tablette"); print("=== 1) à la voix"); print("« mets le casque » :", dire("mets le casque")); p.wait_for_selector("#casque.ferme", state="attached"); print("les mâchoires se ferment"); p.wait_for_selector("#casque.la.ouvre"); print("puis les écrans s'allument :", la())
    print("la barre de boutons est cachée dessous, mais on peut sortir :", p.evaluate("(() => { const e = document.elementFromPoint(640, 16); return !!e.closest('#casque'); })()"), p.is_visible("#casque-sortir"))
    print("=== 2) sans visage"); p.wait_for_selector("#casque.seul", timeout=8000); print("il le demande :", p.inner_text(".cq-aide"))
    print("=== 3) le visage"); p.evaluate(VISAGE, [.5, .5, .36]); p.wait_for_selector(".cq-plan.oeil.la"); time.sleep(1.4); cadre = lambda: p.evaluate("(() => { const c = __holo.CASQUE.cadre, v = __holo.S.page.video, P = FAUSSE.visage.points; return [(P[152][1] - P[10][1]) * v.videoHeight * c.e / innerHeight, (c.x + (1 - (P[234][0] + P[454][0]) / 2) * v.videoWidth * c.e) / innerWidth, c.x <= .5 && c.y <= .5 && c.x + v.videoWidth * c.e >= innerWidth - .5 && c.y + v.videoHeight * c.e >= innerHeight - .5]; })()")
    a = cadre(); print("en gros plan, au milieu, sans bord vide :", .68 < a[0] < .8, abs(a[1] - .5) < .03, a[2], "| plus de message :", p.evaluate("!document.querySelector('#casque').classList.contains('seul')"))
    o = p.evaluate("(() => { const b = document.querySelector('.cq-plan.oeil').getBoundingClientRect(), c = __holo.CASQUE.cadre, v = __holo.S.page.video, q = FAUSSE.visage.points[468]; return Math.hypot(b.x + b.width / 2 - c.x - (1 - q[0]) * v.videoWidth * c.e, b.y + b.height / 2 - c.y - q[1] * v.videoHeight * c.e); })()"); print("le viseur est sur l'œil :", o < 40)
    p.evaluate(VISAGE, [.12, .2, .3]); time.sleep(1.4); print("tout au bord de l'image, toujours rien de vide :", cadre()[2])
    p.evaluate(VISAGE, [.5, .5, .36, 20]); time.sleep(1); g1 = p.evaluate("[__holo.CASQUE.tete.lacet, document.querySelector('.cq-hud').style.transform, document.querySelector('.cq-cap').textContent]"); p.evaluate(VISAGE, [.5, .5, .36, -20]); time.sleep(1); g2 = p.evaluate("[__holo.CASQUE.tete.lacet, document.querySelector('.cq-hud').style.transform]"); print("la tête tourne, les écrans aussi :", round(abs(g1[0])), round(abs(g2[0])), g1[0] * g2[0] < 0, g1[1] != g2[1], g1[2])
    print("=== 4) ce qui est écrit est vrai"); s = p.evaluate("[__holo.S.stats.cpu, __holo.S.stats.ram, [...document.querySelectorAll('.cq-liste b')].map(e => e.textContent)]"); print("processeur, mémoire, disque :", all(re.match(r"(?:\d+|—) ?%?$", x) for x in s[2]), len(s[2]))
    p.evaluate("() => { __holo.CASQUE.dire({ type: 'etat', etat: 'parle' }); __holo.CASQUE.dire({ type: 'message', role: 'jarvis', texte: 'Il fait **4 degrés** dehors.' }); }"); print("sa réponse, sans signes :", p.inner_text(".cq-etat").lower(), "|", p.inner_text(".cq-dit"))
    print("=== 5) la sortie"); print("« enlève le casque » :", dire("enlève le casque")); p.wait_for_function("document.querySelector('#casque').hidden"); print("refermé :", la(), "| le bouton aussi :", p.is_visible("#casque-sortir"), "| le visage n'est plus cherché :", p.evaluate("__holo.REGARD.pret"))
    p.click("#b-ar-casque"); p.wait_for_selector("#casque.la"); p.keyboard.press("Escape"); p.wait_for_function("document.querySelector('#casque').hidden"); print("le bouton l'allume, Échap le retire :", la()[0], "| l'hologramme est toujours là :", p.evaluate("__holo.S.ar"))
    p.evaluate("FAUSSE.sansModele = true"); dire("mets le casque"); p.wait_for_function("document.querySelector('#etat').textContent.includes('ne trouve pas')"); p.wait_for_selector("#casque.la.seul"); time.sleep(1.5); print("sans le modèle :", p.inner_text("#etat"), "| dans le casque :", p.inner_text(".cq-aide")); print("erreurs :", erreurs); nav.close()
sys.stdout.flush(); os._exit(0)
