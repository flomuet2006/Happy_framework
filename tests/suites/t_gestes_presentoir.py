import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# Le présentoir avec une webcam moyenne : image qui tremble, 8 à 15 images par seconde, mains perdues par moments, pince mal fermée.
# On passe au modèle voulu, on ne revient pas en arrière quand la main se replace, et une main posée ne déclenche rien.
import os, shutil, sys
os.environ["HOME"] = os.path.abspath("home_gestes_pt"); shutil.rmtree(os.environ["HOME"], ignore_errors=True); os.makedirs(os.environ["HOME"])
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
MAINS_JS = open(os.path.join(RACINE, "tests", "outils", "mains.js"), encoding="utf-8").read()
ESSAIS = """() => {
  const P = __holo.PRESENTOIR, E = P.etat, h = HASARD, N = 40; let T = performance.now(); performance.now = () => T;
  const doux = (t, a, b) => { const x = Math.max(0, Math.min(1, (t - a) / (b - a))); return x * x * (3 - 2 * x); };
  // la page avance à 60 images par seconde entre deux images de la webcam ; aucun modèle n'est chargé
  const avancer = ms => { for (let r = ms; r > 0; r -= 16) { T += Math.min(16, r); E.demande = E.liste[Math.max(0, Math.min(E.liste.length - 1, Math.round(E.pos)))].fichier; P.animer(.016, T / 1000); } };
  const zero = () => { for (let i = 0; i < 3; i++) { avancer(400); __holo.lireMains([]); } E.pos = E.cible = 4; E.vitesse = 0; avancer(700); };
  let choisi = 0; document.querySelector("#pt-ouvrir").click = () => 0;
  const jouer = (graine, duree, geste) => {
    h.g = 5000 + graine * 7919; const al = () => h.suivant(), bruit = .004 + al() * .006, ips = 8 + al() * 7, penche = (al() - .5) * .8, mou = .82 + .18 * al();
    for (let t = 0; t < duree; ) {
      const pas = (.7 + al() * .6) / ips; t += pas; avancer(pas * 1000); if (!P.ouvert) return;
      const [x, forme, k] = geste(t); if (x === null || al() < .1) { __holo.lireMains([]); continue; }
      __holo.lireMains([MAIN("Right", x, .5, forme, forme === "pince" ? k * mou : 1, { bruit, penche })]);
    }
    for (let i = 0; i < 8; i++) { avancer(100); if (P.ouvert) __holo.lireMains([]); }
  };
  const taux = (nom, geste, duree, juste) => { const vus = {}; let n = 0; for (let i = 0; i < N; i++) { zero(); jouer(i, duree, geste); const d = P.ouvert ? E.cible - 4 : "ouvert"; vus[d] = (vus[d] || 0) + 1; if (juste(d)) n++; if (!P.ouvert) { P.etat.ouvert = true; P.reprendre?.(); } } r[nom] = [n, vus]; };
  const r = {};
  const prise = (t, a, b) => doux(t, a, a + .2) * (1 - doux(t, b, b + .2));
  taux("pincer et glisser vers la gauche : un ou deux modèles plus loin", t => [.62 - .26 * doux(t, .8, 1.5), "pince", prise(t, .4, 1.7)], 2.4, d => d === 1 || d === 2);
  taux("pincer et glisser vers la droite", t => [.38 + .26 * doux(t, .8, 1.5), "pince", prise(t, .4, 1.7)], 2.4, d => d === -1 || d === -2);
  taux("balayer main ouverte vers la gauche : le suivant", t => [.68 - .36 * doux(t, .5, .8), "ouverte"], 1.4, d => d === 1);
  taux("balayer puis ramener la main : toujours le suivant", t => [.68 - .36 * doux(t, .5, .8) + .36 * doux(t, 1.1, 1.7), "ouverte"], 2.6, d => d === 1);
  taux("deux balayages, la main revient entre les deux : deux plus loin", t => [.68 - .36 * doux(t, .5, .8) + .36 * doux(t, 1.1, 1.7) - .36 * doux(t, 2.2, 2.5), "ouverte"], 3.2, d => d === 2);
  taux("main ouverte posée : rien", t => [.5, "ouverte"], 3, d => d === 0);
  taux("main ouverte qui se promène : rien", t => [.5 + .1 * Math.sin(t * 1.6), "ouverte"], 3, d => d === 0);
  taux("la main arrive dans l'image puis repart : rien", t => t < .4 || t > 2 ? [null] : [.75 - .15 * doux(t, .4, .9), "ouverte"], 2.6, d => d === 0);
  taux("pince longue sans bouger : rien", t => [.5, "pince", prise(t, .4, 2.6)], 3.2, d => d === 0);
  taux("pince brève au milieu : le modèle s'ouvre", t => [.5, "pince", prise(t, .5, .8)], 1.6, d => d === "ouvert");
  return r; }"""
with sync_playwright() as pw:
    nav = ouvrir(pw); erreurs = []
    p = nav.new_page(viewport={"width": 1280, "height": 720}); p.set_default_timeout(30_000); p.on("pageerror", lambda e: erreurs.append(str(e).split("\n")[0]))
    p.goto(base + "/hologramme.html"); p.wait_for_function("window.__holo && __holo.objet")
    p.evaluate("() => { __holo.S.qualiteFixe = true; __holo.FX.actif = false; __holo.ouvrirPresentoir(); }")
    p.wait_for_function("__holo.PRESENTOIR.ouvert && __holo.PRESENTOIR.etat.liste.length === 10"); p.evaluate("() => { __holo.S.pause = true; }"); p.evaluate("() => {" + MAINS_JS + "}")
    for nom, (n, vus) in p.evaluate(ESSAIS).items():
        print(nom, ":", "au moins 32 fois sur 40" if n >= 32 else f"SEULEMENT {n} fois sur 40", *([n, vus] if os.environ.get("DETAIL") else []))
    print("erreurs de la page :", erreurs)
sys.stdout.flush(); os._exit(0)
