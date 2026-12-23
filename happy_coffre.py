"""
H.A.P.P.Y. -- COFFRE À SECRETS (clés, jetons, mots de passe, empreintes)
====================================================================================
Un seul endroit pour garder un secret (jeton d'accès, clé d'API, mot de passe d'application) sur le disque :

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
    happy_coffre.ecrire_plusieurs({"config.a": "…", "config.b": ""})      # en une fois ; vide = effacé

Un fichier entier (empreintes de visage, de voix) :
    happy_coffre.ecrire_json(chemin, donnees)     # illisible hors de ton compte Windows
    donnees = happy_coffre.lire_json(chemin)      # accepte aussi l'ancien fichier en clair

Des octets, pour un module qui a son propre fichier (Google, EcoleDirecte, la box, « Mes IA ») :
    happy_coffre.sceller(octets), happy_coffre.desceller(octets)

Déplacer un secret qui vivait ailleurs, sans jamais le perdre :
    if not happy_coffre.ranger({"spotify.refresh_token": jeton}):         # écrit, RELU, identique
        ...effacer l'ancienne copie...

Une entrée illisible ici (dossier copié depuis un autre PC) n'est jamais jetée : elle reste dans le fichier, et
`illisibles()` la signale. Les clés des réglages passent par happy_secrets, qui s'appuie sur ce module.
"""
import base64
import json
import logging
import os
import re
import threading
import time

logger = logging.getLogger("jarvis")
_prevenus = set()              # une panne du coffre est écrite une fois au journal, pas à chaque essai
_verrou = threading.RLock()
_windows = None                # les fonctions de chiffrement de Windows, ouvertes au premier usage
FICHIER = "coffre.json"
_dossier_force = None          # réglé par happy_domaines au démarrage (DOSSIER_DONNEES de HAPPY)


def _dossier() -> str:
    if _dossier_force:
        return _dossier_force
    import happy_chemins                               # avant que HAPPY ait fini de démarrer : le même dossier que lui
    return happy_chemins.dossier_donnees()


def _chemin() -> str:
    return os.path.join(_dossier(), FICHIER)


# ------------------------------------------------------------------ chiffrement du système
def chiffre() -> bool:
    """Vrai si le coffre est chiffré par le système (Windows)."""
    return os.name == "nt"


def _bibliotheque_windows():
    """(BLOB, crypt32, kernel32) pour ce module seul. `ctypes.windll` partage ses fonctions entre tous les modules : si l'un
    déclare leurs types, les appels des autres échouent. Quatre copies de ce code se gênaient ainsi avant la 10.1."""
    global _windows
    if _windows is None:
        import ctypes
        from ctypes import wintypes

        class BLOB(ctypes.Structure):
            _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]

        crypt32, kernel32 = ctypes.WinDLL("crypt32"), ctypes.WinDLL("kernel32")
        for fonction in (crypt32.CryptProtectData, crypt32.CryptUnprotectData):
            fonction.argtypes = [ctypes.POINTER(BLOB)] + [ctypes.c_void_p] * 4 + [wintypes.DWORD, ctypes.POINTER(BLOB)]
            fonction.restype = wintypes.BOOL
        kernel32.LocalFree.argtypes, kernel32.LocalFree.restype = [ctypes.c_void_p], ctypes.c_void_p
        _windows = BLOB, crypt32, kernel32
    return _windows


def _dpapi(donnees: bytes, chiffrer: bool) -> bytes:
    import ctypes
    BLOB, crypt32, kernel32 = _bibliotheque_windows()
    tampon = ctypes.create_string_buffer(donnees, len(donnees))
    entree = BLOB(len(donnees), ctypes.cast(tampon, ctypes.POINTER(ctypes.c_char)))
    sortie = BLOB()
    fonction = crypt32.CryptProtectData if chiffrer else crypt32.CryptUnprotectData
    if not fonction(ctypes.byref(entree), None, None, None, None, 0x01, ctypes.byref(sortie)):     # 0x01 : sans fenêtre
        raise OSError("Windows a refusé de chiffrer." if chiffrer else "Windows a refusé de déchiffrer (autre compte, fichier abîmé ?).")
    try:
        return ctypes.string_at(sortie.pbData, sortie.cbData)
    finally:
        kernel32.LocalFree(ctypes.cast(sortie.pbData, ctypes.c_void_p))


def sceller(donnees: bytes) -> bytes:
    """Octets lisibles par ton seul compte Windows. Lève OSError là où le système ne chiffre pas."""
    if not chiffre():
        raise OSError("ce système ne chiffre pas les données du compte")
    return _dpapi(donnees, True)


def desceller(donnees: bytes) -> bytes:
    """L'inverse de `sceller`. Lève OSError si les octets viennent d'un autre PC ou d'un autre compte."""
    if not chiffre():
        raise OSError("ce système ne chiffre pas les données du compte")
    return _dpapi(donnees, False)


