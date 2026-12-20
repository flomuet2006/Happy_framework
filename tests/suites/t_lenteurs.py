import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# Parties lentes : durée de démarrage par module, processeur des tâches de fond, profil par échantillons.
import sys, tempfile, threading, time
sys.path.insert(0, RACINE)
import happy_lenteurs as L

print("=== 1) démarrage")
L.etape("Lancement de Python")
L.noter_module("happy_memoire", 412.5)
L.noter_module("happy_vision", 38.0, ok=False)
e = L.etat()["demarrage"]
print("   modules :", e["nb_modules"], "| plus long :", e["modules"][0]["nom"], "| total modules :", e["modules_ms"], "ms")

print("\n=== 2) profil : le fil qui calcule est trouvé, celui qui dort est ignoré")
dossier = tempfile.mkdtemp()
with open(_os.path.join(dossier, "happy_calcul_test.py"), "w") as f:
    f.write("import time\ndef boucle(stop):\n    x = 0\n    while not stop.is_set():\n        x += sum(i * i for i in range(2000))\n"
            "def dort(stop):\n    while not stop.is_set():\n        time.sleep(0.05)\n")
sys.path.insert(0, dossier)
import happy_calcul_test as T
stop = threading.Event()
threading.Thread(target=T.boucle, args=(stop,), name="calcul", daemon=True).start()
threading.Thread(target=T.dort, args=(stop,), name="dormeur", daemon=True).start()
print("  ", L.demarrer_profil(5)["message"])
print("   deuxième demande refusée :", L.demarrer_profil(5)["ok"] is False)
while L.etat()["profil"]["en_cours"]:
    time.sleep(0.2)
r = L.etat()["profil"]["resultat"]
haut = r["fonctions"][0]
# Windows compte le temps processeur des fils par tranches de 15,6 ms : marges larges, sinon le test dépend de la machine.
print("   point chaud :", haut["module"] + "." + haut["fonction"], "| plus de la moitié :", haut["pct"] > 50)
print("   dormeur négligeable :", sum(f["pct"] for f in r["fonctions"] if f["fonction"] == "dort") < 10)
print("   verdict cite la fonction :", "calcul_test.boucle" in r["verdict"])

print("\n=== 3) tâches de fond")
t = {x["nom"]: x["cpu_s"] for x in L.etat()["taches"]}
print("   « calcul » a consommé plus que « dormeur » :", t.get("calcul", 0) > t.get("dormeur", 0))
stop.set()
print("FIN")
