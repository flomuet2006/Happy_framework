import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# 10.2 : la vraie page de HAPPY change de langue sans redémarrer, laisse tes textes tranquilles et revient au français à
# l'identique ; web/langue.js et happy_langue.py disent la même chose ; la page du téléphone s'ouvre dans la langue du PC.
# Suite ignorée si playwright n'est pas installé (voir tests/suites.json) ou si aucun navigateur n'est trouvé.
import sys, os, re, time, socket, threading
os.environ["HOME"] = os.path.abspath("home_langue_page_%d" % int(time.time())); os.makedirs(os.environ["HOME"], exist_ok=True)
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE)
from playwright.sync_api import sync_playwright
from page_test import attendre_pret, ouvrir, page_prete
import happy as j
import happy_langue as L
import happy_mobile as M
import happy_serveur as S

serveur, url = S.lancer_serveur()
ERREURS = []
NAV = "[...document.querySelectorAll('.nav button[data-page]')].map(b => [...b.childNodes].filter(n => n.nodeType === 3).map(n => n.data.trim()).join(''))"
# Tous les textes et bulles d'aide de la page, sauf ce qui bouge tout seul (heure, mesures)
TEXTES = """() => { const r = [], w = document.createTreeWalker(document.querySelector("#p-reglages"), 5); let n;
  while (n = w.nextNode()) { if (n.nodeType === 3) { if (n.data.trim() && !/\\d/.test(n.data)) r.push(n.data); }
    else for (const a of ["title", "placeholder", "aria-label"]) if (n.hasAttribute(a) && !/\\d/.test(n.getAttribute(a))) r.push(a + "=" + n.getAttribute(a)); }
  return r; }"""


def ouvrir_reglages(page):
    """Et attend que leurs textes ne bougent plus : certains arrivent du serveur un peu après."""
    page.evaluate("HAPPY.coque.allerA('travail'); HAPPY.aller('reglages')")
    vus = None
    for _ in range(20):
        time.sleep(.7)
        avant, vus = vus, page.evaluate(TEXTES)
        if vus == avant:
            break


def bouton_langue(page, code):
    page.evaluate("HAPPY.coque.allerA('travail'); HAPPY.aller('reglages'); document.querySelector('.rg-onglets [data-rg=\"general\"]').click()")
    page.click(f"#p-reglages .lg-choix button[data-langue='{code}']")
    page.wait_for_function(f"HappyLangue.code() === '{code}'", timeout=10_000)
    time.sleep(.6)


