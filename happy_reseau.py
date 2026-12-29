"""
H.A.P.P.Y. -- MONITEUR DU RÉSEAU DE LA MAISON (10.1)
=====================================================
« Qui est connecté au Wi-Fi ? » et une alerte sur le téléphone quand un appareil INCONNU se connecte.

Comment ça marche (sans logiciel en plus, sans Internet) :
    * HAPPY envoie un petit paquet vide à chaque adresse du réseau local (/24) : Windows doit alors
      demander « qui a cette adresse ? », et chaque appareil présent répond avec son adresse matérielle (MAC) ;
    * HAPPY lit ensuite la table que Windows garde de ces réponses (`arp -a`) ; le nom vient du réseau
      (nom d'hôte annoncé à la box) quand il existe ;
    * quand la box n'a qu'un nom passe-partout (« Host-001 »), HAPPY demande son nom à l'appareil lui-même
      (Bonjour pour iPhone/Mac, NetBIOS pour un PC Windows, UPnP pour TV et box TV), comme l'appli Fing ;
    * pendant que l'analyse est ouverte, HAPPY écoute aussi les ANNONCES publiques que chaque appareil envoie à tout le
      réseau en se connectant (demande d'adresse DHCP, Bonjour) : nom et système (Android 14, Windows, Apple…), et une
      analyse part aussitôt pour signaler un nouvel appareil sans attendre 10 minutes ;
    * la PREMIÈRE analyse sert de point de départ : les appareils présents ce jour-là sont considérés comme
      les tiens. Ensuite, un appareil jamais vu déclenche UNE alerte (téléphone + PC), une seule fois.

Limites, honnêtement :
    * un appareil éteint ou endormi peut ne pas répondre : il apparaît « absent », sans alerte ;
    * les téléphones récents utilisent une adresse « privée » qui peut changer : si un appareil à adresse privée
      porte le même nom qu'un appareil connu, HAPPY le reconnaît au lieu de crier au loup ;
    * HAPPY ne bloque personne : pour chasser un intrus, change le mot de passe du Wi-Fi sur la box.

SEULEMENT CHEZ TOI : le réseau de la maison est reconnu à l'adresse matérielle de sa box (passerelle). Ailleurs
(lycée, travail, café, partage de connexion), HAPPY n'envoie RIEN : pas d'analyse automatique, pas d'alerte, et une
demande à la voix répond « tu n'es pas chez toi ». Sonder le réseau d'un établissement peut enfreindre sa charte
informatique. La toute première analyse ne se fait qu'à ta demande, et seulement sur un petit réseau (40 appareils
au plus) : au-delà, ce n'est pas une maison, rien n'est enregistré.

RÉSERVÉE AU CRÉATEUR : l'analyse du réseau est un outil puissant. À l'installation, elle est fermée : rien n'est
envoyé, aucune liste n'est montrée. Elle s'ouvre pour la SESSION quand la reconnaissance faciale de l'ouverture de
HAPPY (happy_visage) reconnaît le profil créateur, sur le PC qui porte la clé créateur (happy_createur : un fichier
signé par le créateur, lié à ce PC et à ce compte Windows), puis que Windows Hello confirme (visage infrarouge,
empreinte ou code PIN Windows ; s'il n'est pas configuré, HAPPY s'en passe et le dit). Quelqu'un d'autre reconnu, ou
HAPPY fermé : c'est refermé. À CHAQUE ouverture du mode réseau, HAPPY demande « Tu es bien chez toi ? » avant
d'analyser. Le téléphone, Telegram et l'IA ne peuvent pas l'ouvrir ; « verrouille l'analyse du réseau » la referme.
La connexion de CE PC (ping, débit, applis) reste libre : elle ne regarde que ce PC.

INVISIBLE SANS ACCRÉDITATION : tant que l'analyse n'est pas ouverte, rien ne la montre. Pas d'écran, pas de widget,
pas d'entrée dans Ctrl+K ni sur le téléphone, pas d'outil pour l'IA (il n'est déclaré que sur le PC qui porte la clé
créateur), et les phrases « qui est connecté au Wi-Fi ? »… ne sont pas reconnues : elles partent à l'IA comme
n'importe quelle question. Seule la qualité de connexion de CE PC répond toujours.

Rien ne sort du réseau local ; la liste reste dans reseau.json, dans le dossier de HAPPY.
"""
import datetime
import ipaddress
import json
import os
import re
import socket
import subprocess
import sys
import threading
import time
import unicodedata
from concurrent.futures import ThreadPoolExecutor

import happy_coffre
import happy_disque

_core = None
_verrou = threading.Lock()
_etat = {"dernier": 0.0, "en_cours": False, "message": "", "ailleurs": False}
MAX_MAISON = 40                     # au-delà : réseau d'école ou d'entreprise, jamais pris pour la maison
FICHIER = "reseau.json"


def _outils():
    import happy_outils
    return happy_outils


# ------------------------------------------------------------------ accréditation : visage à l'ouverture + clé créateur
VERROU = ("L'analyse du réseau est fermée : elle est réservée au créateur de HAPPY. Elle s'ouvre quand HAPPY reconnaît "
          "son visage à l'ouverture (ou « qui suis-je ? » devant la webcam), avec Windows Hello.")
CONFIRMATION_S = 30 * 60              # « je suis chez moi » vaut pour cette ouverture du mode réseau (30 min au plus)
# la session : qui a ouvert l'analyse (rien n'est gardé sur le disque : HAPPY fermé = analyse fermée)
_session = {"profil": "", "hello": None, "chez_moi_t": 0.0}


def _compte() -> str:
    try:
        return os.getlogin()
    except OSError:
        return os.environ.get("USERNAME") or os.environ.get("USER") or ""


def createur() -> tuple:
    """(profil créateur, "") si la clé créateur de ce PC est valable ; ("", raison) sinon."""
    import happy_createur
    return happy_createur.lire(_core.DOSSIER_DONNEES)


def happy_createur_existe() -> bool:
    import happy_createur
    return happy_createur.existe(_core.DOSSIER_DONNEES)


def accredite() -> bool:
    if not _session["profil"]:
        return False
    profil, _raison = createur()
    return bool(profil) and profil == _session["profil"]


def chez_moi_confirme() -> bool:
    return time.time() - _session["chez_moi_t"] < CONFIRMATION_S


def visage_reconnu(r: dict):
    """Appelé par happy_visage après chaque reconnaissance (ouverture de HAPPY, « qui suis-je ? »)."""
    profil, raison = createur()
    if not profil:
        # une clé créateur existe mais n'est pas valable ICI (autre PC, autre compte) : son propriétaire doit le savoir
        if r.get("ok") and happy_createur_existe():
            _dire_createur("Accréditation non ouverte : " + raison + " Double-clique cle_createur.bat dans le dossier de HAPPY.")
        return
    if not (r.get("ok") and r.get("profil") == profil):
        _fermer()                                                   # quelqu'un d'autre devant le PC : on ferme
        return
    # seul le créateur arrive ici (sa clé + son visage) : on peut lui dire où en est son accès
    _dire_createur("Windows Hello : confirme dans la fenêtre Windows (Alt+Tab si elle est cachée derrière HAPPY).")
    hello, raison = _hello("HAPPY : confirme que c'est bien toi pour ouvrir l'analyse du réseau et tes signalements.")
    if hello is False:
        _fermer()
        _etat["message"] = raison
        _dire_createur("Accréditation non ouverte : " + raison)
        return
    _session.update(profil=profil, hello=bool(hello))
    _etat["message"] = ("Créateur reconnu (visage + Windows Hello) : analyse du réseau et signalements ouverts pour cette session." if hello else
                        f"Créateur reconnu : analyse du réseau et signalements ouverts pour cette session. Windows Hello n'est pas disponible ici ({raison}).")
    _dire_createur(_etat["message"])
    _prevenir_ecran()                                            # le widget et la palette apparaissent tout de suite
    retours = getattr(_core, "_retours", None)
    if retours is not None:
        retours.accueillir()                                     # « tu as du nouveau dans tes signalements »


def _fermer():
    ouverte = bool(_session["profil"])
    _session.update(profil="", hello=None, chez_moi_t=0.0)
    if ouverte:
        _prevenir_ecran()                                        # ce qui était affiché disparaît aussi


def _prevenir_ecran():
    try:
        _core.evenement_interface("reseau", maj=True)
    except Exception:
        pass


def _dire_createur(texte: str):
    try:
        _core.notifier(texte, "info")
    except Exception:
        pass


def _hello(motif: str):
    """Demande à Windows Hello de vérifier le propriétaire. Renvoie (True, ""), (False, raison) si Hello a dit non,
    ou (None, raison) si Hello n'est pas disponible sur ce PC (pas Windows, module absent, rien de configuré)."""
    if os.name != "nt":
        return None, "Windows Hello n'existe que sous Windows."
    try:
        import asyncio
        from winrt.windows.security.credentials.ui import (UserConsentVerifier, UserConsentVerifierAvailability,
                                                           UserConsentVerificationResult)
    except ImportError:
        return None, "Le module Windows Hello n'est pas installé (pip install winrt-Windows.Security.Credentials.UI)."

    async def verifier():
        dispo = await UserConsentVerifier.check_availability_async()
        if dispo != UserConsentVerifierAvailability.AVAILABLE:
            return None, dispo
        return await UserConsentVerifier.request_verification_async(motif), dispo

    try:
        resultat, dispo = asyncio.run(verifier())
    except Exception as e:
        # panne TECHNIQUE (pas un refus) : souvent « handle de fenêtre non valide » quand la fenêtre Hello ne peut pas
        # s'accrocher à HAPPY. Le visage + la clé créateur suffisent alors, comme quand Hello n'est pas configuré.
        try:
            _core.logger.warning("Windows Hello indisponible : %r", e)
        except Exception:
            pass
        return None, f"Windows Hello n'a pas pu s'ouvrir ({str(e)[:80]})."
    if resultat is None:
        return None, ("Windows Hello n'est pas configuré sur ce PC : Paramètres Windows › Comptes › Options de connexion "
                       "(reconnaissance faciale, empreinte ou code PIN).")
    if resultat == UserConsentVerificationResult.VERIFIED:
        return True, ""
    if resultat == UserConsentVerificationResult.CANCELED:
        return False, "Vérification annulée."
    if resultat in [getattr(UserConsentVerificationResult, n, None) for n in
                    ("DEVICE_NOT_PRESENT", "NOT_CONFIGURED_FOR_USER", "DISABLED_BY_POLICY", "DEVICE_BUSY")]:
        return None, f"Windows Hello n'est pas disponible maintenant ({resultat})."
    return False, "Identité non vérifiée : l'analyse reste verrouillée."


def deverrouiller() -> dict:
    """Écran du PC (« Me reconnaître ») ou voix SUR LE PC : refait la reconnaissance faciale de l'ouverture."""
    if accredite():
        return {**liste(), "message": "L'analyse du réseau est déjà ouverte."}
    profil, raison = createur()
    if not profil:
        _etat["message"] = raison
        return {**liste(), "ok": False, "message": raison}
    v = getattr(_core, "_visage", None)
    if v is None:
        return {**liste(), "ok": False, "message": "La reconnaissance du visage n'est pas disponible sur ce PC."}
    r = v._avec_ecran(v.reconnaitre, mouvement=True)                # appelle visage_reconnu à la fin
    if not accredite():
        msg = _etat["message"] if r.get("ok") else (r.get("message") or "Visage non reconnu.")
        return {**liste(), "ok": False, "message": msg}
    return liste()


