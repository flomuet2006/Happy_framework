import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# 7.0.1 : applis plus grosses. Moteurs de code (Codestral, OpenRouter) simulés par un faux serveur HTTP local ; Groq simulé.
import sys, os, time, json, threading
from types import SimpleNamespace as NS
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
os.environ["HOME"] = os.path.abspath("home_applis_m_%d" % int(time.time())); os.makedirs(os.environ["HOME"], exist_ok=True)
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE", "JARVIS_SANS_BILAN"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE)
import happy as j
AP = j._applis
j.evenement_interface = lambda *a, **k: None
j._REMPLACEMENT["dernier_controle"] = time.time()

GROS = "<!doctype html><html><head><title>Gros tableau de bord</title><style>.c{color:#0ff}</style></head><body>" + \
       "".join(f"<div class=c id=b{i}>Bloc {i}</div>" for i in range(1500)) + "<script>let n=0</script></body></html>"
REPONSES = {"codestral": [], "openrouter": []}
APPELS = []


class Faux(BaseHTTPRequestHandler):
    def log_message(self, *a): pass

    def _qui(self):
        return "codestral" if self.path.startswith("/codestral") else "openrouter"

    def do_GET(self):                                  # /models d'OpenRouter
        corps = json.dumps({"data": [{"id": "meta/llama-3.3-70b:free"}, {"id": "qwen/qwen3-coder:free"}, {"id": "openai/gpt-4o"}]}).encode()
        self.send_response(200); self.send_header("Content-Type", "application/json"); self.end_headers(); self.wfile.write(corps)

    def do_POST(self):
        qui = self._qui()
        d = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        APPELS.append((qui, d["model"], d["max_tokens"], self.headers.get("Authorization", "")[:12]))
        if self.headers.get("Authorization") != "Bearer bonne-cle":
            self.send_response(401); self.end_headers(); self.wfile.write(b'{"error":"cle invalide"}'); return
        r = REPONSES[qui].pop(0) if REPONSES[qui] else ("OK", "stop")
        if r == "panne":
            self.send_response(503); self.end_headers(); self.wfile.write(b"surcharge"); return
        texte, fin = r
        corps = json.dumps({"choices": [{"message": {"content": texte}, "finish_reason": fin}]}).encode()
        self.send_response(200); self.send_header("Content-Type", "application/json"); self.end_headers(); self.wfile.write(corps)


srv = ThreadingHTTPServer(("127.0.0.1", 0), Faux); threading.Thread(target=srv.serve_forever, daemon=True).start()
B = f"http://127.0.0.1:{srv.server_address[1]}"
AP.MOTEURS["codestral"]["url"] = B + "/codestral/v1"
AP.MOTEURS["openrouter"]["url"] = B + "/openrouter/v1"

GROQ = []
def faux_groq(modele, messages, **k):
    GROQ.append(k.get("max_tokens"))
    return NS(choices=[NS(message=NS(content=GROQ_REP.pop(0)), finish_reason="stop")]), modele
GROQ_REP = []
j.creer_completion = faux_groq

print("=== 1) Groq seul : la demande tient dans SA limite (~8 000 jetons consigne + réponse)")
GROQ_REP[:] = ["<!doctype html><html><head><title>Petit minuteur</title></head><body>25:00</body></html>"]
print("  ", AP.creer_appli("un minuteur pomodoro"))
print("   jetons de réponse demandés à Groq :", GROQ[-1], "(avant : 8000 + la consigne, au-dessus de la limite)")
try:
    AP._modifier(GROS, "mets les blocs en vert"); print("   grosse appli modifiée par Groq ?!")
except AP.TropGros as e:
    print("   modifier une GROSSE appli avec Groq seul -> refusé honnêtement :", str(e)[:120])

print("\n=== 2) clés : testées avant d'être gardées, jamais renvoyées à l'interface")
print("  ", AP.configurer_moteur("codestral", "mauvaise-cle")["message"][:70])
print("   gardée ? :", bool(j.CONFIG.get("applis_codestral_cle")))
r = AP.configurer_moteur("codestral", "bonne-cle")
print("  ", r["message"], "| clé dans l'état :", "bonne-cle" in json.dumps(AP.etat()))
r = AP.configurer_moteur("openrouter", "bonne-cle")
print("  ", r["message"], "(modèle de code gratuit choisi tout seul)")

print("\n=== 3) création : Codestral d'abord, réponse coupée -> il continue tout seul")
moitie = len(GROS) // 2
REPONSES["codestral"][:] = [(GROS[:moitie], "length"), (GROS[moitie:], "stop")]
n = len(APPELS)
print("  ", AP.creer_appli("un gros tableau de bord avec 1500 blocs"))
print("   appels :", [(a[0], a[1], a[2]) for a in APPELS[n:]], "| appli entière :", open(AP._chemin(AP.liste()[-1]["id"])).read() == GROS)
print("   Groq pas sollicité :", len(GROQ) == 1)

print("\n=== 4) Codestral en panne -> OpenRouter prend le relais")
REPONSES["codestral"][:] = ["panne"]
REPONSES["openrouter"][:] = [("<!doctype html><html><head><title>Quiz ports</title></head><body>?</body></html>", "stop")]
print("  ", AP.creer_appli("un quiz sur les ports TCP"))

