import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# La conversation sur la tablette : ta question, la réponse de HAPPY écran par écran avec son image, sur le PC puis dans le « Scanner » du téléphone.
import json, os, shutil, socket, sys, threading, time
os.environ["HOME"] = os.path.abspath("home_tablette_parler"); shutil.rmtree(os.environ["HOME"], ignore_errors=True); os.makedirs(os.environ["HOME"])
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE", "JARVIS_SANS_BILAN"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE); sys.path.insert(0, os.path.join(RACINE, "tests", "outils"))
from PIL import Image, ImageDraw
from playwright.sync_api import sync_playwright
import requests
from page_test import ouvrir
import webcam_tablette as W
import happy as j
import happy_hologramme as H
import happy_images as I
import happy_mobile as M
import happy_serveur as SRV
j.notifier = lambda *a, **k: None; j.creer_completion = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("hors ligne")); H.definir_fenetre(lambda oui: None)
dire = lambda t: H.traiter_reflexe(t, t); E = j.evenement_interface; erreurs = []
im = Image.new("RGB", (512, 512), "#133"); ImageDraw.Draw(im).polygon([(256, 40), (380, 480), (132, 480)], fill="#fa3"); os.makedirs(I.dossier(), exist_ok=True); im.save(os.path.join(I.dossier(), "tour-eiffel-20261231-120000.png"))
IMAGE = "![tour](/api/images/tour-eiffel-20261231-120000.png)\n\n"
LONG = ("La tour Eiffel mesure **330 mètres** avec ses antennes. Elle a été construite par l'entreprise de [Gustave Eiffel](https://exemple.fr) pour l'Exposition universelle de 1889, en un peu plus de deux ans.\n\n## L'essentiel\n\n- **Poids** : 10 100 tonnes\n- **Marches** : 1 665 jusqu'au sommet\n\n"
        "Elle devait être démontée au bout de vingt ans. Elle a été sauvée par la radio : son sommet était parfait pour les antennes. Aujourd'hui, elle est repeinte tous les sept ans, à la main, avec soixante tonnes de peinture.")
photo = lambda p, n: p.screenshot(path=f"{os.environ['PHOTOS']}/{n}.png") if os.environ.get("PHOTOS") else None

