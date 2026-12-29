import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# Audit n° 2, lot 6 : une IA qui échoue à chaque essai est mise de côté toute seule, puis réessayée plus tard. Aucun appel extérieur.
import audit2 as A
A.preparer("cote", RACINE)
from audit2 import Groq, Refus, verifie
import faux_trousseau; faux_trousseau.installer()
import json
import happy as j
import happy_fournisseurs as F, happy_passerelle as P
notifs = []
j.notifier = lambda m, *a, **k: notifs.append(m)
j.controler_modele = lambda *a, **k: None
j._local = None
vrai_temps, ici = j.time.time, [j.time.time()]
j.time.sleep = lambda s: None
j.time.time = lambda: ici[0]
APPELS, PANNE = [], {}
F.lister_modeles = lambda f="", cle="": [f + "-autre"]
F.classer = lambda f, ids: ids


def faux(f, cle, modele, messages, delai=0, **k):
    APPELS.append(f)
    if f in PANNE:
        raise PANNE[f]
    return A.reponse(f)


F.completion_vers = faux


def depart(*services, groq=None, principale=""):
    for f in services:
        P.coffre_ecrire(f, "cle-" + f)
    j.CONFIG.update(passerelle_connectes={f: True for f in services}, passerelle_modeles={f: f + "-modele" for f in services}, passerelle_reconnecter={},
                    passerelle_ordre=list(services), ia_principale=principale, passerelle_echecs={})
    P._pause.clear(); P._signales.clear(); P._etat_vu.update(actif=""); getattr(P, "_echecs", {}).clear(); PANNE.clear(); APPELS.clear(); notifs.clear()
    j.client_ia, j._GROQ_SATURE_JUSQUA = groq, 0.0
    j._INDISPONIBLES.clear()


def demander(avance=0.0):
    ici[0] += avance
    APPELS.clear()
    try:
        r = j.creer_completion(j.MODELE_IA, [{"role": "user", "content": "bonjour"}])[0].choices[0].message.content
    except Exception as e:
        r = f"ERREUR {e}"
    return r, list(APPELS)


H = 3600
print("=== une IA qui échoue à chaque essai")
for nom, e in (("400, demande refusée", Refus(400, "Provider returned error")), ("503, en panne", F.ErreurSecours("service unavailable", 503)), ("réponse vide", ValueError("réponse vide"))):
    depart("openrouter", "gemini"); PANNE["openrouter"] = e
    suite = [demander(400) for _ in range(6)]
    verifie(f"{nom} : l'autre IA répond toujours", all(r == "gemini" for r, _ in suite), suite)
    verifie(f"{nom} : essayée 3 fois, puis laissée de côté", ["openrouter" in a for _, a in suite] == [True] * 3 + [False] * 3, suite)
    verifie(f"{nom} : HAPPY le dit une fois", sum("mets de côté" in n for n in notifs) == 1, notifs)
l = P._ligne("openrouter"); verifie("la page Mes IA le montre", l["etat"] == "pause" and l["raison"] == "echecs" and 0 < l["restant_s"] <= H, l)
P._pause.clear(); P._echecs.clear(); P._reprendre_mises_de_cote()
verifie("HAPPY s'en souvient après un redémarrage", "openrouter" not in P.utilisables(), P._pause)
a = demander(H)[1]; verifie("réessayée une heure plus tard", "openrouter" in a, a)
a = demander(H + 60)[1]; verifie("elle échoue encore : elle attend plus longtemps", "openrouter" not in a, a)
PANNE.clear(); r = demander(6 * H); verifie("elle remarche : HAPPY la reprend", r[0] == "openrouter" and not P._echecs.get("openrouter") and not j.CONFIG["passerelle_echecs"], (r, P._echecs))
PANNE["openrouter"] = Refus(400, "x"); s = [demander(400)[1] for _ in range(2)]; verifie("et repart de zéro", all("openrouter" in a for a in s), s)

print("=== ce qui ne compte pas")
depart("openrouter", "gemini"); PANNE["openrouter"] = Refus(400, "x")
for _ in range(2): demander(400)
PANNE.clear(); demander(400); PANNE["openrouter"] = Refus(400, "x"); s = [demander(400)[1] for _ in range(2)]
verifie("des échecs séparés par une réussite", all("openrouter" in a for a in s), s)
depart("openrouter", "gemini"); PANNE.update(openrouter=F.ErreurSecours("connection error", 0), gemini=F.ErreurSecours("connection error", 0))
for _ in range(5): demander(400)
PANNE.clear(); r = demander(400); verifie("une coupure d'Internet (tout échoue)", r[0] == "openrouter", r)
depart("openrouter", "gemini"); PANNE["openrouter"] = Refus(429, "Rate limit reached")
for _ in range(5): demander(2 * H)
verifie("un quota atteint garde sa propre pause", not P._echecs.get("openrouter") and P._pause["openrouter"]["raison"] == "quota", (P._echecs, P._pause))
depart("openrouter"); PANNE["openrouter"] = Refus(400, "x")
s = [demander(400)[1] for _ in range(5)]; verifie("la seule IA connectée est toujours essayée", all("openrouter" in a for a in s), s)

print("=== l'IA principale et Groq")
bon = Groq(lambda m, k: "groq")
depart("openrouter", groq=bon, principale="openrouter"); PANNE["openrouter"] = Refus(400, "x")
s = [demander(400) for _ in range(5)]; verifie("l'IA principale échoue, Groq répond : elle est mise de côté", [r for r, _ in s] == ["groq"] * 5 and ["openrouter" in a for _, a in s] == [True] * 3 + [False] * 2, s)


def groq_ko(m, k):
    raise Refus(503, "service unavailable")


mauvais = Groq(groq_ko); depart("gemini", groq=mauvais)
n = []
for _ in range(5):
    mauvais.demandes.clear(); r = demander(400); n.append((r[0], len(mauvais.demandes) > 0))
verifie("Groq échoue à chaque essai : mis de côté aussi", n == [("gemini", True)] * 3 + [("gemini", False)] * 2, n)
g = P.etat()["groq"]; verifie("la page Mes IA le montre pour Groq", g["etat"] == "pause" and g["raison"] == "echecs", g)
PANNE["gemini"] = Refus(400, "x"); mauvais.demandes.clear(); demander(400); verifie("si l'autre IA tombe, Groq est quand même essayé", mauvais.demandes != [])
PANNE.clear(); j.client_ia = bon; r = demander(H); verifie("Groq remarche : repris", r[0] == "groq" and not P._echecs.get("groq"), (r, P._echecs))

print("=== se servir de « Reconnecter »")
depart("openrouter", "gemini"); PANNE["openrouter"] = Refus(400, "x")
for _ in range(4): demander(400)
PANNE.clear(); P.connecter("openrouter", "cle-openrouter"); r = demander(); verifie("la reconnexion la remet en service tout de suite", r[0] == "openrouter", r)
A.fin()
