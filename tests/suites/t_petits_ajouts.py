import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# Le thème changé à la voix (jusque dans la vraie page) et « regarde-moi » : la webcam, où qu'elle soit déjà prise, seulement quand on le demande.
import sys, os, io, time, base64
os.environ["HOME"] = os.path.abspath("home_petits_%d" % int(time.time())); os.makedirs(os.environ["HOME"], exist_ok=True)
for v in ("JARVIS_TEST", "JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE", "JARVIS_SANS_BILAN"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE); sys.path.insert(0, os.path.join(RACINE, "tests", "outils"))
from types import SimpleNamespace as NS
import numpy as np
from PIL import Image
from playwright.sync_api import sync_playwright
from page_test import ouvrir
import webcam_tablette as W
import happy as j, happy_gestes as G, happy_hologramme as H, happy_modes as M, happy_polyglotte as P, happy_serveur as SRV, happy_vision as V, happy_visage as VI
j.notifier = lambda *a, **k: None
theme = lambda p: M.traiter_reflexe(p.lower(), p)
voir = lambda p: V.traiter_reflexe(p.lower(), p)

print("=== 1) le thème à la voix")
j.CONFIG["themes_perso"] = [{"id": "z1", "nom": "Été 2026", "accent": "#ff8800", "second": "#00ffff", "fond": "#080400"}]
for p in ("Mets le thème violet", "thème rouge", "change de thème", "thème précédent", "mets-toi en vert", "passe en clair", "mode sombre", "mets le thème bleu blanc rouge", "thème été 2026", "mets le thème pizza"):
    print(f"  {p} :", theme(p), "|", j.CONFIG["theme_couleur"], j.CONFIG.get("theme_mode"))
print("  la liste :", theme("quels thèmes as-tu ?")[:60])
print("  pas pour lui :", [p for p in ("mets la lumière en rouge", "mets-toi en français", "le thème de mon exposé est la révolution", "clair", "sombre", "change la couleur de la lampe en bleu", "c'est clair", "quel est le thème de ce texte",
      "trouve un thème pour ma soirée", "fais une affiche en bleu", "mets la télé en sombre", "montre les thèmes du cours") if theme(p)])
import re
palette = open(os.path.join(RACINE, "web", "palette.js"), encoding="utf-8").read()
print("  mêmes noms que la page :", all(re.search(rf'\b{c}:\s*{{ libelle: "{re.escape(n)}"', palette) for c, (n, _) in M.THEMES.items()), "| mêmes thèmes :", set(M.THEMES) == set(SRV.Controleur.THEMES_PRETS))
M.choisir("travail"); theme("thème rose"); print("  dans un mode qui a ses couleurs, ta couleur passe devant :", M.valeurs()["couleur"]); M.remettre_origine("travail"); M.choisir("nuit"); print("  la nuit :", theme("mets le thème clair")); M.choisir("perso")

print("=== 2) dans les autres langues")
for l, ps in {"en": ("switch to the red theme", "dark mode", "look at me", "what am I holding?", "night mode"), "es": ("pon el tema rojo", "modo oscuro", "mírame"), "de": ("Design blau", "Dunkelmodus", "schau mich an"), "ja": ("テーマを赤にして", "ダークモードにして", "青いテーマにして", "私を見て")}.items():
    print(" ", l, [(f := P.en_francais(p, l)) and (theme(f) or ("la webcam" if V._RE_MOI.match(M._norm(f)) else f)) for p in ps])
M.choisir("perso"); theme("thème cyan")                           # « night mode » vient d'allumer la nuit

print("=== 3) « regarde-moi »")
DEMANDES = []; ouvertures = []
j.client_ia = object(); V._yeux = lambda: [("groq", lambda messages, **k: (DEMANDES.append(messages), (NS(choices=[NS(message=NS(content="Tu portes un pull bleu."))]), "x"))[1])]
class Flux:
    def __init__(self, image): self._i, self.n, self.ferme = image, 0, False
    @property
    def image(self): self.n += 1; return self._i
    def fermer(self): self.ferme = True; ouvertures.append("rendue")