def verrouiller() -> dict:
    _fermer()
    _etat["message"] = "Analyse du réseau fermée : elle se rouvrira quand HAPPY reconnaîtra ton visage."
    return liste()


def _n(t: str) -> str:
    t = unicodedata.normalize("NFD", str(t or "").lower().replace("’", "'"))
    return "".join(c for c in t if unicodedata.category(c) != "Mn")


# ------------------------------------------------------------------ lecture de la table ARP (fonctions pures, testées)
_RE_LIGNE = re.compile(r"^\s*(\d{1,3}(?:\.\d{1,3}){3})\s+([0-9a-f]{2}(?:[-:][0-9a-f]{2}){5})\s+(\S+)", re.I)


def _mac(brut: str) -> str:
    return brut.replace("-", ":").upper()


def ordinaire(ip: str, mac: str) -> bool:
    """Un vrai appareil : ni diffusion, ni multidiffusion, ni adresse vide."""
    try:
        a = ipaddress.ip_address(ip)
    except ValueError:
        return False
    if a.is_multicast or ip.endswith(".255") or a.is_loopback:
        return False
    premier = int(mac[:2], 16)
    return mac not in ("FF:FF:FF:FF:FF:FF", "00:00:00:00:00:00") and not (premier & 1)


def analyser_arp(texte: str, reseau: str = "") -> list:
    """Sortie de `arp -a` (Windows, toute langue) ou de /proc/net/arp -> [{ip, mac}], sans doublon.
    Seules les entrées dynamiques comptent (les statiques sont des adresses de diffusion)."""
    vus, sortie = set(), []
    filtre = ipaddress.ip_network(reseau, strict=False) if reseau else None
    for ligne in str(texte or "").splitlines():
        m = _RE_LIGNE.match(ligne)
        if m:
            ip, mac, genre = m.group(1), _mac(m.group(2)), _n(m.group(3))
            if genre.startswith(("stat",)):
                continue
        else:                                                       # /proc/net/arp : ip  type  flags  mac  masque  carte
            champs = ligne.split()
            if len(champs) < 4 or not re.match(r"^\d{1,3}(\.\d{1,3}){3}$", champs[0]) or champs[2] == "0x0":
                continue
            ip, mac = champs[0], _mac(champs[3])
            if not re.match(r"^([0-9A-F]{2}:){5}[0-9A-F]{2}$", mac):
                continue
        if not ordinaire(ip, mac) or (filtre and ipaddress.ip_address(ip) not in filtre) or mac in vus:
            continue
        vus.add(mac)
        sortie.append({"ip": ip, "mac": mac})
    return sortie


def privee(mac: str) -> bool:
    """Adresse « privée » (choisie au hasard par un téléphone récent) : 2e chiffre 2, 6, A ou E."""
    try:
        return bool(int(mac[:2], 16) & 2)
    except ValueError:
        return False


# noms donnés PAR LA BOX à un appareil qui ne s'est pas présenté (Bbox : « Host-001 ») : ce n'est pas un vrai nom.
# Les téléphones récents (adresse privée) ne donnent pas le leur : ce sont souvent eux.
_RE_NOM_BOX = re.compile(r"^(?:(?:host|device|unknown|client|appareil)[-_ ]?\d*|none|null|localhost|espressif|\*)$", re.I)


def nom_generique(nom: str) -> bool:
    return bool(_RE_NOM_BOX.match((nom or "").strip()))


def libelle(a: dict) -> str:
    if a.get("moi"):
        return "Ce PC"
    if a.get("nom"):
        return a["nom"]
    auto = a.get("nom_auto") or ""
    if auto and not nom_generique(auto):
        return auto
    return ("Téléphone ou tablette" if a.get("privee") else "Appareil sans nom") + f" ({auto or a.get('ip', '?')})"


def fusionner(base: dict, presents: list, maintenant: float, moi: dict = None) -> list:
    """Met à jour `base` (le contenu de reseau.json) avec les appareils vus maintenant ; renvoie les NOUVEAUX
    appareils inconnus (à signaler une fois). La toute première analyse sert de point de départ."""
    appareils = base.setdefault("appareils", {})
    premiere = not base.get("depart")
    for a in appareils.values():
        a["present"] = False
    nouveaux = []
    for p in presents + ([moi] if moi else []):
        mac = p["mac"]
        a = appareils.get(mac)
        if a is None and p.get("nom_auto") and not nom_generique(p["nom_auto"]) and privee(mac):
            # adresse privée renouvelée : même nom qu'un appareil déjà connu -> c'est lui
            ancien = next((m for m, x in appareils.items() if x.get("nom_auto") == p["nom_auto"] and x.get("privee")), None)
            if ancien:
                a = appareils.pop(ancien)
                appareils[mac] = a
        if a is None:
            a = appareils[mac] = {"mac": mac, "premier": maintenant, "connu": premiere or bool(p.get("moi")), "signale": False}
        a.update(ip=p["ip"], dernier=maintenant, present=True, privee=privee(mac))
        if p.get("nom_auto") and not (nom_generique(p["nom_auto"]) and a.get("nom_auto") and not nom_generique(a["nom_auto"])):
            a["nom_auto"] = p["nom_auto"]          # un appareil muet cette fois-ci garde le vrai nom trouvé avant
        if p.get("detail"):
            a["detail"] = p["detail"]
        if p.get("lien"):
            a["lien"] = p["lien"]
        if p.get("moi"):
            a["moi"] = True
        if not a["connu"] and not a.get("signale"):
            a["signale"] = True
            nouveaux.append(a)
    if premiere:
        base["depart"] = maintenant
    return nouveaux


# ------------------------------------------------------------------ identification poussée (chez toi seulement)
# Quand la box ne connaît pas le nom d'un appareil (« Host-001 »), HAPPY le DEMANDE à l'appareil lui-même, par les
# protocoles qu'il utilise pour se présenter sur un réseau local, comme le fait l'appli Fing. Pas d'écoute du trafic :
#   * Bonjour (mDNS) : « quel est ton nom ? » -> iPhone, iPad, Mac, imprimantes (« iPhone-de-Flo ») ;
#   * NetBIOS : le nom d'un PC Windows (« PC-SALON ») ;
#   * UPnP (SSDP) : TV, box TV, consoles, Chromecast, imprimantes annoncent nom, marque et modèle.
# Limites : un téléphone verrouillé (Wi-Fi en veille) peut ne pas répondre ; il le fera à une prochaine analyse.

def _nom_dns(nom: str) -> bytes:
    return b"".join(bytes([len(x.encode("utf-8"))]) + x.encode("utf-8") for x in nom.strip(".").split(".")) + b"\0"


def requete_mdns_inverse(ip: str, ident: int = 0x4859) -> bytes:
    """Question DNS « qui est 4.3.2.1.in-addr.arpa ? » (PTR), envoyée directement à l'appareil sur le port 5353."""
    nom = ".".join(reversed(ip.split("."))) + ".in-addr.arpa"
    return ident.to_bytes(2, "big") + b"\0\0\0\1\0\0\0\0\0\0" + _nom_dns(nom) + b"\0\x0c\0\1"


def _lire_nom(p: bytes, i: int, profondeur: int = 0) -> tuple:
    """Nom DNS à la position i (avec compression) -> (nom, position après le nom)."""
    morceaux, fin = [], None
    while True:
        if i >= len(p) or profondeur > 20:
            raise ValueError("nom DNS tronqué")
        n = p[i]
        if n == 0:
            i += 1
            break
        if n & 0xC0 == 0xC0:
            if i + 1 >= len(p):
                raise ValueError("pointeur tronqué")
            if fin is None:
                fin = i + 2
            i, profondeur = ((n & 0x3F) << 8) | p[i + 1], profondeur + 1
            continue
        morceaux.append(p[i + 1:i + 1 + n].decode("utf-8", "replace"))
        i += 1 + n
    return ".".join(morceaux), (fin if fin is not None else i)


def lire_reponse_mdns(p: bytes) -> str:
    """Premier nom (PTR) d'une réponse DNS, sans « .local » ; "" si la réponse n'en contient pas."""
    try:
        if len(p) < 12:
            return ""
        qd, an = int.from_bytes(p[4:6], "big"), int.from_bytes(p[6:8], "big")
        i = 12
        for _ in range(qd):
            _nom, i = _lire_nom(p, i)
            i += 4
        for _ in range(an):
            _nom, i = _lire_nom(p, i)
            typ, longueur = int.from_bytes(p[i:i + 2], "big"), int.from_bytes(p[i + 8:i + 10], "big")
            i += 10
            if typ == 12:
                nom = _lire_nom(p, i)[0]
                return _propre(re.sub(r"\.local$", "", nom, flags=re.I))
            i += longueur
    except (ValueError, IndexError):
        pass
    return ""


def requete_nbstat(ident: int = 0x4859) -> bytes:
    """Question NetBIOS « donne-moi ta table de noms » (NBSTAT, nom « * »)."""
    nom = b"*" + b"\0" * 15
    code = b"".join(bytes([0x41 + (c >> 4), 0x41 + (c & 0x0F)]) for c in nom)
    return ident.to_bytes(2, "big") + b"\0\0\0\1\0\0\0\0\0\0" + b"\x20" + code + b"\0" + b"\0\x21\0\1"


def lire_reponse_nbstat(p: bytes) -> str:
    """Nom de la machine (nom unique de type 0x00) dans une réponse NBSTAT ; "" sinon."""
    try:
        i = 12
        _nom, i = _lire_nom(p, i)
        i += 10                                       # type, classe, TTL, longueur
        n = p[i]
        i += 1
        for _ in range(n):
            brut, suffixe, drapeaux = p[i:i + 15], p[i + 15], int.from_bytes(p[i + 16:i + 18], "big")
            i += 18
            if suffixe == 0 and not drapeaux & 0x8000:     # 0x00 = nom de la machine ; bit 15 = nom de groupe
                return _propre(brut.decode("cp850", "replace").strip())
    except (ValueError, IndexError):
        pass
    return ""


def lire_description_upnp(xml: str) -> dict:
    """friendlyName / manufacturer / modelName d'une description UPnP (sans analyseur XML : texte borné)."""
    sortie = {}
    for cle, balise in (("nom", "friendlyName"), ("marque", "manufacturer"), ("modele", "modelName")):
        m = re.search(rf"<{balise}>\s*([^<]{{1,80}}?)\s*</{balise}>", str(xml or ""), re.I)
        if m:
            sortie[cle] = _propre(m.group(1).replace("&amp;", "&"))
    return sortie


