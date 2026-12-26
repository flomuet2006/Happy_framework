import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# « Mes IA » › « Effacer ces connexions » : le profil de la fenêtre de connexion est effacé, et rien d'autre.
import os, sys, tempfile
from types import SimpleNamespace as NS
sys.path.insert(0, RACINE)
import happy_cles_auto as K
import happy_connexion_auto as A
import happy_passerelle as P
d = tempfile.mkdtemp()
P._core = NS(DOSSIER_DONNEES=d, CONFIG={}, _journal=None)


def preparer():
    os.makedirs(os.path.join(d, K.PROFIL, "Default"), exist_ok=True)
    open(os.path.join(d, K.PROFIL, "Default", "Cookies"), "w").close()
    open(os.path.join(d, "memoire.json"), "w").close()


print("rien à effacer      :", P.regler("effacer_fenetre")["ok"], "| présent :", K.profil_present())
preparer()
A._reserver("ia_gemini")
print("connexion en cours  :", P.regler("effacer_fenetre"), "| profil gardé :", K.profil_present())
A._noter("ia_gemini", actif=False)
vrai = os.rename
def occupe(*a): raise PermissionError("fichier utilisé")
os.rename = occupe
print("fenêtre ouverte     :", P.regler("effacer_fenetre"), "| profil gardé :", os.listdir(os.path.join(d, K.PROFIL)))
os.rename = vrai
print("effacée             :", P.regler("effacer_fenetre"), "| reste :", sorted(os.listdir(d)))