photo = np.zeros((480, 640, 3), "uint8"); photo[:, :, 0] = 200; photo[::7, :, 1] = 180
sys.modules.setdefault("cv2", NS())                                 # le vrai n'est pas là partout : la webcam est fausse de toute façon
VI._ouvrir_camera = lambda cv2: (ouvertures.append("ouverte"), Flux(photo))[1]
def envoyee(): return Image.open(io.BytesIO(base64.b64decode(DEMANDES[-1][1]["content"][1]["image_url"]["url"].split(",")[1]))).convert("RGB")
r = voir("Regarde-moi"); print("  ", r); print("  sans rien d'ouvert :", r, ouvertures, "| couleurs à l'endroit :", envoyee().getpixel((300, 201))[2] > 150, "| la question part avec :", DEMANDES[-1][1]["content"][0]["text"])
for p in ("Tu me vois ?", "Qu'est-ce que je tiens dans la main ?", "comment tu me trouves ?", "décris-moi", "tu peux me regarder ?", "comment je suis habillé ?"): DEMANDES.clear(); voir(p); print(f"  {p}", len(DEMANDES) == 1)
DEMANDES.clear(); print("  pas pour lui :", [p for p in ("décris-moi la photosynthèse", "regarde-moi ce message", "regarde moi la météo", "je porte plainte") if voir(p)])
G._etat["vue"] = (photo, time.time()); ouvertures.clear(); voir("regarde-moi"); print("  la webcam sert aux gestes : son image, sans l'ouvrir une deuxième fois :", ouvertures == [], len(DEMANDES)); G._etat.pop("vue")
voir("quel temps fait-il"); DEMANDES.clear(); print("  l'IA seule ne peut pas regarder :", j.OUTILS_DISPONIBLES["regarder_webcam"](question="x"), len(DEMANDES))
voir("est-ce que ma coiffure est bien ?"); print("  mais si tu en parles, oui :", j.OUTILS_DISPONIBLES["regarder_webcam"](question="La coiffure ?"))
j._local_lecteur.distant = True; ouvertures.clear(); print("  de loin, jamais :", voir("regarde-moi"), j.OUTILS_DISPONIBLES["regarder_webcam"](question="x")[:45], ouvertures); j._local_lecteur.distant = False
VI._ouvrir_camera = lambda cv2: Flux(np.zeros((480, 640, 3), "uint8")); print("  cache fermé :", voir("regarde-moi")); VI._ouvrir_camera = lambda cv2: None; print("  webcam muette :", voir("regarde-moi")[:28])
yeux, V._yeux = V._yeux, lambda: []; print("  sans IA qui voit :", voir("regarde-moi")[:75]); V._yeux = yeux
print("  aucune photo gardée :", [f for d, _, fs in os.walk(os.environ["HOME"]) for f in fs if f.lower().endswith((".jpg", ".png", ".jpeg"))])
print("  jamais dans un plan, réservé aux IA avec compte :", "regarder_webcam" in j._agent.INTERDITS if getattr(j, "_agent", None) else None, "regarder_webcam" in j._confiance.PRIVES)

if isinstance(sys.modules["cv2"], NS): del sys.modules["cv2"]
print("=== 4) dans les vraies pages")
erreurs = []
with sync_playwright() as pw:
    nav = ouvrir(pw); _srv, url = SRV.lancer_serveur(); p = nav.new_page(viewport={"width": 1280, "height": 720}); p.on("pageerror", lambda e: erreurs.append(str(e).split("\n")[0])); p.goto(url)
    attendre = lambda js: p.wait_for_function(js, timeout=25_000)
    fin = time.time() + 20
    while not SRV.CTRL._abonnes and time.time() < fin: time.sleep(.2)
    time.sleep(1); couleur = lambda: p.evaluate("getComputedStyle(document.documentElement).getPropertyValue('--accent').trim()"); avant = couleur()
    print("  dit :", theme("mets le thème rouge")); time.sleep(1); print("  la page change tout de suite :", avant, "->", couleur()); theme("passe en clair"); time.sleep(1); print("  en clair :", p.evaluate("document.documentElement.dataset.mode")); theme("passe en sombre"); p.close()
    h = nav.new_page(viewport={"width": 1280, "height": 720}); h.on("pageerror", lambda e: erreurs.append(str(e).split("\n")[0])); h.add_init_script(W.PAGE); H.definir_fenetre(lambda oui: None); H.traiter_reflexe("montre la tablette", "montre la tablette")
    h.goto(url.split("?")[0].rstrip("/") + "/hologramme.html"); h.wait_for_function("window.__holo && __holo.S.page", timeout=30_000); h.evaluate("l => FAUSSE.charger(l)", [W.adresse(W.image())]); time.sleep(1)
    DEMANDES.clear(); ouvertures.clear(); print("  l'hologramme tient la webcam, il donne son image :", voir("regarde-moi"), envoyee().size, "| pas de deuxième ouverture :", ouvertures == [])
    print("  erreurs :", erreurs); nav.close()
sys.stdout.flush(); os._exit(0)
