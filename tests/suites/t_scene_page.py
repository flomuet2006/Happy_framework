import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# La scène dans la vraie page de l'hologramme : l'atelier s'allume, l'armure se matérialise, les gestes, la présentation.
import os, shutil, sys, time
os.environ["HOME"] = os.path.abspath("home_scene_page"); shutil.rmtree(os.environ["HOME"], ignore_errors=True); os.makedirs(os.environ["HOME"])
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE); sys.path.insert(0, os.path.join(RACINE, "tests", "outils"))
from playwright.sync_api import sync_playwright
from page_test import ouvrir
import happy as j
import happy_hologramme as H
import happy_serveur as SRV
_srv, url = SRV.lancer_serveur(); base = url.split("?")[0].rstrip("/")
H.definir_fenetre(lambda oui: None)
GESTES = open(os.path.join(RACINE, "tests", "outils", "mains.js"), encoding="utf-8").read() + """window.AT = ms => new Promise(r => setTimeout(r, ms));
window.JOUE = async (f, n) => { for (let i = 0; i <= n; i++) { __holo.lireMains(f(i / n)); await AT(35); } };
window.LACHE = async () => { __holo.lireMains([]); await AT(380); __holo.lireMains([]); };"""
with sync_playwright() as pw:
    nav = ouvrir(pw); erreurs = []
    p = nav.new_page(viewport={"width": 720, "height": 405}); p.set_default_timeout(30_000)
    p.on("pageerror", lambda e: erreurs.append(str(e).split("\n")[0]))
    print("=== 1) l'atelier s'allume dans le noir")
    H.demander_scene("allumage", False); p.goto(base + "/hologramme.html"); p.wait_for_function("window.__holo && __holo.SCENE.enCours")
    p.evaluate("() => { __holo.S.qualiteFixe = true; __holo.FX.actif = false; }")
    print("l'interface s'efface :", p.evaluate("document.body.classList.contains('scene')"), "| pas de réacteur en vue :", p.evaluate("!__holo.objet"))
    p.wait_for_function("!__holo.SCENE.enCours"); print("caméra arrivée :", p.evaluate("[__holo.ATC.d, __holo.ATC.az]"), "| HAPPY sait que la page est prête :", H.page_prete())
    print("=== 2) le projet et son armure")
    H._evt("holo_cmd", cmd="projet", nom="Mark 2", nouveau=True, modele="mark2", modele_nom="Iron Man Mark II", secret=None, dossier="HAPPY › Projets › Mark 2", mains=False)
    p.wait_for_function("__holo.objet && __holo.objet.userData.assetKey === 'mark2' && __holo.SCENE.enCours"); print("elle se matérialise :", p.evaluate("__holo.HOLO.montee.value < 1.4"))
    p.wait_for_function("!__holo.SCENE.enCours && !__holo.objet.userData.assemblageInitial"); H._evt("holo_cmd", cmd="projet_acces", secret=True)
    p.wait_for_function("document.querySelector('#projet .secret')"); print(p.evaluate("[...document.querySelectorAll('#projet .ligne')].map(l => l.children[0].textContent + ' : ' + l.children[1].textContent)"), p.inner_text("#projet-nom"))
    print("une seule passe par pièce :", p.evaluate("(() => { let n = 0; __holo.objet.traverse(m => { if (m.isMesh) n++; }); return n === __holo.objet.userData.piecesEclatees.length; })()"))
    print("=== 3) les gestes")
    p.evaluate("() => {" + GESTES + "}"); p.evaluate("() => { __holo.S.pause = true; }")
    print("deux pinces écartées agrandissent :", p.evaluate("""async () => { const u = __holo.objet.userData, e = u.echelle, c = u.cible;
      await JOUE(() => [MAIN('Left', .42, .5, 'pince'), MAIN('Right', .58, .5, 'pince')], 6); await JOUE(k => [MAIN('Left', .42 - .14 * k, .5, 'pince'), MAIN('Right', .58 + .14 * k, .5, 'pince')], 12);
      const r = [u.echelle > e * 1.4, u.cible === c, document.querySelector('#geste-nom').textContent]; await LACHE(); u.echelle = 1; return r; }"""))
    print("deux poings écartés séparent les pièces :", p.evaluate("""async () => { const u = __holo.objet.userData; await JOUE(() => [MAIN('Left', .42, .5, 'poing'), MAIN('Right', .58, .5, 'poing')], 6);
      await JOUE(k => [MAIN('Left', .42 - .14 * k, .5, 'poing'), MAIN('Right', .58 + .14 * k, .5, 'poing')], 12); const r = [u.cible > .6, u.echelle === 1, document.querySelector('#geste-nom').textContent]; await LACHE(); return r; }"""))
    p.evaluate("() => { __holo.S.pause = false; __holo.objet.userData.cible = 0; }"); p.wait_for_function("__holo.objet.userData.eclate < .02")
    print("un poing déplace le modèle, qui suit la main :", p.evaluate("""async () => { const u = __holo.objet.userData, y = __holo.objet.rotation.y; await JOUE(() => [MAIN('Right', .5, .5, 'poing')], 6);
      await JOUE(k => [MAIN('Right', .5 + .15 * k, .5, 'poing')], 12); await AT(500); const r = [u.decale.x > .1, Math.abs(__holo.objet.rotation.y - y) < .01, document.querySelector('#geste-nom').textContent]; await LACHE(); return r; }"""))
    H._evt("holo_cmd", cmd="recentrer"); p.wait_for_function("__holo.objet.userData.decale.length() < .02"); print("« remets-le au centre » le ramène")
    p.evaluate("() => { const o = __holo.objet; __holo.S.pause = false; o.userData.cible = 1; o.rotation.set(0, 0, 0); __holo.MANIP.vx = __holo.MANIP.vy = __holo.MANIP.resteX = __holo.MANIP.resteY = __holo.MANIP.resteZ = 0; }")
    p.wait_for_function("__holo.objet.userData.eclate > .98")
    print("un poing sur une pièce la prend et la déplace :", p.evaluate("""async () => { await JOUE(() => [MAIN('Right', .5, .4, 'poing')], 6); const m = __holo.saisie?.piece?.mesh; if (!m) return false;
      const r = __holo.objet.rotation.y; await JOUE(k => [MAIN('Right', .5 + .2 * k, .4, 'poing')], 12); await AT(600); const d = m.userData.deplacementManuel?.length() || 0; await LACHE(); return [d > .05, Math.abs(__holo.objet.rotation.y - r) < .01]; }"""))
    print("une pince fait tourner, même sur une pièce, et s'arrête où on la lâche :", p.evaluate("""async () => { const o = __holo.objet, r = o.rotation.y; await JOUE(() => [MAIN('Right', .4, .5, 'pince')], 5); await JOUE(k => [MAIN('Right', .4 + .15 * k, .5, 'pince')], 10); await AT(300);
      const t = Math.abs(o.rotation.y - r) > .3; await LACHE(); await AT(300); const a = o.rotation.y; await AT(500); return [t, Math.abs(o.rotation.y - a) < .01]; }"""))
    for phrase in ("referme les pièces", "écarte les pièces", "agrandis", "réduis"):
        print("«", phrase, "» :", H.traiter_reflexe(phrase, phrase), end=" ")
    p.wait_for_function("__holo.objet.userData.cible === 1"); print("| la page suit")
    print("=== 4) la présentation")
    import happy_musique
    os.makedirs(os.path.join(os.environ["HOME"], "Music"), exist_ok=True)
    with open(os.path.join(os.environ["HOME"], "Music", "Back in Black.mp3"), "wb") as f:
        f.write(b"x" * 20000)
    with p.expect_response("**/api/holo/musique") as musique:
        H._evt("holo_cmd", cmd="presentation", acte="debut", total=14, musique=(happy_musique.preparer(), happy_musique.lancer())[1])
    p.wait_for_function("__holo.PRESENTATION.enCours"); print("ta musique est servie à la page :", musique.value.status)
    p.wait_for_function("!!__holo.PRESENTATION.coeur"); print("le noyau de l'accueil est là :", p.evaluate("__holo.PRESENTATION.coeur.diagnostic().canal"))
    print("l'atelier se repose :", p.evaluate("__holo.S.pause"))
    import happy_scene as S
    vus = []
    for n, e in enumerate(S.etapes()):
        if e["cle"] == "mark2":
            continue
        H._evt("holo_cmd", cmd="presentation", acte="etape", n=n, duree=4, **e); p.wait_for_function("c => document.querySelector('#presentation').dataset.cle === c", arg=e["cle"])
        vus.append((e["cle"], p.evaluate("[!!document.querySelector('#pz-scene .vignette small'), document.querySelector('#pz-dit').textContent.length > 5]")))
    print("vignette « Exemple », sous-titre :", vus)
    print("le noyau reste entier, même tout près du bord :", p.evaluate("""async () => { const z = document.querySelector('#presentation'), n = document.querySelector('#pz-noyau'), c = __holo.PRESENTATION.cam, r = [];
      for (const [x, y] of [[50, 50], [80, 20], [15, 90]]) { z.dataset.cle = "video"; Object.assign(c, { x, y, s: 2.7, vx: 0, vy: 0, vs: 0 }); await new Promise(f => requestAnimationFrame(() => requestAnimationFrame(f)));
        const b = n.getBoundingClientRect(); r.push(b.width > 40 && b.left >= 0 && b.top >= 0 && b.right <= innerWidth && b.bottom <= innerHeight); } return r; }"""))
    p.evaluate("window.DITS = []; const f0 = window.fetch; window.fetch = (u, o) => { const m = /presentation_\\w+/.exec(o?.body || ''); if (m) DITS.push(m[0]); return f0(u, o); }")
    p.keyboard.press("Escape"); H._evt("holo_cmd", cmd="presentation", acte="prepare"); p.wait_for_function("DITS.includes('presentation_prete')", timeout=60000)
    print("préparée derrière le noir :", p.evaluate("[__holo.objet.userData.assetKey, __holo.S.pause, document.querySelector('#presentation').classList.contains('attend')]"))
    e = next(e for e in S.etapes() if e["cle"] == "mark2"); H._evt("holo_cmd", cmd="presentation", acte="debut", total=14, musique=""); H._evt("holo_cmd", cmd="presentation", acte="etape", n=12, duree=9, **e)
    p.wait_for_function("DITS.includes('presentation_vue')", timeout=60000); p.wait_for_timeout(1300)
    print("l'atelier est à l'écran :", p.evaluate("[getComputedStyle(document.querySelector('#presentation'), '::before').opacity, __holo.S.pause, __holo.objet.visible]"))
    import happy_film; p.add_style_tag(content=happy_film.LISIBLE)          # la version courte : le titre de la turbine est en haut, celui de la fin revient en bas, au milieu
    H._evt("holo_cmd", cmd="presentation", acte="etape", n=5, duree=4, **dict(e, **happy_film.VEDETTE)); H._evt("holo_cmd", cmd="presentation", acte="etape", n=6, duree=4, **next(e for e in S.etapes() if e["cle"] == "fin"))
    p.wait_for_function("document.querySelector('#presentation').dataset.cle === 'fin'")
    print("après la turbine, le titre de la fin est à sa place :", p.evaluate("(() => { const b = document.querySelector('#pz-scene').getBoundingClientRect(); return [b.top > innerHeight * .6, Math.abs((b.left + b.right) / 2 - innerWidth / 2) < 12]; })()"))
    p.keyboard.press("Escape"); print("Échap rend l'atelier :", p.evaluate("[document.querySelector('#presentation').hidden, __holo.S.pause]"))
    print("erreurs de la page :", erreurs)
sys.stdout.flush(); os._exit(0)
