import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# Modèle retiré par Groq (5.12.2) : remplacement automatique, testé, adopté, signalé ; contrôle préventif ;
# secours choisis dans la vraie liste de Groq. Faux Groq : aucun appel réseau.
import sys, os, time
from types import SimpleNamespace as NS
os.environ["HOME"] = os.path.abspath("home_groq_%d" % int(time.time())); os.makedirs(os.environ["HOME"], exist_ok=True)
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE)
import happy as j
j._local = None


class ErreurGroq(Exception):
    def __init__(self, message, status_code=400):
        super().__init__(message); self.status_code = status_code


LISTE = ["qwen/qwen3.6-27b", "qwen/qwen3.8-27b", "openai/gpt-oss-120b", "openai/gpt-oss-20b", "whisper-large-v3",
         "meta-llama/llama-prompt-guard-2-86m", "groq/compound", "llama-3.3-70b-versatile"]
RETIRES = {"qwen/qwen3.6-27b"}
SANS_OUTILS = {"qwen/qwen3.8-27b"}                         # existe, mais échoue au test avec outils
APPELS = []


def creer(model, messages, **k):
    APPELS.append((model, "outils" if k.get("tools") else "chat"))
    if model in RETIRES:
        raise ErreurGroq(f"The model `{model}` has been decommissioned and is no longer supported.", 400)
    if model in SANS_OUTILS and k.get("tools"):
        raise ErreurGroq("tool calling is not supported for this model", 400)
    return NS(choices=[NS(message=NS(content="ok", tool_calls=None))], usage=None)


j.client_ia = NS(chat=NS(completions=NS(create=creer)),
                 models=NS(list=lambda: NS(data=[NS(id=m, created=i, active=True) for i, m in enumerate(reversed(LISTE))])))
NOTIFS, POUSSES = [], []
j.notifier = lambda t, *a, **k: NOTIFS.append(t)
j.pousser_alerte = lambda t: POUSSES.append(t)
j._REMPLACEMENT["dernier_controle"] = time.time()          # pas de contrôle préventif pour la partie 2

print("=== 1) classement des remplaçants de qwen/qwen3.6-27b")
print("  ", j.classer_remplacants("qwen/qwen3.6-27b", j.lister_modeles_groq()))
print("   retrait définitif reconnu :", j.retrait_definitif(ErreurGroq("The model `x` has been decommissioned")),
      "| quota, pas un retrait :", j.retrait_definitif(ErreurGroq("rate limit reached", 429)))

print("\n=== 2) Groq retire le modèle choisi pendant une question")
j.definir_modele_ia("qwen/qwen3.6-27b")
APPELS.clear()
reponse, utilise = j.creer_completion("qwen/qwen3.6-27b", [{"role": "user", "content": "salut"}])
print("  la question a quand même sa réponse, via :", utilise)
for _ in range(600):
    if j.MODELE_IA != "qwen/qwen3.6-27b":
        break
    time.sleep(0.05)
time.sleep(0.2)
print("  nouveau modèle principal :", j.MODELE_IA, "| enregistré :", j.CONFIG.get("modele_ia"))
print("  qwen3.8 essayé puis écarté (pas d'outils) :", ("qwen/qwen3.8-27b", "outils") in APPELS)
print("  prévenu sur le PC :", any("Je suis passé tout seul sur openai/gpt-oss-120b" in n for n in NOTIFS), "| sur le téléphone :", len(POUSSES) == 1)
APPELS.clear()
j.creer_completion(j.MODELE_IA, [{"role": "user", "content": "et maintenant ?"}])
print("  question suivante : plus aucun essai du modèle retiré :", all(m != "qwen/qwen3.6-27b" for m, _ in APPELS))

print("\n=== 3) contrôle préventif (au démarrage, puis toutes les 12 h)")
NOTIFS.clear(); POUSSES.clear(); j._REMPLACEMENT["faits"].clear()
LISTE.remove("openai/gpt-oss-120b")                       # Groq le retire pendant que le PC était éteint
RETIRES.add("openai/gpt-oss-120b")
j.controler_modele(force=True)
for _ in range(600):
    if j.MODELE_IA != "openai/gpt-oss-120b":
        break
    time.sleep(0.05)
