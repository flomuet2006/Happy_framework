"""
H.A.P.P.Y. -- LA PS5 : LA CONNECTER, VOIR LE JEU, L'ALLUMER, LA METTRE EN VEILLE
=================================================================================
Sans télé connectée et sans Home Assistant. Deux connexions, une seule fois :

    1. le compte PlayStation. L'utilisateur se connecte lui-même chez Sony, dans son navigateur : HAPPY ne voit jamais son mot de
       passe. Il copie ensuite la page que Sony affiche, et HAPPY l'échange contre un accès de deux mois, rangé au coffre et envoyé
       à Sony seulement. Il sert à lire le jeu en cours, le temps de jeu, et le numéro du compte ;
    2. la console. Elle affiche un code à huit chiffres (Lecture à distance › Associer le périphérique) ; en échange, elle donne à
       HAPPY une clé, rangée au coffre elle aussi. Elle sert à allumer la console et à la mettre en veille, sur le réseau de la maison.

Sony ne propose rien d'officiel pour cela : ce module parle comme les applis « PlayStation App » et « Remote Play ». Une mise à jour de
Sony peut l'arrêter ; la page le dit alors, et le reste de HAPPY continue.
HAPPY n'achète rien, n'écrit à personne et ne change rien sur le compte : il lit, c'est tout.

Sources (voir LICENCES_TIERCES.md) : pyremoteplay (GPLv3) pour la console, PSNAWP (MIT) pour le compte.
"""
import base64
import hashlib
import hmac
import json
import os
import re
import socket
import struct
import threading
import time
import urllib.parse
import uuid

import requests

import happy_tele

PORT = 9295                                              # association et lecture à distance
DELAI = 4
VERSION, AGENT = "1.0", "remoteplay Windows"
TYPE_CLIENT = "dabfa2ec873de5839bee8d3f4c0239c4282c07c25c6077a2931afcf0adc0d34f"

# Les constantes de la lecture à distance, réduites aux octets qui servent (reprises de pyremoteplay, GPLv3).
_ASSO_0, _ASSO_1 = bytes.fromhex("d860e146bdb0bd94b460070bb14fe723"), bytes.fromhex("a83761b527fc076e62433aa701958a85")
_SEL = bytes.fromhex("464687b349ca8ce859c5270f5d7a69d6")
_SESSION_0 = base64.b64decode(
    "f66DIEc5tlsjm1ylN8TfWSqz/bIyhjznGpYUnbHZkHKIrOQUdyMEnjDsPyfnwrF2oe5d6sC5aO6iYbm0aRIJkP8juxiTVv9I2NNxocNhMINUBWuNQlYEAdgL"
    "54MKZrKUUhcoXOUQx3cDulGJc2ooaLFneHlMbrGXs7d/VKcCVTXnVmvDPO6JMdXxI1zsRTxVMxcgoHYXIz92rLTMB1piIliWFcn4GXugB7MByPzgtvQwtmiH"
    "UAaYVFErLlcVAR+Fuvo57M/oEogwg6Yq0gjVrvsvE4POCiTLQnqmJm1S1purykhTnjEFXVB45Q0th3yDP7wZrpAbzgIdddPRb9HC8EjwszcFTb5pJ9oEwjOj"
    "RbFxceDzzIumGIhtHi88a2mJ5sX5AMoynyCH1+oVGLvgJEUM58IavMz/bT8VV5QcoiVhorHvMaipAhqiifjs7pf2nZXzx13LEggsSeHVk2dSo57lRGLu676k"
    "mpU9s2k/2prz4gtyVROLlxJY9EpSNsZCbHjJi0S8hYCTumzj0jmVxlgUxaLZ7y2dl/fsVfcuTA/ouDSGRfz0YZNKfyw/69HOw9IcwQ5KRPd0zgBpQ5m9t30r"
    "mc4iOy3Jb004h0UgxWcRE+bnhmiSkwpxpVuVAa4JF9XXL55WhtGYnCSigoSt7gf6z+ob523B84oLIU5mR6Q=")
