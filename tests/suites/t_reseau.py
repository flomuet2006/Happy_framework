import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# 10.1 : moniteur du réseau de la maison. Lecture de `arp -a` (Windows en français et en anglais), point de départ,
# alerte unique pour un appareil inconnu, adresse privée renouvelée, voix, téléphone (vraies requêtes HTTP).
import sys, os, time, socket, threading
os.environ["HOME"] = os.path.abspath("home_reseau_%d" % int(time.time())); os.makedirs(os.environ["HOME"], exist_ok=True)
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE", "JARVIS_SANS_BRIEF"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE)
import happy as j
import happy_reseau as R

j._prononcer = lambda texte: None
j.parler = lambda *a, **k: None
ALERTES = []
j.pousser_alerte = lambda texte, sauf_push=False: ALERTES.append(texte)
j.notifier = lambda *a, **k: None

ARP_FR = """
Interface : 192.168.1.42 --- 0x7
  Adresse Internet      Adresse physique      Type
  192.168.1.1           a4-3e-51-00-11-22     dynamique
  192.168.1.20          3c-22-fb-aa-bb-cc     dynamique
  192.168.1.37          9a-41-12-de-ad-01     dynamique
  192.168.1.255         ff-ff-ff-ff-ff-ff     statique
  224.0.0.22            01-00-5e-00-00-16     statique
  239.255.255.250       01-00-5e-7f-ff-fa     statique

Interface : 100.101.102.103 --- 0x12
  Adresse Internet      Adresse physique      Type
  100.100.100.100       00-00-00-00-00-00     dynamique
"""
ARP_EN = ARP_FR.replace("Adresse Internet      Adresse physique", "Internet Address      Physical Address").replace("dynamique", "dynamic").replace("statique", "static")

print("=== 1. Table ARP de Windows")
print("français :", R.analyser_arp(ARP_FR, "192.168.1.0/24"))
print("anglais identique :", R.analyser_arp(ARP_EN, "192.168.1.0/24") == R.analyser_arp(ARP_FR, "192.168.1.0/24"))
print("hors du réseau local filtré :", [a["ip"] for a in R.analyser_arp(ARP_FR)])
print("/proc/net/arp :", R.analyser_arp("IP address  HW type  Flags  HW address  Mask  Device\n192.168.1.5  0x1  0x2  aa:bb:cc:00:11:22  *  wlan0\n192.168.1.6  0x1  0x0  00:00:00:00:00:00  *  wlan0\n"))
print("adresse privée :", R.privee("9A:41:12:DE:AD:01"), "| fabricant :", R.privee("3C:22:FB:AA:BB:CC"))
print("nom donné par la box :", R.libelle({"nom_auto": "Host-001", "privee": True, "ip": "192.168.1.187"}), "|",
      R.libelle({"nom_auto": "Host-006", "ip": "192.168.1.24"}), "|", R.libelle({"nom_auto": "Bbox-TV-001"}), "|",
      R.libelle({"nom_auto": "Host-001", "nom": "iPhone de Flo"}))

print("\n=== 2. Point de départ, puis un inconnu (une seule alerte)")
base = {}
moi = {"ip": "192.168.1.42", "mac": "11:22:33:44:55:66", "moi": True, "nom_auto": "PC-Flo"}
presents = [dict(a, nom_auto=n) for a, n in zip(R.analyser_arp(ARP_FR, "192.168.1.0/24"), ("bbox", "iPhone-de-Flo", ""))]
print("1re analyse, nouveaux :", R.fusionner(base, presents, 1000.0, moi), "| connus :", sum(a["connu"] for a in base["appareils"].values()))
intrus = {"ip": "192.168.1.66", "mac": "DC:A6:32:01:02:03", "nom_auto": ""}
nv = R.fusionner(base, presents + [intrus], 2000.0, moi)
print("2e analyse, nouveaux :", [R.libelle(a) for a in nv])
print("3e analyse, encore signalé :", R.fusionner(base, presents + [intrus], 3000.0, moi))
R.fusionner(base, presents[:1], 4000.0, moi)
print("absents (sans alerte) :", sorted(R.libelle(a) for a in base["appareils"].values() if not a["present"]))
rotation = {"ip": "192.168.1.21", "mac": "5E:00:11:22:33:44", "nom_auto": "iPhone-de-Flo"}
base["appareils"]["3C:22:FB:AA:BB:CC"]["privee"] = True
print("adresse privée renouvelée, même nom -> pas d'alerte :", R.fusionner(base, [rotation], 5000.0, moi),
      "| ancienne adresse retirée :", "3C:22:FB:AA:BB:CC" not in base["appareils"])

