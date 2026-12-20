"""Registre et contrats partagés d'exécution agentique (REBIRTH 3.1–3.2).

Les agents et missions gardent leur moteur d'exécution. Ce module unifie leur
 cycle de vie et leur progression. Les décisions d'accès restent au Guardian.
"""
from __future__ import annotations

import threading
import time
import sys
import os
import re

_core = None
_verrou = threading.RLock()
_taches = {}
_MAX_HISTORIQUE = 100

_LIMITES_REPRISE = {"quota": 12, "contexte": 3, "reseau": 2, "serveur": 2,
                    "format": 3, "modele": 1}
_MESSAGES_ERREUR = {
    "annulee": "La tâche a été annulée.",
    "cle": "L'accès au fournisseur IA est refusé ; vérifie sa connexion.",
    "quota": "Le quota ou les crédits du fournisseur IA sont atteints.",
    "contexte": "La requête est trop volumineuse.",
    "modele": "Le modèle demandé est indisponible.",
    "reseau": "Le fournisseur IA est momentanément injoignable.",
    "serveur": "Le service IA rencontre une panne momentanée.",
    "requete": "Le fournisseur IA a refusé la requête.",
    "format": "La réponse du modèle ne respecte pas le format attendu.",
    "autre": "Une erreur inattendue a interrompu l'appel IA.",
}


def analyser_erreur(erreur, *, classifieur=None, format_si_invalide=False) -> dict:
    """Normalise les erreurs fournisseur/modèle en catégories et messages sûrs."""
    if isinstance(erreur, (InterruptedError,)):
        categorie = "annulee"
    elif format_si_invalide or type(erreur).__name__.lower() in {"jsondecodeerror", "decodeerror"}:
        categorie = "format"
    else:
        categorie = ""
        if callable(classifieur):
            try:
                categorie = str(classifieur(erreur) or "").lower()
            except Exception:
                categorie = ""
        texte = str(erreur or "").lower()
        nom = type(erreur).__name__.lower()
        correspondances = (
            ("quota", ("quota", "rate limit", "ratelimit", "too many requests", "credits", "insufficient balance", "payment required")),
            ("contexte", ("context_length", "maximum context", "request too large", "too many tokens")),
            ("cle", ("invalid api key", "unauthorized", "authentication", "forbidden")),
            ("modele", ("model_not_found", "model does not exist", "decommission")),
            ("reseau", ("timeout", "timed out", "connection", "network", "dns")),
            ("serveur", ("server error", "internal server", "service unavailable", "bad gateway")),
            ("requete", ("invalid request", "bad request")),
        )
        if not categorie or categorie in {"autre", "unknown", "inconnu"}:
            categorie = next((nom_c for nom_c, termes in correspondances if any(t in texte for t in termes)), "")
        aliases = {"authentication": "cle", "auth": "cle", "rate_limit": "quota", "ratelimit": "quota",
                   "context": "contexte", "context_length": "contexte", "network": "reseau", "timeout": "reseau",
                   "server": "serveur", "invalid_request": "requete", "request": "requete", "unknown": "autre"}
        categorie = aliases.get(categorie, categorie)
        if not categorie or categorie not in _MESSAGES_ERREUR:
            if "timeout" in nom or "connection" in nom:
                categorie = "reseau"
            elif isinstance(erreur, (ValueError, TypeError)):
                categorie = "format"
            else:
                categorie = "autre"
    limite = _LIMITES_REPRISE.get(categorie, 0)
    return {"categorie": categorie, "rejouable": limite > 0,
            "max_tentatives": limite, "message": _MESSAGES_ERREUR.get(categorie, _MESSAGES_ERREUR["autre"])}


