import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# Les gestes de l'atelier : chacun fait ce qu'il annonce, et rien d'autre, même avec des mains qui tremblent, une pince mal fermée,
# une main en retard sur l'autre, des images perdues, ou MediaPipe qui confond la gauche et la droite.
import os, shutil, sys
os.environ["HOME"] = os.path.abspath("home_gestes_holo"); shutil.rmtree(os.environ["HOME"], ignore_errors=True); os.makedirs(os.environ["HOME"])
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
  const o = __holo.objet, u = o.userData, M = __holo.MANIP, h = HASARD; let T = performance.now(); performance.now = () => T;      // l'horloge avance à la main
  const doux = (t, a, b) => { const x = Math.max(0, Math.min(1, (t - a) / (b - a))); return x * x * (3 - 2 * x); };
  const zero = () => { for (let i = 0; i < 3; i++) { T += 400; __holo.lireMains([]); } M.resteX = M.resteY = 0; u.echelle = 1; u.cible = u.eclate = 0; u.decaleCible?.set(0, 0, 0); u.pieceIso = null; T += 400; };
  const vu = () => ({ tourner: Math.hypot(M.resteX, M.resteY) > .12, agrandir: Math.abs(u.echelle - 1) > .06, separer: u.cible > .06, deplacer: u.decaleCible?.length() > .04, isoler: !!u.pieceIso });
  const jouer = (forme, nb, graine) => {
    h.g = 1000 + graine * 7919; const al = () => h.suivant(), bruit = .0025 + al() * .004, ips = 15 + al() * 15, mou = .86 + .14 * al(), penche = (al() - .5) * 1.2, retard = al() * .6, sens = al() < .5 ? -1 : 1;
    for (let t = 0; t < 3; ) {
      const pas = (.7 + al() * .6) / ips; t += pas; T += pas * 1000;
      const va = doux(t, .95, 2.2), prise = d => mou * doux(t, .5 + d, .68 + d) * (1 - doux(t, 2.45 + d / 3, 2.65 + d / 3));
      const l = nb === 2 ? [MAIN("Left", .4 - .13 * va, .5, forme, prise(0), { bruit, penche }), MAIN("Right", .6 + .13 * va, .5, forme, prise(retard), { bruit, penche: -penche })] : [MAIN("Right", .5 + sens * .16 * va, .5, forme, prise(0), { bruit, penche })];
      if (al() < .06) l.pop();                                       // image perdue
      if (al() < .08 && l.length === 2) l[1].cote = l[0].cote;       // deux mains « gauches »
      if (al() < .5) l.reverse();
      __holo.lireMains(l);
    }
    T += 300; __holo.lireMains([]);
  };
  const N = 25, r = {};
  for (const [geste, forme, nb] of [["tourner", "pince", 1], ["agrandir", "pince", 2], ["deplacer", "poing", 1], ["separer", "poing", 2]]) {
    let seul = 0; for (let i = 0; i < N; i++) { zero(); jouer(forme, nb, i); const e = vu(); if (e[geste] && Object.entries(e).every(([k, v]) => k === geste || !v)) seul++; }
    r[geste] = seul + " essais sur " + N;
  }
  zero(); jouer("ouverte", 1, 1); jouer("ouverte", 2, 2); r["main ouverte : rien"] = !Object.values(vu()).some(Boolean);
  // deux mains : l'une lâche avant l'autre, qui continue de bouger ; puis un autre geste à la suite
  zero(); const va = (n, f) => { for (let i = 0; i <= n; i++) { T += 40; __holo.lireMains(f(i / n)); } };
  va(10, () => [MAIN("Left", .4, .5, "pince"), MAIN("Right", .6, .5, "pince")]); va(12, k => [MAIN("Left", .4 - .1 * k, .5, "pince"), MAIN("Right", .6 + .1 * k, .5, "pince")]);
  const e = u.echelle; va(12, k => [MAIN("Left", .3, .5), MAIN("Right", .7 - .3 * k, .5 + .2 * k, "pince")]); const sage = Math.abs(u.echelle - e) < .02 && Math.hypot(M.resteX, M.resteY) < .01;
  va(8, () => [MAIN("Left", .4, .5), MAIN("Right", .6, .5)]); va(8, () => [MAIN("Left", .4, .5, "poing"), MAIN("Right", .6, .5, "poing")]); va(12, k => [MAIN("Left", .4 - .12 * k, .5, "poing"), MAIN("Right", .6 + .12 * k, .5, "poing")]);
  r["une main lâche : rien ne part"] = sage; r["puis les pièces se séparent, sans changer de taille"] = u.cible > .3 && Math.abs(u.echelle - e) < .02;
  return r; }"""
with sync_playwright() as pw:
    nav = ouvrir(pw); erreurs = []
    p = nav.new_page(viewport={"width": 1280, "height": 720}); p.set_default_timeout(30_000); p.on("pageerror", lambda e: erreurs.append(str(e).split("\n")[0]))
    p.goto(base + "/hologramme.html"); p.wait_for_function("window.__holo")
    p.evaluate("() => { __holo.S.qualiteFixe = true; __holo.FX.actif = false; __holo.montrerObjet('mark2'); }")
    p.wait_for_function("__holo.objet && __holo.objet.userData.assetKey === 'mark2' && !__holo.objet.userData.assemblageInitial")
    p.evaluate("() => { __holo.S.pause = true; }"); p.evaluate("() => {" + MAINS_JS + "}")
    for nom, valeur in p.evaluate(ESSAIS).items():
        print(nom, ":", valeur)
    print("à la voix :", [next(cmd["cmd"] for motif, cmd in H._RE_COMMANDES if motif.search(x)) for x in ("recentre", "remets-le au centre", "remets l'armure au milieu")])
    print("erreurs de la page :", erreurs)
sys.stdout.flush(); os._exit(0)