_SESSION_1 = base64.b64decode(
    "4TQXHfUX2uEb5gxzNdRrQvS2k3KuRkBdJjCY+Me+tyzPeXCQxXrzsT1ZCFnhQa5lHTe1p4sZilBQLamJTm59vymJthEy2w11WOKaGhsIZiowm5e+nwweTv86"
    "4gYVuledSULbUku72WOPbZ071+NJvNx2rFnm41aBHSn5ZUjDcFDUiL86fgAisoqA/vl1GtHMGQdgYtxLmWSV6vbM/Jflf+v82vNCOkOw0iT+BNExR3dVvAp1"
    "kIKiGC8SJjGS60c4bkXgmYOAdALjBOZ6ZMkIivCZNCaipcgV6ZFv18HH5sVdLGtVu1tE0fg2m4EZOkcY167yuLHBt9bon2poMX2+85/y4jdBCYZSP6ykmE5C"
    "bIFkMWv9+AF1FKy1GC/v1UJNLTksESQiD6xlv9ba74IA+2Isjdi2d24aKqU02q11ZIhssBjOyO2CXU0YQ4lXBv3CXIIjK0N/Vez4+yPtSZIdzztqrUIHGnZe"
    "2lojRB0tyexh8ptPtBIzTWqG4vDZTUV6CYqV7dmGKvLG/XIvPRiff6tQSIVxDWhVkZaih1Ha+EywRb2fmI1aUEdlaG/DCHhMkMJWqWID0b13VHBqls694FfL"
    "9E0sj7gsrk4xTe65UDF1MP+x/O8uBQgoPUSKSgPjVGkT1ZtoEltKz6K5UJ/AzBvNENeSKWUeAo0ITmjTcPc=")


class Erreur(RuntimeError):
    """Un échec expliqué : son texte peut être montré tel quel."""


class Refusee(Erreur):
    """La console répond, mais ne veut pas : session fermée, ou HAPPY oublié."""


# ------------------------------------------------------------------ le chiffrement de la console
def _aes(cle: bytes, bloc: bytes) -> bytes:
    from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
    c = Cipher(algorithms.AES(cle), modes.ECB()).encryptor()
    return c.update(bloc) + c.finalize()


class Chiffre:
    """AES-CFB-128 ; le vecteur de départ change à chaque message, dans chaque sens. Écrit sur AES seul : la dernière version de
    « cryptography » a déplacé CFB."""

    def __init__(self, cle: bytes, nonce: bytes):
        self._cle, self._nonce, self.envoyes, self.recus = cle, nonce, 0, 0

    def _passer(self, texte: bytes, numero: int, chiffrer: bool) -> bytes:
        avant, sortie = hmac.new(_SEL, self._nonce + struct.pack("!Q", numero), hashlib.sha256).digest()[:16], b""
        for i in range(0, len(texte), 16):
            bloc = texte[i:i + 16]
            fait = bytes(a ^ b for a, b in zip(bloc, _aes(self._cle, avant)))
            sortie, avant = sortie + fait, (fait if chiffrer else bloc)
        return sortie

    def chiffrer(self, texte: bytes) -> bytes:
        self.envoyes += 1
        return self._passer(texte, self.envoyes - 1, True)

    def dechiffrer(self, texte: bytes) -> bytes:
        self.recus += 1
        return self._passer(texte, self.recus - 1, False)


def _cles_association(code: int, nonce: bytes) -> tuple:
    a = bytearray(_ASSO_0)
    for i, o in enumerate(struct.pack("!I", code)):
        a[12 + i] ^= o
    return bytes(a), bytes(((nonce[i] ^ _ASSO_1[i]) - 45 + i) % 256 for i in range(16))


