import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# « Mes IA » : déconnecter un service efface sa clé de ce PC et ne laisse rien derrière.
import sys, os, json, time
os.environ["HOME"] = os.path.abspath("home_mia_%d" % int(time.time())); os.makedirs(os.environ["HOME"], exist_ok=True)
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE"):
    os.environ[v] = "1"
os.environ.pop("GROQ_API_KEY", None)
sys.path.insert(0, RACINE)
import happy as j
import happy_passerelle as P

COFFRE = {"mistral": "cle-mistral-de-test", "gemini": "cle-gemini-de-test"}     # le coffre du PC, remplacé par un dictionnaire
P.coffre_lire = lambda f: COFFRE.get(f, "")
P.coffre_effacer = lambda f: COFFRE.pop(f, None)
j._creer_client_ia = lambda cle: object()


def connectes():
    e = P.etat()
    return [l["id"] for l in [e["groq"], *e["fournisseurs"]] if l["etat"] != "absent"]


def sur_disque(texte):
    with open(j.CHEMIN_CONFIG, encoding="utf-8") as f:
        return texte in f.read()


j.definir_cle_api("gsk_cle_de_test_0123456789")
j.CONFIG.update(passerelle_connectes={"mistral": True, "gemini": True}, passerelle_modeles={"mistral": "m", "gemini": "g"},
                passerelle_reconnecter={"mistral": True}, ia_principale="mistral")
P._pause["mistral"] = {"jusqua": time.time() + 500, "raison": "quota"}
print("=== 1) au départ :", connectes(), "| IA principale :", j.CONFIG["ia_principale"])

print("=== 2) déconnecter l'IA principale : la clé, le modèle et la pause disparaissent, le choix redevient automatique")
print("  ", P.regler("deconnecter", "mistral"))
print("   clé :", COFFRE.get("mistral"), "| modèles :", j.CONFIG["passerelle_modeles"], "| à reconnecter :", j.CONFIG["passerelle_reconnecter"],
      "| en pause :", "mistral" in P._pause, "| IA principale :", repr(j.CONFIG["ia_principale"]))
print("   restent :", connectes())

print("=== 3) déconnecter Groq")
print("  ", P.regler("deconnecter", "groq"))
print("   moteur :", j.client_ia is not None, "| clé sur le disque :", sur_disque("gsk_cle_de_test"), "| restent :", connectes())

print("=== 4) Groq connecté par une variable du PC : HAPPY le dit, il ne peut pas l'effacer")
os.environ["GROQ_API_KEY"] = "gsk_variable_du_pc"
j.definir_cle_api("")
print("  ", P.regler("deconnecter", "groq"))
del os.environ["GROQ_API_KEY"]; j.definir_cle_api("")

print("=== 5) cas particuliers")
print("   inconnu  :", P.regler("deconnecter", "nimporte"))
def panne(f): raise OSError("disque plein")
P.coffre_effacer = panne
j.logger.disabled = True
print("   panne    :", P.regler("deconnecter", "gemini"), "| toujours là :", connectes())
os._exit(0)
