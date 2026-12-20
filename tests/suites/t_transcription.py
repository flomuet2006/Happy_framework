import os, sys, io, types
import numpy as np
from types import SimpleNamespace as NS

RACINE = os.environ.get("JARVIS_RACINE") or os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
os.environ["HOME"] = os.path.abspath("home_transcription")
os.makedirs(os.environ["HOME"], exist_ok=True)

# Faux faster-whisper : GPU indisponible, repli CPU, puis transcription simulée.
faster_whisper = types.ModuleType("faster_whisper")
sys.modules["faster_whisper"] = faster_whisper
CHARGES = []

class FauxWhisper:
    def __init__(self, modele, device="auto", compute_type="default", download_root=None, **kw):
        CHARGES.append((modele, device))
        self.device = device

    def transcribe(self, audio, **kw):
        if self.device == "cuda":
            raise RuntimeError("Library cublas64_12.dll is not found or cannot be loaded")
        if isinstance(audio, np.ndarray) and not audio.any():
            return iter([NS(text="", no_speech_prob=0.9, avg_logprob=-1.5)]), NS()
        if isinstance(audio, io.BytesIO):
            return iter([NS(text=" Allume la lumière du salon.", no_speech_prob=0.01, avg_logprob=-0.2)]), NS()
        if float(np.abs(audio).mean()) < 0.02:
            return iter([NS(text=" Sous-titres réalisés par la communauté d'Amara.org", no_speech_prob=0.3, avg_logprob=-0.5)]), NS()
        return iter([NS(text=" Quelle heure est-il", no_speech_prob=0.02, avg_logprob=-0.1),
                     NS(text=" ?", no_speech_prob=0.02, avg_logprob=-0.1)]), NS()

faster_whisper.WhisperModel = FauxWhisper
sys.path.insert(0, RACINE)
import happy as j
import happy_ecoute as EC
j.CONFIG.update(voix_streaming=False, memoire_auto=False)
j._prononcer = lambda texte: None

print("=== transcription locale Whisper")
EC.charger(force=True)
print("chargement :", CHARGES, "->", EC.etat()["appareil"], EC.etat()["modele"])

class Audio:
    def __init__(self, x): self.x = x
    def get_raw_data(self, convert_rate=None, convert_width=None):
        return (self.x * 32767).astype(np.int16).tobytes()

GOOGLE = []
class ReconnaissanceFausse:
    def recognize_google(self, audio, language=None):
        GOOGLE.append(1)
        return "texte de Google"

print("parole :", repr(j.reconnaitre(ReconnaissanceFausse(), Audio(np.full(16000, 0.3, dtype=np.float32)))),
      "| Google appelé :", len(GOOGLE))
for nom, signal in (("silence", np.zeros(16000, dtype=np.float32)),
                    ("bruit faible (phrase fantôme)", np.full(16000, 0.002, dtype=np.float32))):
    try:
        j.reconnaitre(ReconnaissanceFausse(), Audio(signal))
        print(nom, ": KO")
    except Exception as e:
        print(nom, "-> rien compris :", type(e).__name__)

print("téléphone (webm) :", repr(j.transcrire_audio(b"\x1aE\xdf\xa3 faux webm", "audio/webm")))
EC._etat["obj"] = None
faster_whisper.WhisperModel = lambda *a, **kw: (_ for _ in ()).throw(RuntimeError("modèle introuvable hors ligne"))
try:                                    # par défaut (Whisper installé) : l'audio ne part jamais en ligne
    j.reconnaitre(ReconnaissanceFausse(), Audio(np.full(16000, 0.3, dtype=np.float32)))
    print("Whisper en panne, réglage par défaut : KO")
except Exception as e:
    print("Whisper en panne, réglage par défaut -> refus :", type(e).__name__, "| Google appelé :", len(GOOGLE))
j.CONFIG["transcription_locale"] = "non"   # l'utilisateur accepte le secours en ligne
print("Whisper en panne -> repli :", repr(j.reconnaitre(ReconnaissanceFausse(), Audio(np.full(16000, 0.3, dtype=np.float32)))),
      "| Google appelé :", len(GOOGLE))
