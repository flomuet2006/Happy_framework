"""
HAPPY -- SIGNER L'INSTALLEUR DEPUIS TON TÉLÉPHONE, AVEC FACE ID (PC du créateur seulement)

Sans ce réglage, rien ne change : la fenêtre de fabrication demande ta phrase de passe, et elle la demandera toujours si tu préfères.

    * préparer, une fois : « prépare la signature » dans l'appli du téléphone, Face ID, puis ta phrase de passe dans une fenêtre du PC.
      La clé de signature est alors rangée une deuxième fois, chiffrée pour ton téléphone ;
    * signer : l'installeur est prêt, l'appli te le montre, Face ID. Le téléphone donne alors un secret que lui seul sait refaire (norme
      WebAuthn, extension PRF) : il ouvre la clé, HAPPY signe CET installeur, et oublie tout.

Ce qui reste sur le PC ne suffit pas pour signer : sans ton téléphone et toi devant, la boîte ne s'ouvre pas. Ta phrase de passe n'est lue
que par cle_createur.py, dans sa fenêtre : ni HAPPY ni le téléphone ne la voient. Le secret et la clé ne vont ni au journal, ni sur le disque,
ni à une IA. Ce qui n'est pas couvert : un programme qui contrôlerait HAPPY pendant que tu signes.
"""
import base64
import hashlib
import os
import re
import secrets
import subprocess
import sys
import threading
import time

import happy_coffre
import happy_createur as C

SEL = hashlib.sha256(b"HAPPY signature de l'installeur 1").digest()      # public : ce que le téléphone transforme en secret
PREPARER_S, SIGNER_S = 15 * 60, 12 * 3600
FENETRE = "cle_createur.py"
_core = None
_verrou = threading.RLock()
_demande = {}                  # ce que ton téléphone peut valider : {"id", "genre", "version", "sha256", "texte", "t"}
_reponses = {}                 # id -> {"etat": "signe" ou "refuse", "signature"} : la fenêtre de fabrication vient la chercher


def _chemin() -> str:
    return os.path.join(C.dossier_createur(), "signature_telephone.json")


def _lire() -> dict:
    try:
        d = happy_coffre.lire_json(_chemin())
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _ecrire(d: dict):
    os.makedirs(C.dossier_createur(), exist_ok=True)
    happy_coffre.ecrire_json(_chemin(), d)


def prete() -> bool:
    return bool(_lire().get("boite"))


def retirer() -> str:
    with _verrou:
        _demande.clear()
    try:
        os.remove(_chemin())
    except FileNotFoundError:
        return "Aucun téléphone ne peut signer : rien à retirer."
    return "C'est retiré : pour signer un installeur, il faudra ta phrase de passe sur le PC."


# ---------------------------------------------------------------- la boîte : fermée par n'importe qui, ouverte par ton seul téléphone
def _derive(entree: bytes, sel: bytes, info: bytes) -> bytes:
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.kdf.hkdf import HKDF
    return HKDF(hashes.SHA256(), 32, sel, info).derive(entree)


def _paire(secret: bytes):
    from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PrivateKey
    return X25519PrivateKey.from_private_bytes(_derive(secret, SEL, b"paire"))


def _brut(publique) -> bytes:
    from cryptography.hazmat.primitives import serialization
    return publique.public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)


def ranger_cle(graine: bytes):
    """Appelé par cle_createur.py, une fois ta phrase de passe vérifiée : la clé de signature, chiffrée pour ton téléphone."""
    from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PrivateKey, X25519PublicKey
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    d = _lire()
    if not d.get("publique"):
        raise ValueError("dis d'abord « prépare la signature » dans l'appli HAPPY de ton téléphone")
    lui, nous = base64.b64decode(d["publique"]), X25519PrivateKey.generate()
    la_notre = _brut(nous.public_key())
    cle = _derive(nous.exchange(X25519PublicKey.from_public_bytes(lui)), la_notre + lui, b"boite")
    hasard = secrets.token_bytes(12)
    boite = la_notre + hasard + AESGCM(cle).encrypt(hasard, graine, b"HAPPY signature")
    _ecrire({**d, "boite": base64.b64encode(boite).decode()})


