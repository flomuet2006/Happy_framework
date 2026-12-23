import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# 10.0 : téléphone, interface HUD (remplace la coque 9.10) : fichiers et polices servis, modes de vie lus et changés depuis le téléphone appairé.
import sys, os, time, socket, threading
os.environ["HOME"] = os.path.abspath("home_telhud_%d" % int(time.time())); os.makedirs(os.environ["HOME"], exist_ok=True)
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE", "JARVIS_SANS_BILAN"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE)
import requests
import happy as j
import happy_mobile as M
j.notifier = lambda *a, **k: None


class Ctrl:
    def __init__(self): self._verrou = threading.Lock(); self.traitement_en_cours = False; self.etat = "veille"; self.notifs = []
    def stats(self): return {"ia": True, "modele": "x", "cpu": 1, "ram": 2, "disque": 3, "batterie": None, "minuteurs": []}
    def agenda_donnees(self): return {"agenda": [], "taches": []}
    def routines(self): return []
    def publier(self, *a, **k): pass
    def definir_etat(self, e): self.etat = e
    def _sortie(self, *a): pass
    def _toast(self, *a): pass


sk = socket.socket(); sk.bind(("127.0.0.1", 0)); port = sk.getsockname()[1]; sk.close()
j.CONFIG["telephone_port"] = port
T = M.Telephone(Ctrl()); T.demarrer()
B = f"http://127.0.0.1:{port}"
H = {"Authorization": "Bearer " + requests.post(B + "/api/appairer", json={"code": T.nouveau_code()["brut"], "nom": "iPhone"}).json()["jeton"]}

print("=== 1. Fichiers de l'interface HUD")
for f in ("/m-hud.js", "/m-hud.css", "/m-hud-avant.js", "/happy-core-etats.js", "/happy-core-geometrie.js", "/happy-core-gl.js", "/happy-core-2d.js", "/happy-core.js", "/polices/rajdhani-600.woff2", "/polices/sharetechmono-400.woff2", "/",
          "/modes.js", "/modes.css", "/polices/plex-sans.woff2", "/polices/atkinson-next.woff2", "/polices/nunito.woff2", "/polices/literata.woff2"):
    r = requests.get(B + f)
    print(f, r.status_code, r.headers.get("Content-Type", "").split(";")[0])
page = requests.get(B + "/").text
print("chargés par la page :", all(x in page for x in ("/m-hud.js", "/m-hud.css", "/m-hud-avant.js")))
print("HAPPY CORE avant l'interface :", all(page.index("/" + n) < page.index("/m-hud.js") for n in ['happy-core-etats.js', 'happy-core-geometrie.js', 'happy-core-gl.js', 'happy-core-2d.js', 'happy-core.js']))
print("choix de l'interface avant les styles :", page.index("/m-hud-avant.js") < page.index("/m.css") or page.index("/m-hud-avant.js") < page.index("<body"))
print("ancienne coque retirée :", requests.get(B + "/m-coque.js").status_code, "/m-coque.js" not in page)
sw = requests.get(B + "/sw.js").text
print("hors ligne :", all(x in sw for x in ("/m-hud.js", "/m-hud.css", "/modes.js", "/modes.css", "/polices/rajdhani-700.woff2")), "m-coque" not in sw, all("/" + n in sw for n in ['happy-core-etats.js', 'happy-core-geometrie.js', 'happy-core-gl.js', 'happy-core-2d.js', 'happy-core.js']))
print("police sans jeton (fichier public, comme la page) :", requests.get(B + "/polices/rajdhani-500.woff2").status_code)

print("\n=== 2. Modes de vie depuis le téléphone")
print("sans jeton :", requests.get(B + "/api/modes_vie").status_code, requests.post(B + "/api/modes_vie", json={"mode": "nuit"}).status_code)
e = requests.get(B + "/api/modes_vie", headers=H).json()
print("actuel :", e["actuel"], "|", [m["id"] for m in e["modes"]])
r = requests.post(B + "/api/modes_vie", headers=H, json={"mode": "concentration", "minutes": 25}).json()
print("concentration 25 min :", r["ok"], r["actuel"], "| fin prévue :", r["fin"] is not None)
print("mode inconnu :", requests.post(B + "/api/modes_vie", headers=H, json={"mode": "vacances"}).json()["ok"])
print("durée absurde bornée :", requests.post(B + "/api/modes_vie", headers=H, json={"mode": "travail", "minutes": "beaucoup"}).json()["actuel"])
regler = lambda **c: requests.post(B + "/api/modes_vie", headers=H, json=c).json()
de = lambda r, mode: next(m for m in r["modes"] if m["id"] == mode)
r = regler(action="regler", mode="nuit", cle="volume", valeur=20)
print("régler la nuit d'ici :", r["ok"], de(r, "nuit")["reglages"]["volume"], de(r, "nuit")["change"], "| refusé :", regler(action="regler", mode="nuit", cle="volume", valeur=900)["message"])
r = regler(action="origine", mode="nuit")
print("réglages d'origine :", r["message"], de(r, "nuit")["reglages"]["volume"], de(r, "nuit")["change"])
print("sans jeton, rien ne change :", requests.post(B + "/api/modes_vie", json={"action": "regler", "mode": "nuit", "cle": "volume", "valeur": 20}).status_code, j.CONFIG.get("modes_reglages"))
j.CONFIG["nuit_auto_derniere"] = "toujours"           # activer ne bascule pas pendant le test, quelle que soit l'heure
r = requests.post(B + "/api/modes_vie", headers=H, json={"action": "nuit_auto", "valeur": True}).json()
print("nuit automatique :", r["ok"], r["nuit_auto"])
requests.post(B + "/api/modes_vie", headers=H, json={"action": "nuit_auto", "valeur": False})
print("retour :", requests.post(B + "/api/modes_vie", headers=H, json={"mode": "perso"}).json()["actuel"])
T.arreter()
