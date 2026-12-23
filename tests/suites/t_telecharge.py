import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# Modèles téléchargés (gestes, mains, voix) : contrôlés à l'arrivée et avant chaque usage, jamais ouverts s'ils ont changé.
# Le « site » est un petit serveur local ; les vrais modèles ne sont pas téléchargés.
import sys, os, time, hashlib, threading, types, http.server
MAISON = os.environ["HOME"] = os.path.abspath("home_telecharge_%d" % int(time.time()))
DONNEES = os.path.join(MAISON, ".happy"); os.makedirs(DONNEES)
os.environ["NO_PROXY"] = os.environ["no_proxy"] = "127.0.0.1"
sys.path.insert(0, RACINE)
import numpy as np
import happy_telecharge as T
import happy_gestes as G, happy_hologramme as H, happy_locuteurs as L

BON = bytes(range(256)) * 4000                       # 1 Mo
SHA = hashlib.sha256(BON).hexdigest()
SITE = {"contenu": BON, "demandes": 0, "lent": 0}
class Site(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        SITE["demandes"] += 1; time.sleep(SITE["lent"])
        self.send_response(200); self.end_headers()
        try: self.wfile.write(SITE["contenu"])
        except OSError: pass
    def log_message(self, *a): pass
serveur = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Site)
threading.Thread(target=serveur.serve_forever, daemon=True).start()
URL = "http://127.0.0.1:%d/modele.task" % serveur.server_port
FICHIER = os.path.join(DONNEES, "modeles", "essai.task")
annonces = []
def demander():
    avant = SITE["demandes"]
    try: T.obtenir(FICHIER, URL, SHA, len(BON), avant=lambda: annonces.append(1)); r = "prêt"
    except Exception as e: r = "refusé (%s)" % str(e)[:90]
    presents = sorted(os.listdir(os.path.dirname(FICHIER)))
    return f"{r} | téléchargements : {SITE['demandes'] - avant} | sur le disque : {presents} | bon fichier : {T.conforme(FICHIER, SHA, len(BON))}"
def poser(contenu):
    with open(FICHIER, "wb") as f: f.write(contenu)

print("=== 1) premier usage, puis usages suivants")
print("  ", demander(), "| annoncé :", len(annonces)); print("  ", demander(), "| annoncé :", len(annonces))

print("=== 2) fichier changé sur le disque : jamais ouvert, retéléchargé")
poser(BON[:-1] + b"\x00"); print("   un seul octet changé, même taille :", demander())
poser(BON[:5000]); print("   coupé en route :", demander())

print("=== 3) le site donne autre chose : refusé, rien ne reste")
os.remove(FICHIER); SITE["contenu"] = b"\x01" + BON[1:]; print("   même taille :", demander())
SITE["contenu"] = BON[:1000]; print("   trop court :", demander())
SITE["contenu"] = BON * 40; lu = []
vrai = T._telecharger
def mesure(url, partiel, taille): vrai(url, partiel, taille); lu.append(os.path.getsize(partiel))
T._telecharger = mesure; print("   40 fois trop gros :", demander(), "| arrêté tôt :", lu[0] < 2 * len(BON)); T._telecharger = vrai

print("=== 4) sans Internet")
SITE["contenu"] = BON; demander(); serveur.shutdown(); serveur.server_close()
print("   bon fichier déjà là :", demander())
poser(BON[:10]); r = demander(); print("   fichier abîmé :", r.split(" (")[0], "| rien d'ouvert :", r.endswith("False"))

print("=== 5) deux fonctions le demandent en même temps : un seul téléchargement")
serveur = http.server.ThreadingHTTPServer(("127.0.0.1", serveur.server_port), Site)
threading.Thread(target=serveur.serve_forever, daemon=True).start()
SITE["lent"] = .3; avant = SITE["demandes"]
fils = [threading.Thread(target=lambda: T.obtenir(FICHIER, URL, SHA, len(BON))) for _ in range(4)]
[f.start() for f in fils]; [f.join() for f in fils]
print("   téléchargements :", SITE["demandes"] - avant, "| bon fichier :", T.conforme(FICHIER, SHA, len(BON))); SITE["lent"] = 0

print("=== 6) gestes, mains et voix : adresse figée, empreinte et taille connues")
for nom, (url, sha, taille) in (("gestes", G.MODELE), ("mains", H.MODELE_MAINS), ("voix", L.MODELE)):
    print("  ", nom, "| https :", url.startswith("https://"), "| version figée :", "latest" not in url, "| empreinte :", len(sha) == 64 and int(sha, 16) > 0, "| Mo :", taille // 1_000_000)

print("=== 7) modèle remplacé : la fonction reste éteinte et le dit")
ouverts = []
class Muet(types.ModuleType):
    def __getattr__(self, nom): return lambda *a, **k: ouverts.append(nom)
base = types.ModuleType("mediapipe.tasks.python"); base.BaseOptions = lambda **k: ouverts.append("modèle"); base.vision = Muet("vision")
sys.modules.update({"cv2": Muet("cv2"), "mediapipe": Muet("mediapipe"), "mediapipe.tasks": types.ModuleType("t"), "mediapipe.tasks.python": base, "sherpa_onnx": Muet("sherpa_onnx")})
import logging
core = types.SimpleNamespace(DOSSIER_DONNEES=DONNEES, CONFIG={}, logger=logging.getLogger("essai")); logging.disable(logging.CRITICAL)
G._core = H._core = L._core = core
SITE["contenu"] = b"MZ" + BON[2:]
for m, nom in ((G, "MODELE"), (H, "MODELE_MAINS"), (L, "MODELE")): setattr(m, nom, (URL, SHA, len(BON)))
G._boucle(threading.Event()); print("   gestes :", G._etat["message"]); print("   ouvert malgré tout :", ouverts)
try: H._modele_mains()
except RuntimeError as e: print("   mains :", e)
L._etat["inscription"] = {"empreintes": []}
L.observer(np.zeros(32000)); print("   voix :", L._etat["erreur"], "| téléchargement affiché en cours :", L._etat["telechargement"])
print("   fichiers gardés :", sorted(os.listdir(os.path.join(DONNEES, "modeles"))))
sys.stdout.flush(); os._exit(0)
