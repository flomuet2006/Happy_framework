import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# Scanner du PC (happy_scanner) : compteurs de Windows, coupable d'un ralentissement, démarrage, banc d'essai.
# Les compteurs et journaux de Windows sont simulés ; les mesures psutil sont réelles mais seule leur FORME est affichée.
import sys, os, time, json, tempfile
os.environ["HOME"] = os.path.abspath("home_scanner_%d" % int(time.time())); os.makedirs(os.environ["HOME"], exist_ok=True)
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE", "JARVIS_SANS_BILAN"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE)
import happy as j
import happy_scanner as S
import happy_docteur as DR
MO, GO = S.MO, S.GO

print("=== 1) compteurs de Windows -> carte graphique, fréquence réelle, chaleur, bridage")
brut = {"gpu_moteurs": {"3D": 62.5, "Copy": 1.0, "VideoDecode": 12.0, "Compute_0": 0}, "gpu_pid": {"4321": 58.0, "999": 4.5, "x": 3},
        "gpu_memoire": 2 * GO + 300 * MO,
        "thermique": [{"nom": "\\_TZ.CPUZ", "kelvin": 351.2, "limite": 82, "raisons": 1}, {"nom": "\\_TZ.BATZ", "kelvin": 305.0, "limite": 100}],
        "perf_cpu": 138.5, "freq_base": 2900}
print("  ", S.lire_compteurs(brut, 12))
print("   rien (PC sans ces compteurs) :", S.lire_compteurs({}, 8))
print("   zone thermique absurde ignorée :", S.lire_compteurs({"thermique": {"nom": "z", "kelvin": 0, "limite": 100}}, 8))
print("   plusieurs GPU au-delà de 100 % : plafonné :", S.lire_compteurs({"gpu_moteurs": {"3D": 180}}, 8)["gpu"])

pdh = {"gpu_moteur": [("pid_4321_luid_0x0_0x1_phys_0_eng_0_engtype_3D", 55.0), ("pid_4321_luid_0x0_0x1_phys_0_eng_1_engtype_VideoDecode", 9.0),
                     ("pid_77_luid_0x0_0x1_phys_0_eng_0_engtype_3D", 6.0), ("pid_10_luid_0x0_0x1_phys_0_eng_0_engtype_Copy", 0.0)],
       "gpu_dediee": [("luid_0x0_0x1_phys_0", 128 * MO)], "gpu_partagee": [("luid_0x0_0x1_phys_0", 900 * MO)],
       "zone_temp": [("\\_TZ.THM0", 341.0)], "zone_limite": [("\\_TZ.THM0", 100.0)],
       "perf_cpu": [("_Total", 121.0)], "freq_base": [("_Total", 2400.0)],
       "proc_cpu": [("TiWorker", 612.0), ("svchost#3", 8.0), ("_Total", 790.0), ("Idle", 10.0)],
       "proc_id": [("TiWorker", 5120.0), ("svchost#3", 1400.0), ("_Total", 0.0), ("Idle", 0.0)],
       "proc_io": [("TiWorker", 31 * MO), ("svchost#3", 0.0)], "proc_ram": [("TiWorker", 210 * MO), ("svchost#3", 40 * MO)]}
c, procs = S.depuis_pdh(pdh)
print("   compteurs lus par PDH :", c)
print("   par processus :", procs)
print("   -> scanner :", S.lire_compteurs(c, 8))
print("   PDH vide :", S.depuis_pdh({}))

print("\n=== 2) coupable d'un ralentissement qui DURE")
progs = [{"nom": "chrome.exe", "cpu": 12.0, "ram": 3 * GO, "disque": 1 * MO, "gpu": 2, "protege": False, "happy": False},
         {"nom": "Code.exe", "cpu": 71.0, "ram": 1 * GO, "disque": 80 * MO, "gpu": 0, "protege": False, "happy": False},
         {"nom": "python.exe", "cpu": 95.0, "ram": GO, "disque": 0, "gpu": 0, "protege": True, "happy": True},
         {"nom": "svchost.exe", "cpu": 5.0, "ram": 7 * GO, "disque": 0, "gpu": 0, "protege": True, "happy": False}]
