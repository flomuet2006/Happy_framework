import os as _os, sys as _sys
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
SUITES = _os.path.dirname(_os.path.abspath(__file__))
DONNEES = _os.path.join(SUITES, "..", "donnees")
import sys, os, time, wave, threading, numpy as np
os.environ["HOME"] = os.path.abspath("home_reveil")
sys.path.insert(0, RACINE)
import happy as j
def lire(f):
    w = wave.open(f); sr = w.getframerate(); x = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32)
    t = np.arange(0, len(x) / sr, 1 / 16000); return np.interp(t, np.arange(len(x)) / sr, x).astype(np.int16)
silence = np.zeros(8000, np.int16)
class FluxFaux:
    def __init__(s, audio): s.a, s.i = audio, 0
    def read(s, n):
        time.sleep(0.002)
        bloc = s.a[s.i:s.i + n]; s.i += n
        if len(bloc) < n: bloc = np.concatenate((bloc, np.zeros(n - len(bloc), np.int16)))
        return bloc.tobytes()
class MicroFaux:
    def __init__(s, audio, **kw): s.kw = kw; s.stream = FluxFaux(audio)
    def __enter__(s): return s
    def __exit__(s, *a): return False
j.VOIX_DISPONIBLE = True; j.SAFE_MODE_ACTIF = False
j.CONFIG["reveil_local"] = True
# 1) bruit (phrase française) puis « hey jarvis »
audio = np.concatenate((silence, lire(_os.path.join(DONNEES, "bruit.wav")), silence, lire(_os.path.join(DONNEES, "hey.wav")), silence))
pos_hey = (len(silence) * 2 + len(lire(_os.path.join(DONNEES, "bruit.wav")))) / 16000
j._ouvrir_micro = lambda **kw: MicroFaux(audio, **kw)
t = time.time(); r = j.attendre_mot_reveil(threading.Event())
mic_pos = None
print(f"1) résultat: {r!r} (\"\" = réveil détecté) | « hey jarvis » commence à {pos_hey:.1f} s de l'enregistrement")
# 2) seulement du bruit : ne se réveille pas, s'arrête proprement quand on coupe la veille
audio2 = np.concatenate([lire(_os.path.join(DONNEES, "bruit.wav"))] * 3)
j._ouvrir_micro = lambda **kw: MicroFaux(audio2, **kw)
arret = threading.Event(); threading.Timer(1.5, arret.set).start()
print("2) bruit seul:", repr(j.attendre_mot_reveil(arret)), "(None = pas de réveil, veille arrêtée)")
# 3) test de prononciation (Réglages)
j._ouvrir_micro = lambda **kw: MicroFaux(np.concatenate((silence, lire(_os.path.join(DONNEES, "hey.wav")), np.zeros(16000 * 6, np.int16))), **kw)
print("3) test:", j.tester_reveil_local(2.0)["message"])
# 4) modèles absents + téléchargement impossible -> repli sur la détection en ligne
import happy_reveil as jr
jr._detecteur["obj"] = None; os.environ["HOME"] = "/nonexistent"
j.DOSSIER_DONNEES_SAUVE = j.DOSSIER_DONNEES; j.DOSSIER_DONNEES = _os.path.abspath("vide_reveil")
jr.URL_BASE = "http://127.0.0.1:9/"
print("4) indisponible -> repli:", j._attendre_reveil_local(threading.Event()) is j._REVEIL_INDISPONIBLE)
