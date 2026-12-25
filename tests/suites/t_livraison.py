import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# 10.2 : une nouvelle version lancée alors qu'une ancienne tourne encore : l'ancienne est fermée, puis la place est prise.
import json, os, subprocess, sys, time
os.environ["HOME"] = os.path.abspath("home_li_%d" % int(time.time())); os.makedirs(os.environ["HOME"], exist_ok=True)
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE)
import happy as j
import happy_systeme as S

FAUX = """
import http.server, json, os, sys, threading
class G(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def rep(self):
        self.send_response(200); self.end_headers(); self.wfile.write(b"{}")
    do_GET = rep
    def do_POST(self):
        self.rep()
        if self.path == "/api/quitter" and self.headers["X-Jarvis-Token"] == "jeton" and sys.argv[1] == "poli": threading.Timer(0.2, os._exit, (0,)).start()
s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), G); print(s.server_address[1], flush=True); s.serve_forever()
"""


def ouvrir(genre, **infos):
    p = subprocess.Popen([sys.executable, "-c", FAUX, genre], stdout=subprocess.PIPE, text=True)
    with open(S.CHEMIN_INSTANCE, "w", encoding="utf-8") as f:
        json.dump({"port": int(p.stdout.readline()), "jeton": "jeton", "pid": p.pid, **infos}, f)
    return p


for nom, genre, infos in (("ancienne version, sans date", "poli", {}),
                          ("même date, autre dossier", "poli", {"livraison": j.LIVRAISON, "dossier": "/ailleurs"}),
                          ("ancienne version bloquée", "sourd", {"livraison": "2020-01-01T00:00", "dossier": S.DOSSIER}),
                          ("la même version", "poli", {"livraison": j.LIVRAISON, "dossier": S.DOSSIER})):
    p = ouvrir(genre, **infos)
    print(f"{nom:30} trouvée : {S.instance_existante() is not None} | place libre : {S.ceder_la_place()} | fermée : {p.poll() is not None}")
    p.kill(); p.wait()
print("rien d'ouvert                  trouvée :", S.instance_existante() is not None)
S.enregistrer_instance(1, "x")
with open(S.CHEMIN_INSTANCE, encoding="utf-8") as f:
    print("noté au lancement :", sorted(json.load(f)))
