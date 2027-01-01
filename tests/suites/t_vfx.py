import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# Les trucages de la tablette : la feuille et ses carrés disparaissent de l'image, la main passe devant le panneau. Webcam simulée, vraie page.
import os, shutil, sys, time
os.environ["HOME"] = os.path.abspath("home_vfx"); shutil.rmtree(os.environ["HOME"], ignore_errors=True); os.makedirs(os.environ["HOME"])
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE); sys.path.insert(0, os.path.join(RACINE, "tests", "outils"))
from playwright.sync_api import sync_playwright
from page_test import ouvrir
import webcam_tablette as W
import happy as j
import happy_hologramme as H
import happy_serveur as SRV
j.creer_completion = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("hors ligne")); j.parler = lambda *a, **k: None
# le plus fort saut de couleur en 12 pixels dans la zone de la feuille (un carré noir sur du blanc : 180 environ) ; et la part de l'écran où la main est redessinée devant
MESURE = """(q) => { const F = document.querySelector('#fond-ar-page'), D = document.querySelector('#tablette-devant'), lire = c => c.getContext('2d').getImageData(0, 0, c.width, c.height), f = lire(F);
  let ma = 0; const [x0, y0, x1, y1] = q; for (let y = y0; y < y1; y += 3) for (let x = x0; x < x1; x += 3) { const i = (y * f.width + x) * 4 + 1; ma = Math.max(ma, Math.abs(f.data[i] - f.data[i + 48])); }
  const d = D.hidden ? null : lire(D), en = (x, y) => d ? d.data[(y * d.width + x) * 4 + 3] : 0; let n = 0; if (d) for (let i = 3; i < d.data.length; i += 4) if (d.data[i] > 128) n++;
  return { ecart: ma, part: +(n * 100 / (f.width * f.height)).toFixed(1), en: (window.POINTS || []).map(p => en(...p)) }; }"""