with sync_playwright() as pw:
    nav = ouvrir(pw)
    page = page_prete(nav, url, erreurs=ERREURS)

    print("=== 1) Réglages › Général › Langue : l'anglais s'affiche sans redémarrer")
    ouvrir_reglages(page)
    page.evaluate("window.temoin = 'même page'")
    print("  avant  :", page.evaluate(NAV)[:6], "|", page.evaluate("document.documentElement.lang"))
    print("  choix  :", page.evaluate("[...document.querySelectorAll('#p-reglages .lg-choix button')].map(b => b.textContent)"))
    avant = page.evaluate(TEXTES)
    bouton_langue(page, "en")
    print("  après  :", page.evaluate(NAV)[:6], "|", page.evaluate("document.documentElement.lang"), "|", page.evaluate("window.temoin"))
    en = page.evaluate(TEXTES)
    reste = [t for t in en if re.search(r"[àâçéèêëîïôùûü]", t) and L.t(t, "en") != t]
    print("  textes des réglages relus :", len(en) > 400, "| traduisibles mais restés en français :", reste)
    print("  gardée par HAPPY :", j.CONFIG["langue"], "| note :", page.inner_text("#lg-note")[:88])

    print("=== 2) ce qui arrive ensuite est traduit aussi, tes textes jamais")
    print("  message du serveur :", page.evaluate("""async () => { const p = document.createElement("p"); p.textContent = "Rien de prévu."; p.title = "Fermer"; document.body.appendChild(p);
        await new Promise(r => setTimeout(r, 60)); const r = [p.textContent, p.title]; p.textContent = "3 mails non lus"; await new Promise(r => setTimeout(r, 60)); r.push(p.textContent); p.remove(); return r; }"""))
    print("  ta phrase et la réponse de l'IA :", page.evaluate("""async () => { const r = []; for (const c of ["bulle toi", "bulle jarvis"]) { const d = document.createElement("div"); d.className = c;
        d.innerHTML = '<div class="corps">Rien de prévu.</div>'; document.body.appendChild(d); await new Promise(r => setTimeout(r, 60)); r.push(d.textContent); d.remove(); } return r; }"""))
    print("  date et nombre :", page.evaluate("[new Date(2026, 11, 23).toLocaleDateString(HappyLangue.locale(), { weekday: 'long' }), HappyLangue.t('12 800 jetons'), HappyLangue.t('demain à 8h30')]"))
    print("  palette Ctrl+K :", page.evaluate("""async () => { document.querySelector("#cq-pal-bouton").click(); const z = document.querySelector("#cq-pal-champ"); z.value = "calendar"; z.dispatchEvent(new Event("input"));
        await new Promise(r => setTimeout(r, 80)); const r = document.querySelector("#cq-pal-liste").innerText.split("\\n").map(x => x.trim()).filter(Boolean); document.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape" })); return r.slice(0, 2); }"""))

    print("=== 3) après un rechargement, la page s'ouvre en anglais ; puis retour au français, à l'identique")
    page.reload(); attendre_pret(page)
    print("  rechargée :", page.evaluate("HappyLangue.code()"), page.evaluate(NAV)[:3])
    ouvrir_reglages(page)
    bouton_langue(page, "fr")
    apres = page.evaluate(TEXTES)
    print("  français :", page.evaluate(NAV)[:3], "| textes différents d'avant :", sorted(set(avant) ^ set(apres))[:6])

    print("=== 4) la page et le serveur traduisent pareil")
    page.evaluate("HappyLangue.changer('en')"); page.wait_for_function("HappyLangue.code() === 'en'")
    valeurs, essais = ["3", "1", "Flo", "demain à 8h30", "2,5 Go", "aujourd'hui", "0"], []
    for n, cle in enumerate(L._catalogue("en")["textes"]):
        t = re.sub(r"\{(\d+)\}", lambda m: "s" * (n % 2) if m.start() and cle[m.start() - 1].isalpha() else valeurs[(n + int(m.group(1))) % 7], cle)
        essais.append(("", "⚠ ", "· ")[n % 3] + t + ("", ".", " !")[n % 3])
    debut = time.time()
    ici = page.evaluate("l => l.map(HappyLangue.t)", essais)
    vite = time.time() - debut < 5
    differents = [(t, a, L.t(t, "en")) for t, a in zip(essais, ici) if a != L.t(t, "en")]
    print("  textes comparés :", len(essais) > 7000, "| différences :", differents[:4], "| vite :", vite)
    print("  erreurs dans la page :", ERREURS)

    print("=== 5) le téléphone, avant même d'être relié")

    class Ctrl:
        _verrou, traitement_en_cours, etat, notifs = threading.Lock(), False, "veille", []

        def __getattr__(self, nom):
            return lambda *a, **k: {}

    k = socket.socket(); k.bind(("127.0.0.1", 0)); j.CONFIG["telephone_port"] = k.getsockname()[1]; k.close()
    M.Telephone(Ctrl()).demarrer()
    for langue in ("en", "fr"):
        L.choisir(langue)
        tel = nav.new_page(viewport={"width": 390, "height": 844}); tel.on("pageerror", lambda e: ERREURS.append(str(e).split("\n")[0]))
        tel.goto(f"http://127.0.0.1:{j.CONFIG['telephone_port']}/"); tel.wait_for_function(f"window.HappyLangue && HappyLangue.code() === '{langue}'", timeout=30_000); time.sleep(1)
        print(f"  PC en « {langue} » :", tel.evaluate("[...document.querySelectorAll('#vue-appairage label, #vue-appairage button')].map(e => e.textContent.replace(/\\s+/g, ' ').trim()).filter(Boolean).slice(0, 4)"))
        tel.close()
    print("  erreurs :", ERREURS)
    nav.close()
print("fini")
sys.stdout.flush()
os._exit(0)
