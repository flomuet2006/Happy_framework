"""
H.A.P.P.Y. -- MODÈLE DE CHOIX : quel lien ouvrir ?
==================================================
Un petit modèle à toi (régression logistique, Python pur, sans API ni PyTorch).

Pour chaque lien ouvert, HAPPY note quelques caractéristiques (le sujet est-il dans le titre ?
dans l'adresse ? quel site ? page d'accueil ?...) puis le résultat : la page a-t-elle donné une
source vérifiée (1) ou non (0) ? Le modèle apprend à noter les liens à partir de ces résultats.

Il ne sert que s'il a assez d'exemples ET classe mieux que les règles sur des liens récents
qu'il n'a pas appris. Il ne fait que changer l'ORDRE des liens déjà filtrés par les règles :
les filtres de sécurité et la vérification des pages restent les mêmes.

Fichier : <agent_web>/choix_v2.jsonl (aucun texte de mission, aucun titre, aucune adresse complète).
"""
import hashlib
import json
import math
import os
import re
import threading
from urllib.parse import urlsplit

MINIMUM = 80              # ouvertures notées avant de comparer le modèle aux règles
MINIMUM_PAR_CLASSE = 15   # il faut des réussites ET des ratés
MINIMUM_TEST = 20         # liens récents, jamais appris, pour l'examen
AVANCE = 0.08             # le modèle doit faire nettement mieux que les règles
_MAX = 1000

_verrou = threading.RLock()
_dossier = ""
_muet = True              # mission sensible (ou pas encore démarrée) : on n'écrit rien
_attente = None           # le lien qui vient d'être ouvert, en attente de son résultat
_modele = None


def _fichier() -> str:
    # v2 : les notes prises avec des requêtes polluées (mode série) ne sont plus lues.
    return os.path.join(_dossier, "choix_v2.jsonl")


def demarrer(dossier: str, sensible: bool = False):
    """Début de mission : le modèle est recalculé une fois, puis reste le même jusqu'à la fin."""
    global _dossier, _muet, _attente, _modele
    with _verrou:
        _dossier, _muet, _attente = dossier, bool(sensible), None
        _modele = _entrainer(_lire())


def traits(url: str, titre: str, rang: int, resultat: bool, part_titre: float, part_url: float) -> dict:
    p = urlsplit(url)
    hote = (p.hostname or "").lower()
    chemin = p.path.strip("/")
    return {
        "sujet_titre": round(part_titre, 3),
        "sujet_adresse": round(part_url, 3),
        "vrai_resultat": 1.0 if resultat else 0.0,
        "rang": round(1.0 / (1 + rang), 3),
        "site_officiel": 1.0 if hote.endswith((".gov", ".edu", ".gouv.fr", ".int")) else 0.0,
        "wikipedia": 1.0 if hote.endswith("wikipedia.org") else 0.0,
        "accueil": 1.0 if not chemin else 0.0,
        "profondeur": min(len([x for x in chemin.split("/") if x]), 5) / 5,
        "liste": 1.0 if re.search(r"/search|/tag/|/category/|facebook|instagram|youtube", url, re.I) else 0.0,
        "longueur_titre": min(len(titre), 100) / 100,
        "site": hote[4:] if hote.startswith("www.") else hote,
    }


def _vecteur(t: dict, sites: set) -> dict:
    v = {k: float(x) for k, x in t.items() if k != "site"}
    v["_base"] = 1.0
    if t.get("site") in sites:
        v["site:" + t["site"]] = 1.0
    return v


def _noter(poids: dict, v: dict) -> float:
    z = sum(poids.get(k, 0.0) * x for k, x in v.items())
    return 1.0 / (1.0 + math.exp(-max(-30.0, min(30.0, z))))


def _apprendre(exemples: list) -> tuple:
    """Descente de gradient avec un peu de prudence (L2). Un site n'a son poids qu'après 3 visites."""
    compte = {}
    for e in exemples:
        compte[e["traits"].get("site")] = compte.get(e["traits"].get("site"), 0) + 1
    sites = {s for s, n in compte.items() if s and n >= 3}
    donnees = [(_vecteur(e["traits"], sites), float(e["ok"])) for e in exemples]
    poids = {}
    for _ in range(250):
        grad = {}
        for v, y in donnees:
            erreur = _noter(poids, v) - y
            for k, x in v.items():
                grad[k] = grad.get(k, 0.0) + erreur * x
        for k, g in grad.items():
            frein = 0.0 if k == "_base" else 0.01 * poids.get(k, 0.0)
            poids[k] = poids.get(k, 0.0) - 0.5 * (g / len(donnees) + frein)
    return poids, sites


