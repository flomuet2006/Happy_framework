"""Point de décision central pour le routage des demandes IA (REBIRTH 2.1).

Le routeur délègue encore le choix historique local/en ligne à happy_local
lorsque celui-ci est explicitement activé. Par défaut, il conserve le modèle
principal configuré. Les décisions exposent un contrat stable pour les étapes
suivantes (capacités, coût et latence) sans modifier ici les appels fournisseurs.
"""
from __future__ import annotations

from dataclasses import dataclass
import json
import os
import re
import statistics
import threading
import time


_CODE = re.compile(r"```|\b(?:python|javascript|typescript|sql|regex|script|code|bug|fonction|classe)\b|\b(?:def|class|import)\s+\w+", re.I)
_VISION = re.compile(r"\b(?:image|photo|photographie|capture d'écran|capture ecran|screenshot|sur l'écran|sur l ecran)\b", re.I)
_RECHERCHE = re.compile(r"\b(?:cherche|recherche|source|actualité|actualite|récent|recent|aujourd'hui|aujourd hui|prix actuel|statistique|vérifie sur le web|verifie sur le web)\b", re.I)
_ETAPES = re.compile(r"\b(?:puis|ensuite|d'abord|enfin|et aussi|après ça|apres ca|plusieurs étapes|plusieurs etapes)\b", re.I)
_RAISONNEMENT = re.compile(r"\b(?:explique|pourquoi|compare|analyse|résume|resume|synth[èe]se|démontre|demontre|évalue|evalue|planifie|plan pour)\b", re.I)
_ACTION = re.compile(r"\b(?:ouvre|lance|ferme|allume|éteins|eteins|active|désactive|desactive|règle|regle|mets|ajoute|supprime|envoie|programme|rappelle)\b", re.I)
_SIMPLE = re.compile(r"^\W*(?:bonjour|bonsoir|salut|coucou|merci|ok|oui|non|ça va|ca va)\b|\b(?:quelle heure|quel jour|batterie|volume|luminosité|luminosite)\b", re.I)
_VERIF_ENJEU = {
    "santé": re.compile(r"\b(?:sant[eé]|m[eé]dicament|sympt[oô]me|diagnostic|traitement|posologie|allergie|urgence m[eé]dicale)\b", re.I),
    "droit": re.compile(r"\b(?:loi|l[eé]gal|juridique|contrat|plainte|tribunal|droit du travail|visa|imp[oô]t|obligation l[eé]gale)\b", re.I),
    "finance": re.compile(r"\b(?:investi|placement|cr[eé]dit|pr[eê]t|bourse|action financi[eè]re|rendement|assurance|conseil financier|crypto)\b", re.I),
    "sécurité": re.compile(r"\b(?:cybers[eé]curit[eé]|malware|ran[cç]ongiciel|vuln[eé]rabilit[eé]|piratage|mot de passe|faille de s[eé]curit[eé])\b", re.I),
}
_VERIF_ACTUALITE = re.compile(
    r"\b(?:aujourd'hui|en ce moment|actuellement|r[eé]cemment|derni[eè]re(?:s)? "
    r"(?:nouvelle|version|mise [àa] jour|r[eé]glementation)|prix actuel|taux actuel|"
    r"horaire actuel|est-ce encore|est-ce toujours|qui est le (?:pr[eé]sident|ministre|PDG))\b", re.I)
@dataclass(frozen=True)
class DecisionRoutage:
    modele: str
    fournisseur: str
    tache: str
    raison: str
    routeur_local_actif: bool
    capacites_requises: tuple[str, ...] = ()


_core = None
_verrou_performances = threading.Lock()
_MAX_PERFORMANCES_OCTETS = 2_000_000
_MAX_PERFORMANCES_LIGNES = 5000


def enregistrer(core):
    global _core
    _core = core


def enregistrer_resultat(modele: str, tache: str, duree_ms: int,
                         jetons: int = 0, ok: bool = True,
                         jetons_entree: int = 0, jetons_sortie: int = 0):
    """Ajoute une mesure agrégable sans conserver la demande ni la réponse."""
    if _core is None or not modele:
        return
    provider = "ollama" if str(modele).startswith("local:") else \
        "passerelle" if str(modele).startswith("secours:") else "principal"
    ligne = {"t": round(time.time(), 1), "modele": str(modele)[:120],
             "fournisseur": provider, "tache": str(tache or "generale")[:24],
             "duree_ms": max(0, min(3_600_000, int(duree_ms or 0))),
             "jetons": max(0, min(10_000_000, int(jetons or 0))),
             "jetons_entree": max(0, min(10_000_000, int(jetons_entree or 0))),
             "jetons_sortie": max(0, min(10_000_000, int(jetons_sortie or 0))),
             "ok": bool(ok)}
    chemin = os.path.join(_core.DOSSIER_DONNEES, "performances_ia.jsonl")
    try:
        with _verrou_performances:
            with open(chemin, "a", encoding="utf-8") as f:
                f.write(json.dumps(ligne, ensure_ascii=False) + "\n")
            if os.path.getsize(chemin) > _MAX_PERFORMANCES_OCTETS:
                with open(chemin, "r", encoding="utf-8") as f:
                    lignes = f.readlines()[-_MAX_PERFORMANCES_LIGNES:]
                temporaire = chemin + ".tmp"
                with open(temporaire, "w", encoding="utf-8") as f:
                    f.writelines(lignes)
                os.replace(temporaire, chemin)
    except Exception:
        logger = getattr(_core, "logger", None)
        if logger:
            logger.exception("Mesure de performance IA non enregistrée.")


