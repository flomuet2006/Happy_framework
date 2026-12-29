import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# Le point dans la vraie page : la scène s'ouvre, le noyau prend la forme du sujet, le panneau s'allume, l'orange et ses boutons, la fermeture.
import os, shutil, sys
os.environ["HOME"] = os.path.abspath("home_point_page"); shutil.rmtree(os.environ["HOME"], ignore_errors=True); os.makedirs(os.environ["HOME"])
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE", "JARVIS_SANS_RESEAU"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE); sys.path.insert(0, os.path.join(RACINE, "tests", "outils"))
from playwright.sync_api import sync_playwright
from page_test import ouvrir, page_prete
import happy as j
import happy_point as P
import happy_serveur as SRV

VU = []
_regler = P.regler
P.regler = lambda cle, valeur=None: (VU.append(cle), _regler(cle, valeur))[1]
SUJETS = [dict(cle="journee", titre="Ta journée", chiffre="2", unite="cours", sous="aujourd'hui", souci="", lignes=[["8h10", "Maths · B204"]], forme=dict(debut=420, fin=1200, maintenant=450, blocs=[[490, 545, "cours"], [810, 920, "agenda"]])),
          dict(cle="rappels", titre="Tes rappels", chiffre="2", unite="rappels", sous="dans les sept jours", souci="", lignes=[["aujourd'hui à 15h40", "Boire de l'eau"], ["demain à 9h", "Appeler le dentiste"]], forme=dict(nombre=2)),
          dict(cle="devoirs", titre="Tes devoirs", chiffre="0", unite="devoir", sous="dans les sept jours", souci="", lignes=[], forme=dict(feuilles=[])),
          dict(cle="meteo", titre="Météo", chiffre="7", unite="°C", sous="<b>Lyon</b>", souci="", lignes=[["Ciel", "Clair"]], forme=dict(lat=45.76, lon=5.84)),
          dict(cle="pc", titre="Ton PC", chiffre="18", unite="%", sous="processeur", souci="", lignes=[["Disque", "71 %"]], forme=dict(niveaux=[18, 54, 71])),
          dict(cle="github", titre="Ton GitHub", chiffre="9", unite="modifications", sous="en sept jours", souci="Tests en échec", lignes=[["carnet", "tests en échec"]], forme=dict(jours=[[0, 2, 0, 4, 3, 0, 0]]))]
