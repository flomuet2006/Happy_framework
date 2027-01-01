import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# Transcription Parakeet (happy_ecoute) : choix du moteur, secours Whisper. onnx_asr et faster_whisper sont SIMULÉS :
# aucun modèle n'est téléchargé, on vérifie seulement l'aiguillage.
import sys, os, time, types, struct
os.environ["HOME"] = os.path.abspath("home_parakeet_%d" % int(time.time())); os.makedirs(os.environ["HOME"], exist_ok=True)
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE", "JARVIS_SANS_BILAN"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE)
import numpy as np
import happy as j
import happy_ecoute as E

APPELS = []
class FauxParakeet:
    panne = False
    def recognize(self, audio, sample_rate=16000):
        APPELS.append(("parakeet", len(audio), sample_rate))
        if FauxParakeet.panne:
            raise RuntimeError("panne simulée")
        return "  Lance   l'hologramme. " if len(audio) > 16000 else ""
class FauxRt:
    class SessionOptions:
        intra_op_num_threads = 0
faux_oa = types.ModuleType("onnx_asr")
faux_oa.load_model = lambda nom, path=None, quantization=None, sess_options=None: (APPELS.append(("charge", nom, quantization)), FauxParakeet())[1]
sys.modules["onnx_asr"] = faux_oa
present, E.parakeet_present = E.parakeet_present, lambda: True
sys.modules.setdefault("onnxruntime", types.ModuleType("onnxruntime")).SessionOptions = FauxRt.SessionOptions

class FauxWhisper:
    def transcribe(self, audio, **k):
        APPELS.append(("whisper", type(audio).__name__))
        return iter([types.SimpleNamespace(text="texte de Whisper", no_speech_prob=0.0, avg_logprob=-0.1)]), None
E.whisper_installe = lambda: True
E.charger_whisper = lambda force=False: FauxWhisper()

print("=== 1) choix du moteur")
for reglage in ("auto", "parakeet", "whisper"):
    j.CONFIG["moteur_voix"] = reglage
    print(f"   {reglage:9} -> {E.moteur()}")
j.CONFIG["moteur_voix"] = "auto"

print("\n=== 2) parole du micro (tableau 16 kHz) : Parakeet")
print("  ", repr(E.transcrire(np.zeros(32000, dtype=np.float32))), APPELS)
APPELS.clear()
print("   silence :", repr(E.transcrire(np.zeros(8000, dtype=np.float32))), APPELS)
APPELS.clear()

print("\n=== 3) WAV du téléphone : Parakeet ; webm : Whisper (il sait le décoder)")
def wav(n):
    donnees = struct.pack("<%dh" % n, *([1000] * n))
    return (b"RIFF" + struct.pack("<I", 36 + len(donnees)) + b"WAVEfmt " + struct.pack("<IHHIIHH", 16, 1, 1, 16000, 32000, 2, 16)
            + b"data" + struct.pack("<I", len(donnees)) + donnees)
print("   wav  :", repr(E.transcrire(wav(32000))), APPELS[-1][0])
print("   webm :", repr(E.transcrire(b"\x1aE\xdf\xa3 faux webm")), APPELS[-1][0])
APPELS.clear()

print("\n=== 4) Parakeet en panne sur une phrase : Whisper prend le relais")
FauxParakeet.panne = True
print("  ", repr(E.transcrire(np.zeros(32000, dtype=np.float32))), [a[0] for a in APPELS])
FauxParakeet.panne = False
APPELS.clear()

print("\n=== 5) Parakeet impossible à charger : Whisper, et « auto » le retient")
E._PARAKEET.update(obj=None)
faux_oa.load_model = lambda *a, **k: (_ for _ in ()).throw(OSError("téléchargement impossible"))
print("  ", repr(E.transcrire(np.zeros(32000, dtype=np.float32))), [a[0] for a in APPELS], "| moteur :", E.moteur())
print("   état :", {k: E.etat()[k] for k in ("moteur", "moteur_reglage", "parakeet_installe", "modele")})
j.CONFIG["moteur_voix"] = "parakeet"
print("   « parakeet » demandé explicitement :", E.moteur())
j.CONFIG["moteur_voix"] = "auto"