def _cles_session(nonce: bytes, secret: bytes) -> tuple:
    a, b = _SESSION_0[(nonce[0] >> 3) * 16:], _SESSION_1[(nonce[7] >> 3) * 16:]
    return (bytes((((secret[i] + 24 + i) ^ nonce[i]) ^ b[i]) % 256 for i in range(16)),
            bytes(((nonce[i] - 45 - i) ^ a[i]) % 256 for i in range(16)))


# ------------------------------------------------------------------ la console, sur le réseau de la maison
MOTIFS = {0x80108B09: "La console refuse ce code. Affiche un nouveau code sur la PS5 et réessaie.",
          0x80108B02: "Ce compte PlayStation n'est pas celui qui est ouvert sur la PS5. Ouvre ta session sur la console, puis réessaie.",
          0x80108B10: "Quelqu'un utilise déjà la lecture à distance de ta PS5.",
          0x80108B12: "La lecture à distance n'est pas activée pour ton compte sur la PS5. Va dans Paramètres › Système › Lecture à distance, active-la, avec l'interrupteur à côté de ton nom s'il y en a un, puis réessaie."}
MUETTE = "Ta PS5 ne répond pas. Vérifie qu'elle est allumée et sur la même box que ce PC."
SANS_CODE = "Ta PS5 n'affiche pas de code. Va dans Paramètres › Système › Lecture à distance › Associer le périphérique, et laisse le code à l'écran."


def _chez_moi(ip: str):
    if not happy_tele.prive(ip):
        raise Erreur("Cette adresse n'est pas sur ton réseau.")


def _lire_tete(s) -> tuple:
    """(statut, en-têtes en minuscules, ce qui suit)."""
    recu = b""
    while b"\r\n\r\n" not in recu and len(recu) < 65536:
        bout = s.recv(4096)
        if not bout:
            break
        recu += bout
    tete, _, suite = recu.partition(b"\r\n\r\n")
    lignes = tete.decode("latin-1").split("\r\n")
    m = re.match(r"HTTP/1\.\d (\d{3})", lignes[0])
    return int(m.group(1)) if m else 0, {k.strip().lower(): v.strip() for k, _, v in (l.partition(":") for l in lignes[1:])}, suite


def _motif(tetes: dict, sinon: str) -> str:
    try:
        return MOTIFS.get(int(tetes.get("rp-application-reason", ""), 16), sinon)
    except ValueError:
        return sinon


def _affiche_un_code(ip: str) -> bool:
    with happy_tele._udp(False, not ip.startswith("127.")) as s:
        s.settimeout(1.0)
        for _ in range(3):
            try:
                s.sendto(b"SRC3", (ip, PORT))
                if s.recv(64).startswith(b"RES3"):
                    return True
            except OSError:
                continue
    return False


