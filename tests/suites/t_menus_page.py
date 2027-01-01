import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# Le menu en quatre zones : les pages réunies (Entretien, Mes IA, Équipe) gardent toutes leurs commandes, à un clic ou un Ctrl+K,
# et Docteur PC, IA maison et le navigateur envoient toujours leurs demandes à HAPPY. Les réponses sont fixées ici.
# Suite ignorée si playwright manque (voir tests/suites.json) ou si aucun navigateur n'est trouvé.
import sys, os, json, time
os.environ["HOME"] = os.path.abspath("home_menus_%d" % int(time.time())); os.makedirs(os.environ["HOME"], exist_ok=True)
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE)
from playwright.sync_api import sync_playwright
from page_test import SANS_NOM, ouvrir, page_prete
import happy_serveur as S

serveur, url = S.lancer_serveur()
ERREURS, RECU = [], []


def repondre(route):
    q = route.request
    if q.method != "POST":
        return route.continue_()
    RECU.append((q.url.split("/api/")[-1].split("?")[0], json.loads(q.post_data or "{}")))
    route.fulfill(json={"ok": True, "message": "Bien reçu."})


with sync_playwright() as pw:
    nav = ouvrir(pw)
    page = page_prete(nav, url, 1440, 900, ERREURS)
    actif = lambda: page.evaluate("() => [document.querySelector('.page.actif').id.slice(2), document.querySelector('.nav button.actif')?.dataset.page, document.querySelector('#sous-nav [aria-current]')?.textContent || null]")

    print("=== 1) le menu : quatre zones, douze entrées")
    page.evaluate("HAPPY.coque.allerA('travail'); HAPPY.aller('agenda')")
    print("  ", page.evaluate("""() => { const z = []; for (const e of document.querySelectorAll('.nav > *, .nav .section')) { if (!e.offsetWidth) continue;
        if (e.matches('button[data-page]')) z.push(e.dataset.page); else if (e.textContent.trim() && !e.querySelector('button')) z.push('— ' + e.textContent.trim()); } return [...new Set(z)]; }"""))
    print("   page simple, pas d'onglets :", page.locator("#sous-nav").is_hidden())

    print("=== 2) chaque vue s'ouvre d'un clic, et l'entrée du menu reste allumée")
    for entree in ("equipe", "mesia", "docteur"):
        page.click(f'.nav button[data-page="{entree}"]')
        for nom in page.locator("#sous-nav button").all_inner_texts():
            page.locator("#sous-nav button", has_text=nom).first.click(); print("  ", nom, "->", actif())
    page.evaluate("HAPPY.aller('suivi')"); print("   l'ancien nom « suivi » :", actif()[0])

    print("=== 3) Ctrl+K trouve les vues rangées")
    for nom in ("Docteur PC", "Diagnostic", "Console", "IA maison", "Navigateur Edge"):
        page.evaluate("HAPPY.aller('agenda')"); page.keyboard.press("Control+k"); page.keyboard.type(nom); page.wait_for_timeout(250); page.keyboard.press("Enter"); page.wait_for_timeout(250)
        print("  ", nom, "->", actif()[0])

    print("=== 4) la pastille de mise à jour se voit dans le menu et sur Diagnostic")
    page.evaluate("HAPPY.aller('docteur')")
    print("   sans mise à jour :", page.locator("#nav-maj").is_visible(), page.locator("#sous-nav .maj").count())
    def avec_maj(route):
        d = route.fetch().json(); d["maj"] = {**(d.get("maj") or {}), "etat": "disponible", "version": "99.0", "installable": True}; route.fulfill(json=d)
    page.route("**/api/diagnostic", avec_maj); page.evaluate("HAPPY.aller('diagnostic')"); page.wait_for_selector("#sous-nav .maj")
    print("   mise à jour prête :", page.locator("#nav-maj").is_visible(), page.locator("#sous-nav .maj").inner_text()); page.unroute("**/api/diagnostic")

    print("=== 5) un onglet de Réglages qui a déménagé ne laisse pas la page vide")
    page.evaluate("localStorage.setItem('jarvis_rg', 'happyia'); HAPPY.aller('reglages')"); page.wait_for_timeout(300)
    print("   onglet ouvert :", page.evaluate("() => document.querySelector('.rg-vol.actif')?.dataset.rg"))

    print("=== 6) les commandes sont là, et elles parlent à HAPPY")
    compte = lambda s: page.locator(s).count()
    print("   Docteur PC :", compte("#p-docteur button[id]"), "| IA maison :", compte("#p-maison button[id]"), "| navigateur :", compte("#p-agent button[id]"), "| moteur IA :", compte("#mia-moteur #v-cle, #mia-moteur #v-modele, #mia-moteur #v-ia-principale"))
    print("   identifiants en double :", page.evaluate("() => { const n = {}; document.querySelectorAll('[id]').forEach(e => n[e.id] = (n[e.id] || 0) + 1); return Object.keys(n).filter(i => n[i] > 1); }"), "| sans nom :", page.evaluate(SANS_NOM))
    print("  erreurs dans la page :", ERREURS)                                      # avant les réponses de test, qui sont volontairement vides
    page.route("**/api/**", repondre)
    page.on("dialog", lambda d: d.accept())
    for vue, bouton in (("docteur", "#dr-scanner"), ("docteur", "#dr-analyser"), ("maison", "#mo-synthetiser"), ("maison", "#mo-entrainer"), ("agent", "#na-invisible")):
        page.evaluate("v => HAPPY.aller(v)", vue); page.wait_for_timeout(500); RECU.clear()
        page.evaluate("s => { const b = document.querySelector(s); b.disabled = false; b.click(); }", bouton); page.wait_for_timeout(400)
        print("  ", vue, bouton, "->", [r for r in RECU if bouton == "#dr-scanner" or r[1].get("cle") != "direct"][:1])      # « direct » : la mesure que la page reprend seule, à intervalles

    print("=== 7) fenêtre étroite : Docteur PC ne se chevauche pas")
    page.unroute("**/api/**")
    for l, h in ((1440, 900), (1024, 680)):
        page.set_viewport_size({"width": l, "height": h}); page.evaluate("HAPPY.aller('docteur')"); page.wait_for_timeout(500)
        print("  %d de large, cadres qui se chevauchent ou débordent :" % l, page.evaluate("""() => { const c = [...document.querySelectorAll('#p-docteur .dr-col, #p-docteur .dr-cote')].filter(e => e.offsetWidth).map(e => [e, e.getBoundingClientRect()]);
            return c.filter(([a, r]) => a.scrollWidth > a.clientWidth + 1 || c.some(([b, s]) => a !== b && !a.contains(b) && !b.contains(a) && r.left < s.right - 1 && s.left < r.right - 1 && r.top < s.bottom - 1 && s.top < r.bottom - 1)).map(([a]) => a.className); }"""))
    nav.close()
os._exit(0)
