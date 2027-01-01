import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# L'analyse d'un objet montré à la webcam : trouvé sur le PC, photographié une fois, recadré, envoyé à l'IA qui voit, et sa réponse écrite autour et dite.
import base64, io, json, os, shutil, sys, threading, time
os.environ["HOME"] = os.path.abspath("home_analyse"); shutil.rmtree(os.environ["HOME"], ignore_errors=True); os.makedirs(os.environ["HOME"])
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
    import happy_vision as V; dits, recus = [], []; j.parler = lambda t: dits.append(t); V.peut_voir = lambda: voit[0]; voit = [True]; suite = {"texte": "", "porte": threading.Event()}
    def ia(url, consigne, demande, jetons, description): recus.append(url); suite["porte"].wait(20); r = suite["texte"]; suite["porte"].clear(); return r if isinstance(r, str) else (_ for _ in ()).throw(r)
    V.regarder_image = ia; phase = lambda q: p.wait_for_function("q => __holo.ANALYSE.phase === q", arg=q); textes = lambda q: p.evaluate("q => [...document.querySelectorAll(q)].map(e => e.textContent)", q); OBJ = lambda *l: p.evaluate("l => { FAUSSE.objets = l.map(([nom, score, x, y, l, h]) => ({ nom, score, x, y, l, h })); }", list(l))
    p.evaluate("l => FAUSSE.charger(l)", [W.adresse(W.image())]); dire("ferme la tablette"); print("=== 1) trouver le bon objet"); print("choix :", p.evaluate("""async () => { const { choisir, parDefaut } = await import('/holo-analyse.js'), o = (nom, score, x, y, l, h) => ({ nom, score, x, y, l, h }), m = [Array.from({ length: 21 }, () => [.72, .6])];
      return [choisir([o('person', .9, .2, .1, .5, .8), o('cup', .5, .6, .5, .1, .2)]).nom, choisir([o('tv', .8, .3, .2, .3, .3), o('cup', .5, .68, .55, .1, .15)], m).nom, choisir([o('person', .9, .1, .1, .5, .5)]), parDefaut().l, parDefaut(m).x > .4]; }"""))
    print("=== 2) du début à la fin"); OBJ(["person", .9, .2, .1, .6, .9], ["cup", .7, .55, .4, .14, .26]); print("« analyse ça » :", dire("analyse ça")); phase("cherche"); print("il cherche :", textes(".an-etat")); phase("analyse"); print("il a pris la tasse, pas la personne :", p.evaluate("__holo.ANALYSE.cible.nom"), "|", textes(".an-etat")); time.sleep(.5)
    from PIL import Image; im = Image.open(io.BytesIO(base64.b64decode(recus[0].split(",")[1]))); print("une seule photo, recadrée sur elle :", len(recus), abs(im.width / (1280 * .14 * 1.32) - 1) < .05, abs(im.height / (720 * .26 * 1.32) - 1) < .05); print("rien n'est dit avant la réponse :", dits)
    b = p.evaluate("(() => { const a = __holo.ANALYSE.lampes()[0]; return [a.x / innerWidth, a.y / innerHeight]; })()"); print("le cadre est dessus, en miroir :", abs(b[0] - (1 - .62)) < .03, abs(b[1] - .53) < .04)
    suite["texte"] = "```json\n" + json.dumps({"nom": "Tasse en **céramique**", "phrase": "C'est une tasse en céramique, parfaite pour ton café.", "points": [{"titre": "Matière", "texte": "Céramique émaillée"}, {"titre": "Usage", "texte": "Boissons chaudes"}, {"titre": "", "texte": "vide"}, {"titre": "Lien", "texte": "voir https://x.fr <b>ici</b>"}]}) + "\n```"; suite["porte"].set(); phase("dit"); time.sleep(.9)
    print("écrit :", textes(".an-titre"), textes(".an-fiche")); print("dit :", dits); q = p.evaluate("(() => { const a = __holo.ANALYSE.lampes()[0]; return [...document.querySelectorAll('.an-fiche')].map(e => { const b = e.getBoundingClientRect(); return b.x >= 0 && b.right <= innerWidth && b.y >= 50 && b.bottom <= innerHeight && (b.right < a.x || b.x > a.x); }); })()"); print("les fiches sont dans l'écran, à côté de l'objet :", q)
    OBJ(["cup", .7, .3, .4, .14, .26]); time.sleep(1.2); print("l'objet bouge, tout le suit :", abs(p.evaluate("__holo.ANALYSE.lampes()[0].x / innerWidth") - (1 - .37)) < .03); print("« efface l'analyse » :", dire("efface l'analyse")); p.wait_for_function("document.querySelector('#analyse').hidden"); print("rangée, la recherche s'arrête :", p.evaluate("__holo.ANALYSE.phase"))
    print("=== 3) quand ça ne va pas"); etat = lambda: p.inner_text("#etat"); dits.clear(); OBJ(); p.click("#b-ar-analyse"); phase("analyse"); print("objet inconnu, le milieu de l'image est pris :", p.evaluate("[__holo.ANALYSE.cible.nom, __holo.ANALYSE.cible.l]")); suite["texte"] = '{"nom": ""}'; suite["porte"].set(); p.wait_for_function("document.querySelector('#analyse').hidden"); time.sleep(.2); print("rien de reconnu :", etat(), "|", dits)
    suite["texte"] = "désolé, je ne sais pas"; suite["porte"].set(); dire("analyse cet objet"); p.wait_for_function("document.querySelector('#analyse').hidden === false"); p.wait_for_function("document.querySelector('#analyse').hidden"); print("réponse illisible :", dits[-1] == dits[0])
    voit[0] = False; n = len(recus); dire("analyse ça"); p.wait_for_function("document.querySelector('#etat').textContent.includes('Mes IA')"); print("sans IA qui voit, aucune photo ne part :", etat(), len(recus) == n)
    print("image refusée :", H.analyser_objet("data:text/html,x"), "| du téléphone :", (setattr(j._local_lecteur, "distant", True), dire("analyse ça"), setattr(j._local_lecteur, "distant", False))[1]); print("pas un ordre :", dire("analyse mon pc"), dire("analyse le marché du vélo"))
    print("erreurs :", erreurs); nav.close()
sys.stdout.flush(); os._exit(0)