def _classement(notes: list) -> float:
    """1.0 = toutes les réussites sont mieux notées que les ratés ; 0.5 = au hasard."""
    bons = [n for n, ok in notes if ok]
    mauvais = [n for n, ok in notes if not ok]
    if not bons or not mauvais:
        return 0.5
    gagnes = sum(1.0 if b > m else 0.5 if b == m else 0.0 for b in bons for m in mauvais)
    return gagnes / (len(bons) * len(mauvais))


def _lire() -> list:
    """Un lien déjà vu ne compte qu'une fois (le dernier résultat), pour ne pas fausser l'examen."""
    uniques = {}
    try:
        with open(_fichier(), encoding="utf-8") as f:
            lignes = f.readlines()[-_MAX * 2:]
    except OSError:
        return []
    for ligne in lignes:
        try:
            e = json.loads(ligne)
            cle = (e["lien"], e["sujet"])
            e["traits"]["site"], float(e["ok"]), float(e["regle"])
        except (ValueError, KeyError, TypeError):
            continue
        uniques.pop(cle, None)
        uniques[cle] = e
    return list(uniques.values())[-_MAX:]


def _entrainer(exemples: list) -> dict:
    n = len(exemples)
    reussites = sum(1 for e in exemples if e["ok"])
    m = {"n": n, "reussites": reussites, "echecs": n - reussites, "actif": False,
         "note_modele": None, "note_regles": None, "poids": {}, "sites": set()}
    if n < MINIMUM or min(reussites, n - reussites) < MINIMUM_PAR_CLASSE:
        return m
    coupe = int(n * 0.70)
    appris = exemples[:coupe]
    connus = {e["lien"] for e in appris}
    test = [e for e in exemples[coupe:] if e["lien"] not in connus]
    if len(test) < MINIMUM_TEST or len({bool(e["ok"]) for e in test}) < 2:
        return m
    poids, sites = _apprendre(appris)
    note_m = _classement([(_noter(poids, _vecteur(e["traits"], sites)), e["ok"]) for e in test])
    note_r = _classement([(e["regle"], e["ok"]) for e in test])
    m.update(note_modele=round(note_m, 2), note_regles=round(note_r, 2))
    if note_m >= 0.70 and note_m >= note_r + AVANCE:
        m["actif"] = True
        m["poids"], m["sites"] = _apprendre(exemples)
    return m


def ordonner(candidats: list) -> list:
    """Meilleurs liens d'abord selon le modèle ; ordre des règles inchangé s'il n'est pas validé."""
    with _verrou:
        m = _modele
    if not m or not m["actif"]:
        return candidats
    return sorted(candidats, key=lambda c: -_noter(m["poids"], _vecteur(c["traits"], m["sites"])))


def ouvrir(url: str, t: dict = None, regle: float = 0.0, sujet: str = ""):
    """Le lien que HAPPY va ouvrir (t=None : lien sans caractéristiques, on n'apprend rien dessus)."""
    global _attente
    with _verrou:
        _attente = None
        if t and not _muet:
            _attente = {"lien": hashlib.sha1(url.encode("utf-8", "ignore")).hexdigest()[:12],
                        "sujet": hashlib.sha1(sujet.encode("utf-8", "ignore")).hexdigest()[:8],
                        "traits": t, "regle": regle}


def resultat(ok):
    """ok : True = source vérifiée, False = raté, None = on ne sait pas (panne passagère...)."""
    global _attente
    with _verrou:
        entree, _attente = _attente, None
        if entree is None or ok is None:
            return
        entree["ok"] = 1 if ok else 0
        try:
            chemin = _fichier()
            if os.path.exists(chemin) and os.path.getsize(chemin) > 2_000_000:
                os.replace(chemin, chemin + ".ancien")
            with open(chemin, "a", encoding="utf-8") as f:
                f.write(json.dumps(entree, ensure_ascii=False) + "\n")
        except OSError:
            pass


def etat(dossier: str = "") -> dict:
    global _dossier
    with _verrou:
        _dossier = dossier or _dossier
        exemples = _lire()
        n = len(exemples)
        reussites = sum(1 for e in exemples if e["ok"])
        m = _modele or {}
    if m.get("actif"):
        message = f"actif ({n} liens notés, examen {m['note_modele']} contre {m['note_regles']} pour les règles)"
    elif m.get("note_modele") is not None:
        message = (f"en observation ({n} liens notés, examen {m['note_modele']} contre "
                   f"{m['note_regles']} pour les règles)")
    else:
        message = f"apprend : {n}/{MINIMUM} liens notés ({reussites} réussis, {n - reussites} ratés)"
    return {"n": n, "reussites": reussites, "echecs": n - reussites, "minimum": MINIMUM,
            "actif": bool(m.get("actif")), "message": message}
