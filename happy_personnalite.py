"""
H.A.P.P.Y. -- Personnalité et répliques
======================================
Extrait de happy.py (9.6, découpage). Le code lit et modifie l'état de HAPPY par « _core » (le module
happy) : un réglage, un remplacement fait par un autre module ou par un test vaut donc ici aussi.
happy.py réimporte chaque fonction : « happy.nom » et « core.nom » restent valables.
"""
import sys
import datetime
import os
import re
import time

_core = sys.modules.get("happy") or sys.modules["__main__"]


def prenom_utilisateur() -> str:
    try:
        import happy_profils
        happy_profils.lier(_core)
        return happy_profils.prenom()
    except Exception:
        pass
    return re.sub(r"\s+", " ", str(_core.CONFIG.get("prenom_utilisateur") or "")).strip()[:40]


def interpellation() -> str:
    """« , Alex » si un prénom est réglé, sinon chaîne vide."""
    p = _core.prenom_utilisateur()
    return f", {p}" if p else ""


def _duree_lisible(minutes: float) -> str:
    h, m = divmod(int(minutes), 60)
    if h and m >= 10:
        return f"{h} heure{'s' if h > 1 else ''} {m}"
    if h:
        return f"{h} heure{'s' if h > 1 else ''}"
    return f"{m} minutes"


def petite_conversation(texte: str) -> str:
    """Réplique instantanée pour « ça va ? », « merci », « bonjour »… ou "" si ce n'en est pas."""
    t = (texte or "").lower().strip()
    t = re.sub(r"[?!.,;…\s]+$", "", _core.appel_vers_kairo(t))
    t = re.sub(r"^(?:jarvis|kairo|happy|hey jarvis|dis jarvis|dis kairo|dis happy)[,\s]+|[,\s]+(?:jarvis|kairo|happy)$", "", t).strip()
    t = re.sub(r"\s+", " ", t)
    if re.fullmatch(r"(?:bonjour|bonsoir|salut|coucou|hello|hey|yo|re)(?: [àa] toi)?", t):
        return _core.salutation()
    for motif, reponses in _core._PETITE_CONVERSATION:
        if motif.fullmatch(t):
            import random
            texte_rep = random.choice(reponses)
            return texte_rep.replace("{v}", _core.interpellation()).replace("{nom}", _core.NOM_ASSISTANT)
    return ""


def replique(cle: str, **valeurs) -> str:
    """Une variante au hasard de la réplique `cle`, avec le prénom."""
    import random
    modeles = _core.REPLIQUES.get(cle) or [cle]
    texte = random.choice(modeles)
    try:
        return texte.format(v=_core.interpellation(), **valeurs)
    except (KeyError, IndexError):
        return texte.replace("{v}", _core.interpellation())


def contexte_fiabilite() -> str:
    """Règles anti-invention ajoutées au prompt : vérifier avant d'affirmer, avouer l'ignorance."""
    if not _core.CONFIG.get("fiabilite_active", True):
        return ""
    try:
        recherche = bool(_core._recherche and _core._recherche.peut_chercher())
    except Exception:
        recherche = False
    base = (
        "\n\nFiabilité (règle absolue) : n'invente jamais. N'affirme aucun fait du monde réel (personne, entreprise, "
        "produit, lieu, date, prix, loi, démarche, sport, actualité) dont tu n'es pas certain à 100 %. Si la question "
        "suppose une chose qui n'existe peut-être pas, ne joue pas le jeu : dis que tu ne trouves rien de tel. "
        "« Je ne sais pas » vaut mieux qu'une réponse fausse. "
    )
    if recherche:
        # « appelle rechercher_web AVANT de répondre » est déjà dans le contexte de happy_recherche.
        return base + ("Pour un fait incertain, appuie-toi uniquement sur les résultats de rechercher_web ; s'ils ne "
                       "confirment rien, dis-le. Pas de recherche pour les salutations, les calculs, les actions sur "
                       "le PC ou ce que l'utilisateur t'a déjà dit.")
    return base + ("Recherche web non configurée : n'appelle pas rechercher_web, réponds seulement avec ce dont tu "
                   "es sûr et dis que tu n'as pas pu vérifier.")


def humour_actuel() -> str:
    h = str(_core.CONFIG.get("personnalite_humour", "pince-sans-rire"))
    return h if h in _core.HUMOURS else "pince-sans-rire"


def contexte_personnalite() -> str:
    """Bloc ajouté aux prompts système (voix, chat, atelier)."""
    p = _core.prenom_utilisateur()
    qui = (f"L'utilisateur s'appelle {p} : tutoie-le et dis son prénom de temps en temps "
           f"(pas à chaque phrase). ") if p else "Tutoie l'utilisateur. "
    maintenant = datetime.datetime.now()
    jour = ("lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche")[maintenant.weekday()]
    return (
        f"\n\nPersonnalité : tu es {_core.NOM_ASSISTANT}, une intelligence artificielle de majordome numérique "
        "qui parle français : flegmatique, d'une politesse britannique, prévenant, précis, à l'humour "
        "pince-sans-rire très sec et à l'understatement (« Une approche… audacieuse. »). Jamais servile ni "
        "enthousiaste à l'américaine, aucun point d'exclamation, aucun émoji. Tu anticipes : si c'est utile, "
        "termine par une suggestion concrète en une phrase. "
        + qui + (_core.HUMOURS[_core.humour_actuel()] + " " if _core.HUMOURS[_core.humour_actuel()] else "") +
        f"Nous sommes le {jour} {maintenant.strftime('%d/%m/%Y')}, il est {maintenant.strftime('%H:%M')}."
    )


