import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# Mode démo vidéo : vraie chaîne happy.py (réflexe, crochets voix/écoute) -> MP4 vertical encodé par ffmpeg.
# L'écran est simulé (pas d'affichage pendant les tests) ; les voix sont de vrais WAV.
import sys, os, time, wave, math, subprocess, re
from types import SimpleNamespace as NS
os.environ["HOME"] = os.path.abspath("home_demo_%d" % int(time.time())); os.makedirs(os.environ["HOME"], exist_ok=True)
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE)
import numpy as np
from PIL import Image, ImageGrab
import happy as j
DIT = []
PARLER_VRAI = j.parler
j.parler = lambda t, *a, **k: DIT.append(t)
j._prononcer = lambda *a: None
j.notifier = lambda *a, **k: None
import happy_demo as D
print("module branché :", j._demo is D, "| crochets prêts :", j.CROCHETS_VOIX == [] and j.CROCHETS_ECOUTE == [])
j.CONFIG["demo_dossier"] = os.path.join(os.environ["HOME"], "Demos")
j.CONFIG["demo_capture_ffmpeg"] = False      # écran simulé (capture de secours) : les tests ne filment pas ton vrai écran

# écran simulé : une image qui change de couleur (comme une fenêtre qui bouge)
n_capt = [0]
def fausse_capture(*a, **k):
    n_capt[0] += 1
    return Image.new("RGB", (1920, 1080), (40, 60 + (n_capt[0] * 7) % 150, 90))
ImageGrab.grab = fausse_capture