def peut_reessayer(erreur, tentative: int, *, max_tentatives=None) -> bool:
    """Décision bornée, partagée par plans et missions. tentative commence à 1."""
    politique = erreur if isinstance(erreur, dict) else analyser_erreur(erreur)
    try:
        numero = int(tentative)
    except (TypeError, ValueError):
        return False
    plafond = int(politique.get("max_tentatives", 0) or 0)
    if max_tentatives is not None:
        try:
            plafond = min(plafond, max(0, int(max_tentatives)))
        except (TypeError, ValueError):
            return False
    return bool(politique.get("rejouable")) and 1 <= numero < plafond


def delai_reprise(erreur, tentative: int) -> float:
    """Délai exponentiel borné pour quota, réseau et panne serveur."""
    politique = erreur if isinstance(erreur, dict) else analyser_erreur(erreur)
    categorie = politique.get("categorie")
    if categorie not in {"quota", "reseau", "serveur"}:
        return 0.0
    try:
        numero = max(1, int(tentative))
    except (TypeError, ValueError):
        numero = 1
    base, maximum = (5.0, 60.0) if categorie == "quota" else (0.5, 8.0)
    return min(maximum, base * (2 ** min(numero - 1, 4)))


def choisir_modele(tache: str, modele_force=None):
    """Retourne le modèle imposé ou le choix du routeur central pour la tâche."""
    if modele_force:
        return str(modele_force)
    routeur = getattr(_core, "_ai_router", None) if _core is not None else None
    if routeur is not None:
        try:
            choix = routeur.choisir(str(tache or ""))
            if choix and choix.modele:
                return str(choix.modele)
        except Exception:
            logger = getattr(_core, "logger", None)
            if logger:
                logger.exception("Routeur indisponible pour une tâche agentique.")
    return str(getattr(_core, "MODELE_IA", "") or "")


def _contexte_ia(tache):
    lecteur = getattr(_core, "_local_lecteur", None) if _core is not None else None
    if lecteur is None:
        return None, {}
    noms = ("tache_routeur", "modele_tour")
    avant = {n: getattr(lecteur, n, None) for n in noms}
    routeur = getattr(_core, "_ai_router", None)
    categorie = "generale"
    try:
        if routeur is not None:
            categorie = routeur.classer_tache(str(tache or ""))[0]
    except Exception:
        pass
    lecteur.tache_routeur = categorie
    return lecteur, avant


def _restaurer_contexte_ia(lecteur, avant):
    if lecteur is not None:
        for nom, valeur in avant.items():
            setattr(lecteur, nom, valeur)


def completion(messages, tache: str, *, description="Tâche agentique", modele_force=None, **params):
    """Appelle le point d'entrée IA du cœur avec routage et métriques communs."""
    if _core is None:
        raise RuntimeError("Orchestrateur non enregistré.")
    lecteur, avant = _contexte_ia(tache)
    modele = choisir_modele(tache, modele_force)
    if not modele:
        _restaurer_contexte_ia(lecteur, avant)
        raise RuntimeError("Aucun modèle disponible pour cette tâche.")
    if lecteur is not None:
        lecteur.modele_tour = modele
    try:
        return _core.creer_completion(modele, messages, description=description, **params)
    finally:
        _restaurer_contexte_ia(lecteur, avant)


def completion_service(fournisseur: str, messages, tache: str, *, max_tokens, description="Mission multi-IA", **params):
    """Mesure aussi les appels explicites à un fournisseur de mission."""
    passerelle = getattr(_core, "_passerelle", None) if _core is not None else None
    if passerelle is None:
        raise RuntimeError("Passerelle IA indisponible.")
    lecteur, avant = _contexte_ia(tache)
    debut = time.perf_counter()
    try:
        rep = passerelle.completion_service(fournisseur, messages, max_tokens=max_tokens, **params)
        usage = getattr(rep, "usage", None)
        routeur = getattr(_core, "_ai_router", None)
        if routeur is not None:
            entree = int(getattr(usage, "prompt_tokens", 0) or 0) if usage else 0
            sortie = int(getattr(usage, "completion_tokens", 0) or 0) if usage else 0
            routeur.enregistrer_resultat(fournisseur, getattr(lecteur, "tache_routeur", "generale"),
                                         int((time.perf_counter() - debut) * 1000), entree + sortie,
                                         True, entree, sortie)
        return rep
    except Exception:
        routeur = getattr(_core, "_ai_router", None) if _core is not None else None
        if routeur is not None:
            routeur.enregistrer_resultat(fournisseur, getattr(lecteur, "tache_routeur", "generale"),
                                         int((time.perf_counter() - debut) * 1000), ok=False)
        raise
    finally:
        _restaurer_contexte_ia(lecteur, avant)


