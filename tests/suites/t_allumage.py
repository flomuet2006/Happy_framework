import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# Réveil à distance (5.12) : diagnostic du PC, paquet magique, veille depuis le téléphone, infos gardées par l'appli.
import sys, os, time, json, socket, threading
os.environ["HOME"] = os.path.abspath("home_allum_%d" % int(time.time())); os.makedirs(os.environ["HOME"], exist_ok=True)
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE)
import requests
import happy as j
import happy_mobile as M
import happy_allumage as A
j.parler = lambda *a, **k: None
j._prononcer = lambda *a: None
print("module branché :", j._allumage is A)

print("\n=== 1) diagnostic d'un portable (Windows en français) : HP, câble Realtek + Wi-Fi Intel, veille moderne")
diag = {
    "pc": {"Manufacturer": "HP", "Model": "HP Pavilion Gaming Laptop 15-dk2xxx"},
    "cartes": [
        {"Name": "Ethernet", "InterfaceDescription": "Realtek PCIe GbE Family Controller", "MacAddress": "A1-B2-C3-D4-E5-F6",
         "Status": "Up", "MediaType": "802.3", "PhysicalMediaType": "802.3", "LinkSpeed": "1 Gbps"},
        {"Name": "Wi-Fi", "InterfaceDescription": "Intel(R) Wi-Fi 6 AX201 160MHz", "MacAddress": "11-22-33-44-55-66",
         "Status": "Up", "MediaType": "Native 802.11", "PhysicalMediaType": "Native 802.11", "LinkSpeed": "866.7 Mbps"}],
    "gestion": [{"Name": "Ethernet", "WakeOnMagicPacket": "Disabled"}, {"Name": "Wi-Fi", "WakeOnMagicPacket": "Enabled"}],
    "avance": [{"Name": "Ethernet", "DisplayName": "Wake on Magic Packet", "DisplayValue": "Disabled"},
               {"Name": "Ethernet", "DisplayName": "Shutdown Wake-On-Lan", "DisplayValue": "Enabled"}],
    "demarrage_rapide": 1,
    "armes": ["HID Keyboard Device", "Intel(R) Wi-Fi 6 AX201 160MHz"],
    "veille": "Les états de veille suivants sont disponibles sur ce système :\n    Veille (S0 faible consommation inactive) Réseau connecté\n    Mettre en veille prolongée\n\nLes états de veille suivants ne sont pas disponibles sur ce système :\n    Veille (S3)\n",
    "ip": [{"InterfaceAlias": "Ethernet", "IPAddress": "192.168.1.42", "PrefixLength": 24}, {"InterfaceAlias": "Wi-Fi", "IPAddress": "192.168.1.43", "PrefixLength": 24}],
}
r = A.analyser(diag)
print("  PC :", r["pc"], "| carte câble :", r["carte_desc"], "| MAC :", r["mac"], "| IP :", r["ip"], "| veille :", r["veille"])
for e in r["etapes"]:
    print(f"   {'✅' if e['ok'] else '⬜'} {e['titre']} — {e['detail']}")
print("  prêt :", r["pret"], "|", r["conclusion"])
print("\n=== 2) après « Préparer le PC » (réveil activé, carte autorisée)")
diag["gestion"][0]["WakeOnMagicPacket"] = "Enabled"
diag["armes"].append("Realtek PCIe GbE Family Controller")
r = A.analyser(diag)
print("  prêt :", r["pret"], "|", r["conclusion"][:70], "…")
print("\n=== 3) sans câble : le portable en Wi-Fi seulement (ton cas)")
wifi_seul = dict(diag, cartes=[diag["cartes"][1]])
r_wifi = A.analyser(wifi_seul)
print("  carte :", r_wifi["carte_desc"], "| par Wi-Fi :", r_wifi["par_wifi"], "| MAC :", r_wifi["mac"], "| veille :", r_wifi["veille"])
for e in r_wifi["etapes"]:
    print(f"   {'✅' if e['ok'] else '⬜'} {e['titre']} — {e['detail']}")
print("  ", r_wifi["conclusion"])
print("  veille classique (S3) en Wi-Fi :", [e["detail"] for e in A.analyser(dict(wifi_seul, veille="Standby (S3)"))["etapes"] if e["id"] == "connectee"][0])
print("  préparation Wi-Fi :", [l.split()[0] + " " + " ".join(l.split()[1:4]) for l in A.script_preparation("Wi-Fi", "Intel(R) Wi-Fi 6 AX201", wifi=True).splitlines()[1:]])
print("\n=== 3b) cas difficiles")
print("  aucune carte :", A.analyser({"cartes": [], "veille": "Standby (S3)"})["conclusion"])
cable_debranche = dict(diag, cartes=[dict(diag["cartes"][0], Status="Disconnected")])
print("  câble débranché :", [e["detail"] for e in A.analyser(cable_debranche)["etapes"] if e["id"] == "carte"][0])
anglais = A.analyser(dict(diag, veille="The following sleep states are available on this system:\n    Standby (S3)\n    Hibernate\n\nThe following sleep states are not available on this system:\n    Standby (S0 Low Power Idle)\n"))
print("  Windows en anglais, veille S3 :", anglais["veille"])
print("  un seul élément (PowerShell ne renvoie pas de liste) :", A.analyser(dict(diag, cartes=diag["cartes"][0], gestion=diag["gestion"][0]))["carte"])