time.sleep(0.2)
print("  remplacé avant toute question :", j.MODELE_IA, "| prévenu :", len(NOTIFS) == 1)
NOTIFS.clear()
avant = j.MODELE_IA
j.controler_modele(force=True); time.sleep(0.4)
print("  modèle toujours disponible : rien ne change :", j.MODELE_IA == avant, "| aucune notification :", NOTIFS == [])

print("\n=== 4) secours choisis dans la vraie liste de Groq")
j.lister_modeles_groq()
print("  ", j.secours_dynamiques())
print("   candidats d'un appel :", j._candidats_modeles(j.MODELE_IA, True))

print("\n=== 5) aucun remplaçant ne passe le test")
NOTIFS.clear(); j._REMPLACEMENT["faits"].clear()
SANS_OUTILS.update(LISTE)
print("  résultat :", repr(j.remplacer_modele_retire(j.MODELE_IA, "test")), "| message :", NOTIFS[-1][:80] if NOTIFS else "")

print("\n=== 6) reconnaissance des versions (même famille, même taille)")
for courant, dispo in [("qwen/qwen3-32b", ["qwen/qwen3.5-32b", "qwen/qwen3.5-235b"]),
                       ("moonshotai/kimi-k2-instruct", ["moonshotai/kimi-k2-instruct-0905"]),
                       ("moonshotai/kimi-k2-instruct-0905", ["moonshotai/kimi-k2-instruct"]),
                       ("llama-3.3-70b-versatile", ["llama-3.1-8b-instant", "llama-3.4-70b-versatile"]),
                       ("openai/gpt-oss-120b", ["openai/gpt-oss-20b"])]:
    print("  ", courant, "->", j.modele_plus_recent(courant, dispo))

print("\n=== 7) nouvelle version publiée : passage automatique")
SANS_OUTILS.clear(); RETIRES.clear(); NOTIFS.clear(); POUSSES.clear()
LISTE[:] = ["qwen/qwen3.8-27b", "openai/gpt-oss-20b"]
j.CONFIG["modele_maj_auto"] = True; j.CONFIG["modele_epingle"] = ""
j.definir_modele_ia("qwen/qwen3.8-27b")
LISTE.insert(0, "qwen/qwen3.9-27b")                       # Groq publie la 3.9 ; la 3.8 existe toujours
APPELS.clear()
j.controler_modele(force=True)
for _ in range(600):
    if j.MODELE_IA != "qwen/qwen3.8-27b":
        break
    time.sleep(0.05)
time.sleep(0.2)
print("  modèle :", j.MODELE_IA, "| testé avec outils avant :", ("qwen/qwen3.9-27b", "outils") in APPELS,
      "| précédent mémorisé :", j.CONFIG.get("modele_precedent"))
print("  prévenu PC :", any("de qwen/qwen3.8-27b à qwen/qwen3.9-27b" in n for n in NOTIFS), "| téléphone :", len(POUSSES) == 1)

print("\n=== 8) la nouvelle version échoue au test : on garde l'actuelle")
NOTIFS.clear(); LISTE.insert(0, "qwen/qwen4.0-27b"); SANS_OUTILS.add("qwen/qwen4.0-27b")
print("  résultat :", repr(j.monter_de_version()), "| modèle :", j.MODELE_IA, "| notifications :", NOTIFS)

print("\n=== 9) désactivé, ou version ancienne choisie à la main")
SANS_OUTILS.clear(); j._REMPLACEMENT["refuses"].clear()
j.regler_maj_auto(False); time.sleep(0.3)
print("  désactivé :", repr(j.monter_de_version()), "| modèle :", j.MODELE_IA)
avant = j.MODELE_IA; j.regler_maj_auto(True)
for _ in range(600):
    if j.MODELE_IA != avant:
        break
    time.sleep(0.05)
print("  réactivé : passe sur", j.MODELE_IA)
j.lister_modeles_groq()
j.choisir_modele_manuel("qwen/qwen3.8-27b")
print("  choix manuel de la 3.8 :", repr(j.monter_de_version()), "| modèle :", j.MODELE_IA, "| épinglé :", j.CONFIG.get("modele_epingle"))
j.choisir_modele_manuel("qwen/qwen4.0-27b")
print("  choix manuel de la plus récente : épinglé =", repr(j.CONFIG.get("modele_epingle")))
