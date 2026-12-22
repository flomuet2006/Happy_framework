import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# 6.15 : HAPPY ne se répond plus à lui-même (sa voix dans les enceintes reprise par le micro). Micro et voix SIMULÉS.
import sys, os, time, threading
os.environ["HOME"] = os.path.abspath("home_echo_%d" % int(time.time())); os.makedirs(os.environ["HOME"], exist_ok=True)
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE", "JARVIS_SANS_BILAN"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE)
import happy as j
j._sortie = lambda *a, **k: None                    # pas de messages spontanés (bilan du soir…) dans la sortie
j.parler = lambda *a, **k: None                      # idem : seul le test fait parler HAPPY

DIT = "Il est quinze heures douze. Je suis Happy, ton assistant, dis-moi si tu as besoin d'autre chose."
DUREE = {"s": 1.0}
j._prononcer_sans_suivi = lambda texte: time.sleep(DUREE["s"])     # « parle » 1 s

def jusqua(f, s=30):                       # attend un résultat au lieu d'un temps fixe (serveur de tests parfois très lent)
    fin = time.time() + s
    while time.time() < fin and not f():
        time.sleep(0.03)


print("=== 1) HAPPY sait quand il parle")
t0 = time.time()
fil = threading.Thread(target=j._prononcer, args=(DIT,)); fil.start(); jusqua(lambda: j.PAROLE["en_cours"])
print("   pendant qu'il parle :", bool(j.PAROLE["en_cours"]), "| parle_pendant :", j.parle_pendant(t0))
fil.join()
print("   juste après (écho de la pièce) :", j.parle_pendant(time.time()))
time.sleep(j.MARGE_ECHO_S + 0.1)
print("   1 s après :", j.parle_pendant(time.time()), "| écoute commencée avant sa phrase :", j.parle_pendant(t0 - 0.5))

print("\n=== 2) ce que le micro a entendu pendant qu'il parlait")
fil = threading.Thread(target=j._prononcer, args=(DIT,)); t1 = time.time(); fil.start(); jusqua(lambda: j.PAROLE["en_cours"])
for entendu in ("Je suis Happy ton assistant", "Happy dis-moi si tu as besoin d'autre chose", "Happy, mets de la musique", "non merci c'est bon"):
    print(f"   {entendu!r:48} -> {'ignoré (sa propre voix)' if j._ma_voix(entendu, t1) else 'gardé (c est toi)'}")
fil.join(); time.sleep(j.MARGE_ECHO_S + 0.1)
print("   sa phrase répétée PLUS TARD par toi, micro ouvert après :", "ignorée" if j._ma_voix("je suis happy ton assistant", time.time()) else "gardée")

print("\n=== 3) la suite de conversation attend la VRAIE fin de sa voix")
DUREE["s"] = 0.6
fil = threading.Thread(target=j._prononcer, args=("Une réponse un peu longue lue en flux.",)); fil.start(); jusqua(lambda: j.PAROLE["en_cours"])
t2 = time.time(); j.attendre_fin_parole(); attente = time.time() - t2
fil.join()
print("   a attendu la fin + la marge d'écho :", attente >= 0.5 + j.MARGE_ECHO_S - 0.1)

print("\n=== 4) lecture en flux : ses mots sont notés et il est marqué « en train de parler »")
chemin = os.path.join(os.environ["HOME"], "flux.wav")
j._TEXTE_WAV[chemin] = "Bonjour voici la météo du jour"
VU = {}
j._jouer_fichier_audio = lambda c: VU.update(en_cours=j.PAROLE["en_cours"]) or True
import inspect
import re, sys
src = inspect.getsource(j) + inspect.getsource(sys.modules.get("happy_voix", j))   # 9.6 : la voix vit dans happy_voix.py
print("   chemin « wav » enveloppé par je_parle :", re.search(r"with (?:_core\.)?je_parle\(\):\s+(?:_core\.)?_jouer_fichier_audio\(valeur\)", src) is not None)
with j.je_parle():
    j._noter_parole(j._TEXTE_WAV[chemin]); j._jouer_fichier_audio(chemin)
print("   en train de parler pendant la lecture :", VU["en_cours"] >= 1, "| mots notés -> écho reconnu :", j.est_echo("voici la météo du jour", 5))

print("\n=== 5) veille : le mot de réveil prononcé PAR HAPPY ne le réveille pas (vraie boucle, faux micro)")
from types import SimpleNamespace as NS
import contextlib
class Attente(Exception): pass
SCENARIO = [  # (HAPPY parle pendant la capture ?, ce que le micro a compris)
    (True, "il est quinze heures je suis happy ton assistant"),      # sa voix, pendant qu'il parle
    (False, "je suis happy ton assistant dis-moi"),                   # traîne d'écho juste après
    (False, "happy mets de la musique")]                              # toi
RESTE = list(SCENARIO)
ECARTEES = []
def ecoute(source, timeout=None, phrase_time_limit=None):
    parle, texte = RESTE[0]
    if parle:                                         # écartée sans être transcrite
        ECARTEES.append(RESTE.pop(0)[1])
    j.PAROLE["en_cours"] = 1 if parle else 0
    j.PAROLE["fin"] = time.time() - (0 if parle else 0.2)
    j.PAROLE["debut"] = time.time() - 3
    if not parle:
        j._noter_parole(DIT.replace("Il est quinze heures douze.", "Il est quinze heures. Je suis Happy ton assistant"))
    return texte
class Reco:
    def __init__(self): self.operation_timeout = 0; self.energy_threshold = 300
    def adjust_for_ambient_noise(self, *a, **k): pass
    listen = staticmethod(ecoute)
j.sr = NS(Recognizer=Reco, WaitTimeoutError=Attente, UnknownValueError=ValueError, RequestError=OSError)
def reco(r, audio):
    texte = RESTE.pop(0)[1]
    ECARTEES.append(texte)
    return texte
j.reconnaitre = reco
j._ouvrir_micro = lambda **k: contextlib.nullcontext(NS())
j._mesurer_source = lambda s: None
j._appliquer_sensibilite = lambda r: None
j.VOIX_DISPONIBLE, j.SAFE_MODE_ACTIF = True, False
j.CONFIG["reveil_local"] = False
print("   réveillé par :", repr(j.attendre_mot_reveil()))
print("   écartées avant (sa propre voix) :", ECARTEES[:-1])
