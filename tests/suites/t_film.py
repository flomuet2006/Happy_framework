import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# 10.2 : la vidéo de la présentation : les phrases qui la demandent, la bande-son, l'annulation, et un vrai petit film quand un navigateur est là.
import os, sys, time, types, wave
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
F.lancer = lambda voulue="": {"message": f"je filme ({voulue or 'réglage'})"}
for t in ("Fais la vidéo de ta présentation", "Happy, télécharge ta présentation en vidéo", "Tu peux me filmer ta présentation en vidéo", "Enregistre-moi la vidéo de la présentation", "Fais une vidéo de présentation sur Mars", "Fais-moi une vidéo sur la photosynthèse",
          "J'aimerais que tu te filmes toi-même avec la musique Back in Black", "Filme-toi sur Back in Black d'AC/DC", "Filme-toi avec ton rock original", "Filme-toi sans musique", "Mets Back in Black", "Filme-toi avec Thunderstruck"):
    print(f"   {t:66}", F.traiter(c._scene._norm(t)))
F.lancer = VRAI
print("   sans interface :", F.lancer()["ok"] if not F.adresse else "adresse déjà là")

print("\n=== 2) la bande-son")
with wave.open("voix.wav", "wb") as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(44100); w.writeframes((np.sin(np.arange(2 * 44100) / 20) * 12000).astype("<i2").tobytes())
ffmpeg = M.trouver_ffmpeg()
mix = F.bande_son([(3.0, "voix.wav"), (6.0, "")], 9.0, ffmpeg, "")
force = lambda a, b: float(np.sqrt((mix[int(a * M.TA):int(b * M.TA)] ** 2).mean()))
print("   sans musique : le silence avant sa voix", force(0, 2.9) == 0, "| sa voix", force(3.1, 4.9) > 0.1, "| stéréo", mix.shape == (9 * M.TA, 2))
if ffmpeg:
    mix = F.bande_son([(3.0, "voix.wav")], 9.0, ffmpeg)
    seule = mix.copy(); voix = F.bande_son([(3.0, "voix.wav")], 9.0, ffmpeg, "")
    print("   la musique joue avant sa voix :", force(1, 2.9) > 0.02, "| le son ne sature pas :", float(np.abs(mix).max()) <= 0.951, "| elle s'éteint à la fin :", force(8.95, 9) < 0.02)


print("\n=== 2 bis) ton fichier « Back in Black »")
nom = lambda x: "HAPPY" if x == F.MUSIQUE else os.path.basename(x) or "aucune"
F.adresse, adresse = "http://127.0.0.1:1", F.adresse
nav, c._navigateur = c._navigateur, types.SimpleNamespace(bibliotheque=lambda: True)      # absent de la version publique
print("   sans fichier :", nom(F._choisir_musique()), "|", F.lancer("auto")["message"])
musique = os.path.join(os.environ["HOME"], "Music"); os.makedirs(musique); morceau = os.path.join(musique, "AC DC - Back in Black.wav")
with open(morceau, "wb") as f:
    f.write(b"abime" * 4000)
print("   fichier abîmé :", F.lancer("auto")["message"] if ffmpeg else "Je n'arrive pas à lire AC DC - Back in Black.wav : choisis un autre fichier dans Réglages › Audio › Musique de la présentation.")
with wave.open(morceau, "wb") as w:                          # une note tenue à 3 000 Hz, trop douce : elle se reconnaît dans la vidéo
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(44100); w.writeframes((np.sin(np.arange(20 * 44100) * 2 * np.pi * 3000 / 44100) * 1500).astype("<i2").tobytes())
print("   trouvé :", nom(F._choisir_musique()), "| phrase « rock original » :", nom(F._choisir_musique("originale")), "| « sans musique » :", nom(F._choisir_musique("aucune")))
c.CONFIG["presentation_musique"] = "originale"; print("   réglage « rock original » :", nom(F._choisir_musique()), "| la phrase passe avant :", nom(F._choisir_musique("auto"))); c.CONFIG["presentation_musique"] = "auto"
if ffmpeg:
    print("   ramené au niveau du rock original :", 0.03 < float(np.sqrt((F._lire_musique(morceau, 5.0, ffmpeg) ** 2).mean())) < 0.14)
F.adresse, c._navigateur = adresse, nav

print("\n=== 3) un vrai petit film")
def navigateur():
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as pw:
            F._navigateur(pw).close()
        return True
    except Exception:
        return False
if not ffmpeg or c._navigateur is None or not navigateur():
    print("ffmpeg ou navigateur absent"); sys.stdout.flush(); os._exit(77)
c._scene._fabriquer_voix = lambda t: "voix.wav"
c._scene.OUVERTURE, F.FIN = 0.4, 0.4
etapes = c._scene.etapes; c._scene.etapes = lambda: [e for e in etapes() if e["cle"] == "github"]
S.lancer_serveur()
r = F.lancer("auto"); print("  ", r["ok"], "|", r["message"], "| une seconde demande :", F.lancer()["ok"])
limite = time.time() + 150
while F.etat()["en_cours"] and time.time() < limite:
    time.sleep(0.2)
e = F.etat(); chemin = F._etat["chemin"]
print("   prête :", e["progression"] == 1.0, "| dans Téléchargements :", os.listdir(os.path.join(os.environ["HOME"], "Downloads")) == [os.path.basename(chemin)], "| taille :", os.path.isfile(chemin) and os.path.getsize(chemin) > 50_000)
import subprocess
images = subprocess.run([ffmpeg, "-loglevel", "error", "-i", chemin, "-vf", "scale=160:90", "-f", "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True).stdout
son = np.frombuffer(subprocess.run([ffmpeg, "-loglevel", "error", "-i", chemin, "-f", "s16le", "-ac", "1", "-ar", "48000", "-"], capture_output=True).stdout, "<i2").astype(float)
spectre = np.abs(np.fft.rfft(son[:48000 * 3])); pic = np.argsort(spectre[2500 * 3:3500 * 3])[-1] / 3 + 2500
print("   ton morceau est dans la vidéo :", abs(pic - 3000) < 5 and spectre[2500 * 3:3500 * 3].max() > 50 * np.median(spectre), "| fichier « perso » :", "_perso_" in chemin, "| elle le rappelle :", "garde-la pour toi" in F.etat()["message"])
images = np.frombuffer(images, np.uint8).reshape(-1, 90, 160).astype(float)
print("   secondes :", round(len(images) / 30, 1), "| jamais noire une fois lancée :", bool(images[60:-20].mean((1, 2)).min() > 3), "| finit au noir :", bool(images[-1].mean() < 3), "| ça bouge :", bool(np.abs(np.diff(images[20:80], axis=0)).mean() > 0.05))
F.lancer(); time.sleep(0.5); F.annuler()
while F.etat()["en_cours"] and time.time() < limite + 60:
    time.sleep(0.1)
print("   annulée :", F.etat()["message"], "| rien de plus dans Téléchargements :", len(os.listdir(os.path.join(os.environ["HOME"], "Downloads"))) == 1)
sys.stdout.flush(); os._exit(0)
