import os as _os, sys as _sys
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
SUITES = _os.path.dirname(_os.path.abspath(__file__))
DONNEES = _os.path.join(SUITES, "..", "donnees")
import sys, os, json, time, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
os.environ["HOME"] = os.path.abspath("home_m_%d" % int(time.time())); os.makedirs(os.environ["HOME"], exist_ok=True)
os.environ["JARVIS_SANS_MCP"] = "1"; os.environ["JARVIS_SANS_TELEGRAM"] = "1"
sys.path.insert(0, RACINE)
SESS = []
class Http(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_POST(self):
        m = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if self.headers.get("Authorization") != "Bearer secret": self.send_response(401); self.end_headers(); return
        SESS.append(self.headers.get("Mcp-Session-Id"))
        if "id" not in m: self.send_response(202); self.end_headers(); return
        r = {"protocolVersion": "2025-03-26", "capabilities": {}} if m["method"] == "initialize" else \
            {"tools": [{"name": "meteo_spatiale", "description": "Météo spatiale (éruptions solaires)", "annotations": {"readOnlyHint": True}, "inputSchema": {"type": "object", "properties": {}}}]} if m["method"] == "tools/list" else \
            {"content": [{"type": "text", "text": "Éruption solaire de classe M prévue."}]}
        corps = "event: message\ndata: " + json.dumps({"jsonrpc": "2.0", "method": "notifications/message"}) + "\n\n" + \
                "event: message\ndata: " + json.dumps({"jsonrpc": "2.0", "id": m["id"], "result": r}) + "\n\n"
        self.send_response(200); self.send_header("Content-Type", "text/event-stream"); self.send_header("Mcp-Session-Id", "S1"); self.end_headers(); self.wfile.write(corps.encode())
srv = ThreadingHTTPServer(("127.0.0.1", 0), Http); threading.Thread(target=srv.serve_forever, daemon=True).start()
import happy as j, happy_mcp as M
M._SERVEURS_TECHPOWERUP = {}              # les bases TechPowerUp sont sur Internet : leurs outils arrivaient ou non selon la machine
cfg = {"mcpServers": {
    "notion": {"command": sys.executable, "args": [os.path.join(SUITES, "faux_mcp.py")], "mots_cles": "notion page",
               "confiance": ["chercherPage", "outil_3"]},
    "espace": {"url": f"http://127.0.0.1:{srv.server_address[1]}/mcp", "headers": {"Authorization": "Bearer secret"}, "distant": True,
               "confiance": ["meteo_spatiale"]},   # 9.6 : readOnlyHint ne suffit plus, la confiance vient de toi
    "casse": {"command": "programme-qui-nexiste-pas"},
    "off": {"command": "x", "disabled": True}}}
print(M.enregistrer_config("pas du json")["message"])
print(M.enregistrer_config(json.dumps(cfg))["message"])
time.sleep(3)
for s in M.etat()["serveurs"]:
    if s["nom"] in cfg["mcpServers"]:
        print(" ", s["nom"], s["etat"], s["outils"], s["erreur"][:70])
noms = lambda q: sorted(t["function"]["name"] for t in j._outils_pour([{"role": "user", "content": q}]) if t["function"]["name"].startswith("mcp_"))
print("quelle heure ->", noms("quelle heure est-il ?"))
print("notion ->", len(noms("cherche ma page notion sur les vacances")), noms("cherche ma page notion sur les vacances")[:3])
print("factures (sans dire notion) ->", len(noms("lance l'outil des factures clients numéro 3")))
print("éruption solaire ->", noms("y a-t-il une éruption solaire ?"))
sch = [t for t in j.TOOLS if t["function"]["name"] == "mcp_notion__supprimer_page"][0]["function"]["description"]
print("destructif :", sch[:60]); print("$schema retiré :", "$schema" not in [t for t in j.TOOLS if t["function"]["name"] == "mcp_notion__chercherpage"][0]["function"]["parameters"])
print("appel :", j.OUTILS_DISPONIBLES["mcp_notion__chercherpage"](titre="Vacances").splitlines()[0])
print("\n=== 6.14 : une action qui modifie ou détruit attend TON « oui » (appliqué par le code)")
print("sensible ? supprimer (destructeur) :", M.sensible(M._serveurs["notion"], {"name": "supprimer_page", "annotations": {"destructiveHint": True}}),
      "| sans annotation :", M.sensible(M._serveurs["notion"], {"name": "outil_5"}),
      "| lecture seule :", M.sensible(M._serveurs["notion"], {"name": "x", "annotations": {"readOnlyHint": True}}),
      "| dans ta liste de confiance :", M.sensible(M._serveurs["notion"], {"name": "chercherPage"}))
print("l'IA appelle supprimer :", j.OUTILS_DISPONIBLES["mcp_notion__supprimer_page"](id="1")[:80])
print("en attente :", {k: v for k, v in M.en_attente().items() if k in ("serveur", "outil", "arguments")})
print("« oui » dans le même message que la demande -> ignoré :", M.traiter_reflexe("oui", "oui"))
M.nouveau_tour()
print("« oui » au message suivant ->", M.traiter_reflexe("oui", "oui").splitlines()[0])
print("plus rien en attente :", M.en_attente() == {})
j.OUTILS_DISPONIBLES["mcp_notion__outil_5"]()
M.nouveau_tour()
print("« non » ->", M.traiter_reflexe("non merci", "non merci"), "| « oui » ensuite ->", M.traiter_reflexe("oui", "oui"))
j.OUTILS_DISPONIBLES["mcp_notion__outil_5"]()
M._attente["t"] -= 700; M.nouveau_tour()
print("attente de plus de 10 min -> « oui » ignoré :", M.traiter_reflexe("oui", "oui"))
print("aucun outil pour confirmer à ta place :", not any("confirm" in t["function"]["name"] for t in j.TOOLS if t["function"]["name"].startswith("mcp")))
print("branché sur ton « oui » :", M in j.MODULES)
print()
print("plantage :", j.OUTILS_DISPONIBLES["mcp_notion__outil_3"]().splitlines()[0][:90])
print("relancé après plantage :", j.OUTILS_DISPONIBLES["mcp_notion__chercherpage"](titre="Cours").splitlines()[0])
print("http :", j.OUTILS_DISPONIBLES["mcp_espace__meteo_spatiale"]().splitlines()[0], "| session :", SESS[-1])
print("distant : espace", "mcp_espace__meteo_spatiale" in j.OUTILS_DISTANT, "| notion", "mcp_notion__chercherpage" in j.OUTILS_DISTANT)
print("via l'IA (outil exécuté par jarvis) :", j._executer_outils if hasattr(j, "_executer_outils") else "")
print(M.enregistrer_config(json.dumps({"notion": cfg["mcpServers"]["notion"]}))["message"])
_fin = time.time() + 20                      # le rechargement est en arrière-plan (plus lent sous Windows)
while time.time() < _fin:
    _n = [s["outils"] for s in M.etat()["serveurs"] if s["nom"] == "notion"]
    if _n and _n[0] and sum(t["function"]["name"].startswith("mcp_") for t in j.TOOLS) == _n[0]:
        break
    time.sleep(0.2)
print("après rechargement :", [(s["nom"], s["outils"]) for s in M.etat()["serveurs"] if s["nom"] == "notion"], "| outils mcp dans TOOLS :", sum(t["function"]["name"].startswith("mcp_") for t in j.TOOLS))
M.arreter_tout(); print("arrêt ok")