h = [(100 + i, 93, 60, 10) for i in range(5)]
print("   processeur :", S.coupable(h, progs))
print("   avec bridage :", S.coupable(h, progs, 18)["texte"])
print("   pic d'une seconde (pas un ralentissement) :", S.coupable([(100, 20, 60, 0), (101, 20, 60, 0), (102, 99, 60, 0)], progs))
print("   mémoire :", S.coupable([(100 + i, 30, 94, 0) for i in range(4)], progs))
print("   disque :", S.coupable([(100 + i, 30, 50, 97) for i in range(4)], progs)["texte"])
print("   trop peu de mesures :", S.coupable(h[:2], progs))
sys_ = [{"nom": "TiWorker.exe", "cpu": 78.0, "ram": GO, "disque": 0, "gpu": 0, "protege": True, "happy": False, "explication": S.EXPLICATIONS["tiworker.exe"]}]
print("   composant de Windows expliqué :", S.coupable(h, sys_)["texte"])

print("\n=== 3) protections")
for n in ("TiWorker.exe", "explorer.exe", "SVCHOST.EXE", "MsMpEng.exe", "python.exe", "HappyWeb.exe", "chrome.exe", "Discord.exe", "vgc.exe"):
    print(f"   {n} protégé :", S.est_protege(n))
d = S.Direct()
print("   calmer un composant du système :", d.calmer("csrss.exe"))
print("   fermer HAPPY :", d.fermer("python.exe"))
print("   calmer une appli fermée :", d.calmer("appli-qui-n-existe-pas.exe"))

print("\n=== 4) mesures en direct (forme seulement : les valeurs sont celles de cette machine)")
a = d.instantane(); time.sleep(0.4); b = d.instantane()
print("   clés :", sorted(k for k in b if k not in ("t", "batterie", "chaleur", "chaleur_zone", "freq_base", "freq_mhz", "gpu", "gpu_memoire", "gpu_moteurs")))   # selon le PC
print("   cpu entre 0 et 100 :", 0 <= b["cpu"] <= 100, "| un chiffre par cœur :", len(b["cpu_coeurs"]) == b["coeurs"])
print("   débits disque/réseau calculés au 2e passage :", "reseau" in b and b["reseau"]["recu"] >= 0)
print("   radar : programmes regroupés par nom :", isinstance(b["programmes"], list) and all({"nom", "cpu", "ram", "disque", "gpu", "nb", "protege"} <= set(p) for p in b["programmes"]))
print("   HAPPY repéré et protégé :", any(p["happy"] and p["protege"] for p in b["programmes"]) or not b["programmes"])
print("   par le Docteur PC :", sorted(k for k in DR.regler("direct") if k in ("ok", "cpu", "ram", "programmes")))

print("\n=== 5) démarrage (journal Diagnostics-Performance simulé)")
J = {"ok": True, "evenements": [
    {"t": "2026-12-18T08:01:10", "id": 100, "d": {"BootTime": "41250", "MainPathBootTime": "15100", "BootPostBootTime": "26150", "BootNumStartupApps": "14"}},
    {"t": "2026-12-17T08:00:40", "id": 100, "d": {"BootTime": "38900", "MainPathBootTime": "14800", "BootPostBootTime": "24100", "BootNumStartupApps": "14"}},
    {"t": "2026-12-15T08:00:00", "id": 100, "d": {"BootTime": "0"}},
    {"t": "2026-12-18T08:01:10", "id": 101, "d": {"Name": "Discord.exe", "FriendlyName": "Discord", "TotalTime": "9100", "DegradationTime": "6200"}},
    {"t": "2026-12-17T08:00:40", "id": 101, "d": {"Name": "Discord.exe", "FriendlyName": "Discord", "TotalTime": "8000", "DegradationTime": "4800"}},
    {"t": "2026-12-17T08:00:40", "id": 103, "d": {"Name": "AsusUpdate", "FriendlyName": "Service de mise à jour ASUS", "DegradationTime": "3100"}},
    {"t": "2026-12-16T08:00:40", "id": 102, "d": {"Name": "rtwlane.sys", "FriendlyName": "Realtek Wi-Fi", "DegradationTime": "0"}},
]}
r = S.analyser_demarrage(J)
print("   derniers :", r["demarrages"])
print("   moyenne, dernier, verdict :", r["moyenne_s"], r["dernier_s"], r["verdict"])
print("   ralentisseurs :", r["freins"])
anciens = {"evenements": [{"t": f"2026-11-{10 + i}T08:00:00", "id": 100, "d": {"BootTime": str(25000 + 500 * i)}} for i in range(5)] + J["evenements"][:2]
           + [{"t": f"2026-12-0{i}T08:00:00", "id": 100, "d": {"BootTime": "52000"}} for i in range(1, 4)]}