def lire_reponses_ssdp(reponses: list, reseau: str) -> dict:
    """[(ip, texte)] des réponses SSDP -> {ip: adresse de sa description}, seulement sur le réseau local
    et seulement si la description est sur l'appareil qui a répondu."""
    filtre = ipaddress.ip_network(reseau, strict=False)
    sortie = {}
    for ip, texte in reponses:
        m = re.search(r"^location:\s*(http://([0-9.]+)(?::\d+)?/\S*)\s*$", texte, re.I | re.M)
        try:
            if m and m.group(2) == ip and ipaddress.ip_address(ip) in filtre and ip not in sortie:
                sortie[ip] = m.group(1)
        except ValueError:
            continue
    return sortie


def _propre(t: str) -> str:
    t = re.sub(r"[\x00-\x1f<>\"]", "", str(t or "")).strip()
    return t[:40]


def _demander(ip: str, port: int, paquet: bytes, delai: float = 1.0) -> bytes:
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.settimeout(delai)
    try:
        s.sendto(paquet, (ip, port))
        fin = time.time() + delai
        while time.time() < fin:
            donnees, (de, _port) = s.recvfrom(2048)
            if de == ip:
                return donnees
    except OSError:
        pass
    finally:
        s.close()
    return b""


def _ssdp(reseau: str, delai: float = 2.5) -> dict:
    """Une recherche UPnP sur le réseau local -> {ip: {nom, marque, modele}}."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    reponses = []
    try:
        s.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 1)      # ne sort pas du réseau local
        s.settimeout(0.3)
        q = ("M-SEARCH * HTTP/1.1\r\nHOST: 239.255.255.250:1900\r\nMAN: \"ssdp:discover\"\r\nMX: 2\r\n"
             "ST: upnp:rootdevice\r\n\r\n").encode("ascii")
        s.sendto(q, ("239.255.255.250", 1900))
        fin = time.time() + delai
        while time.time() < fin:
            try:
                donnees, (de, _p) = s.recvfrom(4096)
                reponses.append((de, donnees.decode("utf-8", "replace")))
            except socket.timeout:
                continue
    except OSError:
        pass
    finally:
        s.close()
    import urllib.request
    sortie = {}
    for ip, url in lire_reponses_ssdp(reponses, reseau).items():
        try:
            with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(url, timeout=2) as r:
                d = lire_description_upnp(r.read(65536).decode("utf-8", "replace"))
            if d:
                sortie[ip] = d
        except Exception:
            continue
    return sortie


# Services Bonjour qu'annoncent iPhone, iPad, Mac, Apple TV, enceintes, Chromecast, imprimantes : leur NOM D'INSTANCE est
# le nom choisi par la personne (« iPhone de Flo », « TV du salon »). Question envoyée au groupe Bonjour du réseau local
# depuis un port ordinaire : chaque appareil répond directement à HAPPY (réponse « unicast »), avec son adresse.
SERVICES_BONJOUR = ("_companion-link._tcp", "_device-info._tcp", "_airplay._tcp", "_raop._tcp", "_rdlink._tcp",
                    "_apple-mobdev2._tcp", "_googlecast._tcp", "_spotify-connect._tcp", "_homekit._tcp", "_hap._tcp",
                    "_ipp._tcp", "_printer._tcp", "_smb._tcp", "_sonos._tcp", "_amzn-wplay._tcp")
_PRIORITE = {svc: i for i, svc in enumerate(SERVICES_BONJOUR)}


def requete_services(services=SERVICES_BONJOUR, ident: int = 0) -> bytes:
    q = b"".join(_nom_dns(svc + ".local") + b"\0\x0c\0\1" for svc in services)
    return ident.to_bytes(2, "big") + b"\0\0" + len(services).to_bytes(2, "big") + b"\0\0\0\0\0\0" + q


def lire_enregistrements(p: bytes) -> list:
    """Tous les enregistrements (réponses + additionnels) d'un message DNS : [(nom, type, valeur)].
    valeur : le nom pointé (PTR, SRV), l'adresse (A), ou "" ."""
    sortie = []
    try:
        qd = int.from_bytes(p[4:6], "big")
        total = sum(int.from_bytes(p[k:k + 2], "big") for k in (6, 8, 10))
        i = 12
        for _ in range(qd):
            _n, i = _lire_nom(p, i)
            i += 4
        for _ in range(min(total, 200)):
            nom, i = _lire_nom(p, i)
            typ, longueur = int.from_bytes(p[i:i + 2], "big"), int.from_bytes(p[i + 8:i + 10], "big")
            i += 10
            if typ == 12:
                valeur = _lire_nom(p, i)[0]
            elif typ == 33:
                valeur = _lire_nom(p, i + 6)[0]
            elif typ == 1 and longueur == 4:
                valeur = socket.inet_ntoa(p[i:i + 4])
            else:
                valeur = ""
            sortie.append((nom, typ, valeur))
            i += longueur
    except (ValueError, IndexError, OSError):
        pass
    return sortie


def _instance(nom_instance: str) -> tuple:
    """« iPhone de Flo._companion-link._tcp.local » -> (« iPhone de Flo », service). AirPlay audio : « 7A1B2C@Salon »."""
    m = re.match(r"^(.*?)\.(_[a-z0-9-]+\._(?:tcp|udp))\.local\.?$", nom_instance or "", re.I)
    if not m:
        return "", ""
    nom = m.group(1).replace("\\032", " ").replace("\\.", ".")
    if "@" in nom and m.group(2).lower() == "_raop._tcp":
        nom = nom.split("@", 1)[1]
    return _propre(nom), m.group(2).lower()


def noms_bonjour(reponses: list, reseau: str) -> dict:
    """[(ip qui a répondu, message)] -> {ip: nom}. Le nom d'instance le plus parlant gagne ; à défaut, le nom d'hôte
    (« iPhone-de-Flo.local ») de l'adresse. Seulement les appareils du réseau local."""
    filtre = ipaddress.ip_network(reseau, strict=False)
    meilleurs, hotes = {}, {}
    for ip_source, paquet in reponses:
        try:
            if ipaddress.ip_address(ip_source) not in filtre:
                continue
        except ValueError:
            continue
        enr = lire_enregistrements(paquet)
        adresses = {n.lower(): v for n, t, v in enr if t == 1}
        for nom, typ, valeur in enr:
            if typ == 1:
                if valeur == ip_source or ipaddress.ip_address(valeur) in filtre:
                    hotes.setdefault(valeur, _propre(re.sub(r"\.local\.?$", "", nom, flags=re.I)))
                continue
            if typ != 12:
                continue
            inst, svc = _instance(valeur)
            if not inst or svc not in _PRIORITE:
                continue
            cible = next((v for n, t, v in enr if t == 33 and n.lower() == valeur.lower()), "")
            ip = adresses.get(cible.lower(), ip_source)
            rang = _PRIORITE[svc]
            if ip not in meilleurs or rang < meilleurs[ip][0]:
                meilleurs[ip] = (rang, inst)
    sortie = {ip: n for ip, n in hotes.items() if n and not nom_generique(n)}
    sortie.update({ip: n for ip, (_r, n) in meilleurs.items()})
    return sortie


def _bonjour(reseau: str, delai: float = 3.0) -> dict:
    """Pose la question des services au groupe Bonjour (224.0.0.251), deux fois (un téléphone peut rater la 1re)."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    reponses = []
    try:
        s.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 1)      # ne sort pas du réseau local
        s.settimeout(0.3)
        q = requete_services(ident=0x4859)
        s.sendto(q, ("224.0.0.251", 5353))
        relance, fin = time.time() + 1.0, time.time() + delai
        while time.time() < fin:
            if relance and time.time() >= relance:
                s.sendto(q, ("224.0.0.251", 5353))
                relance = 0
            try:
                donnees, (de, _p) = s.recvfrom(9000)
                reponses.append((de, donnees))
            except socket.timeout:
                continue
    except OSError:
        pass
    finally:
        s.close()
    return noms_bonjour(reponses, reseau)


def identifier(ip: str) -> dict:
    """Ce que l'appareil dit de lui-même : {"bonjour": nom, "windows": nom} (vide s'il ne répond pas)."""
    d = {}
    nom = lire_reponse_mdns(_demander(ip, 5353, requete_mdns_inverse(ip)))
    if nom:
        d["bonjour"] = nom
    nom = lire_reponse_nbstat(_demander(ip, 137, requete_nbstat(), 0.8))
    if nom:
        d["windows"] = nom
    return d


def choisir_nom(box: str, ident: dict, upnp: dict) -> tuple:
    """(nom, détail) : le nom que l'appareil se donne lui-même passe avant le « Host-001 » de la box."""
    upnp = upnp or {}
    modele = " ".join(x for x in (upnp.get("marque", ""), upnp.get("modele", "")) if x).strip()
    candidats = [(box, "")] if box and not nom_generique(box) else []
    candidats += [(ident.get("box_api", ""), "nom connu de la box")]
    candidats += [(ident.get("bonjour", ""), "trouvé par Bonjour"), (ident.get("windows", ""), "nom Windows"),
                  (upnp.get("nom", ""), "trouvé par UPnP"), (ident.get("annonce", ""), "nom annoncé à la connexion")]
    systeme = ident.get("systeme", "")
    for nom, source in candidats:
        if nom and not nom_generique(nom):
            return nom, " · ".join(x for x in (modele if modele.lower() not in nom.lower() else "", systeme if not modele else "", source) if x)
    return box, modele or systeme


# ------------------------------------------------------------------ écoute des ANNONCES (chez toi, accréditation ouverte)
# Quand un appareil se connecte, il envoie à TOUT le réseau une demande d'adresse (DHCP) et des annonces Bonjour.
# Ces messages sont publics, adressés à tous les appareils, ce PC compris : HAPPY les écoute, comme Fing. Jamais le
# trafic d'un autre appareil (en Wi-Fi il est chiffré pour lui seul, et le lire serait une interception).
# La demande DHCP trahit le système : Android l'écrit en clair (« android-dhcp-14 »), Windows aussi (« MSFT 5.0 ») ;
# un iPhone/iPad/Mac se reconnaît à la liste des réglages qu'il demande. On n'en garde que le nom et le système.
_annonces = {"mac": {}, "ip": {}, "fil": None, "relance": 0.0}


def lire_dhcp(p: bytes) -> dict:
    """Demande DHCP (BOOTP) -> {mac, type, nom, fournisseur, params, ip_voulue} ; {} si ce n'en est pas une."""
    if len(p) < 244 or p[0] != 1 or p[236:240] != b"\x63\x82\x53\x63" or p[1] != 1 or p[2] != 6:
        return {}
    d = {"mac": ":".join(f"{b:02X}" for b in p[28:34]), "params": []}
    i = 240
    while i < len(p):
        code = p[i]
        if code == 255:
            break
        if code == 0:
            i += 1
            continue
        if i + 1 >= len(p):
            break
        n = p[i + 1]
        v = p[i + 2:i + 2 + n]
        i += 2 + n
        if code == 53 and v:
            d["type"] = v[0]
        elif code == 12:
            d["nom"] = _propre(v.decode("utf-8", "replace"))
        elif code == 60:
            d["fournisseur"] = _propre(v.decode("ascii", "replace"))
        elif code == 55:
            d["params"] = list(v)
        elif code == 50 and n == 4:
            d["ip_voulue"] = socket.inet_ntoa(v)
    return d


