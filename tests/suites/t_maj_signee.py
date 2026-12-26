import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# Mises à jour signées : HAPPY n'installe tout seul que ce que son créateur a signé, même si le compte GitHub est volé.
import hashlib, json, os, sys, time
from types import SimpleNamespace as NS
os.environ["HOME"] = os.path.abspath("home_maj_%d" % int(time.time())); os.makedirs(os.environ["HOME"], exist_ok=True)
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE)
from cryptography.hazmat.primitives import serialization as SE
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
import base64
import cle_createur as K
import happy as j
import happy_createur as C
import happy_demarrage as D
j.VERSION_JARVIS = "10.2.1"


def paire(nom):
    p = Ed25519PrivateKey.generate()
    chemin = os.path.abspath(nom + ".pem")
    with open(chemin, "wb") as f:
        f.write(p.private_bytes(SE.Encoding.PEM, SE.PrivateFormat.PKCS8, SE.BestAvailableEncryption(b"phrase de test")))
    return chemin, base64.b64encode(p.public_key().public_bytes(SE.Encoding.Raw, SE.PublicFormat.Raw)).decode()


K.ICI = os.path.abspath("projet"); os.makedirs(K.ICI, exist_ok=True)
(K.PRIVEE, PUB), (AUTRE, PUB_AUTRE) = paire("mienne"), paire("pirate")
K.getpass = NS(getpass=lambda q="": PHRASE[0])
PHRASE = ["phrase de test"]
EXE = b"MZ" + b"installeur" * 50
SHA = hashlib.sha256(EXE).hexdigest()


def signer(version="10.3.0", sha=SHA, fichier="Happy-Setup.exe"):
    try:
        return K.signer_maj(version, fichier, sha)
    except SystemExit as e:
        return str(e)


print("=== 1) signature à la publication")
print("   clé publique absente du programme :", signer()[:60])
with open(os.path.join(K.ICI, "createur.pub"), "w") as f:
    f.write(PUB)
bonne = signer()
print("   signée :", sorted(bonne), "| phrase fausse :", end=" ")
PHRASE[0] = "non"; print(signer()); PHRASE[0] = "phrase de test"

print("=== 2) ce que HAPPY accepte d'installer")
C.CLE_PUBLIQUE_INTEGREE = PUB
RELEASE = {"tag_name": "v10.3.0", "html_url": "https://github.com/moi/happy_release/releases/tag/v10.3.0", "body": "", "assets": [
    {"name": "Happy-Setup.exe", "browser_download_url": "https://github.com/x/Happy-Setup.exe", "digest": "sha256:" + SHA},
    {"name": "Happy-Setup.exe.sig", "browser_download_url": "https://github.com/x/Happy-Setup.exe.sig"}]}
SERVI = {}
D.requests = NS(get=lambda url, **k: NS(content=SERVI["sig"], raise_for_status=lambda: None))
sys_vrai, D.sys = D.sys, NS(platform="win32", frozen=False)


def essai(nom, sig, release=RELEASE):
    SERVI["sig"] = sig if isinstance(sig, bytes) else json.dumps(sig).encode()
    info = D._lire_release_github(release)
    try:
        print(f"   {nom:44} acceptée : {D.empreinte_de_confiance(info) == SHA}")
    except ValueError as e:
        print(f"   {nom:44} refusée : {str(e)[:70]}")


essai("signée par le créateur", bonne)
sans = {**RELEASE, "assets": RELEASE["assets"][:1]}
essai("compte GitHub volé : pas de signature", b"", sans)
K.PRIVEE = AUTRE
with open(os.path.join(K.ICI, "createur.pub"), "w") as f:
    f.write(PUB_AUTRE)
essai("signée avec une autre clé", signer())
essai("signature modifiée", {**bonne, "sha256": "0" * 64})
essai("signature d'une ancienne version", {**bonne, "version": "10.2.9"})
essai("vraie signature, version annoncée différente", bonne, {**RELEASE, "tag_name": "v10.4.0"})
essai("version plus vieille que la mienne", bonne, {**RELEASE, "tag_name": "v10.1.0"})
essai("fichier illisible", b"<html>")
os.makedirs(os.path.join(os.environ["HOME"], ".happy"), exist_ok=True)
with open(os.path.join(os.environ["HOME"], ".happy", "createur.pub"), "w") as f:
    f.write(PUB_AUTRE)
C.CLE_PUBLIQUE_INTEGREE = ""
C._dossier_programme = lambda: os.path.abspath("vide")
print("   clé posée dans le dossier de données : ignorée", C.cle_programme() == b"")
essai("HAPPY compilé sans clé : empreinte de GitHub", b"", sans)
print("   vérifié aussi sans le module cryptography :", C._verifier_pur(base64.b64decode(PUB), base64.b64decode(bonne["signature"]), C.octets_maj("10.3.0", "Happy-Setup.exe", SHA)))
os._exit(0)
