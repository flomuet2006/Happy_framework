import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# « Mes IA » : l'utilisateur clique sur Connecter, crée sa clé lui-même et la copie : HAPPY la prend. Et NVIDIA : modèles retirés,
# muets, compte sans accès. Faux services sur 127.0.0.1, faux presse-papiers, fausse fenêtre : aucune vraie clé, aucun appel extérieur.
import sys, os, time, json, threading, types
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
os.environ["HOME"] = os.path.abspath("home_copiee_%d" % int(time.time())); os.makedirs(os.environ["HOME"], exist_ok=True)
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE)
import faux_trousseau; faux_trousseau.installer()

CLES = {"nvidia": "nvapi-" + "N1_-" * 16, "gemini": "AIza" + "g" * 35, "mistral": "M1" * 16, "openrouter": "sk-or-v1-" + "a" * 40, "clod": "cl" + "7x" * 20,
        "vaaya": "vaaya_sk_" + "v7" * 16, "runcrate": "rc_live_" + "r7" * 16}
# le vrai catalogue de NVIDIA (26 décembre 2026) : aucun des modèles que HAPPY essayait avant
CATALOGUE = """bigcode/starcoder2-15b fastino/gliner2-pii google/gemma-3-12b-it google/gemma-3-4b-it minimaxai/minimax-m3.1-flash moonshotai/kimi-k3.1-pro
nvidia/ai-synthetic-video-detector nvidia/cosmos-reason2-8b nvidia/embed-qa-4 nvidia/ising-calibration-1.5-31b nvidia/llama-3.1-nemoguard-8b-topic-control
nvidia/nemotron-3-nano-omni-30b-a3b-reasoning nvidia/nemotron-3-ultra-550b-a55b nvidia/nemotron-3.5-bolt-e4b nvidia/nemotron-3.5-decision-8b
nvidia/nemotron-3.5-lightning-30b-a3b nvidia/nemotron-3.5-super-vl-120b-a12b nvidia/nvclip nvidia/riva-translate-4b-instruct-v2 perplexity-ai/pplx-decider-v1.3
poolside/laguna-xs-2.1 qwen/qwen4-35b-a3b snowflake/arctic-embed-l stepfun-ai/step-5-preview z-ai/glm-5.3-flash""".split()
MODE = {"nvidia": "ok"}
ESSAYES, RECUS = [], []


class Faux(BaseHTTPRequestHandler):
    def log_message(self, *a): pass

    def _json(self, code, d):
        b = json.dumps(d).encode()
        try:
            self.send_response(code); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(b)))
            self.end_headers(); self.wfile.write(b)
        except OSError:
            pass

    def do_GET(self):
        self._json(200, {"data": [{"id": i} for i in {"nvidia": CATALOGUE, "gemini": ["gemini-flash-latest"], "openrouter": ["x/y:free"]}.get(self.path.split("/")[1], ["mistral-small-latest"])]})

    def do_POST(self):
        corps = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))
        f, m = self.path.split("/")[1], corps["model"]
        RECUS.append((f, self.headers.get("Authorization"))); ESSAYES.append(m)
        if self.headers.get("Authorization") != "Bearer " + CLES[f]:
            return self._json(401, {"status": 401, "title": "Unauthorized", "detail": "Authentication failed"})
        if MODE.get(f) == "neuve":
            MODE[f] = "ok"; return self._json(401, {"error": {"message": "Invalid or revoked API key", "code": "invalid_api_key"}})
        if MODE.get(f) == "carte":
            return self._json(402, {"error": {"message": "Insufficient credits", "code": "insufficient_credits"}})
        if MODE.get(f) in ("human_check_required", "free_allowance_unavailable"):
            return self._json(402, {"error": {"message": "nothing is charged", "code": MODE[f]}})
        if MODE.get(f) == "github":
            return self._json(403, {"error": {"message": "Free models need a one-time GitHub check"}})
        if f == "nvidia":
            if MODE[f] == "403":
                return self._json(403, {"status": 403, "title": "Forbidden", "detail": "Authorization failed"})
            if MODE[f] == "retires":
                return self._json(410, {"status": 410, "title": "Gone", "detail": "end of life"})
            if MODE[f] == "muets":
                time.sleep(3)
            elif "lightning" in m:
                return self._json(404, {"status": 404, "title": "Not Found", "detail": "Function not found for account"})
            elif "qwen" in m:
                time.sleep(3)                                  # listé, mais ne répond pas
        self._json(200, {"choices": [{"index": 0, "message": {"role": "assistant", "content": "ok"}, "finish_reason": "stop"}]})


