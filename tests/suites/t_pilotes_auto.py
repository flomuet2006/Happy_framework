import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# 6.13 : pilotes cherchés seul (catalogue Microsoft + catalogue HP), téléchargés, VÉRIFIÉS, installés après un « oui ».
# Windows, Internet et les signatures sont SIMULÉS : rien n'est téléchargé ni installé.
import sys, os, time, json, hashlib, shutil
os.environ["HOME"] = os.path.abspath("home_pilotes_auto_%d" % int(time.time())); os.makedirs(os.environ["HOME"], exist_ok=True)
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE", "JARVIS_SANS_BILAN",
          "JARVIS_SANS_PILOTES_AUTO"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE)
import happy as j
import happy_docteur as DR
import happy_pilotes as P

WIFI = "PCI\\VEN_10EC&DEV_C822&SUBSYS_85F7103C&REV_00"
INV = {"ok": True, "build": "26100", "version_windows": "24H2", "arch": "AMD64", "carte_mere": "8A16", "fabricant": "HP",
       "modele": "HP Pavilion Gaming Laptop 15-dk2xxx", "appareils": [
           {"nom": "Realtek RTL8822CE 802.11ac PCIe Adapter", "materiel": WIFI, "instance": WIFI + "\\4&1A2B", "classe": "NET",
            "version": "2024.0.10.137", "date": "2021-03-04"},
           {"nom": "Realtek Bluetooth Adapter", "materiel": "USB\\VID_0BDA&PID_B00C&REV_0000", "classe": "Bluetooth", "version": "1.9.1050.3000"},
           {"nom": "Realtek Audio", "materiel": "HDAUDIO\\FUNC_01&VEN_10EC&DEV_0236&SUBSYS_103C85F7", "classe": "MEDIA", "version": "6.0.9500.1"},
           {"nom": "Clavier HID", "materiel": "HID\\VID_046D&PID_C31C", "classe": "Keyboard", "version": "10.0.1"}]}


def ligne(guid, titre, produits, classement, date, ver, taille, r):
    """Une ligne du tableau de résultats, au format réel de catalog.update.microsoft.com/Search.aspx."""
    c = lambda n, x: f'<td class="resultsbottomBorder resultspadding" id="{guid}_C{n}_R{r}">\n  {x}\n</td>'
    return (f'<tr id="{guid}_R{r}" style="border-width:0px;">' + c(0, "") +
            c(1, f"<a id='{guid}_link' href=\"javascript:void(0);\" onclick='goToDetails(\"{guid}\");'>\n {titre}\n</a>") + c(2, produits) +
            c(3, classement) + c(4, date) + c(5, ver) +
            c(6, f'<span id="{guid}_size">1 MB</span> <span class="noDisplay" id="{guid}_originalSize">{taille}</span>') +
            c(7, f'<input id="{guid}" class="flatLightBlueButton" type="button" value=\'Download\' />') + "\n</tr>")


G_NEUF, G_VIEUX, G_ARM, G_W10 = ("3f2504e0-4f89-11d3-9a0c-0305e82c3301", "11111111-2222-3333-4444-555555555555",
                                 "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee", "99999999-8888-7777-6666-555555555555")
PAGE_WIFI = ('<table id="ctl00_catalogBody_updateMatches"><tr id="headerRow"><td>Title</td></tr>'
             + ligne(G_NEUF, "Realtek Semiconductor Corp. - Net - 2024.10.231.0", "Windows 11 Client, version 24H2 and later, Servicing Drivers",
                     "Drivers (Networking)", "6/12/2025", "2024.10.231.0", 8123456, 1)
             + ligne(G_VIEUX, "Realtek Semiconductor Corp. - Net - 2023.0.10.100", "Windows 11 Client, version 22H2 and later, Servicing Drivers",
                     "Drivers (Networking)", "2/1/2023", "2023.0.10.100", 7000000, 2)
             + ligne(G_ARM, "Realtek - Net - ARM64 - 2025.1.1.1", "Windows 11 Client ARM64, version 24H2", "Drivers (Networking)", "1/1/2026", "2025.1.1.1", 1, 3)
             + ligne(G_W10, "Realtek - Net - 2025.2.2.2", "Windows 10, version 1903 and later, Servicing Drivers", "Drivers (Networking)", "1/1/2026", "n/a", 1, 4)
             + "</table>")
DIALOGUE = ("downloadInformation[0].updateID ='%s';\ndownloadInformation[0].files[0].url = "
            "'http://catalog.s.download.windowsupdate.com/d/msdownload/update/driver/drvs/2025/06/abc_def.cab';" % G_NEUF)
