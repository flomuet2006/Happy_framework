import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# « Qu'est-ce que j'ai raté ? » et le mail à relire, dans la vraie page : les panneaux, l'enveloppe, la carte modifiable, et rien qui part sans un clic.
import os, shutil, sys, time
os.environ["HOME"] = os.path.abspath("home_rate_page"); shutil.rmtree(os.environ["HOME"], ignore_errors=True); os.makedirs(os.environ["HOME"])
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE", "JARVIS_SANS_RESEAU"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE); sys.path.insert(0, os.path.join(RACINE, "tests", "outils"))
from playwright.sync_api import sync_playwright
from page_test import ouvrir, page_prete, SANS_NOM
import happy as j
import happy_courrier as C
import happy_outils as O
import happy_point as P
import happy_serveur as SRV

j.CONFIG.update(mail_adresse="flo@exemple.fr", mail_mot_de_passe="x")
PARTIS, REPONSE = [], {"ok": True}
def envoyer(b):                                       # la fausse poste
    PARTIS.append((b["a"], b["sujet"], b["corps"]))
    if not REPONSE["ok"]: return "L'envoi a échoué : la boîte ne répond pas."
    O._brouillon = None; C._fini(b, "envoye"); return f"Mail envoyé à {b['a']}."
O._envoyer_brouillon = envoyer
IMAGES = os.environ.get("RATE_IMAGES", "")
def image(p, nom):
    if IMAGES: p.screenshot(path=os.path.join(IMAGES, nom + ".png"))
SUJETS = [dict(cle="rappels", titre="Rappels passés", chiffre="1", unite="rappel", sous="", souci="", lignes=[["12h30", "Rendre le livre"]], forme=dict(nombre=1)),
          dict(cle="ecole", titre="Côté cours", chiffre="1", unite="nouvelle", sous="", souci="", lignes=[["13h02", "Nouvelle note en Maths : 16 sur 20."]], forme=dict(feuilles=[False])),
          dict(cle="taches", titre="Tâches confiées", chiffre="1", unite="tâche finie", sous="", souci="", lignes=[["13h10", "Fiche OSI prête"]], forme={}),
          dict(cle="messages", titre="Je t'ai prévenu", chiffre="1", unite="message", sous="", souci="", lignes=[["13h20", "Internet est revenu."]], forme=dict(nombre=1)),
          dict(cle="mails", titre="Tes mails", chiffre="3", unite="mails", sous="reçus", souci="À toi de voir", lignes=[["Paul Morel", "Samedi ?"], ["Mme Diaz", "Dossier de stage"], ["Boutique", "<b>Soldes</b>"]], forme=dict(nombre=3))]