def associer(ip: str, code: str, compte: str) -> dict:
    """Le code affiché par la console contre une clé : {"cle", "secret"}. `compte` : le numéro du compte PlayStation."""
    _chez_moi(ip)
    code = re.sub(r"\D", "", str(code))
    if len(code) != 8:
        raise Erreur("Le code de la PS5 a huit chiffres.")
    if not _affiche_un_code(ip):
        raise Erreur(SANS_CODE if happy_tele.etat_ps5(ip) else MUETTE)
    nonce = os.urandom(16)
    a, b = _cles_association(int(code), nonce)
    chiffre = Chiffre(a, nonce)
    numero = base64.b64encode(int(compte).to_bytes(8, "little")).decode()
    corps = (b"A" * 199 + b[8:] + b"A" * 194 + b[:8] + b"A" * 71
             + chiffre.chiffrer(f"Client-Type: {TYPE_CLIENT}\r\nNp-AccountId: {numero}\r\n".encode()))
    tete = (f"POST /sie/ps5/rp/sess/rgst HTTP/1.1\r\n HTTP/1.1\r\nHOST: 10.0.2.15\r\nUser-Agent: {AGENT}\r\nConnection: close\r\n"
            f"Content-Length: {len(corps)}\r\nRP-Version: {VERSION}\r\n\r\n")      # mal formé exprès : c'est ce que la console attend
    try:
        with socket.create_connection((ip, PORT), DELAI) as s:
            s.settimeout(DELAI * 2)
            s.sendall(tete.encode() + corps)
            statut, tetes, suite = _lire_tete(s)
            while len(suite) < int(tetes.get("content-length") or 0):
                bout = s.recv(4096)
                if not bout:
                    break
                suite += bout
    except (OSError, ValueError):
        raise Erreur(MUETTE) from None
    if statut != 200:
        raise Erreur(_motif(tetes, "La PS5 a refusé. Affiche un nouveau code et réessaie."))
    try:
        champs = dict(l.split(": ", 1) for l in chiffre.dechiffrer(suite).decode().split("\r\n") if ": " in l)
        cle, secret = champs["PS5-RegistKey"], champs["RP-Key"]
        _numero_reveil(cle)
        if len(bytes.fromhex(secret)) != 16:
            raise ValueError
    except (ValueError, KeyError, UnicodeDecodeError):
        raise Erreur("La PS5 a répondu quelque chose que je ne comprends pas. Réessaie avec un nouveau code.") from None
    return {"cle": cle, "secret": secret}


def _numero_reveil(cle: str) -> str:
    return str(int(bytes.fromhex(cle).rstrip(b"\0").decode(), 16))


def reveiller(ip: str, cle: str):
    """Le signal d'allumage de l'appli officielle. La console ne répond pas : c'est son état qui dit si elle s'allume."""
    _chez_moi(ip)
    paquet = (f"WAKEUP * HTTP/1.1\nuser-credential:{_numero_reveil(cle)}\nclient-type:vr\nauth-type:R\nmodel:w\napp-type:r\n"
              "device-discovery-protocol-version:00030010\n").encode()
    with happy_tele._udp(True, not ip.startswith("127.")) as s:
        for _ in range(3):
            try:
                s.sendto(paquet, (ip, happy_tele.PORT_PS5))
            except OSError:
                pass
            time.sleep(0.1)


def _demande(s, ip: str, page: str, champs: dict):
    s.sendall((f"GET /sie/ps5/rp/sess/{page} HTTP/1.1\r\nHost: {ip}:{PORT}\r\nUser-Agent: {AGENT}\r\n"
               + "".join(f"{k}: {v}\r\n" for k, v in champs.items()) + "\r\n").encode())
    return _lire_tete(s)


REFUSEE = ("Ta PS5 a refusé (code {0}). Vérifie que ta session est ouverte sur la console et connectée au PlayStation Network, puis réessaie. "
           "Si elle refuse encore, associe-la de nouveau.")
OCCUPEE, AUTRE_VERSION, PAS_ACTIVEE, INCONNU = 0x80108B10, 0x80108B11, 0x80108B12, 0x80108BFF
IDENTIFIANT, BATTEMENT, VEILLE = 0x33, 0xFE, 0x50
ESSAIS, PAS_ESSAI_S, CTRL_S = 3, 1.5, 20                 # la console met parfois longtemps à ouvrir la commande


def _code(statut: int, tetes: dict) -> str:
    """Ce que la console a répondu, sans rien de secret : de quoi comprendre un refus."""
    motif = re.sub(r"[^0-9a-fA-F]", "", tetes.get("rp-application-reason", ""))[:8]
    return f"{statut}" + (f"-{motif.lower()}" if motif else "")


