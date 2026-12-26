import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# Diagrammes du Chat IA dans la vraie page : bien dessinés, bien enregistrés, et un texte piégé (venu d'une page web lue
# par l'IA) n'exécute rien, même avec une bibliothèque de dessin qui aurait une faille.
import glob, os, sys, time
os.environ["HOME"] = os.path.abspath("home_diag_%d" % int(time.time())); os.makedirs(os.environ["HOME"], exist_ok=True)
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE)
from playwright.sync_api import sync_playwright
from page_test import ouvrir, page_prete
import happy as j
import happy_code
import happy_serveur as S

PIEGE = '<img src="x" onerror="top.touche=1;window.touche=1">'
DESSINS = {
    "classes": "classDiagram\n  Adherent \"1\" --> \"*\" Emprunt : é & à",
    "organigramme": "flowchart TD\n  A[Début<br>ici] --> B{Choix}\n  B -->|oui| C[Fin]",
    "piège participant": f"sequenceDiagram\n participant A as Alice{PIEGE}$$\\alpha$$\n A->>A: ok",
    "piège message": f"sequenceDiagram\n A->>B: {PIEGE}$$x$$",
    "piège organigramme": f"flowchart TD\n A[\"{PIEGE}\"] --> B",
    "syntaxe fausse": "classDiagram\n  A <|-- --",
}
fil = [{"role": "assistant", "contenu": f"### Dessin {n}\n```mermaid\n{c}\n```"} for n, c in DESSINS.items()]
serveur, url = S.lancer_serveur()

# une bibliothèque piégée remplace la vraie : ce que verrait HAPPY avec une faille encore inconnue
FAILLE = """window.mermaid = { initialize() {}, async render() {
  let vu = ""; try { vu = parent.document.title; } catch { vu = "page cachée"; }
  let reseau = "ouvert"; try { await fetch("URLapi/etat"); } catch { reseau = "fermé"; }
  return { svg: `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 60 20" onload="top.touche=1"><script>top.touche=1</scr` + `ipt><text>${vu}, réseau ${reseau}</text></svg>` };
} };""".replace("URL", url)


def etat(page):
    return page.evaluate("""() => [...document.querySelectorAll('#ch-fil .bloc.diag')].map(b => {
        const i = b.querySelector('.diag-zone img');
        return i ? 'image ' + (i.naturalWidth > 20 && i.offsetWidth > 20) : (b.querySelector('.diag-err') ? 'message d\\'erreur' : 'rien'); })""")


def attendre(page):
    page.evaluate("HAPPY.aller('chat')")
    page.wait_for_function("document.querySelectorAll('#ch-fil .bloc.diag').length && ![...document.querySelectorAll('#ch-fil .bloc.diag')].some(b => !b.querySelector('.diag-zone').children.length)",
                           timeout=60_000)
    time.sleep(0.5)


with sync_playwright() as pw:
    nav = ouvrir(pw)
    print("=== 1) vraie bibliothèque")
    happy_code.fil_chat[:] = fil
    page = page_prete(nav, url)
    attendre(page)
    for nom, e in zip(DESSINS, etat(page)):
        print(f"  {nom:20}: {e}")
    print("  code piégé exécuté :", page.evaluate("!!window.touche"), "| dessin posé dans la page :", page.evaluate("document.querySelectorAll('.diag-zone svg').length"))
    print("  cadre :", page.evaluate("[...document.querySelectorAll('iframe')].map(f => f.getAttribute('sandbox')).filter(Boolean)"))
    page.evaluate("document.querySelector('#ch-fil [data-diag-svg]').click()"); time.sleep(1)
    dossier = os.path.join(__import__("happy_chemins").dossier_documents(), "Diagrammes")
    for f in glob.glob(os.path.join(dossier, "*.svg")):
        t = open(f, encoding="utf-8").read()
        print("  enregistré :", os.path.basename(f)[:15], "| contenu gardé :", "Adherent" in t and "Emprunt" in t)
    page.close()

    print("=== 2) bibliothèque piégée : ce que le cadre laisse passer")
    happy_code.fil_chat[:] = fil[:1]
    normal = S.Gestionnaire._fichier_statique
    S.Gestionnaire._fichier_statique = lambda self, chemin: (self._repondre(200, FAILLE, "text/javascript") if chemin.endswith("mermaid.min.js")
                                                        else normal(self, chemin))
    page = page_prete(nav, url)
    attendre(page)
    print("  code piégé exécuté dans la page :", page.evaluate("!!window.touche"))
    src = page.evaluate("decodeURIComponent((document.querySelector('.diag-zone img') || {}).src || '')")
    print("  vu depuis le cadre :", src[src.find("<text>") + 6:src.find("</text>")] if "<text>" in src else etat(page))
    page.evaluate("document.querySelector('#ch-fil [data-diag-svg]').click()"); time.sleep(1)
    print("  fichier piégé enregistré :", len(glob.glob(os.path.join(dossier, "*.svg"))) > 1)
    nav.close()
serveur.shutdown()
os._exit(0)
