import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# 10.2 : la vidéo de la présentation : les phrases qui la demandent, la bande-son, l'annulation, et un vrai petit film quand un navigateur est là.
import os, sys, time, types, wave
os.environ["HOME"] = os.path.abspath("home_film_%d" % int(time.time())); os.makedirs(os.path.join(os.environ["HOME"], "Downloads"))
os.environ["USERPROFILE"] = os.environ["HOME"]
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE)
import numpy as np
import happy as c
import happy_film as F
import happy_montage as M
import happy_serveur as S

print("=== 1) les phrases")
VRAI, VRAI_FILM = F.lancer, F._fabriquer
F.lancer = lambda voulue="", courte=False: {"message": f"je filme{' la version courte' if courte else ''} ({voulue or 'réglage'})"}
for t in ("Fais la vidéo de ta présentation", "Happy, télécharge ta présentation en vidéo", "Tu peux me filmer ta présentation en vidéo", "Enregistre-moi la vidéo de la présentation", "Fais une vidéo de présentation sur Mars", "Fais-moi une vidéo sur la photosynthèse",
          "J'aimerais que tu te filmes toi-même avec la musique Back in Black", "Filme-toi sur Back in Black d'AC/DC", "Filme-toi avec ton rock original", "Filme-toi sans musique", "Mets Back in Black", "Filme-toi avec Thunderstruck",
          "Filme-toi en version courte", "Filme-toi en version courte pour LinkedIn", "Fais la version courte de ta présentation en vidéo", "Fais une vidéo courte de ta présentation pour LinkedIn", "Filme-toi en 45 secondes",
          "Filme-toi pour LinkedIn sans musique", "Fais une version courte de ce texte", "Fais une vidéo courte sur Mars", "Écris un post pour LinkedIn"):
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

print("\n=== 2 ter) la version courte")
def courte(lettres):                                       # sa voix, à tant de lettres par seconde
    r = [{"e": e, "n": 0, "voix": "", "duree": max(c._scene.DUREE_MINI.get(e["cle"], 3.6), len(e["dit"]) / lettres + 1)} for e in F._scenes_courtes(c._scene.etapes())]
    r = F._raccourcir(r)
    total = F.COURTE_OUVERTURE + F.FIN + sum(x["duree"] for x in r)
    return " ".join(x["e"]["cle"] for x in r) + f" | entre 30 et 60 s : {30 <= total <= 60} | numérotées : {[x['n'] for x in r] == list(range(len(r)))}"
print("   voix normale :", courte(15)); print("   voix lente   :", courte(7))
c._scene._fabriquer_voix, voix_vraie = lambda t: "", c._scene._fabriquer_voix
print("   jamais « Bonsoir » :", not any("Bonsoir" in x["e"]["dit"] for x in F._preparer_voix(c._scene, True)), "| la vraie garde ses 14 étapes :", len(F._preparer_voix(c._scene)) == 14)
armure = lambda courte: "Mark" in str([x["e"] for x in F._preparer_voix(c._scene, courte)]).replace("'cle': 'mark2'", "")
print("   l'armure d'Iron Man : pas dans la version courte", not armure(True), "| toujours dans la longue", armure(False), "| à sa place :", next(x["e"]["objet"] for x in F._preparer_voix(c._scene, True) if "objet" in x["e"]))
print("   le réseau, absent de la version publique : pas dans la version courte", not any(x["e"]["cle"] == "reseau" for x in F._preparer_voix(c._scene, True)), "| toujours dans la longue", any(x["e"]["cle"] == "reseau" for x in F._preparer_voix(c._scene)), "| sa phrase va bien à l'équipe :", bool(c._equipe._RE_CONFIER.search(F.EQUIPE["phrase"])))
c._scene._fabriquer_voix = voix_vraie
fait, F._fabriquer = [], lambda sortie, musique, courte=False: fait.append((os.path.basename(sortie)[:23], nom(musique), courte)) or {"ok": True, "message": "", "chemin": ""}
F.adresse, c._navigateur = "http://127.0.0.1:1", types.SimpleNamespace(bibliotheque=lambda: True)
for demande in (F.lancer_courte, lambda: F.lancer("auto", True)):
    demande()
    while F.etat()["en_cours"]:
        time.sleep(0.02)
print("   même avec « Back in Black » réglé, le rock original :", fait[0], "| sauf demande :", fait[1])
F._fabriquer, F.adresse, c._navigateur = VRAI_FILM, adresse, nav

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
infos = subprocess.run([ffmpeg, "-hide_banner", "-i", chemin, "-af", "ebur128", "-vn", "-f", "null", "-"], capture_output=True).stderr.decode("utf-8", "replace")
force_son = float(__import__("re").findall(r"I:\s*(-?[\d.]+) LUFS", infos)[-1])
print("   Full HD :", "1920x1080" in infos, "| couleurs standard de la HD :", "yuv420p(tv, bt709" in infos, "| son au niveau des vidéos en ligne :", abs(force_son - F.FORCE_SON) < 2.5)
net = np.frombuffer(subprocess.run([ffmpeg, "-loglevel", "error", "-ss", "2", "-i", chemin, "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True).stdout, np.uint8).reshape(1080, 1920).astype(float)
print("   vraiment dessinée en Full HD, pas agrandie :", bool(np.abs(net[:, 2:] - 2 * net[:, 1:-1] + net[:, :-2]).max() > 100))
print("   le noyau, dessiné au double de sa taille jusqu'au bout :", F._etat["noyau"] >= 1.9)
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
