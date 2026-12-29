import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# 10.2 : la page « Équipe » : la salle de contrôle en 3D montre l'état réel des agents, tout s'y fait au clavier et à la souris,
# la vue simple donne les mêmes boutons, et plus rien n'est dessiné quand la page est quittée ou en vue simple.
# Les réponses de /api/equipe sont fixées ici : le travail des agents, lui, est vérifié par t_equipe.
# Suite ignorée si playwright manque (voir tests/suites.json) ou si aucun navigateur n'est trouvé.
import sys, os, json, time
os.environ["HOME"] = os.path.abspath("home_equipe_page_%d" % int(time.time())); os.makedirs(os.environ["HOME"], exist_ok=True)
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE)
from playwright.sync_api import sync_playwright
from page_test import SANS_NOM, ouvrir, page_prete
import happy_serveur as S

AGENTS = [("iris", "Iris", "Recherche", "#4cc9ff"), ("otto", "Otto", "PC et fichiers", "#8b9cff"), ("milo", "Milo", "Organisation", "#ffb84c"),
          ("plume", "Plume", "Rédaction", "#ff6fae"), ("zoe", "Zoé", "Messages", "#4ce0a8"), ("vera", "Véra", "Contrôle", "#c58bff")]
COEQUIPIERS = {"iris": "Léo", "otto": "Nina", "milo": "Lina", "plume": "Hugo", "zoe": "Tom", "vera": "Max"}
VIDE = {"dispo": True, "projets": [], "cerveau": [], "ias": ["gemini", "mistral"],
        "agents": [{"id": i, "nom": n, "metier": m, "couleur": c, "ia": "", "etat": "libre", "etape": "", "bilan": {"ok": 0, "a_verifier": 0, "echec": 0}, "question": None, "prevue": "Mistral",
                    "duo": {"nom": COEQUIPIERS[i], "ia": "Google Gemini", "travaille": False}, "ensemble": i in ("iris", "plume", "vera"), "reserve": ["Cohere"]} for i, n, m, c in AGENTS],
        "duo": True}
ETAT, RECU = [VIDE], []
attendre = lambda page, condition: page.wait_for_function(condition, polling=100, timeout=15_000)


def partie(agent, consigne, etat, apres=(), resume="", ia=""):
    return {"agent": agent, "consigne": consigne, "apres": list(apres), "etat": etat, "ia": ia, "relais": 0, "resume": resume, "attend_ia": False}


def en_cours(etat_zoe="oui"):
    e = json.loads(json.dumps(VIDE)); a = {x["id"]: x for x in e["agents"]}
    a["iris"].update(etat="travaille", etape="Cherche sur internet", ia="Mistral"); a["zoe"].update(etat=etat_zoe, question={"id": 7, "libelle": "envoyer le mail à papa", "genre": "visible"} if etat_zoe == "oui" else None)
    e["projets"] = [{"id": 1, "titre": "Un cadeau <b>pour papa</b>", "objectif": "", "etat": "en_cours", "phase": "travail", "debut": 1, "fin": 0, "resume": "", "rapport": False, "fil": [],
                     "parties": [partie("milo", "Noter la date", "ok", resume="Date notée."), partie("iris", "Trouver un prix", "en_cours", ia="Mistral"), partie("plume", "Écrire la fiche", "attente", [2]), partie("zoe", "Envoyer le mail", "en_cours")]}]
    return e


def fini():
    e = en_cours("libre"); a = {x["id"]: x for x in e["agents"]}; a["iris"].update(etat="libre", etape="", bilan={"ok": 1, "a_verifier": 0, "echec": 0})
    p = e["projets"][0]; p.update(etat="fini", phase="", fin=2, resume="Tout est prêt.", rapport=True); [x.update(etat="ok", resume="Voilà.") for x in p["parties"]]
    e["cerveau"] = [{"id": "c1", "titre": "Un cadeau", "date": "2026-12-25", "faits": [{"agent": "iris", "texte": "Le livre coûte 12 €."}, {"agent": "otto", "texte": "La photo est dans Images."}]}]
    return e


