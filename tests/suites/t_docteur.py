import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# 6.0 : Docteur PC. Fausse mesure Windows (aucune commande système lancée), vrais nettoyages dans un dossier de test.
import sys, os, time, json, datetime
os.environ["HOME"] = os.path.abspath("home_docteur_%d" % int(time.time())); os.makedirs(os.environ["HOME"], exist_ok=True)
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE", "JARVIS_SANS_BILAN"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE)
import happy as j
import happy_docteur as DR
MO, GO = DR.MO, DR.GO
MAINTENANT = datetime.datetime(2026, 11, 21, 15, 0)
MESURE = {
    "t": time.time(), "windows": True,
    "disques": [{"lettre": "C", "libre": int(38 * GO), "total": int(476 * GO)}, {"lettre": "D", "libre": 300 * GO, "total": 900 * GO}],
    "ssd": {"nom": "SK hynix", "type": "SSD"},
    "dossiers": {"temp_utilisateur": int(2.4 * GO), "temp_windows": 350 * MO, "maj_windows": int(3.1 * GO), "dumps": 20 * MO,
                 "cache_edge": 900 * MO, "cache_chrome": 0, "miniatures": 120 * MO, "corbeille": int(1.5 * GO)},
    "telechargements_vieux": {"nombre": 142, "taille": int(6.2 * GO)},
    "gros_fichiers": [{"chemin": "D:\\Montages\\rush.mp4", "taille": 8 * GO}],
    "memoire": {"totale": 16 * GO, "libre": int(1.9 * GO)},
    "processus": [{"nom": "chrome", "ram": int(3.2 * GO)}, {"nom": "Discord", "ram": 900 * MO}],
    "demarrage": [{"nom": "Spotify", "commande": "%APPDATA%\\Spotify\\Spotify.exe /minimized", "ou": "HKCU:\\Software\\Microsoft\\Windows\\CurrentVersion\\Run"},
                  {"nom": "Discord", "commande": "Update.exe --processStart Discord.exe", "ou": "HKCU:\\Software\\Microsoft\\Windows\\CurrentVersion\\Run"},
                  {"nom": "SecurityHealth", "commande": "SecurityHealthSystray.exe", "ou": "HKLM:\\Software\\Microsoft\\Windows\\CurrentVersion\\Run"},
                  {"nom": "Riot Vanguard", "commande": "vgtray.exe", "ou": "HKLM:\\Software\\Microsoft\\Windows\\CurrentVersion\\Run"},
                  {"nom": "OneDrive", "commande": "OneDrive.exe /background", "ou": "HKCU:\\Software\\Microsoft\\Windows\\CurrentVersion\\Run"},
                  {"nom": "EpicGamesLauncher", "commande": "EpicGamesLauncher.exe -silent", "ou": "HKLM:\\Software\\WOW6432Node\\Microsoft\\Windows\\CurrentVersion\\Run"}],
    "cartes": [{"nom": "Wi-Fi", "description": "Realtek RTL8822CE 802.11ac PCIe Adapter", "vitesse": "433.3 Mbps", "media": "Native 802.11",
                "pilote_date": "2021-03-04", "pilote_version": "2024.0.10.137", "economie": "True", "dns": ["192.168.1.254"]}],
    "wifi": "Nom : Wi-Fi\n    SSID                   : Bbox-1234\n    Type de radio          : 802.11ac\n    Bande                  : 2,4 GHz\n"
            "    Canal                  : 6\n    Réception (Mbits/s)    : 72,2\n    Signal                 : 44%\n",
    "demarre": "2026-11-09T08:00:00", "plan": "GUID du mode de gestion de l'alimentation : 381b4222-f694-41f0-9685-ff5bb260df2e  (Utilisation normale)",
    "batterie": True, "secteur": True, "restauration": False,
    "dns_actuels": ["192.168.1.254"], "dns_mesures": {"192.168.1.254": 48.0, "1.1.1.1": 12.5, "9.9.9.9": 19.0, "8.8.8.8": 15.2},
    "latence": {"ms": 31.0, "gigue": 4.0, "echecs": 0, "essais": 6},
}
MESURE["wifi_infos"] = DR.lire_wifi(MESURE["wifi"])

print("=== 1) lecture du Wi-Fi (netsh en français)")
print("  ", MESURE["wifi_infos"])