print("\n=== 6) voix lointaine (micro intégré) : volume remonté avant la transcription")
for nom, pic in (("voix faible", 0.04), ("voix très faible", 0.01), ("voix normale", 0.6), ("silence", 0.0)):
    a = np.zeros(1000, dtype=np.float32); a[::10] = pic
    print(f"   {nom:16} pic {pic:<5} -> {float(np.abs(E.gain_auto(a)).max()):.2f}")

print("\n=== 7) pas encore téléchargé : il arrive en arrière-plan, Whisper écoute en attendant")
import threading, happy_voix
E.parakeet_present = present; E._PARAKEET.update(obj=None, echec=False, erreur="", essai=0.0); del os.environ["JARVIS_SANS_MODELE"]
faux_oa.load_model = lambda nom, path=None, quantization=None, sess_options=None: FauxParakeet()
os.makedirs(E._dossier_parakeet(), exist_ok=True)                    # le dossier vide laissé par les anciennes versions : c'est lui qui empêchait tout
FEU, TELECHARGES, NOTES, faux_hub = threading.Event(), [], [], types.ModuleType("huggingface_hub")
def snapshot_download(depot, local_dir=None, allow_patterns=()):
    TELECHARGES.append(depot); FEU.wait(10)
    if len(TELECHARGES) == 1: raise OSError("coupure du réseau")
    for f in allow_patterns: open(os.path.join(local_dir, f), "w").close()
faux_hub.snapshot_download = snapshot_download; sys.modules["huggingface_hub"] = faux_hub; j.notifier = lambda t, *a, **k: NOTES.append(t)
def fini():
    fin = time.time() + 10
    while (E._PARAKEET["telechargement"] or any(t.name == "happy-parakeet" for t in threading.enumerate())) and time.time() < fin: time.sleep(.02)
son = np.zeros(32000, dtype=np.float32); debut = time.time()
pendant, vite = [E.transcrire(son), E.transcrire(son)], time.time() - debut < 2
while not TELECHARGES and time.time() - debut < 10: time.sleep(.02)          # il démarre dans son coin : sur un PC occupé, un instant plus tard
time.sleep(.2); print("   pendant :", repr(pendant[0]), repr(pendant[1]), "| sans attendre :", vite, "| un seul téléchargement :", len(TELECHARGES))
FEU.set(); fini(); print("   coupure :", E._PARAKEET["erreur"], "|", repr(E.transcrire(son)), "| pas d'acharnement :", len(TELECHARGES))
E._PARAKEET["essai"] -= 3700; E.transcrire(son); fini(); print("   une heure après :", len(TELECHARGES), NOTES, "|", repr(E.transcrire(son)))
print("\n=== 8) « Happy » dit seul : Parakeet s'y trompe, Whisper le relit")
class Son:
    sample_rate, sample_width, frame_data = 16000, 2, bytes(64000)
    def get_raw_data(self, **k): return self.frame_data
def entendu(parakeet, whisper):
    E._PARAKEET["obj"].recognize = lambda a, sample_rate=16000: parakeet
    FauxWhisper.transcribe = lambda self, audio, **k: (iter([types.SimpleNamespace(text=whisper, no_speech_prob=0.0, avg_logprob=-0.1)]), None)
    x = E.depuis_audio_sr(Son()); t = j.trouver_mot_reveil(x.lower())
    return t if t[0] else j._reveil_second_avis(Son(), x.lower())
for p, w in (("Апи.", " Happy."), ("Yeah, fine.", " Happy."), ("Jackie, filme mon écran.", " Happy, film mode écramp."), ("Bonjour tout le monde.", " Bonjour tout le monde.")):
    print("  ", p, "/", w.strip(), "->", entendu(p, w))
E._PARAKEET["obj"] = None; print("   Whisper seul : pas de deuxième écoute ->", repr(E.second_avis(Son())))
