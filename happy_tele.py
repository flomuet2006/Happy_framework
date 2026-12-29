"""
H.A.P.P.Y. -- LA TÉLÉ LG (webOS) ET LA PS5, SANS HOME ASSISTANT
=================================================================
La télé LG : le même canal que la télécommande de l'appli LG (WebSocket « SSAP », port 3001 puis 3000). La première fois, la
télé affiche une question et l'utilisateur choisit « Oui » ; elle donne alors une clé, rangée au coffre de ce PC.
Allumer : un « paquet magique » (Wake-on-LAN) ; il faut que la télé l'autorise dans ses réglages.

La PS5 : ici, seulement si elle est allumée ou en veille (question UDP 9302, celle de l'appli officielle). La connecter, l'allumer
et la mettre en veille : happy_ps5.

Tout reste sur le réseau de la maison : seules des adresses privées sont contactées.
Sources : aiowebostv (Home Assistant) pour la télé, chiaki-ng pour la PS5.
"""
import base64
import hashlib
import ipaddress
import json
import os
import re
import socket
import ssl
import struct
import threading
import time

PORTS = ((3001, True), (3000, False))
PORT_PS5 = 9302
PORTS_RETOUR = range(9303, 9320)                         # ceux de chiaki : certaines consoles ou pare-feu ne laissent passer que ceux-là
QUESTION_PS5 = b"SRCH * HTTP/1.1\ndevice-discovery-protocol-version:00030010\n"
SERVICE_LG = "urn:lge-com:service:webos-second-screen:1"
SSDP = ("239.255.255.250", 1900)
DELAI = 6
MAX_MESSAGE = 8 * 1024 * 1024
ATTENTE_ACCORD_S = 125                                   # la télé retire sa question au bout de deux minutes
DROITS = ["LAUNCH", "CLOSE", "CONTROL_AUDIO", "CONTROL_DISPLAY", "CONTROL_INPUT_MEDIA_PLAYBACK", "CONTROL_INPUT_TV", "CONTROL_POWER",
          "READ_APP_STATUS", "READ_CURRENT_CHANNEL", "READ_INPUT_DEVICE_LIST", "READ_NETWORK_STATE", "READ_RUNNING_APPS",
          "READ_POWER_STATE", "READ_INSTALLED_APPS", "WRITE_NOTIFICATION_TOAST"]


# L'inscription d'aiowebostv (Apache 2.0, projet Home Assistant) : les télés récentes refusent la version signée, les anciennes la demandent.
SIGNATURE = ("eyJhbGdvcml0aG0iOiJSU0EtU0hBMjU2Iiwia2V5SWQiOiJ0ZXN0LXNpZ25pbmctY2VydCIsInNpZ25hdHVyZVZlcnNpb24iOjF9.hrVRgjCwX"
             "VvE2OOSpDZ58hR+59aFNwYDyjQgKk3auukd7pcegmE2CzPCa0bJ0ZsRAcKkCTJrWo5iDzNhMBWRyaMOv5zWSrthlf7G128qvIlpMT0YNY+n/Fa"
             "OHE73uLrS/g7swl3/qH/BGFG2Hu4RlL48eb3lLKqTt2xKHdCs6Cd4RMfJPYnzgvI4BNrFUKsjkcu+WD4OO2A27Pq1n50cMchmcaXadJhGrOqH5"
             "YmHdOCj5NSHzJYrsW0HPlpuAx/ECMeIZYDh6RMqaFM2DXzdKX9NmmyqzJ3o/0lkk/N97gfVRLW5hA29yeAwaCViZNCP8iC9aO0q9fQojoa7NQn"
             "Atw==")
