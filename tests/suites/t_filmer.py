import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# « Filme mon écran » : les phrases, un vrai tournage (vrai ffmpeg, mire à la place de l'écran, micro simulé), le montage et le point rouge.
import glob, math, os, re, shutil, struct, subprocess, sys, tempfile, time, types
os.environ["HOME"] = os.path.abspath("home_filmer"); shutil.rmtree(os.environ["HOME"], ignore_errors=True); os.makedirs(os.environ["HOME"])
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE); sys.path.insert(0, os.path.join(RACINE, "tests", "outils"))
import happy as j
import happy_filmer as F
import happy_hologramme as H
j.creer_completion = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("hors ligne")); j.parler = lambda *a, **k: None
VIDEOS = os.path.abspath("home_filmer/videos"); os.makedirs(VIDEOS); F.happy_film._dossier = lambda: VIDEOS; F.shutil.disk_usage = lambda _d: types.SimpleNamespace(free=LIBRE[0]); LIBRE = [10 ** 11]
MICRO = {"ok": True}
class Flux:
    def __init__(self, r): self.r, self.t, self.n = r, time.time(), 0
    def read(self, n, exception_on_overflow=True):
        self.n += n; time.sleep(max(0, self.t + self.n / self.r - time.time())); return b"".join(struct.pack("<h", int(9000 * math.sin(i * .06))) for i in range(n))
    def close(self): pass
class PyAudio:
    def get_default_input_device_info(self): return {"defaultSampleRate": 16000.}
    def open(self, **k):
        if not MICRO["ok"]: raise OSError("micro occupé")
        return Flux(k["rate"])
    def terminate(self): pass
j.sr = types.SimpleNamespace(Microphone=types.SimpleNamespace(get_pyaudio=lambda: types.SimpleNamespace(PyAudio=PyAudio, paInt16=8)))
F._codeur = "libx264"; MIRE = (["-re", "-f", "lavfi", "-i", "testsrc2=s=1366x769:r=30"], ""); F._sources = lambda: [MIRE]
dire = lambda t: F.traiter_reflexe(t, t); ff = F.happy_film.montage.trouver_ffmpeg()

print("=== 1) les phrases"); vrai, F.lancer = F.lancer, lambda son=True: "FILME" + ("" if son else " sans le son")
for t in ("Happy, record moi ça", "recorde-moi ça !", "filme mon écran", "Happy filme moi", "tu peux filmer mon écran s'il te plaît ?", "enregistre l'écran", "enregistre ce que je fais", "lance l'enregistrement de l'écran", "commence à filmer", "filme-moi ça sans le son",
          "filme-toi", "filme-toi avec ton rock original", "enregistre ça", "enregistre cette note", "capture d'écran", "trouve-moi un film", "arrête de filmer", "montre la vidéo", "lance la vidéo de Squeezie",
          "Happy, filmé, filmé, filmé, moi les grands.", "file-moi l'écran", "film mode écramp", "recours-moi ça", "j'ai filmé les grands", "filme les grands magasins", "file-moi le lien"):
    print("  ", t, "->", dire(t))
j._local_lecteur.distant = True; print("depuis le téléphone :", dire("filme mon écran")); j._local_lecteur.distant = False; F.lancer = vrai
print("=== 2) un tournage"); EV = []; ORIGINE = j.evenement_interface; j.evenement_interface = lambda t, **k: EV.append((t, k)) if t == "filme" else None
print(dire("record moi ça")); print("deux fois :", dire("filme mon écran")); time.sleep(4); r = dire("coupez !"); print(re.sub(r"\d+ secondes", "N secondes", r)); print("un deuxième « coupez » ne fait rien :", dire("coupez"))
def infos(f):
    s = subprocess.run([ff, "-hide_banner", "-i", f], capture_output=True, text=True).stderr; return re.search(r"Video: (\w+)", s)[1], re.search(r"yuv420p\w*", s)[0], re.search(r"\d{3,4}x\d{3,4}", s)[0], bool(re.search(r"Audio: aac", s)), F._duree(ff, f)
v = glob.glob(VIDEOS + "/*"); print("un seul fichier, un MP4 :", len(v), v[0][-4:]); *q, d = infos(v[0]); print("image et son :", q, "| durée juste :", 3.5 < d < 8)
s = subprocess.run([ff, "-hide_banner", "-i", v[0], "-af", "silencedetect=n=-40dB:d=0.3", "-f", "null", "-"], capture_output=True, text=True).stderr; print("le son couvre toute l'image, sans trou :", "silence_start" not in s)
print("point rouge : allumé, puis éteint :", EV[0][1]["actif"], EV[-1][1]["actif"], "| rien ne traîne :", glob.glob(os.path.join(tempfile.gettempdir(), "happy_ecran_*")), F._film)
OUVERTS = []; import happy_os; happy_os.ouvrir = OUVERTS.append; print(dire("montre-moi la vidéo"), OUVERTS == v); F._derniere["t"] -= 3600; print("une heure plus tard, « montre la vidéo » n'est plus pour lui :", dire("montre la vidéo"))
print("=== 3) quand ça se passe mal"); os.remove(v[0]); MICRO["ok"] = False; print(dire("filme mon écran")); time.sleep(1.5); dire("stop l'enregistrement"); v = glob.glob(VIDEOS + "/*"); print("sans micro, l'image seule :", infos(v[0])[:4]); os.remove(v[0]); MICRO["ok"] = True
F._sources = lambda: [(["-f", "lavfi", "-i", "nexistepas"], ""), MIRE]; print("la première façon de filmer refuse, la suivante prend le relais :", dire("filme ça sans le micro")); dire("arrête la vidéo"); [os.remove(x) for x in glob.glob(VIDEOS + "/*")]
F._sources = lambda: []; print(dire("filme mon écran"), F._film); F._sources = lambda: [MIRE]; LIBRE[0] = 10 ** 8; print(dire("filme mon écran")); LIBRE[0] = 10 ** 11
NOTES = []; j.notifier = lambda m, *a: NOTES.append(re.sub(r"\d+ secondes?", "N secondes", m)); F.MAX_S = 2; dire("filme mon écran"); fin = time.time() + 12
while not NOTES and time.time() < fin: time.sleep(.1)
print("oublié, il s'arrête tout seul :", NOTES, F._film, len(glob.glob(VIDEOS + "/*.mp4"))); F.MAX_S = 900
print("=== 4) le point rouge dans la page")
from playwright.sync_api import sync_playwright
from page_test import ouvrir
import happy_serveur as SRV
with sync_playwright() as pw:
    nav = ouvrir(pw); erreurs = []; p = nav.new_page(viewport={"width": 1280, "height": 720}); p.set_default_timeout(15_000); p.on("pageerror", lambda e: erreurs.append(str(e).split("\n")[0])); j.evenement_interface = ORIGINE
    _srv, url = SRV.lancer_serveur(); p.goto(url.split("?")[0].rstrip("/") + "/hologramme.html"); p.wait_for_function("window.__holo"); time.sleep(1.5)
    dire("filme mon écran"); p.wait_for_selector("#filme"); time.sleep(1); print("il s'affiche, avec le temps :", bool(re.fullmatch(r"0:\d\d", p.inner_text("#filme").strip())), p.get_attribute("#filme", "aria-label")); p.click("#filme"); p.wait_for_selector("#filme", state="detached"); print("un clic arrête tout :", F._film is None); print("erreurs :", erreurs)