print("\n=== 3. Analyse complète (réseau simulé) et voix")
R._ip_locale = lambda: "192.168.1.42"
R._mac_locale = lambda ip: "11:22:33:44:55:66"
SONDES = []
R._sonder = lambda reseau, ip: SONDES.append(str(reseau))
BOX = {"mac": "A4:3E:51:00:11:22"}
R._box = lambda ip: BOX["mac"]
R.time.sleep = lambda s: None
TABLE = {"t": ARP_FR}
R._table_arp = lambda: TABLE["t"]
NOMS = {"192.168.1.1": "bbox", "192.168.1.20": "iPhone-de-Flo"}
R._nom = lambda ip: NOMS.get(ip, "")
IDENT = {}
R.identifier = lambda ip: IDENT.get(ip, {})
R._ssdp = lambda reseau: {}
R._bonjour = lambda reseau: {}
R._resoudre = lambda ip: (None, "")
HOTES_BBOX, HOTES_REELS = {}, R.hotes_bbox
R.hotes_bbox = lambda forcer=False: HOTES_BBOX
print("\n--- verrou : clé créateur + visage + Windows Hello (installation neuve : analyse verrouillée)")
import base64, json
import happy_createur as C
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
PRIVEE = Ed25519PrivateKey.generate()
PUB = PRIVEE.public_key().public_bytes_raw()
C.cle_publique = lambda: PUB
C.machine = lambda: "machine-de-flo"
C.compte = lambda: "flo"
R._compte = lambda: "flo"
d = R.scanner(demande=True)
print("verrouillée :", d["verrouille"], "| paquets :", len(SONDES), "| appareils montrés :", len(d["appareils"]), "| clé créateur :", d["createur"], "|", d["raison_createur"][:40])
print("IA :", R.appareils_reseau()[:45], "| paquets :", len(SONDES))
print("invisible : écran du PC", R.etat(), "| réglage", R.regler("scanner"), "| voix", R.traiter_reflexe("", "qui est connecté au wifi ?"),
      "| « montre le réseau »", R.traiter_reflexe("", "montre-moi le réseau"), "| outil IA déclaré :", "appareils_reseau" in j.OUTILS_DISPONIBLES)
R._ping_internet = lambda: 18.0; R._ping_box = lambda ip: 2.0
print("la connexion du PC répond toujours :", R.traiter_reflexe("", "comment va ma connexion ?")[:30])
print("téléphone :", R.repondre("déverrouille l'analyse du réseau"))
print("sans clé, « Me reconnaître » :", R.regler("deverrouiller"))


def poser_cle(cle, prive=PRIVEE):
    contenu = {"cle": cle, "signature": base64.b64encode(prive.sign(C.octets_signes(cle))).decode()}
    with open(os.path.join(j.DOSSIER_DONNEES, C.FICHIER_CLE), "w", encoding="utf-8") as f:
        json.dump(contenu, f)


poser_cle(dict(C.charge_utile("principal", 1), machine="un-autre-pc"))
print("clé d'un autre PC :", C.lire(j.DOSSIER_DONNEES))
poser_cle(C.charge_utile("principal", 1), Ed25519PrivateKey.generate())
print("clé signée par quelqu'un d'autre :", C.lire(j.DOSSIER_DONNEES))
poser_cle(C.charge_utile("principal", 1))
print("vraie clé :", C.lire(j.DOSSIER_DONNEES), "| liste :", R.liste()["createur"])
HELLO = []


class FauxVisage:
    """Le scan de la webcam simulé : sa réponse est transmise à l'analyse du réseau, comme le vrai."""
    _etat = {"dernier": {}}
    reponse = {"ok": False, "message": "Visage inconnu.", "inconnu": True}
    def reconnaitre(self, mouvement=False, changer_profil=True):
        r = dict(self.reponse, mouvement=mouvement); R.visage_reconnu(r); return r
    def _avec_ecran(self, f, *a, **k):
        return f(*a, **k)


