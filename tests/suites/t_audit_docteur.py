import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# 10.4 : « pourquoi mon PC rame ? ». Un contrôle par défaut trouvé à l'audit de la 10.3. Fausses mesures, aucune commande système lancée.
import sys, os, time, datetime, subprocess
os.environ["HOME"] = os.path.abspath("home_audit_docteur_%d" % int(time.time())); os.makedirs(os.environ["HOME"], exist_ok=True)
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE", "JARVIS_SANS_BILAN"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE)
import happy as j
import happy_accord as AC
import happy_autonomie as AU
import happy_docteur as DR
import happy_scanner as SC
MO, GO = DR.MO, DR.GO
MAINTENANT = datetime.datetime(2026, 12, 27, 11, 0)


def verifie(nom, vrai):
    print("  ", "ok  " if vrai else "FAUX", nom)


def base(**k):
    return {"t": time.time(), "windows": True, "disques": [{"lettre": "C", "libre": 200 * GO, "total": 476 * GO}],
            "memoire": {"totale": 16 * GO, "libre": 8 * GO}, "latence": {}, "dns_mesures": {}, "demarre": "2026-12-27T08:00:00", **k}


def bilan(m, question=""):
    DR._etat.update(mesure=m, analyse=DR.analyser(m, MAINTENANT), attente=None)
    vraie, DR.analyser_maintenant = DR.analyser_maintenant, lambda: {"ok": True, **DR._etat["analyse"]}
    try:
        return DR.docteur_pc()
    finally:
        DR.analyser_maintenant = vraie


def lecture(cpu=20, ram=50, disque=5, gpu=0, programmes=(), coupable=None):
    return {"ok": True, "cpu": cpu, "ram": {"pct": ram}, "disque": {"activite": disque}, "gpu": gpu, "programmes": list(programmes), "coupable": coupable or {}}


def prog(nom, cpu=0, ram=0, disque=0, gpu=0, **k):
    return {"nom": nom, "cpu": cpu, "ram": ram, "disque": disque, "gpu": gpu, "protege": False, "happy": False, **k}


print("=== 1) ce qui vaut un accord")
OUI = ["oui", "Oui !", "ok", "ok vas-y", "vas-y", "d'accord", "go", "lance", "répare", "oui répare tout", "lance les réparations", "oui merci", "Happy, oui", "c'est bon", "oui s'il te plaît"]
NON = ["lance Spotify", "ok merci", "ok laisse tomber", "go sur YouTube", "oui mais pas maintenant", "répare mon code Python", "lance un minuteur de 5 minutes",
       "ok quelle heure est-il ?", "d'accord, et sinon la météo ?", "oui j'ai fini mes devoirs", "", "non"]
verifie("accords reconnus (Docteur PC)", [x for x in OUI if not AC.est_un_oui(x, strict=True)] == [])
verifie("autres phrases refusées (Docteur PC)", [x for x in NON if AC.est_un_oui(x, strict=True)] == [])
verifie("« oui, envoie-le à Paul » reste un accord ailleurs", AC.est_un_oui("oui, envoie-le à Paul"))
verifie("« oui mais attends » n'en est un nulle part", not AC.est_un_oui("oui mais attends"))
FAITS = []
vrai_appliquer, DR.appliquer = DR.appliquer, lambda ids: FAITS.append(ids) or {"ok": True, "message": "ok"}
DR._annoncer = lambda r: None


def reponse(phrase, tours=1):
    FAITS.clear()
    DR._etat["attente"] = {"ids": ["vider_temp"], "t": time.time(), "tour": DR._tour[0]}
    for _ in range(tours):
        DR.nouveau_tour()
    DR.traiter_reflexe(phrase, phrase)
    time.sleep(0.1)
    return bool(FAITS)


verifie("« ok merci » et « lance Spotify » ne lancent rien", not any(reponse(x) for x in ("ok merci", "lance Spotify")))
verifie("« oui » juste après la question lance", reponse("oui"))
verifie("« oui » deux messages plus tard ne lance rien", not reponse("oui", tours=2))
DR.appliquer = vrai_appliquer

print("=== 1 bis) même règle pour ce qui publie, envoie ou exécute")
import happy_registre, happy_social, happy_agent, happy_mcp, happy_navigateur, happy_taches_fond
for mod in (happy_registre, happy_social, happy_agent, happy_mcp, happy_navigateur, happy_taches_fond):
    verifie(mod.__name__, mod.est_un_oui is AC.est_un_oui)
PUB = []
_c, _e = happy_social.confirmer, happy_social.en_attente
happy_social.confirmer, happy_social.en_attente = lambda: PUB.append(1) or "publié", lambda: {"tour": -1}
verifie("« ok merci » ne publie pas", happy_social.traiter_reflexe("ok merci", "ok merci") is None and not PUB)
verifie("« oui publie-le » publie", happy_social.traiter_reflexe("oui publie-le", "oui publie-le") == "publié")
happy_social.confirmer, happy_social.en_attente = _c, _e