SRV = ThreadingHTTPServer(("127.0.0.1", 0), Faux); threading.Thread(target=SRV.serve_forever, daemon=True).start()
import happy as j
import happy_fournisseurs as F
import happy_passerelle as P
import happy_connexion_auto as X
import happy_cles_auto as A
A.navigateur_dispo = lambda: False                                          # le vrai navigateur : t_connexion_navigateur
for k in F.FOURNISSEURS:
    F.FOURNISSEURS[k]["url"] = "http://127.0.0.1:%d/%s" % (SRV.server_port, k)
j._local = None; j.client_ia = None; j.notifier = lambda *a, **k: None
P.ESSAI_ENSEMBLE_S = 1; X.PAS_S, X.REESSAI_S, X.COMPTE_S, X.ACTIVATION_S = 0.02, .2, .2, 1.5
PRESSE = {"texte": "", "n": 0, "lu": 0}


def copier(t):
    PRESSE["texte"] = t; PRESSE["n"] += 1


def lire():
    PRESSE["lu"] += 1; return PRESSE["texte"]


X._presse_dispo, X._presse_numero, X._presse_lire, X._presse_vider = lambda: True, lambda: PRESSE["n"], lire, lambda: copier("")
FENETRES = []


class Fenetre:
    """La fenêtre de HAPPY. `reponse` : ce que le pilote obtient de la page."""
    reponse = {"phase": "humain", "etat": {}, "raison": "page"}

    def __init__(self, nom, url):
        self.ouverte, self.montree, self.fermee = True, False, False; FENETRES.append(self)

    def evaluer(self, js):
        if self.reponse is None:
            raise RuntimeError("muette")
        return json.dumps(self.reponse)

    def montrer(self): self.montree = True
    def fermer(self): self.ouverte = False


A.dispo = lambda: True; A.ouvrir = Fenetre


def attendre(cond, secondes=20):
    fin = time.time() + secondes
    while time.time() < fin:
        if cond():
            return True
        time.sleep(0.02)
    return False


etat = lambda f: P.creation_etat(f)
def finir(f):
    P.regler("annuler_creation", f); attendre(lambda: not etat(f)["actif"])


print("=== 1) je clique sur Connecter, je crée la clé moi-même, je la copie : HAPPY la prend")
copier(CLES["gemini"]); PRESSE["lu"] = 0
print("  démarrage :", P.regler("creer_cle", {"fournisseur": "gemini", "fenetre": True})["ok"], "| fenêtre montrée :", attendre(lambda: FENETRES[-1].montree)); time.sleep(.2)
print("  ce qui était copié avant n'est pas lu :", PRESSE["lu"] == 0, not P.connecte("gemini"))
copier("mon mot de passe"); time.sleep(.2); copier(CLES["openrouter"]); time.sleep(.2)
print("  un mot de passe ou la clé d'un autre service ne partent nulle part :", RECUS == [], "| on attend toujours :", etat("gemini")["actif"])
copier(CLES["gemini"][:-1] + "x")
print("  clé fausse : la raison s'affiche, la fenêtre reste :", attendre(lambda: "refusée" in etat("gemini")["message"]), "|", etat("gemini")["message"], "|", FENETRES[-1].ouverte)
copier(CLES["gemini"])
print("  bonne clé :", attendre(lambda: etat("gemini")["ok"]), "|", etat("gemini")["message"], "| rangée :", P.coffre_lire("gemini") == CLES["gemini"], "| fenêtre fermée :", not FENETRES[-1].ouverte, "| presse-papiers vidé :", PRESSE["texte"] == "")
P.deconnecter("gemini"); copier(CLES["gemini"]); P.creer_cle("gemini", True); time.sleep(.1); copier(CLES["gemini"])
print("  recopier la même clé compte aussi :", attendre(lambda: etat("gemini")["ok"]))

print("=== 1b) par défaut, tout se passe dans son navigateur, où Google marche")
pages = []; X._ouvrir_navigateur = pages.append; n = len(FENETRES); P.deconnecter("gemini")
print("  Connecter :", P.regler("creer_cle", "gemini"), "| page des clés ouverte :", pages == [F.FOURNISSEURS["gemini"]["cle_url"]], "| fenêtre de HAPPY :", len(FENETRES) - n)
copier("AIza trop court"); time.sleep(.1); copier(CLES["gemini"])
print("  clé copiée dans le navigateur :", attendre(lambda: etat("gemini")["ok"]), "| rangée :", P.connecte("gemini"), "| presse-papiers vidé :", PRESSE["texte"] == "")
P.creer_cle("mistral"); finir("mistral"); print("  Annuler :", etat("mistral")["message"], etat("mistral")["actif"])
print("  la fenêtre de HAPPY reste proposée :", {f: etat(f)["fenetre"] for f in ("gemini", "openrouter", "clod")})
R = types.SimpleNamespace(cle="", _fournisseur=lambda: ("tavily", R.cle), definir_cle=lambda c: (setattr(R, "cle", c), True)[1], chercher=lambda *a: [])
print("  recherche web, même geste :", X.demarrer(R)["ok"], pages[-1] == X.URL); copier("tvly-" + "t" * 30); print("  prise :", attendre(lambda: X.etat()["ok"]), R.cle == "tvly-" + "t" * 30)

