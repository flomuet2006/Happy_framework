import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# La vraie page de HAPPY dans un navigateur sans fenêtre : rechargements, dessins cachés, mode Économie.
# Suite ignorée si playwright n'est pas installé (voir tests/suites.json) ou si aucun navigateur n'est trouvé.
import sys, os, time
os.environ["HOME"] = os.path.abspath("home_page_%d" % int(time.time())); os.makedirs(os.environ["HOME"], exist_ok=True)
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE)
from playwright.sync_api import sync_playwright
from page_test import SANS_NOM, attendre_pret, ouvrir, page_prete
import happy as j
import happy_passerelle as PA
import happy_serveur as S

COFFRE = {"mistral": "cle-mistral-de-test"}                 # le coffre du PC, remplacé par un dictionnaire
PA.coffre_lire, PA.coffre_effacer = lambda f: COFFRE.get(f, ""), lambda f: COFFRE.pop(f, None)
serveur, url = S.lancer_serveur()
ERREURS, REFUS = [], []
ALLER = {"repos": "HAPPY.coque.allerA('repos')", "conversation": "HAPPY.coque.allerA('conversation')",
         "travail": "HAPPY.coque.allerA('travail'); HAPPY.aller('agenda')"}


def dessins(page, vue):
    """Toiles dessinées pendant 1,5 s, une fois le fondu entre deux vues terminé."""
    page.evaluate(ALLER[vue]); time.sleep(1.4)
    page.evaluate("__dessins = {}"); time.sleep(1.5)
    return sorted(page.evaluate("__dessins"))


def economie(page):
    return page.evaluate("""() => ["pastille " + !document.querySelector("#cq-eco").hidden, "page " + document.body.classList.contains("reduit"),
        "Réglages " + document.querySelector("#v-reduit").textContent, document.querySelector("#v-reduit-raison").textContent].join(" | ")""")