def _ouvrir(ip: str, cle: str) -> tuple:
    """Première demande : le nombre au hasard de la console, et la version qu'elle parle."""
    version = VERSION
    for essai in range(ESSAIS):
        with socket.create_connection((ip, PORT), DELAI) as s:
            s.settimeout(DELAI)
            statut, tetes, _ = _demande(s, ip, "init", {"Connection": "close", "Content-Length": "0", "RP-Registkey": cle, "Rp-Version": version})
        nonce = base64.b64decode(tetes.get("rp-nonce", ""))
        if statut == 200 and len(nonce) == 16:
            return nonce, version
        try:
            motif = int(tetes.get("rp-application-reason", ""), 16)
        except ValueError:
            motif = 0
        if motif in (OCCUPEE, PAS_ACTIVEE):
            raise Erreur(MOTIFS[motif])                  # insister ou associer de nouveau n'y changerait rien
        autre = tetes.get("rp-version", "")
        if motif in (AUTRE_VERSION, INCONNU) and re.fullmatch(r"\d{1,2}\.\d", autre) and autre != version:
            version = autre                              # une mise à jour de la console peut changer ce numéro : elle dit le sien
        elif essai < ESSAIS - 1:
            time.sleep(PAS_ESSAI_S)
    raise Refusee(REFUSEE.format(_code(statut, tetes)))


def veille(ip: str, cle: str, secret: str):
    """Ouvre la lecture à distance sans image ni son, juste assez pour demander la mise en veille."""
    _chez_moi(ip)
    cle = bytes.fromhex(cle).rstrip(b"\0").hex()          # sans zéros de remplissage dans la demande ; ils reviennent dans « RP-Auth »
    try:
        nonce, version = _ouvrir(ip, cle)
        chiffre = Chiffre(*_cles_session(nonce, bytes.fromhex(secret)))
        code = lambda b: base64.b64encode(chiffre.chiffrer(b)).decode()
        champs = {"Connection": "keep-alive", "Content-Length": "0", "RP-Auth": code(bytes.fromhex(cle).ljust(16, b"\0")), "RP-Version": version,      # l'ordre compte : chaque valeur a son numéro
                  "RP-Did": code(bytes.fromhex("00180000000700400080") + os.urandom(16) + bytes(6)), "RP-ControllerType": "3", "RP-ClientType": "11",
                  "RP-OSType": code(b"Win10.0.0\0"), "RP-ConPath": "1", "RP-StartBitrate": code(bytes(4)), "RP-StreamingType": code(struct.pack("<I", 1))}
        with socket.create_connection((ip, PORT), DELAI) as s:
            s.settimeout(CTRL_S)
            statut, tetes, recu = _demande(s, ip, "ctrl", champs)
            if statut != 200:
                raise Refusee(REFUSEE.format("ctrl " + _code(statut, tetes)))
            recu = _suivre(s, recu, 3.0, IDENTIFIANT)    # l'identifiant peut ne jamais venir (code de profil) : la veille est acceptée quand même
            s.sendall(struct.pack("!IHxx", 0, VEILLE))
            _suivre(s, recu, 4.0)                        # raccrocher trop tôt annulerait la demande
    except (OSError, ValueError):
        raise Erreur(MUETTE) from None


def _suivre(s, recu: bytes, delai: float, attendu: int = 0) -> bytes:
    """Répond aux battements de la console jusqu'au message attendu, à la fin du délai, ou quand elle raccroche."""
    fin = time.time() + delai
    s.settimeout(0.5)
    while True:
        while len(recu) >= 8:
            taille, genre = struct.unpack("!IH", recu[:6])
            if taille > 65536:
                raise ValueError("message démesuré")
            if len(recu) < 8 + taille:
                break
            recu = recu[8 + taille:]
            if genre == BATTEMENT:
                s.sendall(struct.pack("!IHxx", 0, 0x1FE))
            elif genre == attendu:
                return recu
        if time.time() >= fin:
            return recu
        try:
            bout = s.recv(4096)
        except socket.timeout:
            continue
        except OSError:
            bout = b""
        if not bout:
            return recu
        recu += bout


