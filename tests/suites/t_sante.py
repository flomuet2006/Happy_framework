import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# Docteur PC, santé profonde (happy_sante) : plantages, disque, batterie, mises à jour, antivirus, veille.
# Les journaux de Windows sont simulés (forme exacte de la sortie de SCRIPT_SANTE) : aucune commande système lancée.
import sys, os, time, json, datetime
os.environ["HOME"] = os.path.abspath("home_sante_%d" % int(time.time())); os.makedirs(os.environ["HOME"], exist_ok=True)
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE", "JARVIS_SANS_BILAN"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE)
import happy as j
import happy_sante as S
import happy_docteur as DR

MAINTENANT = datetime.datetime(2026, 12, 18, 22, 0)


def ev(t, id_, src, p=(), msg=""):
    return {"t": t, "id": id_, "src": src, "p": list(p), "msg": msg}


SANTE = {
    "pilotes_installes": [ev("2026-12-10T19:02:11", 20001, "Microsoft-Windows-UserPnp", ["PCI\\VEN_10DE&DEV_2520&SUBSYS_88E0103C\\4&1", "nvhmi.inf_amd64_5d1c"],
                             "La gestion des pilotes a terminé le processus d'installation du pilote nvhmi.inf_amd64_5d1c pour l'ID d'instance "
                             "de périphérique PCI\\VEN_10DE&DEV_2520 avec l'état suivant : 0x0.")],
    "mises_a_jour": [ev("2026-12-02T03:10:00", 19, "Microsoft-Windows-WindowsUpdateClient", ["2026-12 Mise à jour cumulative pour Windows 11 (KB5048685)", "{a1b2}", "1"]),
                     ev("2026-12-15T03:10:00", 20, "Microsoft-Windows-WindowsUpdateClient", ["0x80070643", "Intel - Bluetooth - 23.10.0.2", "{c3}"])],
    "ecrans_bleus": [ev("2026-12-11T21:40:03", 1001, "Microsoft-Windows-WER-SystemErrorReporting", ["0x00000116 (0xffffb20f, 0xfffff8065c2a, 0x0, 0x2)", "C:\\WINDOWS\\Minidump\\121126-9046-01.dmp"]),
                     ev("2026-12-14T22:15:44", 1001, "Microsoft-Windows-WER-SystemErrorReporting", ["0x00000116 (0xffffb20f, 0xfffff8065c2a, 0x0, 0x2)", ""]),
                     ev("2026-12-16T09:01:00", 1001, "Microsoft-Windows-WER-SystemErrorReporting", ["0x0000009f (0x3, 0x0, 0x0, 0x0)", ""])],
    "arrets_brutaux": [ev("2026-12-11T21:41:00", 41, "Microsoft-Windows-Kernel-Power", ["278", "0"]),          # suit l'écran bleu : déjà compté
                       ev("2026-12-17T23:58:00", 41, "Microsoft-Windows-Kernel-Power", ["0", "0"])],
    "graphique": [ev("2026-12-11T21:39:50", 4101, "Display", ["nvlddmkm", ""]), ev("2026-12-13T20:01:00", 4101, "Display", ["nvlddmkm", ""])],
    "whea": [ev("2026-12-12T10:00:00", 17, "Microsoft-Windows-WHEA-Logger", ["x"])],
    "disque_err": [ev("2026-12-09T08:00:00", 7, "disk", ["\\Device\\Harddisk1\\DR3"])],                       # clé USB
    "bridage": [ev(f"2026-12-1{i}T15:00:00", 37, "Microsoft-Windows-Kernel-Processor-Power", ["0", "3"]) for i in range(6)],
    "services": [ev("2026-12-1%dT10:00:00" % i, 7031, "Service Control Manager", ["Service de profil utilisateur RGB"]) for i in range(3)],
    "applis_plantees": [ev("2026-12-12T21:00:0%d" % i, 1000, "Application Error",
                           ["VALORANT-Win64-Shipping.exe", "1.0", "x", "DiscordHook64.dll", "1.0", "x", "c0000005"]) for i in range(2)]
                       + [ev("2026-12-1%dT18:00:00" % i, 1000, "Application Error", ["Code.exe", "1.95", "x", "ntdll.dll", "10.0", "x", "c0000374"]) for i in range(4)]
                       + [ev("2026-12-14T19:00:00", 1000, "Application Error", ["Cyberpunk2077.exe", "2.1", "x", "nvwgf2umx.dll", "32.0", "x", "c0000005"])],
    "applis_figees": [ev("2026-12-13T12:00:00", 1002, "Application Hang", ["explorer.exe", "10.0"])],
    "disques_sante": [{"nom": "SK hynix BC711", "type": "SSD", "bus": "NVMe", "sante": "Healthy", "etat": "OK", "taille": 512 * 10**9,
                       "usure": 12, "temperature": 41, "temperature_max": 70, "erreurs_lecture": 0, "heures": 6120}],
    "batteries": {"nom": "Primary", "fabricant": "HP", "origine": 52500, "actuelle": 33100, "cycles": 412},
    "derniere_maj": "2026-12-02T00:00:00", "derniere_maj_kb": "KB5048685", "redemarrage_attendu": True,
    "defender": {"actif": True, "temps_reel": True, "age_signatures": 1, "age_analyse": 2},
    "antivirus": [{"nom": "Windows Defender", "etat": 397568}], "menaces": 0, "stabilite": 3.42,
}

