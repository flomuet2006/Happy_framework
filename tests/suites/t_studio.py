import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# 6.7 : le studio (scénariste -> critique d'un AUTRE modèle -> révision -> contrôles dans le code). Faux modèles, aucun réseau.
import sys, os, time, json
from types import SimpleNamespace as NS
os.environ["HOME"] = os.path.abspath("home_studio_%d" % int(time.time())); os.makedirs(os.environ["HOME"], exist_ok=True)
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE", "JARVIS_SANS_BILAN"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE)
import happy as j
import happy_explication as E
import happy_studio as ST
ST.enregistrer(j)

MAUVAIS = [
    {"etape": "", "titre": "HAPPY", "cles": [], "couleur": "bleu", "visuel": "titre", "params": {"texte": "HAPPY"},
     "voix": "Bonjour. Aujourd'hui nous allons voir ensemble pendant un long moment toutes les fonctions très nombreuses et variées de cet assistant qui est vraiment génial."},
    {"titre": "Le Docteur PC répare 250 choses", "visuel": "jauge", "params": {"valeur": 80}, "voix": "Il répare 250 problèmes en 3 secondes chrono."},
    {"titre": "Encore une jauge", "visuel": "jauge", "params": {"valeur": 50}, "voix": "Et une autre jauge ici."},
]
BON = [
    {"etape": "", "titre": "Ton PC a un majordome", "cles": ["majordome"], "couleur": "cyan", "visuel": "accroche",
     "params": {"texte": "Ton PC a un majordome"}, "voix": "Et si ton PC avait son propre majordome ?"},
    {"etape": "Étape 1", "titre": "Il soigne ton PC", "cles": ["soigne"], "couleur": "vert", "visuel": "jauge",
     "params": {"valeur": 86, "label": "SANTÉ"}, "voix": "Le Docteur PC trouve ce qui ralentit ton ordinateur, et le répare."},
    {"etape": "Étape 2", "titre": "Un plan que tu valides", "cles": ["plan"], "couleur": "ambre", "visuel": "plan",
     "params": {"titre": "Fiche", "etapes": ["Chercher", "Rédiger", "Envoyer"]}, "voix": "Il te propose un plan. Tu valides, il exécute."},
    {"etape": "Étape 3", "titre": "Ton téléphone valide tout", "cles": ["téléphone"], "couleur": "bleu", "visuel": "chat",
     "params": {"messages": [["happy", "Je l'envoie ?"], ["toi", "Oui"]]}, "voix": "Même loin du PC, tu réponds d'un geste."},
    {"etape": "En résumé", "titre": "HAPPY en quatre réflexes", "cles": ["réflexes"], "couleur": "vert", "visuel": "liste",
     "params": {"items": ["Il écoute", "Il propose", "Tu valides"]}, "voix": "Il écoute, il propose, tu valides. Essaie-le."},
]
APPELS = []
NOTES = {"v": {"accroche": 5, "clarte": 6, "rythme": 4, "variete": 3, "exactitude": 5}}


def creer(model, messages, **k):
    txt = messages[-1]["content"]
    role = "critique" if "critique exigeant" in txt else "revision" if txt.startswith("Corrige ce scénario") else "scenariste"
    APPELS.append((role, model))
    if role == "critique":
        rep = json.dumps({"notes": NOTES["v"], "corrections": ["scène 1 : une vraie accroche", "scène 2 : chiffres inventés"]})
        NOTES["v"] = {"accroche": 9, "clarte": 9, "rythme": 8, "variete": 9, "exactitude": 9}
    else:
        rep = json.dumps(MAUVAIS if role == "scenariste" else BON, ensure_ascii=False)
    return NS(choices=[NS(message=NS(content=rep, tool_calls=None))], usage=None)


j.client_ia = NS(chat=NS(completions=NS(create=creer)), models=NS(list=lambda: NS(data=[NS(id=m, created=i) for i, m in enumerate(
    ["llama-3.3-70b-versatile", "moonshotai/kimi-k2-instruct", j.MODELE_IA])])))
j._REMPLACEMENT["dernier_controle"] = time.time()

print("=== 1) les contrôles DU CODE trouvent les vrais défauts")
for p in ST.controler(E.valider(MAUVAIS)):
    print("   -", p)
print("   bon scénario :", ST.controler(E.valider(BON)) or "aucun problème")

print("\n=== 2) le studio : scénariste -> critique (autre modèle) -> révision")
MESSAGES = []
r = ST.ecrire("présenter HAPPY", "accroche", MESSAGES.append)
print("   rôles :", [a[0] for a in APPELS])
print("   critique = un autre modèle :", APPELS[1][1] != APPELS[0][1])
print("   étapes montrées :", MESSAGES)
print("   tours :", [(t["note"], len(t["problemes"])) for t in r["rapport"]["tours"]], "| problèmes restants :", r["rapport"]["problemes_restants"])
print("   scénario final :", [s["visuel"] for s in r["scenes"]])