# ------------------------------------------------------------------ le compte PlayStation
SITE = "https://www.playstation.com/fr-fr/"
PAGE_COOKIE = "https://ca.account.sony.com/api/v1/ssocookie"
AUTORISER, JETON = "https://ca.account.sony.com/api/authz/v3/oauth/authorize", "https://ca.account.sony.com/api/authz/v3/oauth/token"
MOI = "https://dms.api.playstation.com/api/v1/devices/accounts/me"
PRESENCE = "https://m.np.playstation.com/api/userProfile/v2/internal/users/me/basicPresences"
JEUX = "https://m.np.playstation.com/api/gamelist/v2/users/me/titles"
# L'identité publique de l'appli « PlayStation App », la même dans tous les projets libres : ce n'est pas un secret de l'utilisateur.
APPLI = {"client_id": "09515159-7237-4370-9b40-3806e67c0891", "portee": "psn:mobile.v2.core psn:clientapp",
         "retour": "com.scee.psxandroid.scecompcall://redirect", "basic": "MDk1MTUxNTktNzIzNy00MzcwLTliNDAtMzgwNmU2N2MwODkxOnVjUGprYTV0bnRCMktxc1A="}
NAVIGATEUR = "Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Mobile Safari/537.36"
PAS_CONNECTE = "Sony dit que tu n'es pas connecté. Connecte-toi sur playstation.com, puis clique de nouveau sur « J'ai fini »."


class Perdu(Erreur):
    """L'accès au compte n'est plus valable : il faut se reconnecter."""


def extraire(texte) -> str:
    """Le jeton de la page de Sony que l'utilisateur vient de copier : {"npsso":"64 caractères"}, ou les 64 caractères seuls."""
    t = str(texte or "").strip()[:1000]
    m = re.search(r"npsso\W{1,10}([A-Za-z0-9]{64})\b", t)      # Firefox range la page en tableau : pas toujours de deux-points
    if m:
        return m.group(1)
    return t if re.fullmatch(r"[A-Za-z0-9]{64}", t) and not re.fullmatch(r"[0-9a-fA-F]{64}", t) else ""      # une empreinte n'est pas ce jeton


def _echanger(champs: dict) -> dict:
    r = requests.post(JETON, data={**champs, "scope": APPLI["portee"], "token_format": "jwt"}, timeout=15, allow_redirects=False,
                      headers={"Authorization": "Basic " + APPLI["basic"], "User-Agent": "com.sony.snei.np.android.sso.share.oauth.versa.USER_AGENT"})
    if r.status_code in (400, 401, 403):
        raise Perdu("Ton compte PlayStation est à reconnecter.")
    r.raise_for_status()
    d = r.json()
    return {"acces": str(d["access_token"]), "jusqua": time.time() + int(d.get("expires_in") or 3600) - 60, "suite": str(d["refresh_token"])}


