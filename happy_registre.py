"""
H.A.P.P.Y. -- REGISTRE UNIQUE DES OUTILS
==========================================
Un seul endroit déclare, pour chaque outil que l'IA peut appeler :
  * son NIVEAU de risque : lecture, ecriture, action ou critique ;
  * sa règle de CONFIRMATION :
      - "aucune" : l'outil s'exécute directement (après le Guardian) ;
      - "module" : le module de l'outil a déjà son propre circuit déterministe
        (il prépare seulement ; ton « oui » est lu ensuite par son réflexe) ;
      - "oui"    : le registre met l'appel EN ATTENTE, te décrit l'action exacte,
        et ne l'exécute qu'après TON « oui » dans un message suivant ;
      - "interne": l'IA ne peut jamais l'appeler (réservé aux routines, à l'interface).

Le Guardian (happy_permissions.classify_tool) lit ce registre en priorité, et le
répartiteur de happy.py applique la règle de confirmation avant chaque appel.
Un outil absent du registre garde l'ancienne classification par préfixe de nom
(cas des outils MCP, qui ont leur propre confirmation dans happy_mcp).

Le « oui » est reconnu par une expression régulière sur TON message, jamais
par le modèle. Il doit être ton message SUIVANT, venir du même appareil et de la
même discussion que la demande (le PC, CE téléphone, Telegram, Discord), dans les 5 minutes (30 pour un envoi sur GitHub, dont
les tests finissent souvent en ton absence), et pas d'une voix inconnue.
Tout autre message abandonne l'action en attente. Un « oui » arrivé trop tard
n'exécute jamais rien : au mieux, le module concerné repose sa question.
"""
import json
import re
import threading
import time
import unicodedata
from types import SimpleNamespace as NS
from happy_accord import est_un_oui

LECTURE, ECRITURE, ACTION, CRITIQUE = "lecture", "ecriture", "action", "critique"
AUCUNE, MODULE, OUI, INTERNE = "aucune", "module", "oui", "interne"
ATTENTE_MAX_S = 5 * 60
ATTENTES_S = {"github_publier": 30 * 60}        # les outils qui attendent plus longtemps, et dont le module sait reposer la question
EXPIREE_GARDEE_S = 3 * 3600

# Niveau -> catégorie de risque utilisée par happy_permissions.
RISQUE_PERMISSIONS = {LECTURE: "read", ECRITURE: "write", ACTION: "action", CRITIQUE: "critical"}