print("\n=== 3c) veille prolongée automatique : elle coupe la carte réseau (10.1)")
HIB_FR = ("GUID du schéma d'alimentation : 381b4222 (Utilisation normale)\n  GUID du sous-groupe : 238c9fa8 (Veille)\n"
          "    GUID du paramètre d'alimentation : 9d7815a6 (Mettre en veille prolongée après)\n"
          "      Paramètre minimal possible : 0x00000000\n      Paramètre maximal possible : 0xffffffff\n"
          "      Incrément de paramètre possible : 0x00000001\n      Unités de paramètre possible : Secondes\n"
          "    Index du paramètre d'alimentation secteur actuel : 0x00002a30\n"
          "    Index du paramètre d'alimentation sur batterie actuel : 0x00000b40\n")
pr = A.analyser(dict(wifi_seul, prolongee=HIB_FR))
for e in pr["etapes"]:
    if e["id"] == "prolongee":
        print(f"   {'✅' if e['ok'] else '⬜'} {e['titre']} — {e['detail']}")
print("  prêt :", pr["pret"], "| délais (secteur, batterie) :", pr["prolongee"])
apres = A.analyser(dict(wifi_seul, prolongee=HIB_FR.replace("0x00002a30", "0x00000000")))
print("  après préparation :", [e["detail"] for e in apres["etapes"] if e["id"] == "prolongee"][0])
HIB_EN = HIB_FR.replace("Index du paramètre d'alimentation secteur actuel", "Current AC Power Setting Index").replace(
    "Index du paramètre d'alimentation sur batterie actuel", "Current DC Power Setting Index")
print("  Windows en anglais :", A.analyser(dict(wifi_seul, prolongee=HIB_EN))["prolongee"])
sans = "Les états de veille suivants sont disponibles sur ce système :\n    Veille (S3)\n\nLes états de veille suivants ne sont pas disponibles sur ce système :\n    Mettre en veille prolongée\n"
print("  veille prolongée désactivée sur le PC :", A.analyser(dict(wifi_seul, veille=sans, prolongee=""))["prolongee"])
print("  réponse illisible :", A.analyser(dict(wifi_seul, prolongee="Accès refusé"))["prolongee"],
      "| étape ajoutée :", any(e["id"] == "prolongee" for e in A.analyser(dict(wifi_seul, prolongee="x"))["etapes"]))

print("\n=== 4) préparation : seulement la carte câble, noms échappés")
sc = A.script_preparation("Ethernet 'Bureau'", 'Realtek PCIe "GbE"')
print("  ", [l[:70] for l in sc.splitlines()])
print("  aucune autre commande que réseau et réveil :", all(l.split()[0] in ("$ErrorActionPreference", "Set-NetAdapterPowerManagement", "Get-NetAdapterAdvancedProperty", "powercfg") for l in (sc + "\n" + A.script_preparation("Wi-Fi", "x", True)).splitlines()))

print("\n=== 5) paquet magique (Wake-on-LAN)")
p = A.paquet_magique("A1:B2:C3:D4:E5:F6")
print("  102 octets, 6×FF puis 16× l'adresse :", len(p) == 102 and p[:6] == b"\xff" * 6 and p[6:12] == bytes.fromhex("A1B2C3D4E5F6") and p[-6:] == p[6:12])
try:
    A.paquet_magique("pas-une-adresse")
except ValueError as e:
    print("  adresse invalide refusée :", e)
rec = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); rec.bind(("127.0.0.1", 0)); rec.settimeout(3)
A.envoyer_reveil("a1-b2-c3-d4-e5-f6", "127.0.0.1", rec.getsockname()[1])
print("  envoyé et reçu à l'identique :", rec.recvfrom(200)[0] == p); rec.close()

print("\n=== 6) appli du téléphone : infos gardées, mise en veille confirmée seulement")
A._etat["diagnostic"] = r
VEILLES = []
A.mettre_en_veille = lambda delai_s=4.0: (VEILLES.append(delai_s), "Mise en veille dans quelques secondes.")[1]


class FauxCtrl:
    def __init__(self):
        self._verrou = threading.Lock(); self.traitement_en_cours = False; self.etat = "veille"; self.notifs = []
    def stats(self): return {"ia": True, "modele": "x", "cpu": 10, "ram": 20, "disque": 30, "batterie": None, "minuteurs": []}
    def agenda_donnees(self): return {"agenda": [], "taches": []}
    def routines(self): return []
    def publier(self, *a, **k): pass
    def definir_etat(self, e): self.etat = e
    def _sortie(self, *a): pass
    def _terminer_traitement(self): self.traitement_en_cours = False
    def _toast(self, *a): pass


