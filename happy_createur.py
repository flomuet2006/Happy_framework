"""
H.A.P.P.Y. -- CLÉ CRÉATEUR (vérification seulement)
=====================================================
Certaines fonctions puissantes (l'analyse du réseau) sont réservées au créateur de HAPPY. Une seule version
de HAPPY est publiée ; ce qui fait la différence, c'est un petit fichier signé posé sur le PC du créateur :

    ~/.happy/createur.cle   =   { "machine", "compte", "profil", "emis" }   +   signature Ed25519

    * la signature est faite avec la clé PRIVÉE du créateur, qui ne quitte jamais son PC (outil cle_createur.py,
      jamais inclus dans l'installeur) ;
    * HAPPY ne contient que la clé PUBLIQUE (createur.pub) : elle sert à vérifier, pas à signer. Rien de secret
      n'est donc publié ;
    * le fichier est lié à UN PC (identifiant Windows de la machine) et à UN compte Windows : copié sur un autre PC,
      il ne vaut rien ;
    * « profil » dit quel profil HAPPY est le créateur : c'est SON visage (happy_visage) qui ouvre ces fonctions.

    * HAPPY cherche createur.cle et createur.pub à PLUSIEURS endroits (~/.happy, ~/.jarvis, %APPDATA%\\HAPPY,
      ~/.happy_createur, dossier du programme) ; la clé publique peut aussi être écrite dans ce fichier même ;
    * la signature se vérifie avec ou sans le module cryptography (petit vérificateur Ed25519 en pur Python).

Honnêtement : HAPPY est en Python, le code est lisible. Quelqu'un qui sait programmer peut retirer ce verrou dans
SA copie. La clé empêche l'usage par erreur, par un proche ou par un utilisateur ordinaire ; elle ne rend pas le
code inviolable.
"""
import base64
import hashlib
import json
import os
import re
import sys

FICHIER_CLE = "createur.cle"
FICHIER_PUBLIQUE = "createur.pub"

# Clé PUBLIQUE du créateur, écrite ici par cle_createur.py (init / signer). Rien de secret : elle sert seulement à
# vérifier. Grâce à elle, HAPPY n'a plus besoin du fichier createur.pub à côté du programme.
CLE_PUBLIQUE_INTEGREE = "5hJHQ7js50FSx/ZOiPClLTiVIomIAzOx/8HiX/ifw+E="


# ------------------------------------------------------------------ où chercher (plusieurs endroits, aucun n'est obligatoire)
def _maison() -> str:
    if os.environ.get("JARVIS_TEST") and os.environ.get("HOME"):      # les tests isolent leur maison
        return os.environ["HOME"]
    return os.path.expanduser("~")


def _dossier_programme() -> str:
    return getattr(sys, "_MEIPASS", None) or os.path.dirname(os.path.abspath(__file__))


def dossier_createur() -> str:
    """Dossier privé du créateur (%USERPROFILE%\\.happy_createur) : clé privée + copies de secours."""
    return os.path.join(_maison(), ".happy_createur")


def dossiers_donnees() -> list:
    """Tous les dossiers où HAPPY a pu ranger ses données sur ce PC (le vrai d'abord)."""
    m = _maison()
    l = [os.path.join(m, ".happy"), os.path.join(m, ".jarvis")]
    if not os.environ.get("JARVIS_TEST"):
        for v in ("APPDATA", "LOCALAPPDATA"):
            if os.environ.get(v):
                l.append(os.path.join(os.environ[v], "HAPPY"))
    return l


def _uniques(chemins) -> list:
    vus, l = set(), []
    for c in chemins:
        k = os.path.normcase(os.path.abspath(c))
        if c and k not in vus:
            vus.add(k)
            l.append(c)
    return l


def emplacements_publique() -> list:
    l = [_dossier_programme(), os.path.dirname(os.path.abspath(__file__))]
    if getattr(sys, "frozen", False):
        l.append(os.path.dirname(os.path.abspath(sys.executable)))
    return _uniques([os.path.join(d, FICHIER_PUBLIQUE) for d in [*l, dossier_createur(), *dossiers_donnees()]])


def emplacements_cle(dossier: str = None) -> list:
    return _uniques([os.path.join(d, FICHIER_CLE) for d in [*([dossier] if dossier else []), *dossiers_donnees(), dossier_createur()]])


def _decoder_publique(texte: str) -> bytes:
    try:
        brut = base64.b64decode((texte or "").strip())
    except ValueError:
        return b""
    return brut if len(brut) == 32 else b""


def _lire_publique(chemin: str) -> bytes:
    try:
        with open(chemin, encoding="ascii") as f:
            return _decoder_publique(f.read())
    except (OSError, ValueError):
        return b""


def cle_publique() -> bytes:
    """Les 32 octets de la clé publique du créateur, ou b"" si on n'en trouve nulle part."""
    integree = _decoder_publique(CLE_PUBLIQUE_INTEGREE)
    if integree:
        return integree
    for chemin in emplacements_publique():
        brut = _lire_publique(chemin)
        if brut:
            return brut
    return b""


