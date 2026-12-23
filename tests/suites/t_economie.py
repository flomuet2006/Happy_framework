import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# Mode Économie : un seul réglage pour la page, l'hologramme, la caméra et les gestes, et ton choix passe avant le Docteur PC.
import sys, os, json, time, threading
os.environ["HOME"] = os.path.abspath("home_eco_%d" % int(time.time())); os.makedirs(os.environ["HOME"], exist_ok=True)
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE)
import requests
import happy as j
import happy_docteur as DR
import happy_serveur as S

serveur = S.ServeurJarvis(("127.0.0.1", 0), S.Gestionnaire)
serveur.jeton = "jeton-de-test"
threading.Thread(target=serveur.serve_forever, daemon=True).start()
ADRESSE = f"http://127.0.0.1:{serveur.server_address[1]}"
EVENEMENTS = []
S.CTRL.publier = lambda type_, **d: EVENEMENTS.append((type_, d))
GO = 1024 ** 3


def bouton(actif):
    return requests.post(ADRESSE + "/api/economie", json={"actif": actif}, headers={"X-Jarvis-Token": "jeton-de-test"}, timeout=10).json()


def garde():
    with open(j.CHEMIN_CONFIG, encoding="utf-8") as f:
        c = json.load(f)
    return c["effets_reduits"], c["effets_reduits_choisi"]


def pc(ram, coeurs, vram):
    DR._etat["mesure"] = {"materiel": {"coeurs": coeurs, "threads": coeurs * 2, "charge_cpu": 5, "gpu": [{"nom": "Carte", "vram": vram * GO}]},
                          "memoire": {"totale": ram * GO, "libre": ram * GO // 2}}


DR._core = j
print("=== 1) le bouton : gardé dans HAPPY et annoncé à toutes les fenêtres")
print("  départ   :", j.CONFIG["effets_reduits"], j.CONFIG["effets_reduits_choisi"])
print("  allumer  :", bouton(True), garde(), EVENEMENTS)
EVENEMENTS.clear()
print("  couper   :", bouton(False), garde(), EVENEMENTS)
print("  valeur inattendue :", bouton("oui"), garde())

print("=== 2) le Docteur PC décide tant que tu n'as rien choisi")
j.CONFIG["effets_reduits_choisi"] = None
pc(4, 2, 0); r = DR.adapter_happy("auto"); print("  petit PC      :", r["profil"], r["effets_reduits"], garde())
pc(32, 8, 12); r = DR.adapter_happy("auto"); print("  PC puissant   :", r["profil"], r["effets_reduits"], garde())

print("=== 3) ton choix passe avant l'adaptation automatique du démarrage")
bouton(False); pc(4, 2, 0); r = DR.adapter_happy("auto"); print("  coupé, petit PC        :", r["profil"], r["effets_reduits"], garde())
bouton(True); pc(32, 8, 12); r = DR.adapter_happy("auto"); print("  allumé, PC puissant    :", r["profil"], r["effets_reduits"], garde())

print("=== 4) un profil demandé exprès remplace ce choix")
r = DR.regler("adapter_happy", "ultra"); print("  performance maximale   :", r["profil"], r["effets_reduits"], garde())
r = DR.regler("adapter_happy", "eco"); print("  économie               :", r["profil"], r["effets_reduits"], garde())
os._exit(0)
