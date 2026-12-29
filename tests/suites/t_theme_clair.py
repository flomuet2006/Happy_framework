import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# 10.2 : le thème clair « Brume » et les thèmes sombres se lisent partout, avec ou sans contraste renforcé, même quand un mode
# de vie assombrit la fenêtre ; ton choix est gardé au redémarrage ; chaque page est mesurée sur son image réelle.
# Suite ignorée si playwright, numpy ou Pillow manque (voir tests/suites.json) ou si aucun navigateur n'est trouvé.
import sys, os, re, time, urllib.request
os.environ["HOME"] = os.path.abspath("home_clair_%d" % int(time.time())); os.makedirs(os.environ["HOME"], exist_ok=True)
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE)
from playwright.sync_api import sync_playwright
from contraste_ecran import mesurer
from page_test import attendre_pret, ouvrir, page_prete
import happy as j
import happy_mobile as M
import happy_serveur as S

serveur, url = S.lancer_serveur()
ERREURS = []
lire = lambda *chemin: open(os.path.join(RACINE, "web", *chemin), encoding="utf-8").read()
# Le contraste le plus faible entre chaque couleur de texte et chaque surface, la fenêtre assombrie de `v` (0 à 1).
PLUS_FAIBLE = """const P = JarvisPalette, faible = (t, v = 0) => Math.min(...["text", "soft", "muted", "accent", "gold", "amber"].flatMap(c =>
    ["bg", "bg2", "card", "card2"].map(f => P.contraste(P.melange(t[c], "#000000", v), P.melange(t[f], "#000000", v)))));"""