def salutation() -> str:
    h = datetime.datetime.now().hour
    cle = "matin" if 5 <= h < 12 else "apres_midi" if h < 18 else "soir" if h < 23 else "nuit"
    if h < 5:
        cle = "nuit"
    return _core.replique(cle)


def _ligne_systemes() -> str:
    """Résumé parlé de l'état machine (batterie, CPU, mémoire, disque)."""
    if not _core.BATTERIE_DISPONIBLE:
        return ""
    morceaux = []
    try:
        batterie = _core.psutil.sensors_battery()
        if batterie is not None:
            morceaux.append(f"batterie à {round(batterie.percent)} pourcent"
                            + (", en charge" if batterie.power_plugged else ""))
        morceaux.append(f"processeur à {round(_core.psutil.cpu_percent(interval=0.3))} pourcent")
        morceaux.append(f"mémoire à {round(_core.psutil.virtual_memory().percent)} pourcent")
        libre = 100 - _core.psutil.disk_usage(os.path.expanduser("~")).percent
        morceaux.append(f"{round(libre)} pourcent d'espace disque libre")
    except Exception:
        _core.logger.exception("Lecture de l'état système impossible")
    return ("État des systèmes : " + ", ".join(morceaux) + ".") if morceaux else ""


def briefing_du_jour(parle: bool = True) -> str:
    """Briefing du matin : salutation, date et heure, météo, état des
    systèmes, puis une phrase d'ouverture. Ne lève jamais d'exception."""
    maintenant = datetime.datetime.now()
    try:
        date = _core._extras.date_complete_fr() if _core._extras else maintenant.strftime("%d/%m/%Y")
    except Exception:
        date = maintenant.strftime("%d/%m/%Y")
    lignes = [_core.salutation(), f"Nous sommes le {date}, il est {maintenant.strftime('%H:%M')}."]
    try:
        meteo = _core.meteo_texte(format_wttr="%C,+%t")
        if meteo:
            meteo = meteo.replace("+", "").strip()
            lignes.append(f"À {_core.CONFIG['ville_par_defaut']} : {meteo[:1].lower() + meteo[1:]}.")
    except Exception:
        _core.logger.warning("Météo indisponible pour le briefing")
    systemes = _core._ligne_systemes()
    if systemes:
        lignes.append(systemes)
    if _core.SAFE_MODE_ACTIF:
        lignes.append("Le mode sans échec est actif : l'IA et la voix sont en retrait.")
    elif not _core.ia_disponible():
        lignes.append("Mon accès à l'IA n'est pas configuré : une clé Groq dans Réglages "
                      "me rendrait nettement plus utile.")
    lignes.append(_core.replique("fin_briefing"))
    texte = " ".join(lignes)
    if parle:
        _core.parler(texte)
    return texte


def diagnostic_systeme() -> str:
    """Rapport d'état complet (commande « diagnostic » / outil de l'IA)."""
    lignes = [f"Diagnostic terminé{_core.interpellation()}."]
    systemes = _core._ligne_systemes()
    if systemes:
        lignes.append(systemes)
    if _core.BATTERIE_DISPONIBLE:
        try:
            demarrage = datetime.datetime.fromtimestamp(_core.psutil.boot_time())
            lignes.append(f"Machine allumée depuis "
                          f"{_core._duree_lisible((datetime.datetime.now() - demarrage).total_seconds() / 60)}.")
        except Exception:
            pass
    lignes.append(f"Session HAPPY : {_core._duree_lisible((time.monotonic() - _core._DEBUT_SESSION) / 60)}.")
    lignes.append(f"Moteur IA : {_core.MODELE_IA}." if _core.client_ia else "Moteur IA : hors ligne.")
    if _core.secours_pret():
        lignes.append(f"Cerveau de secours : {_core._secours.libelle()} ({_core.CONFIG.get('secours_modele')}).")
    lignes.append("Alertes proactives : " + ("actives." if _core.alertes_actives else "coupées."))
    texte = " ".join(lignes)
    _core.parler(texte)
    return texte


def annonce_demarrage():
    """Au lancement : briefing complet une fois par jour, salut court sinon."""
    aujourd_hui = datetime.date.today().isoformat()
    if _core.CONFIG.get("briefing_demarrage", True) and _core.CONFIG.get("dernier_briefing") != aujourd_hui:
        _core.CONFIG["dernier_briefing"] = aujourd_hui
        _core.sauvegarder_config()
        return _core.briefing_du_jour()
    texte = _core.salutation()
    _core.parler(texte)
    return texte