SIGNE = {"appId": "com.lge.test", "created": "20140509", "localizedAppNames": {"": "LG Remote App", "ko-KR": "리모컨 앱", "zxx-XX": "ЛГ Rэмotэ AПП"},
         "localizedVendorNames": {"": "LG Electronics"}, "permissions": [
             "TEST_SECURE", "CONTROL_INPUT_TEXT", "CONTROL_MOUSE_AND_KEYBOARD", "READ_INSTALLED_APPS", "READ_LGE_SDX",
             "READ_NOTIFICATIONS", "SEARCH", "WRITE_SETTINGS", "WRITE_NOTIFICATION_ALERT", "CONTROL_POWER",
             "READ_CURRENT_CHANNEL", "READ_RUNNING_APPS", "READ_UPDATE_INFO", "UPDATE_FROM_REMOTE_APP", "READ_LGE_TV_INPUT_EVENTS",
             "READ_TV_CURRENT_TIME"],
         "serial": "2f930e2d2cfe083771f68e4fe7bb07", "vendorId": "com.lge"}


def adresse_locale() -> str:
    """L'adresse de ce PC sur le réseau de la maison, sans rien envoyer. « » : aucune."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        try:
            s.connect(("192.0.2.1", 9))
            ip = s.getsockname()[0]
        except OSError:
            return ""
    return ip if prive(ip) and not ip.startswith("127.") else ""


def _udp(retour: bool = False, maison: bool = True):
    """Une prise UDP attachée à la carte de la maison : avec un VPN (Tailscale…), Windows envoie sinon les recherches dans le VPN.
    `retour` : écouter sur un des ports attendus par la console, au lieu d'un port au hasard."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    ip = adresse_locale() if maison else ""
    s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
    s.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 1)
    if ip:
        try:
            s.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_IF, socket.inet_aton(ip))
        except OSError:
            pass
    for port in [*(PORTS_RETOUR if retour else ()), 0]:
        try:
            s.bind((ip, port))
            break
        except OSError:                                  # port déjà pris : le suivant
            continue
    return s


class Refus(RuntimeError):
    """La télé a dit non (question refusée, clé oubliée)."""


def prive(ip: str) -> bool:
    try:
        a = ipaddress.ip_address(str(ip))
        return a.version == 4 and a.is_private and not a.is_multicast and not a.is_unspecified
    except ValueError:
        return False


# ------------------------------------------------------------------ un client WebSocket minimal (HAPPY n'en a pas d'autre)
class Prise:
    def __init__(self, ip: str, port: int, chiffre: bool, delai: float = 3.0):
        s = socket.create_connection((ip, port), timeout=delai)
        self._reste = b""
        try:
            if chiffre:                                  # la télé signe elle-même son certificat : il ne peut pas être vérifié
                c = ssl.create_default_context()
                c.check_hostname, c.verify_mode = False, ssl.CERT_NONE
                s = c.wrap_socket(s)
            cle = base64.b64encode(os.urandom(16)).decode()
            s.sendall((f"GET / HTTP/1.1\r\nHost: {ip}:{port}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
                       f"Sec-WebSocket-Key: {cle}\r\nSec-WebSocket-Version: 13\r\n\r\n").encode())
            self._s = s
            tete = b""
            while b"\r\n\r\n" not in tete:
                m = s.recv(4096)
                if not m or len(tete) > 16384:
                    raise OSError("pas de réponse WebSocket")
                tete += m
            tete, self._reste = tete.split(b"\r\n\r\n", 1)
            attendu = base64.b64encode(hashlib.sha1((cle + "258EAFA5-E914-47DA-95CA-C5AB0DC85B11").encode()).digest())
            if b" 101" not in tete.split(b"\r\n")[0] or attendu not in tete:
                raise OSError("ce n'est pas une télé")
        except Exception:
            s.close()
            raise

    def _lire(self, n: int) -> bytes:
        while len(self._reste) < n:
            m = self._s.recv(65536)
            if not m:
                raise OSError("connexion fermée")
            self._reste += m
        d, self._reste = self._reste[:n], self._reste[n:]
        return d

    def _trame(self, code: int, donnees: bytes):
        n, masque = len(donnees), os.urandom(4)
        tete = bytes([0x80 | code]) + (bytes([0x80 | n]) if n < 126 else bytes([0xFE]) + struct.pack("!H", n) if n < 65536
                                       else bytes([0xFF]) + struct.pack("!Q", n))
        self._s.sendall(tete + masque + bytes(b ^ masque[i % 4] for i, b in enumerate(donnees)))

    def envoyer(self, objet: dict):
        self._trame(1, json.dumps(objet).encode("utf-8"))

    def recevoir(self, delai: float) -> dict:
        fin, morceaux = time.time() + delai, b""
        while True:
            reste = fin - time.time()
            if reste <= 0:
                raise socket.timeout("pas de réponse")
            self._s.settimeout(reste)
            a, b = self._lire(2)
            n = b & 0x7F
            n = struct.unpack("!H", self._lire(2))[0] if n == 126 else struct.unpack("!Q", self._lire(8))[0] if n == 127 else n
            if n + len(morceaux) > MAX_MESSAGE:
                raise OSError("message trop long")
            d, code = self._lire(n), a & 0x0F
            if code == 8:
                raise OSError("connexion fermée par la télé")
            if code == 9:
                self._trame(10, d)
            elif code in (0, 1, 2):
                morceaux += d
                if a & 0x80:
                    return json.loads(morceaux.decode("utf-8"))

    def fermer(self):
        try:
            self._s.close()
        except OSError:
            pass