def comparer(jours: int = 30, limite: int = 100) -> dict:
    """Compare les résultats réellement observés, par tâche et par modèle."""
    if _core is None:
        return {"jours": jours, "lignes": []}
    chemin = os.path.join(_core.DOSSIER_DONNEES, "performances_ia.jsonl")
    limite = time.time() - max(1, min(365, int(jours))) * 86400
    groupes = {}
    try:
        with _verrou_performances:
            with open(chemin, "r", encoding="utf-8") as f:
                lignes = f.readlines()[-_MAX_PERFORMANCES_LIGNES:]
    except OSError:
        lignes = []
    for brut in lignes:
        try:
            d = json.loads(brut)
            if float(d.get("t", 0)) < limite:
                continue
            cle = (str(d.get("modele", ""))[:120], str(d.get("fournisseur", ""))[:24],
                   str(d.get("tache", "generale"))[:24])
            g = groupes.setdefault(cle, {"appels": 0, "reussites": 0, "latences": [], "jetons": [],
                                         "entree": 0, "sortie": 0})
            g["appels"] += 1
            if d.get("ok"):
                g["reussites"] += 1
                g["latences"].append(int(d.get("duree_ms", 0) or 0))
                g["jetons"].append(int(d.get("jetons", 0) or 0))
                g["entree"] += max(0, int(d.get("jetons_entree", 0) or 0))
                g["sortie"] += max(0, int(d.get("jetons_sortie", 0) or 0))
        except (ValueError, TypeError):
            continue
    sortie = []
    for (modele, fournisseur, tache), g in groupes.items():
        tarifs = getattr(_core, "CONFIG", {}).get("tarifs_ia", {})
        tarif = tarifs.get(modele) if isinstance(tarifs, dict) else None
        cout = None
        if isinstance(tarif, dict) and g["entree"] + g["sortie"] > 0:
            try:
                cout = round((g["entree"] * float(tarif["entree_usd_million"]) +
                              g["sortie"] * float(tarif["sortie_usd_million"])) / 1_000_000, 6)
            except (KeyError, TypeError, ValueError):
                cout = None
        sortie.append({"modele": modele, "fournisseur": fournisseur, "tache": tache,
                       "appels": g["appels"], "taux_reussite_pct": round(100 * g["reussites"] / g["appels"]),
                       "latence_mediane_ms": int(statistics.median(g["latences"])) if g["latences"] else 0,
                       "jetons_moyens": int(sum(g["jetons"]) / len(g["jetons"])) if g["jetons"] else 0,
                       "jetons_entree": g["entree"], "jetons_sortie": g["sortie"],
                       "cout_estime_usd": cout,
                       "echantillon_suffisant": g["appels"] >= 5})
    sortie.sort(key=lambda x: (x["tache"], x["latence_mediane_ms"], x["modele"]))
    return {"jours": jours, "lignes": sortie[:max(1, min(5000, int(limite)))], "echantillons_min": 5}


def resume_couts(jours: int = 1) -> dict:
    """Total estimé depuis les tarifs fournis localement ; inconnu sinon."""
    resultat = comparer(jours, limite=_MAX_PERFORMANCES_LIGNES)
    lignes = resultat.get("lignes", [])
    connus = [x["cout_estime_usd"] for x in lignes if x.get("cout_estime_usd") is not None]
    return {"jours": jours, "cout_estime_usd": round(sum(connus), 6) if connus else None,
            "groupes_tarifes": len(connus), "modeles_sans_tarif": sum(
                1 for x in lignes if x.get("jetons_entree", 0) + x.get("jetons_sortie", 0) > 0
                and x.get("cout_estime_usd") is None)}


def classer_tache(tache: str, *, images: bool = False) -> tuple[str, tuple[str, ...]]:
    """Classe la demande et indique les capacités que le choix devrait couvrir."""
    texte = str(tache or "")
    if images or _VISION.search(texte):
        return "vision", ("texte", "image")
    if _CODE.search(texte):
        return "code", ("texte", "code")
    if _ETAPES.search(texte):
        return "multi_etapes", ("texte", "raisonnement", "outils")
    if _RECHERCHE.search(texte):
        return "recherche", ("texte", "connaissances", "outils")
    if _RAISONNEMENT.search(texte):
        return "raisonnement", ("texte", "raisonnement")
    if _ACTION.search(texte):
        return "action_outil", ("texte", "outils")
    if _SIMPLE.search(texte) or len(texte.strip()) < 50:
        return "simple", ("texte",)
    return "generale", ("texte", "raisonnement")


