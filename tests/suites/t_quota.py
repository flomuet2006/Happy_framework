import os as _os, sys as _sys
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
SUITES = _os.path.dirname(_os.path.abspath(__file__))
DONNEES = _os.path.join(SUITES, "..", "donnees")
import sys, os, json, time as _time
from types import SimpleNamespace as NS
os.environ["HOME"] = os.path.abspath("home_quota_%d" % int(_time.time())); os.makedirs(os.environ["HOME"], exist_ok=True)
sys.path.insert(0, RACINE)
import happy as j, happy_missions as mi
j._missions._recherche_gratuite_disponible = lambda: True   # depuis la 8.x : les prix exigent Tavily (simulé ici)
j._prononcer = lambda a: None
# ---- horloge virtuelle (les pauses ne prennent pas de vrai temps)
class Horloge:
    t = 1_000_000.0
    def time(self): return self.t
    def strftime(self, *a): return _time.strftime(*a)
    def sleep(self, d): self.t += d
H = Horloge(); mi.time = H
class Evt:
    def __init__(s): s.v = False
    def is_set(s): return s.v
    def set(s): s.v = True
    def wait(s, d=None): H.t += d or 0; return s.v
# ---- faux Groq, palier gratuit : 6 000 jetons/minute, requête + max_tokens comptés
LIMITE = 6000; fenetre = []; stats = {"413": 0, "429": 0, "ok": 0, "max_req": 0}
class TropGros(Exception):
    status_code = 413
class Quota(Exception):
    status_code = 429
def jetons(kw):   # plus pessimiste que l'estimation de HAPPY (2,8 car./jeton au lieu de 3)
    return int(len(json.dumps(kw["messages"], ensure_ascii=False) + json.dumps(kw.get("tools") or [], ensure_ascii=False)) / 2.8) + kw.get("max_tokens", 0)
def tc(i, nom, args): return NS(id=f"c{i}", function=NS(name=nom, arguments=json.dumps(args)))
def rep(content="", calls=None, fin="stop"): return NS(choices=[NS(message=NS(content=content, tool_calls=calls), finish_reason=fin)], usage=NS(total_tokens=0))
etapes = iter([
  lambda: rep("", [tc(1, "rechercher_web", {"requete": "meilleurs PC portables 2026 moins de 1200 euros"})]),
  lambda: rep("", [tc(2, "lire_page", {"url": f"https://site{k}.example/test"}) for k in range(3)]),
  lambda: rep("", [tc(3, "rechercher_web", {"requete": "autonomie PC portable test 2026"})]),
  lambda: rep("", [tc(4, "lire_page", {"url": "https://site8.example/x"}), tc(5, "lire_page", {"url": "https://site9.example/y"})]),
  lambda: rep("RÉSUMÉ : Le modèle X est le meilleur choix. Il tient 14 heures. " + "Détail du comparatif. " * 300, fin="length"),
])
dernier = {"kw": None}
def creer(**kw):
    n = jetons(kw); now = H.t; stats["max_req"] = max(stats["max_req"], n)
    fenetre[:] = [f for f in fenetre if now - f[0] < 60]
    if n > LIMITE:
        stats["413"] += 1; raise TropGros(f"Request too large for model on tokens per minute (TPM): Limit {LIMITE}, Requested {n}")
    if sum(f[1] for f in fenetre) + n > LIMITE:
        stats["429"] += 1; raise Quota("Rate limit reached for model on tokens per minute (TPM): Limit 6000. Please try again in 12.5s")
    fenetre.append((now, n)); stats["ok"] += 1; dernier["kw"] = kw
    if not kw.get("tools"):   # appel de rédaction du rapport final
        r = rep("RÉSUMÉ : Le Lenovo Yoga Slim 7 est le meilleur compromis. L'Asus TUF vise le jeu.\n\n# Comparatif\n| Modèle | Prix |\n|---|---|\n| Yoga | 1099 € |\n\n## Sources\n- https://site0.example/test")
    else:
        r = next(etapes)()
    r.usage.total_tokens = n; return r
class Faux:
    chat = NS(completions=NS(create=creer))
    models = None
j.client_ia = Faux()
j.OUTILS_DISPONIBLES["rechercher_web"] = lambda requete, nombre=5: ("Résultats : " + " ".join(f"{k}. Titre {k} https://site{k}.example/test extrait " + "x" * 300 for k in range(5)))[:2000]
j.OUTILS_DISPONIBLES["lire_page"] = lambda url: f"Contenu de {url} : " + "Le portable coûte 999 euros et tient 12 heures. " * 130
# ---- mission
import threading
class FilDirect:            # exécute la mission dans le fil du test (horloge virtuelle)
    def __init__(s, target=None, args=(), **k): s.f, s.a = target, args
    def start(s): s.f(*s.a)
mi.threading = NS(Event=Evt, Thread=FilDirect, RLock=threading.RLock, Lock=threading.Lock)
debut = H.t
print(mi.lancer_mission("Compare les meilleurs PC portables à moins de 1 200 €").split(":")[0])
d = mi.detail(1)
print(f"état : {d['etat']} {d.get('erreur','')}")
print(f"requêtes réussies : {stats['ok']} | refus « trop gros » : {stats['413']} | refus « quota » : {stats['429']}")
print(f"plus grosse requête sous la limite de {LIMITE} jetons ? {stats['max_req'] <= LIMITE}")
print(f"durée simulée : {(H.t - debut) / 60:.1f} min | étapes : {d['journal']}")
print("outils envoyés :", sorted(t["function"]["name"] for t in mi._outils_autorises(False, "Compare les meilleurs PC portables à moins de 1 200 €")))
print("résumé :", d["resume"])