# outil -> (niveau, confirmation, libellé de l'action pour la demande de « oui »)
OUTILS = {
    # ---------------------------------------------------------------- lecture
    **{nom: (LECTURE, AUCUNE, "") for nom in (
        "activite_du_jour", "calculer", "chercher_connaissances", "chercher_conversations", "chercher_fichiers",
        "chercher_mails", "consulter_agenda", "convertir_devise", "diagnostic_systeme", "docteur_pc", "donner_date",
        "donner_heure", "etat_batterie", "etat_missions", "etat_pomodoro", "infos_systeme", "lire_actualites",
        "lire_discord", "lire_document", "lire_fichier_travail", "lire_instagram", "lire_mail", "lire_mails",
        "lire_notes", "lire_page", "lire_rapport_mission", "lire_youtube", "lister_contacts_whatsapp",
        "lister_minuteurs", "lister_routines", "lister_souvenirs", "lister_taches", "lister_travail",
        "lister_veilles", "maison_etat", "obtenir_meteo", "prevision_meteo", "rechercher_web", "resumer_video",
        "ameliorations_en_attente", "fenetre_active", "regarder_ecran", "regarder_webcam", "liste_courses_lire", "appareils_reseau",
        "lister_attentes", "decrire_dernier_poste", "expliquer_erreur_ecran", "consulter_ecole",
        "chercher_lieux", "etat_taches_fond", "lire_tache_fond", "etat_equipe",
    )},
    # ---------------------------------------------------------------- écriture réversible (reste dans HAPPY)
    **{nom: (ECRITURE, AUCUNE, "") for nom in (
        "ajouter_contact", "ajouter_evenement", "ajouter_note", "ajouter_tache", "terminer_tache", "retenir",
        "annuler_minuteur", "annuler_mission", "arreter_pomodoro", "arreter_veille", "demarrer_pomodoro",
        "bilan_de_journee", "briefing_du_matin", "creer_quiz", "creer_appli", "modifier_appli",
        "ecrire_fichier_travail", "executer_python", "generer_image", "surveiller", "reprendre_mission",
        "mode_silencieux", "regler_personnalite", "regler_proactivite", "enregistrer_contact_whatsapp",
        "traiter_selection", "annuler_extinction", "annuler_alimentation", "hologramme", "modele_3d", "sequence_accueil",
        "verrouiller_pc", "liste_courses_ajouter", "liste_courses_retirer",
        "prevenir_quand", "annuler_attentes", "memoriser_poste",
        "confier_tache_fond", "annuler_tache_fond",          # happy_taches_fond : le « oui » est demandé DANS la tâche
        "confier_equipe", "annuler_equipe",                  # happy_equipe : même « oui », agent par agent
    )},
    # ---------------------------------------------------------------- préparations : le module attend ton « oui »
    "rediger_mail": (ECRITURE, MODULE, ""),               # brouillon seulement ; l'envoi est envoyer_mail_brouillon
    "preparer_publication": (ECRITURE, MODULE, ""),       # happy_social : publié après ton « oui »
    "preparer_whatsapp": (ECRITURE, MODULE, ""),          # tu envoies toi-même le message
    "proposer_plan": (ECRITURE, MODULE, ""),              # happy_agent : plan validé par toi
    "proposer_travail": (ECRITURE, MODULE, ""),
    "utiliser_competence": (ECRITURE, MODULE, ""),
    "demander_alimentation": (CRITIQUE, MODULE, ""),      # happy_pc : exécuté par ton « oui » (réflexe)
    "valider_amelioration": (CRITIQUE, MODULE, ""),       # happy_evolution : lit ton message en cours
    "proteger_pc": (CRITIQUE, MODULE, ""),                # happy_securite : désarmement seulement depuis le téléphone
    # ---------------------------------------------------------------- actions visibles sur le PC
    **{nom: (ACTION, AUCUNE, "") for nom in (
        "controle_media", "lancer_application", "lancer_minuteur", "lancer_mission", "lancer_routine",
        "maison_action", "piloter_tele", "ouvrir_document", "ouvrir_dossier", "ouvrir_fichier", "ouvrir_site",
        "ouvrir_vscode_projet", "regler_volume", "regler_luminosite", "gerer_fenetre", "fermer_programme",
        "naviguer", "programmer_demande", "rappeler_selon_presence",
        "reprendre_poste",
        "ecrire_dans_application",                          # happy_bureau : un document neuf, ou la fin de celui qui est ouvert
        "agir_sur_pc",                                      # happy_copilote : le « oui » est demandé geste par geste
    )},
    # ---------------------------------------------------------------- critiques : ton « oui » est exigé ici
    "envoyer_mail_brouillon": (CRITIQUE, OUI, "envoyer le mail préparé"),
    "supprimer_note": (CRITIQUE, OUI, "supprimer une note"),
    "liste_courses_vider": (CRITIQUE, OUI, "vider toute la liste de courses"),
    "supprimer_evenement": (CRITIQUE, OUI, "supprimer un événement de l'agenda"),
    "supprimer_routine": (CRITIQUE, OUI, "supprimer une routine"),
    "oublier_souvenir": (CRITIQUE, OUI, "oublier un souvenir"),
    "oublier_contact_whatsapp": (CRITIQUE, OUI, "oublier un contact WhatsApp"),
    "creer_routine": (CRITIQUE, OUI, "créer ou remplacer une routine"),
    # ---------------------------------------------------------------- internes : jamais appelables par l'IA
    "eteindre_pc": (CRITIQUE, INTERNE, ""),               # dernière étape d'une routine seulement
    "ouvrir_projet": (ACTION, INTERNE, ""),               # étape de routine
    "lancer_playlist": (ACTION, INTERNE, ""),             # étape de routine
    # alias historiques de lancer_application / fermer_programme : sans danger, laissés appelables
    "ouvrir_application": (ACTION, AUCUNE, ""),
    "fermer_application": (ACTION, AUCUNE, ""),
}

