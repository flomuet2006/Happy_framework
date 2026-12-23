import os as _os, sys as _sys
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
SUITES = _os.path.dirname(_os.path.abspath(__file__))
DONNEES = _os.path.join(SUITES, "..", "donnees")
import sys, os, json, time, threading, io
from types import SimpleNamespace as NS
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
os.environ["HOME"] = os.path.abspath("home_44_%d" % int(time.time())); os.makedirs(os.environ["HOME"], exist_ok=True)
REQ = []
class FauxOllama(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    def log_message(self, *a): pass
    def _j(self, d):
        b = json.dumps(d).encode(); self.send_response(200); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def do_GET(self):
        if self.path == "/api/tags": return self._j({"models": [{"name": "qwen2.5:3b"}, {"name": "qwen2.5vl:3b"}]})
        if self.path == "/api/ps": return self._j({"models": []})
        return self._j({"version": "0.12.3"})
    def do_POST(self):
        c = json.loads(self.rfile.read(int(self.headers["Content-Length"]))); REQ.append(c)
        if c["model"] == "qwen2.5vl:3b":
            vu = any(m.get("images") for m in c["messages"])
            return self._j({"message": {"role": "assistant", "content": "Je vois une fenêtre d'erreur Python." if vu else "Je ne vois rien."}, "done": True})
        q = c["messages"][-1]["content"]
        return self._j({"message": {"role": "assistant", "content": "La capitale de l'Australie est Sydney." if "capitale" in q else "Réponse locale."}, "done": True, "prompt_eval_count": 100, "eval_count": 20})
srv = ThreadingHTTPServer(("127.0.0.1", 0), FauxOllama); threading.Thread(target=srv.serve_forever, daemon=True).start()
# ---- faux faster-whisper : la carte graphique échoue (DLL manquante), le processeur marche
import faster_whisper, numpy as np
CHARGES = []
class FauxWhisper:
    def __init__(self, modele, device="auto", compute_type="default", download_root=None, **k):
        CHARGES.append((modele, device)); self.device = device
    def transcribe(self, audio, **kw):
        if self.device == "cuda": raise RuntimeError("Library cublas64_12.dll is not found or cannot be loaded")
        if isinstance(audio, np.ndarray) and not audio.any():
            return iter([NS(text="", no_speech_prob=0.9, avg_logprob=-1.5)]), NS()
        if isinstance(audio, io.BytesIO):
            return iter([NS(text=" Allume la lumière du salon.", no_speech_prob=0.01, avg_logprob=-0.2)]), NS()
        if float(np.abs(audio).mean()) < 0.1:          # un son faible arrive ici déjà remonté (jusqu'à ×8, happy_ecoute.gain_auto)
            return iter([NS(text=" Sous-titres réalisés par la communauté d'Amara.org", no_speech_prob=0.3, avg_logprob=-0.5)]), NS()
        return iter([NS(text=" Quelle heure est-il", no_speech_prob=0.02, avg_logprob=-0.1), NS(text=" ?", no_speech_prob=0.02, avg_logprob=-0.1)]), NS()
faster_whisper.WhisperModel = FauxWhisper
sys.path.insert(0, RACINE)
import happy as j, happy_local as L, happy_ecoute as EC
if j._local is None:                               # cerveau local branché seulement si routeur_ia_actif
    L.enregistrer(j); j._local = L
j.CONFIG.update(ollama_url=f"http://127.0.0.1:{srv.server_address[1]}", modele_local="qwen2.5:3b", voix_streaming=False, memoire_auto=False)
L.etat(frais=True); j._prononcer = lambda a: None
dits = []; j.sortie_callback = lambda m: dits.append(m)
print("=== 1) VOIX LOCALE")
m = EC.charger(force=True); print("chargement :", CHARGES, "->", EC.etat()["appareil"], EC.etat()["modele"])
class Audio:
    def __init__(s, x): s.x = x
    def get_raw_data(s, convert_rate=None, convert_width=None): return (s.x * 32767).astype(np.int16).tobytes()
GOOGLE = []
class R:
    def recognize_google(s, audio, language=None): GOOGLE.append(1); return "texte de Google"
print("parole :", repr(j.reconnaitre(R(), Audio(np.full(16000, 0.3, dtype=np.float32)))), "| Google appelé :", len(GOOGLE))
for nom_t, sig in (("silence", np.zeros(16000, dtype=np.float32)), ("bruit faible (phrase fantôme)", np.full(16000, 0.01, dtype=np.float32))):
    try: j.reconnaitre(R(), Audio(sig)); print(nom_t, ": KO")
    except Exception as e: print(nom_t, "-> rien compris :", type(e).__name__)
print("téléphone (webm) :", repr(j.transcrire_audio(b"\x1aE\xdf\xa3 faux webm", "audio/webm")))
EC._etat["obj"] = None; faster_whisper.WhisperModel = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("modèle introuvable hors ligne"))
def en_panne():
    try: return repr(j.reconnaitre(R(), Audio(np.full(16000, 0.3, dtype=np.float32))))
    except j.sr.RequestError as e: return str(e)
