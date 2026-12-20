import os as _os, sys as _sys
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
SUITES = _os.path.dirname(_os.path.abspath(__file__))
DONNEES = _os.path.join(SUITES, "..", "donnees")
import sys, os, json, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
os.environ["HOME"] = os.path.abspath("home_maison"); os.makedirs(os.environ["HOME"], exist_ok=True)
sys.path.insert(0, RACINE)
import happy as j
j._prononcer = lambda a: None
JETON = "abcdefghijklmnopqrstuvwxyz0123456789"
ETATS = [
  {"entity_id": "light.salon_plafond", "state": "off", "attributes": {"friendly_name": "Plafonnier salon"}},
  {"entity_id": "light.salon_lampadaire", "state": "on", "attributes": {"friendly_name": "Lampadaire salon", "brightness": 128}},
  {"entity_id": "light.cuisine", "state": "off", "attributes": {"friendly_name": "Lumière cuisine"}},
  {"entity_id": "climate.sejour", "state": "heat", "attributes": {"friendly_name": "Chauffage séjour", "current_temperature": 19.5, "temperature": 20}},
  {"entity_id": "cover.volet_chambre", "state": "open", "attributes": {"friendly_name": "Volet chambre", "current_position": 100}},
  {"entity_id": "lock.porte_entree", "state": "locked", "attributes": {"friendly_name": "Porte d'entrée"}},
  {"entity_id": "scene.cinema", "state": "scening", "attributes": {"friendly_name": "Cinéma"}},
  {"entity_id": "sensor.temperature_chambre", "state": "18.2", "attributes": {"friendly_name": "Température chambre", "unit_of_measurement": "°C"}},
  {"entity_id": "automation.x", "state": "on", "attributes": {"friendly_name": "Ignorée"}},
]
APPELS = []
class HA(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def _j(self, d, code=200):
        b = json.dumps(d).encode(); self.send_response(code); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def _ok(self): return self.headers.get("Authorization") == f"Bearer {JETON}"
    def do_GET(self):
        if not self._ok(): return self._j({"message": "401"}, 401)
        if self.path == "/api/states": return self._j(ETATS)
        if self.path == "/api/config": return self._j({"location_name": "Maison test"})
        self._j({}, 404)
    def do_POST(self):
        if not self._ok(): return self._j({"message": "401"}, 401)
        corps = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        APPELS.append((self.path, corps)); self._j([])
srv = ThreadingHTTPServer(("127.0.0.1", 0), HA); threading.Thread(target=srv.serve_forever, daemon=True).start()
dm = j._domotique; url = f"http://127.0.0.1:{srv.server_address[1]}"
print("mauvais jeton:", dm.definir(url, "x" * 30)["message"])
print("bon jeton:", dm.definir(url, JETON)["message"])
print("réglages renvoyés à la page:", dm.etat_reglages())
A = j.OUTILS_DISPONIBLES["maison_action"]; E = j.OUTILS_DISPONIBLES["maison_etat"]
def essai(lib, **kw):
    APPELS.clear(); r = A(**kw); print(f"- {lib}: {r} -> {[(p.split('/api/services/')[1], {k: v for k, v in c.items() if k != 'entity_id'} or '') for p, c in APPELS]}")
essai("lumières du salon", cible="les lumières du salon", action="allumer")
essai("lampadaire à 40 %", cible="lampadaire salon", action="luminosité", valeur="40")
essai("cuisine en bleu", cible="lumière cuisine", action="couleur", valeur="bleu")
essai("chauffage 21", cible="chauffage", action="température", valeur="21 degrés")
essai("volet chambre", cible="volet de la chambre", action="fermer")
essai("scène cinéma", cible="scène cinéma", action="activer")
essai("déverrouiller", cible="porte d'entrée", action="déverrouiller")
essai("verrouiller", cible="porte d'entrée", action="verrouiller")
essai("inconnu", cible="garage", action="ouvrir")
print(E(recherche="salon")); print(E(recherche="température chambre"))
print("sélection outils:", {"maison_action", "maison_etat"} <= {t["function"]["name"] for t in j._outils_pour([{"role": "user", "content": "allume la lumière du salon"}])})
print("téléphone autorisé:", {"maison_action", "maison_etat"} <= j.OUTILS_DISTANT)
# dans un mode
import happy_routines as jr
print(jr.creer_routine("cinéma", [{"outil": "maison_action", "arguments": {"cible": "scène cinéma", "action": "activer"}}, {"outil": "maison_action", "arguments": {"cible": "les lumières du salon", "action": "éteindre"}}]))
APPELS.clear(); print(jr.lancer_routine("cinéma"), [p.split('/api/services/')[1] for p, _ in APPELS])
print("--- après correctif")
essai("la lumière (ambigu)", cible="la lumière", action="allumer")
essai("toutes les lumières", cible="toutes les lumières", action="éteindre")
essai("le chauffage (unique)", cible="le chauffage", action="éteindre")
essai("lampadaire", cible="le lampadaire", action="allumer")
essai("chauffage éteindre", cible="le chauffage", action="éteindre")
essai("chauffage allumer", cible="le chauffage", action="allumer")
essai("lampadaire éteins", cible="le lampadaire", action="éteins")
