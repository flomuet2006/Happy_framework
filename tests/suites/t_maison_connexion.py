import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# « Connecter ma maison » (happy_maison) contre un FAUX Home Assistant servi par 127.0.0.1, avec les mêmes règles que le vrai :
# code à usage unique, vérification PKCE, accès lié au client, accès de 30 minutes, révocation. Aucun appareil réel, aucun réseau.
import sys, os, json, threading, time, hashlib, base64, urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
os.environ["HOME"] = os.path.abspath("home_maisonc_%d" % int(time.time())); os.makedirs(os.environ["HOME"], exist_ok=True)
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE); sys.path.insert(0, os.path.join(RACINE, "tests", "outils"))
import requests
import happy as j
import happy_maison as M
j._prononcer = lambda a: None; j.CONFIG["proactif_bilan"] = False
D = j._domotique

ETATS = [{"entity_id": e, "state": s, "attributes": {"friendly_name": n}} for e, s, n in (
    ("light.salon", "off", "Plafonnier salon"), ("light.bureau", "on", "Lampe <b>bureau</b>"), ("light.morte", "unavailable", "Lampe morte"),
    ("switch.cafe", "off", "Cafetière"), ("climate.sejour", "heat", "Chauffage séjour"), ("cover.volet", "open", "Volet chambre"),
    ("lock.entree", "locked", "Porte d'entrée"), ("alarm_control_panel.maison", "armed_away", "Alarme"), ("scene.film", "scening", "Soirée film"))]
HA = {"codes": {}, "durables": {}, "acces": set(), "revoques": [], "demandes": [], "appels": []}


class Faux(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def rendre(self, d, code=200):
        b = json.dumps(d).encode(); self.send_response(code); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)

    def permis(self):
        return self.headers.get("Authorization", "")[7:] in HA["acces"]

    def do_GET(self):
        if self.path == "/manifest.json":
            return self.rendre({"name": "Home Assistant"})
        if not self.permis():
            return self.rendre({}, 401)
        self.rendre(ETATS if self.path == "/api/states" else {"location_name": "Maison test"})

    def do_POST(self):
        brut = self.rfile.read(int(self.headers["Content-Length"])).decode()
        if self.path.startswith("/api/"):
            if not self.permis():
                return self.rendre({}, 401)
            HA["appels"].append((self.path.split("services/")[1], json.loads(brut)))
            for e in ETATS:
                if e["entity_id"] == json.loads(brut)["entity_id"]:
                    e["state"] = "off" if e["state"] == "on" else "on"
            return self.rendre([])
        q = {k: v[0] for k, v in urllib.parse.parse_qs(brut).items()}
        if self.path == "/auth/revoke":
            HA["revoques"].append(q["token"]); HA["durables"].pop(q["token"], None); return self.rendre({})
        HA["demandes"].append(q["grant_type"])
        if q["grant_type"] == "authorization_code":
            c = HA["codes"].pop(q["code"], None)
            if not c or c["client"] != q["client_id"] or c["defi"] != base64.urlsafe_b64encode(hashlib.sha256(q["code_verifier"].encode()).digest()).decode().rstrip("="):
                return self.rendre({"error": "invalid_request"}, 400)
            durable = "durable%d" % len(HA["demandes"]); HA["durables"][durable] = q["client_id"]
        elif HA["durables"].get(q.get("refresh_token")) != q.get("client_id"):
            return self.rendre({"error": "invalid_grant"}, 400)
        else:
            durable = None
        acces = "acces%d" % len(HA["demandes"]); HA["acces"].add(acces)
        self.rendre({"access_token": acces, "expires_in": 1800, "token_type": "Bearer", **({"refresh_token": durable} if durable else {})})


def servir(classe):
    s = ThreadingHTTPServer(("127.0.0.1", 0), classe); threading.Thread(target=s.serve_forever, daemon=True).start(); return s


SRV = servir(Faux); URL = "http://127.0.0.1:%d" % SRV.server_port; M.PORT = SRV.server_port; M.NOMS = ("127.0.0.1",)
OUVERTS = []


def navigateur(lien, refuser=False):
    """Le navigateur et l'utilisateur : la page de Home Assistant, puis le retour vers HAPPY."""
    q = {k: v[0] for k, v in urllib.parse.parse_qs(urllib.parse.urlparse(lien).query).items()}; OUVERTS.append((lien.split("?")[0].replace(URL, "HA"), sorted(q)))
    if refuser:
        return
    def suite():
        r = requests.get(q["redirect_uri"], params={"code": "volé", "state": "faux"}); OUVERTS.append(("retour avec un mauvais « state »", r.status_code))
        HA["codes"]["bon"] = {"client": q["client_id"], "defi": q["code_challenge"]}
        r = requests.get(q["redirect_uri"], params={"code": "bon", "state": q["state"]}); OUVERTS.append((r.status_code, "Tu peux fermer cet onglet" in r.text))
    threading.Thread(target=suite, daemon=True).start()


