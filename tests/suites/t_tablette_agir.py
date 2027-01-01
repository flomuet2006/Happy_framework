import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# La tablette commande : musique, maison et minuteurs, à l'index, à la souris et à la voix. Appareils simulés, vraie page, vrai serveur.
import os, shutil, sys, time
os.environ["HOME"] = os.path.abspath("home_tablette_agir"); shutil.rmtree(os.environ["HOME"], ignore_errors=True); os.makedirs(os.environ["HOME"])
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE); sys.path.insert(0, os.path.join(RACINE, "tests", "outils"))
from playwright.sync_api import sync_playwright
from page_test import ouvrir
import webcam_tablette as W
import happy as j
import happy_hologramme as H
import happy_serveur as SRV
j.creer_completion = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("hors ligne")); j.parler = lambda *a, **k: None
ORDRES, MEDIA = [], {"titre": "", "source": ""}
j.OUTILS_DISPONIBLES["controle_media"] = lambda action: ORDRES.append(action) or "Morceau suivant."
j.OUTILS_DISPONIBLES["regler_volume"] = lambda action, niveau=None: ORDRES.append(action) or "Volume à 40 %."
SRV.CTRL.media_en_cours = lambda: MEDIA
MAISON = [{"id": "light.salon", "type": "light", "nom": "Lampe du <b>salon</b>", "allume": False, "lu": True}, {"id": "cover.chambre", "type": "cover", "nom": "Volet chambre", "allume": True, "lu": True},
          {"id": "lock.porte", "type": "lock", "nom": "Porte d'entrée", "allume": False, "lu": True}, {"id": "sensor.t", "type": "sensor", "nom": "Température", "mesure": "20.5", "allume": False, "lu": True},
          {"id": "tele", "type": "tele", "nom": "Télé LG", "allume": True, "lu": True}, {"id": "switch.prise", "type": "switch", "nom": "Prise", "allume": False, "lu": True, "absent": True}, {"id": "scene.film", "type": "scene", "nom": "Soirée film", "allume": False, "lu": True}]
ap = j._domotique.happy_appareils
ap.vue = lambda: {"dispo": True, "ok": True, "appareils": [dict(a) for a in MAISON], "pieces": []}
def agir(ident, quoi, valeur=""):
    ORDRES.append((ident, quoi)); a = next(a for a in MAISON if a["id"] == ident); a["allume"] = quoi in ("allumer", "ouvrir") and a["type"] != "scene"; return {"ok": True, "message": f"Fait : {a['type']}."}
ap.agir = agir
dire = lambda t: H.traiter_reflexe(t, t)
fait = lambda: [ORDRES.pop(0) for _ in list(ORDRES)]

print("=== 1) rien d'autre n'est possible")
for quoi, v in (("maison", {"id": "lock.porte", "quoi": "déverrouiller"}), ("maison", {"id": "light.salon", "quoi": "couleur"}), ("maison", {"id": "inconnu", "quoi": "allumer"}), ("musique", "verrouiller"), ("minuteur", {"minutes": 9999}), ("autre", None), ("musique", ["lecture"])):
    print("  ", quoi, v, "->", H.regler("tablette_agir", {"quoi": quoi, "valeur": v}))