with sync_playwright() as pw:
    nav = ouvrir(pw); p = nav.new_page(viewport={"width": 1280, "height": 720}); p.set_default_timeout(20_000); p.on("pageerror", lambda e: erreurs.append(str(e).split("\n")[0]))
    _srv, url = SRV.lancer_serveur(); base = url.split("?")[0].rstrip("/"); p.add_init_script(W.PAGE + "\n;(() => { const vrai = Date.now; window.AVANCE = 0; Date.now = () => vrai() + window.AVANCE; })()")
    dire("montre la tablette"); p.goto(base + "/hologramme.html"); p.wait_for_function("window.__holo && __holo.TABLETTE.ouverte"); p.evaluate("() => { __holo.S.qualiteFixe = true; __holo.FX.actif = false; }")
    p.evaluate("l => FAUSSE.charger(l)", [W.adresse(W.image(W.coins(.48, .54, .62), graine=i)) for i in range(2)]); p.wait_for_selector("#tablette.la")
    page = lambda: p.evaluate("__holo.TABLETTE.page"); sur = lambda q: p.wait_for_function("q => __holo.TABLETTE.page === q", arg=q); corps = lambda: p.inner_text(".tb-reponse p"); rang = lambda: p.evaluate("document.querySelector('.tb-rang')?.textContent || ''")
    def avancer(s): p.evaluate("s => { AVANCE += s * 1000; }", s); time.sleep(1.4)
    depasse = lambda: p.evaluate("(() => { const a = document.querySelector('.tb-reponse p'), b = document.querySelector('.tb-reponse'), c = document.querySelector('.tb-corps'); return a.scrollHeight > b.clientHeight + 1 || c.scrollHeight > c.clientHeight + 1 || c.scrollWidth > c.clientWidth + 1; })()")
    def toi(t): E("etat", etat="reflechit", traitement=True); E("message", role="toi", texte=t); time.sleep(.3)
    def lui(t): E("message", role="jarvis", texte=t); E("etat", etat="parle", traitement=False); time.sleep(.6)
    print("=== 1) la page"); print("« la conversation » :", dire("la conversation")); sur("parler"); print(p.inner_text(".tb-corps").split("\n")); photo(p, "parler_vide")
    ECOUTE = []; SRV.CTRL.ecouter = lambda: ECOUTE.append(1) or True; p.evaluate("document.querySelector('.tb-corps .grand').click()"); time.sleep(.5); print("« Parler » ouvre le micro du PC :", ECOUTE)
    E("etat", etat="ecoute", traitement=False); p.wait_for_function("document.querySelector('.tb-corps .grand').disabled"); print("pendant qu'il écoute :", p.inner_text(".tb-corps .grand")); E("etat", etat="veille", traitement=False)
    print("=== 2) la réponse prend la place, puis la rend"); dire("mon agenda"); sur("agenda"); toi("Quelle heure est-il ?"); lui("Il est midi."); print("réponse courte, l'agenda reste :", page(), "|", p.inner_text(".tb-dit"))
    toi("Parle-moi de la tour <b>Eiffel</b>"); print("tant qu'il réfléchit :", page()); lui(LONG); sur("parler"); print(p.inner_text(".tb-question"), "|", rang()); print(corps()); print("dépasse :", depasse()); photo(p, "parler_long")
    avancer(25); print("lue, la suite arrive seule :", rang()); print(corps()); print("dépasse :", depasse()); avancer(40); print("il parle encore, elle reste :", page()); E("etat", etat="veille", traitement=False); avancer(1); print("tout est lu, l'agenda revient :", page())
    print("=== 3) ce qui ne doit pas la déranger"); E("message", role="jarvis", texte="⏰ Minuteur terminé : les pâtes sont prêtes, viens vite les sortir de l'eau avant qu'elles collent."); time.sleep(.5); avancer(100); print("une alerte n'est pas une réponse :", page())
    toi("mes mails"); dire("mes mails"); sur("mails"); lui("Voilà tes mails. Il y en a beaucoup ce soir, dont deux qui attendent une réponse de ta part depuis hier matin."); print("une page demandée garde la place :", page())
    print("=== 4) une image"); dire("mon agenda"); sur("agenda"); toi("Dessine la tour Eiffel"); lui(IMAGE + "Voilà. " + LONG); sur("parler"); p.wait_for_function("document.querySelector('.tb-reponse img')?.naturalWidth === 512"); time.sleep(.5); print("à côté du texte :", rang(), "| dépasse :", depasse()); photo(p, "parler_image")
    n = int(rang().split("/")[1]); trop = []
    for _ in range(n - 1): p.evaluate("[...document.querySelectorAll('.tb-corps button')].at(-1).click()"); time.sleep(.15); trop.append(depasse())
    print("tourné à la main jusqu'au bout :", rang(), trop); p.evaluate("[...document.querySelectorAll('.tb-corps button')].at(-2).click()"); time.sleep(.2); r = rang(); avancer(60); print("revenu en arrière, il y reste :", rang() == r, page())
    toi("Une image d'ailleurs"); lui("![x](https://exemple.fr/x.png) ![y](/api/images/../config.json) Je ne montre que les images faites ici, jamais celles d'un site."); print("image d'un site : jamais chargée :", p.locator(".tb-reponse img").count(), "|", corps())
    print("=== 5) le découpage"); print(p.evaluate("""async () => { const { couperEnEcrans: c, lireReponse: l } = await import('/holo-tablette.js'), mots = 'mot '.repeat(400).trim(), jp = 'これは長い日本語の文章です。'.repeat(40), r = [];
      r.push(['vide', c('', 54)], ['court', c('Oui.', 54)]); for (const [n, t] of [['mots', mots], ['japonais', jp], ['un seul mot', 'a'.repeat(2000)]]) { const e = c(t, 54); r.push([n, e.length, e.join('').replace(/\\s/g, '') === t.replace(/\\s/g, '')]); }
      r.push(l('| a | b |\\n|---|---|\\n| 1 | 2 |\\n```js\\nx = 1\\n```\\n> cité')[0]); return r; }"""))
    toi("En japonais"); lui("これは長い日本語の文章です。" * 40); print("japonais, dépasse :", depasse()); toi("Un mot sans fin"); lui("anticonstitutionnellement" * 40); print("un mot sans fin, dépasse :", depasse())
    p.close()

    print("=== 6) dans le téléphone")
    class Ctrl:
        def __init__(self): self._verrou = threading.Lock(); self.traitement_en_cours = False; self.etat = "veille"; self.notifs = []
        def stats(self): return {"ia": True, "modele": "x", "cpu": 41, "ram": 52, "disque": 63, "batterie": "80 %", "minuteurs": []}
        def agenda_donnees(self): return {"agenda": [], "taches": [], "cours": []}
        def routines(self): return []
        def definir_etat(self, e): self.etat = e
        publier = _sortie = _toast = _terminer_traitement = lambda self, *a, **k: None
    sk = socket.socket(); sk.bind(("127.0.0.1", 0)); port = sk.getsockname()[1]; sk.close(); j.CONFIG["telephone_port"] = port; T = M.Telephone(Ctrl()); T.demarrer(); B = f"http://127.0.0.1:{port}"
    jeton = requests.post(B + "/api/appairer", json={"code": T.nouveau_code()["brut"], "nom": "iPhone"}).json()["jeton"]
    ctx = nav.new_context(viewport={"width": 844, "height": 390}, device_scale_factor=2, has_touch=True, is_mobile=True, locale="fr-FR", service_workers="block")
    ctx.add_init_script(f"localStorage.setItem('jarvis_jeton', {json.dumps(jeton)}); localStorage.setItem('happy.m.style', 'epure')"); ctx.add_init_script(W.PAGE)
    ctx.add_init_script("""(() => { const image = navigator.mediaDevices.getUserMedia; window.MICROS = []; navigator.mediaDevices.getUserMedia = async o => { if (!o.audio) return image(o);      // un faux micro : une phrase d'une seconde, puis du silence
      const x = new AudioContext(), s = x.createOscillator(), g = x.createGain(), d = x.createMediaStreamDestination(); g.gain.value = 0; g.gain.setValueAtTime(.4, x.currentTime + .6); g.gain.setValueAtTime(0, x.currentTime + 1.6); s.connect(g); g.connect(d); s.start(); MICROS.push(d.stream); return d.stream; }; })()""")
    t = ctx.new_page(); t.set_default_timeout(20_000); t.on("pageerror", lambda e: erreurs.append(str(e).split("\n")[0])); DITS = iter(["Dessine la tour Eiffel"])
    t.route("**/api/transcrire", lambda r: r.fulfill(json={"ok": True, "texte": next(DITS, "")})); t.route("**/api/discuter", lambda r: r.fulfill(json={"ok": True, "reponse": IMAGE + LONG}))
    t.goto(B + "/"); t.wait_for_function("window.HAPPY_FONCTIONS && window.HAPPY_M"); t.wait_for_function("!document.querySelector('#demarrage-happy')?.offsetParent")
    t.evaluate("async l => { FAUSSE.taille = [1280, 720]; await FAUSSE.charger(l); }", [W.adresse(W.image(W.coins(.5, .5, .62), graine=i)) for i in range(3)])
    t.evaluate("HAPPY_FONCTIONS.tout()"); t.tap("#hf [data-page=scanner]"); t.wait_for_selector("#tablette.la"); t.tap("#tablette nav [data-page=parler]", force=True); t.tap("#tablette .tb-corps .grand", force=True)
    t.wait_for_selector("#tablette .tb-question"); t.wait_for_selector("#tablette .tb-reponse img"); time.sleep(1); photo(t, "parler_tel")
    print("tu parles au téléphone, la réponse et l'image s'écrivent dessus :", t.inner_text("#tablette .tb-question"), "|", t.inner_text("#tablette .tb-reponse p").split("\n")[0][:60]); print("image chargée :", t.evaluate("document.querySelector('#tablette .tb-reponse img').naturalWidth"), "| le panneau reste devant :", t.evaluate("document.elementFromPoint(innerWidth / 2, innerHeight / 2).closest('#vue-scanner') !== null"))
    t.tap("#vue-scanner .sc-fin"); time.sleep(.6); print("fermé, le micro est rendu :", t.evaluate("[HAPPY_M.enConversation(), MICROS.length > 0 && MICROS.every(f => f.getTracks().every(x => x.readyState === 'ended')), document.querySelector('#conv').hidden]"))
    print("erreurs :", erreurs); nav.close()
sys.stdout.flush(); os._exit(0)