def _signer(secret: bytes, version: str, sha: str) -> dict:
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PublicKey
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    d, moi = _lire(), _paire(secret)
    lui, boite = _brut(moi.public_key()), base64.b64decode(d["boite"])
    cle = _derive(moi.exchange(X25519PublicKey.from_public_bytes(boite[:32])), boite[:32] + lui, b"boite")
    privee = Ed25519PrivateKey.from_private_bytes(AESGCM(cle).decrypt(boite[32:44], boite[44:], b"HAPPY signature"))
    fichier = _installeur()[0]
    return {"version": version, "fichier": fichier, "sha256": sha, "signature": base64.b64encode(privee.sign(C.octets_maj(version, fichier, sha))).decode()}


def _installeur() -> tuple:
    """(nom, empreinte) de l'installeur de ce dossier, relu à chaque fois."""
    import publier_github as P
    return os.path.basename(P.INSTALLEUR), P.sha256(P.INSTALLEUR)


# ---------------------------------------------------------------- dans l'appli du téléphone (jamais Telegram ni Discord)
_RE_PREPARE = re.compile(r"^\W*(?:(?:happy|jarvis)\W+)?(?:pr[ée]pare[rz]?|active[rz]?|configure[rz]?)\s+la signature(?:\s+(?:de l['’ ]\s*install(?:at)?eur|(?:depuis|avec|sur) (?:mon |le )?(?:t[ée]l[ée]phone|iphone|face ?id)))*\W*$", re.I)
_RE_RETIRE = re.compile(r"^\W*(?:(?:happy|jarvis)\W+)?(?:retire[rz]?|d[ée]sactive[rz]?|enl[èe]ve[rz]?)\s+la signature(?:\s+(?:de l['’ ]\s*install(?:at)?eur|(?:depuis|avec|sur|du|de) (?:mon |le )?(?:t[ée]l[ée]phone|iphone|face ?id)))*\W*$", re.I)


def demande_du_telephone(texte: str):
    if _RE_RETIRE.match(texte):
        return retirer()
    if not _RE_PREPARE.match(texte):
        return None
    if not os.path.isfile(os.path.join(C.dossier_createur(), "cle_privee.pem")):
        return "Ta clé de signature n'est pas sur ce PC."
    with _verrou:
        _poser("preparer", "", "", "Je prépare la signature des installeurs avec ton visage. Une fenêtre va s'ouvrir sur ton PC : il faudra y taper ta phrase de passe, une seule fois.")
    return "Touche « Préparer » sur la carte et montre ton visage. Reste près de ton PC : tu y taperas ta phrase de passe, une seule fois."


def _poser(genre: str, version: str, sha: str, texte: str) -> dict:
    _demande.clear()
    _demande.update(id="signer-" + secrets.token_hex(8), genre=genre, version=version, sha256=sha, texte=texte, t=time.time())
    return dict(_demande)


def accord_telephone():
    """La carte à montrer dans l'appli ; None s'il n'y en a pas."""
    with _verrou:
        if _demande and time.time() - _demande["t"] > (SIGNER_S if _demande["genre"] == "signer" else PREPARER_S):
            _demande.clear()
        if not _demande:
            return None
        d = dict(_demande)
    return {**d, "mode": "signature" if d["genre"] == "signer" else "signature_preparer", "nom": f"HAPPY {d['version']}".strip(),
            "sel": base64.urlsafe_b64encode(SEL).decode().rstrip("="), "objet": "|".join((d["id"], d["genre"], d["version"], d["sha256"]))}