print("=== 2) les autres façons de copier")
P.creer_cle("mistral", True); time.sleep(.1); copier(" " + CLES["mistral"] + "\n")
print("  Mistral, clé sans début reconnaissable :", attendre(lambda: etat("mistral")["ok"]))
P.creer_cle("openrouter"); time.sleep(.1); copier(CLES["openrouter"])
print("  OpenRouter sans passer par « Authorize » :", attendre(lambda: etat("openrouter")["ok"]))
P.creer_cle("clod"); time.sleep(.1); n = len(RECUS); copier(CLES["clod"])
print("  CLōD, clé qui peut ressembler à un mot de passe : proposée :", attendre(lambda: etat("clod")["propose"] == len(CLES["clod"])), "| rien n'est parti :", len(RECUS) == n)
copier("une phrase sans rapport"); print("  autre chose copié : proposition retirée :", attendre(lambda: etat("clod")["propose"] == 0))
P.regler("confirmer_cle", "clod"); copier(CLES["gemini"]); time.sleep(.2); print("  la clé d'un autre service n'est pas proposée :", etat("clod")["propose"] == 0, len(RECUS) == n)
copier(CLES["clod"]); attendre(lambda: etat("clod")["propose"]); print("  jamais montrée ni gardée dans l'état :", CLES["clod"] not in json.dumps(P.etat()))
P.regler("confirmer_cle", "clod"); print("  « C'est ma clé » :", attendre(lambda: etat("clod")["ok"]), P.connecte("clod"))
for f in ("vaaya", "runcrate"):
    P.creer_cle(f); time.sleep(.1); copier(CLES[f]); print("  %s, prise sans rien demander :" % f, attendre(lambda: etat(f)["ok"]), P.connecte(f)); P.deconnecter(f)
P.creer_cle("vaaya"); time.sleep(.1); copier("identifiant-de-compte-2026-0001"); attendre(lambda: etat("vaaya")["propose"]); P.regler("confirmer_cle", "vaaya")
print("  un autre texte confirmé par erreur :", attendre(lambda: "commence" in etat("vaaya")["message"]), "|", etat("vaaya")["message"]); finir("vaaya")
MODE["vaaya"] = "github"; print("  Vaaya sans compte GitHub relié :", P.connecter("vaaya", CLES["vaaya"])); MODE["vaaya"] = "ok"

print("=== 2b) la clé est bonne, le compte n'est pas prêt : HAPPY garde la clé et réessaie")
Fenetre.reponse = {"phase": "cle", "etat": {}, "cle": CLES["runcrate"]}
P.deconnecter("runcrate"); MODE["runcrate"] = "neuve"; P.creer_cle("runcrate", True)
print("  clé trop neuve, refusée une fois :", attendre(lambda: etat("runcrate")["ok"]), etat("runcrate")["message"]); P.deconnecter("runcrate")
MODE["runcrate"] = "carte"; P.creer_cle("runcrate", True); print("  Runcrate avec Google :", attendre(lambda: not etat("runcrate")["actif"]), "|", etat("runcrate")["message"], "|", P.connecte("runcrate"))
Fenetre.reponse = {"phase": "cle", "etat": {}, "cle": CLES["vaaya"]}
P.deconnecter("vaaya"); MODE["vaaya"] = "github"; n = len(FENETRES); P.creer_cle("vaaya", True); print("  Vaaya :", attendre(lambda: "GitHub" in etat("vaaya")["message"]), "|", etat("vaaya")["message"])
time.sleep(.5); print("  la fenêtre reste ouverte et montrée :", FENETRES[-1].ouverte, FENETRES[-1].montree, "| une seule :", len(FENETRES) - n)
MODE["vaaya"] = "ok"; print("  GitHub relié, sans rien recoller :", attendre(lambda: etat("vaaya")["ok"]), P.coffre_lire("vaaya") == CLES["vaaya"])
for m in ("human_check_required", "free_allowance_unavailable"):
    MODE["clod"] = m; r = P.connecter("clod", CLES["clod"]); print("  CLōD :", r)
MODE["clod"] = "ok"; Fenetre.reponse = {"phase": "humain", "etat": {}, "raison": "page"}
VIDE = {"n": 2}
def tenu():
    PRESSE["lu"] += 1; VIDE["n"] -= 1
    return "" if VIDE["n"] >= 0 else PRESSE["texte"]
