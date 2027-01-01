import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# La tablette hologramme : la feuille retrouvée dans une webcam simulée (angle, distance, pénombre, flou), l'écran posé dessus, l'index, la voix.
import os, shutil, sys, time
os.environ["HOME"] = os.path.abspath("home_tablette"); shutil.rmtree(os.environ["HOME"], ignore_errors=True); os.makedirs(os.environ["HOME"])
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE); sys.path.insert(0, os.path.join(RACINE, "tests", "outils"))
from playwright.sync_api import sync_playwright
from page_test import SANS_NOM, ouvrir
import webcam_tablette as W
import happy as j
import happy_courrier as C
import happy_hologramme as H
import happy_os
import happy_serveur as SRV
j.creer_completion = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("hors ligne"))
ouvertures, fichiers, lectures = [], [], []
H.definir_fenetre(lambda oui: ouvertures.append(oui)); happy_os.ouvrir = fichiers.append
dire = lambda t: H.traiter_reflexe(t, t)

print("=== 1) la voix")
print("hologramme fermé, « mes mails » ne le concerne pas :", dire("mes mails"), "| « montre la tablette » l'ouvre dessus :", dire("montre la tablette"), "|", ouvertures, H.etat()["ouverture"])
print("« mon agenda sur la tablette » :", dire("affiche mon agenda sur la tablette"), H.etat()["ouverture"]["page"], "| pas un ordre :", dire("j'ai cassé ma tablette hier"), dire("tablette de chocolat"))
print("la feuille à imprimer :", dire("imprime la feuille de la tablette"), "|", [os.path.basename(f) for f in fichiers], os.path.isfile(fichiers[0]))

CHERCHER = """async liste => {
  const { chercherMarques } = await import("./holo-marques.js"), { ecranVu } = await import("./holo-plan.js"), c = new OffscreenCanvas(640, 360), g = c.getContext("2d", { willReadFrequently: true }), r = [];
  for (const [nom, adresses, vrai] of liste) {
    let m = [], e = null; for (const a of adresses) { g.drawImage(await createImageBitmap(await (await fetch(a)).blob()), 0, 0, 640, 360); const x = chercherMarques(g.getImageData(0, 0, 640, 360)); if (x.length > m.length || (x.length === 2)) m = x; }
    e = m.length && ecranVu(m); r.push([nom, m.map(x => x.n), e && vrai ? Math.max(...e.map((p, i) => Math.hypot(p[0] * 1280 - vrai[i][0], p[1] * 1280 - vrai[i][1]))) : null]);
  }
  return r; }"""
AJUSTE = """() => { const t = __holo.TABLETTE.coins, b = document.querySelector('#tablette'), m = new DOMMatrix(getComputedStyle(b).transform);
  return { coins: t, poses: [[0, 0], [1000, 0], [1000, 620], [0, 620]].map(([x, y]) => { const p = m.transformPoint(new DOMPoint(x, y)); return [p.x / p.w, p.y / p.w]; }) }; }"""
INDEX = """() => { const P = MAIN("Right", .5, .5, "poing"), O = MAIN("Right", .5, .5, "ouverte"); for (const i of [5, 6, 7, 8]) { P.points[i] = O.points[i]; P.monde[i] = O.monde[i]; }
  window.POINTER = (x, y, m = P) => { const dx = (1 - x / innerWidth) - m.points[8][0], dy = y / innerHeight - m.points[8][1]; return { ...m, points: m.points.map(p => [p[0] + dx, p[1] + dy, 0]) }; }; window.TENIR = MAIN("Right", .5, .5, "pince"); }"""