dit = lambda t: dict(duree=1, mots=P.minuter(t, "", 0.3), colle=" ")
with sync_playwright() as pw:
    nav = ouvrir(pw); erreurs = []; _s, url = SRV.lancer_serveur()
    p = page_prete(nav, url, 1280, 800, erreurs); p.set_default_timeout(20_000)
    p.evaluate("import('/point.js').then(m => { window.PT = m; })"); p.wait_for_function("window.PT")
    print("=== 1) la scène")
    P._evt("ouvrir", id=7, titre="Ce que tu as raté"); p.wait_for_selector("#cq-point"); P._evt("sujets", sujets=SUJETS); p.wait_for_function("document.querySelectorAll('.pt-panneau').length === 5")
    print("titre :", p.locator("#cq-point header span").text_content(), "| panneaux :", p.locator(".pt-col.g .pt-panneau").count(), "à gauche,", p.locator(".pt-col.d .pt-panneau").count(), "à droite")
    for n, s in enumerate(SUJETS[:4]):
        P._evt("sujet", n=n, boutons=[], **dit("Une phrase.")); p.wait_for_function("c => PT._scene().nom === c", arg=s["cle"])
    print("les formes se font :", p.evaluate("PT._scene().points.geometry.attributes.aVers.array.every(Number.isFinite)"))
    P._evt("sujet", n=4, boutons=[], **dit("Tu as reçu 3 mails : Paul Morel, Mme Diaz, Boutique.")); p.wait_for_function("PT._scene().nom === 'mails' && PT._scene().m >= 1"); print("l'enveloppe est entière :", p.evaluate("PT._scene().points.geometry.attributes.aVers.array.every(Number.isFinite)"))
    if IMAGES: p.wait_for_timeout(1500)
    image(p, "1-mails")
    P._evt("alerte", n=4, boutons=[dict(nom="Répondre à Paul Morel", phrase="Réponds à Paul Morel"), dict(nom="Répondre à Mme Diaz", phrase="Réponds à Mme Diaz")], **dit("Je prépare une réponse à Paul Morel ?"))
    p.wait_for_selector(".pt-boutons button"); print("boutons :", p.locator(".pt-boutons button").all_inner_texts(), "| aucun code dans les données :", p.locator("#cq-point li b b").count() == 0)
    if IMAGES: p.wait_for_timeout(1800)
    image(p, "2-question")
    p.set_viewport_size({"width": 940, "height": 560}); p.wait_for_timeout(300)
    print("petite fenêtre : les boutons restent au-dessus de la saisie :", p.evaluate("document.querySelector('.pt-boutons').getBoundingClientRect().bottom <= document.querySelector('#cq-saisie').getBoundingClientRect().top"))
    p.set_viewport_size({"width": 1280, "height": 800}); P._evt("fermer"); p.wait_for_selector("#cq-point", state="detached")

    print("=== 2) le mail à relire")
    def preparer(corps="Salut Paul,\n\nOui, avec plaisir.\nÀ quelle heure ? [ton heure]\n\nFlo", a="paul@x.fr", avis=""):
        O._brouillon = {"a": a, "sujet": "Re: Samedi ?", "corps": corps, "tour": O._tour, "heure": time.time(), "de": "Paul Morel", "avis": avis}; C.montrer(); p.wait_for_selector(".courrier:not(.fait)")
    champs = lambda: p.evaluate("(() => { const c = document.querySelector('.courrier:not(.fait)'); return [...c.querySelectorAll('input, textarea')].map(e => e.value); })()")
    preparer(); print(champs()); print("tout a un nom :", p.evaluate(SANS_NOM.replace("document.querySelectorAll(", "document.querySelector('.courrier').querySelectorAll(")))
    if IMAGES: p.wait_for_timeout(600)
    image(p, "3-reponse")
    p.fill(".courrier textarea", "Oui, à 18h !"); fin = time.time() + 5
    while O._brouillon["corps"] != "Oui, à 18h !" and time.time() < fin: time.sleep(.02)
    print("ce que tu tapes est le vrai brouillon :", O._brouillon["corps"]); p.press(".courrier .objet", "Enter"); p.wait_for_timeout(200); print("Entrée dans l'objet n'envoie pas :", PARTIS)
    p.fill(".courrier .a", "paul"); p.wait_for_function("document.querySelector('.cr-etat').textContent"); print("adresse fausse :", p.inner_text(".cr-etat")); p.click(".courrier .primaire"); p.wait_for_timeout(200); print("elle ne part pas :", PARTIS, p.is_enabled(".courrier .primaire"))
    REPONSE["ok"] = False; p.fill(".courrier .a", "paul@x.fr"); p.click(".courrier .primaire"); p.wait_for_function("/échoué/.test(document.querySelector('.cr-etat').textContent)"); print("envoi raté :", p.inner_text(".cr-etat"), "| on peut réessayer :", p.is_enabled(".courrier .primaire")); PARTIS.clear(); REPONSE["ok"] = True
    p.dblclick(".courrier .primaire"); p.wait_for_selector(".courrier.fait"); print("envoyé, une fois :", PARTIS, "|", p.locator(".courrier h4 span").last.text_content(), "| plus modifiable :", p.evaluate("document.querySelector('.courrier textarea').readOnly"), p.locator(".courrier button").count())
    preparer(); p.locator(".courrier:not(.fait) .non").click(); p.wait_for_function("document.querySelectorAll('.courrier.fait').length === 2"); print("« ne pas envoyer » :", O._brouillon, len(PARTIS), "|", p.locator(".courrier h4 span").last.text_content())
    preparer(avis="La réponse part à secretariat@lycee.fr, pas à l'adresse qui t'a écrit."); print("avis :", p.locator(".courrier:not(.fait) .cr-avis").inner_text())
    preparer("Autre texte"); print("un nouveau remplace l'ancien :", p.locator(".courrier:not(.fait)").count(), champs()[2])
    O._brouillon["corps"] = "Plus court."; C.montrer(); p.wait_for_function("document.querySelector('.courrier:not(.fait) textarea').value === 'Plus court.'"); print("réécrit sur place :", p.locator(".courrier:not(.fait)").count())
    p.reload(); p.wait_for_function("window.HAPPY && window.HAPPY.pret", timeout=60_000); p.wait_for_selector(".courrier", state="attached"); print("la page rechargée le montre encore :", champs()[2])
    p.wait_for_function("!document.querySelector('#demarrage')", timeout=60_000); p.set_viewport_size({"width": 420, "height": 700}); p.wait_for_timeout(300); print("fenêtre étroite, rien ne dépasse :", p.evaluate("document.documentElement.scrollWidth <= innerWidth && document.querySelector('.courrier').getBoundingClientRect().right <= innerWidth"))
    print("erreurs de la page :", erreurs)
os._exit(0)