s = socket.socket(); s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]; s.close()
j.CONFIG["telephone_port"] = port
T = M.Telephone(FauxCtrl())
T.demarrer()
B = f"http://127.0.0.1:{port}"
jeton = requests.post(B + "/api/appairer", json={"code": T.nouveau_code()["brut"], "nom": "iPhone"}).json()["jeton"]
H = {"Authorization": "Bearer " + jeton}
info = requests.get(B + "/api/etat", headers=H).json().get("allumage") or {}
print("  état envoyé au téléphone :", {k: v for k, v in info.items() if k not in ("veille_possible", "repos_possible")}, "| veille possible = Windows :", info.get("veille_possible") == (os.name == "nt"))
print("  sans être appairé :", requests.post(B + "/api/allumage", json={"action": "veille", "confirme": True}).status_code)
print("  sans confirmation :", requests.post(B + "/api/allumage", headers=H, json={"action": "veille"}).status_code,
      requests.post(B + "/api/allumage", headers=H, json={"action": "repos"}).status_code)
print("  autre action :", requests.post(B + "/api/allumage", headers=H, json={"action": "eteindre", "confirme": True}).status_code)
r2 = requests.post(B + "/api/allumage", headers=H, json={"action": "veille", "confirme": True})
print("  confirmé :", r2.status_code, r2.json().get("message"), "| veille demandée :", len(VEILLES) == 1)
print("  nom du raccourci (réglage, sans saut de ligne) :", repr(A.regler("raccourci", "Allume\nmon PC\n")["raccourci"]))
T.arreter() if hasattr(T, "arreter") else None

print("\n=== 7) réveil détecté (l'horloge saute) -> le téléphone est prévenu")
POUSSES = []
j.pousser_alerte = lambda t: POUSSES.append(t)
A._annoncer_reprise.__globals__["time"] = type("T", (), {"sleep": staticmethod(lambda s: None), "time": staticmethod(time.time)})
A._annoncer_reprise()
A._annoncer_reprise.__globals__["time"] = time
print("  notification :", POUSSES)

print("\n=== 8) mode repos (appels Windows simulés et enregistrés)")
APPELS = []
class Fonction:
    def __init__(s, nom): s.nom = nom
    def __call__(s, *a): APPELS.append((s.nom, a)); return 1
class Lib:
    def __getattr__(s, nom): return Fonction(nom)
ENTREE = [1000]
A._windows = lambda: (None, Lib(), Lib())
A.derniere_entree = lambda: ENTREE[0]
A.os = type("O", (), {"name": "nt", "path": os.path, "environ": os.environ})
j.CONFIG["allumage_verrouiller"] = True
print("  entrée :", A.entrer_repos(delai_s=0))
def jusqua(f, s=30):                       # attend un résultat au lieu d'un temps fixe (serveur de tests parfois très lent)
    fin = time.time() + s
    while time.time() < fin and not f():
        time.sleep(0.03)


jusqua(lambda: {"PostMessageW", "SetThreadExecutionState"} <= {n for n, _ in APPELS}); time.sleep(0.2)
print("  appels :", [n for n, _ in APPELS], "| écran éteint :", ("PostMessageW", (0xFFFF, 0x0112, 0xF170, 2)) in APPELS)
print("  Windows empêché de s'endormir :", ("SetThreadExecutionState", (A.ES_CONTINUOUS | A.ES_SYSTEM_REQUIRED,)) in APPELS, "| état envoyé à l'appli :", A.infos_telephone()["repos"])
A._repos["debut"] -= 10
ENTREE[0] = 2000                                         # quelqu'un touche la souris
jusqua(lambda: not A._repos["actif"] and APPELS[-1] == ("SetThreadExecutionState", (A.ES_CONTINUOUS,)))
print("  souris touchée -> fin du repos :", not A._repos["actif"], "| Windows peut se rendormir :", APPELS[-1] == ("SetThreadExecutionState", (A.ES_CONTINUOUS,)))
APPELS.clear()
print("  depuis le téléphone :", A.entrer_repos(delai_s=0).split(":")[0], "->", A.reveiller(), "| écran rallumé :", [n for n, _ in APPELS if n in ("mouse_event", "SetThreadExecutionState")][:3])
A.entrer_repos(delai_s=0); jusqua(lambda: A._repos["actif"]); time.sleep(0.2)
j._local_lecteur.capture = []                             # un message envoyé depuis le téléphone
A.nouveau_tour()
print("  message du téléphone : l'écran reste éteint :", A._repos["actif"])
del j._local_lecteur.capture
A.nouveau_tour()
print("  commande devant le PC (voix, clavier) : réveil :", not A._repos["actif"])
for phrase in ("mode repos", "Happy, mets-toi en repos", "passe en repos", "repose-toi", "je vais me reposer"):
    A._repos["actif"] = False
    print(f"  {phrase!r:28} ->", "repos" if A.traiter_reflexe(phrase.lower(), phrase) else "rien")
A._repos["actif"] = False
if A._repos["arret"]: A._repos["arret"].set()
