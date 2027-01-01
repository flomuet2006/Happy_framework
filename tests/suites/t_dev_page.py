import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# La fenêtre HAPPY-DEV dans un vrai navigateur : le menu, une demande avec une capture et une vidéo, les modifications, « Appliquer »
# et « Annuler ». L'IA est jouée d'avance.
import os, shutil, sys, tempfile, time
os.environ["HOME"] = os.environ["USERPROFILE"] = tempfile.mkdtemp(prefix="home_dev_page_")
if os.name == "nt": os.makedirs(os.path.join(os.environ["USERPROFILE"], "AppData", "Local"), exist_ok=True)      # Edge refuse de s'ouvrir sans ce dossier
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE)
from playwright.sync_api import sync_playwright
from page_test import ouvrir, page_prete, SANS_NOM
import happy as j
import happy_dev as D
_OUVERT, D._ouvert_ici = D._ouvert_ici, lambda: True
import happy_projets as P
import happy_serveur as S
import happy_vision

IMAGES, REPONSES, ENVOYES = [], [], []
happy_vision.regarder_image = lambda url, consigne, demande, jetons, description: IMAGES.append(url) or "Un bouton bleu « Jouer »."
D.ias = lambda: [{"id": "essai", "nom": "IA d'essai"}]
import happy_dev_points as N
import happy_dev_methode as M
def appeler(f, messages):
    if messages[0]["content"] in (M.EPREUVES_PY, M.EPREUVES_JS, M.LECON, D._pieges().RECHERCHE):
        return "RIEN"
    if messages[0]["content"] == N.LISTE:
        return "- Une page\n- Un bouton bleu"
    if messages[0]["content"] == N.MANQUE:
        return "RIEN"
    if messages[0]["content"] == N.RELECTURE:
        return "1: OUI | <h1>Cartes</h1>\n2: OUI | <button>Jouer</button>"
    ENVOYES.append(messages); time.sleep(0.3)
    return REPONSES.pop(0) if REPONSES else "D'accord."
D._appeler = appeler
CAPTURES = os.environ.get("HAPPY_CAPTURES")
def capture(p, nom):
    if CAPTURES:
        p.screenshot(path=os.path.join(CAPTURES, nom + ".png"))
FILM = """async () => { const c = document.createElement("canvas"); c.width = 320; c.height = 200; const x = c.getContext("2d"), r = new MediaRecorder(c.captureStream(15), { mimeType: "video/webm" }), m = [];
  r.ondataavailable = e => m.push(e.data); r.start(); for (let i = 0; i < 24; i++) { x.fillStyle = `hsl(${i * 15} 80% 50%)`; x.fillRect(0, 0, 320, 200); await new Promise(f => setTimeout(f, 60)); }
  await new Promise(f => { r.onstop = f; r.stop(); }); const d = new Uint8Array(await new Blob(m).arrayBuffer()); let s = ""; for (const o of d) s += String.fromCharCode(o); return btoa(s); }"""