print("\n=== 2) analyse")
a = DR.analyser(MESURE, MAINTENANT)
for nom, c in a["categories"].items():
    print(f"  [{nom}]")
    for k in c["constats"]:
        print(f"     {k['niveau']:7} {k['texte']}")
    for r in c["recos"]:
        print(f"     -> {'☑' if r['coche'] else '☐'} {r['titre']} | {r['gain']} | risque {r['risque']}{' | admin' if r['admin'] else ''}{' | annulable' if r['annulable'] else ''}")
print("   score :", a["score"], "| place à gagner (cochées) :", a["gain_espace_texte"])
print("   jamais proposés au démarrage :", [n for n in ("SecurityHealth", "Riot Vanguard", "OneDrive")
                                           if not any(r["id"] == "demarrage:" + n for r in a["categories"]["memoire"]["recos"])])

print("\n=== 3) commandes admin : fixes, noms vérifiés")
reco_dns = next(r for r in a["categories"]["reseau"]["recos"] if r["id"].startswith("dns:"))
sv = {}
cmds = DR.commandes_admin(dict(reco_dns, dns_avant=["192.168.1.254"]), sv)
print("   DNS :", cmds)
entree = {"sauvegarde": sv}
print("   annulation DNS (box en automatique) :", DR.annulation_admin(entree))
piege = dict(reco_dns, cartes=["Wi-Fi'; Remove-Item C:\\ -Recurse; '"])
try:
    DR.commandes_admin(piege, {}); print("   FAUX : nom piégé accepté")
except ValueError as e:
    print("   nom de carte piégé refusé :", e)
try:
    DR.commandes_admin({"id": "format_c"}, {}); print("   FAUX")
except ValueError as e:
    print("   réparation hors catalogue refusée :", e)
hklm = next(r for r in a["categories"]["memoire"]["recos"] if r["id"] == "demarrage:EpicGamesLauncher")
sv = {}
print("   démarrage HKLM :", DR.commandes_admin(hklm, sv), "| annulation :", DR.annulation_admin({"sauvegarde": sv}))
script = DR.script_admin([("vider_temp_windows", c) for c in DR.commandes_admin({"id": "vider_temp_windows"}, {})], "C:\\t\\r.json")
print("   script : point de restauration d'abord :", script.index("Checkpoint-Computer") < script.index("SystemRoot\\Temp"),
      "| chaque commande isolée :", script.count("try {") == 2)

print("\n=== 4) nettoyage réel d'un cache de test (sans suivre les liens, fichiers récents gardés)")
base = os.path.join(os.environ["HOME"], "faux_temp"); os.makedirs(os.path.join(base, "sous"), exist_ok=True)
garde = os.path.join(os.environ["HOME"], "mes_documents"); os.makedirs(garde, exist_ok=True)
open(os.path.join(garde, "important.txt"), "w").write("ne pas toucher")
for i in range(3):
    p = os.path.join(base, "sous", f"vieux{i}.tmp"); open(p, "wb").write(b"x" * 1000); os.utime(p, (time.time() - 3 * 86400,) * 2)
open(os.path.join(base, "recent.tmp"), "wb").write(b"y" * 500)
if os.name == "nt":                                  # sous Windows un lien demande un droit spécial ; une jonction, non
    import _winapi
    _winapi.CreateJunction(garde, os.path.join(base, "lien_vers_documents"))
else:
    os.symlink(garde, os.path.join(base, "lien_vers_documents"))
DR._racines_cache = lambda: {"vider_temp": [base], "vider_dumps": [], "vider_cache_edge": [], "vider_cache_chrome": []}
print("   résultat :", DR.reparer_sans_admin({"id": "vider_temp"}, {}))
print("   restent :", sorted(os.listdir(base)), "| documents intacts :", os.path.exists(os.path.join(garde, "important.txt")))

print("\n=== 5) appliquer : journal, avant / après, annulation")
DR.WINDOWS = False
mesures = [dict(MESURE, disques=[{"lettre": "C", "libre": int(38 * GO) + int(2.3 * GO), "total": int(476 * GO)}])]
DR.mesurer = lambda: dict(mesures[0], t=time.time())
DR._etat.update(mesure=MESURE, analyse=a)
dossier_dem = os.path.join(os.environ["HOME"], "Demarrage"); os.makedirs(dossier_dem, exist_ok=True)
raccourci = os.path.join(dossier_dem, "Steam.lnk"); open(raccourci, "w").write("lnk")
a["categories"]["memoire"]["recos"].append(DR._reco("demarrage:Steam", "Ne plus lancer « Steam » au démarrage", "", annulable=True,
                                                    programme="Steam", ou="dossier", commande=raccourci))
