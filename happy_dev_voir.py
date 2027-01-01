"""
H.A.P.P.Y. -- HAPPY-DEV : REGARDER LE RÉSULTAT
==============================================
Un test peut réussir alors que l'écran est raté : un nom coupé, une couleur invisible. HAPPY-DEV ouvre donc la page modifiée dans un
navigateur sans fenêtre, clique où on lui dit, relève ce qui se mesure et prend une photo.

    chemin      « web/index.html > Réglages > Couleurs » : la page, puis les textes sur lesquels cliquer
    parcourir   clique, attend, mesure (JS_DEFAUTS) et photographie
    page_web    un projet web : ses fichiers sont donnés au navigateur depuis la mémoire. Aucun site, sauf les bibliothèques publiques
    happy       HAPPY lui-même : ce fichier est relancé dans la copie de test, par le Python des tests, avec un dossier personnel vide

Rien ne s'affiche à l'écran, et le vrai projet n'est jamais ouvert.
"""
import base64
import contextlib
import json
import mimetypes
import os
import re
import sys
import tempfile
import time

LARGEUR, HAUTEUR, CLICS_MAX, DUREE_MAX_S = 1280, 800, 8, 90
BIBLIOTHEQUES = ("cdn.jsdelivr.net", "unpkg.com", "cdnjs.cloudflare.com", "fonts.googleapis.com", "fonts.gstatic.com", "code.jquery.com")
HOTE = "http://projet.invalid/"

JS_CLIC = r"""voulu => {
  const net = x => (x || "").replace(/\s+/g, " ").trim().toLowerCase(), v = net(voulu);
  const vu = e => { const r = e.getBoundingClientRect(), s = getComputedStyle(e); return r.width > 2 && r.height > 2 && s.visibility !== "hidden" && s.display !== "none"; };
  const noms = e => [e.innerText, e.getAttribute("aria-label"), e.title, e.value, e.placeholder].map(net).filter(Boolean);
  const tous = [...document.querySelectorAll("button, a, summary, [role=button], [role=tab], input, select, textarea, label, [onclick], [tabindex]")].filter(vu);
  const note = e => Math.max(0, ...noms(e).map(n => n === v ? 3 : n.startsWith(v) ? 2 : n.includes(v) ? 1 : 0));
  const c = tous.map(e => [note(e), e]).filter(x => x[0]).sort((a, b) => b[0] - a[0] || noms(a[1])[0].length - noms(b[1])[0].length)[0];
  if (c) { c[1].scrollIntoView({ block: "center" }); c[1].click(); return { ok: true }; }
  const t = [...document.querySelectorAll("h1, h2, h3, h4, h5, legend, p, span, b, strong, dt, th, summary")].filter(e => vu(e) && net(e.innerText) === v)[0];
  if (t) { t.scrollIntoView({ block: "center" }); return { ok: true }; }                    // un titre ne se clique pas, mais c'est là qu'il faut regarder
  const autres = [...new Set(tous.map(e => (e.innerText || e.getAttribute("aria-label") || e.title || "").replace(/\s+/g, " ").trim().slice(0, 40)).filter(Boolean))];
  return { ok: false, choix: autres.slice(0, 45) };
}"""

# Ce qui se voit et se mesure sans IA : texte coupé, texte presque de la couleur du fond, page trop large, page vide.
JS_DEFAUTS = r"""() => {
  const couleur = s => { const m = String(s).match(/[\d.]+/g); return m ? [+m[0], +m[1], +m[2], m.length > 3 ? +m[3] : 1] : [0, 0, 0, 0]; };
  const lum = c => { const f = x => { x /= 255; return x <= .03928 ? x / 12.92 : ((x + .055) / 1.055) ** 2.4; }; return .2126 * f(c[0]) + .7152 * f(c[1]) + .0722 * f(c[2]); };
  const fond = e => { for (; e; e = e.parentElement) { const s = getComputedStyle(e); if (s.backgroundImage !== "none") return null; const c = couleur(s.backgroundColor); if (c[3] > .9) return c; if (c[3] > .05) return null; } return [255, 255, 255, 1]; };
  const d = []; let textes = 0, choses = 0;
  for (const e of document.body ? document.body.querySelectorAll("*") : []) {
    if (/^(script|style|option|template)$/i.test(e.tagName)) continue;
    const r = e.getBoundingClientRect(); if (r.width < 3 || r.height < 3 || r.bottom <= 0 || r.top >= innerHeight || r.right <= 0 || r.left >= innerWidth) continue;
    if (e.checkVisibility && !e.checkVisibility({ opacityProperty: true, visibilityProperty: true })) continue;
    if (/^(img|svg|video|canvas|button|input|select|textarea)$/i.test(e.tagName)) choses++;
    const mot = [...e.childNodes].filter(n => n.nodeType === 3).map(n => n.data).join(" ").replace(/\s+/g, " ").trim(); if (mot.length < 2) continue;
    textes += mot.length; const s = getComputedStyle(e);
    if (s.overflowX !== "visible" && s.overflowX !== "auto" && s.overflowX !== "scroll" && e.scrollWidth > e.clientWidth + 1 && e.clientWidth > 20) d.push(`texte coupé : « ${mot.slice(0, 60)} »`);
    const f = fond(e), c = couleur(s.color); if (f && c[3] > .5 && !e.closest("[disabled], [aria-disabled=true]")) { const a = lum(c), b = lum(f), k = (Math.max(a, b) + .05) / (Math.min(a, b) + .05); if (k < 2) d.push(`texte presque illisible (contraste ${k.toFixed(1)}) : « ${mot.slice(0, 60)} »`); }
  }
  if (document.documentElement.scrollWidth > innerWidth + 2) d.push(`la page déborde en largeur (${document.documentElement.scrollWidth} pixels pour ${innerWidth})`);
  if (!textes && !choses) d.push("la page est vide");
  return [...new Set(d)].slice(0, 40);
}"""


