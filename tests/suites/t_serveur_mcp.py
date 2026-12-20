import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# HAPPY comme serveur MCP (happy_serveur_mcp) et le pont stdio pour Claude Desktop (happy_mcp_pont).
import sys, os, time, json, socket, subprocess, datetime
os.environ["HOME"] = os.path.abspath("home_smcp_%d" % int(time.time())); os.makedirs(os.environ["HOME"], exist_ok=True)
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE", "JARVIS_SANS_BRIEF"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE)
import happy as j
import happy_serveur_mcp as S
import happy_outils as O
import requests

def port_libre():
    s = socket.socket(); s.bind(("127.0.0.1", 0)); p = s.getsockname()[1]; s.close(); return p

print("=== 1. Coupé par défaut")
print("module chargé :", j._serveur_mcp is S, "| voulu :", S.etat()["voulu"], "| actif :", S.etat()["actif"])
PORT = port_libre()
S.regler("port", PORT)
r = S.regler("actif", True)
print("activé :", r["actif"], "| lecture seule :", r["lecture_seule"], "| outils :", [o["nom"] for o in r["outils"]])
JETON = S.jeton()
URL = f"http://127.0.0.1:{PORT}/mcp"
H = {"Authorization": f"Bearer {JETON}", "Content-Type": "application/json", "Accept": "application/json, text/event-stream"}
sess = requests.Session(); sess.trust_env = False
def rpc(methode, params=None, ident=1, entetes=H, url=URL):
    m = {"jsonrpc": "2.0", "method": methode, **({"id": ident} if ident is not None else {}), **({"params": params} if params is not None else {})}
    return sess.post(url, data=json.dumps(m), headers=entetes, timeout=10)

print("\n=== 2. Sécurité")
print("sans jeton :", rpc("tools/list", entetes={"Content-Type": "application/json"}).status_code)
print("faux jeton :", rpc("tools/list", entetes={**H, "Authorization": "Bearer faux"}).status_code)
print("site web (Origin) :", rpc("tools/list", entetes={**H, "Origin": "https://site-malveillant.example"}).status_code)
print("Host étranger (rebinding) :", rpc("tools/list", entetes={**H, "Host": f"attaquant.example:{PORT}"}).status_code)
print("GET :", sess.get(URL, headers=H, timeout=5).status_code, "| autre adresse :", sess.post(f"http://127.0.0.1:{PORT}/autre", data="{}", headers=H).status_code)
print("jeton dans l'adresse :", rpc("ping", url=f"{URL}/{JETON}", entetes={"Content-Type": "application/json"}).status_code)
print("écoute seulement en local :", S._etat["serveur"].server_address[0])

print("\n=== 3. Protocole")
init = rpc("initialize", {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "client-test", "version": "1"}}).json()["result"]
print("initialize :", init["protocolVersion"], init["serverInfo"]["name"], "| outils annoncés :", "tools" in init["capabilities"])
print("version inconnue -> la nôtre :", rpc("initialize", {"protocolVersion": "1999-01-01"}).json()["result"]["protocolVersion"])
print("notification :", rpc("notifications/initialized", ident=None).status_code)
print("discover :", rpc("server/discover").json()["result"]["supportedVersions"][0])
print("version 2026 sans initialize :", rpc("tools/list", {"_meta": {"io.modelcontextprotocol/protocolVersion": "2026-07-28"}}).json()["result"]["resultType"])
print("version refusée :", rpc("tools/list", {"_meta": {"io.modelcontextprotocol/protocolVersion": "2030-01-01"}}).json()["error"]["code"])
outils = rpc("tools/list").json()["result"]["tools"]
print("tools/list :", [o["name"] for o in outils], "| tous en lecture seule :", all(o["annotations"]["readOnlyHint"] and not o["annotations"]["destructiveHint"] for o in outils))
print("méthode inconnue :", rpc("resources/read", {"uri": "x"}).json()["error"]["code"], "| outil inconnu :", rpc("tools/call", {"name": "ajouter_evenement", "arguments": {}}).json()["error"]["code"])
print("lot :", [x["id"] for x in sess.post(URL, data=json.dumps([{"jsonrpc": "2.0", "id": 7, "method": "ping"}, {"jsonrpc": "2.0", "id": 8, "method": "ping"}]), headers=H).json()])