# outil -> f(arguments) -> description EXACTE de l'action pour la demande de « oui » (déclarée par les domaines
# de compétence, voir happy_domaines). Utilisée ici et par les tâches de fond.
DESCRIPTIONS = {}

_RE_OUI = re.compile(r"^\W*(?:oui|ouais|ok|d'accord|vas[- ]y|go|c'est bon|valide|confirme|fais[- ]le)\b")
# « j'ai dit oui, tu peux publier » : pas un « oui » (le contrôle de la voix ne le verrait pas), mais pas un autre sujet non plus
_RE_DEJA_DIT = re.compile(r"^\W*(?:(?:mais|happy|jarvis|si)\W+)*j'ai (?:deja )?(?:dit|repondu)\W+oui\b"
                          r"(?:\W+(?:(?:donc|alors)\W+)?(?:(?:tu peux|vas[- ]y)\W+)?(?:y aller|publie[rs]?|envoie[rs]?|envoyer|vas[- ]y))?(?:\W+(?:sur github|maintenant|stp))*\W*$")
_RE_NON = re.compile(r"^\W*(?:non|annule|laisse tomber|pas maintenant|stop|ne (?:le )?fais pas)\b")

_core = None
_verrou = threading.RLock()
_attente = {}          # l'action en attente de ton « oui »
APRES_REFUS = {}       # outil -> f() : ton « non » vaut aussi pour la même question posée ailleurs (le téléphone, pour un envoi)
_expiree = {}          # la dernière action de ATTENTES_S restée sans réponse : jamais exécutée, gardée pour te le dire
_tour = [0]            # n° du message de l'utilisateur sur le PC (les messages du téléphone comptent à part)
_tours_distants = {}   # discussion d'un appareil (voir _canal) -> n° de son dernier message


def declaration(nom: str):
    """(niveau, confirmation, libellé) de l'outil, ou None s'il n'est pas déclaré."""
    return OUTILS.get(str(nom or ""))


def risque(nom: str):
    """Catégorie de risque pour happy_permissions (read/write/action/critical), ou None si non déclaré."""
    d = declaration(nom)
    return RISQUE_PERMISSIONS[d[0]] if d else None


def confirmation(nom: str) -> str:
    d = declaration(nom)
    return d[1] if d else AUCUNE


def _norm(texte: str) -> str:
    t = unicodedata.normalize("NFD", str(texte or "").lower())
    return "".join(c for c in t if unicodedata.category(c) != "Mn").replace("’", "'").strip()


def _lecteur():
    return getattr(_core, "_local_lecteur", None)


def _distant() -> bool:
    return bool(getattr(_lecteur(), "distant", False))


def _canal() -> str:
    """D'où vient le message : "pc", ou l'appareil et la discussion donnés à repondre_a_distance."""
    return (str(getattr(_lecteur(), "appareil", "") or "") or "distant") if _distant() else "pc"


def _tour_de(canal: str) -> int:
    return _tour[0] if canal == "pc" else _tours_distants.get(canal, 0)


def _voix_inconnue() -> bool:
    loc = getattr(_core, "_locuteurs", None)
    try:
        return bool(loc is not None and loc.voix_inconnue_recente())
    except Exception:
        return False


def _decrire(nom: str, arguments: dict) -> str:
    libelle = (declaration(nom) or ("", "", ""))[2] or nom
    if nom in DESCRIPTIONS:
        try:
            return str(DESCRIPTIONS[nom](dict(arguments or {})))
        except Exception:
            _core.logger.exception("Registre : description de %s impossible.", nom)
    if nom == "creer_routine":
        etapes = arguments.get("etapes")
        if isinstance(etapes, str):
            try:
                etapes = json.loads(etapes)
            except ValueError:
                etapes = []
        outils = [str(e.get("outil", "?")) for e in etapes or [] if isinstance(e, dict)]
        return f"{libelle} « {arguments.get('nom', '')} » ({', '.join(outils) or 'aucune étape'})"
    if nom == "envoyer_mail_brouillon":
        brouillon = getattr(getattr(_core, "_extras", None), "_brouillon", None) or {}
        if brouillon:
            return f"{libelle} à {brouillon.get('a', '?')} (objet : {brouillon.get('sujet', '')})"
        return libelle
    if nom == "supprimer_note" and str(arguments.get("toutes", "")).lower() == "true":
        return "supprimer TOUTES les notes"
    details = ", ".join(f"{k} = {str(v)[:60]}" for k, v in arguments.items() if v not in (None, ""))
    return f"{libelle} ({details})" if details else libelle