print("Whisper en panne, réglage d'origine :", en_panne(), "| Google appelé :", len(GOOGLE))
j.CONFIG["transcription_locale"] = "non"; print("transcription en ligne autorisée :", en_panne(), "| Google appelé :", len(GOOGLE)); j.CONFIG["transcription_locale"] = "auto"
faster_whisper.WhisperModel = FauxWhisper; EC.charger(force=True)
print("\n=== 2) QUOTA JOURNALIER")
class TPD(Exception):
    status_code = 429
    def __str__(self): return "Rate limit reached for model `qwen/qwen3.8-27b` on tokens per day (TPD): Limit 500000, Used 380000, Requested 3500. Please try again in 7h12m3.5s."
j._apprendre_limite_groq(TPD()); print("limite jour apprise :", j.CONFIG.get("groq_jetons_jour"), "| attente lue :", j._attente_quota(TPD()), "s")
groq = NS(chat=NS(completions=NS(create=lambda **kw: NS(choices=[NS(message=NS(content="Groq répond.", tool_calls=None), finish_reason="stop")], usage=NS(total_tokens=0)))))
j.client_ia = groq
print("à 76 % :", L.economie_quota()["niveau"], "| « Mets un minuteur et dis-moi la date » ->", L.choisir("Mets un minuteur de 5 minutes et dis-moi la date du jour")[1])
j.CONFIG["groq_jour_constate"] = {"utilise": 470000, "t": time.time()}
print("à 94 % :", L.economie_quota()["niveau"], "| « Explique la relativité » ->", L.choisir("Explique-moi la relativité générale")[1])
j.CONFIG.pop("groq_jour_constate"); j.CONFIG.pop("groq_jetons_jour")
print("\n=== 3) VISION LOCALE")
import happy_vision as V
V.capturer = lambda cible="ecran": "image"; V.encoder = lambda image: "data:image/jpeg;base64," + "A" * 200000
class Q429(Exception):
    status_code = 429
    def __str__(self): return "Rate limit reached ... (ITPM): Limit 7000. Please try again in 30s"
j.client_ia = NS(chat=NS(completions=NS(create=lambda **kw: (_ for _ in ()).throw(Q429()))))
REQ.clear(); r = V.regarder_ecran("Qu'est-ce qui ne va pas ?")
print("Groq saturé ->", r.split("\n")[0], "| image transmise à Ollama :", bool(REQ and REQ[-1]["messages"][-1].get("images")), "| modèle :", REQ[-1]["model"] if REQ else None)
j.client_ia = None; REQ.clear(); print("sans clé Groq ->", V.regarder_ecran().split("\n")[0])
print("\n=== 4) ROUTEUR QUI APPREND")
j.client_ia = groq; L.oublier_apprentissage(); L._tour.update(t=0.0)
def tour(q):
    r = j.demander_a_lia(q); print(f"   {q!r:45} -> {j.DERNIER_ROUTAGE['raison'][:75]:75} | {r[:40]!r}")
tour("C'est quoi la capitale de l'Australie ?")   # culture -> Groq
L._tour.update(t=time.time(), famille="culture", moteur="local", question="Quelle est la capitale de l'Australie ?")
tour("Non c'est faux")
L._tour.update(t=time.time(), famille="culture", moteur="local", question="Qui a écrit Germinal ?")
tour("Qui a écrit Germinal ?")
print("   appris :", L.apprentissage())
for i in range(6):
    L._tour.update(t=time.time(), famille="meteo", moteur="local", question="météo")
    j.demander_a_lia("merci")
print("   après 6 « merci » sur la météo :", [a for a in L.apprentissage() if a["famille"] == "meteo"])
tour("Il va faire beau demain à Lyon, tu crois, et pourquoi ?")
tour("Réfléchis mieux et vérifie ça")
L.oublier_apprentissage(); print("   oubli :", L.apprentissage())
