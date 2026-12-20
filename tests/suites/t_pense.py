import os as _os, sys as _sys
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
SUITES = _os.path.dirname(_os.path.abspath(__file__))
DONNEES = _os.path.join(SUITES, "..", "donnees")
import sys, os, json, time, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
os.environ["HOME"] = os.path.abspath("home_pense_%d" % int(time.time())); os.makedirs(os.environ["HOME"], exist_ok=True)
REQ = []
REFLEXION = "Okay, the user wants me to introduce myself in one sentence in French. Let me think. First, I need to recall my name. " * 3
class FauxOllama(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    def log_message(self, *a): pass
    def _j(self, d):
        b = json.dumps(d).encode(); self.send_response(200); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def do_GET(self):
        if self.path == "/api/tags": return self._j({"models": [{"name": n} for n in ("qwen3:4b", "qwen3:4b-instruct-2507-q4_K_M", "qwen3:8b")]})
        if self.path == "/api/version": return self._j({"version": "0.12.3"})
        if self.path == "/api/ps": return self._j({"models": [{"name": "qwen3:4b", "model": "qwen3:4b", "size": 4_000_000_000, "size_vram": 2_800_000_000}]})
    def do_POST(self):
        c = json.loads(self.rfile.read(int(self.headers["Content-Length"]))); REQ.append(c)
        pense = c["model"] == "qwen3:4b"           # la variante « thinking » : réflexion SANS balise d'ouverture
        coupe = c["options"].get("num_predict", 999) < 120
        txt = (REFLEXION + ("" if coupe else "</think>\n\nBonjour, je suis HAPPY, votre assistant. Tout est prêt.")) if pense else "Bonjour, je suis HAPPY. Tout est prêt."
        if c.get("stream"):
            self.send_response(200); self.send_header("Content-Type", "application/x-ndjson"); self.end_headers()
            for i in range(0, len(txt), 5):
                self.wfile.write((json.dumps({"message": {"role": "assistant", "content": txt[i:i+5]}, "done": False}) + "\n").encode())
            self.wfile.write((json.dumps({"message": {"content": ""}, "done": True, "prompt_eval_count": 50, "eval_count": 120}) + "\n").encode())
            self.close_connection = True; return
        self._j({"message": {"role": "assistant", "content": txt}, "done": True, "done_reason": "length" if coupe else "stop", "prompt_eval_count": 50, "eval_count": 120})
srv = ThreadingHTTPServer(("127.0.0.1", 0), FauxOllama); threading.Thread(target=srv.serve_forever, daemon=True).start()
sys.path.insert(0, RACINE)
import happy as j, happy_local as L
if j._local is None:                               # cerveau local branché seulement si routeur_ia_actif
    L.enregistrer(j); j._local = L
j.CONFIG.update(ollama_url=f"http://127.0.0.1:{srv.server_address[1]}", modele_local="qwen3:4b"); L.etat(frais=True)
print("contexte par défaut:", L._contexte(), "| modèle conseillé:", L.MODELE_CONSEILLE)
# A) SANS sonde (premier appel) : la réflexion ne doit plus fuiter
L._profils.clear()
r = L.completion("local:qwen3:4b", [{"role": "user", "content": "Présente-toi"}], max_tokens=300)
print("A) réponse:", repr(r.choices[0].message.content), "| détecté « pense toujours »:", L.pense_toujours("qwen3:4b"))
# B) réponse coupée en pleine réflexion -> vide (pas de texte anglais)
r = L.completion("local:qwen3:4b", [{"role": "user", "content": "Présente-toi"}], max_tokens=80)
print("B) coupée:", repr(r.choices[0].message.content))
# C) flux vocal : seulement la vraie réponse
phrases = []
for p in L.completion("local:qwen3:4b", [{"role": "user", "content": "x"}], max_tokens=300, stream=True):
    if p.choices[0].delta.content: phrases.append(p.choices[0].delta.content)
print("C) flux:", repr("".join(phrases)))
# D) sonde au démarrage sur un profil vierge + carte graphique + conseils
L._profils.clear(); p = L.sonder("qwen3:4b"); pr = L.profil("qwen3:4b")
print("D) sonde:", {k: p.get(k) for k in ("pense_toujours", "gpu_pct")}, "| conseils:", [c[:70] for c in pr["conseils"]])
# E) /no_think pour Qwen3 hybride, rien pour la version instruct
REQ.clear(); L.completion("local:qwen3:8b", [{"role": "system", "content": "Tu es HAPPY."}, {"role": "user", "content": "x"}])
L.completion("local:qwen3:4b-instruct-2507-q4_K_M", [{"role": "system", "content": "Tu es HAPPY."}, {"role": "user", "content": "x"}])
print("E) /no_think qwen3:8b:", REQ[0]["messages"][0]["content"].endswith("/no_think"), "| instruct:", REQ[1]["messages"][0]["content"].endswith("/no_think"))
# F) allègement : long historique + outils -> tient dans 4096
hist = [{"role": "system", "content": "Tu es HAPPY. " * 80}] + [{"role": "user" if i % 2 == 0 else "assistant", "content": "Message assez long numéro %d. " % i * 20} for i in range(30)] + [{"role": "user", "content": "Quelle heure ?"}]
outils = [t for t in j.TOOLS][:17]
REQ.clear(); L.completion("local:qwen3:4b-instruct-2507-q4_K_M", hist, tools=outils, max_tokens=400)
envoye = REQ[0]
print(f"F) messages envoyés: {len(envoye['messages'])}/{len(hist)} | estimation: {L._estimer(envoye['messages'], envoye['tools'])} jetons (contexte {L._contexte()}) | dernier = question: {envoye['messages'][-1]['content']!r}")
print("   outils compacts (plus courts que les complets) :", len(json.dumps(envoye["tools"])) < len(json.dumps(outils)))
# G) beaucoup trop long -> erreur « contexte » (HAPPY bascule alors sur Groq)
try:
    L.completion("local:qwen3:4b-instruct-2507-q4_K_M", [{"role": "user", "content": "x" * 40000}]); print("G) KO")
except L.ErreurLocale as e: print("G) trop long ->", e.categorie)
