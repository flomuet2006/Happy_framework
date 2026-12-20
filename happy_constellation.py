"""
HAPPY — CONSTELLATION DE LA MÉMOIRE
============================================================
Calcule le graphe affiché par la vue « Constellation » de la nouvelle interface : chaque souvenir est
une étoile, regroupée par catégorie (préférences, habitudes, projets, personnes, objectifs, faits), et
reliée aux souvenirs qui parlent de la même chose.

Les liens viennent :
  * du SENS, quand la mémoire sémantique locale (happy_semantique, Ollama) a déjà calculé les vecteurs
    des souvenirs : rien n'est recalculé ici, on relit seulement ceux qui sont en base ;
  * sinon des MOTS en commun (mêmes racines, mots vides ignorés) ;
  * et des CONTRADICTIONS possibles repérées par happy_memoire (lien rouge, pour les corriger).

Lecture seule : ce module ne modifie jamais la mémoire. Tout reste sur le PC.
"""
import re

VOISINS = 3                 # liens gardés au plus par souvenir (les plus forts)
SEUIL_SENS = 0.62           # similarité cosinus minimale (vecteurs normalisés)
SEUIL_MOTS = 0.10           # recouvrement minimal des racines de mots


_VIDES = {"il", "elle", "son", "sa", "ses", "ma", "mon", "les", "des", "une", "aux", "par", "sur", "est", "pas",
          "qui", "que", "pour", "avec", "dans", "au", "du", "de", "la", "le", "un", "et", "en", "a", "ou", "se"}


def _racines(memoire, texte: str) -> set:
    """Racines (6 premières lettres) des mots porteurs de sens, sigles de 3 lettres compris (BTS, thé…)."""
    mots = re.findall(r"[a-z0-9]{3,}", memoire._norm(texte))
    return {m[:6] for m in mots if m not in _VIDES and m not in memoire._MOTS_VIDES}


def _jaccard(a: set, b: set) -> float:
    return len(a & b) / len(a | b) if a and b else 0.0


def _vrai_conflit(memoire, a: dict, b: dict) -> bool:
    """happy_memoire voit une contradiction entre deux préférences quelconques (« préfère le thé » /
    « préfère qu'on le tutoie ») : ici on ne garde une préférence que si elle porte sur la même chose."""
    try:
        sa, sb = memoire._signature_conflit(a), memoire._signature_conflit(b)
    except Exception:
        return True
    if not sa or not sb or sa[0][1] != "preference":
        return True
    return bool(sa[1] & sb[1])


def _vecteurs(core, textes: list) -> dict:
    """{indice: vecteur} des souvenirs déjà vectorisés (vide si la mémoire sémantique est absente)."""
    sem = getattr(core, "_semantique", None)
    if sem is None:
        return {}
    try:
        if not sem.actif():
            return {}
        cles, matrice = sem._matrice("souvenirs")
        if matrice is None:
            return {}
        par_cle = {c[0]: i for i, c in enumerate(cles)}
        trouves = {}
        for i, t in enumerate(textes):
            j = par_cle.get(sem._empreinte(t))
            if j is not None:
                trouves[i] = matrice[j]
        return trouves
    except Exception:
        return {}


def calculer(core) -> dict:
    memoire = getattr(core, "_memoire", None)
    if memoire is None:
        return {"ok": False, "message": "La mémoire longue n'est pas chargée.", "etoiles": [], "liens": []}
    souvenirs = memoire._charger()
    vus = memoire.derniers_usages() if hasattr(memoire, "derniers_usages") else {}
    try:
        conflits = memoire.conflits_potentiels(souvenirs)
    except Exception:
        conflits = {}

    etoiles = []
    for s in souvenirs:
        cle = str(s.get("id", s.get("texte", "")))
        etoiles.append({"id": s.get("id"), "texte": s.get("texte", ""), "categorie": s.get("categorie", "fait"),
                        "date": s.get("date", ""), "source": s.get("source", ""), "epingle": bool(s.get("epingle")),
                        "vu": vus.get(cle, 0)})

    textes = [e["texte"] for e in etoiles]
    vecteurs = _vecteurs(core, textes)
    racines = [_racines(memoire, t) for t in textes]
    n = len(etoiles)
    candidats = {i: [] for i in range(n)}
    for i in range(n):
        for j in range(i + 1, n):
            if i in vecteurs and j in vecteurs:
                force, nature = float(vecteurs[i] @ vecteurs[j]), "sens"
                if force < SEUIL_SENS:
                    continue
            else:
                force, nature = _jaccard(racines[i], racines[j]), "mots"
                if force < SEUIL_MOTS:
                    continue
            candidats[i].append((force, j, nature))
            candidats[j].append((force, i, nature))

    liens = {}
    for i, liste in candidats.items():
        for force, j, nature in sorted(liste, reverse=True)[:VOISINS]:
            a, b = min(i, j), max(i, j)
            liens[(a, b)] = {"a": a, "b": b, "force": round(force, 3), "nature": nature}
    ids = {str(e["id"]): k for k, e in enumerate(etoiles)}
    for cle, autres in conflits.items():
        for autre in autres:
            if cle in ids and str(autre) in ids and _vrai_conflit(memoire, souvenirs[ids[cle]], souvenirs[ids[str(autre)]]):
                a, b = sorted((ids[cle], ids[str(autre)]))
                liens[(a, b)] = {"a": a, "b": b, "force": 1.0, "nature": "conflit"}

    return {"ok": True, "etoiles": etoiles, "liens": sorted(liens.values(), key=lambda l: (l["a"], l["b"])),
            "sens": bool(vecteurs), "vectorises": len(vecteurs)}