with sync_playwright() as pw:
    nav = ouvrir(pw); erreurs = []; p = nav.new_page(viewport={"width": 1280, "height": 720}); p.set_default_timeout(20_000); p.on("pageerror", lambda e: erreurs.append(str(e).split("\n")[0]))
    _srv, url = SRV.lancer_serveur(); p.add_init_script(W.PAGE); H.traiter_reflexe("montre la tablette", "montre la tablette"); p.goto(url.split("?")[0].rstrip("/") + "/hologramme.html"); p.wait_for_function("window.__holo && __holo.TABLETTE.ouverte"); p.evaluate("() => { __holo.S.qualiteFixe = true; __holo.FX.actif = false; }")
    photo = lambda n: p.screenshot(path=f"{os.environ['PHOTOS']}/{n}.png") if os.environ.get("PHOTOS") else None
    def montrer(c, **k): p.evaluate("l => FAUSSE.charger(l)", [W.adresse(W.image(c, graine=i, **k)) for i in range(2)]); time.sleep(1.5)
    c = W.coins(.48, .5, .6); x0, y0, x1, y1 = (int(v) for v in (1280 - c[1][0] + 25, c[0][1] + 25, 1280 - c[0][0] - 25, c[2][1] - 25)); zone = [x0, y0, x1, y1]
    print("=== 1) la feuille disparaît"); montrer(None); vide = p.evaluate(MESURE, zone); montrer(c); m = p.evaluate(MESURE, zone); photo("vfx_nu"); print("plus aucun bord net là où elle était :", m["ecart"] < 40, "| rien n'est posé devant le panneau :", m["part"] == 0, "| le verre est transparent :", p.evaluate("document.querySelector('#tablette').classList.contains('verre')"))
    if os.environ.get("PHOTOS"): print(vide, m); p.evaluate("document.querySelector('#tablette').style.visibility = 'hidden'"); photo("vfx_efface"); p.evaluate("document.querySelector('#tablette').style.visibility = ''")
    print("=== 2) la main passe devant"); bout = (560, 330); p.evaluate("([x, y]) => { window.POINTS = [[1280 - x - 18, y + 80], [1280 - x - 70, y + 200], [1280 - x + 120, y + 60]]; }", bout)
    for nom, k in (("jour", {}), ("lumière faible", {"lumiere": .55}), ("webcam bruitée", {"bruit": 9.}), ("pièce très claire", {"lumiere": 1.5})):
        montrer(c, main=bout, **k); m = p.evaluate(MESURE, zone); print(f"{nom} : l'index et la paume sont devant, le panneau reste entier à côté :", [v > 200 for v in m["en"][:2]], m["en"][2] < 20); photo("vfx_" + nom.split()[-1])
        if os.environ.get("PHOTOS"): print(m)
    montrer(W.coins(.48, .5, .6, ry=.45, rx=.2), main=bout); photo("vfx_penche"); print("feuille penchée :", p.evaluate(MESURE, zone)["en"][0] > 200)
    montrer(c); print("la main partie, plus rien devant :", p.evaluate("document.querySelector('#tablette-devant').hidden"))
    print("=== 3) avec un téléphone"); import base64, io; from PIL import Image
    planche = Image.open(io.BytesIO(base64.b64decode(p.evaluate("""async () => { const { SUPPORTS: { telephone: s }, dessinMarque } = await import("./holo-motifs.js"), i = new Image();
      i.src = "data:image/svg+xml," + encodeURIComponent(`<svg xmlns="http://www.w3.org/2000/svg" width="864" height="400" viewBox="-8 0 216 100"><rect x="-8" width="216" height="100" fill="#fff"/>${Object.entries(s.marques).map(([n, [x, y]]) => dessinMarque(+n, x, y, s.marque)).join("")}</svg>`); await i.decode();
      const c = Object.assign(document.createElement("canvas"), { width: 864, height: 400 }); c.getContext("2d").drawImage(i, 0, 0); return c.toDataURL().split(",")[1]; }""")))).convert("RGB")
    tel = W.coins(.5, .55, .34, haut=2.97 * 400 / 864); zone = [int(1280 - tel[1][0]), int(tel[0][1]), int(1280 - tel[0][0]), int(tel[2][1])]
    x, y = 600, 300; MAIN = [(x + a, y + b) for a, b in ((100, 380), (30, 320), (0, 270), (-10, 240), (-26, 210), (34, 170), (25, 110), (12, 55), (0, 0), (58, 175), (60, 190), (62, 215), (62, 235), (78, 178), (80, 195), (82, 215), (82, 235), (96, 182), (98, 198), (100, 215), (98, 232))]
    montrer(None); time.sleep(1.2); montrer(tel, photo=planche); m = p.evaluate(MESURE, zone); photo("vfx_tel"); print("le téléphone disparaît aussi :", m["ecart"] < 40, "| rien devant :", m["part"] == 0)
    p.evaluate("([x, y]) => { window.POINTS = [[1280 - x - 18, y + 80], [1280 - x - 70, y + 200], [1280 - x + 120, y + 60]]; }", (x, y)); p.evaluate("l => { FAUSSE.mains = [{ cote: 'Right', points: l.map(q => [q[0] / 1280, q[1] / 720, 0]), monde: l.map(() => [0, 0, 0]) }]; }", MAIN)
    montrer(tel, photo=planche, main=(x, y)); m = p.evaluate(MESURE, zone); photo("vfx_telmain"); print("la main qui montre passe devant, même hors du téléphone :", [v > 200 for v in m["en"][:2]], m["en"][2] < 20); p.evaluate("FAUSSE.mains = []")
    print("=== 4) un PC à la peine"); p.evaluate("__holo.MONTAGE.repos = performance.now() + 60000"); zone = [x0, y0, x1, y1]; montrer(c, main=bout); m = p.evaluate(MESURE, zone); print("la feuille reste effacée, la main n'est plus découpée :", m["ecart"] < 40, m["part"] == 0)
    print("temps de calcul raisonnable :", p.evaluate("__holo.MONTAGE.ms") < 40)
    if os.environ.get("PHOTOS"): print(p.evaluate("[__holo.MONTAGE.ms, __holo.S.page.stats]"))
    print("erreurs :", erreurs)
