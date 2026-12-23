import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# Le VRAI chiffrement du compte Windows : les autres suites l'imitent. Les cinq modules qui gardent un secret le chiffrent et
# le relisent, même quand un autre programme a changé les types des fonctions partagées par ctypes. Ignorée hors de Windows.
import sys, os, json, time
MAISON = os.environ["HOME"] = os.path.abspath("home_coffrewin_%d" % int(time.time()))
DONNEES = os.path.join(MAISON, ".happy"); os.makedirs(DONNEES)
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE)
import happy_coffre as C
if not C.chiffre():
    print("a besoin de Windows (vrai chiffrement du compte)"); sys.stdout.flush(); os._exit(77)
import ctypes

CLES = {"groq": "gsk_faux-0123456789abcdefghij", "ia": "faux-ia-0123456789", "github": "ghp_faux0123456789", "google": "faux-google-0123456789",
        "ed": "faux-ed-0123456789", "box": "faux-box-0123456789"}
def trouvees():
    """Les secrets lisibles dans un fichier du dossier de HAPPY."""
    s = []
    for d, _, fichiers in os.walk(DONNEES):
        for n in fichiers:
            with open(os.path.join(d, n), "rb") as f: t = f.read()
            s += [f"{k} dans {n}" for k, v in CLES.items() if v.encode() in t]
    return s

print("=== 1) chiffrer et relire")
for nom, contenu in (("un texte accentué", "clé é 🔑".encode("utf-8")), ("trois octets", b"abc"), ("3 Mo", os.urandom(3_000_000))):
    s = C.sceller(contenu); print("  ", nom, "| relu :", C.desceller(s) == contenu, "| illisible :", contenu not in s)
s = bytearray(C.sceller(b"secret")); s[len(s) // 2] ^= 0xFF
try: C.desceller(bytes(s)); print("   abîmé : accepté")
except OSError as e: print("   abîmé :", e)

print("=== 2) premier lancement : la clé quitte config.json")
with open(os.path.join(DONNEES, "config.json"), "w", encoding="utf-8") as f: json.dump({"cle_api_groq": CLES["groq"]}, f)
import happy as j
print("   en mémoire :", j.CONFIG["cle_api_groq"] == CLES["groq"], "| au coffre :", C.lire("config.cle_api_groq") == CLES["groq"], "| lisible quelque part :", trouvees())

import happy_passerelle as P, happy_google as G, happy_ecoledirecte as E, happy_reseau as R, happy_visage as V
R.hotes_bbox = lambda forcer=False: []                      # la box n'est pas appelée
class AUTRE(ctypes.Structure): _fields_ = [("n", ctypes.c_uint32), ("p", ctypes.POINTER(ctypes.c_char))]
def tout():
    P.coffre_ecrire("mistral", CLES["ia"]); C.ecrire("github", CLES["github"]); G._ecrire_jetons({"refresh_token": CLES["google"]})
    E._garder_secret(CLES["ed"], None); E._secret.update(mdp=None, fa=None); R.bbox_relier(CLES["box"]); R._bbox["mdp"] = None
    j.CONFIG["ed_identifiant"] = "flo"; V._ecrire({"principal": {"emb": [0.5] * 128, "t": 1}})
    print("   relus : Mes IA", P.coffre_lire("mistral") == CLES["ia"], "| GitHub", C.lire("github") == CLES["github"], "| Google", G._lire_jetons().get("refresh_token") == CLES["google"],
          "| EcoleDirecte", E.relie(), "| box", R._mdp_bbox() == CLES["box"], "| visage", V.connus(), "| Groq", C.lire("config.cle_api_groq") == CLES["groq"])
    print("   lisible quelque part :", trouvees())
print("=== 3) les cinq modules, dans le même programme"); tout()
print("=== 4) un autre module a changé les types des fonctions partagées de Windows")
for f in (ctypes.windll.crypt32.CryptProtectData, ctypes.windll.crypt32.CryptUnprotectData):
    f.argtypes = [ctypes.POINTER(AUTRE)] + [ctypes.c_void_p] * 4 + [ctypes.c_uint32, ctypes.POINTER(AUTRE)]
tout()
sys.stdout.flush(); os._exit(0)