print("   ordres partis :", fait())
with sync_playwright() as pw:
    nav = ouvrir(pw); erreurs = []; p = nav.new_page(viewport={"width": 1280, "height": 720}); p.set_default_timeout(20_000); p.on("pageerror", lambda e: erreurs.append(str(e).split("\n")[0]))
    _srv, url = SRV.lancer_serveur(); base = url.split("?")[0].rstrip("/")
    p.add_init_script(W.PAGE); print(dire("montre ma musique sur la tablette"), H.etat()["ouverture"]["page"]); p.goto(base + "/hologramme.html"); p.wait_for_function("window.__holo && __holo.TABLETTE.ouverte")
    p.evaluate("() => { __holo.S.qualiteFixe = true; __holo.FX.actif = false; }"); p.evaluate("() => {" + open(os.path.join(RACINE, "tests", "outils", "mains.js"), encoding="utf-8").read() + "}")
    p.evaluate("""() => { const P = MAIN("Right", .5, .5, "poing"), O = MAIN("Right", .5, .5, "ouverte"); for (const i of [5, 6, 7, 8]) { P.points[i] = O.points[i]; P.monde[i] = O.monde[i]; }
      window.VISER = b => { const r = b.getBoundingClientRect(), dx = (1 - (r.x + r.width / 2) / innerWidth) - P.points[8][0], dy = (r.y + r.height / 2) / innerHeight - P.points[8][1]; FAUSSE.mains = [{ ...P, points: P.points.map(q => [q[0] + dx, q[1] + dy, 0]) }]; }; }""")
    p.evaluate("l => FAUSSE.charger(l)", [W.adresse(W.image(W.coins(.48, .54, .62), graine=i)) for i in range(2)]); p.wait_for_selector("#tablette.la")
    B = "[...document.querySelectorAll('#tablette button')].find(b => !b.hidden && b.textContent.startsWith(%r))"
    viser = lambda nom: p.evaluate(f"VISER({B % nom})"); lever = lambda: (p.evaluate("FAUSSE.mains = []"), time.sleep(.4)); corps = lambda: p.evaluate("[...document.querySelectorAll('.tb-corps *')].filter(e => !e.children.length).map(e => e.textContent).filter(Boolean)")
    menu = lambda: p.evaluate("[...document.querySelectorAll('#tablette nav button')].filter(b => !b.hidden).map(b => (b.classList.contains('on') ? '*' : '') + b.textContent)"); photo = lambda n: p.screenshot(path=f"{os.environ['PHOTOS']}/{n}.png") if os.environ.get("PHOTOS") else None
    print("=== 2) musique"); print("rangée du bas :", menu(), "| sans titre :", corps()[:2]); MEDIA.update(titre="Around the World", source="Spotify"); p.wait_for_function("/Around/.test(document.querySelector('.tb-corps').textContent)"); print("titre repéré :", corps()[:2]); photo("musique")
    viser("⏯"); time.sleep(2); print("index gardé deux secondes, un seul ordre :", fait(), "| réponse écrite :", p.inner_text("#tablette .tb-dit"), p.evaluate("getComputedStyle(document.querySelector('.tb-dit')).opacity > 0")); lever()
    viser("Volume +"); t0, n = time.time(), []                 # sur un PC chargé, l'image avance moins vite : on attend les trois ordres, sans accepter qu'ils s'emballent
    while time.time() - t0 < 2.2 or len(n) < 3 and time.time() - t0 < 15: time.sleep(.1); n += fait()
    print("volume : l'ordre se répète tant que l'index reste :", set(n), 3 <= len(n) <= 6); lever()
    viser("Retour"); time.sleep(2); print("« Retour » ne clignote pas entre les rangées :", menu()); lever(); viser("Plus"); p.wait_for_function("document.querySelector('#tablette [data-rang]').textContent === 'Retour'"); lever()
    print("=== 3) maison"); viser("Maison"); p.wait_for_function("document.querySelectorAll('.tb-app').length > 0"); lever(); print(p.evaluate("[...document.querySelectorAll('.tb-app')].map(b => [...b.children].map(e => e.textContent).join(' · ') + (b.disabled ? ' (inerte)' : ''))")); photo("maison")
    viser("Lampe"); time.sleep(.6); print("trop court, rien ne part :", fait()); lever(); viser("Lampe"); p.wait_for_function("document.querySelector('.tb-app.on b').textContent.startsWith('Lampe')"); time.sleep(3.5); print("l'index gardé l'allume, une fois :", fait()); lever()
    viser("Suite"); p.wait_for_function("/2 \\/ 2/.test(document.querySelector('.tb-app.suite').textContent)"); lever(); print("la suite :", p.evaluate("[...document.querySelectorAll('.tb-app b')].map(b => b.textContent)"))
    print("=== 4) minuteurs"); print(dire("mes minuteurs")); p.wait_for_function("__holo.TABLETTE.page === 'minuteurs'"); print(corps()); viser("+ 10"); p.wait_for_selector(".tb-ligne.or"); lever(); m = j.minuteurs_actifs(); print("lancé :", [round(x["duree_s"]) for x in m]); photo("minuteurs")
    p.evaluate(f"window.AVANT = {B % 'Arrêter'}"); a = p.inner_text(".tb-ligne.or b"); p.wait_for_function("a => document.querySelector('.tb-ligne.or b').textContent !== a", arg=a); print("le temps avance, le bouton reste le même :", p.evaluate(f"AVANT === {B % 'Arrêter'}"))
    viser("Arrêter"); p.wait_for_function("!document.querySelector('.tb-ligne.or')"); lever(); print("arrêté :", j.minuteurs_actifs())
    print("=== 5) la voix"); print("« mets la musique » reste un ordre d'écoute :", repr(dire("mets la musique")), "| « affiche la musique » :", dire("affiche la musique")); p.wait_for_function("__holo.TABLETTE.page === 'musique'"); print("« ma maison » :", dire("ma maison")); p.wait_for_function("__holo.TABLETTE.page === 'maison'")
    print("rien ne dépasse du panneau :", p.evaluate("""async () => { const T = __holo.TABLETTE, c = document.querySelector('.tb-corps'), r = []; for (const q of ['accueil', 'agenda', 'mails', 'systeme', 'musique', 'maison', 'minuteurs']) { T.montrer(q); await new Promise(ok => setTimeout(ok, 800)); if (c.scrollHeight > c.clientHeight + 1 || c.scrollWidth > c.clientWidth + 1) r.push(q); } return r; }"""))
    print("=== 6) le relief et les animations"); p.evaluate("__holo.TABLETTE.montrer('accueil')"); p.wait_for_selector("#tablette.entre"); p.wait_for_selector("#tablette:not(.entre)"); place = lambda: p.evaluate("['.tb-anneaux', '.tb-cadre'].map(q => { const m = new DOMMatrix(getComputedStyle(document.querySelector(q)).transform); return [m.e, m.f]; })")
    time.sleep(.8); droit = place(); poser = lambda **k: (p.evaluate("l => FAUSSE.charger(l)", [W.adresse(W.image(W.coins(.48, .54, .55, **k), graine=i)) for i in range(2)]), time.sleep(1.6)); poser(ry=-.5); g = place(); poser(ry=.5); d = place()
    print("penchée, le cadre avance et les anneaux reculent, chacun de son côté :", g[1][0] < droit[1][0] - 15 and d[1][0] > droit[1][0] + 15, g[0][0] > droit[0][0] + 15 and d[0][0] < droit[0][0] - 15); photo("relief")
    print("ce que dit le cadre :", p.evaluate("[...document.querySelectorAll('.tb-cadre b')].map(b => b.textContent.replace(/\\d+/g, '0').split(' · ').length)"), p.inner_text(".tb-cadre .page"), "| la trotteuse :", p.evaluate("Math.abs(+document.querySelector('.seconde').getAttribute('stroke-dasharray').split(' ')[0] - new Date().getSeconds()) % 59 < 3"))
    p.evaluate("l => FAUSSE.charger(l)", [W.adresse(W.image())]); p.wait_for_selector("#tablette:not(.la)", state="attached"); time.sleep(1.8); poser(); print("revenue après une absence, elle se déplie :", p.evaluate("getComputedStyle(document.querySelector('.tb-plaque')).opacity"))
    print("PC à la peine, les anneaux s'arrêtent :", p.evaluate("[false, true].map(oui => { __holo.TABLETTE.calmer(oui); return getComputedStyle(document.querySelector('.a1')).animationName; })"))
    print("erreurs :", erreurs); nav.close()
sys.stdout.flush(); os._exit(0)