print("=== 1) lecture des événements")
print("   codes :", [S.nom_code(S.code_arret(e)) for e in SANTE["ecrans_bleus"]])
print("   pilote installé :", S.pilote_installe(SANTE["pilotes_installes"][0]))
print("   pilote en échec :", S.pilote_installe(ev("2026-12-10T19:00:00", 20001, "x", [], "... pilote oem12.inf pour PCI\\VEN_8086&DEV_1 avec l'état suivant : 0xE0000203.")))
print("   titre maj :", S.titre_maj(SANTE["mises_a_jour"][1]))
for a, m in [("VALORANT.exe", "DiscordHook64.dll"), ("game.exe", "nvwgf2umx.dll"), ("Code.exe", "ntdll.dll"), ("Code.exe", "Code.exe"), ("x.exe", "foo.dll")]:
    print(f"   {a} / {m} :", S.verdict_module(a, m))

print("\n=== 2) diagnostic complet")
r = S.analyser_sante(SANTE, MAINTENANT)
for d in r["diagnostics"]:
    print(f"   [{d['gravite']}] {d['titre']} ({d['famille']}){' + bouton pilotes' if d['action'] else ''}")
    print(f"        cause : {d['cause']}")
    for p in d["preuves"]:
        print(f"        preuve : {p}")
    print(f"        conseil : {d['conseil']}")
print("   constats :")
for k in r["constats"]:
    print(f"     {k['niveau']:7} {k['texte']}")
print("   réparations :", [(x["id"], x["admin"], x["coche"]) for x in r["recos"]])
print("   chronologie :")
for c in r["chronologie"]:
    print(f"     {c['quand']} {c['niveau']:7} {c['texte']}")

print("\n=== 3) PC sain : il le dit, sans inventer")
sain = {"ecrans_bleus": [], "applis_plantees": [], "disques_sante": [{"nom": "Samsung 980", "sante": "Healthy"}],
        "defender": {"actif": True, "temps_reel": True, "age_signatures": 0}, "antivirus": []}
r2 = S.analyser_sante(sain, MAINTENANT)
print("   diagnostics :", r2["diagnostics"], "| recos :", r2["recos"])
for k in r2["constats"]:
    print(f"     {k['niveau']:7} {k['texte']}")
print("   rien lu (journaux inaccessibles) :", S.analyser_sante({}, MAINTENANT))

print("\n=== 4) cas graves : disque qui lâche, antivirus coupé, RAM")
grave = {"disque_err": [ev("2026-12-17T08:00:00", 7, "disk", ["\\Device\\Harddisk0\\DR0"]), ev("2026-12-17T08:01:00", 55, "Ntfs", ["C:"])],
         "disques_sante": [{"nom": "WDC WD10", "sante": "Warning", "etat": "Predictive Failure"}],
         "ecrans_bleus": [ev("2026-12-17T09:00:00", 1001, "x", ["0x0000001a (0x41792)"])],
         "defender": {"actif": True, "temps_reel": False}, "antivirus": [{"nom": "Windows Defender", "etat": 393472}],
         "antivirus_": None, "menaces": 2}
