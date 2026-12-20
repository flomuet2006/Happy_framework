import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# 6.6 : vidéos explicatives animées. Faux modèle, pas de voix (pas de Piper ici) : on vérifie le scénario, la sécurité
# du texte, les commandes, et un VRAI rendu court (image, son, durée).
import sys, os, time, json, re, subprocess
from types import SimpleNamespace as NS
os.environ["HOME"] = os.path.abspath("home_expl_%d" % int(time.time())); os.makedirs(os.environ["HOME"], exist_ok=True)
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE", "JARVIS_SANS_BILAN"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE)
import happy as j
E = j._explication
j._synthese_piper_vers = lambda *a, **k: False            # pas de voix ici : durées estimées, sous-titres quand même

print("=== 1) le scénario fourni (présentation de HAPPY) est valide")
sc = E.valider(E.PRESENTATION)
print("   scènes :", len(sc), "| visuels :", [s["visuel"] for s in sc])
print("   tous les visuels savent se dessiner :", set(E.VISUELS) == set(E.DESSINS))

L_ = E.valider(E.PRESENTATION_LONGUE)
_t, _v, _m, _d = E.calculer(L_, ".", avec_voix=False)
print("   version longue :", len(L_), "scènes,", sum(1 for x in L_ if x["visuel"] == "chapitre"), "chapitres, ≈", int(_d // 10 * 10), "s sans voix")
c = E.valider([{"titre": "x", "visuel": "chapitre", "params": {"numero": 9, "total": 99, "titre": "Partie"}, "voix": "Chapitre."}])[0]["params"]
print("   carte de chapitre bornée :", c)

print("\n=== 2) un scénario douteux est nettoyé ou refusé")
for nom, s in [("visuel inconnu", [{"titre": "x", "visuel": "script_js"}]), ("trop de scènes", [{"titre": "x", "visuel": "liste"}] * 11),
               ("pas une liste", {"titre": "x"}), ("sans titre", [{"visuel": "liste"}])]:
    try:
        E.valider(s); print(f"   {nom:16} -> accepté ?!")
    except ValueError as e:
        print(f"   {nom:16} -> refusé ({e})")
p = E.valider([{"titre": "Un titre " + "très " * 30, "visuel": "jauge", "couleur": "violet<script>", "cles": ["absent", "titre"],
                "params": {"valeur": 900, "barres": [["a", -5], ["b", 250], "x"]}, "voix": "ok"}])[0]
print("   bornes :", len(p["titre"]), "car. | couleur :", p["couleur"], "| clés gardées :", p["cles"], "| jauge :", p["params"]["valeur"],
      [b[1] for b in p["params"]["barres"]])

print("\n=== 3) scénario écrit par l'IA, vérifié ; inutilisable -> présentation de HAPPY")
REPONSE = {"v": json.dumps([{"etape": "Étape 1", "titre": "Le Docteur PC mesure tout", "cles": ["mesure"], "couleur": "vert", "visuel": "jauge",
                             "sous_titre": "Disque, mémoire, réseau", "params": {"valeur": 74, "label": "SANTÉ"}, "voix": "Il mesure ton PC."},
                            {"titre": "En résumé", "visuel": "liste", "params": {"items": ["Mesurer", "Réparer"]}, "voix": "Voilà."}])}
j.client_ia = NS(chat=NS(completions=NS(create=lambda **k: NS(choices=[NS(message=NS(content="Voici :\n" + REPONSE["v"], tool_calls=None))], usage=None))),
                 models=NS(list=lambda: NS(data=[])))
j._REMPLACEMENT["dernier_controle"] = 9e12
s = E.scenario_ia("le Docteur PC")
print("   IA :", [x["titre"] for x in s])
j.CONFIG["prenom_utilisateur"] = "Alex"
REPONSE["v"] = json.dumps([{"titre": "Alex répare son PC", "visuel": "liste", "params": {"items": ["a"]}, "voix": "Salut Alex"}])
try:
    E.scenario_ia("x"); print("   prénom : accepté ?!")
except ValueError as e:
    print("   prénom dans le scénario -> refusé :", e)
REPONSE["v"] = "désolé, je ne peux pas"
try:
    E.scenario_ia("x")
except ValueError as e:
    print("   réponse sans JSON -> refusée :", e)

print("\n=== 4) commandes")
LANCES = []
E.lancer = lambda sujet="", f="auto", duree="courte": LANCES.append((sujet, duree)) or {"ok": True, "message": "Je prépare la vidéo explicative."}
for phrase in ("Happy, fais une vidéo explicative sur le Docteur PC", "crée-moi une vidéo animée", "fais une vidéo de présentation de toi",
               "fais une vidéo longue de présentation", "fais une vidéo explicative sur la révision, en version longue", "fais une vidéo de mon chat"):
    print(f"   {phrase!r:52} ->", E.traiter_reflexe(phrase.lower(), phrase) or "(pas pour moi)")
print("   sujets transmis :", LANCES)

print("\n=== 5) vrai rendu court (3 s) : 1080×1920, 30 i/s, avec son")
import happy_demo as D
sortie = os.path.join(os.environ["HOME"], "essai.mp4")
t0 = time.time()
r = E.fabriquer(E.PRESENTATION[:2], sortie, avec_voix=False, limite_s=3.0)
print("   ok :", r["ok"], "| durée :", r.get("duree_s"), "| couverture :", "couverture" in r if r["ok"] else r)
info = subprocess.run([D.trouver_ffmpeg(), "-hide_banner", "-i", sortie], capture_output=True, text=True).stderr
print("   vidéo :", bool(re.search(r"Video: h264.*1080x1920.*30 fps", info)), "| son :", "Audio: aac" in info)
temps, voix, mots, duree = E.calculer(E.valider(E.PRESENTATION), ".", avec_voix=False)
print("   sous-titres dans l'ordre :", all(a[0] <= b[0] for a, b in zip(mots, mots[1:])), "| 3 mots par bloc au plus :",
      max(sum(1 for m in mots if m[3] == b) for b in {m[3] for m in mots}) <= 3,
      "| chaque scène ≥ 2,2 s :", all(d >= 2.2 for _t, d in temps))
R = E.Rendu(E.valider(E.PRESENTATION), temps, mots, duree)
import numpy as np
a, b = np.asarray(R.image(10.0), np.int16), np.asarray(R.image(10.0 + 1 / 30), np.int16)
print("   ça bouge d'une image à l'autre (fluidité) :", int(np.abs(a - b).sum() > 0), "| sans à-coup (écart moyen faible) :", float(np.abs(a - b).mean()) < 6)