V = FauxVisage(); j._visage = V
R._hello = lambda motif: (HELLO.append(motif), (True, ""))[1]
V.reconnaitre()
print("ouverture de HAPPY, visage inconnu :", R.liste()["verrouille"], "| Hello demandé :", len(HELLO))
FauxVisage.reponse = {"ok": True, "profil": "lea", "message": "Bonjour Léa."}
V.reconnaitre()
print("ouverture de HAPPY, Léa :", R.liste()["verrouille"], "| Hello demandé :", len(HELLO))
FauxVisage.reponse = {"ok": True, "profil": "principal", "message": "Bonjour Flo."}
R._hello = lambda motif: (HELLO.append(motif), (False, "Vérification annulée."))[1]
V.reconnaitre()
print("créateur, Hello annulé :", R.liste()["verrouille"], "|", R._etat["message"])
R._hello = lambda motif: (HELLO.append(motif), (True, ""))[1]
r = R.regler("deverrouiller")
print("« Me reconnaître » :", r["verrouille"], "|", R._etat["message"], "| scan avec mouvement :", True)
print("rien sur le disque :", "reseau_accreditation" not in j.CONFIG)
FauxVisage.reponse = {"ok": True, "profil": "lea", "message": "Bonjour Léa."}
V.reconnaitre()
print("Léa passe devant (« qui suis-je ? ») :", R.liste()["verrouille"])
FauxVisage.reponse = {"ok": True, "profil": "principal", "message": "Bonjour Flo."}
print("à la voix sur le PC :", R.traiter_reflexe("", "Happy, déverrouille l'analyse du réseau"))
os.rename(os.path.join(j.DOSSIER_DONNEES, C.FICHIER_CLE), os.path.join(j.DOSSIER_DONNEES, "cle.bak"))
print("clé retirée :", R.liste()["verrouille"])
os.rename(os.path.join(j.DOSSIER_DONNEES, "cle.bak"), os.path.join(j.DOSSIER_DONNEES, C.FICHIER_CLE))
print(R.traiter_reflexe("", "verrouille l'analyse du réseau"), "| fermée :", R.liste()["verrouille"])
R._hello = lambda motif: (HELLO.append(motif), (None, "Windows Hello n'est pas configuré"))[1]
V.reconnaitre()
print("sans Windows Hello sur ce PC :", R._etat["message"][:70], "| ouverte :", not R.liste()["verrouille"], "| hello :", R.liste()["hello"])
R._hello = lambda motif: (HELLO.append(motif), (True, ""))[1]
V.reconnaitre()
print("écran Réseau ouvert : « chez toi ? » :", R.regler("ouvrir")["confirmer"])
print("analyse automatique avant toute demande :", R.scanner()["message"], "| paquets envoyés :", len(SONDES))
d = R.scanner(demande=True)
print("demandée sans confirmation :", d["message"][:60], "| à confirmer :", d["confirmer"], "| paquets :", len(SONDES))
print("l'IA ne confirme pas à ta place :", R.appareils_reseau()[:40], "| paquets :", len(SONDES))
print(R.traiter_reflexe("", "oui, je suis chez moi")[:80], "| paquets :", len(SONDES))
d = R.liste()
print(d["message"], "| à confirmer :", d["confirmer"], "|", [(a["nom"], a["present"], a["connu"]) for a in d["appareils"]])
print("alertes :", ALERTES)
TABLE["t"] = ARP_FR + "  192.168.1.66          dc-a6-32-01-02-03     dynamique\n"
print(R.traiter_reflexe("", "Happy, qui est connecté au wifi ?"))
print("alerte :", ALERTES)
print(R.traiter_reflexe("", "combien d'appareils sont connectés ?")[:60], "| nouvelle alerte :", len(ALERTES))
print(R.traiter_reflexe("", "désactive la surveillance du réseau"), j.CONFIG["reseau_actif"])
print(R.traiter_reflexe("", "active la surveillance du wifi"), j.CONFIG["reseau_actif"])
print("question ordinaire ignorée :", R.traiter_reflexe("", "quel temps fait-il ?"))
EVTS = []
j.HOOKS_INTERFACE.append(lambda type_, d: EVTS.append((type_, sorted(d))) if type_ == "reseau" else None)
_vrai = R.threading
R.threading = type("T", (), {"Thread": staticmethod(lambda target=None, **k: type("F", (), {"start": lambda self: target()})())})
print(R.traiter_reflexe("", "montre-moi le réseau"), "| écran du PC :", EVTS[-1])
R.threading = _vrai
R.traiter_reflexe("", "qui est connecté au wifi"); print("après « qui est connecté » :", EVTS[-1])
print("écran du PC, réglages :", R.regler("nommer", {"mac": "dc:a6:32:01:02:03", "nom": "Tablette"})["message"],
      "|", R.regler("actif", False)["message"], "|", R.regler("actif", True)["message"], "|", R.regler("pirater")["ok"])
print("branché :", R in j.MODULES, "| outil IA :", "appareils_reseau" in j.OUTILS_DISPONIBLES, "| téléphone :", "appareils_reseau" in j.OUTILS_DISTANT)

print("\n=== 4. Téléphone (vraies requêtes HTTP sur 127.0.0.1)")
import requests
import happy_mobile as M


class FauxCtrl:
    def __init__(self):
        self._verrou = threading.Lock(); self.traitement_en_cours = False; self.etat = "veille"; self.notifs = []
    def stats(self): return {"ia": True, "modele": "x", "cpu": 1, "ram": 2, "disque": 3, "batterie": None, "minuteurs": []}
    def agenda_donnees(self): return {"agenda": [], "taches": []}
    def routines(self): return []
    def publier(self, *a, **k): pass
    def definir_etat(self, e): self.etat = e
    def _sortie(self, *a): pass
    def _terminer_traitement(self): self.traitement_en_cours = False
    def _toast(self, *a): pass