r3 = S.analyser_sante(grave, MAINTENANT)
print("   diagnostics :", [(d["id"], d["gravite"]) for d in r3["diagnostics"]])
print("   preuves disque :", next(d for d in r3["diagnostics"] if d["id"] == "disque")["preuves"])
print("   réparations :", [(x["id"], x["coche"]) for x in r3["recos"]])
print("   antivirus :", [k["texte"] for k in r3["constats"] if "antivirus" in k["texte"].lower() or "defender" in k["texte"].lower()])
tiers = S.analyser_sante({"defender": {"actif": False, "temps_reel": False}, "antivirus": [{"nom": "Bitdefender", "etat": 266240}]}, MAINTENANT)
print("   antivirus tiers actif :", [k["texte"] for k in tiers["constats"]])

print("\n=== 5) dans le Docteur PC : catégorie, score, réparations, contexte pour l'IA")
M = {"t": time.time(), "windows": True, "sante": SANTE}
a = DR.analyser(M, MAINTENANT)
print("   catégories :", list(a["categories"]))
print("   score :", a["score"], "| diagnostics :", len(a["diagnostics"]), "| chronologie :", len(a["chronologie"]))
print("   sans santé lue, pas de catégorie :", "sante" in DR.analyser({"t": time.time()}, MAINTENANT)["categories"])
sv = {}
print("   admin vérifier disque :", DR.commandes_admin({"id": "verifier_disque"}, sv))
print("   admin fichiers Windows :", DR.commandes_admin({"id": "verifier_fichiers_windows"}, sv))
DR._etat["analyse"], DR._etat["mesure"] = a, M
ctx = DR.contexte_mesures()
print("   contexte IA :", [l[:110] for l in ctx.splitlines() if l.startswith(("DIAGNOSTIC", "Chronologie"))][:3])
print("   outil docteur_pc trouvé pour « mon pc plante » :", "docteur_pc" in {t["function"]["name"] for t in j._outils_pour([{"role": "user", "content": "pourquoi mon pc plante tout le temps"}])})

print("\n=== 6) veille : nouveautés et prévision du disque")
v = {"ecrans_bleus": [ev("2026-12-18T21:55:00", 1001, "x", ["0x00000133 (0x1)"])],
     "applis_plantees": [ev("2026-12-18T21:5%d:00" % i, 1000, "Application Error", ["Code.exe", "1", "x", "Code.exe"]) for i in range(2)],
     "disques_sante": [{"nom": "SK hynix", "sante": "Warning"}],
     "defender": {"actif": True, "temps_reel": False}, "antivirus": []}
avant = {"disques_sante": [{"nom": "SK hynix", "sante": "Healthy"}], "defender": {"actif": True, "temps_reel": True}}
for cle, texte in S.nouveautes(v, avant):
    print(f"   {cle} : {texte}")
print("   rien de neuf :", S.nouveautes({}, avant))
print("   antivirus déjà coupé au tour d'avant : pas répété :", [c for c, _t in S.nouveautes({"defender": {"temps_reel": False}}, {"defender": {"temps_reel": False}})])
GO = 1024 ** 3
t0 = time.mktime(MAINTENANT.timetuple())
h = [(t0 - (6 - k) * 86400, (40 - 3 * k) * GO) for k in range(7)]       # 3 Go de moins par jour, 22 Go libres
p = S.prevision_disque(h, t0, 476 * GO)
print(f"   prévision : {p['par_jour'] / GO:.1f} Go/jour, plein dans {p['jours']:.1f} jours")
print("   pas assez de recul :", S.prevision_disque(h[-2:], t0, 476 * GO))
print("   disque qui se vide :", round(S.prevision_disque([(t, 400 * GO - l) for t, l in h], t0)["par_jour"] / GO, 1))

