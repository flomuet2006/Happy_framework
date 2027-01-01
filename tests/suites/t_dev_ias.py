import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# HAPPY-DEV, le choix des IA : la forte écrit, une autre relit, celle qui traîne ou rend du vide passe derrière. Les services sont joués d'avance.
import os, shutil, sys, tempfile, threading, time
from types import SimpleNamespace as N
MAISON = os.environ["HOME"] = os.environ["USERPROFILE"] = tempfile.mkdtemp(prefix="home_dev_ias_")
if os.name == "nt": os.makedirs(os.path.join(os.environ["USERPROFILE"], "AppData", "Local"), exist_ok=True)      # Edge refuse de s'ouvrir sans ce dossier
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE)
import happy as j
import happy_dev as D
_OUVERT, D._ouvert_ici = D._ouvert_ici, lambda: True
import happy_dev_ias as I

print("=== 1) les mesures")
M = os.path.join(MAISON, "ias.json")
print("inconnue :", I.attente(M, "x"), "| paliers :", [I.palier(s) for s in (5, 30, 31, 60, 61)])
I.noter(M, "vite", 6, True); I.noter(M, "vide", 80, False); I.noter(M, "vide", 80, True)
print("rapide :", I.attente(M, "vite"), "| une réponse vide sur deux :", I.attente(M, "vide") > 80)
I._lu_dans = ""; print("relu après une fermeture :", I.attente(M, "vite"))
I._mesures["vite"]["date"] -= I.OUBLI_S + 5; print("oublié après quelques heures :", I.attente(M, "vite"))
with open(M, "w") as f: f.write('{"a": 3, "b": {"s": "x"}, "c": [')
I._lu_dans = ""; print("fichier abîmé :", I.attente(M, "a"))

print("\n=== 2) l'ordre")
P = [{"id": x} for x in ("gemini", "openrouter", "nvidia", "cohere")]
def ordre(role, eviter=(), voulu="", lentes=(), double=()):
    return [x["id"] for x in I.ordonner(P, role, set(eviter), voulu, D._forte, lambda f: 200 if f in lentes else 10, lambda f: f in double)]
print("coder :", ordre("code")); print("coder, OpenRouter traîne :", ordre("code", lentes=("openrouter",)))
print("coder, NVIDIA a déjà essayé :", ordre("code", ("nvidia",)))
print("relire, OpenRouter a codé :", ordre("lecture", ("openrouter",))); print("relire, NVIDIA a codé, avec un 2e modèle :", ordre("lecture", ("nvidia",), lentes=("openrouter",), double=("nvidia",)))
print("examen de Cohere :", ordre("code", voulu="cohere"), ordre("lecture", voulu="cohere"))

print("\n=== 3) un appel coupé")
t = time.monotonic()
try: I.avec_limite(lambda: time.sleep(5), 0.2)
except I.TropLent as e: print(type(e).__name__, "|", time.monotonic() - t < 2)
try: I.avec_limite(lambda: 1 / 0, 2)
except ZeroDivisionError: print("l'erreur d'origine remonte")
print(I.avec_limite(lambda: "ok", 2))

print("\n=== 4) les modèles d'un service")
FAIT, APPELS, REPOS = {}, [], []
class Refuse(Exception): pass
class Pg:
    def modeles_de(self, f): return {"modeles": {"openrouter": ["nvidia/nemotron-3.5-super", "deepseek/deepseek-v4", "poolside/flint-1.1"], "nvidia": ["nemotron-3-ultra", "deepseek-v4"]}[f]}
    def completion_service(self, f, m, modele="", **k):
        APPELS.append((f, modele)); r = FAIT.get(modele, "bonjour")
        if isinstance(r, Exception): raise r
        if isinstance(r, float): time.sleep(r); r = "tard"
        return N(choices=[N(message=N(content=r))])
    def classer(self, e): return "quota" if "limit" in str(e) else "serveur"
    def mettre_au_repos(self, f, e): REPOS.append(f)