def chemin(texte: str) -> tuple:
    """(« page », [textes à cliquer])."""
    morceaux = [m.strip().strip("`\"«» ") for m in re.split(r"\s+(?:>|→|puis)\s+", str(texte or "").strip())]
    morceaux = [m for m in morceaux if m]
    if morceaux and not re.search(r"\.html?$", morceaux[0], re.I):
        morceaux.insert(0, "")
    return (morceaux[0] if morceaux else ""), morceaux[1:CLICS_MAX + 1]


# Le même endroit a souvent deux noms : celui que l'IA devine, et celui écrit sur le bouton.
MEMES = ({"réglages", "paramètres", "préférences", "options", "settings"}, {"accueil", "home", "repos"}, {"fermer", "close", "ok"}, {"valider", "enregistrer", "confirmer", "ok"})


def _cliquer(page, texte: str) -> dict:
    r = page.evaluate(JS_CLIC, texte)
    for autre in sorted({x for m in MEMES if texte.strip().lower() in m for x in m} - {texte.strip().lower()}):
        if r["ok"]:
            break
        essai = page.evaluate(JS_CLIC, autre)
        r = essai if essai["ok"] else r
    return r


def parcourir(page, clics: list, erreurs: list) -> dict:
    """{photo (jpeg base64), defauts, erreurs, faits, bloque, choix}"""
    faits, bloque, choix = [], "", []                                    # un clic introuvable n'arrête pas : le suivant est peut-être déjà à l'écran
    page.wait_for_timeout(700)
    for texte in clics:
        r = _cliquer(page, texte)
        if not r["ok"]:
            page.wait_for_timeout(900)                                 # une liste qui arrive un peu plus tard
            r = _cliquer(page, texte)
        if not r["ok"]:
            bloque, choix = bloque or texte, choix or r["choix"]
            continue
        bloque, choix = "", []
        faits.append(texte)
        page.wait_for_timeout(600)
    page.wait_for_timeout(500)
    return {"photo": base64.b64encode(page.screenshot(type="jpeg", quality=80)).decode(), "defauts": page.evaluate(JS_DEFAUTS),
            "erreurs": list(dict.fromkeys(erreurs))[:6], "faits": faits, "bloque": bloque, "choix": choix}


@contextlib.contextmanager
def _navigateur_isole(fichiers, defaut: str):
    """Un navigateur sans Internet : rend une fonction qui ouvre une page toute neuve du projet et la liste de ses erreurs."""
    from playwright.sync_api import sync_playwright
    import happy_film
    from urllib.parse import unquote, urlsplit

    def servir(route):
        adresse = urlsplit(route.request.url)
        if adresse.hostname == "projet.invalid":
            nom = unquote(adresse.path).lstrip("/") or defaut
            try:
                corps = fichiers(nom)
            except Exception:
                corps = None
            if corps is None:
                return route.fulfill(status=404, body="")
            return route.fulfill(status=200, body=corps, content_type=mimetypes.guess_type(nom)[0] or "application/octet-stream")
        if route.request.method == "GET" and adresse.scheme == "https" and adresse.hostname in BIBLIOTHEQUES:
            return route.continue_()
        return route.abort()
    with sync_playwright() as pw:
        nav = happy_film._navigateur(pw)

        def ouvrir(largeur=LARGEUR, hauteur=HAUTEUR):
            page = nav.new_context(viewport={"width": largeur, "height": hauteur}, service_workers="block").new_page()
            page.set_default_timeout(15_000)
            erreurs = []
            page.on("pageerror", lambda e: erreurs.append(str(e).split("\n")[0][:300]))
            page.on("dialog", lambda d: d.accept())
            page.on("response", lambda r: erreurs.append(f"fichier introuvable : {r.url[len(HOTE):][:120]}") if r.status == 404 and r.url.startswith(HOTE) and "favicon" not in r.url else None)
            page.route("**/*", servir)
            page.goto(HOTE + defaut)
            return page, erreurs
        try:
            yield ouvrir
        finally:
            nav.close()


