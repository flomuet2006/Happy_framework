import os as _os, sys as _sys
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
SUITES = _os.path.dirname(_os.path.abspath(__file__))
DONNEES = _os.path.join(SUITES, "..", "donnees")
import sys, os, time, json, threading
from types import SimpleNamespace as NS
sys.path.insert(0, RACINE); os.environ["HOME"] = os.getcwd()+"/home_reg"
import happy as j
dits = []; j.sortie_callback = lambda m: dits.append(m); j._prononcer = lambda a: None
j.CONFIG["voix_streaming"] = False; j.CONFIG["memoire_auto"] = False

# --- faux services web
class R:
    def __init__(s, code, data): s.status_code, s._d = code, data
    def json(s): return s._d
METEO = {"weather": [
  {"date": "2026-11-10", "mintempC": "6", "maxtempC": "12", "hourly": [{"chanceofrain": "10", "windspeedKmph": "12", "lang_fr": [{"value": "Ensoleillé"}]}]*8},
  {"date": "2026-11-11", "mintempC": "8", "maxtempC": "13", "hourly": [{"chanceofrain": "85", "windspeedKmph": "45", "lang_fr": [{"value": "Pluie modérée"}]}]*8},
  {"date": "2026-11-12", "mintempC": "4", "maxtempC": "9", "hourly": [{"chanceofrain": "20", "windspeedKmph": "10", "weatherDesc": [{"value": "Cloudy"}]}]*8}]}
def faux_get(url, params=None, timeout=0, **k):
    time.sleep(0.5)
    if "wttr" in url: return R(200, METEO)
    if "frankfurter" in url: return R(200, {"amount": 1, "base": params["from"], "date": "2026-11-09", "rates": {params["to"]: 0.9213}})
    raise RuntimeError(url)
j.requests.get = faux_get
print(j.prevision_meteo("Lyon", "demain"))
print(j.prevision_meteo("Lyon", "jeudi"))
print(j.prevision_meteo("Lyon", "dimanche"))
print(j.prevision_meteo("Lyon"))
print(j.convertir_devise(1250, "dollars", "euro"))
print(j.convertir_devise(10, "bitcoin"))

# --- faux client IA : scénario piloté
def tc(i, nom, args): return NS(id=f"c{i}", function=NS(name=nom, arguments=json.dumps(args)))
def rep(content="", calls=None): return NS(choices=[NS(message=NS(content=content, tool_calls=calls))])
class FauxClient:
    def __init__(s, script): s.script, s.appels = list(script), []
    @property
    def chat(s): return NS(completions=NS(create=s.create))
    def create(s, **kw):
        s.appels.append(kw); return s.script.pop(0)(kw)
# Scénario A : 2 outils lecture seule en parallèle, puis réponse
j.client_ia = FauxClient([
  lambda kw: rep("", [tc(1, "prevision_meteo", {"jour": "demain"}), tc(2, "convertir_devise", {"montant": 5, "de": "USD"})]),
  lambda kw: rep("Demain, pluie modérée. 5 dollars valent 4,61 euros."),
])
dits.clear(); t0 = time.time(); r = j.demander_a_lia("météo de demain et 5 dollars en euros ?")
print("A:", r, f"| durée {time.time()-t0:.2f}s (parallèle si ~0.5)", "| paroles d'outils:", dits)
outils_msgs = [m for m in j.client_ia.appels[1]["messages"] if m.get("role") == "tool"]
print("A tool msgs:", [(m["name"], m["content"][:40]) for m in outils_msgs])
print("A outils envoyés contiennent prevision/devise:", {t["function"]["name"] for t in j.client_ia.appels[0]["tools"]} >= {"prevision_meteo", "convertir_devise"})

# Scénario B : le modèle boucle sur le même minuteur -> une seule exécution + synthèse
j.client_ia = FauxClient([
  lambda kw: rep("", [tc(1, "lancer_minuteur", {"minutes": 3, "libelle": "thé"})]),
  lambda kw: rep("", [tc(2, "lancer_minuteur", {"libelle": "thé", "minutes": 3})]),
  lambda kw: rep("Minuteur de 3 minutes lancé pour le thé."),
])
dits.clear(); r = j.demander_a_lia("lance un minuteur de 3 minutes pour le thé")
print("B:", r, "| minuteurs:", len(j.minuteurs_actifs()), "| synthèse sans tools:", "tools" not in j.client_ia.appels[-1])
j.annuler_minuteur(tous=True)

# Scénario C : paramètre inventé -> message d'erreur clair renvoyé au modèle
j.client_ia = FauxClient([
  lambda kw: rep("", [tc(1, "donner_heure", {"fuseau": "UTC"})]),
  lambda kw: rep("Il est l'heure."),
])
r = j.demander_a_lia("quelle heure ?")
print("C:", [m["content"] for m in j.client_ia.appels[1]["messages"] if m.get("role") == "tool"])

# Scénario D : contexte téléphone propagé aux threads parallèles (outil interdit refusé)
j.client_ia = FauxClient([
  lambda kw: rep("", [tc(1, "donner_heure", {}), tc(2, "obtenir_meteo", {})]),
  lambda kw: rep("ok"),
])
vus = []
orig = j.OUTILS_DISPONIBLES["donner_heure"]
j.OUTILS_DISPONIBLES["donner_heure"] = lambda: vus.append(getattr(j._local_lecteur, "distant", None)) or "12:00"
j.repondre_a_distance("heure et météo", historique=[])
j.OUTILS_DISPONIBLES["donner_heure"] = orig
print("D distant vu dans le thread:", vus)