REF_HP = """<?xml version="1.0" encoding="UTF-8"?><ImagePal><Devices>
<Device><ClassName>MEDIA</ClassName><DeviceId>HDAUDIO\\FUNC_01&amp;VEN_10EC&amp;DEV_0236&amp;SUBSYS_103C85F7</DeviceId><HardwareId />
 <DriverVersion>6.0.9800.1</DriverVersion><Solutions><UpdateInfo IdRef="sp157440" /></Solutions></Device>
<Device><ClassName>Net</ClassName><DeviceId>PCI\\VEN_10EC&amp;DEV_C822</DeviceId><HardwareId />
 <DriverVersion>2023.0.10.1</DriverVersion><Solutions><UpdateInfo IdRef="sp150000" /></Solutions></Device>
<Device><ClassName>System</ClassName><DeviceId>PCI\\VEN_8086&amp;DEV_A0EF</DeviceId><HardwareId />
 <DriverVersion>99.0.0.0</DriverVersion><Solutions><UpdateInfo IdRef="sp160385" /></Solutions></Device>
</Devices><Solutions>
<UpdateInfo><Id>sp157440</Id><Name>Realtek HD Audio Driver</Name><Category>Driver - Audio</Category><Version>6.0.9800.1</Version>
 <SilentInstall>HPUP.exe</SilentInstall><Url>ftp.hp.com/pub/softpaq/sp157001-157500/sp157440.exe</Url>
 <SHA256>%s</SHA256><Size>172271600</Size><DateReleased>2025-03-21</DateReleased><SupportedOS>W11, W11_22H2, W11_23H2</SupportedOS></UpdateInfo>
<UpdateInfo><Id>sp150000</Id><Name>Realtek WLAN (ancien)</Name><Category>Driver - Network</Category><Version>2023.0.10.1</Version>
 <SilentInstall>HPUP.exe</SilentInstall><Url>ftp.hp.com/pub/softpaq/sp149501-150000/sp150000.exe</Url>
 <SHA256>%s</SHA256><DateReleased>2023-01-01</DateReleased><SupportedOS>W11</SupportedOS></UpdateInfo>
<UpdateInfo><Id>sp160385</Id><Name>BIOS piège</Name><Category>BIOS - System Firmware</Category><Version>F.99</Version>
 <SilentInstall>x</SilentInstall><Url>ftp.hp.com/pub/softpaq/sp160001-160500/sp160385.exe</Url><SHA256>%s</SHA256><SupportedOS>W11</SupportedOS></UpdateInfo>
</Solutions></ImagePal>"""
CONTENU_HP = b"MZ faux SoftPaq HP"
CONTENU_CAB = b"MSCF faux cab Microsoft"
SHA_HP = hashlib.sha256(CONTENU_HP).hexdigest()
REF_HP = REF_HP % (SHA_HP.upper(), "a" * 64, "b" * 64)

APPELS = []


def faux_http(url, data=None, timeout=30, limite=0):
    APPELS.append(url.split("?")[0].rsplit("/", 1)[-1] + ("?" + url.split("?q=")[1] if "?q=" in url else ""))
    if "Search.aspx" in url:
        return PAGE_WIFI.encode() if "VEN_10EC%26DEV_C822" in url else b"<html>no results</html>"
    if "DownloadDialog.aspx" in url:
        return DIALOGUE.encode()
    if "hpia.hpcloud.hp.com" in url:
        if "_64_11.0.24h2.cab" in url:
            raise OSError("HTTP Error 404: Not Found")
        return REF_HP.encode()
    raise OSError("inattendu " + url)


P._http = faux_http
CONTENUS = {"catalogue": CONTENU_CAB, "hp": CONTENU_HP}


def faux_telecharger(url, chemin, source):
    if not P._HOTES_OK[source].match(url):
        raise ValueError("adresse de téléchargement refusée")
    os.makedirs(os.path.dirname(chemin), exist_ok=True)
    open(chemin, "wb").write(CONTENUS[source])
    return hashlib.sha256(CONTENUS[source]).hexdigest()


P._telecharger = faux_telecharger
SIG = {"catalogue": {"statut": "Valid", "signataire": "CN=Microsoft Windows Hardware Compatibility Publisher, O=Microsoft Corporation, C=US"},
       "hp": {"statut": "Valid", "signataire": "CN=HP Inc., O=HP Inc., L=Palo Alto, C=US"}}