def cle_programme(dossier: str = None) -> bytes:
    """La clé publique livrée AVEC le programme (code ou createur.pub à côté), jamais celle d'un dossier de données : un
    autre logiciel pourrait y poser la sienne. C'est elle qui vérifie les mises à jour. b"" si cette copie n'en a pas."""
    if dossier is None:
        dossiers = [_dossier_programme()] + ([os.path.dirname(os.path.abspath(sys.executable))] if getattr(sys, "frozen", False) else [])
        integree = _decoder_publique(CLE_PUBLIQUE_INTEGREE)
    else:
        dossiers, integree = [dossier], b""
        try:
            with open(os.path.join(dossier, "happy_createur.py"), encoding="utf-8") as f:
                m = re.search(r'^CLE_PUBLIQUE_INTEGREE = "(.*)"\r?$', f.read(), re.M)
            integree = _decoder_publique(m.group(1)) if m else b""
        except OSError:
            pass
    return integree or next((b for b in (_lire_publique(os.path.join(d, FICHIER_PUBLIQUE)) for d in dossiers) if b), b"")


# ------------------------------------------------------------------ mises à jour signées
def octets_maj(version: str, fichier: str, sha256: str) -> bytes:
    """Ce que le créateur signe à chaque publication : CE fichier, pour CETTE version (une ancienne signature ne resservira pas)."""
    return f"HAPPY-MISE-A-JOUR-1\n{version}\n{fichier}\n{sha256.lower()}\n".encode("utf-8")


def verifier_maj(contenu, version: str, fichier: str, publique: bytes) -> str:
    """L'empreinte SHA-256 garantie par la signature, ou « » si elle n'est pas du créateur ou pas pour cette version."""
    try:
        sha = str(contenu["sha256"]).lower()
        if str(contenu["version"]) != version or str(contenu["fichier"]) != fichier or not re.fullmatch(r"[0-9a-f]{64}", sha):
            return ""
        ok = verifier_signature(publique, base64.b64decode(contenu["signature"], validate=True), octets_maj(version, fichier, sha))
    except (KeyError, TypeError, ValueError):
        return ""
    return sha if ok else ""


# ------------------------------------------------------------------ identité de ce PC
def machine() -> str:
    """Identifiant de ce PC : MachineGuid de Windows (ailleurs : /etc/machine-id)."""
    if os.name == "nt":
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Cryptography", 0,
                                winreg.KEY_READ | getattr(winreg, "KEY_WOW64_64KEY", 0)) as k:
                return str(winreg.QueryValueEx(k, "MachineGuid")[0]).lower()
        except OSError:
            return ""
    for chemin in ("/etc/machine-id", "/var/lib/dbus/machine-id"):
        try:
            with open(chemin, encoding="ascii") as f:
                return f.read().strip().lower()
        except OSError:
            pass
    return ""


def compte() -> str:
    try:
        return os.getlogin()
    except OSError:
        return os.environ.get("USERNAME") or os.environ.get("USER") or ""


def _meme_compte(a: str, b: str) -> bool:
    return (a or "").strip().lower() == (b or "").strip().lower()      # Windows ne distingue pas Flo et flo


def charge_utile(profil: str, emis: int) -> dict:
    return {"version": 1, "machine": machine(), "compte": compte(), "profil": profil, "emis": int(emis)}


