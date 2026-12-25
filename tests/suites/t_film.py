import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# 10.2 : la vidéo de la présentation : les phrases qui la demandent, la bande-son, l'annulation, et un vrai petit film quand un navigateur est là.
import os, sys, time, wave
os.environ["HOME"] = os.path.abspath("home_film_%d" % int(time.time())); os.makedirs(os.path.join(os.environ["HOME"], "Downloads"))
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE)
import numpy as np
import happy as c
import happy_film as F
import happy_montage as M
import happy_serveur as S

print("=== 1) les phrases")
VRAI = F.lancer
F.lancer = lambda: {"message": "je filme"}
for t in ("Fais la vidéo de ta présentation", "Happy, télécharge ta présentation en vidéo", "Tu peux me filmer ta présentation en vidéo", "Enregistre-moi la vidéo de la présentation", "Fais une vidéo de présentation sur Mars", "Fais-moi une vidéo sur la photosynthèse"):
    print(f"   {t:48}", F.traiter(c._scene._norm(t)))
F.lancer = VRAI
print("   sans interface :", F.lancer()["ok"] if not F.adresse else "adresse déjà là")

print("\n=== 2) la bande-son")
with wave.open("voix.wav", "wb") as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(44100); w.writeframes((np.sin(np.arange(2 * 44100) / 20) * 12000).astype("<i2").tobytes())
ffmpeg = M.trouver_ffmpeg()
mix = F.bande_son([(3.0, "voix.wav"), (6.0, "")], 9.0, ffmpeg, False)
force = lambda a, b: float(np.sqrt((mix[int(a * M.TA):int(b * M.TA)] ** 2).mean()))
print("   sans musique : le silence avant sa voix", force(0, 2.9) == 0, "| sa voix", force(3.1, 4.9) > 0.1, "| stéréo", mix.shape == (9 * M.TA, 2))
if ffmpeg:
    mix = F.bande_son([(3.0, "voix.wav")], 9.0, ffmpeg)
    seule = mix.copy(); voix = F.bande_son([(3.0, "voix.wav")], 9.0, ffmpeg, False)
    print("   la musique joue avant sa voix :", force(1, 2.9) > 0.02, "| le son ne sature pas :", float(np.abs(mix).max()) <= 0.951, "| elle s'éteint à la fin :", force(8.95, 9) < 0.02)

print("\n=== 3) un vrai petit film")
def navigateur():
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as pw:
            F._navigateur(pw).close()
        return True
    except Exception:
        return False
if not ffmpeg or not navigateur():
    print("ffmpeg ou navigateur absent"); sys.stdout.flush(); os._exit(77)
c._scene._fabriquer_voix = lambda t: "voix.wav"
c._scene.OUVERTURE, F.FIN = 0.4, 0.4
etapes = c._scene.etapes; c._scene.etapes = lambda: [e for e in etapes() if e["cle"] == "github"]
S.lancer_serveur()
r = F.lancer(); print("  ", r["ok"], "| une seconde demande :", F.lancer()["ok"])
limite = time.time() + 150
while F.etat()["en_cours"] and time.time() < limite:
    time.sleep(0.2)
e = F.etat(); chemin = F._etat["chemin"]
print("   prête :", e["progression"] == 1.0, "| dans Téléchargements :", os.listdir(os.path.join(os.environ["HOME"], "Downloads")) == [os.path.basename(chemin)], "| taille :", os.path.isfile(chemin) and os.path.getsize(chemin) > 50_000)
import subprocess
images = subprocess.run([ffmpeg, "-loglevel", "error", "-i", chemin, "-vf", "scale=160:90", "-f", "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True).stdout
images = np.frombuffer(images, np.uint8).reshape(-1, 90, 160).astype(float)
print("   secondes :", round(len(images) / 30, 1), "| jamais noire une fois lancée :", bool(images[60:-20].mean((1, 2)).min() > 3), "| finit au noir :", bool(images[-1].mean() < 3), "| ça bouge :", bool(np.abs(np.diff(images[20:80], axis=0)).mean() > 0.05))
F.lancer(); time.sleep(0.5); F.annuler()
while F.etat()["en_cours"] and time.time() < limite + 60:
    time.sleep(0.1)
print("   annulée :", F.etat()["message"], "| rien de plus dans Téléchargements :", len(os.listdir(os.path.join(os.environ["HOME"], "Downloads"))) == 1)
sys.stdout.flush(); os._exit(0)