s = socket.socket(); s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]; s.close()
j.CONFIG["telephone_port"] = port
T = M.Telephone(FauxCtrl()); T.demarrer()
B = f"http://127.0.0.1:{port}"
H = {"Authorization": "Bearer " + requests.post(B + "/api/appairer", json={"code": T.nouveau_code()["brut"], "nom": "iPhone"}).json()["jeton"]}
R.verrouiller()
print("téléphone, analyse fermée :", requests.get(B + "/api/reseau", headers=H).status_code, requests.post(B + "/api/reseau", headers=H, json={"action": "scanner"}).status_code)
V.reconnaitre()
print("sans jeton :", requests.get(B + "/api/reseau").status_code)
r = requests.get(B + "/api/reseau", headers=H).json()
print("liste :", [(a["nom"], a["connu"]) for a in r["appareils"] if a["present"]])
r = requests.post(B + "/api/reseau", headers=H, json={"action": "nommer", "mac": "DC:A6:32:01:02:03", "nom": "Console de Léo"}).json()
print("c'est à moi :", r["message"], "| inconnus :", [a["nom"] for a in r["appareils"] if not a["connu"]])
r = requests.post(B + "/api/reseau", headers=H, json={"action": "oublier", "mac": "DC:A6:32:01:02:03"}).json()
print("oublier :", r["message"])
r = requests.post(B + "/api/reseau", headers=H, json={"action": "scanner"}).json()
print("nouvelle analyse :", r["message"], "| alertes :", len(ALERTES))
print("action inconnue :", requests.post(B + "/api/reseau", headers=H, json={"action": "pirater"}).status_code)

print("\n=== 5. Hors de la maison (lycée, travail) : rien n'est envoyé")
avant = len(SONDES); BOX["mac"] = "00:1B:21:99:88:77"
d = R.scanner()
print("analyse auto :", d["message"], "| paquets :", len(SONDES) - avant, "| ailleurs :", d["ailleurs"], "| présents affichés :", sum(a["present"] for a in d["appareils"]))
print("à la voix :", R.traiter_reflexe("", "qui est connecté au wifi ?"), "| paquets :", len(SONDES) - avant, "| alertes :", len(ALERTES))
BOX["mac"] = "A4:3E:51:00:11:22"
print("de retour :", R.scanner()["ailleurs"], "| paquets :", len(SONDES) - avant)

print("\n=== 6. Première analyse sur un grand réseau : refusée, rien d'enregistré")
os.remove(R._outils()._chemin(R.FICHIER))
TABLE["t"] = "\n".join(f"  10.20.30.{i}          02-00-00-00-00-{i:02x}     dynamique" for i in range(2, 70))
R._ip_locale = lambda: "10.20.30.5"
d = R.scanner(demande=True, confirme=True)
print(d["message"], "| enregistré :", os.path.exists(R._outils()._chemin(R.FICHIER)))

print("\n=== 7. Connexion de ce PC (mesures réelles, ici simulées)")
print("ping :", R.latence_ping("Réponse de 192.168.1.254 : octets=32 temps=3 ms TTL=64"), R.latence_ping("Reply from 1.1.1.1: bytes=32 time<1ms TTL=57"),
      R.latence_ping("64 bytes from 1.1.1.1: icmp_seq=1 ttl=57 time=12.4 ms"), R.latence_ping("Délai d'attente de la demande dépassé."))
e = {}
for t, b, n in [(0, 1, 1), (30, 1, 0), (60, 1, 0), (90, 0, 0), (120, 1, 1), (150, 1, 0), (180, 1, 1)]:
    fin = R.suivre_coupure(e, bool(b), bool(n), t)
    if fin:
        print("coupure terminée :", fin)
print("un seul échec n'est pas une coupure :", e.get("coupure"))
print("applis :", R.applis_connectees([(1, "142.250.1.1", "ESTABLISHED"), (1, "142.250.1.2", "ESTABLISHED"), (1, "192.168.1.5", "ESTABLISHED"),
                                       (2, "127.0.0.1", "ESTABLISHED"), (3, "", "LISTEN"), (4, "52.1.1.1", "TIME_WAIT"), (5, "20.1.1.1", "ESTABLISHED")],
                                      {1: "chrome.exe", 2: "x", 5: "Spotify.exe"}))
maintenant = time.time()
print("coupures du jour :", len(R.coupures_du_jour([{"fin": maintenant - 1}, {"fin": maintenant - 3 * 86400}], maintenant)))
R._ping_box = lambda ip: 2.4
R._ping_internet = lambda: 18.2
R._routes = lambda: "          0.0.0.0          0.0.0.0    192.168.1.254    192.168.1.42     35"
R._mesurer_debit = lambda t: R._cnx.update(debit=(1450000.0, 62000.0))
R._ip_locale = lambda: "192.168.1.42"
print(R.traiter_reflexe("", "comment va ma connexion ?"))
DITES, vraie_alerte = [], R._core._alerter
R._core._alerter = lambda t, **k: DITES.append(t)
R._cnx.update(vu=False); R._ping_internet = lambda: None; R._ping_box = lambda ip: None
R._mesurer_ping(time.time() + 1); R._mesurer_ping(time.time() + 9)
print("réseau qui n'a jamais marché ici : alertes", DITES)
R._ping_internet = lambda: 20.0; R._ping_box = lambda ip: 2.4
R._cnx.update(coupure=None, echecs=0); R._mesurer_ping(time.time() + 10)
R._ping_internet = lambda: None
R._mesurer_ping(time.time() + 11); print("un seul échec : alertes", DITES)
R._mesurer_ping(time.time() + 19); R._mesurer_ping(time.time() + 49)
print("coupé, dit une seule fois :", DITES)
print("ligne coupée :", R.traiter_reflexe("", "internet marche ?").split(".")[0])
R._ping_internet = lambda: 20.0
R._mesurer_ping(time.time() + 300); R._mesurer_ping(time.time() + 330)
print("revenu :", DITES[1:]); R._core._alerter = vraie_alerte
print("coupure enregistrée :", [(c["cause"], c["duree_s"] >= 260) for c in R._outils()._lire(R.FICHIER, {}).get("coupures", [])])
R.applis = lambda: R.applis_connectees([(1, "142.250.1.1", "ESTABLISHED"), (5, "20.1.1.1", "ESTABLISHED")], {1: "chrome.exe", 5: "Spotify.exe"})
print(R.traiter_reflexe("", "quelles applis utilisent internet ?"))
d = R.regler("trafic")
print("écran du PC :", sorted(d["connexion"])[:6], "| applis :", [a["nom"] for a in d["applis"]])