def executer_outil(outil: str, arguments: dict, *, source: str, outils_autorises,
                   lecture_seule=(), confirme=False, distant=False, executeur=None):
    """Exécute un outil dans un périmètre temporaire vérifié par le Guardian."""
    autorises = frozenset(str(n) for n in outils_autorises)
    nom = str(outil or "")
    if nom not in autorises:
        return "Action refusée : outil hors du périmètre de la tâche agent."
    if executeur is None:
        raise RuntimeError("Exécuteur d'outil absent.")
    return _dans_perimetre(source, autorises, lecture_seule, confirme, distant, executeur)


def _dans_perimetre(source, autorises, lecture_seule, confirme, distant, executeur):
    lecteur = getattr(_core, "_local_lecteur", None) if _core is not None else None
    if lecteur is None:
        raise RuntimeError("Contexte d'exécution absent.")
    noms = ("orchestration_role", "orchestration_scope", "distant")
    avant = {n: getattr(lecteur, n, None) for n in noms}
    scope = {"source": str(source or "agent")[:24], "outils": tuple(autorises),
             "lecture_seule": tuple(str(n) for n in lecture_seule), "confirme": bool(confirme)}
    lecteur.orchestration_role = "agent"
    lecteur.orchestration_scope = scope
    lecteur.distant = bool(distant)
    try:
        return executeur()
    finally:
        for nom_attr, valeur in avant.items():
            if valeur is None and hasattr(lecteur, nom_attr):
                try:
                    delattr(lecteur, nom_attr)
                    continue
                except AttributeError:
                    pass
            setattr(lecteur, nom_attr, valeur)


def executer_outils(appels, *, source: str, outils_autorises, lecture_seule=(),
                    confirme=False, distant=False):
    """Version groupée : le contexte est copié par le pool de happy.py."""
    autorises = frozenset(str(n) for n in outils_autorises)
    return _dans_perimetre(source, autorises, lecture_seule, confirme, distant,
                           lambda: _core._executer_outils(appels))


_ERREUR_OUTIL = re.compile(
    r"^(?:erreur\b|error\b|failed\b|denied\b|unavailable\b|not executed\b|could not\b|"
    r"action refus[ée]e\b|action indisponible\b|impossible\b|"
    r"[ée]chec\b|refus[ée](?:e)?\b|annul[ée](?:e)?\b|non ex[ée]cut[ée](?:e)?\b|"
    r"(?:je ne trouve|je n'ai pas pu|je ne peux pas|(?:maison|service|appareil) indisponible))", re.I)