print("=== 1 ter) un accord dit au micro par une voix inconnue")
import happy_locuteurs as LOC
_protection, LOC.protection_active = LOC.protection_active, lambda: True
j.parler = lambda x, *a, **k: None
passes = []
DR.appliquer = lambda ids: passes.append(ids) or {"ok": True, "message": "ok"}
for mot in ("oui", "affirmatif", "carrément", "volontiers", "bien sûr", "je valide", "installe", "applique"):
    DR._etat["attente"] = {"ids": [mot], "t": time.time(), "tour": DR._tour[0]}
    LOC._etat["phrase"] = {"t": time.time(), "statut": "inconnue"}
    j.traiter_commande(mot, vocal=True)
    time.sleep(0.05)
verifie("aucun mot d'accord ne passe", passes == [])
LOC.protection_active, DR.appliquer, DR._etat["attente"] = _protection, vrai_appliquer, None

print("=== 2) mesure ratée : pas de note")
t = bilan(base(manques=["les réglages de Windows"]))
verifie("pas de 100/100", "100/100" not in t and "pas de note" in t)
verifie("dit ce qui manque et ne conclut pas", "je n'ai pas pu lire les réglages de Windows" in t and "Rien d'important" not in t)
DR.WINDOWS, _ps, _ch, _la, _dn = True, DR._powershell, DR.mesurer_charge, DR.mesurer_latence, DR.mesurer_dns
DR.mesurer_charge, DR.mesurer_latence, DR.mesurer_dns = lambda: {}, lambda *a, **k: {}, lambda s: {}
DR._powershell = lambda *a, **k: ""
m = DR.mesurer()
verifie("PowerShell muet : manques notés, mémoire lue autrement", len(m["manques"]) >= 2 and m["memoire"]["totale"] > 0)
def _lent(script, timeout=0):
    if script == DR.SCRIPT_TAILLES:
        raise subprocess.TimeoutExpired("powershell", timeout)
    return '{"memoire": {"totale": 100, "libre": 50}}'
DR._powershell = _lent
m = DR.mesurer()
verifie("dossiers trop longs : le reste est gardé, la note aussi", m["manques"] == ["la taille des dossiers"] and DR.analyser(m, MAINTENANT)["score"] is not None)
DR.WINDOWS, DR._powershell, DR.mesurer_charge, DR.mesurer_latence, DR.mesurer_dns = os.name == "nt", _ps, _ch, _la, _dn

print("=== 3) le programme coupable")
c_cpu = {"genre": "cpu", "nom": "blender.exe", "protege": False, "texte": "Processeur saturé depuis plusieurs secondes : « blender.exe » en prend 88 %."}
ch = DR.resumer_charge([lecture(97), lecture(99, programmes=[prog("blender.exe", 88)], coupable=c_cpu)])
t = bilan(base(charge=ch))
verifie("nommé en premier, avec quoi faire", "blender.exe" in t.splitlines()[1] and "ferme blender" in t.splitlines()[1])
verifie("ne dit pas « rien d'important »", "Rien d'important" not in t)
ch = DR.resumer_charge([lecture(95, programmes=[prog("python.exe", 60, happy=True)])] * 2)
verifie("HAPPY s'accuse quand c'est lui", "c'est moi, HAPPY" in ch["coupable"]["texte"])
ch = DR.resumer_charge([lecture(30, gpu=97, programmes=[prog("jeu.exe", 20, gpu=95)])] * 2)
verifie("carte graphique saturée vue", ch["coupable"]["genre"] == "gpu")
verifie("composant de Windows : jamais « ferme »", "ferme " not in DR._conseil_charge({"nom": "TiWorker.exe", "protege": True}).replace("ne le ferme pas", ""))
ch = DR.resumer_charge([lecture()] * 3)
verifie("rien ne sature : le dit", "Rien ne saturait" in bilan(base(charge=ch)))
verifie("une charge passagère ne change pas la note", DR.analyser(base(), MAINTENANT)["score"] == DR.analyser(base(charge={"cpu": 99, "coupable": c_cpu}), MAINTENANT)["score"])
vraie = DR.mesurer_charge(2.0)
verifie("vraie mesure sur ce PC", vraie.get("cpu") is not None and vraie.get("ram") is not None)

