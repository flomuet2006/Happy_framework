import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# Compteur de coûts et tableau de qualité (Réglages › Coûts et qualité).
import sys, json, tempfile, time, types, io
sys.path.insert(0, RACINE)
from types import SimpleNamespace as NS

core = types.ModuleType("happy")
core.DOSSIER_DONNEES = tempfile.mkdtemp()
core.CONFIG = {}
core.MODELE_IA = "openai/gpt-oss-120b"
core.client_ia = object()
sys.modules["happy"] = core
import happy_compteur as C
C.enregistrer(core)

print("=== 1) réponse avec compte de jetons")
rep = NS(choices=[NS(message=NS(content="Bonjour", tool_calls=None))], usage=NS(prompt_tokens=1000, completion_tokens=500))
assert C.reussite("groq", "openai/gpt-oss-120b", time.time() - 0.8, rep, [{"role": "user", "content": "x"}]) is rep
r = C.resume(7)
f = r["aujourdhui"]["fournisseurs"][0]
print("   groq :", f["entree"], "envoyés,", f["sortie"], "reçus, en payant", round(f["cout_usd"], 6), "$")

print("\n=== 2) sans compte : estimation")
rep = NS(choices=[NS(message=NS(content="a" * 400, tool_calls=None))], usage=None)
C.reussite("mistral", "mistral-small-latest", time.time() - 1.2, rep, [{"role": "user", "content": "b" * 800}])
m = [x for x in C.resume(7)["aujourdhui"]["fournisseurs"] if x["fournisseur"] == "mistral"][0]
print("   mistral estimé :", m["estime"] == 1, "| sortie ≈", m["sortie"], "| nom :", m["nom"])

print("\n=== 3) flux Groq : jetons lus à la fin (x_groq.usage)")
paquets = [NS(choices=[NS(delta=NS(content="Bon", tool_calls=None))], usage=None, x_groq=None),
           NS(choices=[NS(delta=NS(content="jour", tool_calls=None))], usage=None, x_groq=NS(usage=NS(prompt_tokens=200, completion_tokens=20)))]
flux = C.reussite("groq", "openai/gpt-oss-120b", time.time(), iter(paquets), [], flux=True)
print("   texte :", "".join(p.choices[0].delta.content for p in flux))
d = C._lire(0)[-1]
print("   ligne :", d["f"], d["je"], d["js"], "premier mot mesuré :", "pm" in d)

print("\n=== 4) échecs et raisons")
class E429(Exception):
    status_code = 429
for _ in range(2):
    C.echec("groq", "openai/gpt-oss-120b", time.time(), E429("Rate limit reached, try again in 3s"))
q = C.resume(7)["qualite"]
g = [x for x in q["fournisseurs"] if x["fournisseur"] == "groq"][0]
print("   groq :", g["appels"], "appels,", g["echecs"], "échecs, taux", g["taux_echec_pct"], "%, raisons", g["raisons"])
print("   global :", q["appels"], "appels, taux d'échec", q["taux_echec_pct"], "%")

print("\n=== 5) en-têtes Groq via le vrai client (transport simulé)")
import httpx, groq
def transport(req):
    corps = {"id": "x", "object": "chat.completion", "created": 1, "model": "openai/gpt-oss-120b",
             "choices": [{"index": 0, "message": {"role": "assistant", "content": "ok"}, "finish_reason": "stop"}],
             "usage": {"prompt_tokens": 10, "completion_tokens": 2, "total_tokens": 12}}
    return httpx.Response(200, json=corps, headers={"x-ratelimit-limit-requests": "1000", "x-ratelimit-remaining-requests": "987",
        "x-ratelimit-limit-tokens": "8000", "x-ratelimit-remaining-tokens": "7400", "x-ratelimit-reset-requests": "2m59.56s",
        "x-ratelimit-reset-tokens": "7.66s"})
client = groq.Groq(api_key="test", http_client=groq.DefaultHttpxClient(transport=httpx.MockTransport(transport),
                                                                        event_hooks={"response": [C.crochet_httpx]}))
client.chat.completions.create(model="openai/gpt-oss-120b", messages=[{"role": "user", "content": "x"}])
qg = C.quota_groq()
print("   requêtes :", qg["requetes_restantes"], "/", qg["requetes_limite"], "| minute :", qg["jetons_minute_restants"], "/", qg["jetons_minute_limite"])
print("   jetons 24 h :", qg["jetons_24h"], "/", qg["jetons_jour_limite"], "| apprise :", qg["jetons_jour_limite_apprise"])
print("   client par défaut fourni :", C.client_http_groq() is not None)

print("\n=== 6) tarif perso prioritaire, modèle inconnu sans coût")
core.CONFIG["tarifs_ia"] = {"openai/gpt-oss-120b": {"entree_usd_million": 1, "sortie_usd_million": 2}}
print("   perso :", C.tarif("openai/gpt-oss-120b"), "| public :", C.tarif("secours:gemini-flash-latest"), "| inconnu :", C.tarif("modele-mystere"))

print("\n=== 7) passerelle : completion_vers est comptée par service")
import requests, happy_fournisseurs as F
def faux_post(url, headers=None, json=None, timeout=None, stream=False):
    r = requests.Response(); r.status_code = 200
    r._content = b'{"choices":[{"message":{"role":"assistant","content":"salut"}}],"usage":{"prompt_tokens":40,"completion_tokens":5}}'
    return r
F.requests.post = faux_post
F.completion_vers("gemini", "cle", "secours:gemini-flash-latest", [{"role": "user", "content": "x"}])
d = C._lire(0)[-1]
print("   ligne :", d["f"], d["m"], d["je"], d["js"], d["ok"])
def faux_post_429(url, **k):
    r = requests.Response(); r.status_code = 429; r._content = b'{"error":{"message":"quota exceeded"}}'
    return r
F.requests.post = faux_post_429
try:
    F.completion_vers("mistral", "cle", "mistral-small-latest", [{"role": "user", "content": "x"}])
except Exception:
    pass
d = C._lire(0)[-1]
print("   échec :", d["f"], d["ok"], d.get("cat"))

print("\n=== 8) 7 jours, du plus récent au plus ancien")
r = C.resume(7)
print("   jours :", len(r["par_jour"]), "| premier = aujourd'hui :", r["par_jour"][0]["aujourdhui"], "| derniers appels :", len(r["derniers"]))
json.dumps(r)
print("FIN")