with sync_playwright() as pw:
    nav = ouvrir(pw)
    page = page_prete(nav, url, erreurs=ERREURS)

    print("=== 1) chaque couleur de texte sur chaque surface : 4,5 pour 1 au moins, 7 en contraste renforcé")
    print("  les 16 thèmes  :", page.evaluate("() => { " + PLUS_FAIBLE + """
        return ["clair", "sombre"].flatMap(l => [false, true].map(fort => `${l}${fort ? " renforcé" : ""} : ` + (P.ORDRE.filter(n => faible(P.palette(n, l, null, fort)) < (fort ? 7 : 4.5)).join(" ") || "tous lisibles"))); }"""),
          "| thèmes :", page.evaluate("JarvisPalette.ORDRE.length"))
    print("  les ambiances des modes et les 16 thèmes, de 100 à 60 % de luminosité :", page.evaluate("() => { " + PLUS_FAIBLE + """ const rates = [];
        const essai = (theme, actuel, couleur) => { for (const l of ["clair", "sombre"]) for (const fort of [false, true]) for (const luminosite of [100, 80, 60])
          if (faible(HappyModes.palette(theme, l, fort, { actuel, valeurs: { couleur, luminosite } }), 1 - luminosite / 100) < 4.5) rates.push([theme, actuel, l, fort, luminosite].join(" ")); };
        for (const actuel of ["travail", "concentration", "silence", "nuit"]) essai("stark", actuel, "mode");
        for (const theme of P.ORDRE) essai(theme, "perso", "mienne");
        return rates; }""") or "toutes lisibles")
    print("  ni blanc pur, ni noir pur, les mêmes surfaces pour tous :", page.evaluate("""() => { const P = JarvisPalette, t = P.ORDRE.map(n => P.palette(n, "clair"));
        return [t.every(x => ["bg", "bg2", "card", "card2"].every(k => P.contraste(x[k], "#ffffff") > 1.02)), t.every(x => P.contraste(x.text, "#000000") > 1.2), new Set(t.map(x => x.bg)).size]; }"""))

    print("=== 2) ton choix est gardé")
    ETAT = """() => { const s = getComputedStyle(document.documentElement); return [document.documentElement.dataset.mode, s.getPropertyValue("--accent").trim() === JarvisPalette.palette("vert", "clair", null, true).accent]; }"""
    page.evaluate("async () => { await HAPPY.api('theme', { nom: 'vert', mode: 'clair', contraste: true }); }")
    page.reload(); attendre_pret(page)
    print("  après un redémarrage : clair, couleur et contraste renforcé :", page.evaluate(ETAT))
    print("  l'écran de démarrage est clair dès la première image :", 'data-mode="clair"' in urllib.request.urlopen(url).read().decode("utf-8")[:400])
    demarrage = re.search(r"async function demarrer\(\).*?window\.HAPPY\.pret = true", lire("app.js"), re.S).group(0)
    print("  informations lues au démarrage mais jamais envoyées par HAPPY :", sorted(set(re.findall(r"\betat\.(\w+)", demarrage)) - set(S.CTRL.photo())))
    page.evaluate("async () => { await HAPPY.api('theme', { nom: 'stark', mode: 'clair', contraste: false }); }")
    page.reload(); attendre_pret(page)

    print("=== 3) les fichiers des deux pages sont tous là")
    liens = lambda t: [x.lstrip("/") for x in re.findall(r'<(?:link|script)[^>]*?(?:href|src)="(/?[\w./-]+\.(?:css|js))"', t)]
    print("  PC        :", len(liens(lire("index.html"))) > 10, [f for f in liens(lire("index.html")) if not os.path.exists(os.path.join(RACINE, "web", f))])
    statiques = {k: os.path.normpath(os.path.join(RACINE, "web", "m", v)) for k, v in M.STATIQUES.items()}
    print("  téléphone :", len(statiques) > 20, "| fichiers absents :", [k for k, f in statiques.items() if not os.path.exists(f) and "/langues/" not in k],      # (les langues à venir)
          "| liés mais non servis :", [f for f in liens(lire("m", "index.html")) if "/" + f not in statiques],
          "| hors ligne mais non servis :", [f for f in re.findall(r'"(/[\w./-]+\.\w+)"', re.search(r"COQUILLE = \[.*?\]", lire("m", "sw.js"), re.S).group(0)) if f not in statiques])

    print("=== 4) chaque page, mesurée sur son image réelle")
    PAGES = page.evaluate("[...document.querySelectorAll('.nav button[data-page]')].map(b => b.dataset.page)")
    print("  pages du menu :", len(PAGES))
    PAGES += [v for v in page.evaluate("HAPPY.vues.flat().map(([p]) => p)") if v not in PAGES]        # les vues rangées dans une entrée
    for lumiere, vues in (("clair", ["repos", "conversation", *PAGES]), ("sombre", ["repos", "conversation", "agenda", "atelier", "reglages"])):
        page.evaluate("l => { if (document.documentElement.dataset.mode !== l) document.querySelector('#v-mode').click(); }", lumiere)
        total, defauts = 0, []
        for v in vues:
            page.evaluate("v => v === 'repos' || v === 'conversation' ? HAPPY.coque.allerA(v) : (HAPPY.coque.allerA('travail'), HAPPY.aller(v))", v)
            time.sleep(.8)
            if v == "equipe":                                                # la scène s'assemble d'abord
                page.wait_for_function("[...document.querySelectorAll('.eq-agent')].length === 6 && [...document.querySelectorAll('.eq-agent')].every(e => +e.style.opacity === 1)", polling=100, timeout=20_000)
            if v == "domotique":                                             # la caméra arrive : on mesure une fois les noms immobiles
                page.wait_for_function("(() => { const l = [...document.querySelectorAll('.ms-piece')], t = l.map(e => e.style.transform).join(), pareil = t === window._poses; window._poses = t; return l.length > 0 && pareil && l.every(e => +e.style.opacity === 1); })()", polling=300, timeout=20_000)
            page.evaluate("document.querySelectorAll('#toasts .toast, #cq-visage-propose').forEach(e => e.remove())")
            n, d = mesurer(page)
            total += n; defauts += [(v, *x) for x in d]
        print(f"  {lumiere:6} : {len(vues)} écrans, au moins 30 textes par écran :", total > 30 * len(vues), "| trop pâles :", defauts)
    print("  erreurs dans la page :", ERREURS)
    nav.close()
print("fini")
sys.stdout.flush()
os._exit(0)
