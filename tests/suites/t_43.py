import os as _os, sys as _sys
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
SUITES = _os.path.dirname(_os.path.abspath(__file__))
DONNEES = _os.path.join(SUITES, "..", "donnees")
import sys, os, json, time
from types import SimpleNamespace as NS
os.environ["HOME"] = os.path.abspath("home_43_%d" % int(time.time())); os.makedirs(os.environ["HOME"], exist_ok=True)
sys.path.insert(0, RACINE)
import happy as j
j._prononcer = lambda a: None; j.CONFIG.update(voix_streaming=False, memoire_auto=False,
                                               modele_secours="llama-3.3-70b-versatile", groq_jetons_minute=6000)
class E429(Exception):
    status_code = 429
    def __str__(self): return "Rate limit reached for model `qwen/qwen3.8-27b` service tier `on_demand` on input tokens per minute (ITPM): Limit 7000, Used 5865, Requested 5520. Please try again in 1.5s."
class E404(Exception):
    status_code = 404
    def __str__(self): return "The model `llama-3.3-70b-versatile` does not exist or you do not have access to it."
vus = []
def creer(**kw):
    vus.append(kw["model"])
    if kw["model"] == j.MODELE_IA and len(vus) == 1: raise E429()
    if kw["model"] == "llama-3.3-70b-versatile": raise E404()
    return NS(choices=[NS(message=NS(content="OK.", tool_calls=None), finish_reason="stop")], usage=NS(total_tokens=0))
j.client_ia = NS(chat=NS(completions=NS(create=creer)))
notifs = []; j.toast_callback = lambda m, t: notifs.append(m)
r = j.demander_a_lia("Quelle est la différence entre un atome et une molécule ?")
print("réponse:", r, "| modèles essayés:", vus)
print("limite apprise:", j.CONFIG["groq_jetons_minute"], "| secours retiré:", repr(j.CONFIG["modele_secours"]), "| notif:", [n[:60] for n in notifs if "secours" in n])
# garde-fou : historique énorme -> la demande tient sous la moitié de la limite
j.historique_conversation[:] = sum(([{"role": "user", "content": "Question %d " % i * 30}, {"role": "assistant", "content": "Réponse longue. " * 80}] for i in range(6)), [])
taille = []
def mesure(**kw):
    taille.append(int((len(json.dumps(kw["messages"], ensure_ascii=False)) + len(json.dumps(kw.get("tools") or [], ensure_ascii=False))) / 3.2)); 
    return NS(choices=[NS(message=NS(content="OK.", tool_calls=None), finish_reason="stop")], usage=NS(total_tokens=0))
j.client_ia = NS(chat=NS(completions=NS(create=mesure)))
j.demander_a_lia("Explique-moi la photosynthèse simplement")
# (la taille exacte varie d'un jeton selon l'heure incluse dans le prompt : on vérifie la cible, pas le nombre)
print(f"demande avec gros historique : sous la cible de {int(j._limite_groq() * 0.5)} jetons ? {taille[0] <= int(j._limite_groq() * 0.5)}")
# fichiers : faux PDF silencieux
import happy_fichiers as jf, io, contextlib
open(os.environ["HOME"] + "/faux.pdf", "w").write("Les textes ne sont pas un PDF")
err = io.StringIO()
with contextlib.redirect_stderr(err): t = jf.extraire_texte(os.environ["HOME"] + "/faux.pdf")
print("faux PDF -> texte:", repr(t), "| messages sur stderr:", repr(err.getvalue()[:80]))
