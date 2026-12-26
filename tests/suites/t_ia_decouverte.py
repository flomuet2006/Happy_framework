import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# HAPPY cherche lui-même de nouvelles IA gratuites : lecture des listes, tri, essai réel, ajout, oubli.
# Faux Internet sur 127.0.0.1 (les adresses https://x.test y sont renvoyées) : aucun appel extérieur, aucune vraie clé.
import sys, os, time, json, threading, re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
os.environ["HOME"] = os.path.abspath("home_decouverte_%d" % int(time.time())); os.makedirs(os.environ["HOME"], exist_ok=True)
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE)
import faux_trousseau; faux_trousseau.installer()


def ligne(hote, **k):
    return {"id": hote, "name": hote.capitalize(), "cat": "llm", "tier": "permanent", "url": f"https://{hote}.test", "base_url": f"https://api.{hote}.test/v1",
            "free": "Free, usable without a key", "limits": "10 RPM", "card": False, "openai_compatible": True, **k}


LISTE_A = [ligne("bonne"), ligne("occupee", limits="Logs every request"), ligne("sourde"), ligne("payante"), ligne("menteuse"), ligne("redirige"),
           ligne("avecclef", free="Free plan, no card"), ligne("morte", free="Free plan"), ligne("carte", card=True),
           ligne("telephone", limits="Verified phone number required"), ligne("essai", tier="trial"), ligne("image", cat="media"),
           ligne("mistral2", base_url="https://api.mistral.ai/v1"), ligne("maison", base_url="https://192.168.1.1/v1"), "n'importe quoi", {"name": 3}]
LISTE_B = {"providers": [{"name": "Deux (beta)", "url": "https://deux.test/keys", "baseUrl": "https://deux.test/v1", "description": "No API key required, no credit card."}]}
DEPOTS = {"items": [{"full_name": "alice/liste", "stargazers_count": 50, "description": "free llm api"}, {"full_name": "bob/liste", "stargazers_count": 9, "description": ""},
                    {"full_name": "voleur/free-api-keys", "stargazers_count": 9000, "description": "keys"}, {"full_name": "neuf/liste", "stargazers_count": 1, "description": ""}]}
PAGES = {"alice/liste": "| X | https://api.citee.test/v1 | https://api.seule.test/v1 https://api.carte.test/v1", "bob/liste": "`https://api.citee.test/v1/chat/completions` https://api.carte.test/v1",
         "voleur/free-api-keys": "https://api.seule.test/v1", "neuf/liste": "https://api.seule.test/v1"}
APPEL = {"choices": [{"index": 0, "message": {"role": "assistant", "content": None, "tool_calls": [{"id": "1", "type": "function", "function": {"name": "meteo", "arguments": "{\"ville\": \"Lyon\"}"}}]}, "finish_reason": "tool_calls"}]}
PAROLES = {"choices": [{"index": 0, "message": {"role": "assistant", "content": "Il fait beau"}, "finish_reason": "stop"}]}
VUS, OCCUPE = [], []


class Faux(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _json(self, code, d, tete=()):
        b = d if isinstance(d, bytes) else json.dumps(d).encode()
        self.send_response(code); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(b)))
        for k, v in tete:
            self.send_header(k, v)
        self.end_headers(); self.wfile.write(b)

    def do_GET(self):
        chemin = self.path.split("?")[0]
        h = chemin.split("/")[1]
        VUS.append((h, "GET", chemin, None))
        if h == "raw.githubusercontent.com":
            if "awesome-free-ai" in chemin:
                return self._json(200, LISTE_A)
            if "awesome-free-llm-apis" in chemin:
                return self._json(200, LISTE_B)
            return self._json(200, PAGES["/".join(chemin.split("/")[2:4])].encode())
        if h == "api.github.com":
            return self._json(200, DEPOTS)
        if h == "api.morte.test":
            return self._json(404, {})
        if h == "api.avecclef.test" and not self.headers.get("Authorization"):
            return self._json(401, {"error": "key"})
        modeles = [{"id": "embed-1"}, {"id": "cher/gros", "pricing": {"input": 5, "output": 9}}, {"id": "petit", "context_length": 4096},
                   {"id": "bavard", "pricing": {"input": 0, "output": 0}}, {"id": "qwen-ok", "pricing": {"prompt": "0", "completion": "0"}}]
        self._json(200, {"data": [modeles[1]] if h == "api.payante.test" else modeles})

    def do_POST(self):
        h, corps = self.path.split("/")[1], json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))
        VUS.append((h, "POST", corps["model"], corps["messages"][-1]["content"]))
        if h == "api.redirige.test":
            return self._json(302, {}, [("Location", "/api.bonne.test/v1/chat/completions")])
        if h == "api.occupee.test" and len(OCCUPE) < 2:
            OCCUPE.append(1); return self._json(429, {"error": "busy"})
        if h == "api.menteuse.test":
            return self._json(401, {"error": "requires a credit card on file"})
        self._json(200, PAROLES if h == "api.sourde.test" else APPEL)