miroir = lambda c: [[1280 - x, y] for x, y in (c[1], c[0], c[3], c[2])]
ecart = lambda a, b: max(abs(u - v) for p, q in zip(a, b) for u, v in zip(p, q))
with sync_playwright() as pw:
    nav = ouvrir(pw); erreurs = []
    p = nav.new_page(viewport={"width": 1280, "height": 720}); p.set_default_timeout(30_000); p.on("pageerror", lambda e: erreurs.append(str(e).split("\n")[0]))
    _srv, url = SRV.lancer_serveur(); base = url.split("?")[0].rstrip("/")
    p.add_init_script(W.PAGE); dire("montre la tablette"); p.goto(base + "/hologramme.html"); p.wait_for_function("window.__holo && __holo.TABLETTE.ouverte")
    p.evaluate("() => { __holo.S.qualiteFixe = true; __holo.FX.actif = false; }")
    print("=== 2) la feuille, retrouvée")
    cas = [("de face", {}, {}), ("à 1,50 m environ", {"taille": .2}, {}), ("tournée de 45°", {"ry": .78}, {}), ("penchée de 40°", {"rx": .7}, {}), ("de travers", {"rz": .5}, {}), ("à l'envers", {"rz": 3.14}, {}),
           ("dans la pénombre", {}, {"lumiere": .28, "bruit": 4}), ("bougée", {}, {"flou": 4}), ("un marqueur caché", {}, {"cache": (690, 260, 860, 470)})]
    liste = []
    for nom, pose, vue in cas:
        c = W.coins(**pose); liste.append([nom, [W.adresse(W.image(c, graine=i, **vue)) for i in range(2)], W.ecran(c)])
    liste.append(["pas de feuille", [W.adresse(W.image(None))] * 2, None])
    for nom, vus, e in p.evaluate(CHERCHER, liste):
        limite = 8 if len(vus) == 1 else 3
        print(f"{nom} : marqueurs {vus}", "" if e is None else f"| moins de {limite} pixels d'écart sur 1280 : {e < limite}", *([round(e or 0, 2)] if os.environ.get("DETAIL") else []))
    print("=== 3) l'écran posé dessus")
    print("ouverte par la voix, sans feuille :", p.evaluate("[document.querySelector('#b-ar-tab').classList.contains('on'), getComputedStyle(document.querySelector('#tablette .tb-verre')).opacity]"))
    p.wait_for_selector("#tablette-aide.la"); p.click("#tablette-aide button"); time.sleep(.3); print("elle dit quoi faire, et ouvre la feuille :", p.inner_text("#tablette-aide b"), "|", len(fichiers))
    montrer = lambda c, n=2, **v: p.evaluate("l => FAUSSE.charger(l)", [W.adresse(W.image(c, graine=i, **v)) for i in range(n)])
    c = W.coins(.48, .54, .5, rx=.2, ry=-.35, rz=.06); montrer(c); p.wait_for_selector("#tablette.la"); time.sleep(1)
    a = p.evaluate(AJUSTE); print("posée au bon endroit, à l'endroit dans le miroir :", ecart(a["coins"], miroir(W.ecran(c))) < 2, "| la page suit ce calcul :", ecart(a["coins"], a["poses"]) < .5, "| l'aide s'en va :", p.evaluate("!document.querySelector('#tablette-aide').classList.contains('la')"))
    print("accueil :", p.evaluate("[...document.querySelectorAll('#tablette nav button')].map(b => b.textContent)"), "|", p.evaluate("[...document.querySelectorAll('#tablette .tb-jauge span')].map(b => b.textContent)"), "| l'heure :", p.evaluate("/^\\d\\d:\\d\\d$/.test(document.querySelector('.tb-heure b').textContent)"))
    print("la 3D se repose :", p.evaluate("__holo.objets.visible"), *([p.evaluate("[__holo.S.page.stats.fps, __holo.S.page.stats.marques_ms]")] if os.environ.get("DETAIL") else []))
    posees = [W.coins(.4 + .2 * i / 11, .54, .5, ry=-.3 + .05 * i) for i in range(12)]; p.evaluate("l => { FAUSSE.ips = 30; return FAUSSE.charger(l); }", [W.adresse(W.image(x, graine=i)) for i, x in enumerate(posees)])
    print("elle suit la feuille qui bouge, sur la même image que la webcam :", p.evaluate("""async vrais => { let pire = 0, vues = 0; const debut = performance.now(), T = __holo.TABLETTE, f = T.image;
      T.image = (m, t, l, h) => { f(m, t, l, h); if (m.length < 2 || !T.coins) return; const u = Math.min(...vrais.map(v => Math.max(...v.map((p, i) => Math.hypot(p[0] - T.coins[i][0], p[1] - T.coins[i][1])))));
        if (++vues > 4) pire = Math.max(pire, u); }; while (vues < 20 && performance.now() - debut < 20000) await new Promise(r => setTimeout(r, 100)); T.image = f; return vues >= 20 && pire < 30; }""", [miroir(W.ecran(x)) for x in posees]))
    montrer(c); time.sleep(.5); montrer(c, cache=(700, 250, 900, 520)); time.sleep(.7); a = p.evaluate("__holo.TABLETTE.coins"); print("un marqueur caché par la main, elle reste en place :", bool(a) and ecart(a, miroir(W.ecran(c))) < 25)
    montrer(c)
    print("=== 4) l'index et la voix")
    p.evaluate("() => {" + open(os.path.join(RACINE, "tests", "outils", "mains.js"), encoding="utf-8").read() + "}"); p.evaluate(INDEX)
    viser = "(q, tenir) => { const r = document.querySelector(`#tablette nav [data-page=${q}]`).getBoundingClientRect(); FAUSSE.mains = [POINTER(r.x + r.width / 2, r.y + r.height / 2, tenir ? TENIR : undefined)]; }"
    page = lambda: p.evaluate("__holo.TABLETTE.page")
    p.evaluate("(" + viser + ")('systeme', true)"); time.sleep(1.2); print("la main qui tient la feuille ne clique pas :", page())
    p.evaluate("(" + viser + ")('systeme')"); p.wait_for_function("__holo.TABLETTE.page === 'systeme'"); print("l'index gardé sur un bouton change de page :", page())
    p.evaluate("FAUSSE.mains = []"); time.sleep(3.2)
    j.CONFIG["mail_adresse"] = ""
    print("« mes mails », sans boîte reliée :", dire("mes mails")); p.wait_for_function("/reliée/.test(document.querySelector('.tb-corps').textContent)"); print("  ", p.inner_text(".tb-corps"))
    j.CONFIG["mail_adresse"] = "moi@exemple.fr"; C.recents = lambda n=5, depuis=None: lectures.append(n) or {"nombre": 1, "plus": False, "mails": [{"id": "1", "de": "Paul Martin", "adresse": "paul@exemple.fr", "sujet": "Le devoir de <b>maths</b>", "t": 0, "auto": False}]}
    p.evaluate("async () => { const t = Date.now; Date.now = () => t() + 130000; await new Promise(r => setTimeout(r, 1500)); Date.now = t; }"); print("mails non lus, montrés tels quels :", p.evaluate("[...document.querySelectorAll('.tb-corps .tb-ligne')].map(e => e.innerText.split('\\n'))"), "| lus une seule fois :", len(lectures))
    print("« suivante » :", dire("page suivante"), end=" "); p.wait_for_function("__holo.TABLETTE.page === 'systeme'"); print(page(), "| « précédente » :", dire("précédente"), end=" "); p.wait_for_function("__holo.TABLETTE.page === 'mails'"); print(page())
    dire("affiche la turbine"); p.wait_for_function("__holo.TABLETTE.page === 'modele' && __holo.S.objetNom === 'turbine'"); time.sleep(1)
    print("« affiche la turbine » : elle sort de la vitre :", p.evaluate("""() => { const q = __holo.objets.position.clone().project(__holo.camera), x = (q.x + 1) / 2 * innerWidth, y = (1 - q.y) / 2 * innerHeight, c = __holo.TABLETTE.coins;
      return [__holo.objets.visible, x > c[0][0] && x < c[1][0] && y > c[0][1] && y < c[3][1]]; }"""))
    j.evenement_interface("etat", etat="parle", traitement=False); j.evenement_interface("message", role="jarvis", texte="Il est midi."); p.wait_for_function("document.querySelector('.tb-dit').textContent === 'Il est midi.'"); print("ce que dit HAPPY s'écrit sur la tablette")
    montrer(None); p.wait_for_function("!document.querySelector('#tablette').classList.contains('la')"); print("feuille rangée, l'écran disparaît :", p.evaluate("__holo.TABLETTE.coins"), "| sans nom :", [x for x in p.evaluate(SANS_NOM) if "tab" in x])
    print("« ferme la tablette » :", dire("ferme la tablette")); p.wait_for_function("!__holo.TABLETTE.ouverte"); time.sleep(.5); print("retour en Réalité, le modèle revient :", p.evaluate("[document.body.classList.contains('ar'), __holo.objets.visible, document.querySelector('#tablette').hidden]"))
    p.click("#b-ar-tab"); p.evaluate("__holo.poserAR(true)"); print("« sur ma main » la range aussi :", p.evaluate("__holo.TABLETTE.ouverte"))
    p.evaluate("() => { const S = __holo.S; S.page?.arreter(); S.page = null; S.pageRefus = 'trop lent dans la page : 5 img/s'; __holo.basculerTablette(true); }"); montrer(c); p.wait_for_selector("#tablette.la")
    p.evaluate("() => { const s = __holo.S.page; s.debut = -1e6; Object.defineProperty(s.stats, 'fps', { get: () => 5, set() { } }); }"); time.sleep(4); print("PC lent : la tablette reste, elle ne rend pas la webcam :", p.evaluate("!!__holo.S.page && !!__holo.TABLETTE.coins"))
    print("=== 5) pièce sombre, webcam lente : le panneau ne clignote pas")
    p.evaluate("() => { __holo.basculerTablette(false); __holo.basculerTablette(true); }"); nette, trouble = W.image(c, graine=1), [W.image(c, graine=k, flou=16, lumiere=1.5) for k in (2, 3)]
    p.evaluate("l => { FAUSSE.ips = 8; return FAUSSE.charger(l); }", [W.adresse(x) for x in (nette, trouble[0], trouble[1], trouble[0], trouble[1], trouble[0], trouble[1], trouble[0])]); p.wait_for_selector("#tablette.la"); time.sleep(.6)
    print("une seule image lisible sur huit :", p.evaluate("""async () => { let parti = 0, saut = 0, avant = null; const T = __holo.TABLETTE, fin = performance.now() + 4000;
      while (performance.now() < fin) { await new Promise(r => setTimeout(r, 40)); const c = T.coins; if (!c) { parti++; avant = null; continue; } if (avant) saut = Math.max(saut, ...c.map((q, i) => Math.hypot(q[0] - avant[i][0], q[1] - avant[i][1]))); avant = c; }
      return parti ? "disparu " + parti + " fois" : saut < 12 ? "toujours là, immobile" : "saute de " + Math.round(saut) + " pixels"; }"""))
    p.evaluate("() => { __holo.S.page.debut = -1e6; __holo.basculerTablette(false); }"); time.sleep(3.5); print("tablette fermée, la webcam n'est pas rendue aussitôt :", p.evaluate("!!__holo.S.page"))
    p.evaluate("() => { __holo.S.page.debut = -1e6; Object.defineProperty(__holo.S.page.stats, 'webcam', { get: () => 30, set() { } }); }"); p.wait_for_function("!__holo.S.page", timeout=8000); print("relais par le PC : la dernière image reste, pas de fond noir :", p.evaluate("(() => { const f = document.querySelector('#fond-ar-page'); return !f.hidden && f.getContext('2d').getImageData(f.width >> 1, f.height >> 1, 1, 1).data[3] === 255; })()"))
    print("erreurs de la page :", erreurs); nav.close()
sys.stdout.flush(); os._exit(0)