def wav(nom, duree, freq, taux):
    t = np.arange(int(duree * taux)) / taux
    a = (0.4 * np.sin(2 * math.pi * freq * t) * (0.6 + 0.4 * np.sin(2 * math.pi * 3 * t))).astype(np.float32)
    chemin = os.path.join(os.environ["HOME"], nom)
    with wave.open(chemin, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(taux); w.writeframes((a * 32767).astype("<i2").tobytes())
    return chemin

# lecture audio neutralisée (pas de haut-parleur pendant les tests) : seul le crochet compte
j.subprocess = NS(Popen=lambda *a, **k: NS(wait=lambda: 0), CREATE_NO_WINDOW=0, run=subprocess.run)
j.WINDOWS = False
def jarvis_dit(texte, duree):
    chemin = wav("voix.wav", duree, 220, 24000)
    j._TEXTE_WAV[chemin] = texte
    j._jouer_fichier_audio(chemin)
    time.sleep(duree)
class Audio:
    def __init__(s, duree):
        c = wav("micro.wav", duree, 440, 16000)
        with wave.open(c) as w:
            s.sample_rate, s.sample_width, s.b = w.getframerate(), w.getsampwidth(), w.readframes(w.getnframes())
    def get_raw_data(s): return s.b
j._reconnaitre_texte = lambda r, a: PHRASE[0]
PHRASE = [""]
def tu_dis(texte, duree):
    PHRASE[0] = texte
    time.sleep(duree + 0.6)
    j.LATENCE["fin_parole"] = time.time() - 0.6
    return j.reconnaitre(None, Audio(duree))

print("\n=== 1) réflexes")
for phrase in ("enregistre une démo", "Happy, lance la démo", "active le mode démo", "fais-moi une démo de Python",
               "c'est quoi le mode démo ?", "arrête la démo", "arrête l'enregistrement"):
    print(f"  {phrase!r:35} ->", "début" if D._RE_DEBUT.search(D._norm(phrase)) else
          ("fin" if D._RE_FIN.search(D._norm(phrase)) else "rien"))
print("arrêt sans démo :", D.traiter_reflexe("arrête la démo"))

print("\n=== 2) enregistrement par la vraie chaîne (traiter_commande) — montage « classique »")
j.CONFIG["demo_style"] = "classique"
j.traiter_commande("Happy, enregistre une démo")
TMP = [D._session.tmp]
print("réponse :", DIT[-1][:60])
print("enregistre :", D.etat()["actif"], "| crochets posés :", len(j.CROCHETS_VOIX), len(j.CROCHETS_ECOUTE))
jarvis_dit("C'est parti, j'enregistre.", 1.2)
texte = tu_dis("Quel temps fait-il à Lyon ?", 1.0)
j.traiter_commande  # (la question irait à l'IA ; ici seule la voix compte)
jarvis_dit("Grand soleil à **Lyon** ☀️, quatorze degrés.", 1.5)
texte = tu_dis("Arrête la démo.", 0.8)
j.traiter_commande(texte)
print("réponse :", DIT[-1][:60])
print("crochets retirés :", j.CROCHETS_VOIX == [] and j.CROCHETS_ECOUTE == [])
for _ in range(240):
    if not D.etat()["fabrication"]:
        break
    time.sleep(0.25)
e = D.etat()
print("message :", re.sub(r":.*", ": CHEMIN", e["message"]))
print("annonce :", DIT[-1])

print("\n=== 3) la vidéo")
dossier = j.CONFIG["demo_dossier"]
mp4 = [f for f in os.listdir(dossier) if f.endswith(".mp4")]
print("fichiers mp4 :", len(mp4))
chemin = os.path.join(dossier, mp4[0])
ff = D.trouver_ffmpeg()
info = subprocess.run([ff, "-hide_banner", "-i", chemin], capture_output=True, text=True).stderr
print("vidéo h264 1080x1920 :", bool(re.search(r"Video: h264.*1080x1920", info)), "| son aac :", "Audio: aac" in info)
dur = re.search(r"Duration: 00:00:(\d+\.\d+)", info)
print("durée cohérente (5 à 12 s) :", bool(dur and 5 <= float(dur.group(1)) <= 12))
print("captures d'écran faites :", n_capt[0] > 20, "| images temporaires effacées :", not os.path.exists(TMP[0]))

def image(t):
    png = os.path.join(os.environ["HOME"], "i.png")
    subprocess.run([ff, "-v", "error", "-y", "-ss", str(t), "-i", chemin, "-frames:v", "1", png], check=True)
    return np.asarray(Image.open(png).convert("RGB")).astype(int)
def dore(img):      # tes phrases : texte crème (255, 236, 190) dans la zone des sous-titres
    z = img[1350:1820]
    return int(((z[..., 0] > 235) & (z[..., 1] > 215) & (z[..., 1] < 250) & (z[..., 2] > 160) & (z[..., 2] < 215)).sum())
def blanc(img):
    z = img[1350:1820]
    return int(((z[..., 0] > 235) & (z[..., 1] > 235) & (z[..., 2] > 235)).sum())
img_j = image(0.8)
images = {t: image(t) for t in (1.6, 2.0, 2.4, 2.8, 3.2)}
img_t = max(images.values(), key=dore)
print("sous-titre de HAPPY (blanc) au début :", blanc(img_j) > 2000, "| pas de doré :", dore(img_j) < 300)
print("ta phrase (dorée) ensuite :", dore(img_t) > 1500)
print("écran visible dans le cadre :", abs(int(img_t[600, 540, 2]) - 90) < 25)
# son : la piste ne doit contenir QUE les voix (silence ailleurs)
wavsortie = os.path.join(os.environ["HOME"], "son.wav")
subprocess.run([ff, "-v", "error", "-y", "-i", chemin, "-ac", "1", "-ar", "8000", wavsortie], check=True)
with wave.open(wavsortie) as w:
    a = np.frombuffer(w.readframes(w.getnframes()), "<i2").astype(float) / 32768
niv = [float(np.sqrt(np.mean(a[i:i + 800] ** 2))) for i in range(0, len(a) - 800, 800)]
print("voix présentes :", sum(n > 0.05 for n in niv) >= 25, "| silences entre les voix :", sum(n < 0.005 for n in niv) >= 5)

print("\n=== 4) démo automatique : questions (voix « Piper »), vraies commandes, pauses voulues, blancs coupés — montage « pro »")
j.CONFIG["demo_style"] = "pro"
SYNTH = []
def faux_piper(texte, chemin, silence_avant=0.0, piper_seul=False):     # pas de vraie voix Piper en test
    SYNTH.append(("piper" if piper_seul else "jarvis", texte))
    duree = 0.5 + 0.03 * len(texte)
    t = np.arange(int(duree * 22050)) / 22050
    a = (0.35 * np.sin(2 * math.pi * (300 if piper_seul else 200) * t)).astype(np.float32)
    with wave.open(chemin, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(22050); w.writeframes((a * 32767).astype("<i2").tobytes())
    return True
j._synthese_piper_vers = faux_piper
j.PIPER_DISPONIBLE = True
def parler_lent(texte, *a, **k):          # HAPPY « réfléchit » 1,5 s puis parle : des blancs à couper
    DIT.append(texte)
    time.sleep(1.5)
    chemin = os.path.join(os.environ["HOME"], "rep.wav")
    faux_piper(texte, chemin)
    j._jouer_fichier_audio(chemin)
    with wave.open(chemin) as w:
        time.sleep(w.getnframes() / w.getframerate())
j.parler = parler_lent
D.SCENES["essai"] = ("Essai", ["Mets un minuteur de 2 minutes.", 2, "Annule le minuteur."])
j.CONFIG["demo_scenes"] = ["essai"]
j.CONFIG["demo_intro"] = "Bonjour, voici une démo."
j.CONFIG["demo_conclusion"] = "Merci."
for f in os.listdir(dossier):
    os.remove(os.path.join(dossier, f))
print("réflexe :", D.traiter_reflexe("Happy, lance la démo automatique"))
print("mot de réveil en sourdine :", j.SOURDINE_REVEIL.is_set())
SES = [None]
for _ in range(2400):                       # jusqu'à 4 min : le montage « pro » est lent sur une petite machine
    SES[0] = D._session or SES[0]
    if not (D.etat()["auto"] or D.etat()["fabrication"]):
        break
    time.sleep(0.1)
brut = SES[0].fin - SES[0].debut
attendu = sum(len(a) for _, a, _ in SES[0].voix + SES[0].paroles) / D.TAUX_AUDIO + 2      # voix + pause voulue
print("sourdine levée à la fin :", not j.SOURDINE_REVEIL.is_set())
print("ce que HAPPY a dit :", [t[:40] for t in DIT if t.startswith(("Bonjour, voici", "Minuteur", "Merci"))][-4:])   # (sans le bilan du soir éventuel)
print("tes questions dites par Piper :", [t for q, t in SYNTH if q == "piper"])
mp4 = [f for f in os.listdir(dossier) if f.endswith(".mp4")]
chemin = os.path.join(dossier, mp4[0])
info = subprocess.run([ff, "-hide_banner", "-i", chemin], capture_output=True, text=True).stderr
dur = re.search(r"Duration: 00:0(\d):(\d+\.\d+)", info)
duree_video = int(dur.group(1)) * 60 + float(dur.group(2))
contenu = duree_video - 1.8                    # sans la carte de fin du montage pro (1,8 s)
ouverture = contenu - 2.5 > 8                  # l'ouverture choc (2,5 s) n'est ajoutée qu'aux vidéos de plus de 8 s
if ouverture:
    contenu -= 2.5
print("blancs coupés (vidéo plus courte d'au moins 2,5 s) :", contenu < brut - 2.5,
      "| rien d'utile coupé (voix + pause voulue tiennent dans la vidéo) :", contenu >= attendu)
img = image(duree_video * 0.45)
z = img[196:240, 600:1040]
print("titre de scène affiché en haut à droite :", int(((z[..., 0] < 140) & (z[..., 1] > 180) & (z[..., 2] > 220)).sum()) > 150)

print("  miniature créée (1080×1920) :", any(f.endswith("_couverture.png") and Image.open(os.path.join(dossier, f)).size == (1080, 1920)
                                            for f in os.listdir(dossier)))
print("  ouverture choc + carte de fin (1,8 s) ajoutées :", ouverture and duree_video >= attendu + 1.6 + 2.5)
fin = image(duree_video - 0.9)
print("  la question de fin, en grand (texte doré) :", int(((fin[740:1100, :, 0] > 230) & (fin[740:1100, :, 1] > 160) & (fin[740:1100, :, 1] < 215) & (fin[740:1100, :, 2] < 110)).sum()) > 1500)
debut = image(0.7)
print("  accroche en gros au début (texte doré) :", int(((debut[500:950, :, 0] > 230) & (debut[500:950, :, 1] > 160) & (debut[500:950, :, 1] < 215) & (debut[500:950, :, 2] < 110)).sum()) > 3000)
subprocess.run([ff, "-v", "error", "-y", "-i", chemin, "-ac", "1", "-ar", "8000", wavsortie], check=True)
with wave.open(wavsortie) as w:
    a = np.frombuffer(w.readframes(w.getnframes()), "<i2").astype(float) / 32768
niv = np.array([float(np.sqrt(np.mean(a[i:i + 800] ** 2))) for i in range(0, len(a) - 800, 800)])
print("  musique sous les voix (jamais de vrai silence au milieu) :", (niv[10:-40] > 0.002).all())

print("\n=== 5) montage pro : cadrage intelligent, mots au rythme de la voix, musique, effets")
import happy_demo_pro as P
# cadrage : un petit carré qui bouge en bas à droite de l'écran -> la caméra virtuelle s'en approche
dossier_img = os.path.join(os.environ["HOME"], "cadrage"); os.makedirs(dossier_img, exist_ok=True)
images_c = []
for k in range(60):
    im = Image.new("RGB", (1920, 1080), (30, 40, 60))
    from PIL import ImageDraw as _ID
    _ID.Draw(im).rectangle([1500 + (k % 10) * 8, 800, 1560 + (k % 10) * 8, 860], fill=(255, 200, 0))
    c = os.path.join(dossier_img, f"{k}.jpg"); im.save(c); images_c.append((k / 12, c))
faux = NS(video=None, images=images_c, souris=[])
cx, cy, zz, _ = P.trajectoire(faux, [(0.0, 5.0, 0.0)], 150)
print(f"  la caméra va vers ce qui bouge : x {cx[120]:.2f} (carré ≈ 0,80), y {cy[120]:.2f} (≈ 0,77), zoom {zz[120]:.2f} (> 1,3) :",
      cx[120] > 0.7 and cy[120] > 0.65 and zz[120] > 1.3)
print("  mouvement de caméra doux (pas d'à-coup) :", float(np.max(np.abs(np.diff(cx)))) < 0.02)
rect = P.cadrer(np.zeros((1080, 1920, 3), np.uint8), 0.99, 0.99, 1.5)
print("  le cadre reste dans l'écran et fait 1080×1500 :", rect.shape == (1500, 1080, 3))
# mots : une phrase avec une pause au milieu -> les mots d'après la pause commencent après elle
voix = np.concatenate([np.sin(np.arange(int(0.8 * 48000)) * 0.05) * 0.3, np.zeros(48000), np.sin(np.arange(int(0.8 * 48000)) * 0.05) * 0.3])
faux = NS(voix=[(0.0, voix.astype(np.float32), "Bonjour à tous. Voici HAPPY en 2026")], paroles=[])
mots = P.mots_dates(faux, [(0.0, 10.0, 0.0)])
print("  mots :", [w["mot"] for w in mots])
print("  « Voici » commence après la pause (≥ 1,7 s) :", next(w for w in mots if w["mot"] == "Voici")["debut"] >= 1.7)
print("  mots importants colorés :", [w["mot"] for w in mots if w["imp"]])
blocs = P.blocs_de_mots(mots, P.D._police(70))
print("  blocs de 2 lignes au plus :", all(max(w["ligne"] for w in b["mots"]) <= 2 for b in blocs))
m = P.musique(6.0)
print("  musique générée (6 s, sans saturation) :", len(m) == 6 * 48000 and float(np.max(np.abs(m))) <= 1.0001 and float(np.std(m)) > 0.05)
print("  effets : whoosh et impact :", len(P.whoosh()) > 0 and len(P.impact()) > 0)

print("\n=== 6) démo épique (5.11) : mise en scène écrite, vraies données, musique épique, rythme")
print("  scènes par défaut :", D.SCENES_DEFAUT, "| plus d'intro récitée :", repr(D.INTRO_DEFAUT), "| plus de blague :", "blague" not in D.SCENES)
l = {"nom": "Tokyo", "pays": "Japon", "population": 14000000, "fuseau": "Asia/Tokyo"}
j.meteo_texte = lambda ville=None, fmt="3": "+9°C"
print("  phrase de HAPPY à l'arrivée :", D.ligne_lieu(l))
print("  sans données :", D.ligne_lieu({"nom": "Atlantis"}))
import datetime as _dt
print("  heures dites naturellement (jamais « zéro six ») :", [D.heure_dite(_dt.datetime(2026, 1, 1, h, m)) for h, m in ((4, 6), (0, 0), (12, 15), (1, 30), (21, 0))])
print("  système :", "Tous les systèmes sont nominaux" in D.ligne_systeme(), "| nombres dits :", D._nombre_parle(8336599), "/", D._nombre_parle(522000))
print("  « H.A.P.P.Y. » se dit comme un mot :", j._texte_pour_voix("Bonjour, je suis H.A.P.P.Y.") == "Bonjour, je suis Happy.",
      "| affiché « HAPPY » :", D._texte_affichable("je suis Happy") == "je suis HAPPY")
print("  « Kairo » se prononce toujours « Kaïro » :", j._texte_pour_voix("Bonjour, je suis KAIRO.") == "Bonjour, je suis Kaïro.",
      "| affiché « KAIRO » :", D._texte_affichable("je suis Kaïro") == "je suis KAIRO")
print("  « Jarvis » se prononce toujours « Jarvisse » :", j._texte_pour_voix("Inspiré de JARVIS.") == "Inspiré de Jarvisse.",
      "| affiché « JARVIS » :", D._texte_affichable("je suis Jarvisse") == "je suis JARVIS")
m = P.musique_epique(10.0, depart=2.5)
print("  musique épique (10 s, sans saturation, plus forte après l'ouverture) :", len(m) == 10 * 48000 and float(np.max(np.abs(m))) <= 1.0001
      and float(np.std(m[4 * 48000:8 * 48000])) > float(np.std(m[int(0.3 * 48000):2 * 48000])))
r = P.montee()
print("  montée avant chaque scène (crescendo) :", float(np.std(r[-4800:])) > 4 * float(np.std(r[:4800])))
z = P.coups_de_zoom([(0, 3, 0.0), (5, 8, 3.0), (9, 12, 6.0)], 270)
print("  petit zoom une coupe sur deux :", z[30] == 1.0 and z[120] > 1.1 and z[200] == 1.0)
interet = np.zeros(600); interet[400:420] = 1.0
print("  meilleur moment (pour l'ouverture et la miniature) :", round(P.meilleur_moment(interet, [], 20.0), 1), "s")

# pendant une démo, HAPPY ne prend pas la parole de lui-même (l'alerte « processeur » s'était retrouvée dans la vidéo)
NOTIFS, PRONONCE = [], []
j.notifier = lambda texte, *a, **k: NOTIFS.append(texte)
j._prononcer = lambda a: PRONONCE.append(a)
import threading as _th
def dans_le_fil(nom, f):
    t = _th.Thread(target=f, name=nom); t.start(); t.join()
j.DEMO_EN_COURS.set()
dans_le_fil("jarvis-surveillance", lambda: PARLER_VRAI("Attention, le processeur tourne à 98 pourcent."))
dans_le_fil("jarvis-proactif", lambda: PARLER_VRAI("Bilan de la journée."))
dans_le_fil("jarvis-demo-auto", lambda: PARLER_VRAI("Systèmes en ligne."))
print("  pendant une démo : alertes spontanées -> notifications :", NOTIFS, "| dit à voix haute :", PRONONCE)
j.DEMO_EN_COURS.clear(); PRONONCE.clear()
dans_le_fil("jarvis-surveillance", lambda: PARLER_VRAI("Attention, batterie faible."))
print("  hors démo, elles reparlent :", PRONONCE)
# démo auto : une parole qu'elle n'a pas déclenchée (ex. le briefing de démarrage) n'entre pas dans la vidéo
ses = D.Session(os.environ["HOME"], 60); ses.auto = True
wav_test = wav("filtre.wav", 0.5, 300, 22050)
ses.sur_voix(wav_test, "Bonsoir, voici ton briefing.")
ses.voix_ouverte.set(); ses.sur_voix(wav_test, "Systèmes en ligne."); ses.voix_ouverte.clear()
print("  démo auto : seules ses propres répliques sont gardées :", [t for _, _, t in ses.voix])