def systeme_dhcp(d: dict) -> str:
    """Le système d'après la demande DHCP ; "" si rien de sûr."""
    f = (d.get("fournisseur") or "").lower()
    m = re.match(r"android-dhcp-(\d+)", f)
    if m:
        return f"Android {m.group(1)}"
    if f.startswith("android"):
        return "Android"
    if f.startswith("msft"):
        return "Windows"
    if f.startswith("dhcpcd"):
        return "Linux ou Android"
    if f.startswith("udhcp"):
        return "objet connecté (Linux)"
    params = set(d.get("params") or [])
    if not f and {1, 3, 6, 15, 119, 252} <= params and params & {108, 114}:
        return "Apple (iPhone, iPad ou Mac), probablement"
    return ""


def noter_annonce(source: str, paquet: bytes, port: int, maintenant: float = None):
    """Range une annonce entendue (DHCP sur le port 67, Bonjour sur le 5353)."""
    t = maintenant or time.time()
    if port == 67:
        d = lire_dhcp(paquet)
        if not d or not ordinaire("192.168.0.1", d["mac"]):
            return None
        a = _annonces["mac"].setdefault(d["mac"], {})
        if d.get("nom") and not nom_generique(d["nom"]):
            a["nom"] = d["nom"]
        sy = systeme_dhcp(d)
        if sy:
            a["systeme"] = sy
        a["t"] = t
        return d
    for ip, nom in noms_bonjour([(source, paquet)], source + "/24").items():
        _annonces["ip"][ip] = {"nom": nom, "t": t}
    return None


def annonce(mac: str, ip: str) -> dict:
    """Ce que l'appareil a annoncé de lui-même : {"nom", "systeme"} (les annonces Bonjour de plus d'un jour sont oubliées)."""
    a = dict(_annonces["mac"].get(mac) or {})
    b = _annonces["ip"].get(ip)
    if b and time.time() - b["t"] < 86400 and not a.get("nom"):
        a["nom"] = b["nom"]
    return a


def _ecouter(arret: threading.Event):
    """Écoute les annonces tant que l'analyse est ouverte et que ce PC est chez toi."""
    import select
    prises = []
    for port, groupe in ((67, None), (5353, "224.0.0.251")):
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            s.bind(("", port))
            if groupe:
                s.setsockopt(socket.IPPROTO_IP, socket.IP_ADD_MEMBERSHIP, socket.inet_aton(groupe) + socket.inet_aton("0.0.0.0"))
            prises.append((s, port))
        except OSError:
            s.close()                                     # port déjà pris (autre logiciel) : on fait sans
    try:
        while prises and not arret.is_set() and accredite() and not _etat["ailleurs"]:
            pretes, _, _ = select.select([s for s, _p in prises], [], [], 2.0)
            for s in pretes:
                port = next(pp for ss, pp in prises if ss is s)
                try:
                    paquet, (source, _sp) = s.recvfrom(9000)
                except OSError:
                    continue
                d = noter_annonce(source, paquet, port)
                # un appareil demande une adresse (DHCP 3 = REQUEST) : il vient de se connecter -> analyse rapide
                if d and d.get("type") in (1, 3) and time.time() - _annonces["relance"] > 60:
                    _annonces["relance"] = time.time()
                    threading.Timer(3.0, scanner, kwargs={"alerter": True}).start()
    finally:
        for s, _p in prises:
            s.close()
        _annonces["fil"] = None


def demarrer_ecoute():
    if _annonces["fil"] is None and not os.environ.get("JARVIS_TEST"):
        _annonces["fil"] = threading.Thread(target=_ecouter, args=(_FIN,), daemon=True, name="happy-reseau-annonces")
        _annonces["fil"].start()
    if _direct["fil"] is None and not os.environ.get("JARVIS_TEST"):
        _direct["fil"] = threading.Thread(target=_suivre, args=(_FIN,), daemon=True, name="happy-reseau-direct")
        _direct["fil"].start()


# ------------------------------------------------------------------ suivi EN DIRECT des départs et des retours
# Un appareil qui part ne prévient personne : HAPPY redemande donc « es-tu là ? » à chaque appareil connu toutes les
# 5 s (une question ARP chacun, rien d'autre). Sans réponse, une 2e question tout de suite (un téléphone en veille
# peut en rater une) ; toujours rien : « parti », affiché aussitôt. Un départ se voit donc en 5 à 10 s environ :
# c'est le plus rapide possible sans interroger le Wi-Fi de la box. Les ARRIVÉES, elles, s'annoncent (DHCP) et
# déclenchent une analyse en 3 s.
PAS_DIRECT = 5.0
_direct = {"fil": None}


_FIN = threading.Event()                                  # HAPPY se ferme : plus aucune question aux appareils


def arreter():
    _FIN.set()


def _demander_a_tous(f, liste_):
    """[f(x)] avec 16 questions en même temps, ou None si HAPPY (ou Python) se ferme."""
    if _FIN.is_set():
        return None
    try:
        with ThreadPoolExecutor(max_workers=16) as pool:
            return list(pool.map(f, liste_))
    except RuntimeError as e:
        if "shutdown" in str(e):
            return None
        raise


def suivre_une_fois(maintenant: float = None, resoudre=None) -> list:
    """Un tour de suivi. Renvoie [(mac, "parti" | "revenu")] et met reseau.json à jour."""
    resoudre = resoudre or _resoudre
    t = maintenant or time.time()
    O = _outils()
    base = O._lire(FICHIER, {})
    appareils = (base.get("appareils") or {}) if isinstance(base, dict) else {}
    a_voir = [a for a in appareils.values() if not a.get("moi") and a.get("ip")
              and (a.get("present") or t - float(a.get("dernier") or 0) < 3600)]
    if not a_voir:
        return []

    def verdict(a):
        ok, mac = resoudre(a["ip"])
        if ok is False:
            ok, mac = resoudre(a["ip"])                   # 2e chance (téléphone en veille)
        return ok, mac

    reponses = _demander_a_tous(verdict, a_voir)
    if reponses is None:
        return []
    changements = []
    for a, (ok, mac) in zip(a_voir, reponses):
        if ok is None or (ok and mac and mac != a["mac"]):
            continue                                      # pas de verdict, ou l'adresse est passée à un autre appareil
        if a.get("present") and ok is False:
            changements.append((a["mac"], "parti"))
        elif not a.get("present") and ok:
            changements.append((a["mac"], "revenu"))
    if changements:
        with _verrou:
            base = O._lire(FICHIER, {})
            for mac, quoi in changements:
                a = (base.get("appareils") or {}).get(mac)
                if a is not None:
                    a["present"] = quoi == "revenu"
                    if quoi == "revenu":
                        a["dernier"] = t
            O._ecrire(FICHIER, base)
        _interface(maj=True)                              # l'écran et le widget se mettent à jour tout de suite
    return changements


def _suivre(arret: threading.Event):
    try:
        while not arret.is_set() and accredite() and not _etat["ailleurs"]:
            if _resoudre(_box_ip() or "127.0.0.1")[0] is None and os.name == "nt":
                break                                     # vérification directe impossible sur ce PC : analyses normales
            if not _etat["en_cours"]:
                try:
                    suivre_une_fois()
                except Exception:
                    _core.logger.exception("Suivi en direct du réseau en échec.")
            arret.wait(PAS_DIRECT)
    finally:
        _direct["fil"] = None


def _box_ip() -> str:
    try:
        return analyser_routes(_routes(), _ip_locale())
    except Exception:
        return ""


# ------------------------------------------------------------------ la liste de la BOX (Bbox de Bouygues Telecom)
# La box voit chaque appareil depuis sa connexion : nom, type (téléphone, console, TV…), dernière connexion.
# HAPPY lit cette liste par l'API locale de la Bbox (https://mabbox.bytel.fr, qui n'existe que chez toi : le nom
# renvoie vers ta box), avec ton mot de passe d'administration de la box. Ce mot de passe est chiffré par Windows
# (DPAPI : seul ton compte Windows, sur CE PC, peut le relire) ; sans DPAPI, il reste en mémoire le temps de la session.
BBOX_URL = "https://mabbox.bytel.fr/api/v1"
FICHIER_BBOX = "bbox.json"
_bbox = {"mdp": None, "cache": {}, "t": 0.0, "message": "", "ouvreur": None}


def _mdp_bbox() -> str:
    if _bbox["mdp"] is not None:
        return _bbox["mdp"]
    try:
        import base64
        with open(os.path.join(_core.DOSSIER_DONNEES, FICHIER_BBOX), encoding="utf-8") as f:
            brut = json.load(f)
        _bbox["mdp"] = happy_coffre.desceller(base64.b64decode(brut["dpapi"])).decode("utf-8")
    except Exception:
        _bbox["mdp"] = ""
    return _bbox["mdp"]


def bbox_relier(mdp: str) -> dict:
    """Enregistre le mot de passe de la box (chiffré par Windows), puis essaie tout de suite de lire la liste."""
    mdp = str(mdp or "")
    if not mdp or len(mdp) > 128:
        _bbox["message"] = "Mot de passe vide ou trop long."
        return etat_bbox()
    _bbox.update(mdp=mdp, cache={}, t=0.0, ouvreur=None)
    chemin = os.path.join(_core.DOSSIER_DONNEES, FICHIER_BBOX)
    if happy_coffre.chiffre():
        try:
            import base64
            contenu = {"dpapi": base64.b64encode(happy_coffre.sceller(mdp.encode("utf-8"))).decode("ascii")}
            with open(chemin + ".tmp", "w", encoding="utf-8") as f:
                json.dump(contenu, f)
            os.replace(chemin + ".tmp", chemin)
        except Exception:
            _core.logger.warning("Chiffrement DPAPI indisponible : mot de passe de la box gardé en mémoire seulement.")
    hotes_bbox(forcer=True)
    if _bbox["message"].startswith("Mot de passe de la box refusé"):
        message = _bbox["message"]
        bbox_oublier()                                    # un mauvais mot de passe n'est pas gardé
        _bbox["message"] = message + " Rien n'a été enregistré."
    return etat_bbox()


def bbox_oublier() -> dict:
    _bbox.update(mdp="", cache={}, t=0.0, ouvreur=None, message="Mot de passe de la box oublié.")
    happy_disque.effacer(os.path.join(_core.DOSSIER_DONNEES, FICHIER_BBOX))
    return etat_bbox()


def etat_bbox() -> dict:
    return {"relie": bool(_mdp_bbox()), "appareils": len(_bbox["cache"]), "message": _bbox["message"]}


def lire_hotes_bbox(donnees) -> dict:
    """Réponse de GET /api/v1/hosts -> {mac: {nom, type, lien, actif}}. Lecture prudente : les champs varient selon
    la version de la box ; un nom passe-partout (« Host-001 ») n'est pas gardé."""
    liste = []
    for bloc in (donnees if isinstance(donnees, list) else [donnees]):
        h = bloc.get("hosts") if isinstance(bloc, dict) else None
        if isinstance(h, dict) and isinstance(h.get("list"), list):
            liste += h["list"]
    sortie = {}
    for x in liste:
        if not isinstance(x, dict):
            continue
        mac = _mac(str(x.get("macaddress") or ""))
        if not re.match(r"^([0-9A-F]{2}:){5}[0-9A-F]{2}$", mac):
            continue
        nom = next((_propre(x[k]) for k in ("userfriendlyname", "friendlyname", "hostname")
                    if isinstance(x.get(k), str) and x[k].strip() and not nom_generique(x[k])), "")
        typ = next((_propre(x[k]) for k in ("devicetype", "type") if isinstance(x.get(k), str) and x[k].strip()
                    and x[k].strip().upper() not in ("STATIC", "DHCP", "UNKNOWN")), "")
        lien = _propre(x.get("link")) if isinstance(x.get("link"), str) else ""
        sortie[mac] = {"nom": nom, "type": typ, "lien": lien, "actif": bool(x.get("active"))}
    return sortie