class Compte:
    """Un compte ouvert. `garder(texte)` range ce qu'il faut au coffre à chaque fois que Sony renouvelle l'accès."""

    def __init__(self, garde: str = "", garder=lambda t: None):
        self._verrou, self.garder, self._acces, self._jusqua = threading.RLock(), garder, "", 0.0
        try:
            d = json.loads(garde or "{}")
        except ValueError:
            d = {}
        self._suite, self.numero = str(d.get("suite") or ""), str(d.get("numero") or "")

    def ouvrir(self, npsso: str):
        """Le jeton copié par l'utilisateur -> l'accès de l'appli. Le jeton lui-même n'est gardé nulle part."""
        cid = str(uuid.uuid4())
        r = requests.get(AUTORISER, allow_redirects=False, timeout=15, params={
            "access_type": "offline", "cid": cid, "client_id": APPLI["client_id"], "device_base_font_size": "10", "device_profile": "mobile",
            "elements_visibility": "no_aclink", "enable_scheme_error_code": "true", "no_captcha": "true", "PlatformPrivacyWs1": "minimal",
            "redirect_uri": APPLI["retour"], "response_type": "code", "scope": APPLI["portee"], "service_entity": "urn:service-entity:psn",
            "service_logo": "ps", "smcid": "psapp:signin", "support_scheme": "sneiprls", "turnOnTrustedBrowser": "true", "ui": "pr"},
            headers={"Cookie": f"npsso={npsso}", "User-Agent": NAVIGATEUR, "X-Requested-With": "com.scee.psxandroid",
                     "Sec-Fetch-Dest": "document", "Sec-Fetch-Mode": "navigate", "Sec-Fetch-Site": "same-site", "Sec-Fetch-User": "?1"})
        code = urllib.parse.parse_qs(urllib.parse.urlparse(r.headers.get("location", "")).query).get("code", [""])[0]
        if not code:
            raise Perdu(PAS_CONNECTE)
        self._prendre(_echanger({"cid": cid, "code": code, "grant_type": "authorization_code", "redirect_uri": APPLI["retour"]}))
        self.numero = str(int(self.lire(MOI)["accountId"]))
        self._ranger()

    def _prendre(self, d: dict):
        self._acces, self._jusqua, self._suite = d["acces"], d["jusqua"], d["suite"]
        if self.numero:
            self._ranger()

    def _ranger(self):
        self.garder(json.dumps({"suite": self._suite, "numero": self.numero}))

    def lire(self, url: str, **champs) -> dict:
        with self._verrou:
            for essai in (1, 2):
                if time.time() >= self._jusqua:
                    if not self._suite:
                        raise Perdu("Ton compte PlayStation est à reconnecter.")
                    self._prendre(_echanger({"refresh_token": self._suite, "grant_type": "refresh_token"}))
                r = requests.get(url, params=champs, timeout=10, allow_redirects=False,
                                 headers={"Authorization": "Bearer " + self._acces, "User-Agent": NAVIGATEUR, "Accept-Language": "fr-FR"})
                if r.status_code == 401 and essai == 1:
                    self._jusqua = 0.0
                    continue
                r.raise_for_status()
                return r.json()

    def en_cours(self) -> dict:
        """Le jeu lancé sur une console : {"nom", "image", "id"}, ou {}."""
        p = self.lire(PRESENCE, type="primary", platforms="PS4,PS5,MOBILE_APP,PSPC", withOwnGameTitleInfo="true").get("basicPresence") or {}
        for t in p.get("gameTitleInfoList") or []:
            if str(t.get("launchPlatform") or t.get("format") or "ps5").lower() in ("ps5", "ps4") and t.get("titleName"):
                return {"nom": _nom(t["titleName"]), "image": _image(t.get("conceptIconUrl") or t.get("npTitleIconUrl")), "id": str(t.get("npTitleId") or "")}
        return {}

    def jeux(self) -> list:
        """Les derniers jeux, du plus récent au plus ancien : {"nom", "image", "id", "minutes"}."""
        return [{"nom": _nom(t.get("localizedName") or t.get("name")), "image": _image(t.get("imageUrl")), "id": str(t.get("titleId") or ""), "minutes": _minutes(t.get("playDuration"))}
                for t in self.lire(JEUX, categories="ps4_game,ps5_native_game", limit=20, offset=0).get("titles") or [] if t.get("name")]


def _nom(t) -> str:
    return re.sub(r"[\x00-\x1f<>]", "", str(t))[:80].strip()


def _image(url) -> str:
    """Une image de Sony, et de Sony seulement."""
    u = urllib.parse.urlparse(str(url or ""))
    hote = u.hostname or ""
    return "https://" + hote + urllib.parse.quote(u.path, safe="/%:@") + ("?" + urllib.parse.quote(u.query, safe="=&%") if u.query else "") if hote.endswith((".playstation.com", ".playstation.net")) else ""


def _minutes(duree) -> int:
    m = re.fullmatch(r"P(?:(\d+)D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:[\d.]+S)?", str(duree or ""))
    j, h, mn = (int(x or 0) for x in m.groups()) if m else (0, 0, 0)
    return j * 1440 + h * 60 + mn