with sync_playwright() as pw:
    nav = ouvrir(pw)
    page = page_prete(nav, url, erreurs=ERREURS)
    page.on("response", lambda r: REFUS.append(f"{r.status} {r.url[len(url) - 1:].split('?')[0]}") if r.status >= 500 or r.status == 403 else None)

    print("=== 1) dix rechargements de suite (Ctrl+R)")
    feuilles, reussis = page.evaluate("document.styleSheets.length"), 0
    for i in range(10):
        page.reload(wait_until="commit")
        page.wait_for_function("window.HAPPY && window.HAPPY.pret", timeout=60_000)
        reussis += page.evaluate("document.styleSheets.length") == feuilles
        time.sleep((0, 0.3, 0.8)[i % 3])
    print("  pages complètes :", reussis, "sur 10 | réponses refusées ou en erreur :", REFUS, "| erreurs dans la page :", ERREURS)
    attendre_pret(page)

    FIL = "[...document.querySelectorAll('#cq-fil .cq-msg')].map(e => e.firstChild.textContent)"
    print("  au départ, le fil dit :", page.evaluate(FIL))
    for ligne in ("Toi > Quelle heure est-il ?", f"{j.NOM_ASSISTANT} > Il est midi."):
        S.CTRL._sortie(ligne)
    page.reload(); attendre_pret(page)
    print("  après un échange, il revient :", page.evaluate(FIL), "| ancienne interface :", page.evaluate("document.querySelectorAll('#flux .rang.toi, #flux .rang.jarvis').length"))

    print("=== 2) seul ce qui se voit est dessiné")
    for vue in ALLER:
        print(f"  {vue:13}:", dessins(page, vue))

    print("=== 3) mode Économie : le même partout")
    print("  au départ             :", economie(page))
    page.evaluate("document.querySelector('#v-reduit').click()"); time.sleep(.5)
    print("  bouton des Réglages   :", economie(page), "| HAPPY :", j.CONFIG["effets_reduits"])
    page.reload(); attendre_pret(page)
    print("  après un rechargement :", economie(page))
    print("  travail en Économie   :", dessins(page, "travail"))
    page.click("#cq-eco"); time.sleep(.5)
    print("  clic sur la pastille  :", economie(page), "| HAPPY :", j.CONFIG["effets_reduits"])
    S.CTRL.publier("economie", actif=True); time.sleep(.5)
    print("  décidé ailleurs       :", economie(page))
    S.CTRL.publier("economie", actif=False); time.sleep(.5)
    page.reload(); attendre_pret(page)
    print("  le PC rame            :", page.evaluate("async () => { const { economie } = await import('/economie.js'); return economie.rame(); }"), economie(page))
    page.click("#cq-eco"); time.sleep(.5)
    print("  coupé, il rame encore :", page.evaluate("async () => { const { economie } = await import('/economie.js'); return economie.rame(); }"), economie(page))

    print("=== 4) mode Nuit")
    page.evaluate("async () => { const { economie } = await import('/economie.js'); economie.nuit(true); }")
    print("  la nuit               :", economie(page), "| fondus gardés :", page.evaluate("parseFloat(getComputedStyle(document.querySelector('#cq-fond')).transitionDuration) > .1"))
    page.click("#cq-eco"); time.sleep(.5)
    page.evaluate("async () => { const { economie } = await import('/economie.js'); economie.nuit(true); }")
    print("  coupé pour cette nuit :", economie(page))
    page.evaluate("async () => { const { economie } = await import('/economie.js'); economie.nuit(false); economie.nuit(true); }")
    print("  la nuit suivante      :", economie(page))
    page.evaluate("async () => { const { economie } = await import('/economie.js'); economie.nuit(false); }")
    print("  le matin              :", economie(page), "| HAPPY :", j.CONFIG["effets_reduits"])

    print("=== 5) Mes IA : une déconnexion propre, après confirmation")
    j.definir_cle_api("gsk_cle_de_test_0123456789"); j.CONFIG["passerelle_connectes"] = {"mistral": True}
    SERVICES = "() => [...document.querySelectorAll('#mia-liste [data-a=deconnecter]')].map(b => b.closest('.mia-ligne').dataset.service)"
    page.evaluate("HAPPY.aller('mesia')"); time.sleep(.8)
    print("  tes IA                :", page.evaluate(SERVICES))
    page.click('[data-service=mistral] [data-a=deconnecter]')
    print("  question              :", page.inner_text('[data-service=mistral] .bv-intro'))
    page.click('[data-service=mistral] [data-a=non]')
    print("  garder                :", page.evaluate(SERVICES), "| clé :", bool(COFFRE.get("mistral")))
    page.click('[data-service=mistral] [data-a=deconnecter]'); page.click('[data-service=mistral] [data-a=oui]'); time.sleep(.8)
    print("  déconnecter           :", page.evaluate(SERVICES), "| clé :", bool(COFFRE.get("mistral")), "|", page.inner_text("#mia-msg"))
    page.click('[data-service=groq] [data-a=deconnecter]')
    print("  la dernière           :", page.inner_text('[data-service=groq] .bv-intro'))
    page.click('[data-service=groq] [data-a=oui]'); time.sleep(.8)
    print("  après                 :", page.evaluate(SERVICES), "| clé :", bool(j.CONFIG["cle_api_groq"]), "| moteur :", j.client_ia is not None)

    print("=== 6) accessibilité : chaque champ, menu et bouton a un nom")
    for p in ("memoire", "revision", "atelier", "projets", "applis", "mcp", "docteur", "diagnostic", "reglages"):
        page.evaluate(f"HAPPY.aller('{p}')"); time.sleep(.4)
    print("  sans nom              :", page.evaluate(SANS_NOM))
    print("  exemple               :", page.evaluate("document.querySelector('#v-reduit').getAttribute('aria-labelledby').split(' ').map(i => document.getElementById(i).textContent.trim()).join(', ')"))
    print("  erreurs dans la page  :", ERREURS)
    nav.close()
sys.stdout.flush()
os._exit(0)
