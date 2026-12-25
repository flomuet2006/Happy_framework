import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# Le module Hologramme dans la vraie page (collection, recherche, création) et le présentoir dans l'hologramme (souris, clavier, mains, voix).
import os, shutil, sys, time
os.environ["HOME"] = os.path.abspath("home_holo_page"); shutil.rmtree(os.environ["HOME"], ignore_errors=True); os.makedirs(os.environ["HOME"])
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE); sys.path.insert(0, os.path.join(RACINE, "tests", "outils"))
from playwright.sync_api import sync_playwright
from page_test import SANS_NOM, ouvrir, page_prete
import happy as j
import happy_applis as A
import happy_forge as F
import happy_hologramme as H
import happy_modeles3d as M
import happy_serveur as SRV
import json
j.creer_completion = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("hors ligne"))
A._repondre = lambda m, n, patient=False: (json.dumps(F.EXEMPLE), "essai")
M._telecharger = lambda url, maxi, delai=60, suivi=None: F.en_glb(F.fabriquer(F.EXEMPLE)) if url.endswith(".glb") else (_ for _ in ()).throw(OSError("hors ligne"))
_srv, url = SRV.lancer_serveur(); base = url.split("?")[0].rstrip("/")
H.definir_fenetre(lambda oui: None)
with sync_playwright() as pw:
    nav = ouvrir(pw); erreurs = []
    print("=== 1) le module")
    p = page_prete(nav, url, 1280, 760, erreurs); p.set_default_timeout(30_000)
    print("dans le menu :", p.evaluate("document.querySelector('.nav button[data-page=hologramme]').textContent"), "| plus dans Réglages :", p.evaluate("!document.querySelector('#p-reglages #ho-ouvrir, #p-reglages #ho-cameras')"))
    p.evaluate("HAPPY.coque.allerA('travail'); HAPPY.aller('hologramme')"); p.wait_for_selector('[data-modele="mark2"]')
    print("modèles livrés :", p.evaluate("[...document.querySelectorAll('#hg-grille [data-modele]')].map(b => b.textContent)"), "|", p.inner_text("#hg-nom"))
    p.fill("#hg-champ", "une lampe de bureau"); p.click("#hg-creer"); p.wait_for_selector('[data-modele="Lampe de bureau.glb"].on')
    print("créé, choisi, affiché :", p.inner_text("#hg-nom"), "|", p.inner_text("#hg-detail"), "|", p.evaluate("[...document.querySelectorAll('#hg-plus button')].map(b => b.textContent)"))
    p.wait_for_selector('[data-modele="Lampe de bureau.glb"] img'); print("sa vignette est dessinée et gardée")
    p.fill("#hg-champ", "casque de chevalier"); p.press("#hg-champ", "Enter"); p.wait_for_selector("[data-installer]")
    print("recherche :", p.evaluate("document.querySelectorAll('[data-installer]').length") > 10, "|", p.inner_text(".hg-carte.photo b"), "|", p.inner_text(".hg-carte.photo small"))
    p.click("[data-installer]"); p.wait_for_selector('[data-modele="Knight Helmet.glb"].on'); print("installé en un clic :", p.inner_text("#hg-detail"))
    p.click('[data-a="supprimer"]'); p.click(".modale .danger"); p.wait_for_selector('[data-modele="Knight Helmet.glb"]', state="detached"); print("supprimé après confirmation")
    print("rien ne dépasse :", p.evaluate("document.documentElement.scrollWidth <= innerWidth"), "| sans nom :", [x for x in p.evaluate(SANS_NOM) if x.startswith("hg") or x.startswith("ho")])
    p.evaluate("HAPPY.aller('agenda')"); time.sleep(.5); n = p.evaluate("__dessins['hg-toile'] || 0"); time.sleep(1); print("page quittée, plus rien n'est dessiné :", p.evaluate("__dessins['hg-toile'] || 0") == n)
    p.close()
    print("=== 2) le présentoir")
    p = nav.new_page(viewport={"width": 720, "height": 405}); p.set_default_timeout(30_000); p.on("pageerror", lambda e: erreurs.append(str(e).split("\n")[0]))
    M.traiter_reflexe("montre ma collection", "montre ma collection"); p.goto(base + "/hologramme.html"); p.wait_for_function("window.__holo && __holo.PRESENTOIR.ouvert")
    p.evaluate("() => { __holo.S.qualiteFixe = true; __holo.FX.actif = false; window.PT = __holo.PRESENTOIR; }")
    arret = lambda nom: p.wait_for_function("n => PT.etat.charge === n && PT.etat.arrive >= 1", arg=nom)
    arret("mark2"); print("la voix l'ouvre, l'armure est là :", p.inner_text("#pt-nom"), "|", p.inner_text("#pt-rayons .on"), "|", p.inner_text("#pt-compte"))
    p.keyboard.press("End"); arret("Lampe de bureau.glb"); print("clavier :", p.inner_text("#pt-nom"), "|", p.inner_text("#pt-detail"))
    print("posé sur le socle, à la bonne taille :", p.evaluate("""async () => { const T = await import('./vendor/three.module.min.js'); __holo.S.pause = true; __holo.objet.parent.updateMatrixWorld(true);
      const b = new T.Box3().setFromObject(__holo.objet), r = [Math.abs(b.min.y) < .06, b.max.y - b.min.y < 1.3]; __holo.S.pause = false; return r; }"""))
    p.mouse.move(300, 200); p.mouse.down(); p.mouse.move(420, 200, steps=6); p.mouse.move(490, 200, steps=6); time.sleep(.3); p.mouse.up(); p.wait_for_function("PT.etat.cible < PT.etat.liste.length - 1"); print("la souris fait glisser la rangée")
    H.regler("vivant", {}); print("« suivant » :", M.traiter_reflexe("suivant", "suivant")); p.wait_for_function("PT.etat.cible === PT.etat.liste.length - 1")
    p.evaluate("() => {" + open(os.path.join(RACINE, "tests", "outils", "mains.js"), encoding="utf-8").read() + """window.AT = ms => new Promise(r => setTimeout(r, ms));
      window.JOUE = async (f, n) => { for (let i = 0; i <= n; i++) { __holo.lireMains(f(i / n)); await AT(35); } }; }""")
    print("la main pincée la fait glisser aussi :", p.evaluate("""async () => { const n = PT.etat.cible; await JOUE(() => [MAIN('Right', .35, .5, 'pince')], 6); await JOUE(k => [MAIN('Right', .35 + .3 * k, .5, 'pince')], 14);
      const dit = document.querySelector('#geste-nom').textContent; __holo.lireMains([MAIN('Right', .65, .5, 'ouverte')]); await AT(60); __holo.lireMains([MAIN('Right', .65, .5, 'ouverte')]); await AT(400); __holo.lireMains([]); return [PT.etat.cible < n, dit]; }"""))
    p.evaluate("PT.aller(PT.etat.liste.length - 1)"); arret("Lampe de bureau.glb"); g = p.evaluate("__holo.objet.uuid"); p.keyboard.press("Enter"); p.wait_for_function("!PT.ouvert")
    print("Entrée l'ouvre dans l'atelier, sans le recharger :", p.evaluate("__holo.objet.uuid") == g, "| on peut le démonter :", p.evaluate("__holo.objet.userData.eclatable"))
    p.keyboard.press("p"); p.wait_for_function("PT.ouvert"); p.keyboard.press("Escape"); p.wait_for_function("!PT.ouvert"); print("P ouvre, Échap revient à l'atelier")
    print("un sujet :", M.traiter_reflexe("", "Sors-moi tout ce que tu as sur Iron Man")); p.wait_for_function("PT.ouvert && PT.etat.liste.length === 11")
    print("  les tiens puis ceux d'Internet :", p.evaluate("PT.etat.liste.slice(0, 3).map(m => m.nom)"), "|", p.evaluate("PT.etat.liste.slice(3).every(m => m.type === 'internet')"), "|", p.evaluate("[...document.querySelectorAll('#pt-rayons button')].map(b => b.textContent)"))
    p.click("#pt-rayons button:last-child"); p.wait_for_function("PT.etat.liste.length > 11 && !PT.etat.sujet"); print("  retour à toute la collection"); p.keyboard.press("Escape"); p.wait_for_function("!PT.ouvert"); p.evaluate("__holo.montrerObjet('Lampe de bureau.glb')"); p.wait_for_function("__holo.S.objetNom === 'Lampe de bureau.glb'")
    time.sleep(.3); print("HAPPY sait ce qui est affiché :", H.objet_affiche(), H.presentoir_ouvert())
    H._evt("holo_cmd", cmd="objet", nom="turbine"); p.wait_for_function("__holo.S.objetNom === 'turbine'"); print("les modèles livrés sont pleins, coques transparentes :", p.evaluate("(() => { const r = []; __holo.objet.traverse(m => m.isMesh && m.material.uniforms && r.push(m.material.uniforms.opacite.value)); return [r.length > 5, r.includes(1), r.some(x => x < .5)]; })()"))
    print("erreurs de page :", erreurs); nav.close()
os._exit(0)