dites = []
j._alerter = lambda texte, **k: dites.append(texte)
j.notifier = lambda *a, **k: None
DR._veille["depuis"] = None
DR._veille["disque_t"] = time.time()
_w, DR.WINDOWS = DR.WINDOWS, False
print("   un tour de veille hors Windows (aucune commande) :", DR.veiller_une_fois(MAINTENANT), dites)
DR.WINDOWS = _w
print("   la même alerte n'est dite qu'une fois :", DR._dire_une_fois("test", "a"), DR._dire_une_fois("test", "a"))
print("   réglage veille :", DR.regler("veille", False), j.CONFIG["docteur_veille"], DR.etat()["veille"])
DR.regler("veille", True)

print("\n=== 7) écrans bleus juste après un pilote installé par HAPPY ; bruit du Store et de Defender écarté")
ins = [{"t": datetime.datetime(2026, 11, 21, 20, 23), "appareil": "Intel RST VMD Controller 9A0B", "libelle": "du pilote 20.2.4.1019 pour « Intel RST VMD Controller 9A0B »"}]
cas = {"ecrans_bleus": [ev("2026-11-24T09:%02d:00" % i, 1001, "x", ["0x00000139 (0x3)"]) for i in range(5)]
                       + [ev("2026-12-05T10:00:00", 1001, "x", ["0x0000013a (0x11)"])],
       "mises_a_jour": [ev("2026-11-23T20:51:00", 19, "x", ["9P1J8S7CCWWT-Clipchamp.Clipchamp", "{g}", "1"]),
                        ev("2026-11-23T17:35:00", 19, "x", ["Mise à jour de la sélection disjointe pour Microsoft Defender Antivirus – KB2267602 (version 1.467.58.0)"]),
                        ev("2026-11-23T20:51:00", 20, "x", ["0x80073D02", "9N9PHDT62W94-AD2F1837.myHP", "{g}"]),
                        ev("2026-11-22T17:26:00", 19, "x", ["{a-b}", "2026-11 Correctif de sécurité (KB5043579)"]),
                        ev("2026-11-22T17:20:00", 19, "x", [], "Installation réussie : Windows a installé la mise à jour suivante : 2026-11 Mise à jour cumulative (KB5099999)")]}
r7 = S.analyser_sante(cas, MAINTENANT, ins)
d0 = r7["diagnostics"][0]
print("   titre :", d0["titre"], "| action :", d0["action"] or "aucune")
for p_ in d0["preuves"]:
    print("   preuve :", p_)
print("   conseil :", d0["conseil"])
print("   réparations :", [(x["id"], x["coche"]) for x in r7["recos"]])
print("   chronologie :", [c["texte"] for c in r7["chronologie"]])
print("   titres de maj :", [S.titre_maj(e) for e in cas["mises_a_jour"]], "| bruit :", [S.maj_bruit(e) for e in cas["mises_a_jour"]])

print("\n=== 8) journal du Docteur PC -> pilotes installés par HAPPY ; « Opérer »")
t21 = time.mktime(datetime.datetime(2026, 11, 21, 20, 23).timetuple())
DR._ecrire_journal([{"id": "pilote_cat:abc", "titre": "Installer le pilote 20.2.4.1019 pour « Intel RST VMD Controller 9A0B »", "t": t21, "ok": True},
                    {"id": "pilote_cat:def", "titre": "Installer le pilote 32.0.101.7088 pour « Intel(R) Iris(R) Xe Graphics »", "t": t21, "ok": False},
                    {"id": "pilote_wu:1-2", "titre": "Installer le pilote « Realtek Audio »", "t": t21, "ok": True, "annule": True},
                    {"id": "vider_temp", "titre": "Vider tes fichiers temporaires", "t": t21, "ok": True}])
print("  ", [(x["t"].strftime("%d/%m %H:%M"), x["appareil"], x["libelle"]) for x in DR.pilotes_installes_par_happy()])
DR._etat["analyse"] = {"categories": {}}
print("   rien à opérer :", DR.regler("operer"))
a8 = DR.analyser({"t": time.time(), "windows": True, "sante": cas}, MAINTENANT)
print("   la piste HAPPY arrive jusqu'au Docteur :", any("par HAPPY" in p_ for d in a8["diagnostics"] for p_ in d["preuves"]))
print("   restaurer le pilote (hors Windows, rien lancé) :", [r["id"] for c in a8["categories"].values() for r in c["recos"] if r["id"].startswith("restaurer")])
print("fin")