j._passerelle = Pg(); I.LIMITE_S = 0.4
def essai(f):
    APPELS.clear()
    try: r = D._appeler(f, [{"role": "user", "content": "salut"}])
    except Exception as e: r = "échec : " + str(e)
    return r, [m.split("/")[-1] for _, m in APPELS]
print(essai("openrouter")); FAIT["nvidia/nemotron-3.5-super"] = "<think>je réfléchis</think>"
print("vide :", essai("openrouter")); print("mesuré :", {k: v["bon"] for k, v in I._mesures.items()})
FAIT["nvidia/nemotron-3.5-super"] = 1.5; D._modeles_ecartes.clear(); I._mesures.clear()
print("trop lent :", essai("openrouter"))
I.noter(D._ias_chemin(), "openrouter nvidia/nemotron-3.5-super", 200, True); print("il passe après :", essai("openrouter"))
FAIT.update({k: Refuse("Rate limit exceeded: free-models-per-day") for k in ("nvidia/nemotron-3.5-super", "deepseek/deepseek-v4", "poolside/flint-1.1")})
print("limite du jour, une seule tentative :", essai("openrouter"), REPOS)
FAIT.clear(); D._modeles_ecartes.clear(); I._mesures.clear()

print("\n=== 5) celui qui code ne se relit pas")
D.ias = lambda: [{"id": "openrouter", "nom": "OpenRouter"}, {"id": "nvidia", "nom": "NVIDIA"}, {"id": "cohere", "nom": "Cohere"}]
c = {"id": "0" * 10, "ia": "auto", "messages": [], "points": [], "codeur": "nvidia", "codeur_modele": "nemotron-3-ultra"}; QUI = []; vrai = Pg.completion_service
Pg.completion_service = lambda self, *a, **k: (QUI.append((c["qui"]["nom"], c["qui"]["role"])), vrai(self, *a, **k))[1]
lire = lambda b: [{"role": "user", "content": "relis"}]
for m in ("nvidia/nemotron-3.5-super", "deepseek/deepseek-v4", "poolside/flint-1.1"): I.noter(D._ias_chemin(), "openrouter " + m, 200, True)
D._interroger(c, [], threading.Event(), lire, {"nvidia"}); print("OpenRouter traîne :", c["derniere_ia"], c["derniere_modele"], "| montré :", QUI, "| puis effacé :", "qui" not in c)
D._interroger(c, [], threading.Event(), lire, ()); print("sans rien éviter :", c["derniere_ia"], c["derniere_modele"])
c["codeur"], c["codeur_modele"] = "openrouter", "nvidia/nemotron-3.5-super"; D._interroger(c, [], threading.Event(), lire, {"openrouter"}); print("OpenRouter a codé :", c["derniere_ia"], c["derniere_modele"])

print("\n=== 6) l'équipe montrée sous la barre")
import re, happy_fournisseurs as F_, happy_passerelle as G_
print("compte à activer, pas une limite :", [G_._raison_quota(RuntimeError(m)) for m in ("You need a subscription to access this API.", "Insufficient balance or no resource package. Please recharge.",
      "You exceeded your current quota, please check your plan and billing details.", "Rate limit exceeded: free-models-per-day. Add 10 credits")])
print("Z.ai, seulement les gratuits :", [m for m in ("glm-4.7-flash", "glm-4.7-flashx", "glm-5.3-flash", "glm-4.5-flash") if re.search(F_.FOURNISSEURS["zai"]["seulement"], m)])
vrais_ = D._forfaits; D._forfaits = lambda: {"pauses": ["Mistral"], "comptes": ["Mistral"], "envoyees": []}
print("affiché dans le chantier :", [(x["nom"], x["etat"], x.get("compte")) for x in D._equipe({"id": "z", "ia": "auto", "appels": {"Mistral · m": {"code": 0, "lecture": 0, "refus": 1}}}) if x["nom"] == "Mistral"])
D._forfaits = vrais_
D._forfaits = lambda: {"pauses": ["Gemini", "Mistral"], "envoyees": []}
c.update(appels={"OpenRouter · nvidia/super": {"code": 2, "lecture": 1, "refus": 1}, "OpenRouter · autre": {"code": 0, "lecture": 0, "refus": 1}, "Gemini · flash": {"code": 1, "lecture": 0, "refus": 1}},
         qui={"nom": "NVIDIA · ultra", "role": "code", "depuis": 5})