print("\n=== 3) si la révision ne règle rien, le code répare quand même (raccourcit, varie les visuels)")
f = ST.reparer(E.valider(MAUVAIS))
print("   voix scène 1 :", len(f[0]["voix"].split()), "mots | visuels :", [s["visuel"] for s in f])

print("\n=== 4) le studio est bien appelé par « fais une vidéo explicative sur … » ; échec -> présentation de HAPPY")
FAITES = []
E.fabriquer = lambda scenes, sortie, prog=None, **k: FAITES.append([x["titre"] for x in scenes]) or {"ok": True, "chemin": sortie, "message": "Vidéo prête."}
ST.ecrire = lambda *a, **k: (_ for _ in ()).throw(ValueError("réponse sans JSON"))
def attendre():
    for _ in range(400):
        if not E._etat["en_cours"]:
            break
        time.sleep(0.05)
E.lancer("le Docteur PC", "tuto"); attendre()
print("   rien de fabriqué avant le « oui » :", FAITES == [])
E.exporter(); attendre()
print("   vidéo faite avec la présentation de HAPPY :", FAITES and FAITES[-1] == [x["titre"] for x in E.PRESENTATION], "| rapport :", E.etat()["rapport"])

print("\n=== 5) vidéo LONGUE : plan, puis chaque chapitre écrit / critiqué / corrigé ; un chapitre raté ne fait pas de trou")
import importlib
ST = importlib.reload(ST); ST.enregistrer(j)
PLAN = {"accroche": "Ton PC a un majordome", "accroche_voix": "Et si ton PC avait un majordome ?",
        "chapitres": [{"titre": "Lui parler", "idee": "La voix"}, {"titre": "Il agit", "idee": "Le plan validé"},
                      {"titre": "Ton PC", "idee": "Le Docteur PC"}, {"titre": "Partout", "idee": "Le téléphone"}],
        "resume": ["Il écoute", "Tu valides", "Il agit"], "resume_voix": "Ça, c'est HAPPY."}
CHAP = {"Lui parler": [{"titre": "Tu dis son nom", "visuel": "voix", "params": {"phrase": "Happy ?"}, "voix": "Tu dis son nom et tu poses ta question."},
                       {"titre": "Il te répond", "visuel": "console", "params": {}, "voix": "Il répond à voix haute, avec une voix naturelle."}],
        "Il agit": [{"titre": "Un plan validé", "visuel": "plan", "params": {"etapes": ["A", "B"]}, "voix": "Il propose un plan, tu le valides."}],
        "Ton PC": "pas du json",
        "Partout": [{"titre": "Sur ton téléphone", "visuel": "telephone", "params": {}, "voix": "Tu valides depuis ton téléphone, d'un bouton."},
                    {"titre": "Une accroche interdite ici", "visuel": "accroche", "params": {"texte": "x"}, "voix": "Ne doit pas rester dans le chapitre."}]}
ROLES = []


def creer_long(model, messages, **k):
    txt = messages[-1]["content"]
    if "le PLAN d'une vidéo" in txt:
        ROLES.append("plan"); rep = json.dumps(PLAN, ensure_ascii=False)
    elif "critique exigeant" in txt:
        ROLES.append("critique"); rep = json.dumps({"notes": {"accroche": 8, "clarte": 8, "rythme": 8, "variete": 8, "exactitude": 9}, "corrections": []})
    elif "Tu écris le chapitre" in txt:
        titre = re.search(r"« (.+?) »", txt).group(1); ROLES.append("chapitre:" + titre)
        c = CHAP[titre]; rep = c if isinstance(c, str) else json.dumps(c, ensure_ascii=False)
    else:
        ROLES.append("autre"); rep = "[]"
    return NS(choices=[NS(message=NS(content=rep, tool_calls=None))], usage=None)


import re
j.client_ia = NS(chat=NS(completions=NS(create=creer_long)), models=j.client_ia.models)
r = ST.ecrire_long("présenter HAPPY", "accroche", "moyenne", lambda m: None)
print("   appels :", ROLES)
print("   scènes :", [s["visuel"] for s in r["scenes"]])
print("   cartes de chapitre :", [s["params"]["numero"] for s in r["scenes"] if s["visuel"] == "chapitre"], "/",
      {s["params"]["total"] for s in r["scenes"] if s["visuel"] == "chapitre"})
print("   chapitre raté remplacé par une scène simple :", any(s["visuel"] == "titre" and s["etape"] == "Chapitre 3" for s in r["scenes"]),
      "| accroche retirée du chapitre 4 :", sum(1 for s in r["scenes"] if s["visuel"] == "accroche") == 1)
print("   rapport :", {k: r["rapport"][k] for k in ("duree", "chapitres", "note")}, "| restants :", r["rapport"]["problemes_restants"])