M.webbrowser = type("W", (), {"open": staticmethod(navigateur)})


def attendre(s=15):
    fin = time.time() + s
    while M.etat()["actif"] and time.time() < fin:
        time.sleep(0.05)
    return M.etat()


print("=== 1) l'adresse comme on l'écrit")
M.PORT = 8123
for t in ("192.168.1.20", "homeassistant.local", "homeassistant.local:8123/lovelace/0", "http://192.168.1.20:8123/", "https://maison.duckdns.org", "maison.duckdns.org", "monha.fr:8123", "ha", "", "pas une adresse", "http://x@y"):
    print("  ", repr(t), "->", repr(M.adresse_complete(t)))
M.PORT = SRV.server_port

print("=== 2) un clic : trouvé, connecté, sans jeton à copier")
print("  ", M.connecter(""), "\n  ", attendre()); print("   navigateur :", OUVERTS)
print("   réglages :", {**D.etat_reglages(), "url": D.etat_reglages()["url"].replace(URL, "HA")})
print("   accès durable au coffre, jamais montré :", __import__("happy_secrets").est_secret("ha_connexion_jeton"), "durable" not in str(D.etat_reglages()) + str(D.apercu()),
      [p for d, _, fs in os.walk(os.environ["HOME"]) for p in fs if p == "config.json" and "durable" in open(os.path.join(d, p), encoding="utf-8").read()])

print("=== 3) les vrais appareils"); a = D.apercu(); print("  ", a["message"], a["phrases"]); print("  ", a["appareils"], a["reste"])
print("  ", D.basculer("light.salon"), HA["appels"][-1]); print("  ", [D.basculer(x)["message"] for x in ("lock.entree", "alarm_control_panel.maison", "cover.volet", "light.x y", "")], len(HA["appels"]))
print("   à la voix :", j.OUTILS_DISPONIBLES["maison_action"](cible="la cafetière", action="allumer"))

print("=== 4) l'accès de 30 minutes se renouvelle tout seul")
n = len(HA["demandes"]); D.maison_etat(); print("   encore valable :", len(HA["demandes"]) - n); M._acces["fin"] = 0; D.maison_etat(); print("   périmé :", HA["demandes"][n:])
HA["acces"].clear(); n = len(HA["demandes"]); print("   refusé avant l'heure :", D.tester()["message"], HA["demandes"][n:])
SRV2 = {**HA["durables"]}; HA["durables"].clear(); HA["acces"].clear(); print("   oublié par Home Assistant :", D.tester()["message"]); HA["durables"].update(SRV2); M.oublier_acces(); print("   revenu :", D.tester()["ok"])

print("=== 5) reconnecter rend l'ancien accès ; changer d'adresse ne l'envoie pas ailleurs")
M.connecter(""); attendre(); print("  ", HA["revoques"], len(HA["durables"]))
avant = j.CONFIG["ha_connexion_jeton"]; print("   même adresse :", D.definir(URL)["ok"], j.CONFIG["ha_connexion_jeton"] == avant)
print("   autre adresse :", D.definir("http://127.0.0.1:1")["message"], j.CONFIG["ha_connexion_jeton"] == "", D.configure())
HA["acces"].add("m" * 30); print("   un jeton collé à la main marche toujours :", D.definir(URL, "m" * 30)["message"], D.configure())
M.connecter(URL); attendre(); print("   puis un clic le remplace :", j.CONFIG["ha_jeton"] == "", D.configure())

print("=== 6) déconnecter"); print("  ", M.deconnecter(), D.configure(), len(HA["revoques"]), HA["durables"].keys() & {j.CONFIG["ha_connexion_jeton"]})

print("=== 7) ce qui peut mal se passer")
M.webbrowser = type("W", (), {"open": staticmethod(lambda l: navigateur(l, True))})
M.connecter(URL); time.sleep(1); print("   en attente :", M.etat()); print("   deuxième clic :", M.connecter(URL)["message"] == M.etat()["message"]); M.annuler(); time.sleep(1.2); print("   annulé :", M.etat(), D.configure())
M.ATTENTE_S = 1; M.connecter(URL); print("   personne ne répond :", attendre())
class Autre(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self): self.send_response(200); self.end_headers(); self.wfile.write(b'{"name": "Ma box"}')
AUTRE = servir(Autre); M.connecter("http://127.0.0.1:%d" % AUTRE.server_port); print("   pas Home Assistant :", attendre())
M.PORT = AUTRE.server_port; M._mon_reseau = lambda: ["127.0.0.1"]; j.CONFIG["ha_url"] = ""; M.connecter(""); print("   introuvable :", attendre())
M.PORT = SRV.server_port; M.NOMS = (); print("   trouvé en regardant le réseau :", M.chercher().replace(URL, "HA"))
print("   adresse invalide :", M.connecter("pas une adresse"))
sys.stdout.flush(); os._exit(0)