for x in D._equipe(c): print(" ", x)
print("rien en cours :", [x["etat"] for x in D._equipe({**c, "qui": None})], "| une seule IA choisie :", [x["nom"] for x in D._equipe({**c, "ia": "cohere", "appels": {}, "qui": None})])

print("\n=== 7) une relecture pendant que les tests tournent")
import happy_dev_points as P
j._passerelle = None; D._forfaits = lambda: {"pauses": [], "envoyees": []}; OUVRE, VU = threading.Event(), []
def appeler(f, m):
    if m[0]["content"] == P.RELECTURE: VU.append((f, "en cours" in m[1]["content"])); OUVRE.wait(5); return "1: OUI | valeur_finale = 2"
    raise RuntimeError("en panne")
D._appeler = appeler; D._octets = lambda c, r: b"valeur_finale = 2\n"; D._original = lambda c, r: b"valeur_finale = 1\n"; D._sauver = D._etape = lambda *a, **k: None; D._textes_du_code = lambda c: []
c = {"id": "1" * 10, "ia": "auto", "projet": {"id": "x", "nom": "X", "chemin": MAISON, "happy": True}, "messages": [{"de": "toi", "texte": "mets deux"}], "points": [{"texte": "mettre deux", "etat": "a_faire"}], "changements": {"a.py": {}}, "codeur": "nvidia", "codeur_modele": "", "tests": {"resume": "2 test(s) réussi(s)."}}
moi = D._travaux[c["id"]] = {"stop": threading.Event()}
D._relire_d_avance(c, moi, "fait")
fin = time.time() + 5
while not VU and time.time() < fin: time.sleep(0.01)
print("montrée sous la barre :", [(x["nom"], x["etat"]) for x in D._equipe(c) if x["etat"] != "prete"], "| le chantier n'a pas bougé :", "derniere_ia" not in c)
OUVRE.set(); print("reste à faire :", repr(D._relire(c, moi, "fait")), c["points"], c["derniere_ia"], "| appels :", VU)
c["points"][0]["etat"] = "a_faire"; moi.pop("relu"); moi["oublis_cherches"] = False; VU.clear(); D._relire_d_avance(c, moi, "fait"); moi["avance"]["fil"].join(5); D._octets = lambda c, r: b"valeur_finale = 2\ny = 3\n"; D._relire(c, moi, "fait"); print("le code a changé entre-temps : relu de nouveau", len(VU) == 2)
D._appeler = lambda f, m: 1 / 0; D._relire_d_avance(c, moi, "fait"); moi["avance"]["fil"].join(5); print("aucune IA : pas d'attente, pas d'erreur", "reponse" not in moi["avance"])

print("\n=== 8) une traduction manque : l'action toute prête")
rates = [{"suite": "t_langue", "ecarts": ["+  TEXTE SANS TRADUCTION web/a.js, ligne 3 (de, en, es, ja) : Tricolore", "+  TEXTE SANS TRADUCTION autre.py, ligne 9 (de, en, es, ja) : Déjà là"]}]
print(D._aide_textes({"changements": {"web/a.js": {}}}, rates).strip()); print("rien à moi :", repr(D._aide_textes({"changements": {}}, rates)))
shutil.rmtree(MAISON, ignore_errors=True)
sys.stdout.flush(); os._exit(0)