P._signature = lambda chemin: SIG["catalogue" if chemin.endswith(".cab") else "hp"]
INF = {"texte": "[Version]\nSignature=\"$WINDOWS NT$\"\nClass=Net\nDriverVer = 06/12/2025,2024.10.231.0\n[Realtek.NTamd64]\n"
                "%RTL8822CE.DeviceDesc% = RTL8822CE, PCI\\VEN_10EC&DEV_C822&SUBSYS_85F7103C\n"}


def faux_deplier(cab, dossier):
    os.makedirs(dossier, exist_ok=True)
    open(os.path.join(dossier, "netrtwlane.inf"), "w", encoding="utf-16").write(INF["texte"])


P._deplier = faux_deplier

print("=== 1) versions, identifiants, recherches")
print("   2024.10.231.0 > 2024.0.10.137 :", P.plus_recente("2024.10.231.0", "2024.0.10.137"), "| 6.0.9500.1 > 6.0.9800.1 :", P.plus_recente("6.0.9500.1", "6.0.9800.1"),
      "| « n/a » :", P.plus_recente("n/a", "1.0"))
print("   recherches pour la carte Wi-Fi :", P.requetes_catalogue(WIFI))
print("   appareils cherchés (réseau d'abord, pas le clavier) :", [a["nom"][:22] for a in P.appareils_utiles(INV)])

print("\n=== 2) catalogue Microsoft : lecture du tableau, bon Windows, bonne architecture, plus récent seulement")
lignes = P.lire_recherche_catalogue(PAGE_WIFI)
print("   lignes lues :", [(l["titre"][-14:], l["date"], l["version"], l["taille"]) for l in lignes])
c = P.chercher_catalogue(INV["appareils"][0], windows11=True)
print("   retenu :", c["id"] == G_NEUF, c["version"], "| actuel :", c["version_actuelle"], "| matériel :", c["materiel"])
print("   lien de téléchargement passé en HTTPS :", P.liens_catalogue(DIALOGUE))
for u in ("http://catalog.s.download.windowsupdate.com/x.cab", "https://pirate.example/x.cab", "https://download.windowsupdate.com.pirate.example/x.cab",
          "https://catalog.s.download.windowsupdate.com/d/msdownload/x.cab"):
    print(f"   {u[:62]:62} -> {'autorisé' if P._HOTES_OK['catalogue'].match(u) else 'refusé'}")

print("\n=== 3) catalogue HP : appareils présents, plus récents, pilotes seulement (pas de BIOS)")
print("   références essayées :", [u.rsplit("/", 1)[1] for u in P.references_hp("8A16", True, "24H2")])
hp = P.lire_reference_hp(REF_HP, INV)
print("   retenus :", [(x["id"], x["appareil"], x["version_actuelle"], "->", x["version"]) for x in hp])
print("   modèle non HP -> pas de recherche HP :", P.chercher_hp(dict(INV, fabricant="Dell Inc."), "x"))

print("\n=== 4) le Docteur cherche partout (Windows Update n'a rien)")
DR.WINDOWS = True
MESURE = {"t": time.time(), "windows": True, "disques": [{"lettre": "C", "libre": 200 * DR.GO, "total": 476 * DR.GO}],
          "memoire": {"totale": 16 * DR.GO, "libre": 8 * DR.GO}, "pc": {"fabricant": "HP", "modele": INV["modele"]}, "cartes": []}
DR.mesurer = lambda: dict(MESURE, t=time.time(), latence={"ms": 18.0, "echecs": 0, "essais": 6})
SCRIPTS = []


def faux_ps(script, timeout=120):
    SCRIPTS.append(script)
    if "Win32_PnPSignedDriver" in script:
        return json.dumps(INV)
    return json.dumps({"ok": True, "pilotes": []})


DR._powershell = faux_ps
DR.analyser_maintenant()
r = DR.chercher_pilotes()
print("  ", r["message"])
print("   recherches au catalogue :", [a for a in APPELS if a.startswith("Search")])
recos = DR._etat["analyse"]["categories"]["pilotes"]["recos"]
for x in recos:
    print(f"   - {x['id'][:24]:24} | {x['titre'][:66]} | coché : {x['coche']}")

print("\n=== 5) surveillance : télécharge + VÉRIFIE avant de demander, ne touche à rien sans « oui »")
ANNONCES, APPLIQUES = [], []
DR._annoncer = lambda r: ANNONCES.append(r["message"])
vrai_appliquer = DR.appliquer
DR.appliquer = lambda ids: APPLIQUES.append(ids) or {"ok": True, "message": "fait"}
DR._pilotes_en_fond(auto=True)
print("   annonce :", ANNONCES[-1][:230])
cands = DR._etat["pilotes"]["autres"]
print("   prêts :", [(c["source"], c.get("pret"), os.path.basename(c.get("fichier", ""))) for c in cands])
print("   rien d'installé tant que tu n'as rien dit :", APPLIQUES == [], "| aucune commande admin lancée :",
      not any("pnputil" in s or "RunAs" in s for s in SCRIPTS))
