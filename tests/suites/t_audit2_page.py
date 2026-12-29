import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# Audit n° 2, points 16, 22 et 23 : les boutons du Diagnostic, l'écran Repos et la page Applis, à 1280 px et à la taille minimale de la fenêtre.
import os, sys
from audit2 import preparer, verifie, fin
preparer("page", RACINE)
from playwright.sync_api import sync_playwright
from page_test import ouvrir, page_prete
import happy as j
import happy_serveur as S

RECT = """s => { const e = document.querySelector(s); if (!e) return null; const c = getComputedStyle(e), r = e.getBoundingClientRect();
  return (c.display === "none" || c.visibility === "hidden" || !r.width || !r.height) ? null : [Math.round(r.left), Math.round(r.top), Math.round(r.right), Math.round(r.bottom)]; }"""
PHOTOS = os.environ.get("PHOTOS")


def dedans(a, b):
    return bool(a and b) and a[0] >= b[0] - 1 and a[1] >= b[1] - 1 and a[2] <= b[2] + 1 and a[3] <= b[3] + 1


def croisent(a, b):
    return bool(a and b) and a[0] < b[2] - 1 and b[0] < a[2] - 1 and a[1] < b[3] - 1 and b[1] < a[3] - 1


def photo(page, nom):
    if PHOTOS:
        page.screenshot(path=f"{PHOTOS}/{nom}.jpg", type="jpeg", quality=70)


serveur, url = S.lancer_serveur()
with sync_playwright() as pw:
    nav, erreurs = ouvrir(pw), []
    page = page_prete(nav, url, 1280, 800, erreurs)
    print("=== n° 22) les boutons du Diagnostic sont entiers")
    for l, h in ((1280, 800), (1280, 720), (1110, 700), (1440, 900), (900, 620)):
        page.set_viewport_size({"width": l, "height": h}); page.evaluate("HAPPY.coque.allerA('travail'); HAPPY.aller('diagnostic')"); page.wait_for_timeout(500)
        carte = page.evaluate(RECT, "#p-diagnostic .dg-col")
        for b in ("dg-relancer", "dg-rapport", "dg-signaler", "dg-journal"):
            r = page.evaluate(RECT, "#" + b)
            verifie(f"{l} x {h} : #{b}", dedans(r, carte) and page.evaluate("i => { const e = document.getElementById(i); return e.scrollWidth <= e.clientWidth + 1; }", b), (r, carte))
        photo(page, f"diagnostic_{l}x{h}")

    print("=== n° 16) le bouton du mode sans échec")
    page.set_viewport_size({"width": 1280, "height": 800})
    j.SAFE_MODE_ACTIF = True
    page.evaluate("HAPPY.aller('agenda'); HAPPY.aller('diagnostic')")
    b = page.locator("#dg-liste button", has_text="Réactiver"); b.wait_for(); photo(page, "sans_echec")
    b.click(); page.wait_for_function("!document.querySelector('#dg-liste button')")
    verifie("un clic, et il disparaît", j.SAFE_MODE_ACTIF is False and "réactivées" in page.locator("#dg-msg").inner_text(), page.locator("#dg-msg").inner_text())

    print("=== n° 23) la petite fenêtre")
    for l, h in ((900, 620), (900, 600), (1000, 640), (1280, 800)):
        page.set_viewport_size({"width": l, "height": h}); page.evaluate("HAPPY.coque.allerA('repos')"); page.wait_for_timeout(1300)
        noyau, cartes = page.evaluate(RECT, "#cq-noyau"), page.evaluate("[...document.querySelectorAll('#cq-repos .cq-w')].map(e => { const r = e.getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom].map(Math.round); }).filter(r => r[2] > r[0])")
        verifie(f"{l} x {h}, Repos : le noyau est visible et aucune carte ne le cache", noyau and noyau[2] - noyau[0] >= 140 and cartes and not any(croisent(noyau, c) for c in cartes), (noyau, cartes))
        ecran = [0, 0, l, h]
        verifie(f"{l} x {h}, Repos : les cartes sont entières", all(dedans(c, ecran) and not croisent(c, page.evaluate(RECT, "#cq-repos .cq-dock")) for c in cartes), (cartes, page.evaluate(RECT, "#cq-repos .cq-dock")))
        verifie(f"{l} x {h}, Repos : le salut ne touche pas le noyau", not croisent(page.evaluate(RECT, ".cq-salut h1"), noyau), (page.evaluate(RECT, ".cq-salut h1"), noyau))
        photo(page, f"repos_{l}x{h}")
        page.evaluate("HAPPY.coque.allerA('travail'); HAPPY.aller('applis')"); page.wait_for_timeout(700)
        for s, mini in (("#ap-description", 40), ("#ap-creer", 20)):
            r = page.evaluate(RECT, s); vu = page.evaluate("s => { const e = document.querySelector(s), r = e.getBoundingClientRect(), p = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2); return !!p && (p === e || e.contains(p)); }", s)
            verifie(f"{l} x {h}, Applis : {s} se voit", vu and r and r[3] - r[1] >= mini and dedans(r, ecran), (r, vu))
        photo(page, f"applis_{l}x{h}")
    verifie("aucune erreur dans la page", not erreurs, erreurs)
fin()