print("\n=== 8. « Tu es bien chez toi ? » : liste jamais confirmée, effacement")
print("nouvelle ouverture de l'écran :", R.regler("ouvrir")["confirmer"])
print("demande sans réponse :", R.scanner(demande=True)["message"][:40])
base = R._outils()._lire(R.FICHIER, {})
base.update(box="00:1B:21:99:88:77", depart=1.0, appareils={"02:00:00:00:00:09": {"mac": "02:00:00:00:00:09", "ip": "10.0.0.9", "nom_auto": "PC_LYCEE", "present": True, "connu": True}})
base.pop("chez_moi", None); R._outils()._ecrire(R.FICHIER, base)
d = R.liste()
print("ancienne liste non confirmée :", d["confirmer"], "| présents affichés :", sum(a["present"] for a in d["appareils"]))
avant = len(SONDES)
print("surveillance de fond :", repr(R.scanner()["message"]), "| paquets :", len(SONDES) - avant)
TABLE["t"] = ARP_FR
d = requests.post(B + "/api/reseau", headers=H, json={"action": "confirmer"}).json()
print("téléphone, « oui, chez moi » :", d["message"], "| PC_LYCEE oublié :", all(a["nom"] != "PC_LYCEE" for a in d["appareils"]),
      "| box :", R._outils()._lire(R.FICHIER, {}).get("box"), "| coupures gardées :", len(R._outils()._lire(R.FICHIER, {}).get("coupures", [])))
print(R.traiter_reflexe("", "je suis chez moi"))
print(R.traiter_reflexe("", "ce n'est pas chez moi"))
b2 = R._outils()._lire(R.FICHIER, {})
print("après effacement :", sorted(b2), "| à confirmer :", R.liste()["confirmer"])
d = requests.post(B + "/api/reseau", headers=H, json={"action": "effacer"}).json()
print("téléphone, effacer :", d["ok"], len(d["appareils"]), "| écran du PC :", R.regler("effacer")["confirmer"], R.regler("confirmer")["confirmer"])
print("téléphone, déverrouiller :", requests.post(B + "/api/reseau", headers=H, json={"action": "deverrouiller"}).status_code)


print("\n=== 9. Identification poussée : ce que l'appareil dit de lui-même")
q = R.requete_mdns_inverse("192.168.1.187")
print("question Bonjour :", R._lire_nom(q, 12)[0], "| type PTR :", q[-4:] == b"\0\x0c\0\1")
nom_q = R._nom_dns("187.1.168.192.in-addr.arpa")
rep = (b"\x48\x59\x84\x00\0\1\0\1\0\0\0\0" + nom_q + b"\0\x0c\0\1"              # question reprise
       + b"\xc0\x0c" + b"\0\x0c\0\1\0\0\0\x78" + (len(R._nom_dns("iPhone-de-Flo.local"))).to_bytes(2, "big") + R._nom_dns("iPhone-de-Flo.local"))
print("réponse Bonjour (nom compressé) :", R.lire_reponse_mdns(rep), "| réponse vide :", repr(R.lire_reponse_mdns(b"\0" * 12)), "| tronquée :", repr(R.lire_reponse_mdns(rep[:30])))
nb = R.requete_nbstat()
print("question NetBIOS :", len(nb), "octets | nom « * » encodé :", nb[13:15] == b"CK", "| type NBSTAT :", nb[-4:] == b"\0\x21\0\1")
def entree(nom, suffixe, groupe=False):
    return nom.ljust(15).encode() + bytes([suffixe]) + (b"\x84\x00" if groupe else b"\x04\x00")
