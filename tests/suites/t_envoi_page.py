import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# 10.2 : la barre d'un envoi sur GitHub, étape par étape, dans la vraie page du PC.
# Suite ignorée si playwright manque (voir tests/suites.json) ou si aucun navigateur n'est trouvé.
import sys, os, time
os.environ["HOME"] = os.path.abspath("home_envoi_page_%d" % int(time.time())); os.makedirs(os.environ["HOME"], exist_ok=True)
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE)
from playwright.sync_api import sync_playwright
from page_test import ouvrir, page_prete
import happy as j
import happy_registre
import happy_serveur as S

G = j._github
serveur, url = S.lancer_serveur()
ERREURS, DEPOT = [], "flo-dev/carnet"
PHOTOS = os.environ.get("ENVOI_PHOTOS")          # un dossier : garde une image de chaque étape
LIRE = """() => { const z = document.querySelector("#cq-envoi"); if (z.hidden) return "cachée";
  return z.dataset.etat + " | " + [...z.querySelectorAll("li")].map(l => l.textContent + (l.className ? " (" + l.className + ")" : "")).join(" > ") + " | " + z.querySelector("p").textContent + (z.querySelector("small").hidden ? "" : " | ligne : " + z.querySelector("small").textContent); }"""


def voir(page, nom):
    S.CTRL.publier("stats", **S.CTRL.stats())
    time.sleep(.7)
    print(f"   {nom} :", page.evaluate(LIRE))
    if PHOTOS:
        time.sleep(1)
        page.screenshot(path=os.path.join(PHOTOS, nom.replace(" ", "_") + ".png"))


with sync_playwright() as pw:
    page = page_prete(ouvrir(pw), url, 1280, 900, ERREURS)
    page.evaluate("HAPPY.coque.allerA('conversation')")
    print("=== 1) un envoi du début à la fin")
    voir(page, "aucun envoi")
    G._suivre_envoi(DEPOT, "preparation")
    voir(page, "preparation")
    G._suivre_envoi(DEPOT, "outils", detail="J'installe les outils de test de GitHub (une seule fois).")
    voir(page, "outils")
    G._suivre_envoi(DEPOT, "tests", fait=34, total=91, t_tests=time.time() - 170)
    voir(page, "tests")
    print("   barre des tests :", page.evaluate("document.querySelector('#cq-envoi li.ici b').style.width.slice(0, 4)"),
          "| conversation au-dessus :", page.evaluate("document.querySelector('#cq-fil').getBoundingClientRect().bottom <= document.querySelector('#cq-envoi').getBoundingClientRect().top"),
          "| Activité :", page.evaluate("document.querySelector('#cq-c-cours').textContent"))
    eco = lambda: page.evaluate("document.body.dataset.eco")
    print("   animations calmées pendant les tests :", eco())
    G._suivre_envoi(DEPOT, "tests", tests=G.ligne_tests(["t_tablette", "t_gant"], "", 0, 0)); voir(page, "deux echecs")
    G._suivre_envoi(DEPOT, "verification", tests=G.ligne_tests(["t_tablette", "t_gant"], "t_gant", 2, 7), detail="Je relance un par un les tests qui ont échoué, 30 minutes au plus.")
    voir(page, "second essai")
    print("   tout tient dans la barre :", page.evaluate("""() => { const z = document.querySelector("#cq-envoi"), b = z.getBoundingClientRect();
      return document.querySelector("#cq-fil").getBoundingClientRect().bottom <= b.top && [...z.querySelectorAll("small, ol, p")].every(x => x.getBoundingClientRect().bottom <= b.bottom); }"""))
    G._suivre_envoi(DEPOT, "correction", tests=G.ligne_tests(["t_tablette"], "", 0, 0), detail="1 test(s) en échec : je cherche la cause et j'essaie de corriger.")
    voir(page, "correction")
    G._suivre_envoi(DEPOT, "tests", fait=0, total=91, tests="", t_tests=time.time())
    voir(page, "tests relances")
    happy_registre._attente.update(nom="github_publier", t=time.time())
    G._suivre_envoi(DEPOT, "accord")
    voir(page, "accord")
    print("   animations rendues :", repr(eco()))
    G._suivre_envoi(DEPOT, "envoi")
    happy_registre._attente.clear()
    voir(page, "envoi")
    G._suivre_envoi(DEPOT, etat="fini", lien="https://github.com/flo-dev/carnet/pull/8")
    voir(page, "fini")
    print("   lien :", page.evaluate("document.querySelector('#cq-envoi a').href"))
    for taille in ((1280, 900), (1920, 1080)):                  # en grand, un panneau invisible recouvrait la conversation
        page.set_viewport_size({"width": taille[0], "height": taille[1]}); time.sleep(.3)
        print(f"   cliquable en {taille[0]} :", page.evaluate("""() => [...document.querySelectorAll("#cq-envoi a, #cq-envoi button")].every(x => {
          const r = x.getBoundingClientRect(); return document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2) === x; })"""))
    page.set_viewport_size({"width": 1280, "height": 900})
    page.click("#cq-envoi button")
    print("   masquée :", page.evaluate(LIRE))
    print("=== 2) un envoi qui s'arrête")
    G._suivre_envoi(DEPOT, "preparation", id=2)
    G._suivre_envoi(DEPOT, "tests", fait=91, total=91)
    G._suivre_envoi(DEPOT, etat="echec", detail="2 test(s) en échec : rien n'est parti.")
    voir(page, "echec")
    G._suivre_envoi(DEPOT, "preparation", id=3)
    G._suivre_envoi(DEPOT, "accord")
    voir(page, "tu dis non")
    print("   erreurs dans la page :", ERREURS)
sys.stdout.flush()
os._exit(0)