def evaluer_verification(question: str, recherche_disponible: bool = False) -> dict:
    """Politique légère de vérification, sans requête IA additionnelle."""
    texte = str(question or "")
    domaine = next((nom for nom, motif in _VERIF_ENJEU.items() if motif.search(texte)), "")
    actualite = bool(_VERIF_ACTUALITE.search(texte))
    requise = bool(domaine or actualite)
    return {"requise": requise, "domaine": domaine or ("actualité" if actualite else ""),
            "recherche_disponible": bool(recherche_disponible)}


def consigne_verification(politique: dict) -> str:
    if not politique.get("requise"):
        return ""
    domaine = politique.get("domaine") or "information sensible"
    if politique.get("recherche_disponible"):
        return (f"\n\nVérification renforcée ({domaine}) : utilise les résultats de la recherche web existante "
                "pour les faits actuels ou déterminants, privilégie les sources officielles, distingue les faits "
                "des explications générales et nomme les sources consultées. Ne lance aucune vérification par "
                "un second modèle. Si les sources ne suffisent pas, dis précisément ce qui reste incertain.")
    return (f"\n\nVérification renforcée ({domaine}) : la recherche de sources n'est pas disponible. "
            "Ne présente pas une information susceptible d'avoir changé comme vérifiée ; distingue les "
            "informations générales de l'avis personnalisé et indique les limites pertinentes.")


def finaliser_verification(reponse: str, politique: dict, preuve_web: bool) -> str:
    """Signale explicitement les réponses à enjeu sans preuve web consultée."""
    if not politique.get("requise") or preuve_web:
        return reponse
    domaine = politique.get("domaine") or "cette information"
    return (reponse.rstrip() + f"\n\nVérification : aucune source externe n'a été consultée pour confirmer "
            f"les éléments de {domaine} ; traite-les comme non vérifiés.")


def choisir(tache: str, *, images: bool = False) -> DecisionRoutage:
    """Retourne une décision déterministe sans lancer d'appel réseau.

    `tache` est le texte de la demande à router. La sortie reste compatible
    avec `happy.creer_completion`, qui continue de gérer les reprises et
    bascules fournisseur.
    """
    if _core is None:
        categorie, requis = classer_tache(tache, images=images)
        return DecisionRoutage("", "", categorie, "cœur IA non enregistré", False, requis)

    modele_principal = str(getattr(_core, "MODELE_IA", "") or "")
    categorie, requis = classer_tache(tache, images=images)
    local = _core._module_local() if hasattr(_core, "_module_local") else None
    if local is None:
        return DecisionRoutage(modele_principal, "principal", categorie,
                               "routeur local désactivé ; modèle principal conservé", False, requis)

    try:
        # Les demandes qui dépendent davantage du raisonnement, du code ou
        # d'informations à jour privilégient le modèle principal. Les modes
        # manuels de l'utilisateur gardent la priorité.
        mode = local.mode() if hasattr(local, "mode") else "auto"
        if categorie == "vision":
            modele, raison = local.choisir(tache, images=True)
            return DecisionRoutage(str(modele or modele_principal), "principal", categorie,
                                   f"tâche vision : {raison or 'modèle en ligne requis'}", True, requis)
        if mode == "groq":
            return DecisionRoutage(modele_principal, "principal", categorie,
                                   "mode en ligne forcé", True, requis)
        if mode != "local" and categorie in {"vision", "code", "multi_etapes", "recherche", "raisonnement", "generale"}:
            return DecisionRoutage(modele_principal, "principal", categorie,
                                   f"tâche {categorie} : modèle principal privilégié", True, requis)
        modele, raison = local.choisir(tache, images=images)
        modele = str(modele or modele_principal)
        if local.est_local(modele):
            fournisseur = "ollama"
        elif modele.startswith("secours:"):
            fournisseur = "passerelle"
        else:
            fournisseur = "principal"
        return DecisionRoutage(modele, fournisseur, categorie,
                               f"tâche {categorie} : {raison or 'règle locale'}", True, requis)
    except Exception:
        # La sélection est une optimisation : une erreur de routage conserve
        # le comportement sûr et déjà configuré du cœur.
        logger = getattr(_core, "logger", None)
        if logger:
            logger.exception("Routeur IA indisponible : modèle principal conservé.")
        return DecisionRoutage(modele_principal, "principal", categorie,
                               "erreur de routage ; modèle principal conservé", True, requis)
