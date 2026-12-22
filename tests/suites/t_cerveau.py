import os as _os, sys as _sys
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
SUITES = _os.path.dirname(_os.path.abspath(__file__))
DONNEES = _os.path.join(SUITES, "..", "donnees")
import sys, os, json, time, threading
from types import SimpleNamespace as NS
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
os.environ["HOME"] = os.path.abspath("home_cerveau_%d" % int(time.time())); os.makedirs(os.environ["HOME"], exist_ok=True)
# ---------------- faux Ollama (format de l'API officielle /api/chat, /api/tags, /api/pull)
REQ = []; OLLAMA = {"on": True, "modeles": ["qwen3:4b"]}
class FauxOllama(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    def log_message(self, *a): pass
    def _j(self, d, code=200):
        b = json.dumps(d).encode(); self.send_response(code); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def do_GET(self):
        if self.path == "/api/tags": return self._j({"models": [{"name": m} for m in OLLAMA["modeles"]]})
        if self.path == "/api/version": return self._j({"version": "0.12.3"})
        self._j({}, 404)
    def do_POST(self):
        c = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if self.path == "/api/pull":
            self.send_response(200); self.send_header("Content-Type", "application/x-ndjson"); self.end_headers()
            for p in (0, 50, 100):
                self.wfile.write((json.dumps({"status": "pulling", "total": 100, "completed": p}) + "\n").encode()); time.sleep(0.05)
            self.wfile.write(b'{"status":"success"}\n'); OLLAMA["modeles"].append(c["model"]); self.close_connection = True; return
        REQ.append(c)
        msgs = c["messages"]; dernier = msgs[-1]
        if dernier["role"] == "tool":
            msg = {"role": "assistant", "content": f"Il est {dernier['content'].split()[-1].rstrip('.')}, Monsieur."}
        elif c.get("tools") and "heure" in dernier["content"].lower():
            msg = {"role": "assistant", "content": "", "tool_calls": [{"function": {"name": "donner_heure", "arguments": {}}}]}
        else:
            msg = {"role": "assistant", "content": "<think>réflexion cachée</think>Bonjour. Je suis HAPPY, en local. Tout va bien."}
        if c.get("stream"):
            self.send_response(200); self.send_header("Content-Type", "application/x-ndjson"); self.end_headers()
            txt = msg["content"]
            for morceau in [txt[i:i+7] for i in range(0, len(txt), 7)]:
                self.wfile.write((json.dumps({"message": {"role": "assistant", "content": morceau}, "done": False}) + "\n").encode())
            if msg.get("tool_calls"):
                self.wfile.write((json.dumps({"message": {"role": "assistant", "content": "", "tool_calls": msg["tool_calls"]}, "done": False}) + "\n").encode())
            self.wfile.write((json.dumps({"message": {"role": "assistant", "content": ""}, "done": True, "done_reason": "stop", "prompt_eval_count": 900, "eval_count": 30}) + "\n").encode())
            self.close_connection = True; return
        self._j({"message": msg, "done": True, "done_reason": "stop", "prompt_eval_count": 900, "eval_count": 25})
srv = ThreadingHTTPServer(("127.0.0.1", 0), FauxOllama); threading.Thread(target=srv.serve_forever, daemon=True).start()
sys.path.insert(0, RACINE)
import happy as j, happy_local as L
if j._local is None:                               # cerveau local branché seulement si routeur_ia_actif
    L.enregistrer(j); j._local = L
j.CONFIG["ollama_url"] = f"http://127.0.0.1:{srv.server_address[1]}"; j.CONFIG["modele_local"] = "qwen3:4b"; L.etat(frais=True)
dits = []; j.sortie_callback = lambda m: dits.append(m); j._prononcer = lambda a: None
# ---------------- faux Groq
class Quota(Exception):
    status_code = 429
    def __str__(self): return "rate limit reached, please try again in 20s"
GROQ = {"mode": "ok", "appels": 0}
def creer(**kw):
    GROQ["appels"] += 1
    if GROQ["mode"] == "quota": raise Quota()
    return NS(choices=[NS(message=NS(content="Réponse détaillée de Groq.", tool_calls=None), finish_reason="stop")], usage=NS(total_tokens=1500))
j.client_ia = NS(chat=NS(completions=NS(create=creer)))
j.CONFIG["voix_streaming"] = False; j.CONFIG["memoire_auto"] = False
# 1) routeur
print("1) ROUTEUR")
for q in ["Quelle heure est-il ?", "Allume la lumière du salon", "Merci beaucoup", "Mets un minuteur de 5 minutes pour les pâtes",
          "Explique-moi pourquoi le ciel est bleu", "Compare Python et Java pour un débutant", "Écris un script Python qui trie une liste",
          "Qui est le président du Brésil ?", "Fais ceci puis ensuite cela et aussi autre chose", "Ça va ?"]:
    m, raison = L.choisir(q); print(f"   {'LOCAL' if L.est_local(m) else 'GROQ '} | {q} ({raison})")
# 2) question simple -> local, avec appel d'outil
REQ.clear(); GROQ["appels"] = 0
r = j.demander_a_lia("Quelle heure est-il ?")
print("2) réponse:", r, "| requêtes Ollama:", len(REQ), "| Groq:", GROQ["appels"])
print("   think désactivé:", REQ[0].get("think") is False, "| num_ctx:", REQ[0]["options"]["num_ctx"], "| outils envoyés:", len(REQ[0].get("tools", [])))
print("   tour 2 (format Ollama) :", [(m["role"], m.get("tool_name"), m.get("tool_calls", [{}])[0].get("function") if m.get("tool_calls") else None) for m in REQ[1]["messages"][-2:]])
# 3) flux vocal : phrases au fil de l'eau, réflexion <think> retirée
j.CONFIG["voix_streaming"] = True; phrases = []
r = j.demander_a_lia("Bonjour", on_phrase=phrases.append)
print("3) flux:", phrases, "| <think> absent:", all("think" not in p for p in phrases)); j.CONFIG["voix_streaming"] = False
# 4) question complexe -> Groq
GROQ["appels"] = 0; REQ.clear(); r = j.demander_a_lia("Explique-moi en détail pourquoi les étoiles brillent")
print("4) complexe:", r, "| Groq:", GROQ["appels"], "| Ollama:", len(REQ))
# 5) Groq saturé -> relais local, puis le routeur préfère le local
GROQ["mode"] = "quota"; REQ.clear(); notifs = []; j.toast_callback = lambda m, t: notifs.append(m)
r = j.demander_a_lia("Compare en détail les avantages des voitures électriques et thermiques")
print("5) Groq saturé:", r, "| Ollama:", len(REQ), "| notif:", [n for n in notifs if "local" in n][:1], "| groq_sature:", j.groq_sature())
print("   suivante complexe pendant saturation:", L.choisir("Explique-moi la relativité")[1])
GROQ["mode"] = "ok"; j._GROQ_SATURE_JUSQUA = 0
# 6) Ollama éteint -> tout en Groq, même pour « quelle heure »
OLLAMA["on"] = False; j.CONFIG["ollama_url"] = "http://127.0.0.1:9"; L.etat(frais=True); GROQ["appels"] = 0
r = j.demander_a_lia("Merci"); print("6) Ollama éteint:", r, "| Groq:", GROQ["appels"])
j.CONFIG["ollama_url"] = f"http://127.0.0.1:{srv.server_address[1]}"; j.CONFIG["modele_local"] = "qwen3:4b"; L.etat(frais=True)
# 7) sans clé Groq : tout en local, même une question complexe
sauve = j.client_ia; j.client_ia = None; REQ.clear()
r = j.demander_a_lia("Explique-moi la photosynthèse"); print("7) sans Groq:", r, "| Ollama:", len(REQ), "| ia_disponible:", j.ia_disponible())
j.client_ia = sauve
# 8) mémoire apprise en local
print("8) modèle de fond:", j.modele_arriere_plan())
# 9) statistiques
st = L.statistiques(); print(f"9) stats: part locale {st['part_locale']} % | local {st['local']['appels']} appels | groq {st['groq']['appels']} appels ({st['groq']['erreurs']} erreurs) | jetons groq auj. {st['groq_jetons_aujourdhui']}")
# 10) téléchargement d'un modèle
def jusqua(f, s=30):                       # attend un résultat au lieu d'un temps fixe (serveur de tests parfois très lent)
    fin = time.time() + s
    while time.time() < fin and not f():
        time.sleep(0.03)


print("10)", L.telecharger_modele("llama3.2:3b")["message"]); jusqua(lambda: L.etat_telechargement()["message"] == "Modèle prêt."); print("    ", L.etat_telechargement(), "| présent:", "llama3.2:3b" in L.etat(frais=True)["modeles"])