n = len(ANNONCES)
DR._pilotes_en_fond(auto=True)
print("   2e passage, rien de neuf -> silencieux :", len(ANNONCES) == n)
DR.nouveau_tour()
print("   « oui » ->", DR.traiter_reflexe("oui", "oui"))
for _ in range(600):
    if APPLIQUES:
        break
    time.sleep(0.05)
print("   installés :", APPLIQUES)
DR.appliquer = vrai_appliquer

print("\n=== 6) vérifications : un fichier douteux est supprimé, jamais proposé")
D = DR._dossier_pilotes()
for nom, regle, attendu in (
        ("signature d'un autre éditeur", lambda: SIG.__setitem__("catalogue", {"statut": "Valid", "signataire": "CN=Pirate Corp"}), "catalogue"),
        ("signature invalide", lambda: SIG.__setitem__("hp", {"statut": "HashMismatch", "signataire": "CN=HP Inc."}), "hp"),
        ("empreinte HP différente", lambda: CONTENUS.__setitem__("hp", b"MZ autre fichier"), "hp"),
        ("le .inf ne nomme pas la carte", lambda: INF.__setitem__("texte", "[Version]\nDriverVer = 01/01/2025,2025.1.0.0\nPCI\\VEN_8086&DEV_1234\n"), "catalogue")):
    sauve = (dict(SIG), dict(CONTENUS), dict(INF))
    regle()
    cand = dict(next(x for x in cands if x["source"] == attendu), pret=False)
    P.preparer(cand, D)
    print(f"   {nom:32} -> prêt : {cand['pret']} | {cand.get('refus', '')[:70]} | fichier gardé : {os.path.exists(cand.get('fichier') or '') and cand['pret']}")
    SIG.update(sauve[0]); CONTENUS.update(sauve[1]); INF.update(sauve[2])

print("\n=== 7) commande admin : écrite à l'avance, revérifie sur une copie protégée")
cat = next(x for x in cands if x["source"] == "catalogue")
cmd = P.commande_admin(cat, D)
print("   copie dans Windows\\Temp puis empreinte puis signature puis pnputil :",
      cmd.index("Copy-Item") < cmd.index("Get-FileHash") < cmd.index("Get-AuthenticodeSignature") < cmd.index("pnputil"))
print("   empreinte revérifiée :", cat["sha256"].upper() in cmd, "| signataire Microsoft exigé :", "O=Microsoft Corporation" in cmd)
hpc = next(x for x in cands if x["source"] == "hp")
cmd = P.commande_admin(hpc, D)
print("   SoftPaq HP : signataire HP exigé :", "HP Inc" in cmd, "| aucune commande venant du catalogue HP :", "HPUP" not in cmd)
for nom, modif in (("fichier hors du dossier de HAPPY", {"fichier": "/tmp/pirate.cab"}), ("guillemet dans le chemin", {"fichier": D + "/x';Stop-Computer;'.cab"}),
                   ("empreinte piégée", {"sha256": "x'; Remove-Item C:\\ ;'"}), ("identifiant piégé", {"id": "x'; Stop-Computer; '"})):
    try:
        P.commande_admin(dict(cat, **modif), D); print(f"   {nom:32} -> accepté ?!")
    except ValueError as e:
        print(f"   {nom:32} -> refusé ({e})")
rec = next(x for x in DR._etat["analyse"]["categories"]["pilotes"]["recos"] if x["id"].startswith("pilote_cat:"))
sv = {}
print("   par le Docteur :", DR.commandes_admin(rec, sv)[0][:40], "| sauvegarde :", sv)

print("\n=== 8) après l'installation : Internet marche-t-il encore ?")
print("  ", DR._verifier_internet({"latence": {"ms": 21.0}}))
DR.time = type("T", (), {"sleep": staticmethod(lambda s: None), "time": staticmethod(time.time)})
DR.mesurer_latence = lambda: {"ms": None}
print("  ", DR._verifier_internet({"latence": {"ms": None}})[:80])
DR.time = time

print("\n=== 9) réglage : surveillance activable / désactivable")
print("   par défaut :", DR.etat()["pilotes_auto"], "|", DR.regler("pilotes_auto", False), "->", DR.etat()["pilotes_auto"])
shutil.rmtree(D, ignore_errors=True)
