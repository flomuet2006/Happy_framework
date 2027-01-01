import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# HAPPY-DEV : combien de temps encore (sans IA ni navigateur), puis regarder le résultat dans un vrai navigateur, et Internet.
import os, shutil, sys, tempfile, time
os.environ["HOME"] = os.environ["USERPROFILE"] = tempfile.mkdtemp(prefix="home_dev_voir_")
if os.name == "nt": os.makedirs(os.path.join(os.environ["USERPROFILE"], "AppData", "Local"), exist_ok=True)      # Edge refuse de s'ouvrir sans ce dossier
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE)
import happy_dev_temps as T

print("=== 1) le temps qui reste")
H = [0.0]
def jouer(m, codes, s=10, tests=60):
    """Un chantier de deux points : la liste, des réponses, les tests, la relecture, la fin."""
    vus = []
    def note(e): r = m.estimer(e); vus.append((H[0] - m.debut - m.pauses, r)); return r
    note("liste"); H[0] += s; m.appel("lecture", s); m.liste(2, 2); note("code")
    for _ in range(codes): H[0] += s; m.appel("code", s); note("code")
    note("tests"); H[0] += tests; m.tests(tests); note("relecture"); H[0] += s; m.appel("lecture", s); m.relecture(0); m.liste(2, 0); note("code"); H[0] += s; m.appel("code", s)
    return vus, m.ecoule()
m = T.Minuterie([], True, horloge=lambda: H[0]); vus, total = jouer(m, 6)
print("ne recule jamais :", all(a[1]["part"] <= b[1]["part"] for a, b in zip(vus, vus[1:])), "| jamais plein avant la fin :", max(r["part"] for _, r in vus) < 0.99, "| à la fin, presque plein :", vus[-1][1]["part"] > 0.8)
histoire = []
for _ in range(6):
    m = T.Minuterie(histoire, True, horloge=lambda: H[0]); vus, total = jouer(m, 9, 5, 200); histoire = T.apprendre(histoire, m)
juste = [r["bas"] * 0.9 <= total - e <= r["haut"] * 1.1 for e, r in vus[1:]]
print("après six chantiers semblables, l'annonce contient le vrai temps :", sum(juste), "sur", len(juste), "|", histoire[-1])
m = T.Minuterie(histoire, True, horloge=lambda: H[0]); avant = m.ecoule(); H[0] += 3600; m.pause(3600); print("une heure de quota ne compte pas :", m.ecoule() == avant)
m = T.Minuterie([], False, horloge=lambda: H[0]); m.liste(1, 1); [m.appel("code", 10) for _ in range(30)]; print("bien plus long que prévu, il ne dit pas « fini » :", m.estimer("code")["haut"] > 60)
print("histoire abîmée :", T.Minuterie([None, {"happy": True}, {"happy": True, "code": "x" and 0}], True).estimer("code")["haut"] > 0)

import happy as j
import happy_dev as D
_OUVERT, D._ouvert_ici = D._ouvert_ici, lambda: True
import happy_dev_points as P
import happy_dev_voir as V
import happy_recherche
import happy_vision
print("\n=== 2) l'endroit à regarder")
print(V.chemin("web/index.html > Travail > Réglages"), V.chemin("« Jouer »"), V.chemin("index.html puis Jouer puis `Rejouer`"), V.chemin(""))

from playwright.sync_api import sync_playwright
from page_test import ouvrir
with sync_playwright() as pw:                                          # sans navigateur, la suite s'arrête ici, ignorée
    ouvrir(pw).close()
print("\n=== 3) ce qui se voit")
F = {"index.html": b"<link rel=stylesheet href=s.css><h1>Jeu</h1><button onclick='document.body.append(document.createElement(\"i\"));zz()'>Jouer</button><div class=n>Un nom beaucoup trop long</div><p class=g>presque rien</p><script src=absent.js></script><img src='https://exemple.invalid/x.png'>",
     "s.css": b".n{width:60px;overflow:hidden;white-space:nowrap;text-overflow:ellipsis}.g{color:#eee}"}
