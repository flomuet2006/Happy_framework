import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# La page Réglages : tout est replié, chaque section s'ouvre avec ses commandes, et la recherche trouve la bonne avec les mots de tous les jours.
# Suite ignorée si playwright manque (voir tests/suites.json) ou si aucun navigateur n'est trouvé.
import sys, os, time
os.environ["HOME"] = os.path.abspath("home_reglages_%d" % int(time.time())); os.makedirs(os.environ["HOME"], exist_ok=True)
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE)
from playwright.sync_api import sync_playwright
from page_test import ouvrir, page_prete
import happy as j
import happy_serveur as S

serveur, url = S.lancer_serveur()
ERREURS = []
ONGLETS = ("general", "audio", "modes", "connexions", "telephone", "systeme")
# Ce que quelqu'un taperait, et la section qu'il doit voir
MOTS = {"micro": "micro", "Spotify": "spotify", "couleur": "couleurs", "mode sombre": "affichage", "mot de réveil": "appeler", "gmail": "mail", "mails": "mail",
        "éteindre": "routines", "HUD": "hud", "sauvegarde": "sauvegarde", "prix": "couts", "whisper": "transcription", "webcam": "gestes"}

with sync_playwright() as pw:
    nav = ouvrir(pw)
    page = page_prete(nav, url, 1440, 900, ERREURS)
    page.evaluate("HAPPY.coque.allerA('travail'); HAPPY.aller('reglages')"); page.wait_for_timeout(500)

    print("=== 1) des listes courtes, tout est replié")
    for o in ONGLETS:
        page.click(f".rg-onglets [data-rg={o}]")
        print(f"   {o:11}", page.evaluate("""() => { const v = document.querySelector('.rg-vol.actif'), c = document.querySelector('#p-reglages .rg-corps');
            return [v.dataset.rg, 'ouvertes : ' + v.querySelectorAll('.rg-pli[open]').length, 'tient à l\\'écran : ' + (c.scrollHeight <= c.clientHeight + 1)] }"""))

    print("=== 2) chaque section s'ouvre seule, dans la largeur, avec ses commandes")
    print("   sections :", page.locator(".rg-pli").count(), "| en défaut :", page.evaluate("""async () => { const r = [], c = document.querySelector('#p-reglages .rg-corps');
        for (const d of document.querySelectorAll('.rg-pli')) { HAPPY.reglages(d.closest('.rg-vol').dataset.rg, '#' + d.id); await new Promise(x => setTimeout(x, 30));
            if (!d.open || document.querySelectorAll('.rg-vol.actif .rg-pli[open]').length !== 1 || c.scrollWidth > c.clientWidth + 1 || !d.querySelector('.rg-dedans').innerText.trim()) r.push(d.id); }
        return r; }"""))
    print("   anciens onglets :", page.evaluate("""() => ['couts', 'evolution', 'inconnu'].map(o => { HAPPY.reglages(o);
        return [o, document.querySelector('.rg-vol.actif').dataset.rg, document.querySelector('.rg-vol.actif .rg-pli[open]')?.id || ''] })"""))

    print("=== 3) la recherche")
    for mot, section in MOTS.items():
        page.fill("#rg-cherche", mot)
        print(f"   {mot:14}", section, page.evaluate("s => document.querySelector('#rg-' + s).checkVisibility()", section), "| en tout :", page.locator(".rg-pli:not(.hors)").count() < 12)
    page.fill("#rg-cherche", "zzz"); print("   rien :", page.inner_text("#rg-rien"))
    page.press("#rg-cherche", "Escape"); print("   Échap :", repr(page.input_value("#rg-cherche")), page.locator("#p-reglages .hors").count(), page.locator("#p-reglages").is_visible())
    page.fill("#rg-cherche", "mise à jour"); page.click(".rg-lien[data-page=diagnostic]"); print("   rangé ailleurs :", page.evaluate("HAPPY.S.page"))

    print("=== 4) un réglage déplacé fonctionne toujours")
    page.evaluate("HAPPY.reglages('general', '#v-mode')"); avant = page.inner_text("#v-mode"); page.click("#v-mode"); page.wait_for_timeout(200)
    print("   apparence changée :", avant != page.inner_text("#v-mode"))
    page.evaluate("HAPPY.reglages('general', '#pe-coach')"); page.click("#pe-coach")
    for _ in range(100):                            # enregistré par HAPPY, pas par la page : un PC occupé met plus longtemps
        if j.CONFIG.get("personnalite_coach") is not None: break
        page.wait_for_timeout(100)
    print("   coach gardé par HAPPY :", j.CONFIG.get("personnalite_coach"))
    page.evaluate("HAPPY.reglages('audio')"); page.focus("#rg-micro > summary"); page.keyboard.press("Enter"); print("   au clavier :", page.evaluate("document.querySelector('#rg-micro').open"))
    print("=== 5) erreurs dans la page :", ERREURS)
sys.stdout.flush(); os._exit(0)
