import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# 9.8 : constellation de la mémoire : étoiles par catégorie, liens par les mots en commun ou par le sens,
# contradictions possibles en rouge, lecture seule.
import sys, os, time, json
os.environ["HOME"] = os.path.abspath("home_constellation_%d" % int(time.time()))
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE"):
    os.environ[v] = "1"
D = os.path.join(os.environ["HOME"], ".happy"); os.makedirs(D, exist_ok=True)
FAITS = [
    ("preference", "Il préfère le thé vert au café le matin"), ("preference", "Il aime la musique synthwave pour coder"),
    ("preference", "Il préfère les réponses courtes et directes"), ("habitude", "Il code le soir après 21 heures"),
    ("habitude", "Il boit un thé vert avant de réviser"), ("habitude", "Il fait du sport le samedi matin"),
    ("projet", "Il développe HAPPY, son assistant vocal en Python"), ("projet", "HAPPY a une nouvelle interface avec un noyau animé"),
    ("projet", "Il prépare son portfolio pour le BTS SIO"), ("personne", "Karim est son binôme pour le projet de BTS"),
    ("personne", "Sa sœur Léa étudie la médecine à Lyon"), ("objectif", "Obtenir le BTS SIO en juin"),
    ("objectif", "Publier HAPPY en open source sous licence MIT"), ("fait", "Il habite à Lyon"), ("fait", "Il habite à Paris"),
    ("fait", "Son PC a une carte graphique RTX 4070"),
]
json.dump([{"id": i + 1, "texte": t, "categorie": c, "date": f"2026-12-{(i % 15) + 1:02d}T10:00",
            "source": "utilisateur" if i % 3 else "auto", **({"epingle": True} if i == 6 else {})}
           for i, (c, t) in enumerate(FAITS)], open(f"{D}/souvenirs.json", "w", encoding="utf-8"), ensure_ascii=False)
sys.path.insert(0, RACINE)
import happy as j
import happy_constellation as K

avant = open(f"{D}/souvenirs.json", encoding="utf-8").read()
g = K.calculer(j)
E = g["etoiles"]
nom = lambda k: E[k]["texte"]


def montrer(g):
    for l in g["liens"]:
        print(f"  [{l['nature']}] {nom(l['a'])!r} — {nom(l['b'])!r}")


print("=== 1. Étoiles")
print(len(E), "souvenirs |", sorted({e["categorie"] for e in E}), "| épinglé :", [e["texte"] for e in E if e["epingle"]])
print("par le sens :", g["sens"])

print("\n=== 2. Liens par les mots en commun (sans mémoire sémantique)")
montrer(g)
print("au plus", K.VOISINS, "liens forts par souvenir (+ contradictions) :",
      max(sum(1 for l in g["liens"] if k in (l["a"], l["b"]) and l["nature"] != "conflit") for k in range(len(E))) <= 2 * K.VOISINS)

print("\n=== 3. Contradiction repérée")
print([(nom(l["a"]), nom(l["b"])) for l in g["liens"] if l["nature"] == "conflit"])

print("\n=== 4. Lecture seule")
print("fichier inchangé :", open(f"{D}/souvenirs.json", encoding="utf-8").read() == avant)


print("\n=== 5. Par le sens, quand les vecteurs existent déjà")
import numpy as np


class FausseSemantique:          # vecteurs déjà en base : thé / code / BTS
    AXES = {"the": 0, "code": 1, "happy": 1, "bts": 2, "portfolio": 2, "binome": 2}

    @staticmethod
    def actif():
        return True

    @staticmethod
    def _empreinte(t):
        return "k" + t

    @classmethod
    def _matrice(cls, source):
        cles, lignes = [], []
        for i, e in enumerate(E[:10]):
            v = np.zeros(14, dtype=np.float32); v[4 + i] = 0.6          # ce qui est propre à chaque souvenir
            for mot, axe in cls.AXES.items():
                if mot in j._memoire._norm(e["texte"]).split():
                    v[axe] += 1
            v /= np.linalg.norm(v)
            cles.append(("k" + e["texte"], 0, e["texte"])); lignes.append(v)
        return cles, np.stack(lignes)


j._semantique = FausseSemantique
g2 = K.calculer(j)
print("par le sens :", g2["sens"], "| vectorisés :", g2["vectorises"])
print("liens par le sens :", sorted((nom(l["a"])[:30], nom(l["b"])[:30]) for l in g2["liens"] if l["nature"] == "sens"))

print("\n=== 6. Mémoire absente")
j._memoire, sauve = None, j._memoire
print(K.calculer(j))
j._memoire = sauve

if os.environ.get("CONSTELLATION_JSON"):
    json.dump(g, open(os.environ["CONSTELLATION_JSON"], "w", encoding="utf-8"), ensure_ascii=False)