# ------------------------------------------------------------------ la télé
def _inscription(cle: str, signee: bool) -> dict:
    manifeste = {"manifestVersion": 1, "appVersion": "1.1", "permissions": DROITS}
    if signee:
        manifeste.update(signatures=[{"signature": SIGNATURE, "signatureVersion": 1}], signed=SIGNE)
    else:
        manifeste["permissions"] = sorted({*DROITS, *SIGNE["permissions"]})
    return {"type": "register", "id": "register_0", "payload": {
        "forcePairing": False, "pairingType": "PROMPT", "client-key": cle or None,
        "manifest": manifeste}}


class TeleLG:
    """Une connexion gardée ouverte : la télé répond tout de suite, et n'affiche pas sa question à chaque ordre."""

    def __init__(self, ip: str, cle: str = "", mac: str = ""):
        self.ip, self.cle, self.mac = ip, cle, mac
        self._p, self._n, self._verrou = None, 0, threading.RLock()

    def _ouvrir(self):
        dernier = None
        for port, chiffre in PORTS:
            try:
                return Prise(self.ip, port, chiffre)
            except (OSError, ValueError) as e:
                dernier = e
        raise OSError(str(dernier))

    def connecter(self, question=None, annule=lambda: False):
        """`question` : appelée quand la télé affiche sa demande d'accord. Sans elle, HAPPY n'attend pas."""
        with self._verrou:
            if self._p:
                return
            p = self._ouvrir()
            try:
                p.envoyer({"id": "hello", "type": "hello", "payload": {}})
                p.recevoir(DELAI)
                p.envoyer({"id": "sys", "type": "request", "uri": "ssap://system/getSystemInfo", "payload": {}})   # exigé avant l'inscription par les télés récentes
                p.recevoir(DELAI)
                p.envoyer(_inscription(self.cle, True))
                r = p.recevoir(DELAI)
                if r.get("type") == "error":
                    p.envoyer(_inscription(self.cle, False))
                    r = p.recevoir(DELAI)
                if r.get("type") == "response" and (r.get("payload") or {}).get("pairingType") == "PROMPT":
                    if not question:
                        raise Refus("La télé a oublié HAPPY : reconnecte-la.")
                    question()
                    fin = time.time() + ATTENTE_ACCORD_S
                    while True:
                        try:
                            r = p.recevoir(1.0)
                            break
                        except socket.timeout:
                            if annule() or time.time() > fin:
                                raise Refus("Pas de réponse sur la télé.")
                if r.get("type") != "registered":
                    raise Refus("La télé a refusé.")
                self.cle = (r.get("payload") or {}).get("client-key") or self.cle
                self._p = p
            except Exception:
                p.fermer()
                raise

    def fermer(self):
        with self._verrou:
            if self._p:
                self._p.fermer()
            self._p = None

    def demander(self, uri: str, **donnees) -> dict:
        """Une demande à la télé ; la connexion est rouverte une fois si elle s'est coupée."""
        with self._verrou:
            for essai in (0, 1):
                self.connecter()
                self._n += 1
                numero = f"r{self._n}"
                try:
                    self._p.envoyer({"id": numero, "type": "request", "uri": "ssap://" + uri, "payload": donnees})
                    fin = time.time() + DELAI
                    while True:
                        r = self._p.recevoir(max(0.1, fin - time.time()))
                        if r.get("id") == numero:
                            break
                except (OSError, ValueError):
                    self.fermer()
                    if essai:
                        raise
                    continue
                d = r.get("payload") or {}
                if r.get("type") == "error" or d.get("returnValue") is False:
                    raise RuntimeError(str(r.get("error") or d.get("errorText") or "La télé n'a pas voulu.")[:120])
                return d

    def _essayer(self, uri: str) -> dict:
        try:
            return self.demander(uri)
        except (Refus, OSError):
            raise
        except RuntimeError:                             # chaque modèle ne connaît pas toutes les questions
            return {}

    def adresse_mac(self) -> str:
        d = self._essayer("com.webos.service.connectionmanager/getinfo")
        for carte in ("wiredInfo", "wifiInfo"):          # celle qui sert vraiment, sinon la première connue
            m = str((d.get(carte) or {}).get("macAddress") or "")
            if re.fullmatch(r"(?:[0-9A-Fa-f]{2}[:-]){5}[0-9A-Fa-f]{2}", m):
                return m.lower().replace("-", ":")
        return ""

    def etat(self) -> dict:
        """Ce que fait la télé. Éteinte, elle ne répond plus : {"allume": False}."""
        try:
            p = self._essayer("com.webos.service.tvpower/power/getPowerState")
        except OSError:
            return {"allume": False}
        suite = str(p.get("processing") or "").lower()
        if p.get("state") in ("Power Off", "Suspend", "Active Standby") or any(m in suite for m in ("power off", "active standby", "suspend")):
            return {"allume": False}
        son = self._essayer("audio/getVolume")
        son = son.get("volumeStatus") or son
        return {"allume": True, "volume": son.get("volume"), "muet": bool(son.get("muteStatus", son.get("muted", son.get("mute", False)))),
                "app": str(self._essayer("com.webos.applicationManager/getForegroundAppInfo").get("appId") or "")}

    def applis(self) -> list:
        return [{"id": str(a["id"]), "nom": str(a.get("title") or a["id"])[:40]}
                for a in self._essayer("com.webos.applicationManager/listLaunchPoints").get("launchPoints") or [] if a.get("id")]

    def entrees(self) -> list:
        return [{"id": str(e["id"]), "nom": str(e.get("label") or e["id"])[:40], "app": str(e.get("appId") or ""), "branchee": bool(e.get("connected"))}
                for e in self._essayer("tv/getExternalInputList").get("devices") or [] if e.get("id")]

    def allumer(self):
        if not self.mac:
            raise RuntimeError("Je ne connais pas encore l'adresse de la télé : allume-la une fois avec sa télécommande.")
        self.fermer()                                    # l'ancienne connexion est morte avec l'extinction
        paquet = b"\xff" * 6 + bytes.fromhex(self.mac.replace(":", "")) * 16
        with _udp() as s:
            for _ in range(3):
                for cible in ("255.255.255.255", self.ip.rsplit(".", 1)[0] + ".255"):
                    try:
                        s.sendto(paquet, (cible, 9))
                    except OSError:
                        pass
                time.sleep(0.1)