def _prevenir(message: str):
    if message not in _prevenus:
        _prevenus.add(message)
        logger.warning("%s", message)


def _fermer(valeur: str) -> dict:
    """L'entrée à écrire sur le disque pour ce secret."""
    if chiffre():
        try:
            return {"dpapi": base64.b64encode(_dpapi(valeur.encode("utf-8"), True)).decode("ascii")}
        except Exception as e:                         # rarissime : gardé lisible par toi seul, rechiffré par `rechiffrer`
            _prevenir(f"Windows n'a pas chiffré un secret ({type(e).__name__} : {str(e)[:120]}). Nouvel essai au prochain lancement.")
    return {"clair": valeur}


def _ouvrir(entree: dict) -> str:
    """Le secret d'une entrée. Lève une exception s'il est illisible ici (autre compte Windows, fichier abîmé)."""
    if "dpapi" in entree:
        return _dpapi(base64.b64decode(entree["dpapi"]), False).decode("utf-8")
    if isinstance(entree.get("clair"), str):
        return entree["clair"]
    raise ValueError("entrée de coffre inconnue")


# ------------------------------------------------------------------ le fichier
def _ecrire_prive(chemin: str, contenu):
    """Écrit un JSON lisible par toi seul, en une fois (jamais de fichier à moitié écrit)."""
    os.makedirs(os.path.dirname(chemin), exist_ok=True)
    temp = f"{chemin}.{os.getpid()}.{threading.get_ident()}.tmp"
    try:
        descripteur = os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(descripteur, "w", encoding="utf-8") as f:
            json.dump(contenu, f)
            f.flush()
            os.fsync(f.fileno())
        try:
            os.chmod(temp, 0o600)
        except OSError:
            pass
        for essai in range(5):
            try:
                os.replace(temp, chemin)
                break
            except PermissionError:                    # Windows : un antivirus tient l'ancien fichier un instant
                if essai == 4:
                    raise
                time.sleep(0.05 * (essai + 1))
    finally:
        if os.path.exists(temp):
            try:
                os.remove(temp)
            except OSError:
                pass


def _brut(pour_ecrire: bool = False) -> dict:
    """Les entrées telles qu'elles sont sur le disque. Avant une écriture, un fichier qu'on n'arrive pas à lire
    (verrouillé par un antivirus…) lève OSError : on ne remplace jamais un coffre sans savoir ce qu'il contient."""
    try:
        with open(_chemin(), encoding="utf-8") as f:
            brut = json.load(f)
        if not isinstance(brut, dict):
            raise ValueError("coffre inattendu")
    except FileNotFoundError:
        return {}
    except OSError:
        if pour_ecrire:
            raise
        return {}
    except ValueError:
        if pour_ecrire:                                # fichier abîmé : mis de côté, pas écrasé
            os.replace(_chemin(), _chemin() + ".abime")
        return {}
    return {nom: v for nom, v in brut.items() if isinstance(v, dict)}


def _nom_valide(nom: str) -> str:
    nom = str(nom or "")
    if not re.fullmatch(r"[a-z0-9_.-]{1,40}", nom):
        raise ValueError("nom de secret invalide")
    return nom


# ------------------------------------------------------------------ secrets
def lire(nom: str) -> str:
    with _verrou:
        entree = _brut().get(_nom_valide(nom))
    if entree is None:
        return ""
    try:
        return _ouvrir(entree)
    except Exception:
        return ""                                      # autre compte Windows, fichier abîmé : absent, pas planté


def lire_plusieurs(prefixe: str = "") -> dict:
    """{nom: secret} des entrées lisibles dont le nom commence par `prefixe`."""
    with _verrou:
        brut = _brut()
    sortie = {}
    for nom, entree in brut.items():
        if nom.startswith(prefixe):
            try:
                sortie[nom] = _ouvrir(entree)
            except Exception:
                continue
    return sortie


def noms(prefixe: str = "") -> list:
    """Les noms des entrées du coffre, lisibles ici ou non."""
    with _verrou:
        return sorted(n for n in _brut() if n.startswith(prefixe))


def illisibles(prefixe: str = "") -> list:
    """Les noms gardés dans le fichier mais illisibles ici : ils viennent d'un autre PC ou d'un autre compte."""
    lisibles = lire_plusieurs(prefixe)
    return [n for n in noms(prefixe) if n not in lisibles]


def ecrire_plusieurs(valeurs: dict):
    """Écrit plusieurs secrets en une seule fois ; une valeur vide efface. Les autres entrées ne bougent pas."""
    valeurs = {_nom_valide(n): str(v or "") for n, v in valeurs.items()}
    if not valeurs:
        return
    with _verrou:
        brut = _brut(pour_ecrire=True)
        for nom, valeur in valeurs.items():
            if valeur:
                brut[nom] = _fermer(valeur)
            else:
                brut.pop(nom, None)
        _ecrire_prive(_chemin(), brut)


