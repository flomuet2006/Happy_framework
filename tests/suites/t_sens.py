import os as _os, sys as _sys
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
SUITES = _os.path.dirname(_os.path.abspath(__file__))
DONNEES = _os.path.join(SUITES, "..", "donnees")
import sys, os, json, time, threading, re, unicodedata
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
os.environ["HOME"] = os.path.abspath("home_s_%d" % int(time.time())); os.makedirs(os.environ["HOME"], exist_ok=True)
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS"): os.environ[v] = "1"
CONCEPTS = [("the", "boi", "boisson", "cafe", "matin"), ("voiture", "garage", "pneu", "vidange", "auto", "clio"),
            ("chat", "chien", "animal", "veterinaire", "vaccin"), ("loyer", "bail", "appartement", "logement", "proprietaire")]
EMB = []
def emb(t):
    t = unicodedata.normalize("NFKD", t.lower()).encode("ascii", "ignore").decode()
    v = [0.05] * 6
    for i, mots in enumerate(CONCEPTS):
        v[i] += sum(1 for m in mots if re.search(r"\b" + m, t))
    return v
class O(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def _j(self, d):
        b = json.dumps(d).encode(); self.send_response(200); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def do_GET(self):
        if self.path == "/api/tags": return self._j({"models": [{"name": "qwen2.5:3b"}, {"name": "embeddinggemma:latest"}]})
        return self._j({"models": [], "version": "0.12"})
    def do_POST(self):
        c = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if self.path == "/api/embed":
            EMB.append((len(c["input"]), c.get("options")))
            return self._j({"embeddings": [emb(t) for t in c["input"]]})
        return self._j({"message": {"content": "ok"}, "done": True})
srv = ThreadingHTTPServer(("127.0.0.1", 0), O); threading.Thread(target=srv.serve_forever, daemon=True).start()
sys.path.insert(0, RACINE)
import happy as j, happy_semantique as S, happy_memoire as ME, happy_fichiers as FI, happy_local as L
if j._local is None:                               # cerveau local branché seulement si routeur_ia_actif
    L.enregistrer(j); j._local = L
j.CONFIG.update(ollama_url=f"http://127.0.0.1:{srv.server_address[1]}", memoire_auto=False); L.DUREE_CACHE_S = 3600; L.etat(frais=True)
# machine lente ou chargée : on lui laisse le temps, le résultat ne doit dépendre que des vecteurs
S.DELAI_QUESTION = 30.0; FI._charge_elevee = lambda: False
print("modèle :", S.modele(), "| actif :", S.actif())
for f in ["Il préfère le thé vert sans sucre", "Il a un chien nommé Rex", "Sa Clio doit passer au contrôle technique en mars",
          "Il est en BTS SIO", "Il habite à Lyon", "Il aime le rap français", "Son loyer est de 520 euros"] + [f"Fait neutre numéro {i} sur la musique" for i in range(30)]:
    ME.retenir(f)
ME.BUDGET_CONTEXTE = 120
def top(q):
    ctx = ME.contexte(q); return [l[2:] for l in ctx.splitlines() if l.startswith("- ")][:2]
print("avant vecteurs :", top("qu'est-ce que je bois le matin ?")[:1])   # 1er seulement : la vectorisation démarre déjà en fond
fin = time.time() + 60
while time.time() < fin and (S.etat()["souvenirs"] < 8 or S._maj_souvenirs.is_set()):     # vectorisation finie, quelle que soit la vitesse
    time.sleep(0.05)
print("après  -> bois le matin :", top("qu'est-ce que je bois le matin ?"))
print("       -> vétérinaire   :", top("il faut prendre rendez-vous chez le vétérinaire pour le vaccin"))
print("       -> vidange       :", top("je dois faire la vidange de l'auto"))
print("       -> mots-clés OK  :", top("tu sais où j'habite à Lyon ?"))
print("appels embed :", sorted(EMB[:2], key=lambda e: e[0]) + EMB[2:3], "... (options CPU :", EMB[-1][1], ")")
print("temps question (ms) :", S.etat()["t_question_ms"])
print("\n--- documents")
dossier = os.path.join(os.environ["HOME"], "Documents"); os.makedirs(dossier)
open(os.path.join(dossier, "bail_2025.txt"), "w").write("Contrat de location. Le locataire verse chaque mois la somme convenue au propriétaire de l'appartement. " * 30)
open(os.path.join(dossier, "facture_garage.txt"), "w").write("Remplacement des pneus avant et vidange moteur. Total 312 euros.")
open(os.path.join(dossier, "notes_cours.txt"), "w").write("Le modèle OSI comporte sept couches. Le loyer de Paris est cher.")
FI._racines = lambda: [dossier]; print("indexés :", FI.indexer(pause=0))
print("passages vectorisés :", S.vectoriser_documents(), "| état :", {k: S.etat()[k] for k in ("passages", "souvenirs")})
print("revectoriser (rien de neuf) :", S.vectoriser_documents())
for q in ("logement", "entretien de ma voiture", "loyer"):
    print(f"« {q} » ->", [r["nom"] for r in FI.rechercher(q)])
S._etat["erreur"] = ""; j.CONFIG["memoire_semantique"] = False
print("désactivé « logement » ->", [r["nom"] for r in FI.rechercher("logement")])
print("passages d'un long doc :", len(S._passages("Phrase de test. " * 400)), "| tailles", sorted({len(p) for p in S._passages("Phrase de test. " * 400)})[:3])