# ------------------------------------------------------------------ la PS5
def _lire_ps5(donnees: bytes):
    """La réponse de la console -> {nom, allume, jeu}, ou None si ce n'est pas une PS5."""
    lignes = donnees.decode("utf-8", "replace").replace("\r", "").split("\n")
    m = re.match(r"HTTP/1\.1 (\d{3})", lignes[0])
    champs = {k.strip().lower(): v.strip() for k, _, v in (l.partition(":") for l in lignes[1:])}
    if not m or m.group(1) not in ("200", "620") or champs.get("host-type") != "PS5":
        return None
    return {"nom": re.sub(r"[\x00-\x1f<>\"]", "", champs.get("host-name", ""))[:40] or "PS5", "allume": m.group(1) == "200", "jeu": champs.get("running-app-name", "")[:80]}


def etat_ps5(ip: str, delai: float = 1.0):
    """None : la console ne répond pas (éteinte complètement, ou veille sans réseau)."""
    for retour in (False, True):
        with _udp(retour, not ip.startswith("127.")) as s:
            s.settimeout(delai / 2)
            for _ in range(2):                           # un paquet UDP peut se perdre
                try:
                    s.sendto(QUESTION_PS5, (ip, PORT_PS5))
                    d, (de, _p) = s.recvfrom(2048)
                    if de == ip:
                        return _lire_ps5(d)
                except OSError:
                    continue
    return None