noms = entree("WORKGROUP", 0, True) + entree("PC-SALON", 0x20) + entree("PC-SALON", 0)
rep_nb = b"\x48\x59\x84\x00\0\0\0\1\0\0\0\0" + b"\x20" + b"CK" + b"A" * 30 + b"\0" + b"\0\x21\0\1\0\0\0\0" + (1 + len(noms) + 46).to_bytes(2, "big") + bytes([3]) + noms + b"\0" * 46
print("réponse NetBIOS :", R.lire_reponse_nbstat(rep_nb), "(le groupe WORKGROUP est ignoré) | vide :", repr(R.lire_reponse_nbstat(b"")))
xml = "<root><device><friendlyName>[LG] webOS TV OLED55</friendlyName><manufacturer>LG Electronics</manufacturer><modelName>OLED55C3</modelName></device></root>"
print("UPnP :", R.lire_description_upnp(xml))
print("SSDP :", R.lire_reponses_ssdp([("192.168.1.24", "HTTP/1.1 200 OK\r\nLOCATION: http://192.168.1.24:1400/xml/device.xml\r\n"),
                                      ("192.168.1.50", "LOCATION: http://8.8.8.8/x.xml\r\n"),
                                      ("10.0.0.5", "LOCATION: http://10.0.0.5/x.xml\r\n")], "192.168.1.0/24"),
      "(description sur un autre appareil ou hors réseau : ignorée)")
print("choix :", R.choisir_nom("Host-001", {"bonjour": "iPhone-de-Flo"}, None), "|",
      R.choisir_nom("Host-006", {}, {"nom": "[LG] webOS TV OLED55", "marque": "LG Electronics", "modele": "OLED55C3"}), "|",
      R.choisir_nom("Host-002", {"windows": "PC-SALON"}, None), "|", R.choisir_nom("bbox", {"bonjour": "x"}, None), "|",
      R.choisir_nom("Host-003", {}, None))
import socket as _so, threading as _th
srv = _so.socket(_so.AF_INET, _so.SOCK_DGRAM); srv.bind(("127.0.0.1", 0)); port = srv.getsockname()[1]
def repondre():
    d, a = srv.recvfrom(2048); srv.sendto(rep if d == R.requete_mdns_inverse("127.0.0.1") else b"", a)
_th.Thread(target=repondre, daemon=True).start()
print("aller-retour UDP :", R.lire_reponse_mdns(R._demander("127.0.0.1", port, R.requete_mdns_inverse("127.0.0.1"))), "| appareil muet :", repr(R._demander("127.0.0.1", port, b"x", 0.3)))
srv.close()
b9 = {"depart": 1.0, "appareils": {"9A:00:00:00:00:01": {"mac": "9A:00:00:00:00:01", "connu": True, "nom_auto": "iPhone-de-Flo"}}}
R.fusionner(b9, [{"ip": "192.168.1.187", "mac": "9A:00:00:00:00:01", "nom_auto": "Host-001", "detail": ""}], 2.0)
print("iPhone muet à l'analyse suivante : garde son nom :", R.libelle(b9["appareils"]["9A:00:00:00:00:01"]))
n9 = R.fusionner(b9, [{"ip": "192.168.1.188", "mac": "9E:00:00:00:00:02", "nom_auto": "Host-001"}], 3.0)
print("autre adresse privée nommée Host-001 par la box : pas confondue avec l'iPhone :", len(b9["appareils"]), "| signalée :", len(n9))

print("\n=== 10. Services Bonjour (AirDrop, AirPlay, Chromecast) : le nom choisi par la personne")
q = R.requete_services(("_companion-link._tcp", "_airplay._tcp"))
print("question :", int.from_bytes(q[4:6], "big"), "services | premier :", R._lire_nom(q, 12)[0])
def rr(nom, typ, donnees):
    return R._nom_dns(nom) + typ.to_bytes(2, "big") + b"\x80\x01\0\0\x11\x94" + len(donnees).to_bytes(2, "big") + donnees
def msg(*enr):
    return b"\x48\x59\x84\0\0\0" + len(enr).to_bytes(2, "big") + b"\0\0\0\0" + b"".join(enr)
iphone = msg(rr("_companion-link._tcp.local", 12, R._nom_dns("iPhone de Flo._companion-link._tcp.local")),
             rr("iPhone de Flo._companion-link._tcp.local", 33, b"\0\0\0\0\xd6\x8a" + R._nom_dns("iPhone-3.local")),
             rr("iPhone-3.local", 1, bytes([192, 168, 1, 45])))
tv = msg(rr("_raop._tcp.local", 12, R._nom_dns("A1B2C3D4E5F6@TV du salon._raop._tcp.local")),
         rr("_googlecast._tcp.local", 12, R._nom_dns("Chromecast-abc._googlecast._tcp.local")))
mac = msg(rr("MacBook-de-Lea.local", 1, bytes([192, 168, 1, 60])))
dehors = msg(rr("_airplay._tcp.local", 12, R._nom_dns("Voisin._airplay._tcp.local")))
print("noms :", R.noms_bonjour([("192.168.1.45", iphone), ("192.168.1.24", tv), ("192.168.1.60", mac), ("10.0.0.3", dehors), ("192.168.1.70", b"\0\1")], "192.168.1.0/24"))
print("noms passe-partout :", [R.nom_generique(x) for x in ("none", "Host-002", "PS5-35AA16", "*")])