print("=== 4) alerte sans réparation automatique")
t = bilan(base(memoire={"totale": 16 * GO, "libre": GO // 2}))
verifie("ne se contredit plus", "Rien d'important" not in t and "c'est à toi d'agir" in t)
verifie("PC sain : « rien d'important »", bilan(base()).endswith("Rien d'important à réparer."))

print("=== 5) pilote : point de restauration obligatoire")
sc = DR.script_admin([("pilote_wu:x", "Installe"), ("vider_temp_windows", "Vide")], "C:\\t\\r.json").splitlines()
verifie("pilote refusé sans point", any("if (-not $pointOk)" in l and "Installe" in l for l in sc))
verifie("les autres réparations n'en dépendent pas", not any("$pointOk)" in l and "Vide" in l for l in sc))
verifie("la liste des points est relue", any("Get-ComputerRestorePoint" in l for l in sc))

print("=== 6) « fait » seulement si c'est vérifié")
_run = DR.subprocess.run
DR._powershell = lambda *a, **k: "GUID : 381b4222-f694-41f0-9685-ff5bb260df2e"
for code in (1, 0):
    DR.subprocess.run = lambda *a, code=code, **k: subprocess.CompletedProcess(a, code, "", "")
    try:
        DR.reparer_sans_admin({"id": "plan_performance"}, {}); verifie("mode refusé (code %d)" % code, False)
    except RuntimeError as e:
        verifie("mode refusé par Windows (code %d) : dit" % code, "refusé" in str(e))
DR.subprocess.run, DR._powershell = _run, _ps
verifie("DISM et réseau : code de retour lu", all("$LASTEXITCODE" in c for i in ("nettoyer_composants", "reinit_reseau", "verifier_fichiers_windows") for c in DR.commandes_admin({"id": i}, {})))

print("=== 7) avant / après : rame-t-il encore ?")
av, ap = base(charge={"cpu": 97, "coupable": c_cpu}), base(charge={"cpu": 20, "coupable": {}})
print("  ", DR.comparer(av, ap)["phrases"])
print("  ", DR.comparer(av, av)["phrases"])
print("  ", DR.comparer(ap, ap)["phrases"])

print("=== 8) disque dur et SSD")
bilan(base(ssd=[{"nom": "WD Blue", "type": "HDD"}]))
verifie("disque dur annoncé comme tel à l'IA", "WD Blue (disque dur classique, lent)" in DR.contexte_mesures() and "SSD : oui" not in DR.contexte_mesures())

print("=== 9) chemins avec espace ou apostrophe")
print("  ", SC.commande_elevee("C:\\Users\\Jean D'Arc\\Temp\\x.ps1").split("-File ")[1])

print("=== 10) DNS jamais coché d'avance")
a = DR.analyser(base(cartes=[{"nom": "Wi-Fi", "description": "x"}], dns_actuels=["10.0.0.1"], dns_mesures={"10.0.0.1": 90.0, "1.1.1.1": 10.0}), MAINTENANT)
verifie("proposé mais non coché", [r["coche"] for r in a["categories"]["reseau"]["recos"] if r["id"].startswith("dns:")] == [False])

print("=== 11) programmes au démarrage")
RUN = "HKCU:\\Software\\Microsoft\\Windows\\CurrentVersion\\Run"
def dem(utilisateur, **k):
    m = base(demarrage=[{"nom": "Discord", "commande": f"C:\\Users\\{utilisateur}\\AppData\\Local\\Discord\\Update.exe", "ou": RUN, **k}], demarrage_store=["SpotifyAB.SpotifyMusic"])
    return DR.analyser(m, MAINTENANT)["categories"]["memoire"]
verifie("proposé quel que soit le nom d'utilisateur", all(dem(u)["recos"] for u in ("Lea", "amdouni", "Elan", "Audioguy")))
verifie("déjà désactivé : ni compté ni proposé", not dem("Lea", actif=False)["recos"] and not any("se lance" in k["texte"] for k in dem("Lea", actif=False)["constats"]))
verifie("applis du Microsoft Store signalées", any("SpotifyMusic" in k["texte"] for k in dem("Lea")["constats"]))
verifie("antivirus et pilotes toujours protégés", not DR.analyser(base(demarrage=[{"nom": "Discord audio", "commande": "C:\\Program Files\\Realtek\\x.exe", "ou": RUN}]), MAINTENANT)["categories"]["memoire"]["recos"])

print("=== 12) pilote automatique : ce qui ne s'annule pas")
print("  ", AU.phrase_auto({"faits": ["Vider les temporaires", "Ne plus lancer Discord"], "definitifs": ["Vider les temporaires"], "proposes": []}))
print("  ", AU.phrase_auto({"faits": ["Vider les temporaires"], "definitifs": ["Vider les temporaires"], "proposes": []}))

print("=== 13) sans aucune IA")
DIT = []
DR.analyser_maintenant = lambda: time.sleep(0.2) or {"ok": True, **DR.analyser(base(charge={"cpu": 97, "coupable": c_cpu}), MAINTENANT)}
j.parler = lambda x, *a, **k: DIT.append(x)
j.ia_disponible = lambda: False
j.traiter_commande("pourquoi mon PC rame ?"); time.sleep(1.5)
verifie("mesure annoncée, puis coupable nommé", len(DIT) == 2 and "Je mesure" in DIT[0] and DIT[1].startswith("Processeur saturé") and "blender" in DIT[1])
verifie("une autre phrase n'est pas concernée", DR.traiter_local("raconte-moi une histoire") is None)

print("=== 14) recherche de pilotes déjà faite")
DR._etat["pilotes"] = {"ok": True, "pilotes": [], "autres": []}
verifie("plus de « Clique Chercher »", not any("Clique « Chercher" in k["texte"] for k in DR.analyser(base(), MAINTENANT)["categories"]["pilotes"]["constats"]))
print("fin")
sys.stdout.flush(); os._exit(0)