# ------------------------------------------------------------------ chercher sur le réseau
def _ecouter(messages: list, delai: float, retour: bool = False) -> list:
    """Envoie chaque (paquet, adresse), puis rend les réponses [(ip, paquet)] venues d'adresses privées."""
    recus = []
    with _udp(retour, not any(ou[0].startswith("127.") for _, ou in messages)) as s:
        s.settimeout(0.3)
        for _ in range(2):
            for paquet, ou in messages:
                try:
                    s.sendto(paquet, ou)
                except OSError:
                    pass
            fin = time.time() + delai / 2
            while time.time() < fin:
                try:
                    d, (de, _p) = s.recvfrom(4096)
                except socket.timeout:
                    continue
                except OSError:                          # Windows : « port injoignable » renvoyé par un appareil
                    continue
                if prive(de):
                    recus.append((de, d))
    return recus


def chercher_lg(delai: float = 3.0) -> list:
    q = f"M-SEARCH * HTTP/1.1\r\nHOST: {SSDP[0]}:{SSDP[1]}\r\nMAN: \"ssdp:discover\"\r\nMX: 2\r\nST: {SERVICE_LG}\r\n\r\n".encode()
    noms = {}
    for ip, d in _ecouter([(q, SSDP)], delai):
        if SERVICE_LG.encode() in d:
            m = re.search(rb"DLNADeviceName\.lge\.com:\s*([^\r\n]+)", d, re.I)
            import urllib.parse
            nom = re.sub(r"[\x00-\x1f<>\"]", "", urllib.parse.unquote(m.group(1).decode("utf-8", "replace"))).strip() if m else ""
            noms.setdefault(ip, re.sub(r"^\[[^\]]*\]\s*", "", nom)[:40] or "Télé LG")
    return [{"type": "tele_lg", "ip": ip, "nom": n} for ip, n in noms.items()]


def est_lg(ip: str) -> bool:
    """Une télé webOS répond « hello » sur ses ports ; sans accord, elle ne donne rien d'autre."""
    for port, chiffre in PORTS:
        try:
            p = Prise(ip, port, chiffre, 1.5)
        except (OSError, ValueError):
            continue
        try:
            p.envoyer({"id": "hello", "type": "hello", "payload": {}})
            if p.recevoir(2.0).get("type") == "hello":
                return True
        except (OSError, ValueError, AttributeError):
            pass
        finally:
            p.fermer()
    return False


def chercher_ps5(reseau: list, delai: float = 2.0) -> list:
    return _chercher_ps5(reseau, delai, False) or _chercher_ps5(reseau, delai, True)


def _chercher_ps5(reseau: list, delai: float, retour: bool) -> list:
    cibles = [(QUESTION_PS5, (ip, PORT_PS5)) for ip in ["255.255.255.255"] + list(reseau)]
    trouve = {}
    for ip, d in _ecouter(cibles, delai, retour):
        r = _lire_ps5(d)
        if r:
            trouve[ip] = {"type": "ps5", "ip": ip, "nom": r["nom"]}
    return list(trouve.values())