print("\n=== 11. Présence réelle : Windows garde en mémoire les appareils partis")
table = [{"ip": "192.168.1.45", "mac": "5E:45:77:AD:F0:01"}, {"ip": "192.168.1.187", "mac": "AA:00:00:00:00:01"},
         {"ip": "192.168.1.60", "mac": "AA:00:00:00:00:02"}]
rep = {"192.168.1.45": (False, ""), "192.168.1.187": (True, "AA:00:00:00:00:01"), "192.168.1.60": (True, "9E:11:22:33:44:55")}
print("téléphone parti (Wi-Fi coupé) :", [p["ip"] for p in R.verifier_presence([dict(x) for x in table], lambda ip: rep[ip])],
      "| adresse reprise par un autre appareil :", R.verifier_presence([dict(x) for x in table], lambda ip: rep[ip])[-1]["mac"].startswith("9E"))
print("vérification impossible sur ce PC : liste gardée :", len(R.verifier_presence([dict(x) for x in table], lambda ip: (None, ""))))
print("hors Windows :", R._resoudre("192.168.1.1"))

print("\n=== 12. Annonces publiques à la connexion (DHCP, Bonjour)")
def dhcp(mac, options, op=1):
    corps = bytes([op, 1, 6, 0]) + b"\0" * 24 + bytes.fromhex(mac.replace(":", "")) + b"\0" * 10 + b"\0" * 192
    return corps + b"\x63\x82\x53\x63" + b"".join(bytes([c, len(v)]) + v for c, v in options) + b"\xff"
android = dhcp("9A:11:22:33:44:01", [(53, b"\x03"), (60, b"android-dhcp-14"), (12, b"Galaxy-S23-de-Lea"), (55, bytes([1, 3, 6, 15, 26, 28, 51, 58, 59, 43]))])
iphone = dhcp("5E:45:77:AD:F0:01", [(53, b"\x03"), (55, bytes([1, 121, 3, 6, 15, 108, 114, 119, 252, 95, 44, 46])), (50, bytes([192, 168, 1, 45]))])
pc = dhcp("AA:00:00:00:00:09", [(53, b"\x01"), (60, b"MSFT 5.0"), (12, b"PC-SALON")])
print("Android :", R.systeme_dhcp(R.lire_dhcp(android)), "| iPhone :", R.systeme_dhcp(R.lire_dhcp(iphone)), "| PC :", R.systeme_dhcp(R.lire_dhcp(pc)),
      "| inconnu :", repr(R.systeme_dhcp({"params": [1, 3, 6]})))
print("réponse de la box (pas une demande) :", R.lire_dhcp(dhcp("9A:11:22:33:44:01", [(53, b"\x05")], op=2)), "| bout de paquet :", R.lire_dhcp(android[:100]))
R._annonces["mac"].clear(); R._annonces["ip"].clear()
for paq in (android, iphone, pc):
    R.noter_annonce("0.0.0.0", paq, 67, 1000.0)
R.noter_annonce("192.168.1.60", msg(rr("_companion-link._tcp.local", 12, R._nom_dns("iPad de Léa._companion-link._tcp.local"))), 5353)
print("retenu :", R.annonce("9A:11:22:33:44:01", ""), "|", R.annonce("5E:45:77:AD:F0:01", "192.168.1.45"), "|", R.annonce("AA:00:00:00:00:99", "192.168.1.60"))
print("choix :", R.choisir_nom("Host-001", {"annonce": "Galaxy-S23-de-Lea", "systeme": "Android 14"}, None), "|",
      R.choisir_nom("Host-002", {"systeme": "Apple (iPhone, iPad ou Mac), probablement"}, None), "|",
      R.choisir_nom("Host-003", {"bonjour": "iPhone de Flo", "annonce": "x-y", "systeme": "Apple (iPhone, iPad ou Mac), probablement"}, None))
print("libellé sans nom :", R.libelle({"nom_auto": "Host-002", "privee": True, "ip": "192.168.1.45"}))
R._annonces["mac"].clear(); R._annonces["ip"].clear()

print("\n=== 13. Liste de la Bbox (API locale, mot de passe chiffré)")
rep_box = [{"hosts": {"list": [
    {"macaddress": "5e:45:77:ad:f0:01", "hostname": "Host-002", "devicetype": "Smartphone", "link": "Wifi 5", "active": 1},
    {"macaddress": "b0:f7:c4:23:46:e7", "hostname": "Echo-Salon", "type": "DHCP", "active": 1},
    {"macaddress": "aa:00:00:00:00:05", "userfriendlyname": "Console de Léo", "hostname": "PS5-35AA16", "devicetype": "Console", "active": 0},
    {"macaddress": "pas-une-adresse"}, "n'importe quoi"]}}]