def controler_appel(nom: str, arguments: dict, role=None):
    """Appelé par le répartiteur APRÈS le Guardian. Renvoie None (exécuter) ou le texte à rendre à l'IA."""
    regle = confirmation(nom)
    if regle == INTERNE:
        annonces = {t.get("function", {}).get("name") for t in getattr(_core, "TOOLS", []) if isinstance(t, dict)}
        if nom not in annonces:        # (s'il est annoncé, c'est qu'un module de remplacement manque : on le laisse)
            return f"Refusé : « {nom} » est un outil interne de HAPPY, que l'IA ne peut pas appeler."
        return None
    confiance = getattr(_core, "_confiance", None)
    inhabituel = confiance.demande(nom, arguments) if confiance is not None and regle != OUI else ""
    if regle != OUI and not inhabituel:
        return None
    lecteur = _lecteur()
    if getattr(lecteur, "confirmation_registre", None) == nom:
        return None                                   # c'est ton « oui » qui relance l'appel
    if inhabituel and (role == "agent" or not confiance.en_conversation() or _canal() == "programme"):
        return (f"Refusé sans l'accord de l'utilisateur : {inhabituel}. "
                + ("Dis dans ta réponse ce que tu aurais enregistré, sans l'enregistrer." if nom in confiance.ENREGISTREURS else "Continue sans l'ouvrir." if nom.startswith("ouvrir_f") or nom == "ouvrir_document" else
                   "Prends une adresse trouvée par rechercher_web, telle quelle, ou continue sans."))
    if role == "agent":
        return f"Refusé : « {nom} » exige le « oui » de l'utilisateur et ne peut pas faire partie d'une tâche agent."
    description = inhabituel or _decrire(nom, arguments or {})
    _mettre_en_attente(nom, arguments, description)
    if inhabituel and nom in confiance.ENREGISTREURS:
        with _verrou:
            _attente["montrer"] = confiance.contenu(nom, arguments)
    return (f"ACTION NON EXÉCUTÉE, EN ATTENTE DE CONFIRMATION : {description}. "
            "Dis exactement à l'utilisateur ce qui va être fait et demande-lui de répondre « oui » pour le faire "
            "(ou « non »). Tu ne peux pas confirmer toi-même : ne rappelle pas cet outil.")


def _mettre_en_attente(nom: str, arguments: dict, description: str):
    canal = _canal()
    with _verrou:
        _attente.clear()
        _expiree.clear()
        _attente.update(nom=nom, arguments=dict(arguments or {}), description=description, distant=_distant(),
                        canal=canal, tour=_tour_de(canal), t=time.time())


def demander(nom: str, arguments: dict = None) -> str:
    """Un réflexe (sans IA) veut lancer un outil qui exige ton « oui » : met en attente et renvoie la question à te poser."""
    description = _decrire(nom, arguments or {})
    _mettre_en_attente(nom, arguments, description)
    return f"Je vais {description}. Dis oui pour confirmer."


def a_montrer(reponse: str) -> str:
    """La question à ajouter à la réponse de l'IA quand elle ne montre pas elle-même, en entier, ce qui va être enregistré."""
    p = en_attente()
    if not p.get("montrer") or p["tour"] != _tour_de(_canal()) or _canal_de(p) != _canal():
        return ""
    dit = " ".join(str(reponse or "").split())
    if all(" ".join(x.split()) in dit for x in p["montrer"]) and re.search(r"\boui\b", dit, re.I):
        return ""
    return f"\n\nJe vais {p['description']}. Dis oui pour confirmer."