def repondre(route):
    if route.request.method == "GET":
        return route.fulfill(json=ETAT[0])
    corps = json.loads(route.request.post_data); RECU.append((corps["action"], corps.get("valeur")))
    route.fulfill(json={"ok": True, "message": "Bien reçu.", "titre": "Le rapport", "rapport": "## Résultat\n- 12 €"} if corps["action"] == "rapport" else {"ok": True, "message": "Bien reçu."})


serveur, url = S.lancer_serveur()
ERREURS, IMAGES = [], os.environ.get("HAPPY_IMAGES", "")                       # HAPPY_IMAGES=dossier : garde une image de chaque étape
with sync_playwright() as pw:
    nav = ouvrir(pw)
    page = page_prete(nav, url, 1440, 900, ERREURS)
    page.route("**/api/equipe", repondre)
    texte = lambda s: " ".join(page.inner_text(s).split())
    dessins = lambda: page.evaluate("() => (window.__dessins || {})['eq-scene'] || 0")
    def image(nom, attente=2.5):
        if IMAGES:
            time.sleep(attente); page.screenshot(path=os.path.join(IMAGES, nom + ".png"))
    def etat(e, attendu):
        ETAT[0] = e; attendre(page, attendu)
    def rien_dessine():
        time.sleep(.6); avant = dessins(); time.sleep(1); return dessins() == avant

    print("=== 1) au repos : la scène, six agents, une demande, trois idées, aucun panneau")
    page.evaluate("() => { HAPPY.coque.allerA('travail'); HAPPY.aller('equipe'); }")
    attendre(page, "() => document.querySelectorAll('#eq-agents button').length === 6 && document.querySelector('.eq-3d') && (window.__dessins || {})['eq-scene'] > 0")
    image("repos", 5)
    print("  en 3D :", page.evaluate("() => !!document.querySelector('.eq-3d')"), "| agents :", texte("#eq-agents").split(" ")[0], "à", page.locator("#eq-agents b").last.inner_text(),
          "| idées :", page.locator("#eq-idees button").count(), "| panneaux fermés :", page.locator("#eq-projet").is_hidden() and page.locator("#eq-cerveau").is_hidden(), "| boutons sans nom :", page.evaluate(SANS_NOM))
    page.locator("#eq-idees button").first.click(); print("  une idée remplit la demande :", len(page.input_value("#eq-champ")) > 20)
    page.fill("#eq-champ", "Trouve un cadeau"); page.press("#eq-champ", "Enter"); attendre(page, "() => document.querySelector('#eq-champ').value === ''"); print("  demande partie :", RECU, texte("#eq-msg"))

    print("=== 2) au travail : chacun montre ce qu'il fait, et le « oui » est demandé une seule fois")
    etat(en_cours(), "() => document.querySelector('#eq-accords [data-oui]')")
    print("  iris :", texte("[data-agent=iris]"), "| zoé :", texte("[data-agent=zoe]")); print("  étapes :", texte("#eq-projet .eq-parties"))
    print("  titre affiché tel quel :", page.locator("#eq-projet b").first.inner_text(), "| en-tête :", texte("#eq-resume")); print("  accord :", texte("#eq-accords"))
    image("travail"); page.click("#eq-accords [data-oui='1']"); page.click("#eq-projet [data-arreter]"); page.wait_for_timeout(300); print("  reçu :", RECU[1:])

    print("=== 3) fini : le rapport, la fiche d'un agent, la mémoire")
    etat(fini(), "() => document.querySelector('[data-rapport]')"); image("fini")
    page.click("[data-rapport]"); page.wait_for_selector(".md h2, .md li"); print("  rapport lu :", RECU[-1]); page.keyboard.press("Escape"); page.wait_for_timeout(400)
    page.focus("[data-agent=iris]"); page.keyboard.press("Enter"); attendre(page, "() => !document.querySelector('#eq-cerveau').hidden"); image("agent", 4)
    print("  iris au clavier :", texte("#eq-cerveau")); print("  choisi :", page.get_attribute("[data-agent=iris]", "aria-pressed"))
    page.keyboard.press("Escape"); print("  Échap ferme et rend la main :", page.locator("#eq-cerveau").is_hidden(), page.evaluate("() => document.activeElement.dataset.agent"))
    page.click("#eq-memoire"); print("  mémoire :", texte("#eq-cerveau summary")); image("memoire"); page.click("#eq-cerveau summary"); page.click("[data-oublier]"); print("  oublier demande confirmation :", texte("[data-oublier]"), RECU[-1][0] != "oublier")
    page.click("[data-oublier]"); page.wait_for_timeout(300); print("  puis oublie :", RECU[-1]); page.keyboard.press("Escape")

    print("  coéquipiers annoncés :", page.locator(".eq-second").all_inner_texts()); page.click("#eq-duo"); page.wait_for_timeout(300); print("  bouton Binômes :", page.get_attribute("#eq-duo", "aria-pressed"), RECU[-1])

    print("  une liste numérotée garde ses sous-points :", page.evaluate("async () => (await import('./md.js')).rendreMarkdown('1. **A**\\n   - Note\\n   - Prix\\n\\n2. **B**\\n- Note\\n\\nFin')"))

    print("=== 4) la souris dans la scène : un clic sur un hologramme ouvre sa fiche, un clic dans le vide la ferme")
    page.wait_for_timeout(1500)
    b, e = page.locator("#eq-scene").bounding_box(), page.locator("[data-agent=zoe]").bounding_box()
    page.mouse.click(e["x"] + e["width"] / 2, e["y"] - 45); attendre(page, "() => !document.querySelector('#eq-cerveau').hidden"); print("  touché :", page.locator("#eq-cerveau b").first.inner_text())
    page.mouse.click(b["x"] + b["width"] - 60, b["y"] + b["height"] - 190); attendre(page, "() => document.querySelector('#eq-cerveau').hidden"); print("  fermé : True")

    print("=== 5) les autres vues : thème clair, fenêtre étroite, vue simple, page quittée")
    page.evaluate("() => { HAPPY.S.mode = 'clair'; document.querySelector('#themes [data-t=stark]').click(); }"); attendre(page, "() => document.documentElement.dataset.mode === 'clair'"); image("clair"); print("  clair : encore dessinée :", dessins() > 0)
    page.evaluate("() => { HAPPY.S.mode = 'sombre'; document.querySelector('#themes [data-t=stark]').click(); }")
    for l, h in ((1280, 720), (800, 900)):
        page.set_viewport_size({"width": l, "height": h}); page.wait_for_timeout(500); image("taille_%d" % l)
        print("  %d de large, rien ne déborde :" % l, page.evaluate("() => { const s = document.querySelector('.eq-salle'), r = s.getBoundingClientRect(); return s.scrollWidth <= s.clientWidth + 1 && [...s.querySelectorAll('.btn, textarea')].filter(b => b.offsetWidth).every(b => { const x = b.getBoundingClientRect(); return x.left >= r.left - 1 && x.right <= r.right + 1; }); }"))
    page.set_viewport_size({"width": 1440, "height": 900})
    page.click("#eq-vue"); image("simple", 1); print("  vue simple :", page.evaluate("() => !document.querySelector('.eq-3d')"), "| mêmes agents :", page.locator("#eq-agents button:visible").count(), "| rapport :", page.locator("[data-rapport]").is_visible(), "| rien dessiné :", rien_dessine())
    avant = dessins(); page.click("#eq-vue"); attendre(page, "() => window.__dessins['eq-scene'] > %d" % avant); print("  retour en 3D : True")
    page.evaluate("() => HAPPY.aller('agenda')"); print("  page quittée, rien dessiné :", rien_dessine())
    avant = dessins(); page.evaluate("() => HAPPY.aller('equipe')"); attendre(page, "() => window.__dessins['eq-scene'] > %d" % avant); print("  page rouverte, la scène reprend : True")
    print("  erreurs :", ERREURS)
    nav.close()
os._exit(0)
