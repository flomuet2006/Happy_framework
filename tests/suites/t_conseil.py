import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# 6.0 : conseil de modèles (rédaction -> critique par un AUTRE modèle -> révision). Faux modèles : aucun appel réseau.
import sys, os, time, json
from types import SimpleNamespace as NS
os.environ["HOME"] = os.path.abspath("home_conseil_%d" % int(time.time())); os.makedirs(os.environ["HOME"], exist_ok=True)
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE", "JARVIS_SANS_BILAN"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE)
import happy as j
C = j._conseil
j._local = None
APPELS = []
CRITIQUE = {"v": {"verdict": "a_corriger", "points": ["Le modèle OSI a 7 couches, pas 5."]}}


def creer(model, messages, **k):
    sys_ = messages[0]["content"]
    role = "critique" if "relecteur exigeant" in sys_ else "revision" if "Tu révises" in sys_ else "redaction"
    APPELS.append((role, model))
    texte = {"redaction": "Le modèle OSI compte 5 couches.", "revision": "Le modèle OSI compte 7 couches : physique, liaison, réseau, transport, session, présentation, application.",
             "critique": json.dumps(CRITIQUE["v"])}[role]
    return NS(choices=[NS(message=NS(content=texte, tool_calls=None))], usage=None)


j.client_ia = NS(chat=NS(completions=NS(create=creer)), models=NS(list=lambda: NS(data=[NS(id=m, created=i) for i, m in enumerate(
    ["llama-3.3-70b-versatile", "moonshotai/kimi-k2-instruct", j.MODELE_IA])])))
j._REMPLACEMENT["dernier_controle"] = time.time()

print("=== 1) quand délibérer")
j.CONFIG["conseil_auto"] = False
for q in ("Réfléchis bien : combien de couches a le modèle OSI ?", "Mode expert, explique les VLAN",
          "Explique-moi en détail pourquoi la normalisation évite les anomalies de mise à jour en SQL",
          "Quelle heure est-il ?"):
    print(f"   auto désactivé | « {q[:50]} » ->", C.doit_deliberer(q) or "non")
j.CONFIG["conseil_auto"] = True
for q in ("Explique-moi en détail pourquoi la normalisation évite les anomalies de mise à jour en SQL",
          "Cherche sur le web et explique pourquoi le prix de la RAM monte", "Ouvre Spotify"):
    print(f"   auto activé    | « {q[:50]} » ->", C.doit_deliberer(q) or "non")
j.CONFIG["conseil_auto"] = False

print("\n=== 2) une erreur rattrapée par un AUTRE modèle")
r = C.intercepter("Réfléchis bien : combien de couches a le modèle OSI ?")
print("  ", r)
print("   appels :", APPELS)
print("   relecteur différent du rédacteur :", APPELS[1][1] != APPELS[0][1])

print("\n=== 3) réponse juste : pas de révision inutile")
APPELS.clear(); CRITIQUE["v"] = {"verdict": "ok", "points": []}
r = C.intercepter("Mode expert : combien de couches a le modèle OSI ?")
print("  ", r.splitlines()[-1], "| appels :", [a[0] for a in APPELS])

print("\n=== 4) le cerveau de secours relit en priorité ; relecture impossible = dit honnêtement")
j.CONFIG.update(secours_fournisseur="mistral", secours_cle="x", secours_modele="mistral-small-latest", secours_actif=True)
print("   relecteur :", C.critique_modele())
j.CONFIG.update(secours_fournisseur="")
CRITIQUE["v"] = "pas du json"
APPELS.clear()
print("  ", C.intercepter("Vérifie bien : combien de couches ?").splitlines()[-1])

print("\n=== 5) passe par le tour normal de HAPPY (question, puis historique)")
CRITIQUE["v"] = {"verdict": "ok", "points": []}
rep = j.demander_a_lia("Réfléchis bien : combien de couches a le modèle OSI ?")
print("  ", rep.splitlines()[0][:60], "| dans l'historique :", j.historique_conversation[-1]["content"] == rep)