def en_attente() -> dict:
    with _verrou:
        if _attente and time.time() - _attente["t"] > ATTENTES_S.get(_attente["nom"], ATTENTE_MAX_S):
            if _attente["nom"] in ATTENTES_S:
                _expiree.clear()
                _expiree.update(_attente)
            _attente.clear()
        return dict(_attente)


def expiree() -> dict:
    """L'action de ATTENTES_S que tu n'as pas confirmée à temps, sur ce canal. `juste_apres` : ce message est le premier depuis la demande."""
    en_attente()
    canal = _canal()
    with _verrou:
        if not _expiree or _canal_de(_expiree) != canal or time.time() - _expiree["t"] > EXPIREE_GARDEE_S:
            return {}
        return dict(_expiree, juste_apres=_tour_de(canal) <= _expiree["tour"] + 1)


def oublier_expiree():
    with _verrou:
        _expiree.clear()


def est_un_non(texte: str) -> bool:
    return bool(_RE_NON.match(_norm(texte)))


def annuler() -> str:
    with _verrou:
        vide, nom = not _attente, _attente.get("nom")
        _attente.clear()
    if nom in APRES_REFUS:
        APRES_REFUS[nom]()
    return "Rien n'était en attente." if vide else "D'accord, je ne fais rien."


def retirer(nom: str):
    """La même question vient d'avoir sa réponse ailleurs : elle n'attend plus ici."""
    with _verrou:
        for p in (_attente, _expiree):
            if p.get("nom") == nom:
                p.clear()


def _executer(p: dict) -> str:
    lecteur = _lecteur()
    avant = getattr(lecteur, "confirmation_registre", None)
    lecteur.confirmation_registre = p["nom"]
    try:
        appel = NS(function=NS(name=p["nom"], arguments=json.dumps(p["arguments"], ensure_ascii=False)))
        return str(_core._executer_appel_outil(appel) or "C'est fait.")
    finally:
        lecteur.confirmation_registre = avant


def _canal_de(p: dict) -> str:
    return p.get("canal") or ("distant" if p.get("distant") else "pc")


def _repondre(texte: str, distant: bool):
    """Ton « oui » ou ton « non » à l'action en attente, venu du même appareil et d'un message postérieur."""
    canal = _canal() if distant else "pc"
    p = en_attente()
    if not p or _canal_de(p) != canal:
        return None
    if p["tour"] >= _tour_de(canal):
        return None
    n = _norm(texte)
    if _RE_NON.match(n):
        return annuler()
    if p["nom"] in ATTENTES_S and _RE_DEJA_DIT.match(n):
        with _verrou:
            _attente["tour"] = _tour_de(canal)      # la question vient d'être reposée
        return "Je n'ai pas encore ton accord pour cette demande-ci. Réponds juste « oui », et je le fais."
    if not (_RE_OUI.match(n) and est_un_oui(texte)):
        with _verrou:                 # tu es passé à autre chose : le « oui » doit venir au message suivant
            _attente.clear()
        return None
    if canal == "pc" and _voix_inconnue():
        return "Je ne reconnais pas cette voix : seul le propriétaire peut confirmer cette action."
    with _verrou:
        _attente.clear()
    return _executer(p)


# ---------------------------------------------------------------- branchement sur happy.py
def nouveau_tour():
    _tour[0] += 1


def traiter_reflexe(t: str, original: str = ""):
    """Message tapé ou dit sur le PC."""
    return _repondre(original or t, distant=False)


def traiter_distant(texte: str):
    """Message venu du téléphone ou de Telegram (appelé par repondre_a_distance avant l'IA)."""
    canal = _canal()
    _tours_distants[canal] = _tours_distants.pop(canal, 0) + 1
    while len(_tours_distants) > 500:                 # une entrée par discussion du téléphone : on oublie les plus anciennes
        del _tours_distants[next(iter(_tours_distants))]
    return _repondre(texte, distant=True)


def etat() -> dict:
    return {"attente": en_attente(), "outils_declares": len(OUTILS)}


def enregistrer(core):
    import sys
    global _core
    _core = core
    if isinstance(getattr(core, "MODULES", None), list):
        core.MODULES.insert(0, sys.modules[__name__])      # avant les autres réflexes : ton « oui » est pour l'action en attente