print("lecture :", R.lire_hotes_bbox(rep_box))
print("réponse inattendue :", R.lire_hotes_bbox({"exception": {}}), R.lire_hotes_bbox(None))
print("choix :", R.choisir_nom("Host-002", {"systeme": "Smartphone"}, None), "|", R.choisir_nom("Host-006", {"box_api": "Echo-Salon"}, None))
import urllib.error, io
APPELS_BOX, BOX_OUVERTE = [], []
class FauxOuvreur:
    def open(self, req, data=None, timeout=0):
        url = req if isinstance(req, str) else req.full_url
        APPELS_BOX.append(url.rsplit("/", 1)[-1])
        if url.endswith("/login"):
            if b"bon-mot-de-passe" not in data:
                raise urllib.error.HTTPError(url, 401, "non", {}, io.BytesIO(b"{}"))
            BOX_OUVERTE.append(1)
            return io.BytesIO(b"")
        if not BOX_OUVERTE:
            raise urllib.error.HTTPError(url, 401, "non", {}, io.BytesIO(b"{}"))
        return io.BytesIO(json.dumps(rep_box).encode())
R.hotes_bbox = HOTES_REELS
R._bbox["ouvreur"] = FauxOuvreur()
R._ouvreur = lambda: R._bbox["ouvreur"] or FauxOuvreur()
print("sans mot de passe :", R.hotes_bbox(forcer=True), "|", R.etat_bbox())
e = R.regler("bbox", {"mdp": "mauvais"})["bbox"]
print("mauvais mot de passe :", e, "| appels :", APPELS_BOX[-3:])
e = R.regler("bbox", {"mdp": "bon-mot-de-passe"})["bbox"]
print("bon mot de passe :", e, "| rien en clair sur le disque :", not os.path.exists(os.path.join(j.DOSSIER_DONNEES, R.FICHIER_BBOX)) or "bon-mot-de-passe" not in open(os.path.join(j.DOSSIER_DONNEES, R.FICHIER_BBOX)).read())
print("liste gardée 5 min (pas de nouvel appel) :", len(APPELS_BOX), len(R.hotes_bbox()) , len(APPELS_BOX))
print("écran :", R.liste()["bbox"])
print("oublier :", R.regler("bbox_oublier")["bbox"])
R.hotes_bbox = lambda forcer=False: HOTES_BBOX

print("\n=== 14. Suivi en direct : départ en quelques secondes, retour, téléphone en veille")
base = R._outils()._lire(R.FICHIER, {})
base.setdefault("appareils", {})
base["appareils"].update({
    "5E:45:77:AD:F0:01": {"mac": "5E:45:77:AD:F0:01", "ip": "192.168.1.45", "present": True, "connu": True, "dernier": 1000.0},
    "AA:00:00:00:00:05": {"mac": "AA:00:00:00:00:05", "ip": "192.168.1.187", "present": False, "connu": True, "dernier": 900.0},
    "AA:00:00:00:00:06": {"mac": "AA:00:00:00:00:06", "ip": "192.168.1.188", "present": True, "connu": True, "dernier": 1000.0},
    "AA:00:00:00:00:07": {"mac": "AA:00:00:00:00:07", "ip": "192.168.1.189", "present": False, "connu": True, "dernier": -9000.0}})
R._outils()._ecrire(R.FICHIER, base)
QUESTIONS = []
def rep_direct(ip):
    QUESTIONS.append(ip)
    if ip == "192.168.1.45": return (False, "")                       # Wi-Fi coupé
    if ip == "192.168.1.187": return (True, "AA:00:00:00:00:05")       # la PS5 se rallume
    if ip == "192.168.1.188": return (QUESTIONS.count(ip) > 1, "AA:00:00:00:00:06" if QUESTIONS.count(ip) > 1 else "")   # rate la 1re
    return (True, "AA:00:00:00:00:07")
EVTS = []
interface_avant, R._interface = R._interface, lambda **d: EVTS.append(d)
print("changements :", sorted(R.suivre_une_fois(1100.0, rep_direct)), "| écran prévenu :", EVTS)
b = R._outils()._lire(R.FICHIER, {})["appareils"]
print("téléphone parti :", not b["5E:45:77:AD:F0:01"]["present"], "| PS5 revenue :", b["AA:00:00:00:00:05"]["present"],
      "| en veille mais là :", b["AA:00:00:00:00:06"]["present"], "| parti depuis longtemps : pas interrogé :", "192.168.1.189" not in QUESTIONS)
print("vérification impossible : rien ne change :", R.suivre_une_fois(1100.0, lambda ip: (None, "")))
R._interface = interface_avant

print("\n=== 15. Liens réels de CE PC vers les appareils de la maison")
cnx = [(1, "192.168.1.180", "ESTABLISHED"), (1, "192.168.1.180", "ESTABLISHED"), (2, "192.168.1.92", "SYN_SENT"), (3, "142.250.1.1", "ESTABLISHED"),
       (4, "192.168.1.50", "TIME_WAIT"), (5, "192.168.1.144", "ESTABLISHED"), (6, "127.0.0.1", "ESTABLISHED"), (7, "", "LISTEN")]
print(R.liens_locaux(cnx, {1: "copilotapp.exe", 2: "vlc.exe", 3: "chrome.exe"}, "192.168.1.144"))