r = V.page_web(F.get, "index.html", ["Jouer", "Absent"]); print(V.bilan(r)); print("photo :", len(r["photo"]) > 2000, "| déjà là avant, donc pas compté :", repr(V.bilan(r, r).split("\n")[-1][:20]))
r = V.page_web({"index.html": b"<meta charset=utf-8><button onclick='document.querySelector(\"div\").hidden=false'>Param\xc3\xa8tres</button><div hidden><h3>Th\xc3\xa8me</h3><p>Rouge</p></div>"}.get, "index.html", ["Réglages", "Général", "Thème"]); print("autre nom, onglet absent, titre :", r["faits"], repr(r["bloque"]))
print("page vide :", V.page_web({"index.html": b""}.get, "index.html", [])["defauts"])

print("\n=== 4) dans un chantier : il regarde, corrige, puis finit")
D.ias = lambda: [{"id": "a", "nom": "IA A"}, {"id": "b", "nom": "IA B"}]
CODE, VU, YEUX = [], [], []
import happy_dev_methode as M
def appeler(f, messages):
    if messages[0]["content"] in (M.EPREUVES_PY, M.EPREUVES_JS, M.LECON, D._pieges().RECHERCHE): return "RIEN"
    s = messages[0]["content"]
    if s == P.LISTE: return "- Un titre lisible"
    if s == P.MANQUE: return "RIEN"
    VU.append(("relire" if s == P.RELECTURE else "code", messages[-1]["content"]))
    return "1: OUI | <h1>" + ("Salut</h1>" if s == P.RELECTURE else "") if s == P.RELECTURE else CODE.pop(0)
D._appeler = appeler
happy_vision.regarder_image = lambda url, consigne, demande, jetons, description: YEUX.append(demande) or ("- le titre ne se voit pas" if len(YEUX) == 1 else "RIEN À SIGNALER")
def fini(i):
    fin = time.time() + 60
    while time.time() < fin:
        if i not in D._travaux and D._charger(i)["etat"] == "libre": return D._charger(i)
        time.sleep(0.02)
    raise SystemExit("trop long")
c = D.regler("nouveau_projet", "Salut")["chantier"]; i = c["id"]
CODE[:] = ["ACTION: creer index.html\n<<<<<<< CONTENU\n<h1 style='color:#fefefe'>Salut</h1>\n>>>>>>> FIN\nACTION: tester", "ACTION: remplacer index.html\n<<<<<<< AVANT\ncolor:#fefefe\n=======\ncolor:#111111\n>>>>>>> APRES\nACTION: tester", "ACTION: fini Le titre se voit."]
D.regler("envoyer", {"id": i, "texte": "Un titre lisible"}); c = fini(i); vues = [e for e in c["messages"][-1]["etapes"] if e["verbe"] == "regarder"]
print([(e["ok"], e["bilan"]) for e in vues], "|", c["messages"][-1]["texte"])
print("l'IA qui code l'a su :", "le titre ne se voit pas" in VU[-3][1] or any("le titre ne se voit pas" in x for g, x in VU if g == "code"), "| la relecture aussi :", any("CE QUI SE VOIT À L'ÉCRAN" in x for g, x in VU if g == "relire"))
print("photo servie :", D.regler("vue", {"id": i, "fichier": vues[-1]["photo"]})["image"][:23], "|", D.regler("vue", {"id": i, "fichier": "../chantier.json"})["message"])
print("le temps est parti du chantier :", "temps" not in c, "| appris :", [(h["happy"], h["points"]) for h in j.happy_disque.lire_json(D._histoire_chemin(), [], list)] if hasattr(j, "happy_disque") else len(D.happy_disque.lire_json(D._histoire_chemin(), [], list)))

print("\n=== 5) Internet : seulement les adresses trouvées ou données par toi")
happy_recherche.peut_chercher = lambda: True; happy_recherche.cle_definie = lambda: True
happy_recherche.rechercher_web = lambda q: f"[1] Doc de {q} (https://doc.exemple.fr/canvas)."; happy_recherche.lire_page = lambda u: "Contenu de " + u
moi = {}
print(D._internet(c, moi, "internet", "canvas javascript"), "|", D._internet(c, moi, "page", "https://doc.exemple.fr/canvas"))
for a in ("https://mechant.exemple/?code=secret", ""):
    try: print(D._internet(c, moi, "page", a))
    except D.Refus as e: print("refusé :", e)
try: D._internet(c, moi, "internet", "x" * 400)
except D.Refus as e: print("refusé :", e)
try:
    for _ in range(9): D._internet(c, moi, "internet", "encore")
except D.Refus as e: print("refusé :", e)
shutil.rmtree(os.environ["HOME"], ignore_errors=True)
sys.stdout.flush(); os._exit(0)