def repondre_du_telephone(ident: str, oui: bool, secret: str = "") -> str:
    """Appelé une fois le visage vérifié (happy_mobile.Verrou)."""
    with _verrou:
        d = accord_telephone()
        if not d or d["id"] != str(ident):
            return "Cette demande n'est plus valable. Rien n'est parti."
        if not oui:
            _demande.clear()
            if d["genre"] == "signer":
                _reponses[d["id"]] = {"etat": "refuse"}
                return "D'accord, l'installeur n'est pas publié."
            return "D'accord, je ne change rien."
        try:
            octets = base64.urlsafe_b64decode(str(secret or "")[:200] + "==")
            if len(octets) != 32:
                raise ValueError
            publique = base64.b64encode(_brut(_paire(octets).public_key())).decode()
        except ValueError:
            return "Ton téléphone n'a pas donné le secret qu'il faut. Rien n'est signé. Dans les Réglages de l'appli, retire le verrouillage, remets-le, puis redis « prépare la signature »."
        if d["genre"] == "preparer":
            _demande.clear()
            _ecrire({"publique": publique})
            return ouvrir_fenetre()
        if publique != _lire().get("publique"):
            return "Ce n'est pas le téléphone que tu as préparé. Rien n'est signé : tape ta phrase de passe sur le PC, ou redis « prépare la signature »."
        try:
            if _installeur()[1] != d["sha256"]:
                _demande.clear()
                return "L'installeur a changé depuis la question. Rien n'est signé."
            signature = _signer(octets, d["version"], d["sha256"])
        except Exception as e:
            _core.logger.warning("Signature depuis le téléphone : %s.", type(e).__name__)
            return "Je n'ai pas pu ouvrir ta clé. Rien n'est signé : tape ta phrase de passe sur le PC."
        _demande.clear()
        _reponses[d["id"]] = {"etat": "signe", "signature": signature}
    _core.logger.info("Installeur de HAPPY %s signé depuis le téléphone.", d["version"])
    return f"C'est signé : je mets HAPPY {d['version']} en ligne."


def ouvrir_fenetre() -> str:
    import happy_github as G
    dossier = G._dossier_happy()
    python = os.path.join(dossier, ".venv", "Scripts", "python.exe")
    try:
        subprocess.Popen([python if os.path.isfile(python) else sys.executable, "-X", "utf8", FENETRE, "telephone"], cwd=dossier,
                         creationflags=getattr(subprocess, "CREATE_NEW_CONSOLE", 0))
    except OSError:
        return "Je n'ai pas pu ouvrir la fenêtre sur ton PC. Redis « prépare la signature » quand tu seras devant."
    return "Je t'ai reconnu. Tape maintenant ta phrase de passe dans la fenêtre ouverte sur ton PC."


# ---------------------------------------------------------------- la fenêtre de fabrication (publier_tout.py), par l'adresse locale de HAPPY
def pour_la_fenetre(c: dict) -> dict:
    """{"version"} : demande la signature au téléphone. {"id"} : où en est la réponse. {"oublier": id} : tu as choisi de taper ta phrase."""
    if c.get("id") or c.get("oublier"):
        ident = str(c.get("id") or c.get("oublier"))
        with _verrou:
            if c.get("oublier") and _demande.get("id") == ident:
                _demande.clear()
            a = accord_telephone()
            return _reponses.pop(ident, None) or {"etat": "attente" if a and a["id"] == ident else "inconnu"}
    import happy_publication as U
    e = U.en_cours()
    if not prete() or e.get("etape") != "fabrication" or e.get("version") != str(c.get("version")):
        return {"etat": "non"}
    sha = str(e.get("installeur") or "")             # noté par la fenêtre ; relu sur le fichier au moment de signer
    if not sha:
        return {"etat": "non"}
    with _verrou:
        if accord_telephone() and (_demande["genre"], _demande["version"], _demande["sha256"]) == ("signer", e["version"], sha):
            return {"etat": "attente", "id": _demande["id"]}
        d = _poser("signer", e["version"], sha, f"L'installeur de HAPPY {e['version']} est prêt. Je le signe et je le mets en ligne pour tout le monde. Empreinte : {sha[:12]}…")
    try:
        _core.pousser_question(f"L'installeur de HAPPY {e['version']} est prêt. Touche pour le signer et le mettre en ligne, ou non.", "signature", d["id"], [], lien="/?plan=" + d["id"])
    except Exception:
        _core.logger.exception("Signature : question au téléphone.")
    return {"etat": "attente", "id": d["id"]}
