import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# 9.9 : en veille et en conversation continue, HAPPY ne répond plus à ce qui se dit autour (un cours, la télé) :
# voix inconnue ignorée (dès que ta voix est enregistrée), prise de son sans pause ignorée, échanges enchaînés limités.
# Micro, transcription et empreintes vocales SIMULÉS.
import sys, os, time, contextlib, threading
from types import SimpleNamespace as NS
os.environ["HOME"] = os.path.abspath("home_ecoute_filtre_%d" % int(time.time())); os.makedirs(os.environ["HOME"], exist_ok=True)
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE", "JARVIS_SANS_BILAN"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE)
import happy as j
import happy_locuteurs as L
j._sortie = lambda *a, **k: None
j.parler = lambda *a, **k: None
j.attendre_fin_parole = lambda *a, **k: None
j.prendre_interruption = lambda: ""

# --- micro simulé : chaque prise de son = (texte, secondes d'audio, statut de la voix)
SCENARIO = []
class Attente(Exception):
    pass
class Reco:
    def __init__(self): self.operation_timeout = 0; self.energy_threshold = 300; self.pause_threshold = 0.8; self.non_speaking_duration = 0.5
    def adjust_for_ambient_noise(self, *a, **k): pass
    def listen(self, source, timeout=None, phrase_time_limit=None):
        if not SCENARIO:
            raise Attente()
        texte, duree, statut = SCENARIO[0]
        return NS(frame_data=b"\0\0" * int(16000 * duree), sample_rate=16000, sample_width=2, texte=texte, statut=statut)
def reco(r, audio):
    SCENARIO.pop(0)
    L._etat["phrase"] = {"t": time.time(), "statut": audio.statut, "profil": "principal" if audio.statut == "reconnue" else ""}
    return audio.texte
j.sr = NS(Recognizer=Reco, WaitTimeoutError=Attente, UnknownValueError=ValueError, RequestError=OSError)
j.reconnaitre = reco
j._ouvrir_micro = lambda **k: contextlib.nullcontext(NS())
j._mesurer_source = lambda s: None
j._appliquer_sensibilite = lambda r: None
j._ma_voix = lambda *a, **k: False
j.VOIX_DISPONIBLE, j.SAFE_MODE_ACTIF = True, False
j.MICRO_COUPE.clear()
VOIX = {"enregistree": False}
L._lire = lambda: {"principal": {"emb": [1.0]}} if VOIX["enregistree"] else {}


def suite(texte, duree, statut):
    SCENARIO[:] = [(texte, duree, statut)]
    return repr(j.ecouter_suite())


print("=== 1. Sans voix enregistrée : rien n'est filtré par la voix")
print("voix inconnue :", suite("et donc la dérivée de x carré", 3, "inconnue"))

print("\n=== 2. Ta voix enregistrée : les voix inconnues sont ignorées")
VOIX["enregistree"] = True
print("voix inconnue (le prof) :", suite("et donc la dérivée de x carré", 3, "inconnue"))
print("ta voix :", suite("mets un minuteur de dix minutes", 3, "reconnue"))
print("phrase trop courte pour juger :", suite("oui merci", 0.8, "trop courte"))
j.CONFIG["ecoute_voix_connues"] = False
print("option coupée, voix inconnue :", suite("et donc la dérivée de x carré", 3, "inconnue"))
j.CONFIG["ecoute_voix_connues"] = True

print("\n=== 3. On a parlé sans pause jusqu'à la limite (12 s) : ignoré")
print("12 s sans pause :", suite("alors on reprend le chapitre trois les fonctions affines", 12, "reconnue"))
print("6 s :", suite("rappelle-moi de réviser les fonctions affines ce soir", 6, "reconnue"))

print("\n=== 4. Bouton « parler » ou raccourci clavier : aucun filtre (c'est toi qui as appuyé)")
SCENARIO[:] = [("note que le contrôle est jeudi", 3, "inconnue")]
print("voix inconnue au bouton :", repr(j.ecouter_micro()))

print("\n=== 5. Veille en ligne : « Happy » d'une voix inconnue ignoré")
j.CONFIG["reveil_local"] = j.CONFIG["reveil_porcupine"] = False
j._alternatives_google = lambda r, a: []
SCENARIO[:] = [("happy quelle heure est-il", 2.5, "inconnue"), ("happy quelle heure est-il", 2.5, "reconnue")]
print("réveillé par :", repr(j.attendre_mot_reveil(threading.Event())), "| restant :", len(SCENARIO))

print("\n=== 6. Conversation continue : 5 échanges au plus, puis veille")
import happy_serveur as S
TRAITES = []
class FauxCtrl:
    traitement_en_cours = False; micro_coupe = False
    arret_conversation = threading.Event()
    def definir_etat(self, e): pass
    def _debuter_traitement(self): pass
    def _traiter(self, texte, vocal=False): TRAITES.append(texte); return True
j.ecouter_suite = lambda: "et après ?"
j.est_fin_conversation = lambda t: False
print("réglage par défaut :", j.CONFIG["conversation_tours_max"])
S.Controleur._suite_conversation(FauxCtrl(), threading.Event())
print("échanges traités :", len(TRAITES))
j.CONFIG["conversation_tours_max"] = 2; TRAITES.clear()
S.Controleur._suite_conversation(FauxCtrl(), threading.Event())
print("avec 2 :", len(TRAITES))

print("\n=== 7. Réglage dans l'interface")
print({k: v for k, v in L.regler("voix_connues", False).items() if k == "voix_connues"}, j.CONFIG["ecoute_voix_connues"])
L.regler("voix_connues", True)