dit = lambda t: dict(duree=1, mots=P.minuter(t, "", 0.3), colle=" ")
with sync_playwright() as pw:
    nav = ouvrir(pw); erreurs = []; _s, url = SRV.lancer_serveur()
    p = page_prete(nav, url, 1280, 800, erreurs); p.set_default_timeout(20_000)
    p.evaluate("import('/point.js').then(m => { window.PT = m; })"); p.wait_for_function("window.PT")
    etat = lambda: p.evaluate("""() => { const o = document.querySelector('#cq-point'); return [PT._scene().nom, [...o.querySelectorAll('.pt-panneau.on h4 span')].map(e => e.textContent), o.classList.contains('souci'),
      !!o.querySelector('.pt-lien.trace path').getAttribute('d')]; }""")
    print("=== 1) la scène s'ouvre")
    P._evt("ouvrir", id=7); p.wait_for_selector("#cq-point"); p.wait_for_function("getComputedStyle(document.querySelector('#cq-noyau')).opacity === '0'")
    print("HAPPY le sait :", VU, "| la saisie reste :", p.is_visible("#cq-saisie"))
    P._evt("dire", **dit("Bonjour Flo. Voici où tu en es.")); P._evt("sujets", sujets=SUJETS); p.wait_for_selector(".pt-panneau")
    print("panneaux :", p.locator(".pt-col.g .pt-panneau").count(), "à gauche,", p.locator(".pt-col.d .pt-panneau").count(), "à droite")
    print("=== 2) chaque sujet a sa forme, son panneau, son trait")
    for n, s in enumerate(SUJETS):
        P._evt("sujet", n=n, boutons=[], **dit(f"Phrase {n} du point.")); p.wait_for_function("n => document.querySelector('.pt-panneau.on')?.dataset.n == n", arg=n)
        p.wait_for_function("document.querySelectorAll('.pt-dit span:not(.dit)').length === 0"); p.wait_for_function("t => document.querySelector('.pt-grand b').textContent === t", arg=s["chiffre"])
        print(etat(), "|", p.inner_text(".pt-grand").split(), "|", p.inner_text(".pt-dit"))
    print("aucun code dans les données :", p.locator("#cq-point .pt-chiffre b b, #cq-point small b").count() == 0)
    print("les points bougent vraiment d'une forme à l'autre :", p.evaluate("""() => { const s = PT._scene(), g = s.points.geometry, a = g.attributes.aVers.array.slice(0, 300); s.devenir('pc', { niveaux: [10, 90, 50] });
      const b = g.attributes.aVers.array; let n = 0; for (let i = 0; i < 300; i++) n += Math.abs(a[i] - b[i]) > .01; return [n > 200, s.m < 1, b.every(Number.isFinite)]; }"""))
    print("=== 3) un souci : tout passe à l'orange")
    P._evt("alerte", n=5, boutons=[dict(nom="Corrige", phrase="Oui, corrige les erreurs"), dict(nom="Montre l'erreur", phrase="Montre-moi l'erreur")], **dit("Mais des tests échouent sur carnet. Je corrige ?"))
    p.wait_for_selector(".pt-boutons button"); print(etat(), "|", p.inner_text(".pt-grand b"), "|", p.locator(".pt-boutons button").all_inner_texts())
    p.wait_for_function("PT._scene().souci > .9"); print("orange jusque dans le noyau : True"); P._evt("fin", fini=True, question=True)
    p.evaluate("window.DITS = []; const f0 = window.fetch; window.fetch = (u, o) => { if (/corrige les erreurs/.test(o?.body || '')) DITS.push(1); return f0(u, o); }")
    p.click(".pt-boutons .primaire"); p.wait_for_function("DITS.length === 1"); print("le bouton envoie ta réponse, une fois :", p.evaluate("DITS.length"))
    p.wait_for_selector("#cq-point", state="detached"); print("puis le point s'efface, le noyau revient :", p.evaluate("!document.body.classList.contains('cq-point')"))
    print("=== 4) fermer, et les fenêtres trop petites")
    VU.clear(); P._evt("ouvrir", id=8); p.wait_for_selector("#cq-point"); p.keyboard.press("Escape"); p.wait_for_selector("#cq-point", state="detached"); p.wait_for_timeout(200); print("Échap :", VU)
    VU.clear(); P._evt("ouvrir", id=9); p.wait_for_selector("#cq-point"); P._evt("fin", fini=False, question=False); p.wait_for_selector("#cq-point", state="detached"); print("coupé par la voix : fermé")
    for l, h in ((940, 560), (1920, 1080)):
        p.set_viewport_size({"width": l, "height": h}); P._evt("ouvrir", id=10); p.wait_for_selector("#cq-point"); P._evt("sujets", sujets=SUJETS); P._evt("alerte", n=5, boutons=[dict(nom="Corrige", phrase="Oui")], **dit("Mais des tests échouent sur carnet. Je corrige ?"))
        p.wait_for_selector(".pt-boutons button"); p.wait_for_timeout(700)
        print(l, "x", h, ": les boutons restent au-dessus de la saisie :", p.evaluate("document.querySelector('.pt-boutons').getBoundingClientRect().bottom <= document.querySelector('#cq-saisie').getBoundingClientRect().top"),
              "| rien ne dépasse :", p.evaluate("document.documentElement.scrollWidth <= innerWidth"))
        P._evt("fermer"); p.wait_for_selector("#cq-point", state="detached")
    VU.clear(); p.set_viewport_size({"width": 700, "height": 500}); P._evt("ouvrir", id=11); p.wait_for_timeout(600); print("trop petite :", VU, p.locator("#cq-point").count())
    print("erreurs de la page :", erreurs)
os._exit(0)