def _ouvreur():
    import http.cookiejar
    import urllib.request
    if _bbox["ouvreur"] is None:
        _bbox["ouvreur"] = urllib.request.build_opener(urllib.request.ProxyHandler({}),     # jamais par un proxy/VPN
                                                       urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    return _bbox["ouvreur"]


def _bbox_get(chemin: str):
    import urllib.request
    with _ouvreur().open(urllib.request.Request(f"{BBOX_URL}/{chemin}", headers={"Accept": "application/json"}), timeout=6) as r:
        return json.loads(r.read(2_000_000).decode("utf-8"))


def hotes_bbox(forcer: bool = False) -> dict:
    """Liste de la box (gardée 5 minutes). {} si la box n'est pas une Bbox, injoignable, ou pas de mot de passe."""
    import urllib.error
    import urllib.parse
    if not forcer and time.time() - _bbox["t"] < 300:
        return _bbox["cache"]
    _bbox["t"] = time.time()
    try:
        try:
            donnees = _bbox_get("hosts")
        except urllib.error.HTTPError as e:
            if e.code not in (401, 403) or not _mdp_bbox():
                raise
            corps = urllib.parse.urlencode({"password": _mdp_bbox(), "remember": 1}).encode("ascii")
            try:
                _ouvreur().open(f"{BBOX_URL}/login", data=corps, timeout=6).close()
            except urllib.error.HTTPError as e2:
                _bbox["message"] = ("Mot de passe de la box refusé." if e2.code in (401, 403) else
                                    "La box demande d'attendre avant un nouvel essai." if e2.code == 429 else
                                    f"La box a répondu {e2.code}.")
                _bbox["cache"] = {}
                return {}
            donnees = _bbox_get("hosts")
        _bbox["cache"] = lire_hotes_bbox(donnees)
        _bbox["message"] = f"Liste de la box lue : {len(_bbox['cache'])} appareils."
    except urllib.error.HTTPError as e:
        _bbox.update(cache={}, message=("Mot de passe de la box nécessaire." if e.code in (401, 403) else f"La box a répondu {e.code}."))
    except (OSError, ValueError) as e:
        _bbox.update(cache={}, message="Box injoignable par mabbox.bytel.fr (box autre qu'une Bbox, ou VPN actif ?)." if
                     not isinstance(e, ValueError) else "Réponse de la box illisible.")
    return _bbox["cache"]


# ------------------------------------------------------------------ présence RÉELLE (pas la mémoire de Windows)
# `arp -a` montre aussi les appareils partis depuis un moment : Windows garde leur adresse (état « périmé »).
# Pour chaque appareil de la table, HAPPY efface donc cette mémoire et redemande « es-tu là ? » (ResolveIpNetEntry2,
# sans droits administrateur) : seul celui qui répond MAINTENANT est présent.
ERREURS_ABSENT = {67, 1168, 1231, 1232, 121}     # nom introuvable, élément introuvable, réseau/hôte injoignable, délai


def _resoudre_windows(ip: str):
    """True (a répondu), False (n'a pas répondu), None (vérification impossible ici) ; + l'adresse matérielle lue."""
    import ctypes
    from ctypes import wintypes

    class SOCKADDR_INET(ctypes.Structure):
        _fields_ = [("family", ctypes.c_ushort), ("port", ctypes.c_ushort), ("addr", ctypes.c_ubyte * 4),
                    ("reste", ctypes.c_ubyte * 20)]

    class MIB_IPNET_ROW2(ctypes.Structure):
        _fields_ = [("Address", SOCKADDR_INET), ("InterfaceIndex", wintypes.ULONG), ("InterfaceLuid", ctypes.c_uint64),
                    ("PhysicalAddress", ctypes.c_ubyte * 32), ("PhysicalAddressLength", wintypes.ULONG),
                    ("State", ctypes.c_int), ("Flags", ctypes.c_ubyte), ("ReachabilityTime", wintypes.ULONG)]

    try:
        api = ctypes.WinDLL("iphlpapi.dll")
        octets = socket.inet_aton(ip)
        index = wintypes.DWORD(0)
        if api.GetBestInterface(wintypes.DWORD(int.from_bytes(octets, "little")), ctypes.byref(index)) != 0:
            return None, ""
        rang = MIB_IPNET_ROW2()
        rang.Address.family = socket.AF_INET
        rang.Address.addr = (ctypes.c_ubyte * 4)(*octets)
        rang.InterfaceIndex = index.value
        code = api.ResolveIpNetEntry2(ctypes.byref(rang), None)
    except (OSError, AttributeError, ValueError):
        return None, ""
    if code == 0:
        n = min(int(rang.PhysicalAddressLength), 6)
        mac = ":".join(f"{b:02X}" for b in bytes(rang.PhysicalAddress)[:n]) if n == 6 else ""
        return True, mac
    return (False if code in ERREURS_ABSENT else None), ""


def _relancer(ips: list):
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        for ip in ips:
            try:
                s.sendto(b"", (ip, 9))
            except OSError:
                pass
    finally:
        s.close()


def _resoudre(ip: str):
    if os.name != "nt":
        return None, ""
    return _resoudre_windows(ip)


def verifier_presence(presents: list, resoudre=None) -> list:
    """Garde seulement les appareils qui répondent maintenant. Si la vérification est impossible sur ce PC
    (refusée, ancienne version de Windows), la liste de la table est gardée telle quelle."""
    resoudre = resoudre or _resoudre
    if not presents:
        return presents
    reponses = _demander_a_tous(lambda p: resoudre(p["ip"]), presents)
    if reponses is None or all(r[0] is None for r in reponses):
        return presents
    sortie = []
    for p, (ok, mac) in zip(presents, reponses):
        if ok is False:
            continue
        if ok and mac and mac != p["mac"] and ordinaire(p["ip"], mac):
            p = {**p, "mac": mac}                 # l'adresse a changé de mains depuis (nouvelle adresse privée)
        sortie.append(p)
    vus, uniques = set(), []
    for p in sortie:
        if p["mac"] not in vus:
            vus.add(p["mac"])
            uniques.append(p)
    return uniques


# ------------------------------------------------------------------ analyse du réseau
def _ip_locale() -> str:
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("192.0.2.1", 9))          # adresse de documentation : rien n'est envoyé, on lit juste la route
        return s.getsockname()[0]
    finally:
        s.close()


def _mac_locale(ip: str) -> str:
    try:
        import psutil
        for nom, adresses in psutil.net_if_addrs().items():
            if any(x.family == socket.AF_INET and x.address == ip for x in adresses):
                for x in adresses:
                    if re.match(r"^([0-9A-Fa-f]{2}[-:]){5}[0-9A-Fa-f]{2}$", str(x.address)):
                        return _mac(x.address)
    except Exception:
        pass
    return ""


def analyser_routes(texte: str, ip_moi: str) -> str:
    """Passerelle par défaut : `route print -4 0.0.0.0` (Windows, toute langue) ou /proc/net/route (Linux)."""
    for ligne in str(texte or "").splitlines():
        m = re.match(r"^\s*0\.0\.0\.0\s+0\.0\.0\.0\s+(\d{1,3}(?:\.\d{1,3}){3})\s+(\d{1,3}(?:\.\d{1,3}){3})", ligne)
        if m and m.group(2) == ip_moi:
            return m.group(1)
        c = ligne.split()
        if len(c) > 2 and c[1] == "00000000" and re.match(r"^[0-9A-F]{8}$", c[2], re.I) and c[2] != "00000000":
            return socket.inet_ntoa(bytes.fromhex(c[2])[::-1])
    return ""