r = DR.appliquer(["vider_temp", "demarrage:Steam", "inexistant"])
print("  ", r["message"])
print("   journal :", [(e["id"], e["ok"], e["resultat"][:40]) for e in DR.journal()])
seq = next(e["seq"] for e in DR.journal() if e["id"] == "demarrage:Steam")
print("   raccourci retiré :", not os.path.exists(raccourci))
print("   annuler :", DR.annuler(seq)["message"], "| raccourci revenu :", os.path.exists(raccourci))
print("   annuler 2 fois :", DR.annuler(seq)["ok"])
print("   analyse trop vieille -> refus :", (DR._etat["analyse"].update(t=0) or DR.appliquer(["vider_temp"]))["message"])

print("\n=== 6) à la voix : l'IA analyse, TOI tu dis oui")
DR.mesurer = lambda: dict(MESURE, t=time.time())
FAITS = []
j._alerter = lambda *a, **k: None; j.notifier = lambda *a, **k: None
DR.appliquer = lambda ids: FAITS.append(ids) or {"ok": True, "message": "ok"}
texte = DR.docteur_pc()
print("  ", texte.splitlines()[0], "|", "Tu ne peux pas les lancer toi-même" in texte)
DR._tour[0] = DR._etat["attente"]["tour"]
print("   « oui » dans le même message :", DR.traiter_reflexe("oui", "oui"))
DR.nouveau_tour()
def jusqua(f, s=30):                       # attend un résultat au lieu d'un temps fixe (serveur de tests parfois très lent)
    fin = time.time() + s
    while time.time() < fin and not f():
        time.sleep(0.03)


print("   « oui » ensuite :", DR.traiter_reflexe("oui vas-y", "oui vas-y")); jusqua(lambda: FAITS)
print("   réparations lancées (seulement les cochées par défaut) :", FAITS[0])
print("   outil en lecture seule pour les plans :", "docteur_pc" in j._agent.LECTURE, "| depuis le téléphone :", "docteur_pc" in j.OUTILS_DISTANT)

print("\n=== progression des réparations (script admin simulé, rien n'est exécuté)")
_cmds = [("verifier_fichiers_windows", c) for c in DR.commandes_admin({"id": "verifier_fichiers_windows"}, {})] + \
        [("verifier_disque", c) for c in DR.commandes_admin({"id": "verifier_disque"}, {})]
print("   étapes :", [DR.libelle_etape(i, c) for i, c in _cmds])
_sc = DR.script_admin(_cmds, "C:\\t\\r.json", restauration=True, progression="C:\\t\\p'q.json")
print("   fichier de suivi échappé :", "$happyProg = 'C:\\t\\p''q.json'" in _sc)
print("   repères d'étape :", [l.split("'")[0].strip() for l in _sc.splitlines() if l.startswith("HappyEtape")])
print("   sorties de DISM et SFC lues pour le % :", _sc.count("| HappyPct"), "| plus rien jeté :", "| Out-Null" not in _sc)
print("   sans suivi, script inchangé :", "HappyEtape" not in DR.script_admin(_cmds, "C:\\t\\r.json"))
DR._etat["progression"] = None
DR._progresser(etape=2, total=5, nom="x", debut=1.0)
_p1 = dict(DR._etat["progression"]); DR._progresser(etape=2, total=5, nom="x", pct=40, debut=1.0)
print("   même étape : temps conservé, % mis à jour :", _p1["depuis"] == DR._etat["progression"]["depuis"], DR._etat["progression"]["pct"])
DR._progresser(etape=3, total=5, nom="y", debut=1.0)
print("   étape suivante : % remis à vide :", DR._etat["progression"]["pct"], "| dans l'état de l'interface :", "progression" in DR.etat())
DR._etat["progression"] = None

print("\n=== état envoyé à l'interface : numéroté, dans l'ordre")
_vus = []
_ancien = j.evenement_interface if hasattr(j, "evenement_interface") else None
DR._core.evenement_interface = lambda t, **d: _vus.append((d["seq"], d["en_cours"]))
DR._etat["en_cours"] = "reparation"; DR._evenement(); DR._etat["en_cours"] = ""; DR._evenement()
print("   numéros croissants :", _vus[1][0] == _vus[0][0] + 1, "| dernier état envoyé :", repr(_vus[-1][1]))
if _ancien: DR._core.evenement_interface = _ancien