P.deconnecter("gemini"); P.creer_cle("gemini"); time.sleep(.1); X._presse_lire = tenu; copier(CLES["gemini"])
print("  presse-papiers occupé un instant par le navigateur :", attendre(lambda: etat("gemini")["ok"])); X._presse_lire = lire
P.deconnecter("mistral"); P.creer_cle("mistral", True); time.sleep(.1); FENETRES[-1].fermee = True
print("  fenêtre fermée par l'utilisateur :", attendre(lambda: "Fenêtre fermée" in etat("mistral")["message"])); copier(CLES["mistral"])
print("  la clé copiée ailleurs marche encore :", attendre(lambda: etat("mistral")["ok"]))
X.MUET_S = .3; Fenetre.reponse = None; P.deconnecter("mistral"); P.creer_cle("mistral", True)
print("  page qui ne répond pas à HAPPY : elle est montrée au lieu de rester cachée :", attendre(lambda: FENETRES[-1].montree)); finir("mistral")
lu = PRESSE["lu"]; copier(CLES["mistral"]); time.sleep(.2); print("  une fois fini, HAPPY ne regarde plus :", PRESSE["lu"] == lu)

class Vue:                                                     # un site qui interdit eval() : pywebview.evaluate_js échoue, run_js passe
    class Fermee:
        def __iadd__(self, f): self.f = f; return self
    def __init__(self): self.events, self.appels = types.SimpleNamespace(closed=self.Fermee()), []
    def evaluate_js(self, js): self.appels.append("eval"); raise RuntimeError({"name": "EvalError", "message": "unsafe-eval"})
    def run_js(self, js): self.appels.append("direct"); return '{"phase": "attente", "etat": {"pas": 1}}'
vue = Vue(); sys.modules["webview"] = types.SimpleNamespace(create_window=lambda *a, **k: vue, windows=[1])
f = A.FenetreWebview("x", "https://exemple.fr"); r = [A.pas(f, A.config("https://exemple.fr", "x"), {}) for _ in range(2)]
print("  site qui interdit eval() : le pilote marche quand même :", [x.get("muet", False) for x in r], vue.appels, "| fermeture vue :", (vue.events.closed.f(), f.fermee)[1]); del sys.modules["webview"]

print("=== 3) NVIDIA, avec son catalogue d'aujourd'hui")
debut = time.time(); r = P.connecter("nvidia", "NVIDIA_API_KEY=\"%s\"" % CLES["nvidia"])
print("  clé collée avec ce qui l'entoure :", r, "| modèle :", j.CONFIG["passerelle_modeles"]["nvidia"], "| vite :", time.time() - debut < 2.5)
print("  aucun modèle qui n'est pas fait pour discuter :", not any(x in m for m in ESSAYES for x in ("starcoder", "gliner", "decision", "decider", "detector", "calibration", "translate")))
P.deconnecter("nvidia")
for mode in ("403", "retires", "muets"):
    MODE["nvidia"] = mode; print("  %s :" % mode, P.connecter("nvidia", CLES["nvidia"])["message"], "| gardée :", bool(P.coffre_lire("nvidia")))
MODE["nvidia"] = "ok"; print("  clé fausse :", P.connecter("nvidia", CLES["nvidia"] + "x")["message"])
P.creer_cle("nvidia", True); Fenetre.reponse = {"phase": "humain", "etat": {}}; MODE["nvidia"] = "403"; time.sleep(.1); copier(CLES["nvidia"])
print("  la vraie raison arrive aussi dans la connexion guidée :", attendre(lambda: "erreur 403" in etat("nvidia")["message"])); MODE["nvidia"] = "ok"; copier(CLES["nvidia"])
print("  puis ça passe :", attendre(lambda: etat("nvidia")["ok"]))

print("=== 4) un modèle NVIDIA retiré plus tard : HAPPY en reprend un autre")
j.CONFIG["passerelle_modeles"]["nvidia"] = "openai/gpt-oss-120b"; MODE["nvidia"] = "retires"
try: P.completion_service("nvidia", [{"role": "user", "content": "salut"}])
except Exception as e: print("  retiré :", P.classer(e), "| oublié :", "nvidia" not in j.CONFIG["passerelle_modeles"])
MODE["nvidia"] = "ok"; P._pause.clear(); print("  ensuite :", P.completion_service("nvidia", [{"role": "user", "content": "salut"}]).choices[0].message.content, "|", j.CONFIG["passerelle_modeles"]["nvidia"])
print("  aucune clé dans l'état ni les réglages :", not any(c in json.dumps(P.etat()) + json.dumps(j.CONFIG) for c in CLES.values()))
sys.stdout.flush(); os._exit(0)