def verifier_resultat_outil(outil: str, resultat, *, niveau="lecture") -> dict:
    """Classe le retour d'un outil sans demander au modèle de décider s'il a réussi.

    « acceptee » signifie que l'outil a renvoyé un résultat sans erreur explicite.
    Seules les actions avec une postcondition réellement relue sont « verifiee ».
    """
    texte = str(resultat or "").strip()
    if not texte:
        return {"ok": False, "etat": "echec", "preuve": "aucune",
                "raison": "l'outil n'a renvoyé aucun résultat"}
    if _ERREUR_OUTIL.search(texte) or (niveau in {"action", "ecriture"} and
                                        texte.casefold().startswith(("aucun", "aucune", "rien à", "rien a"))):
        return {"ok": False, "etat": "echec", "preuve": "retour_outil",
                "raison": texte[:240]}

    if outil == "enregistrer_document":
        m = re.match(r"^Document enregistré\s*:\s*(.+)$", texte, re.I)
        if m:
            chemin = os.path.abspath(m.group(1).strip().strip('"'))
            try:
                import happy_chemins
                racine = os.path.abspath(os.path.join(happy_chemins.dossier_documents(), "Plans"))
                if os.path.commonpath((chemin, racine)) == racine and os.path.isfile(chemin) and os.path.getsize(chemin) > 0:
                    return {"ok": True, "etat": "verifiee", "preuve": "fichier_relus",
                            "raison": "le fichier annoncé existe et contient des données"}
            except (OSError, ValueError):
                pass
            return {"ok": False, "etat": "echec", "preuve": "postcondition_absente",
                    "raison": "le fichier annoncé n'a pas pu être relu"}

    return {"ok": True, "etat": "acceptee", "preuve": "retour_outil",
            "raison": ("retour positif de l'outil ; effet réel non relu" if niveau == "action"
                       else "retour de l'outil sans erreur explicite")}

_ETATS = {
    "propose": "validation", "attente": "validation", "validation": "validation",
    "en_cours": "en_cours", "termine": "terminee", "terminee": "terminee",
    "annule": "annulee", "annulee": "annulee", "expire": "terminee",
    "refuse": "echec", "echec": "echec", "interrompue": "interrompue",
}
_TERMINAUX = {"terminee", "annulee", "echec", "interrompue"}


def enregistrer(core):
    global _core
    _core = core
    core._orchestrateur = sys.modules[__name__]


def synchroniser(categorie: str, identifiant, titre: str, etat: str,
                 etape: str = "", termine: int = 0, total: int = 0,
                 priorite: str = "normale") -> dict:
    """Crée ou actualise un état agent/mission, sans garder ses données de travail."""
    categorie = str(categorie or "").strip().lower()[:24]
    identifiant = str(identifiant or "").strip()[:80]
    if not categorie or not identifiant:
        return {}
    cle = f"{categorie}:{identifiant}"
    maintenant = time.time()
    etat_normalise = _ETATS.get(str(etat or "").lower(), "echec")
    try:
        termine, total = max(0, int(termine)), max(0, int(total))
    except (TypeError, ValueError):
        termine, total = 0, 0
    tache = {"id": cle, "categorie": categorie, "titre": str(titre or categorie)[:120],
             "etat": etat_normalise, "etape": str(etape or "")[:120],
             "termine": termine, "total": total,
             "priorite": "haute" if priorite == "haute" else "normale",
             "maj": maintenant}
    with _verrou:
        precedente = _taches.get(cle)
        tache["debut"] = precedente.get("debut", maintenant) if precedente else maintenant
        changee = precedente is None or any(
            precedente.get(k) != tache.get(k)
            for k in ("titre", "etat", "etape", "termine", "total", "priorite"))
        _taches[cle] = tache
        if len(_taches) > _MAX_HISTORIQUE:
            finies = sorted((x for x in _taches.values() if x["etat"] in _TERMINAUX),
                            key=lambda x: x["maj"])
            for ancienne in finies[:len(_taches) - _MAX_HISTORIQUE]:
                _taches.pop(ancienne["id"], None)
    if changee:
        _notifier(tache)
    return dict(tache)


def instantane() -> dict:
    with _verrou:
        taches = [dict(t) for t in _taches.values()]
    taches.sort(key=lambda t: (t["etat"] in _TERMINAUX, -t["maj"]))
    actifs = sum(t["etat"] in {"en_cours", "validation"} for t in taches)
    return {"taches": taches, "actives": actifs, "total": len(taches)}


def _notifier(tache: dict):
    if _core is None:
        return
    try:
        _core.evenement_interface("orchestrateur", tache=dict(tache))
    except Exception:
        logger = getattr(_core, "logger", None)
        if logger:
            logger.exception("État de l'orchestrateur non diffusé.")