def page_web(fichiers, page_voulue: str, clics: list, largeur: int = LARGEUR, hauteur: int = HAUTEUR) -> dict:
    """Une page d'un projet web. `fichiers(nom)` rend les octets d'un fichier du projet, ou None."""
    with _navigateur_isole(fichiers, page_voulue) as ouvrir:
        page, erreurs = ouvrir(largeur, hauteur)
        return parcourir(page, clics, erreurs)


JS_EPREUVE = """async ([code, nom]) => { let minuteur; try { const e = (0, eval)(code);
  await Promise.race([e[nom](), new Promise((_, non) => { minuteur = setTimeout(() => non(new Error("trop long")), 6000); })]); return ""; }
  catch (x) { return String(x && x.message || x || "échec").slice(0, 400) || "échec"; } finally { clearTimeout(minuteur); } }"""


def epreuves_page(fichiers, page_voulue: str, code: str, noms: list) -> dict:
    """{nom: {ok, erreur}} : chaque vérification écrite par une IA, dans une page neuve."""
    recus, fin = {}, time.monotonic() + DUREE_MAX_S
    with _navigateur_isole(fichiers, page_voulue) as ouvrir:
        for nom in noms:
            if time.monotonic() > fin:
                break
            page, erreurs = ouvrir()
            try:
                page.wait_for_timeout(150)
                e = page.evaluate(JS_EPREUVE, [code, nom])
            except Exception as x:
                e = str(x).split("\n")[0][:300]
            recus[nom] = {"nom": nom, "ok": not e, "erreur": e + (f" (erreur de la page : {erreurs[0]})" if e and erreurs else "")}
            page.context.close()
    return recus


def happy(python: str, copie: str, clics: list) -> dict:
    """HAPPY, dans la copie de test. Lève happy_essais.Impossible si rien ne s'ouvre."""
    import happy_essais as E
    demande, reponse = os.path.join(copie, "voir-demande.json"), os.path.join(copie, "voir-reponse.json")
    with open(demande, "w", encoding="utf-8") as f:
        json.dump({"clics": clics}, f)
    _code, sortie = E._executer([python, "-X", "utf8", os.path.join(copie, "happy_dev_voir.py"), demande, reponse], DUREE_MAX_S, copie)
    try:
        with open(reponse, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        raise E.Impossible("la page de HAPPY ne s'est pas ouverte (" + " ".join(sortie.split())[-300:] + ")") from None


def bilan(apres: dict, avant: dict = None) -> str:
    """Ce que l'IA et la relecture lisent. Un défaut déjà là avant la modification n'est pas compté."""
    anciens = set((avant or {}).get("defauts", []) + (avant or {}).get("erreurs", []))
    lignes = ["Cliqué : " + " > ".join(apres["faits"])] if apres["faits"] else []
    if apres["bloque"]:
        lignes.append(f"« {apres['bloque']} » n'est pas à l'écran, la photo est prise avant ce clic. Textes cliquables : " + " | ".join(apres["choix"]))
    lignes += [f"- erreur de la page : {e}" for e in apres["erreurs"] if e not in anciens]
    lignes += [f"- {d}" for d in apres["defauts"] if d not in anciens][:8]
    return "\n".join(lignes)


def _dans_la_copie(demande: str, reponse: str):
    racine = os.path.dirname(os.path.abspath(__file__))
    maison = tempfile.mkdtemp(prefix="happy_voir_")
    os.environ.update({"HOME": maison, "USERPROFILE": maison, "APPDATA": os.path.join(maison, "AppData", "Roaming"), "LOCALAPPDATA": os.path.join(maison, "AppData", "Local"),
                       **dict.fromkeys(("JARVIS_TEST", "JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_BILAN",
                                        "JARVIS_SANS_MODELE", "JARVIS_SANS_BRIEF"), "1")})
    sys.path[:0] = [racine, os.path.join(racine, "tests", "outils")]
    with open(demande, encoding="utf-8") as f:
        clics = json.load(f)["clics"]
    from playwright.sync_api import sync_playwright
    from page_test import ouvrir, page_prete
    import happy  # noqa: F401 (charge HAPPY)
    import happy_serveur
    _serveur, url = happy_serveur.lancer_serveur()
    with sync_playwright() as pw:
        erreurs = []
        r = parcourir(page_prete(ouvrir(pw), url, LARGEUR, HAUTEUR, erreurs), clics, erreurs)
    with open(reponse, "w", encoding="utf-8") as f:
        json.dump(r, f)
    sys.stdout.flush()
    os._exit(0)


if __name__ == "__main__":
    _dans_la_copie(*sys.argv[1:3])