def ranger(valeurs: dict) -> list:
    """Écrit ces secrets (vide = effacé) puis les RELIT. Renvoie les noms que le coffre n'a pas gardés : l'appelant
    les laisse alors où ils étaient. Le journal le dit une fois, sans la clé."""
    raison = ""
    try:
        ecrire_plusieurs(valeurs)
        with _verrou:
            brut = _brut()
        rates = []
        for nom, valeur in valeurs.items():
            try:
                relu = _ouvrir(brut[nom]) if nom in brut else ""
            except Exception:
                relu = None
            if relu != str(valeur or ""):
                rates.append(nom)
        raison = "valeur mal relue" if rates else ""
    except Exception as e:
        rates, raison = list(valeurs), f"{type(e).__name__} : {e}"
    if raison:
        _prevenir(f"Coffre indisponible ({raison[:160]}) : {len(rates)} clé(s) laissée(s) où elles étaient.")
    return rates


def ecrire(nom: str, valeur: str):
    ecrire_plusieurs({nom: str(valeur or "").strip()})


def effacer(nom: str):
    ecrire(nom, "")


def present(nom: str) -> bool:
    return bool(lire(nom))


def rechiffrer() -> int:
    """Windows : chiffre les entrées restées en clair (coffre copié depuis Linux, chiffrement refusé un jour).
    Renvoie le nombre d'entrées chiffrées."""
    if not chiffre():
        return 0
    with _verrou:
        brut, n = _brut(pour_ecrire=True), 0
        for nom, entree in brut.items():
            if isinstance(entree.get("clair"), str):
                ferme = _fermer(entree["clair"])
                if "dpapi" in ferme:
                    brut[nom], n = ferme, n + 1
        if n:
            _ecrire_prive(_chemin(), brut)
    return n


def reprendre(contenu: bytes) -> int:
    """Ajoute les secrets d'un autre coffre.json (sauvegarde restaurée) : ceux qu'on sait lire remplacent les actuels,
    les autres sont ignorés. Une clé d'aujourd'hui absente de la sauvegarde reste. Renvoie le nombre repris."""
    try:
        ancien = json.loads(contenu.decode("utf-8"))
    except ValueError:
        return 0
    repris = {}
    for nom, entree in (ancien.items() if isinstance(ancien, dict) else ()):
        try:
            repris[_nom_valide(nom)] = _ouvrir(entree)
        except Exception:
            continue
    repris = {n: v for n, v in repris.items() if v}
    ecrire_plusieurs(repris)
    return len(repris)


# ------------------------------------------------------------------ fichiers entiers (empreintes)
def ecrire_json(chemin: str, donnees):
    """Enregistre `donnees` dans un fichier que ton seul compte Windows sait lire (droits 600 ailleurs). Le contenu
    chiffré est relu avant de remplacer l'ancien fichier."""
    contenu = donnees
    if chiffre():
        texte = json.dumps(donnees)
        ferme = _fermer(texte)
        if _ouvrir(ferme) != texte:
            raise OSError("contenu chiffré mal relu : l'ancien fichier est gardé")
        contenu = {"coffre": 1, **ferme}
    with _verrou:
        _ecrire_prive(chemin, contenu)


def lire_json(chemin: str):
    """Le contenu d'un fichier de `ecrire_json`, ou d'un ancien fichier en clair. Lève OSError ou ValueError s'il
    est absent, abîmé ou protégé par un autre compte."""
    with _verrou:                                      # pas pendant qu'un autre fil remplace le fichier
        with open(chemin, encoding="utf-8") as f:
            d = json.load(f)
    return json.loads(_ouvrir(d)) if protege(d) else d


def protege(d) -> bool:
    """Vrai si ce contenu a été écrit par `ecrire_json` sous Windows."""
    return isinstance(d, dict) and d.get("coffre") == 1 and ("dpapi" in d or "clair" in d)


def proteger(chemin: str) -> bool:
    """Un fichier écrit en clair (avant la 10.1) passe au format protégé. Vrai s'il vient de changer."""
    with _verrou:
        try:
            with open(chemin, encoding="utf-8") as f:
                d = json.load(f)
            if protege(d) and "dpapi" in d:
                return False
            if not chiffre() and (os.name == "nt" or not os.stat(chemin).st_mode & 0o077):
                return False
            ecrire_json(chemin, json.loads(_ouvrir(d)) if protege(d) else d)
            return True
        except (OSError, ValueError):
            return False


def masquer(secret: str) -> str:
    s = str(secret or "")
    if len(s) < 12:
        return "•" * len(s)
    prefixe = s.split("_", 1)[0] + "_" if "_" in s[:12] else s[:3]
    return f"{prefixe}…{s[-4:]}"