def _routes() -> str:
    if os.name == "nt":
        r = subprocess.run(["route", "print", "-4", "0.0.0.0"], capture_output=True, timeout=20,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return r.stdout.decode("cp850", errors="replace")
    with open("/proc/net/route", encoding="utf-8") as f:
        return f.read()


def _box(ip_moi: str) -> str:
    """Adresse matérielle de la box (passerelle) : l'empreinte du réseau. Un seul paquet, vers la box seulement."""
    ip = analyser_routes(_routes(), ip_moi)
    if not ip:
        return ""
    for essai in range(2):
        mac = next((a["mac"] for a in analyser_arp(_table_arp()) if a["ip"] == ip), "")
        if mac or essai:
            return mac
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            s.sendto(b"", (ip, 9))
        except OSError:
            pass
        finally:
            s.close()
        time.sleep(.4)
    return ""


def _sonder(reseau: ipaddress.IPv4Network, ip_moi: str):
    """Un datagramme vide vers chaque adresse : de quoi remplir la table ARP de Windows."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.setblocking(False)
    try:
        for h in reseau.hosts():
            if str(h) != ip_moi:
                try:
                    s.sendto(b"", (str(h), 9))
                except OSError:
                    pass
    finally:
        s.close()


def _table_arp() -> str:
    if os.name == "nt":
        r = subprocess.run(["arp", "-a"], capture_output=True, timeout=20, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return r.stdout.decode("cp850", errors="replace")
    with open("/proc/net/arp", encoding="utf-8") as f:
        return f.read()


def _nom(ip: str) -> str:
    try:
        nom = socket.gethostbyaddr(ip)[0]
    except (OSError, UnicodeError):
        return ""
    nom = re.sub(r"\.(lan|home|local|localdomain|box|bbox\.lan)$", "", nom, flags=re.I)
    return "" if re.match(r"^\d{1,3}(\.\d{1,3}){3}$", nom) else nom[:40]


QUESTION_MAISON = ("Avant d'analyser : es-tu chez toi, sur le Wi-Fi de ta propre box ? Je n'analyse que chez toi "
                   "(jamais au lycée, au travail ou ailleurs). Si oui, dis « je suis chez moi » ou touche « Oui, je suis chez moi ».")


def scanner(alerter: bool = True, demande: bool = False, confirme: bool = False) -> dict:
    """Analyse le réseau de la MAISON (2 à 5 s) et met reseau.json à jour. Renvoie la liste prête à afficher.
    `demande` : c'est toi qui le demandes (voix, bouton, IA). `confirme` : tu as dit être chez toi. Sans cette
    confirmation, jamais de toute première analyse : HAPPY ne peut pas savoir seul si le réseau est le tien."""
    if not accredite():
        _etat["message"] = VERROU if demande else ""
        return liste()
    if _etat["en_cours"]:
        return liste()
    _etat["en_cours"] = True
    try:
        ip_moi = _ip_locale()
        reseau = ipaddress.ip_network(ip_moi + "/24", strict=False)
        if not ipaddress.ip_address(ip_moi).is_private:
            _etat.update(message="Pas de réseau local détecté.", ailleurs=True)
            return liste()
        base0 = _outils()._lire(FICHIER, {})
        base0 = base0 if isinstance(base0, dict) else {}
        maison, box = str(base0.get("box") or ""), _box(ip_moi)
        chez_moi = bool(base0.get("chez_moi"))
        if confirme:
            _session["chez_moi_t"] = time.time()
        if (demande or not chez_moi) and not chez_moi_confirme():   # à chaque ouverture du mode réseau : « es-tu chez toi ? »
            _etat.update(ailleurs=False, message=QUESTION_MAISON if demande else "")
            return liste()
        if chez_moi and maison and box != maison:
            _etat.update(ailleurs=True, message="Tu n'es pas sur le réseau de ta maison : je n'analyse que chez toi "
                                                "(ni au lycée, ni au travail, ni ailleurs).")
            return liste()
        # confirmé sur un autre réseau que celui d'une liste jamais confirmée : cette ancienne liste n'était pas la maison
        repartir = not chez_moi and bool(maison) and box != maison
        _etat["ailleurs"] = False
        _sonder(reseau, ip_moi)
        time.sleep(1.5)
        presents = analyser_arp(_table_arp(), str(reseau))
        if not chez_moi and len(presents) > MAX_MAISON:
            _etat.update(ailleurs=True, message=f"Ce réseau compte {len(presents)} appareils : ce n'est pas une maison "
                                                "(lycée, entreprise ?). Je ne le surveille pas et je n'ai rien enregistré.")
            return liste()
        verifies = verifier_presence(presents)              # un appareil parti n'est plus compté présent
        if verifies is presents and os.name == "nt" and presents:
            # vérification directe refusée sur ce PC : on relance chacun, et on laisse à Windows le temps (≈ 9 s)
            # de constater qu'un appareil parti ne répond plus ; il disparaît alors de sa table
            _relancer([p["ip"] for p in presents])
            time.sleep(9.0)
            encore = {(a["ip"], a["mac"]) for a in analyser_arp(_table_arp(), str(reseau))}
            verifies = [p for p in presents if (p["ip"], p["mac"]) in encore]
        presents = verifies
        if _FIN.is_set():
            return liste()
        with ThreadPoolExecutor(max_workers=16) as pool:
            upnp = pool.submit(_ssdp, str(reseau))                  # en parallèle des questions à chaque appareil
            services = pool.submit(_bonjour, str(reseau))
            box_liste = pool.submit(hotes_bbox)
            ips = [p["ip"] for p in presents]
            for p, nom, ident in zip(presents, pool.map(_nom, ips), pool.map(identifier, ips)):
                p["nom_box"], p["ident"] = nom, ident
            try:
                upnp = upnp.result(timeout=15)
            except Exception:
                upnp = {}
            try:
                services = services.result(timeout=15)
            except Exception:
                services = {}
            try:
                box_liste = box_liste.result(timeout=20)
            except Exception:
                box_liste = {}
        for p in presents:
            if services.get(p["ip"]):
                p["ident"]["bonjour"] = services[p["ip"]]           # le nom choisi par la personne passe avant le nom d'hôte
            an = annonce(p["mac"], p["ip"])                          # ce qu'il a annoncé en se connectant
            if an.get("nom"):
                p["ident"].setdefault("annonce", an["nom"])
            if an.get("systeme"):
                p["ident"]["systeme"] = an["systeme"]
            b = box_liste.get(p["mac"]) or {}
            if b.get("nom"):
                p["ident"]["box_api"] = b["nom"]
            if b.get("lien"):
                p["lien"] = b["lien"]
            if b.get("type") and not p["ident"].get("systeme"):
                p["ident"]["systeme"] = b["type"]
        for p in presents:
            p["nom_auto"], p["detail"] = choisir_nom(p.pop("nom_box"), p.pop("ident"), upnp.get(p["ip"]))
        moi = {"ip": ip_moi, "mac": _mac_locale(ip_moi) or "MOI", "moi": True, "nom_auto": socket.gethostname()[:40]}
        O = _outils()
        with _verrou:
            base = O._lire(FICHIER, {})
            base = base if isinstance(base, dict) else {}
            if repartir:
                base = {k: v for k, v in base.items() if k == "coupures"}
            premiere = not base.get("depart")
            if box and not base.get("box"):
                base["box"] = box                         # empreinte du réseau de la maison
            base["chez_moi"] = True
            nouveaux = fusionner(base, presents, time.time(), moi)
            O._ecrire(FICHIER, base)
        _etat["dernier"] = time.time()
        demarrer_ecoute()
        n = sum(1 for a in base["appareils"].values() if a.get("present"))
        _etat["message"] = (f"Première analyse : {n} appareils, considérés comme les tiens." if premiere
                            else f"{n} appareils connectés.")
        if alerter:
            for a in nouveaux:
                _signaler(a)
        return liste()
    except Exception as e:
        _core.logger.exception("Analyse du réseau impossible.")
        _etat["message"] = f"Analyse impossible ({str(e)[:100]})."
        return liste()
    finally:
        _etat["en_cours"] = False


def _interface(**donnees):
    """Prévient l'interface du PC (écran « Réseau de la maison ») : ouvrir, ou rafraîchir après une alerte."""
    try:
        _core.evenement_interface("reseau", **donnees)
    except Exception:
        pass


def _signaler(a: dict):
    texte = (f"📶 Nouvel appareil sur ton réseau : {libelle(a)}. Si ce n'est pas un de tes appareils ou un invité, "
             "change le mot de passe du Wi-Fi sur ta box.")
    try:
        _core.pousser_alerte(texte)
        _core.notifier(texte.lstrip("📶 "))
    except Exception:
        _core.logger.exception("Alerte réseau non envoyée.")
    _interface(alerte=libelle(a), mac=a["mac"])


def liste() -> dict:
    base = _outils()._lire(FICHIER, {})
    appareils = list((base.get("appareils") or {}).values()) if isinstance(base, dict) else []
    appareils.sort(key=lambda a: (not a.get("moi"), not a.get("present"), a.get("connu", True), libelle(a).lower()))
    chez_moi = isinstance(base, dict) and bool(base.get("chez_moi"))
    if not accredite():                                   # verrouillé : on ne montre rien des appareils
        profil_c, raison_c = createur()
        return {"ok": True, "verrouille": True, "createur": bool(profil_c), "raison_createur": raison_c, "hello": None,
                "actif": bool(_core.CONFIG.get("reseau_actif", True)), "dernier": 0,
                "connexion": connexion(), "message": _etat["message"] or VERROU, "en_cours": False, "ailleurs": False,
                "confirmer": False, "appareils": []}
    return {"verrouille": False, "ok": True, "actif": bool(_core.CONFIG.get("reseau_actif", True)), "dernier": _etat["dernier"], "connexion": connexion(),
            "message": _etat["message"], "en_cours": _etat["en_cours"], "ailleurs": _etat["ailleurs"], "confirmer": not chez_moi_confirme(), "hello": _session["hello"],
            "bbox": etat_bbox(),
            "appareils": [{"mac": a["mac"], "ip": a.get("ip", ""), "nom": libelle(a),
                           "present": bool(a.get("present")) and chez_moi and not _etat["ailleurs"],
                           "connu": bool(a.get("connu")), "moi": bool(a.get("moi")), "privee": bool(a.get("privee")),
                           "detail": str(a.get("detail") or ""), "lien": str(a.get("lien") or ""), "dernier": a.get("dernier", 0)} for a in appareils]}


def nommer(mac: str, nom: str = "", connu: bool = True) -> dict:
    """Depuis le téléphone : « c'est à moi » (avec un nom facultatif) ou « inconnu »."""
    if not accredite():
        return {**liste(), "ok": False}
    mac = _mac(str(mac or ""))[:17]
    nom = re.sub(r"[\r\n\t]", " ", str(nom or "")).strip()[:40]
    with _verrou:
        O = _outils()
        base = O._lire(FICHIER, {})
        a = (base.get("appareils") or {}).get(mac) if isinstance(base, dict) else None
        if a is None:
            return {**liste(), "ok": False, "message": "Appareil introuvable."}
        a["connu"] = bool(connu)
        if nom:
            a["nom"] = nom
        O._ecrire(FICHIER, base)
    return {**liste(), "message": f"« {libelle(a)} » : {'un de tes appareils' if connu else 'marqué inconnu'}."}


def oublier(mac: str) -> dict:
    if not accredite():
        return {**liste(), "ok": False}
    mac = _mac(str(mac or ""))[:17]
    with _verrou:
        O = _outils()
        base = O._lire(FICHIER, {})
        if isinstance(base, dict) and (base.get("appareils") or {}).pop(mac, None) is not None:
            O._ecrire(FICHIER, base)
            return {**liste(), "message": "Appareil oublié : s'il revient, je te préviendrai."}
    return {**liste(), "ok": False, "message": "Appareil introuvable."}


def effacer() -> dict:
    """« Ce n'est pas chez moi » : HAPPY oublie ce réseau et tous ses appareils (les coupures de ce PC restent)."""
    with _verrou:
        O = _outils()
        base = O._lire(FICHIER, {})
        base = base if isinstance(base, dict) else {}
        O._ecrire(FICHIER, {k: v for k, v in base.items() if k == "coupures"})
    _etat.update(dernier=0.0, ailleurs=False,
                 message="Liste effacée : je ne garde plus rien de ce réseau. Chez toi, relance une analyse.")
    return liste()


def resume(d: dict = None) -> str:
    d = d or liste()
    if d.get("verrouille"):
        return d.get("message") or VERROU
    if d.get("confirmer") and not d.get("appareils"):
        return d.get("message") or QUESTION_MAISON
    if d.get("ailleurs"):
        return d.get("message") or "Tu n'es pas sur le réseau de ta maison."
    presents = [a for a in d["appareils"] if a["present"]]
    if not presents:
        return d.get("message") or "Je n'ai encore trouvé aucun appareil. Dis « analyse le réseau »."
    inconnus = [a for a in presents if not a["connu"]]
    noms = ", ".join(a["nom"] for a in presents if a["connu"])[:300]
    texte = f"{len(presents)} appareil{'s' if len(presents) > 1 else ''} connecté{'s' if len(presents) > 1 else ''} : {noms}."
    if inconnus:
        texte += (f" Dont {len(inconnus)} inconnu{'s' if len(inconnus) > 1 else ''} : " + ", ".join(a["nom"] for a in inconnus)
                  + ". Sur le téléphone, touche-les pour dire s'ils sont à toi.")
    return texte


# ------------------------------------------------------------------ à la voix (sans IA)
_RE_MONTRE = re.compile(r"^(?:montre|affiche|ouvre)[- ]?(?:moi )?(?:le |mon |la carte du )?(?:reseau|wifi)(?: de la maison)?$")
_RE_QUI = re.compile(r"^(?:qui est (?:connecte|branche|sur)|qu'est[- ]ce qui est connecte|quels? (?:sont les )?appareils? (?:sont )?(?:connectes?|sur)|"
                     r"combien (?:d'appareils|de personnes|d'appareils sont) (?:sont )?(?:connectes?|sur)|"
                     r"(?:liste|montre|donne)[- ]?(?:moi )?les appareils (?:connectes|du reseau|du wifi|sur)|(?:analyse|scanne|verifie) (?:le|mon) (?:reseau|wifi))")
_RE_CNX = re.compile(r"^(?:comment va (?:ma|la) connexion|(?:ma|la) connexion (?:marche|fonctionne|va bien|est lente)|internet (?:marche|fonctionne|est lent|rame)|"
                     r"(?:est-ce que|est ce que) (?:internet|la connexion|le wifi) (?:marche|fonctionne)|teste (?:ma|la) connexion|"
                     r"(?:quel est (?:mon|le) )?ping|(?:quel est )?(?:mon|le) debit|(?:il y a eu|y a-t-il eu|combien de) coupures?.*)$")
_RE_APPLIS = re.compile(r"^(?:quelles?|qu'est-ce qui|qui) (?:applis?|applications?|programmes?|logiciels?)? ?(?:utilisent?|consomment?|prennent?|mangent?) (?:internet|ma connexion|le reseau|la bande passante|le debit)$"
                        r"|^qu'est-ce qui (?:utilise|consomme|prend|mange) (?:internet|ma connexion|le reseau|la bande passante|le debit)$")
_RE_CHEZ = re.compile(r"^(?:oui,? )?(?:je suis|on est) (?:bien )?(?:chez moi|a la maison)(?:,? analyse (?:le|mon) (?:reseau|wifi))?$")
_RE_EFFACE = re.compile(r"^(?:ce n'est pas|c'est pas) (?:chez moi|mon reseau|ma maison)$|^(?:efface|oublie) (?:ce|le) reseau$"
                        r"|^efface la liste (?:du reseau|des appareils)$")
_RE_DEVERROU = re.compile(r"^(deverrouill|verrouill)e(?:r)? (?:l'analyse du |l'analyse de mon |le moniteur du |le )?(?:reseau|wifi)$")
_RE_ACTIF = re.compile(r"^(active|desactive|coupe|arrete|lance)(?:r)? la surveillance du (?:reseau|wifi)$")


def traiter_reflexe(t: str, original: str = ""):
    n = re.sub(r"^(?:(?:hey |dis |ok )?happy[ ,]+)", "", _n(original or t)).strip(" ?!.")
    if not accredite():                                   # invisible : seule la connexion de ce PC répond
        if _RE_CNX.match(n) or _RE_APPLIS.match(n):
            return _connexion_seule(n)
        if _RE_DEVERROU.match(n) and _RE_DEVERROU.match(n).group(1) == "deverrouill" and createur()[0]:
            r = deverrouiller()                           # PC du créateur seulement (clé présente)
            _interface(maj=True)
            return r["message"] if not r.get("ok", True) else _etat["message"] + " Dis « qui est connecté au Wi-Fi ? »."
        return None
    m = _RE_DEVERROU.match(n)
    if m and m.group(1) == "verrouill":
        r = verrouiller()
        _interface(maj=True)
        return r["message"]
    if m:
        _interface(ouvrir=True)
        r = deverrouiller()
        _interface(maj=True)
        return r["message"] if not r.get("ok", True) else _etat["message"] + " Dis « qui est connecté au Wi-Fi ? »."
    if _RE_MONTRE.match(n):
        _interface(ouvrir=True)
        threading.Thread(target=scanner, kwargs={"demande": True}, daemon=True, name="happy-reseau-scan").start()
        return "Voici ton réseau. J'analyse les appareils connectés."
    if _RE_CHEZ.match(n) and accredite() and not chez_moi_confirme():
        r = resume(scanner(alerter=True, demande=True, confirme=True))
        _interface(ouvrir=True)
        return r
    if _RE_EFFACE.match(n):
        r = effacer()
        _interface(ouvrir=False, maj=True)
        return r["message"]
    if _RE_QUI.match(n):
        r = resume(scanner(alerter=True, demande=True))
        _interface(ouvrir=True)
        return r
    if _RE_CNX.match(n) or _RE_APPLIS.match(n):
        return _connexion_seule(n)
    m = _RE_ACTIF.match(n)
    if m:
        actif = m.group(1) in ("active", "lance")
        _core.CONFIG["reseau_actif"] = actif
        _core.sauvegarder_config()
        return ("Surveillance du réseau activée : je te préviens si un appareil inconnu se connecte."
                if actif else "Surveillance du réseau désactivée.")
    return None


def _connexion_seule(n: str) -> str:
    if _RE_APPLIS.match(n):
        return resume_applis()
    if not _cnx["t_ping"]:
        try:
            _mesurer_debit(time.time()); _mesurer_ping(time.time())
        except Exception:
            pass
    return resume_connexion()


def repondre(texte: str):
    """Intercepteur de questions (téléphone, Telegram) : même réponse immédiate, sauf le déverrouillage (devant le PC)."""
    m = _RE_DEVERROU.match(re.sub(r"^(?:(?:hey |dis |ok )?happy[ ,]+)", "", _n(texte)).strip(" ?!."))
    if m and m.group(1) == "deverrouill" and not accredite():
        return None                                       # rien ne trahit la fonction depuis le téléphone
    if m and m.group(1) == "deverrouill":
        return ("L'analyse du réseau s'ouvre devant le PC, par la reconnaissance de ton visage et Windows Hello : "
                "pas depuis le téléphone ni par message.")
    return traiter_reflexe(texte, texte)


def appareils_reseau() -> str:
    if not accredite():
        return "Je ne peux pas faire ça."
    return resume(scanner(alerter=True, demande=True))


# ------------------------------------------------------------------ surveillance en fond
def _boucle(arret: threading.Event):
    arret.wait(90)                                        # laisse HAPPY démarrer
    while not arret.is_set():
        if _core.CONFIG.get("reseau_actif", True):
            scanner(alerter=True)
        arret.wait(max(3, int(_core.CONFIG.get("reseau_minutes", 10) or 10)) * 60)


# ================================================================== trafic du PC et qualité de la connexion
# Seulement des mesures RÉELLES, prises sur CE PC : le débit de sa carte réseau (psutil), les applis qui ont des
# connexions ouvertes (psutil, sans droits administrateur), le temps de réponse de la box (ping) et d'Internet
# (ouverture d'une connexion vers 1.1.1.1 ou 9.9.9.9, port 443, sans rien envoyer). Le trafic des AUTRES appareils
# n'est pas visible d'ici, et HAPPY ne l'intercepte pas.
# Windows ne donne pas le débit PAR appli sans pilote spécial : par appli, on montre le nombre de connexions.
from collections import deque

_cnx = {"box_ms": None, "net_ms": None, "box_ok": None, "net_ok": None, "box_ip": "", "debit": (0.0, 0.0), "io": None,
        "vite": deque(maxlen=90), "lent": deque(maxlen=120), "echecs": 0, "coupure": None, "t_ping": 0.0}
SITES_TEST = (("1.1.1.1", 443), ("9.9.9.9", 443), ("www.google.com", 443))      # le dernier : certains réseaux (lycée…) bloquent les deux premiers
PAS_DEBIT, PAS_PING, MAX_COUPURES = 2.0, 30.0, 60
PAS_DOUTE, VEILLE_S = 8.0, 60.0          # après un premier échec, on revérifie vite ; au-delà d'une minute sans mesure, le PC dormait


def latence_ping(texte: str):
    """Temps de réponse lu dans la sortie de `ping` (Windows en français ou en anglais, Linux) ; None si perdu."""
    m = re.search(r"(?:temps|time)\s*([=<])\s*(\d+(?:[.,]\d+)?)\s*ms", str(texte or ""), re.I)
    if not m:
        return None
    v = float(m.group(2).replace(",", "."))
    return 0.5 if m.group(1) == "<" else round(v, 1)


def _ping_box(ip: str):
    if not ip:
        return None
    cmd = ["ping", "-n", "1", "-w", "1000", ip] if os.name == "nt" else ["ping", "-c", "1", "-W", "1", ip]
    try:
        r = subprocess.run(cmd, capture_output=True, timeout=5, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return latence_ping(r.stdout.decode("cp850" if os.name == "nt" else "utf-8", errors="replace"))
    except (OSError, subprocess.SubprocessError):
        return None


def _ping_internet():
    for hote in SITES_TEST:
        t = time.perf_counter()
        try:
            socket.create_connection(hote, timeout=2).close()
            return round((time.perf_counter() - t) * 1000, 1)
        except OSError:
            continue
    return None


def suivre_coupure(etat: dict, box_ok: bool, net_ok: bool, t: float):
    """Journal des coupures (fonction pure, testée) : une coupure commence au 2e échec de suite (une dizaine de secondes),
    finit au premier succès. Renvoie la coupure terminée ({debut, fin, duree_s, cause}) ou None."""
    if net_ok:
        c, etat["coupure"], etat["echecs"] = etat.get("coupure"), None, 0
        if c:
            return {"debut": c["debut"], "fin": t, "duree_s": int(t - c["debut"]), "cause": c["cause"]}
        return None
    etat["echecs"] = etat.get("echecs", 0) + 1
    if etat.get("echecs_debut") is None or etat["echecs"] == 1:
        etat["echecs_debut"] = t
    if etat["echecs"] >= 2 and not etat.get("coupure"):
        etat["coupure"] = {"debut": etat["echecs_debut"], "cause": "box" if not box_ok else "internet"}
    elif etat.get("coupure") and not box_ok:
        etat["coupure"]["cause"] = "box"
    return None


def applis_connectees(connexions: list, noms: dict) -> list:
    """[(pid, ip distante, état)] -> [{nom, internet, local}] : combien de connexions ouvertes chaque appli a,
    vers Internet et vers la maison (fonction pure, testée)."""
    par = {}
    for pid, ip, statut in connexions:
        if not ip or statut not in ("ESTABLISHED", "SYN_SENT"):
            continue
        try:
            a = ipaddress.ip_address(ip)
        except ValueError:
            continue
        if a.is_loopback or a.is_unspecified:
            continue
        nom = re.sub(r"\.exe$", "", str(noms.get(pid) or "Système"), flags=re.I)
        d = par.setdefault(nom, {"nom": nom, "internet": 0, "local": 0})
        d["local" if a.is_private or a.is_link_local else "internet"] += 1
    return sorted(par.values(), key=lambda d: (-(d["internet"] + d["local"]), d["nom"].lower()))


def liens_locaux(connexions: list, noms: dict, ip_moi: str = "") -> dict:
    """[(pid, ip distante, état)] -> {ip locale: [applis]} : les VRAIES connexions de CE PC vers d'autres appareils de
    la maison (partage de fichiers, imprimante, Chromecast, appli compagnon…). Les connexions entre deux AUTRES
    appareils ne passent pas par ce PC : elles ne sont pas visibles d'ici, et HAPPY ne les intercepte pas."""
    sortie = {}
    for pid, ip, statut in connexions:
        if not ip or statut not in ("ESTABLISHED", "SYN_SENT") or ip == ip_moi:
            continue
        try:
            a = ipaddress.ip_address(ip)
        except ValueError:
            continue
        if a.is_loopback or not (a.is_private or a.is_link_local) or a.version != 4:
            continue
        nom = re.sub(r"\.exe$", "", str(noms.get(pid) or "Système"), flags=re.I)
        l = sortie.setdefault(ip, [])
        if nom not in l:
            l.append(nom)
    return sortie


def _connexions_psutil():
    import psutil
    brut = psutil.net_connections(kind="inet")
    noms = {}
    for pid in {c.pid for c in brut if c.pid}:
        try:
            noms[pid] = psutil.Process(pid).name()
        except Exception:
            noms[pid] = f"Appli {pid}"
    return [(c.pid, c.raddr.ip if c.raddr else "", c.status) for c in brut], noms


def liens() -> dict:
    try:
        cnx, noms = _connexions_psutil()
        return liens_locaux(cnx, noms, _ip_locale())
    except Exception:
        return {}


def applis() -> list:
    try:
        import psutil
        brut = psutil.net_connections(kind="inet")
        pids = {c.pid for c in brut if c.pid}
        noms = {}
        for pid in pids:
            try:
                noms[pid] = psutil.Process(pid).name()
            except Exception:
                noms[pid] = f"Appli {pid}"
        return applis_connectees([(c.pid, c.raddr.ip if c.raddr else "", c.status) for c in brut], noms)[:12]
    except Exception:
        return []


def _mesurer_debit(t: float):
    try:
        import psutil
        io = psutil.net_io_counters()
    except Exception:
        return
    avant = _cnx["io"]
    _cnx["io"] = (t, io.bytes_recv, io.bytes_sent)
    if avant and t > avant[0]:
        dt = t - avant[0]
        _cnx["debit"] = (max(0.0, (io.bytes_recv - avant[1]) / dt), max(0.0, (io.bytes_sent - avant[2]) / dt))
        _cnx["vite"].append((round(t, 1), round(_cnx["debit"][0]), round(_cnx["debit"][1])))


def _mesurer_ping(t: float):
    try:
        ip_moi = _ip_locale()
        _cnx["box_ip"] = analyser_routes(_routes(), ip_moi) or _cnx["box_ip"]
    except Exception:
        pass
    box, net = _ping_box(_cnx["box_ip"]), _ping_internet()
    _cnx.update(box_ms=box, net_ms=net, box_ok=box is not None, net_ok=net is not None, t_ping=t)
    _cnx["lent"].append((round(t), box, net))
    if net is not None:
        _cnx["vu"] = True
    finie = suivre_coupure(_cnx, box is not None, net is not None, t)
    if finie:
        _noter_coupure(finie)
    _annoncer_coupure(finie)


def _annoncer_coupure(finie):
    """Dit une fois qu'Internet est coupé, puis une fois qu'il est revenu. Jamais si Internet n'a pas encore marché depuis le
    démarrage de HAPPY : un réseau qui bloque nos mesures n'est pas une coupure."""
    c = _cnx.get("coupure")
    if c and _cnx.get("vu") and not _cnx.get("annoncee"):
        _cnx["annoncee"] = True
        texte = ("Internet est coupé : ta box ne répond plus. Vérifie le Wi-Fi ou la box, je te préviens quand ça revient." if c["cause"] == "box"
                 else "Internet est coupé : ta box répond, mais pas la ligne. Je te préviens quand ça revient.")
    elif finie and _cnx.get("annoncee"):
        _cnx["annoncee"] = False
        texte = f"Internet est revenu, après {_duree_txt(finie['duree_s'])} de coupure."
    else:
        return
    try:
        _core._alerter(texte)
    except Exception:
        _core.logger.exception("Alerte de connexion non envoyée.")
    _interface(coupure=True)


def _noter_coupure(c: dict):
    O = _outils()
    with _verrou:
        base = O._lire(FICHIER, {})
        base = base if isinstance(base, dict) else {}
        base["coupures"] = (base.get("coupures") or [])[-(MAX_COUPURES - 1):] + [c]
        O._ecrire(FICHIER, base)
    if c["duree_s"] >= 120:
        _interface(coupure=True)


def coupures_du_jour(coupures: list, maintenant: float) -> list:
    debut = datetime.datetime.fromtimestamp(maintenant).replace(hour=0, minute=0, second=0, microsecond=0).timestamp()
    return [c for c in coupures if c.get("fin", 0) >= debut]


def _duree_txt(s: int) -> str:
    return f"{s // 3600} h {s % 3600 // 60:02d}" if s >= 3600 else f"{max(1, round(s / 60))} min"


def connexion() -> dict:
    base = _outils()._lire(FICHIER, {})
    coupures = (base.get("coupures") or []) if isinstance(base, dict) else []
    jour = coupures_du_jour(coupures, time.time())
    c = _cnx.get("coupure")
    return {"box_ms": _cnx["box_ms"], "net_ms": _cnx["net_ms"], "box_ok": _cnx["box_ok"], "net_ok": _cnx["net_ok"],
            "mesure": _cnx["t_ping"], "descendant": round(_cnx["debit"][0]), "montant": round(_cnx["debit"][1]),
            "debits": list(_cnx["vite"]), "latences": list(_cnx["lent"]),
            "coupure_en_cours": ({"debut": c["debut"], "cause": c["cause"]} if c else None),
            "coupures_jour": [{"debut": x["debut"], "duree_s": x["duree_s"], "cause": x["cause"]} for x in jour][-10:],
            "coupures_jour_s": sum(x["duree_s"] for x in jour)}


def _octets(v: float) -> str:
    for u, d in (("Go/s", 1e9), ("Mo/s", 1e6), ("ko/s", 1e3)):
        if v >= d:
            return f"{v / d:.1f}".replace(".", ",") + " " + u
    return f"{int(v)} o/s"


def resume_connexion(c: dict = None) -> str:
    c = c or connexion()
    if not c["mesure"]:
        return "Je mesure ta connexion depuis moins d'une minute : redemande-moi dans un instant."
    if c["coupure_en_cours"]:
        texte = ("Pas d'Internet : ta box ne répond pas (Wi-Fi ou box en panne)." if c["coupure_en_cours"]["cause"] == "box"
                 else "Pas d'Internet : ta box répond, c'est la ligne qui est coupée.")
    elif not c["net_ok"]:
        texte = "Internet ne répond pas à l'instant, je revérifie dans 30 secondes."
    else:
        lent = c["net_ms"] > 150
        texte = f"Internet répond en {c['net_ms']:.0f} ms" + (" : c'est lent" if lent else "") + \
                (f", ta box en {c['box_ms']:.0f} ms" if c["box_ms"] is not None else "") + "."
    texte += f" Débit du PC : {_octets(c['descendant'])} en réception, {_octets(c['montant'])} en envoi."
    n = len(c["coupures_jour"])
    texte += (f" {n} coupure{'s' if n > 1 else ''} aujourd'hui ({_duree_txt(c['coupures_jour_s'])} au total)." if n
              else " Aucune coupure aujourd'hui.")
    return texte


def resume_applis(l: list = None) -> str:
    l = applis() if l is None else l
    net = [a for a in l if a["internet"]]
    if not net:
        return "Aucune appli de ce PC n'a de connexion ouverte vers Internet en ce moment."
    return "Applis connectées à Internet : " + ", ".join(f"{a['nom']} ({a['internet']})" for a in net[:6]) + \
           ". Le nombre entre parenthèses, ce sont les connexions ouvertes : Windows ne donne pas le débit par appli."


def _boucle_connexion(arret: threading.Event):
    dernier = time.time()
    while not arret.is_set():
        t = time.time()
        if t - dernier > VEILLE_S:                      # réveil du PC : le Wi-Fi met quelques secondes à revenir, ce n'est pas une coupure
            _cnx.update(echecs=0, t_ping=t)
        dernier = t
        _mesurer_debit(t)
        if t - _cnx["t_ping"] >= (PAS_DOUTE if _cnx["echecs"] == 1 else PAS_PING):
            try:
                _mesurer_ping(t)
            except Exception:
                _core.logger.exception("Mesure de la connexion impossible.")
        arret.wait(PAS_DEBIT)


def etat() -> dict:
    return liste() if accredite() else {"dispo": False}


def regler(cle: str, valeur=None) -> dict:
    """Écran du PC (POST /api/reseau, action « regler ») : analyser, nommer, oublier, activer."""
    v = valeur if isinstance(valeur, dict) else {}
    if cle == "deverrouiller" and createur()[0]:          # « Me reconnaître » : PC du créateur seulement
        return deverrouiller()
    if not accredite():
        return {"dispo": False}
    if cle == "ouvrir":                                   # l'écran Réseau s'ouvre : on redemandera « es-tu chez toi ? »
        _session["chez_moi_t"] = 0.0
        return liste()
    if cle == "deverrouiller":                            # écran du PC seulement (serveur local 127.0.0.1)
        return deverrouiller()
    if cle == "verrouiller":
        return verrouiller()
    if cle == "bbox":
        return {**liste(), "bbox": bbox_relier(v.get("mdp", ""))}
    if cle == "bbox_oublier":
        return {**liste(), "bbox": bbox_oublier()}
    if cle == "scanner":
        return scanner(alerter=True, demande=True)
    if cle == "confirmer":
        return scanner(alerter=True, demande=True, confirme=True)
    if cle == "effacer":
        return effacer()
    if cle == "trafic":
        return {**liste(), "applis": applis(), "liens": liens()}
    if cle == "nommer":
        return nommer(v.get("mac", ""), v.get("nom", ""), v.get("connu") is not False)
    if cle == "oublier":
        return oublier(v.get("mac", "") if v else str(valeur or ""))
    if cle == "actif":
        _core.CONFIG["reseau_actif"] = bool(valeur)
        _core.sauvegarder_config()
        return {**liste(), "message": "Surveillance activée." if valeur else "Surveillance désactivée."}
    return {**liste(), "ok": False, "message": "Réglage inconnu."}


def enregistrer(core):
    global _core
    _core = core
    core.MODULES.append(sys.modules[__name__])
    core.INTERCEPTEURS_QUESTION.append(repondre)
    for cle, val in (("reseau_actif", True), ("reseau_minutes", 10)):
        core.CONFIG.setdefault(cle, val)
    if not (os.environ.get("JARVIS_TEST") or os.environ.get("JARVIS_SANS_RESEAU_LOCAL")):
        threading.Thread(target=_boucle, args=(_FIN,), daemon=True, name="happy-reseau").start()
        threading.Thread(target=_boucle_connexion, args=(_FIN,), daemon=True, name="happy-connexion").start()
    core.CONFIG.pop("reseau_accreditation", None)          # ancienne accréditation gardée sur le disque : plus utilisée
    nom = "appareils_reseau"
    if createur()[0] and nom not in {t["function"]["name"] for t in core.TOOLS}:   # outil déclaré chez le créateur seulement
        core.OUTILS_DISPONIBLES[nom] = appareils_reseau
        core.TOOLS.append({"type": "function", "function": {
            "name": nom, "description": "Liste les appareils connectés au réseau local de la maison (Wi-Fi, box) et signale les inconnus.",
            "parameters": {"type": "object", "properties": {}, "required": []}}})
        if isinstance(getattr(core, "OUTILS_DISTANT", None), set):
            core.OUTILS_DISTANT.add(nom)
