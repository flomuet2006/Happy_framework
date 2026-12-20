import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# En-tête « IA active : … » : il doit montrer l'IA principale choisie dans Réglages (Gemini…), pas toujours Groq.
import sys, os, time
from types import SimpleNamespace as NS
os.environ["HOME"] = os.path.abspath("home_indic_%d" % int(time.time())); os.makedirs(os.environ["HOME"], exist_ok=True)
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE)
import happy_passerelle as P

CONNECTES = {"gemini", "mistral"}
PAUSES = {}
P.connecte = lambda f: f in CONNECTES
P.a_reconnecter = lambda f: False
P._restant = lambda f: PAUSES.get(f, 0)
P.detecter_9router = lambda: False
P.type_coffre = lambda: "test"
P.journal = lambda n=15: []
P._cfg = lambda cle, defaut=None: defaut

def faux_coeur(principale, groq_ok=True, groq_pause=False):
    return NS(client_ia=object() if groq_ok else None, groq_sature=lambda: groq_pause, _GROQ_SATURE_JUSQUA=0,
              ia_principale=lambda: principale, _local=None)

def voir(titre, **kw):
    P._core = faux_coeur(**kw)
    e = P.etat()
    print(f"  {titre} -> actif : {e['actif']!r}, pastille : {e['pastille']}")
    return e

print("=== 1) clé Groq + Gemini connecté")
voir("IA principale = Gemini", principale="gemini")
voir("IA principale = Groq (aucun choix)", principale="")
voir("IA principale = Mistral", principale="mistral")

print("\n=== 2) le service choisi est en pause : on retombe sur Groq, pastille orange")
PAUSES["gemini"] = 600
voir("Gemini en pause", principale="gemini")
PAUSES.clear()

print("\n=== 3) sans clé Groq")
voir("Gemini choisi, pas de Groq", principale="gemini", groq_ok=False)
voir("aucun choix, pas de Groq", principale="", groq_ok=False)

print("\n=== 4) Groq en pause (quota), Gemini choisi")
voir("Gemini choisi, Groq en pause", principale="gemini", groq_pause=True)
print("FIN")
