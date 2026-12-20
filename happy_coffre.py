"""
H.A.P.P.Y. -- COFFRE À SECRETS (jetons des compétences : GitHub, et les suivantes)
====================================================================================
Un seul endroit pour garder un secret (jeton d'accès, clé d'API) sur le disque :

    * Windows : chiffré avec TON compte Windows (DPAPI), comme les jetons Google et EcoleDirecte. Copié sur un
      autre PC ou lu par un autre compte Windows, le fichier est illisible ;
    * macOS / Linux : fichier lisible par toi seul (droits 600). Pas de chiffrement maison : un faux sentiment de
      sécurité serait pire. Le trousseau du système reste possible plus tard sans changer les modules ;
    * un secret n'est JAMAIS renvoyé à l'IA, jamais écrit dans le journal, jamais envoyé au téléphone. Les modules
      ne montrent que `masquer(secret)` (« ghp_…a1b2 »).

Utilisation (dans un module) :
    import happy_coffre
    happy_coffre.ecrire("github", "ghp_...")      # remplace
    jeton = happy_coffre.lire("github")           # "" s'il n'y en a pas (ou s'il est illisible)
    happy_coffre.effacer("github")
"""
import base64
import json
import os
import re
import threading

_verrou = threading.Lock()
FICHIER = "coffre.json"
_dossier_force = None          # réglé par happy_domaines au démarrage (DOSSIER_DONNEES de HAPPY)


def _dossier() -> str:
    return _dossier_force or os.path.join(os.path.expanduser("~"), ".happy")


def _chemin() -> str:
    return os.path.join(_dossier(), FICHIER)


def _dpapi(donnees: bytes, chiffrer: bool) -> bytes:
    import ctypes
    from ctypes import wintypes

    class BLOB(ctypes.Structure):
        _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]

    tampon = ctypes.create_string_buffer(donnees, len(donnees))
    entree = BLOB(len(donnees), ctypes.cast(tampon, ctypes.POINTER(ctypes.c_char)))
    sortie = BLOB()
    crypt32, kernel32 = ctypes.windll.crypt32, ctypes.windll.kernel32
    fonction = crypt32.CryptProtectData if chiffrer else crypt32.CryptUnprotectData
    if not fonction(ctypes.byref(entree), None, None, None, None, 0x01, ctypes.byref(sortie)):
        raise OSError("DPAPI a refusé l'opération.")
    try:
        return ctypes.string_at(sortie.pbData, sortie.cbData)
    finally:
        kernel32.LocalFree(sortie.pbData)


def _lire_tout() -> dict:
    try:
        with open(_chemin(), encoding="utf-8") as f:
            brut = json.load(f)
    except (OSError, ValueError):
        return {}
    if not isinstance(brut, dict):
        return {}
    sortie = {}
    for nom, v in brut.items():
        if not isinstance(v, dict):
            continue
        try:
            if "dpapi" in v:
                sortie[nom] = _dpapi(base64.b64decode(v["dpapi"]), False).decode("utf-8")
            elif isinstance(v.get("clair"), str):
                sortie[nom] = v["clair"]
        except Exception:
            continue                                   # autre compte Windows, fichier abîmé : secret perdu, pas planté
    return sortie


def _ecrire_tout(secrets: dict):
    contenu = {}
    for nom, valeur in secrets.items():
        entree = {"clair": valeur}
        if os.name == "nt":
            try:
                entree = {"dpapi": base64.b64encode(_dpapi(valeur.encode("utf-8"), True)).decode("ascii")}
            except Exception:
                pass
        contenu[nom] = entree
    os.makedirs(_dossier(), exist_ok=True)
    temp = _chemin() + ".tmp"
    descripteur = os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(descripteur, "w", encoding="utf-8") as f:
        json.dump(contenu, f)
    try:
        os.chmod(temp, 0o600)
    except OSError:
        pass
    os.replace(temp, _chemin())


def _nom_valide(nom: str) -> str:
    nom = str(nom or "")
    if not re.fullmatch(r"[a-z0-9_.-]{1,40}", nom):
        raise ValueError("nom de secret invalide")
    return nom


def lire(nom: str) -> str:
    with _verrou:
        return _lire_tout().get(_nom_valide(nom), "")


def ecrire(nom: str, valeur: str):
    valeur = str(valeur or "").strip()
    with _verrou:
        tout = _lire_tout()
        if valeur:
            tout[_nom_valide(nom)] = valeur
        else:
            tout.pop(_nom_valide(nom), None)
        _ecrire_tout(tout)


def effacer(nom: str):
    ecrire(nom, "")


def present(nom: str) -> bool:
    return bool(lire(nom))


def chiffre() -> bool:
    """Vrai si le coffre est chiffré par le système (Windows)."""
    return os.name == "nt"


def masquer(secret: str) -> str:
    s = str(secret or "")
    if len(s) < 12:
        return "•" * len(s)
    prefixe = s.split("_", 1)[0] + "_" if "_" in s[:12] else s[:3]
    return f"{prefixe}…{s[-4:]}"
