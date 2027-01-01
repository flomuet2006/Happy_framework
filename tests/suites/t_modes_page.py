import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# 10.2 : les modes de vie dans la vraie page du PC et sur le téléphone : ambiance, écran d'accueil, passage animé, réglages, et le
# dernier mode retrouvé à l'ouverture. Ce que chaque mode change dans le comportement de HAPPY est vérifié par t_modes.
# Suite ignorée si playwright, numpy ou Pillow manque (voir tests/suites.json) ou si aucun navigateur n'est trouvé.
import sys, os, json, time, socket, datetime as dt
os.environ["HOME"] = os.path.abspath("home_modes_page_%d" % int(time.time())); os.makedirs(os.environ["HOME"], exist_ok=True)
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE)
from playwright.sync_api import sync_playwright
from contraste_ecran import mesurer
from page_test import attendre_pret, ouvrir, page_prete
import happy as j
import happy_mobile as M
import happy_outils as O
import happy_serveur as S

ORDRE = ("perso", "travail", "concentration", "silence", "nuit")
hier, demain = ((dt.date.today() + dt.timedelta(days=n)).isoformat() for n in (-1, 1))
for tache in (("Ranger", None, "basse"), ("Facture", hier, "normale"), ("Contrôle", demain, "normale"), ("Exposé", demain, "haute")):
    O.ajouter_tache(*tache)
serveur, url = S.lancer_serveur()
ERREURS = []
AMBIANCE = """() => { const h = document.documentElement, s = getComputedStyle(h);
  return [h.dataset.vie, h.dataset.mode, h.hasAttribute("data-calme") ? "calme" : "vif", s.getPropertyValue("--sans").split(",")[0].replace(/"/g, "").trim(),
    s.getPropertyValue("--accent").trim(), "voile " + s.getPropertyValue("--vie-voile").trim()].join(" | "); }"""
VISIBLES = """blocs => blocs.filter(s => { const e = document.querySelector(s); return e && e.checkVisibility({ opacityProperty: true, visibilityProperty: true }) && e.getBoundingClientRect().height > 8; })"""
JS_REGLER = """([cle, valeur]) => { const c = document.querySelector(`#mv-zone [data-cle="${cle}"]`); if (c.type === "checkbox") c.click(); else { c.value = valeur; }
  c.dispatchEvent(new Event("input", { bubbles: true })); if (c.type !== "checkbox") c.dispatchEvent(new Event("change", { bubbles: true })); }"""


def attendre(page, condition):               # (la page du téléphone interdit le code venu d'une chaîne : wait_for_function n'y marche pas)
    fin = time.time() + 15
    while not page.evaluate(f"!!({condition})"):
        assert time.time() < fin, "jamais vrai : " + condition
        time.sleep(.05)


def choisir(page, mode):
    """Par le menu des modes, comme avec la souris ; puis on laisse finir le passage animé."""
    page.click("#cq-mode"); page.click(f"#cq-modes button[data-mode={mode}]:not([data-min])")
    attendre(page, f"document.documentElement.dataset.vie === '{mode}' && !document.documentElement.dataset.passage")
    time.sleep(.9)