PNG = """() => { const c = document.createElement("canvas"); c.width = 2400; c.height = 1200; c.getContext("2d").fillRect(0, 0, 900, 900); return c.toDataURL("image/png").split(",")[1]; }"""
serveur, url = S.lancer_serveur()
base = url.split("?")[0].rstrip("/"); base = base[:base.index("/", 8)] if "/" in base[8:] else base
import re, base64
with sync_playwright() as pw:
    nav = ouvrir(pw); erreurs = []
    print("=== 1) le menu et le réglage")
    page = page_prete(nav, url, erreurs=erreurs); page.wait_for_function("!document.querySelector('#nav-dev').hidden")
    VU = "[...document.querySelectorAll('#cq-etats button, .nav [data-page=atelier], .nav [data-page=projets]')].filter(b => getComputedStyle(b).display !== 'none').map(b => b.textContent.trim())"
    print("en haut et dans le menu :", page.evaluate(VU))
    j.CONFIG["dev_actif"] = True
    page.evaluate("document.querySelector('#dv-actif').click()"); page.wait_for_function("document.querySelector('#nav-dev').hidden"); print("coupé :", page.evaluate(VU))
    page.evaluate("document.querySelector('#dv-actif').click()"); page.wait_for_function("!document.querySelector('#nav-dev').hidden")
    P.creer("Site du lycée"); page.click('[data-cq-vers="dev"]'); f = page.frame_locator("#cq-dev"); f.locator("#pause").wait_for(); time.sleep(0.6); capture(page, "0_pause")
    print("en pause :", f.locator("#pause h1").inner_text(), "|", f.locator("#pause button:visible").all_inner_texts(), "| le reste caché :", not f.locator("#nouveau").is_visible()); f.locator("#pause-editeur").click(); print("l'éditeur s'ouvre :", page.evaluate("[HAPPY.coque.etat(), HAPPY.S.page]"))
    page.click('[data-cq-vers="dev"]'); f.locator("#pause-ouvrir").click(); f.locator("#texte").wait_for(); f.locator(".pj-carte").wait_for(); time.sleep(0.6); capture(page, "0_onglet")
    print("onglet :", page.evaluate("HAPPY.coque.etat()"), "|", f.locator("#cible button").all_inner_texts(), "| projets :", f.locator(".pj-carte b").all_inner_texts())
    COULEUR = "getComputedStyle(document.documentElement).getPropertyValue('--accent').trim()"
    page.evaluate("document.documentElement.style.setProperty('--accent', '#ff00aa')"); time.sleep(0.2); print("mêmes couleurs que HAPPY :", page.frame(url="**/dev.html").evaluate(COULEUR))
    f.locator(".pj-ouvrir").click(); print("un projet choisi :", f.locator('#cible [aria-pressed="true"]').inner_text(), "|", f.locator("#quel option:checked").inner_text())
    f.locator("[data-fichiers]").click(); page.wait_for_function("HAPPY.coque.etat() === 'travail' && HAPPY.S.page === 'projets'"); time.sleep(0.3); print("ses fichiers :", page.inner_text("#pr-chemin")[-13:])
    page.click('#p-projets [data-aller="liste"]'); print("tous les projets :", page.evaluate("HAPPY.coque.etat()"))
    f.locator("#ou-editeur").click(); print("éditeur :", page.evaluate("[HAPPY.coque.etat(), HAPPY.S.page]"))
    D._core.evenement_interface("dev", id="x", etat="libre"); page.wait_for_selector("#cq-etats .neuf"); print("a fini : un point sur l'onglet")
    print("à la voix :", D.traiter_reflexe("ouvre happy dev")); page.wait_for_function("HAPPY.coque.etat() === 'dev'"); print("le point s'éteint :", page.locator("#cq-etats .neuf").count() == 0)
    f.locator("#texte").press("Control+k"); page.wait_for_selector("#cq-palette:not([hidden])"); print("Ctrl+K depuis HAPPY-DEV : la palette de HAPPY"); page.keyboard.press("Escape")
    for l, h in ((1280, 800), (760, 600)):
        page.set_viewport_size({"width": l, "height": h}); time.sleep(0.3); print(l, "déborde :", page.evaluate("document.documentElement.scrollWidth > innerWidth || document.querySelector('.cq-droite').getBoundingClientRect().right > innerWidth + 1"))
    D._ouvert_ici = lambda: False; D._core.evenement_interface("reseau", maj=True); page.wait_for_function("document.querySelector('#rg-dev').hidden"); print("la session se referme :", page.evaluate("HAPPY.coque.etat()"))
    page.click('[data-cq-vers="dev"]'); f.locator("#pause").wait_for(); page.wait_for_function("document.querySelector('#cq-dev').contentWindow.HAPPY_DEV?.coupe"); capture(page, "0_autres")
    print("l'écran des autres :", f.locator("#pause").inner_text().split("\n"), "| boutons :", f.locator("button:visible, a:visible, input:visible").count(), "| au clavier :", page.evaluate("(() => { const d = document.querySelector('#cq-dev').contentDocument; return [...d.querySelectorAll('button, input, textarea, select, #fil')].filter(b => !b.closest('[inert]') && b.offsetParent).length; })()"))
    print("le PC d'un autre :", page.evaluate(VU), "| bouton caché :", page.evaluate("document.querySelector('#nav-dev').hidden")); D._ouvert_ici = lambda: True
    D._core.evenement_interface("reseau", maj=True); page.wait_for_function("!document.querySelector('#rg-dev').hidden"); print("le créateur est reconnu :", page.evaluate(VU)); page.wait_for_function("document.querySelector('#cq-dev').contentWindow.HAPPY_DEV?.pret"); print("son écran :", f.locator("#texte").is_visible())
    page.close()

    print("=== 2) une nouvelle application, une capture et une vidéo")
    p = nav.new_page(viewport={"width": 1280, "height": 800}); p.set_default_timeout(10_000); p.on("pageerror", lambda e: erreurs.append(str(e)[:150]))
    p.goto(base + "/dev.html"); p.wait_for_function("window.HAPPY_DEV && HAPPY_DEV.pret"); print("seul dans sa fenêtre :", p.locator("#pause button:visible").all_inner_texts())
    for l, h in ((1280, 800), (480, 420)):
        p.set_viewport_size({"width": l, "height": h}); print(l, "déborde :", p.evaluate("document.documentElement.scrollWidth > innerWidth"))
    p.set_viewport_size({"width": 1280, "height": 800}); p.click("#pause-projets"); print("mes projets :", p.locator("#p-projets").is_visible(), "| écran parti :", not p.locator("#pause").is_visible()); capture(p, "1_accueil")
    print(p.inner_text("#accueil-haut h1"), "|", p.locator("#cible button:visible").all_inner_texts())
    film, png = base64.b64decode(p.evaluate(FILM)), base64.b64decode(p.evaluate(PNG))
    p.click('[data-cible="nouvelle"]'); p.fill("#texte", "Fais une page"); p.click("#envoyer"); p.wait_for_selector("#avis:not([hidden])"); print("sans nom :", p.inner_text("#avis"), "| chantiers :", len(D._tous())); p.fill("#nom", "Jeu de cartes")
    p.set_input_files("#choix", [{"name": "ecran.png", "mimeType": "image/png", "buffer": png}, {"name": "partie.webm", "mimeType": "video/webm", "buffer": film}])
    p.wait_for_function("document.querySelectorAll('#jointes .dv-piece').length === 2"); print("jointes :", [x.replace("✕", "").strip() for x in p.locator("#jointes .dv-piece").all_inner_texts()])
    REPONSES[:] = ["Je crée la page.\nACTION: creer index.html\n<<<<<<< CONTENU\n<h1>Cartes</h1>\n<button>Jouer</button>\n>>>>>>> FIN", "ACTION: tester", "ACTION: fini La page a son **bouton** <img src=x onerror=window.touche=1>."]
    p.fill("#texte", "Fais une page avec un bouton bleu"); p.press("#texte", "Enter"); p.wait_for_selector("#arreter:not([hidden])"); print("bouton Arrêter visible pendant le travail")
    p.wait_for_function("document.querySelector('.dv-barre i')?.getBoundingClientRect().width > 0"); print("barre :", p.evaluate("(b => [b.getAttribute('role'), +b.getAttribute('aria-valuenow') < 99, b.firstChild.getBoundingClientRect().width > 0])(document.querySelector('.dv-barre'))"), "|", bool(p.inner_text(".dv-reste-temps").strip())); capture(p, "1_barre")
    p.wait_for_selector(".dv-ias li.code, .dv-ias li.lecture"); print("les IA sous la barre :", p.evaluate("(l => [l.children.length > 0, l.getBoundingClientRect().right <= innerWidth, /^\\d+ s$/.test(l.querySelector('li.code i, li.lecture i').textContent)])(document.querySelector('.dv-ias'))")); print("compteur :", bool(re.fullmatch(r"En cours depuis (\d+ min )?\d+ s", p.inner_text(".dv-depuis"))))
    p.wait_for_function("document.querySelector('#appliquer') && !document.querySelector('#appliquer').disabled && !document.querySelector('#actions').hidden && document.querySelector('.dv-msg.happy .md')"); time.sleep(0.6); capture(p, "2_travail"); print("avancement :", p.evaluate("[...document.querySelectorAll('#suivi li')].map(l => l.textContent + ' ' + l.className)"))
    print("images vues par l'IA :", len(IMAGES), "| décrites dans la demande :", ENVOYES[-1][1]["content"].count("Un bouton bleu « Jouer »"))
    print("réponse :", p.inner_text(".dv-msg.happy .md"), "| rien d'exécuté :", p.evaluate("window.touche === undefined"))
    p.wait_for_function("document.querySelector('.dv-msg.happy > .dv-photo img')?.naturalWidth > 100"); print("photo du résultat montrée | barre partie :", p.locator(".dv-barre").count() == 0)
    p.click(".dv-msg.happy > .dv-photo"); p.wait_for_selector(".modale .dv-grande"); capture(p, "2_photo"); p.keyboard.press("Escape")
    print("ta demande :", p.inner_text("#faits"), p.evaluate("[...document.querySelectorAll('#points li')].map(l => l.className + ' ' + l.querySelector('div').textContent)"))
    p.fill("#point", "Un titre plus grand"); p.press("#point", "Enter"); p.wait_for_selector("#points .a_faire"); print("ajouté :", p.inner_text("#faits"), "|", p.inner_text(".dv-reste")); capture(p, "2_points")
    p.hover("#points .a_faire"); p.click("#points .a_faire button"); p.wait_for_function("!document.querySelector('#points .a_faire')"); print("retiré :", p.inner_text("#faits"))
    print("à droite :", " ".join(p.inner_text("#fichiers").split()), "|", p.inner_text("#tests"))

    print("=== 3) voir, appliquer, annuler")
    p.click(".dv-fichier"); p.wait_for_selector(".dv-diff div"); print(p.locator(".dv-diff .p").all_inner_texts()); capture(p, "3_differences"); p.keyboard.press("Escape")
    dossier = D._tous()[0]["projet"]["chemin"]
    print("avant :", sorted(os.listdir(dossier))); p.click("#appliquer"); p.click(".modale .primaire"); p.wait_for_selector(".dv-msg.note"); print("après :", sorted(os.listdir(dossier)), "|", p.inner_text("#avis"), "| avancement :", p.locator("#suivi .fait").count(), "sur 4")
    p.click(".dv-msg.note button"); p.click(".modale .primaire"); p.wait_for_function("document.querySelectorAll('.dv-msg.note').length === 2"); time.sleep(0.5)
    print("annulé :", sorted(os.listdir(dossier)), "| de nouveau à part :", p.locator(".dv-fichier").count(), "| bouton Annuler parti :", p.locator(".dv-msg.note button").count() == 0)

    print("=== 4) règles, petite fenêtre, lecteur d'écran, anglais")
    p.click("#notes"); p.fill(".modale textarea", "Tout en bleu"); p.click(".modale .primaire"); p.wait_for_function("!document.querySelector('.modale')"); p.reload(); p.wait_for_function("window.HAPPY_DEV && HAPPY_DEV.pret")
    p.click("#chantiers button"); p.wait_for_selector("#texte"); p.click("#notes"); print("gardées :", p.input_value(".modale textarea")); p.keyboard.press("Escape")
    print("sans nom :", p.evaluate(SANS_NOM))
    for l, h in ((1280, 800), (900, 640), (720, 520)):
        p.set_viewport_size({"width": l, "height": h}); time.sleep(0.2)
        print(l, "déborde :", p.evaluate("document.documentElement.scrollWidth > innerWidth"), "| saisie visible :", p.evaluate("(r => r.bottom <= innerHeight && r.width > 200)(document.querySelector('#texte').getBoundingClientRect())"))
    p.set_viewport_size({"width": 1280, "height": 800}); p.evaluate("HappyLangue.changer('en')"); time.sleep(0.6)
    print("accueil :", p.evaluate("(document.querySelector('#nouveau').click(), document.querySelector('#recents button').textContent)")); p.click("#recents button"); p.wait_for_selector("#tests:not([hidden])"); print("en anglais :", p.inner_text("#nouveau"), "|", p.inner_text("#envoyer"), "|", p.inner_text("#tests"), "| tes mots restent :", p.inner_text("#titre")); capture(p, "4_anglais")

    print("=== 5) un travail raté : je le retente ? et ce qui doit toujours marcher")
    p.evaluate("HappyLangue.changer('fr')"); c = D._tous()[0]; c["points"] = [{"texte": "La phrase répond", "etat": "a_faire"}]
    D.happy_disque.ecrire_json(D._acquis_chemin(c["projet"]["id"]), [{"x": {"dite": "lance un dé", "plainte": "", "voulu": ["Tu as fait 4."]}, "vu": {"module": "jeu", "fonction": "repondre"}, "nom": "n", "titre": "t", "date": 1}])
    D._noter_travail(c, "exemple", "« lance un dé » devrait répondre « Tu as fait 4. », et répond : Pas compris.")
    p.reload(); p.wait_for_function("window.HAPPY_DEV && HAPPY_DEV.pret"); p.wait_for_selector("#retenter:not([hidden])"); capture(p, "5_retenter")
    print(" ".join(p.inner_text("#retenter").split()), "| sans nom :", p.evaluate(SANS_NOM))
    p.set_viewport_size({"width": 720, "height": 520}); print("déborde :", p.evaluate("document.documentElement.scrollWidth > innerWidth")); p.set_viewport_size({"width": 1280, "height": 800})
    p.click("#retenter .btn:not(.primaire)"); p.wait_for_selector("#retenter", state="hidden"); print("« non » :", D.etat()["a_reprendre"])
    p.click("#recents button"); p.wait_for_selector("#texte"); p.click("#notes"); capture(p, "6_toujours"); print(" ".join(p.inner_text(".modale .dv-lecons").split())); p.click(".modale .dv-lecons button"); p.wait_for_function("!document.querySelector('.modale .dv-lecons li')"); print("retirée :", D._acquis(c["projet"]["id"])); p.keyboard.press("Escape")
    D._noter_travail(c, "exemple", "« lance un dé » ne répond pas."); p.reload(); p.wait_for_selector("#retenter:not([hidden])"); p.click("#retenter .primaire"); p.wait_for_function("document.querySelector('#fil').innerText.includes(\"Essaie encore\")"); print("« oui » : le chantier s'ouvre et repart")
    print("erreurs :", erreurs)
    nav.close()
shutil.rmtree(os.environ["HOME"], ignore_errors=True)
sys.stdout.flush(); os._exit(0)