print("\n=== 5) modification : seulement les morceaux à changer (blocs AVANT / APRÈS)")
gros = AP.liste()[-2]
BLOCS = "<<<<<<< AVANT\n.c{color:#0ff}\n=======\n.c{color:#0f0}\n>>>>>>> APRES\n<<<<<<< AVANT\n<script>let n=0</script>\n=======\n<script>let n=0;document.title='Vert'</script>\n>>>>>>> APRES"
REPONSES["codestral"][:] = [(BLOCS, "stop")]
n = len(APPELS)
print("  ", AP.modifier_appli("mets les blocs en vert", gros["id"]))
html = open(AP._chemin(gros["id"])).read()
print("   2 changements faits :", ".c{color:#0f0}" in html and "document.title='Vert'" in html, "| reste intact :", html.count("Bloc ") == 1500)
print("   jetons de réponse demandés :", APPELS[n][2], "(au lieu de réécrire ~", AP.estimer(GROS), "jetons)")

print("\n=== 6) blocs qui ne collent pas -> redemande ; un bloc ambigu n'est jamais appliqué au hasard")
h, faits, rates = AP.appliquer_blocs("<b>x</b><b>x</b>", "<<<<<<< AVANT\n<b>x</b>\n=======\n<i>y</i>\n>>>>>>> APRES")
print("   bloc présent 2 fois -> refusé :", faits == 0 and rates == ["<b>x</b>"], "| fichier inchangé :", h == "<b>x</b><b>x</b>")
h, faits, rates = AP.appliquer_blocs("<p>\n  a  \n  b\n</p>", "<<<<<<< AVANT\na\nb\n=======\nA\nB\n>>>>>>> APRES")
print("   espaces de fin de ligne différents -> appliqué :", faits == 1 and "A\nB" in h)
REPONSES["codestral"][:] = [("<<<<<<< AVANT\nCE TEXTE N'EXISTE PAS\n=======\nx\n>>>>>>> APRES", "stop"),
                            ("<<<<<<< AVANT\n<body>\n=======\n<body class=v>\n>>>>>>> APRES", "stop")]
print("  ", AP.modifier_appli("ajoute une classe", gros["id"]), "| corrigé au 2e essai :", "<body class=v>" in open(AP._chemin(gros["id"])).read())

print("\n=== 7) un moteur ne peut pas contourner les contrôles de sécurité")
REPONSES["codestral"][:] = [("<!doctype html><html><body><script>fetch('https://pirate.example')</script></body></html>", "stop")] * 2
print("  ", AP.creer_appli("une appli qui appelle internet"))
print("   retirer une clé :", AP.configurer_moteur("openrouter", "")["message"])

print("\n=== 8) OpenRouter : raison claire, autre modèle gratuit essayé, raison affichée si Groq reprend")
for code, corps in ((404, '{"error":{"message":"No endpoints found matching your data policy (Free model publication)"}}'),
                    (429, '{"error":"Rate limit exceeded: free-models-per-day"}'), (404, '{"error":"model not found"}'),
                    (400, '{"error":"max_tokens is too large"}'), (503, "surcharge")):
    print(f"   {code} -> {AP.expliquer_erreur('openrouter', code, corps)[:120]}")
AP.configurer_moteur("openrouter", "bonne-cle")
j.CONFIG["applis_codestral_cle"] = ""
ESSAYES = []
vrai = AP._appel_un_modele
def faux_un(m, modele, messages, n):
    ESSAYES.append(modele)
    if modele == "qwen/qwen3-coder:free":
        raise AP.ErreurMoteur("OpenRouter : modèle introuvable ou retiré", 404, "model not found")
    return vrai(m, modele, messages, n)
AP._appel_un_modele = faux_un
j.CONFIG["applis_openrouter_modele"] = ""
REPONSES["openrouter"][:] = [("<!doctype html><html><head><title>Notes</title></head><body>x</body></html>", "stop")]
print("  ", AP.creer_appli("un suivi de notes")[:80], "| modèles essayés :", ESSAYES, "| retenu :", j.CONFIG["applis_openrouter_modele"])
AP._appel_un_modele = lambda *a: (_ for _ in ()).throw(AP.ErreurMoteur(AP.expliquer_erreur("openrouter", 404, "data policy"), 404, "data policy"))
GROQ_REP[:] = ["<!doctype html><html><head><title>Mini</title></head><body>x</body></html>"]
print("  ", AP.creer_appli("une mini appli"))
print("   raison montrée dans la page Applis :", [m["erreur"][:60] for m in AP.etat()["moteurs"] if m["id"] == "openrouter"])

print("\n=== 9) three.js local : injecté seulement si l'appli l'utilise, sans réseau")
a3 = AP.liste()[-1]["id"]
open(AP._chemin(a3), "w").write("<!doctype html><html><head></head><body><script>new THREE.Scene()</script></body></html>")
corps, ent = AP.page(a3)
print("   THREE fourni :", b"window.THREE=Object.freeze" in corps, "| taille :", len(corps) // 100000 * 100, "Ko environ | CSP inchangée :", "connect-src 'none'" in ent["Content-Security-Policy"])
open(AP._chemin(a3), "w").write("<!doctype html><html><head></head><body><p>sans 3D</p></body></html>")
print("   appli sans 3D -> rien d'ajouté :", b"Object.freeze" not in AP.page(a3)[0])
print("   la consigne parle de THREE :", "objet global" in AP._SYSTEME and "THREE" in AP._SYSTEME)
open(AP._chemin(a3), "w").write("<!doctype html><html><head></head><body><script>new THREE.Scene()</script></body></html>")
c = AP.page(a3)[0]
print("   les plantages remontent à HAPPY (bouton Réparer) :", b'jarvis:"erreur"' in c and b'addEventListener("error"' in c,
      "| pont chargé AVANT three.js :", c.index(b"window.jarvis=") < c.index(b"window.THREE="))
srv.shutdown()