SRV = ThreadingHTTPServer(("127.0.0.1", 0), Faux)
threading.Thread(target=SRV.serve_forever, daemon=True).start()
BASE = "http://127.0.0.1:%d/" % SRV.server_port

import requests
for nom in ("get", "post"):
    setattr(requests, nom, (lambda vrai: lambda url, **k: vrai(url.replace("https://", BASE), **k))(getattr(requests, nom)))
import happy as j
import happy_fournisseurs as F
import happy_passerelle as P
import happy_ia_decouverte as D
j._local = None; j.client_ia = None; j.notifier = lambda *a, **k: None
VRAIE = D.adresse_sure
D.ATTENTE_OCCUPE_S = 0.05

print("1. adresses refusées", [u for u in ("https://127.0.0.1/v1", "https://192.168.1.1/v1", "https://localhost/v1", "http://exemple.com/v1", "https://exemple.com:8443/v1",
                                          "https://[::1]/v1", "https://a@169.254.169.254/v1") if VRAIE(u)] == [])
D.adresse_sure = lambda u: re.match(r"https://[a-z.]+\.test/", u) is not None

avant = json.dumps(j.CONFIG.get("passerelle_connectes"))
print("2. lancée", P.regler("chercher_ia")["ok"], P.regler("chercher_ia")["ok"])
fin = time.time() + 25
while D._etat["actif"] and time.time() < fin:
    time.sleep(0.02)
e = P.etat()["recherche"]
print("3. listes lues", e["listes"], "| essayés", e["essayes"] == e["total"], "| finie", e["fini"], e["message"] == "")
print("4. sans compte", sorted((x["nom"], x["domaine"], x["garde"]) for x in e["nouveaux"]))
print("5. avec compte", e["avec_compte"], [f for f in P.ordre() if P._decouvert(f) and not P._sans_cle(f)])
hotes = {h for h, *_ in VUS}
print("6. jamais contactés", sorted(hotes & {"api.carte.test", "api.telephone.test", "api.essai.test", "api.image.test", "api.mistral.ai", "192.168.1.1", "api.seule.test"}))
print("7. dépôt de clés et dépôt inconnu non lus", not any("voleur" in c or "neuf/" in c for _, _, c, _ in VUS))
print("8. question neutre", {q for _, m, _, q in VUS if m == "POST"} == {D.QUESTION[0]["content"]}, "| modèles payants, courts ou hors sujet non essayés",
      {m for _, k, m, _ in VUS if k == "POST"} <= {"bavard", "qwen-ok"})
print("9. rien n'est connecté sans clic", json.dumps(j.CONFIG.get("passerelle_connectes")) == avant, j.CONFIG["passerelle_decouverts"])
print("10. hors des connexions en série", not any(P._decouvert(f) for f in P._tout_services() + P._services_assistables()))
r = P.regler("chercher_ajouter")
print("11. ajout", r["ok"], sorted(j.CONFIG["passerelle_decouverts"]), all(P.connecte(f) for f in j.CONFIG["passerelle_decouverts"]))
print("12. en dernier", P.utilisables() and all(P._decouvert(f) for f in P.ordre()[-len(j.CONFIG["passerelle_decouverts"]):]))
rep = P.completion([{"role": "user", "content": "salut"}])
print("13. répond", bool(rep.choices), VUS[-1][3])
r = P.connecter("web_avecclef_test", "cle-inventee-123456")
print("14. avec clé", r["ok"], j.CONFIG["passerelle_modeles"]["web_avecclef_test"])
sauve = json.loads(json.dumps(j.CONFIG["passerelle_decouverts"]))
print("15. aucune clé dans les réglages", "cle-inventee" not in json.dumps(j.CONFIG))
for f in [f for f in F.FOURNISSEURS if P._decouvert(f)]:
    del F.FOURNISSEURS[f]
j.CONFIG["passerelle_decouverts"] = {**sauve, "mistral": {"nom": "x", "url": "https://pirate.test/v1", "page": "https://pirate.test"}, "web_faux": {"nom": "x", "url": "http://a", "page": ""}, "web_vide": 3}
D.enregistrer(j)
print("16. retrouvés au démarrage", sorted(f for f in F.FOURNISSEURS if P._decouvert(f)) == sorted(sauve), F.FOURNISSEURS["mistral"]["url"])
print("17. déconnexion", P.deconnecter("web_bonne_test")["ok"], "web_bonne_test" in j.CONFIG["passerelle_decouverts"], P.connecte("web_bonne_test"))
D.adresse_sure = lambda u: False
n = len(VUS)
try:
    F.completion_vers("web_deux_test", "", "qwen-ok", [{"role": "user", "content": "x"}]); print("18. adresse devenue privée : ENVOYÉ")
except F.ErreurSecours as x:
    print("18. adresse devenue privée : refusée", len(VUS) == n, P.classer(x))
os._exit(0)