print("\n=== 4. Lectures")
demain = (datetime.datetime.now() + datetime.timedelta(days=1)).replace(hour=10, minute=0, second=0, microsecond=0)
O.ajouter_evenement("Oral de PHP", demain.isoformat(timespec="minutes"))
O.ajouter_tache("Réviser le TP réseau")
def appel(nom, args=None):
    r = rpc("tools/call", {"name": nom, "arguments": args or {}}).json()["result"]
    return r["isError"], r["content"][0]["text"], r.get("structuredContent")
err, texte, _ = appel("agenda", {"periode": "demain"})
print("agenda demain :", err, "| oral trouvé :", "Oral de PHP" in texte)
err, texte, _ = appel("taches")
print("tâches :", err, "|", texte.splitlines()[-1])
err, texte, _ = appel("ecole", {"sujet": "notes"})
print("école sans EcoleDirecte :", err, "| le dit :", "pas relié" in texte or "n'est pas" in texte)
err, texte, st = appel("etat_pc")
print("état du PC :", err, "| champs :", sorted(k for k in st if k in ("processeur_pct", "memoire_pct", "disque_pct", "allume_depuis", "happy")))
print("rien d'écrit : tâches toujours 1 :", O.lister_taches().startswith("1 tâche"))
print("journal :", [(e["client"].split("/")[0], e["outil"]) for e in S.etat()["journal"]][:2])

print("\n=== 5. Couper un outil")
S.regler("outil", {"nom": "ecole", "actif": False})
print("liste :", [o["name"] for o in rpc("tools/list").json()["result"]["tools"]], "| appel refusé :", rpc("tools/call", {"name": "ecole"}).json()["error"]["code"])
S.regler("outil", {"nom": "ecole", "actif": True})

print("\n=== 6. Pont stdio (Claude Desktop)")
env = {**os.environ, "HAPPY_DOSSIER_DONNEES": j.DOSSIER_DONNEES, "NO_PROXY": "*"}
def pont(messages):
    entree = "".join(json.dumps(m) + "\n" for m in messages)
    p = subprocess.run([sys.executable, os.path.join(RACINE, "happy_mcp_pont.py")], input=entree, capture_output=True, text=True, encoding="utf-8", env=env, timeout=60)
    return [json.loads(l) for l in p.stdout.splitlines() if l.strip()]
MSG = [{"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "claude-ai", "version": "0"}}},
       {"jsonrpc": "2.0", "method": "notifications/initialized"},
       {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
       {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "taches", "arguments": {}}}]
rep = pont(MSG)
print("réponses :", [x["id"] for x in rep], "| outils :", len(rep[1]["result"]["tools"]), "| tâche lue :", "Réviser le TP réseau" in rep[2]["result"]["content"][0]["text"])
print("client noté :", S.etat()["journal"][0]["client"])
print("config Claude Desktop :", list(S.configurations().get("claude_desktop", {}).get("mcpServers", {}).get("happy", {})))

print("\n=== 7. HAPPY fermé")
S.regler("actif", False)
print("fermé :", not S.etat()["actif"], "| voulu :", j.CONFIG["serveur_mcp_actif"])
rep = pont(MSG)
print("initialize :", rep[0]["result"]["serverInfo"]["name"], "| outils gardés :", len(rep[1]["result"]["tools"]),
      "| lecture :", rep[2]["result"]["isError"], "HAPPY n'est pas joignable" in rep[2]["result"]["content"][0]["text"])
print("nouveau jeton :", S.regler("nouveau_jeton")["message"][:13], S.jeton() != JETON)
