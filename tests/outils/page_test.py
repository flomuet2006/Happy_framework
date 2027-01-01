"""Outils des suites qui ouvrent la vraie page de HAPPY dans un navigateur sans fenêtre (Playwright)."""
import os
import sys

ARGS = ["--use-gl=swiftshader", "--enable-unsafe-swiftshader"]        # dessins 3D sans carte graphique
ARGS.append("--use-fake-device-for-media-stream")     # jamais la vraie webcam ni le vrai micro du PC
if sys.platform.startswith("linux"):           # ni root, ni les Ubuntu récents (dont GitHub) ne laissent ce Chromium-là démarrer son bac à sable
    ARGS.append("--no-sandbox")
if sys.platform == "darwin":                      # sinon il attend le trousseau du Mac, dans une fenêtre à laquelle personne ne répond
    ARGS += ["--use-mock-keychain", "--password-store=basic"]
# Compte les dessins de chaque toile : « rien n'est dessiné » se vérifie, une impression de fluidité non.
COMPTEUR = """(() => {
  window.__dessins = {};
  const compte = toile => { const k = toile.id || (toile.parentElement && toile.parentElement.id) || "hors-écran"; __dessins[k] = (__dessins[k] || 0) + 1; };
  const espionner = (proto, nom) => { const f = proto[nom]; proto[nom] = function (...a) { compte(this.canvas); return f.apply(this, a); }; };
  espionner(CanvasRenderingContext2D.prototype, "clearRect"); espionner(CanvasRenderingContext2D.prototype, "drawImage");
  espionner(WebGLRenderingContext.prototype, "clear"); espionner(WebGL2RenderingContext.prototype, "clear");
})()"""


# Champs, menus et boutons sans nom pour un lecteur d'écran, ou dont le nom n'est que leur état (« Activé »).
SANS_NOM = """() => [...document.querySelectorAll("input:not([type=hidden]):not([type=file]), select, textarea, button")].filter(e => {
  const cible = (e.getAttribute("aria-labelledby") || "").split(" ").some(i => i && document.getElementById(i));
  if (cible || e.getAttribute("aria-label") || (e.labels && e.labels.length) || e.title || e.placeholder) return false;
  return e.tagName !== "BUTTON" || /^(—|activé|désactivé|activés|désactivés|oui|non)?$/i.test(e.textContent.trim());
}).map(e => e.id || e.className || e.tagName)"""


def ouvrir(pw):
    """Chromium de Playwright, sinon Edge ou Chrome du PC. Sans navigateur, la suite est ignorée (code 77)."""
    if os.name == "nt":                            # Edge refuse de s'ouvrir sans ce dossier, et la suite peut avoir changé de profil
        for dossier in (os.environ.get("LOCALAPPDATA"), os.path.join(os.environ.get("USERPROFILE") or "", "AppData", "Local")):
            if dossier and os.path.isabs(dossier): os.makedirs(dossier, exist_ok=True)
    for options in ({}, {"channel": "msedge"}, {"channel": "chrome"}):
        try:
            return pw.chromium.launch(args=ARGS, **options)
        except Exception:
            continue
    if os.path.isfile(pw.chromium.executable_path):           # il est là, mais le PC était trop chargé pour l'ouvrir : un test ne se saute pas pour ça
        return pw.chromium.launch(args=ARGS, timeout=180_000)
    print("aucun navigateur trouvé (Chromium, Edge ou Chrome)")
    sys.stdout.flush()
    os._exit(77)


def page_prete(navigateur, url, largeur=1280, hauteur=800, erreurs=None):
    """La page de HAPPY, écran de démarrage terminé et fenêtre de bienvenue fermée."""
    page = navigateur.new_page(viewport={"width": largeur, "height": hauteur})
    page.set_default_timeout(30_000)
    if erreurs is not None:
        page.on("pageerror", lambda e: erreurs.append(str(e).split("\n")[0]))
    page.add_init_script(COMPTEUR)
    page.goto(url)
    attendre_pret(page)
    return page


def attendre_pret(page):
    page.wait_for_function("window.HAPPY && window.HAPPY.pret", timeout=60_000)
    page.wait_for_function("!document.querySelector('#demarrage')", timeout=60_000)
    page.evaluate("document.querySelectorAll('#bienvenue').forEach(e => e.remove())")