def octets_signes(c: dict) -> bytes:
    """Forme canonique de ce qui est signé (mêmes octets à la signature et à la vérification)."""
    return json.dumps({k: c[k] for k in ("version", "machine", "compte", "profil", "emis")},
                      sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


# ------------------------------------------------------------------ Ed25519 sans dépendance (RFC 8032)
# Le module cryptography est utilisé s'il est là ; sinon ce petit vérificateur en pur Python prend le relais :
# l'accréditation ne dépend plus du Python (.venv ou non) qui fait tourner HAPPY.
_P = 2 ** 255 - 19
_Q = 2 ** 252 + 27742317777372353535851937790883648493
_D = -121665 * pow(121666, _P - 2, _P) % _P
_I = pow(2, (_P - 1) // 4, _P)


def _plus(a, b):
    x1, y1, z1, t1 = a
    x2, y2, z2, t2 = b
    A, B = (y1 - x1) * (y2 - x2) % _P, (y1 + x1) * (y2 + x2) % _P
    C, D = t1 * 2 * _D * t2 % _P, z1 * 2 * z2 % _P
    E, F, G, H = B - A, D - C, D + C, B + A
    return E * F % _P, G * H % _P, F * G % _P, E * H % _P


def _fois(s, a):
    r = (0, 1, 1, 0)
    while s:
        if s & 1:
            r = _plus(r, a)
        a, s = _plus(a, a), s >> 1
    return r


def _x(y, signe):
    if y >= _P:
        return None
    x2 = (y * y - 1) * pow(_D * y * y + 1, _P - 2, _P)
    if x2 == 0:
        return None if signe else 0
    x = pow(x2, (_P + 3) // 8, _P)
    if (x * x - x2) % _P:
        x = x * _I % _P
    if (x * x - x2) % _P:
        return None
    return _P - x if (x & 1) != signe else x


def _point(o: bytes):
    y = int.from_bytes(o, "little")
    signe, y = y >> 255, y & ((1 << 255) - 1)
    x = _x(y, signe)
    return None if x is None else (x, y, 1, x * y % _P)


_GY = 4 * pow(5, _P - 2, _P) % _P
_G = (_x(_GY, 0), _GY, 1, _x(_GY, 0) * _GY % _P)


def _verifier_pur(publique: bytes, signature: bytes, message: bytes) -> bool:
    if len(publique) != 32 or len(signature) != 64:
        return False
    a, r = _point(publique), _point(signature[:32])
    s = int.from_bytes(signature[32:], "little")
    if a is None or r is None or s >= _Q:
        return False
    h = int.from_bytes(hashlib.sha512(signature[:32] + publique + message).digest(), "little") % _Q
    g, d = _fois(s, _G), _plus(r, _fois(h, a))
    return (g[0] * d[2] - d[0] * g[2]) % _P == 0 and (g[1] * d[2] - d[1] * g[2]) % _P == 0


def verifier_signature(publique: bytes, signature: bytes, message: bytes) -> bool:
    try:
        from cryptography.exceptions import InvalidSignature
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
    except ImportError:
        return _verifier_pur(publique, signature, message)
    try:
        Ed25519PublicKey.from_public_bytes(publique).verify(signature, message)
        return True
    except (InvalidSignature, ValueError):
        return False


# ------------------------------------------------------------------ vérification
def verifier_cle(contenu: dict, publique: bytes = None) -> tuple:
    """(profil, "") si la clé est valable sur CE PC et CE compte ; ("", raison) sinon."""
    publique = cle_publique() if publique is None else publique
    if not publique:
        return "", ("Clé publique du créateur introuvable (ni dans HAPPY, ni dans ~/.happy_createur). "
                    "Double-clique cle_createur.bat dans le dossier de HAPPY.")
    try:
        c = contenu["cle"]
        ok = verifier_signature(publique, base64.b64decode(contenu["signature"]), octets_signes(c))
    except (KeyError, TypeError, ValueError):
        ok = False
    if not ok:
        return "", ("Clé créateur invalide : elle a été signée avec une autre clé privée que celle de cette version "
                    "de HAPPY. Double-clique cle_createur.bat pour la refaire.")
    if not c.get("machine") or c["machine"] != machine():
        return "", "Cette clé créateur a été faite pour un autre PC."
    if not _meme_compte(c.get("compte"), compte()):
        return "", f"Cette clé créateur a été faite pour le compte Windows « {c.get('compte')} », pas « {compte()} »."
    return str(c.get("profil") or "principal"), ""


def lire(dossier: str = None) -> tuple:
    """(profil, raison) : cherche createur.cle dans le dossier de données de HAPPY, puis dans tous les autres
    endroits possibles. La première clé valable gagne ; sinon on rend la raison de la première clé trouvée."""
    premiere = ""
    for chemin in emplacements_cle(dossier):
        try:
            with open(chemin, encoding="utf-8-sig") as f:
                contenu = json.load(f)
        except OSError:
            continue
        except ValueError:
            premiere = premiere or f"Clé créateur illisible ({chemin})."
            continue
        profil, raison = verifier_cle(contenu if isinstance(contenu, dict) else {})
        if profil:
            return profil, ""
        premiere = premiere or raison
    return "", premiere or "Pas de clé créateur sur ce PC : cette fonction est réservée au créateur de HAPPY."


def existe(dossier: str = None) -> bool:
    return any(os.path.exists(c) for c in emplacements_cle(dossier))


def diagnostic(dossier: str = None) -> list:
    """Lignes lisibles : où HAPPY cherche, ce qu'il trouve, et pourquoi il accepte ou refuse."""
    l = [f"Compte Windows : {compte()} | PC : {machine()[:8]}…",
         "Clé publique intégrée au code : " + ("oui" if _decoder_publique(CLE_PUBLIQUE_INTEGREE) else "non")]
    for c in emplacements_publique():
        l.append(f"  createur.pub {'TROUVÉ ' if _lire_publique(c) else 'absent '} {c}")
    for c in emplacements_cle(dossier):
        if not os.path.exists(c):
            l.append(f"  createur.cle absent  {c}")
            continue
        try:
            with open(c, encoding="utf-8-sig") as f:
                profil, raison = verifier_cle(json.load(f))
        except (OSError, ValueError) as e:
            profil, raison = "", f"illisible ({e})"
        l.append(f"  createur.cle TROUVÉ  {c} -> " + (f"VALABLE (profil {profil})" if profil else raison))
    profil, raison = lire(dossier)
    l.append(f"Résultat : accès créateur OK, profil « {profil} »." if profil else "Résultat : " + raison)
    return l
