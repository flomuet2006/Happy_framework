import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# La webcam dans une pièce sombre : l'image où les mains sont cherchées est éclaircie, jamais plus qu'il ne faut, et l'image affichée
# n'est pas touchée. Une webcam trop lente en HD est rouverte en 640×480, une seule fois.
import os, shutil, sys
os.environ["HOME"] = os.path.abspath("home_lumiere"); shutil.rmtree(os.environ["HOME"], ignore_errors=True); os.makedirs(os.environ["HOME"])
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE); sys.path.insert(0, os.path.join(RACINE, "tests", "outils"))
from playwright.sync_api import sync_playwright
from page_test import ouvrir
import happy as j
import happy_hologramme as H
import happy_serveur as SRV
_srv, url = SRV.lancer_serveur(); base = url.split("?")[0].rstrip("/")
H.definir_fenetre(lambda oui: None)
ECLAIRCIR = """async () => {
  const { Lumiere, gainsPour, flouPour } = await import("./holo-lumiere.js"), r = [];
  const image = (fond, main) => { const c = new OffscreenCanvas(1280, 720), g = c.getContext("2d"); g.fillStyle = `rgb(${fond},${fond},${fond})`; g.fillRect(0, 0, 1280, 720); if (main != null) { g.fillStyle = `rgb(${main},${main},${main})`; g.fillRect(480, 200, 320, 320); } return c; };
  const lire = (c, x, y) => c.getContext("2d").getImageData(Math.round(x * c.width), Math.round(y * c.height), 1, 1).data[0];
  const mains = [{ points: [[.45, .45], [.5, .5], [.55, .55]] }]; let t = 0;
  const L0 = new Lumiere(), claire = image(140); r.push(["pièce claire : l'image est prise telle quelle", L0.preparer(claire, t) === claire]);
  const L1 = new Lumiere(), sombre = image(20), e = L1.preparer(sombre, t); r.push(["pièce sombre : une copie plus claire, l'original ne change pas", e !== sombre && lire(e, .5, .5) > 85 && lire(sombre, .5, .5) === 20, e.width + "×" + e.height]);
  const L2 = new Lumiere(), ecran = image(6, 150); let brule = 0;
  for (let i = 0; i < 40; i++) { t += 66; L2.preparer(ecran, t); L2.retour(mains); } const s = L2.preparer(ecran, t += 300);
  r.push(["main éclairée par l'écran, fond noir : elle n'est pas brûlée", lire(s, .5, .5) < 200, Math.round(L2.gain * 10) / 10]);
  const L3 = new Lumiere(), jour = image(90, 25);                       // à contre-jour : le fond est clair, la main non
  for (let i = 0; i < 60; i++) { t += 66; L3.preparer(jour, t); L3.retour(mains); } r.push(["main à contre-jour : c'est elle qu'on éclaire", lire(L3.preparer(jour, t), .5, .5) > 85]);
  const g = gainsPour([...Array(900).fill(6), ...Array(100).fill(150)]); r.push(["aucune main vue, fond noir : plusieurs réglages essayés", g.length >= 2 && Math.max(...g) > 5 && Math.min(...g) < 2]);
  r.push(["le flou monte avec l'éclaircissement", [1, 2, 3, 6].map(flouPour).join(" ")]);
  L3.retour([]); r.push(["main partie : on cherche de nouveau", L3.points === null]);
  return r; }"""
WEBCAM = """async ips => {
  const { demarrerSuivi } = await import("./holo-suivi.js"), demandes = []; let change = 0;
  const vrai = window.Worker; window.Worker = class { postMessage(d) { setTimeout(() => this.onmessage({ data: d.modele ? { pret: true, gpu: true } : { mains: [], image: d.image, calcul: 5, lumiere: 60, gain: 2 } }), 5); } terminate() {} };
  navigator.mediaDevices.getUserMedia = async o => {
    const l = o.video.width.ideal, h = o.video.height.ideal; demandes.push(l + "×" + h);
    const c = document.createElement("canvas"); c.width = l; c.height = h; const g = c.getContext("2d"), flux = c.captureStream(0), piste = flux.getVideoTracks()[0]; let n = 0;
    const peindre = () => { g.fillStyle = `hsl(${n++ * 40},50%,30%)`; g.fillRect(0, 0, l, h); piste.requestFrame(); }; peindre();
    const m = setInterval(() => piste.readyState === "ended" ? clearInterval(m) : peindre(), 1000 / (l > 700 ? ips : 30)); return flux; };
  const s = await demarrerSuivi({ modele: "/m", surMains: () => 0, surFlux: () => change++ });
  await new Promise(r => setTimeout(r, 8500)); const r = { demandes, change, largeur: s.video.videoWidth, vit: s.stats.webcam > 0 && s.stats.fps > 0, gain: s.stats.gain, detail: [s.stats.webcam, s.stats.fps] };
  s.arreter(); r.rendue = s.flux.getTracks().every(t => t.readyState === "ended"); window.Worker = vrai; return r; }"""
with sync_playwright() as pw:
    nav = ouvrir(pw); erreurs = []
    p = nav.new_page(viewport={"width": 1280, "height": 720}); p.set_default_timeout(30_000); p.on("pageerror", lambda e: erreurs.append(str(e).split("\n")[0]))
    p.goto(base + "/hologramme.html"); p.wait_for_function("window.__holo && __holo.objet"); p.evaluate("() => { __holo.S.pause = true; }")
    for nom, *suite in p.evaluate(ECLAIRCIR):
        print(nom, ":", *suite)
    for nom, ips in (("webcam lente en HD", 9), ("webcam rapide en HD", 30)):
        r = p.evaluate(WEBCAM, ips); d = r.pop("detail"); print(nom, ":", r, *([d] if os.environ.get("DETAIL") else []))
    print("erreurs de la page :", erreurs)
sys.stdout.flush(); os._exit(0)