with sync_playwright() as pw:
    nav = ouvrir(pw)
    page = page_prete(nav, url, erreurs=ERREURS)
    page.evaluate("HAPPY.coque.allerA('repos')")

    print("=== 1) PC : une ambiance et un écran d'accueil par mode")
    BLOCS = ["#cq-salut", "#cq-avant", "#cq-focus", "#cq-ecrire", "#cq-nuit", ".cq-widgets", ".cq-dock", "#cq-heure"]
    for mode in ORDRE:
        choisir(page, mode)
        print(f"  {page.evaluate(AMBIANCE)}")
        print("     à l'écran :", " ".join(page.evaluate(VISIBLES, BLOCS)), "| tâches :", page.evaluate("""() => [...document.querySelectorAll(document.documentElement.dataset.vie === "concentration" ? "#cq-f-tache" : "#cq-a-liste li > span")]
            .filter(e => e.checkVisibility()).map(e => e.textContent)"""))

    print("=== 2) PC : le passage d'un mode à l'autre")
    PASSAGE = """async ([mode, minutes]) => { HAPPY.api("modes", { mode, minutes }).then(r => HappyModes.recevoir(r)); const vus = new Set(), fin = performance.now() + 1500;
        while (performance.now() < fin) { if (document.documentElement.dataset.passage) vus.add(document.documentElement.dataset.passage); await new Promise(r => setTimeout(r, 20)); }
        return [[...vus], document.documentElement.dataset.vie]; }"""
    print("  animé :", page.evaluate(PASSAGE, ["travail", 0]))
    page.emulate_media(reduced_motion="reduce")
    print("  Windows demande moins d'animations :", page.evaluate(PASSAGE, ["silence", 0]))
    page.emulate_media(reduced_motion="no-preference")
    print("  petits sons (force) :", {m: page.evaluate("""m => { const e = HappyModes.etat, x = e.modes.find(y => y.id === m); HappyModes.recevoir({ ...e, actuel: m, valeurs: x.reglages });
        const f = (s, t) => { const r = HappyModes.timbre(s, t); return r ? +r.force.toFixed(2) : "aucun"; }; return [f("envoi"), f("ecoute"), "minuteur " + f("minuteur", true)]; }""", m) for m in ORDRE})

    print("=== 3) PC : les boutons de l'écran d'accueil")
    choisir(page, "concentration")
    premiere = page.inner_text("#cq-f-tache")
    page.click("#cq-f-actions [data-avant=autre]"); print("  une autre tâche :", premiere, "->", page.inner_text("#cq-f-tache"))
    page.click("#cq-f-actions [data-avant='25']"); attendre(page, "/^2[45]:/.test(document.querySelector('#cq-f-reste').textContent)")
    print("  25 minutes : le temps s'affiche | mode :", j._modes.actuel(), "| retour prévu :", j._modes._minuterie["retour"])
    faite = page.inner_text("#cq-f-tache")
    page.click("#cq-f-actions [data-avant=fait]"); attendre(page, f"document.querySelector('#cq-f-tache').textContent !== {json.dumps(faite)}")
    print("  c'est fait :", faite, "| cochée :", [t["texte"] for t in S.CTRL.agenda_donnees()["taches"] if t["fait"]], "| ensuite :", page.inner_text("#cq-f-tache"))
    page.click("#cq-f-actions [data-avant=fin]"); attendre(page, "document.documentElement.dataset.vie === 'perso'")
    print("  arrêter : mode", j._modes.actuel())

    print("=== 4) PC : Réglages › Modes")
    choisir(page, "travail")
    page.click("#cq-mode"); page.click("#cq-modes-regler"); attendre(page, "document.querySelector('#mv-zone .mv-choix button')?.checkVisibility()")
    print("  ouvert sur :", page.evaluate("document.querySelector('#mv-zone [aria-pressed=true]').dataset.vu"), "| réglages :", page.evaluate("[...document.querySelectorAll('#mv-zone .mv-l:not([hidden])')].map(l => l.dataset.l).join(' ')"))
    page.evaluate(JS_REGLER, ["luminosite", "80"]); page.evaluate(JS_REGLER, ["couleur", "vert"]); page.evaluate(JS_REGLER, ["sons", ""])
    attendre(page, "HappyModes.etat.valeurs.sons === false && HappyModes.etat.valeurs.couleur === 'vert' && HappyModes.etat.valeurs.luminosite === 80"); time.sleep(.3)
    print("  gardés :", j.CONFIG["modes_reglages"], "|", page.evaluate(AMBIANCE))
    page.click("#mv-zone [data-vu=nuit]")
    print("  Nuit, sans y passer :", page.inner_text("#mv-zone .mv-tete p"), "| volume", page.evaluate("document.querySelector('#mv-zone [data-cle=volume]').value"), "| mode en cours :", j._modes.actuel())
    page.click("#mv-zone [data-vu=travail]"); page.click("#mv-zone [data-mv=origine]"); attendre(page, "HappyModes.etat.valeurs.couleur === 'mode'"); time.sleep(.3)
    print("  réglages d'origine :", j.CONFIG["modes_reglages"], "|", page.evaluate(AMBIANCE))
    print("  choisir un thème pendant ce mode : il le garde :", page.evaluate("""async () => { HAPPY.reglages("general"); await new Promise(r => setTimeout(r, 400)); document.querySelector("#themes [data-t=violet]").click();
        await new Promise(r => setTimeout(r, 900)); return HappyModes.etat.valeurs.couleur; }"""), page.evaluate(AMBIANCE).split(" | ")[4] == page.evaluate("JarvisPalette.palette('violet', 'sombre').accent"))
    j._modes.remettre_origine("travail"); page.evaluate("HAPPY.api('theme', { nom: 'stark' })")

    print("=== 5) PC : le dernier mode est retrouvé, la nuit reste sombre")
    page.evaluate("HAPPY.api('theme', { mode: 'clair' })"); choisir(page, "nuit")
    page.reload(); attendre_pret(page)
    print("  rouvert :", page.evaluate(AMBIANCE), "| ton choix :", j.CONFIG["theme_mode"])
    page.evaluate("HAPPY.coque.allerA('repos')"); choisir(page, "silence")
    print("  en quittant la nuit :", page.evaluate(AMBIANCE))
    page.fill("#cq-e-champ", "bonjour"); page.press("#cq-e-champ", "Enter"); time.sleep(.6)
    print("  Silence, écrire :", page.evaluate("[document.body.dataset.cq, [...document.querySelectorAll('#cq-fil .toi')].map(e => e.textContent)]"))

    print("=== 6) PC : textes trop pâles, sur l'image réelle")
    for mode, lumiere in (("travail", "clair"), ("concentration", "sombre"), ("silence", "clair"), ("nuit", "sombre")):
        page.evaluate("HAPPY.coque.allerA('repos')"); page.evaluate("async m => HappyModes.recevoir(await HAPPY.api('modes', { mode: m }))", mode)
        page.evaluate("l => { if (document.querySelector('#v-mode').textContent !== (l === 'clair' ? 'Clair' : 'Sombre')) document.querySelector('#v-mode').click(); }", lumiere); time.sleep(2)
        accueil = mesurer(page); page.evaluate("HAPPY.coque.allerA('travail'); HAPPY.reglages('modes', '#rg-modes')"); time.sleep(1)
        print(f"  {mode:13} {lumiere:6} : accueil", accueil[1], "| réglages", mesurer(page)[1])
    print("  erreurs dans la page :", ERREURS)
    page.close()

    print("=== 7) le téléphone")
    j._modes.choisir("perso")
    k = socket.socket(); k.bind(("127.0.0.1", 0)); j.CONFIG["telephone_port"] = k.getsockname()[1]; k.close()
    T = M.Telephone(S.CTRL); T.demarrer()
    jeton = T.appairer(T.nouveau_code()["brut"], "Téléphone de test", "127.0.0.1", "test")["jeton"]
    cx = nav.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True, service_workers="block")
    cx.add_init_script(f"if (!localStorage.jarvis_jeton) {{ localStorage.jarvis_jeton = '{jeton}'; localStorage.happy_apparence_tel = 'clair'; }}")
    tel = cx.new_page(); tel.set_default_timeout(30_000); tel.on("pageerror", lambda e: ERREURS.append(str(e).split("\n")[0]))
    pret = "window.HAPPY_M && HappyModes.etat.modes.length && !document.querySelector('#demarrage-happy')"
    tel.goto(f"http://127.0.0.1:{j.CONFIG['telephone_port']}/"); attendre(tel, pret)
    BLOCS = ["#hb-salut", "#hb-tele", "#hb-avant", "#hb-focus", "#hb-nuit", ".bento"]
    for mode in ORDRE:
        if mode != "perso":
            tel.tap("#hb-mode"); time.sleep(.5); tel.tap(f"#hb-modes button[data-mode={mode}]:not([data-min])")
        attendre(tel, f"document.documentElement.dataset.vie === '{mode}' && !document.documentElement.dataset.passage"); time.sleep(5.2 if mode == "nuit" else 1.2)     # la liste du soir arrive au relevé suivant (toutes les 5 s)
        n, pales = mesurer(tel)
        print(f"  {tel.evaluate(AMBIANCE.replace('getComputedStyle(h)', 'getComputedStyle(document.body)'))} | PC : {j._modes.actuel()}")
        print("     à l'écran :", " ".join(tel.evaluate(VISIBLES, BLOCS)), "| voix :", tel.evaluate("HappyModes.etat.modes.find(m => m.id === HappyModes.etat.actuel).reglages.voix !== false ? 'oui' : 'par écrit'"), "| trop pâles :", pales)
    tel.evaluate("addEventListener('DOMContentLoaded', () => 0)")
    cx.add_init_script("document.addEventListener('DOMContentLoaded', () => { const h = document.documentElement; window.__premiere = [h.dataset.vie, h.dataset.mode, h.hasAttribute('data-voile')]; })")
    tel.reload(); attendre(tel, "window.__premiere")
    print("  rouvert la nuit, dès la première image :", tel.evaluate("__premiere"))
    attendre(tel, pret); time.sleep(.5)
    tel.evaluate("HAPPY_M.changerMode({ action: 'regler', mode: 'nuit', cle: 'luminosite', valeur: 60 })"); attendre(tel, "HappyModes.etat.valeurs.luminosite === 60"); time.sleep(.6)
    print("  luminosité à 60 % depuis le téléphone :", j.CONFIG["modes_reglages"], "| trop pâles :", mesurer(tel)[1])
    print("  erreurs :", ERREURS)
    T.arreter(); nav.close()
print("fini")
sys.stdout.flush()
os._exit(0)