r2 = S.analyser_demarrage(anciens)
print("   tendance : 5 derniers", r2["moyenne_s"], "s contre", r2["avant_s"], "s avant")
print("   journal vide :", S.analyser_demarrage({}))
_w, S.WINDOWS = S.WINDOWS, False
print("   hors Windows :", S.lire_demarrage())
S.WINDOWS = _w

print("\n=== 6) banc d'essai")
print("   types de disque :", [S.genre_disque(b, m) for b, m in (("NVMe", "SSD"), ("SATA", "SSD"), ("SATA", "HDD"), ("17", "4"), ("SATA", "4"), ("USB", "Unspecified"))])
print("   courbe stable :", S.analyser_courbe(400, [3000, 3100, 3100, 3080, 3090, 3070, 3060, 3075], 8))
chaud = S.analyser_courbe(410, [3200, 3300, 3290, 3310, 3000, 2700, 2500, 2400, 2380, 2390], 12)
print("   courbe qui s'effondre :", chaud)
print("   test trop court :", S.analyser_courbe(400, [3000, 3100], 8))
R = {"disque": {"lecture": 610, "ecriture": 420, "aleatoire_iops": 9200, "latence_ms": 0.11}, "processeur": chaud, "memoire": {"copie_go_s": 9.4}}
for n, t in S.verdict_banc(R, "nvme"):
    print(f"   [{n}] {t}")
prec = {"quand": "02/12/2026 21:00", "disque": {"lecture": 2900}, "processeur": {"tous": 3100}, "memoire": {"copie_go_s": 9.6}}
for n, t in S.verdict_banc({"disque": {"lecture": 2100}, "processeur": {"tous": 2950, "perte_chaleur": 4, "echelle": 7.4, "coeurs": 12}, "memoire": {"copie_go_s": 9.5}}, "nvme", prec):
    print(f"   [{n}] {t}")
print("   disque dur normal :", S.verdict_banc({"disque": {"lecture": 140, "ecriture": 120}}, "hdd"))
dossier = tempfile.mkdtemp()
_w, S.WINDOWS = S.WINDOWS, False
t = S.tester_disque(dossier, 8 * MO, MO)
S.WINDOWS = _w
print("   vrai petit test disque (hors Windows) :", sorted(t), "| fichier supprimé :", os.listdir(dossier) == [])
p = S.tester_processeur(2.0)
print("   vrai test processeur court :", sorted(p), p["un_coeur"] > 0)
print("   vrai test mémoire :", sorted(S.tester_memoire()))
print("   historique :", S.lire_historique(j.DOSSIER_DONNEES))
S.ecrire_historique(j.DOSSIER_DONNEES, [{"quand": "a"}, {"quand": "b"}])
print("   écrit puis relu :", S.lire_historique(j.DOSSIER_DONNEES))
print("   état du banc :", {k: v for k, v in DR.regler("banc_etat").items() if k != "historique"})
print("   action inconnue :", S.regler("n_importe_quoi"))
print("fin")
os._exit(0)
