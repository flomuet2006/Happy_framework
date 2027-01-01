"""H.A.P.P.Y. -- JOURNAL DES ACTIONS : ce que HAPPY a fait, refusé ou manqué, écrit en clair et gardé sur ce PC.

Trois endroits l'alimentent, chacun par un seul appel :
    * noter_outil()  : les outils que l'IA appelle (répartiteur de happy_conversation) ; une simple lecture n'est pas notée ;
    * noter_reflexe(): les ordres compris sans IA (« monte le son », « éteins le PC ») ; une question n'est pas notée ;
    * noter_api()    : les boutons sensibles de l'interface (clés, visage, voix, téléphone, effacements…).

Vie privée : le fichier journal_actions.jsonl reste dans le dossier de données. Aucune clé, aucun mot de passe et aucun
contenu de message n'y entre. Il garde 90 jours et 2 000 lignes au plus, et s'efface en un clic.
"""
import json
import os
import re
import threading
import time

FICHIER = "journal_actions.jsonl"
MAX_LIGNES, MAX_JOURS, MAX_DETAIL = 2000, 90, 160
FAIT, REFUSE, ATTENTE, ECHEC = "fait", "refuse", "attente", "echec"

_core = None
_verrou = threading.RLock()
_lignes = None          # chargées à la première lecture

# outil de l'IA -> ce qui est écrit dans le journal. Un outil absent d'ici est noté sous son nom.
LIBELLES = {
    "ajouter_contact": "Ajout d'un contact", "ajouter_evenement": "Ajout à l'agenda", "ajouter_note": "Ajout d'une note",
    "ajouter_tache": "Ajout d'une tâche", "terminer_tache": "Tâche cochée", "retenir": "Ajout d'un souvenir",
    "annuler_minuteur": "Arrêt d'un minuteur", "annuler_mission": "Arrêt d'une mission", "arreter_pomodoro": "Arrêt du Pomodoro",
    "arreter_veille": "Arrêt d'une veille", "demarrer_pomodoro": "Départ du Pomodoro", "bilan_de_journee": "Bilan de la journée",
    "briefing_du_matin": "Briefing du matin", "creer_quiz": "Création d'un quiz", "creer_appli": "Création d'une appli",
    "modifier_appli": "Modification d'une appli", "ecrire_fichier_travail": "Écriture d'un fichier",
    "executer_python": "Calcul en Python", "generer_image": "Création d'une image", "surveiller": "Départ d'une veille",
    "reprendre_mission": "Reprise d'une mission", "mode_silencieux": "Mode silencieux", "regler_personnalite": "Réglage de la personnalité",
    "regler_proactivite": "Réglage des initiatives", "enregistrer_contact_whatsapp": "Ajout d'un contact WhatsApp",
    "traiter_selection": "Travail sur le texte sélectionné", "annuler_extinction": "Annulation de l'extinction",
    "annuler_alimentation": "Annulation de l'extinction", "hologramme": "Hologramme", "sequence_accueil": "Séquence d'accueil",
    "verrouiller_pc": "Verrouillage du PC", "liste_courses_ajouter": "Ajout à la liste de courses",
    "liste_courses_retirer": "Retrait de la liste de courses", "prevenir_quand": "Départ d'une surveillance",
    "annuler_attentes": "Arrêt des surveillances", "memoriser_poste": "Mémorisation du bureau",
    "confier_equipe": "Travail confié à l'équipe", "annuler_equipe": "Arrêt de l'équipe",
    "confier_tache_fond": "Départ d'une tâche de fond", "annuler_tache_fond": "Arrêt d'une tâche de fond",
    "rediger_mail": "Préparation d'un mail", "preparer_publication": "Préparation d'une publication", "preparer_whatsapp": "Préparation d'un message WhatsApp",
    "proposer_plan": "Proposition d'un plan", "proposer_travail": "Proposition d'un travail", "utiliser_competence": "Utilisation d'une compétence",
    "demander_alimentation": "Extinction ou veille du PC", "valider_amelioration": "Validation d'une amélioration",
    "proteger_pc": "Protection du PC", "controle_media": "Musique ou vidéo", "lancer_application": "Ouverture d'une application",
    "lancer_minuteur": "Départ d'un minuteur", "lancer_mission": "Départ d'une mission", "lancer_routine": "Départ d'une routine",
    "maison_action": "Maison connectée", "piloter_tele": "Télé", "ouvrir_document": "Ouverture d'un document", "ouvrir_dossier": "Ouverture d'un dossier",
    "ouvrir_fichier": "Ouverture d'un fichier", "ouvrir_site": "Ouverture d'un site", "ouvrir_vscode_projet": "Ouverture d'un projet dans VS Code",
    "regler_volume": "Réglage du volume", "regler_luminosite": "Réglage de la luminosité", "gerer_fenetre": "Rangement d'une fenêtre",
    "fermer_programme": "Fermeture d'un programme", "naviguer": "Navigation sur le web", "agir_sur_pc": "Pilotage du PC", "ecrire_dans_application": "Rédaction d'un document", "programmer_demande": "Programmation d'une demande",
    "rappeler_selon_presence": "Rappel selon ta présence", "reprendre_poste": "Réouverture du bureau",
    "envoyer_mail_brouillon": "Envoi d'un mail", "supprimer_note": "Suppression d'une note", "liste_courses_vider": "Vidage de la liste de courses",
    "supprimer_evenement": "Suppression d'un événement", "supprimer_routine": "Suppression d'une routine", "oublier_souvenir": "Oubli d'un souvenir",
    "oublier_contact_whatsapp": "Oubli d'un contact WhatsApp", "creer_routine": "Création d'une routine",
    "ouvrir_application": "Ouverture d'une application", "fermer_application": "Fermeture d'un programme", "github_mission": "Travail sur GitHub",
}
# argument qui dit de quoi il s'agit, dans l'ordre où on le cherche. Le CONTENU (corps d'un mail, note) n'est jamais repris.
_CLES_DETAIL = ("nom", "titre", "action", "site", "chemin", "fichier", "objectif", "destinataire", "appareil", "niveau", "quand")
_SANS_DETAIL = {"retenir", "ajouter_note", "rediger_mail", "preparer_whatsapp", "preparer_publication", "executer_python",
                "envoyer_mail_brouillon", "oublier_souvenir", "supprimer_note", "traiter_selection"}

# Module qui a répondu à un ordre direct -> domaine. Les autres modules (météo, école, recherche…) ne font que répondre.
DOMAINES = {
    "happy_pc": "PC", "happy_routines": "Modes et routines", "happy_quotidien": "Rappels, tâches et courses",
    "happy_domotique": "Maison connectée", "happy_focus": "Concentration", "happy_social": "Publications",
    "happy_github": "GitHub", "happy_taches_fond": "Tâches de fond", "happy_equipe": "Équipe", "happy_agent": "Agent", "happy_securite": "Sécurité",
    "happy_mcp": "Outils externes", "happy_poste": "Bureau",
    "happy_visage": "Visage", "happy_locuteurs": "Voix", "happy_evolution": "Améliorations", "happy_docteur": "Docteur du PC",
    "happy_applis": "Mes applis", "happy_projets": "Projets", "happy_dev": "HAPPY-DEV", "happy_scene": "Projets",
}

# (route, action ou réglage) -> libellé. Une route sans ligne ici n'est pas notée : ce n'est pas une action sensible.
SENSIBLES = {
    ("/api/cle", ""): "Connexion à Groq",
    ("/api/passerelle", "creer_cle"): "Création d'une clé d'IA",
    ("/api/github", "jeton"): "Connexion à GitHub", ("/api/github", "deconnecter"): "Déconnexion de GitHub, jeton effacé",
    ("/api/github", "connecter_auto"): "Connexion à GitHub", ("/api/github", "retirer"): "Retrait d'une modification GitHub",
    ("/api/visage", "apprendre"): "Apprentissage d'un visage", ("/api/visage", "oublier"): "Effacement d'un visage",
    ("/api/visage", "nouveau_profil"): "Création d'un profil avec un visage",
    ("/api/locuteurs", "apprendre"): "Apprentissage d'une voix", ("/api/locuteurs", "oublier"): "Effacement d'une voix",
    ("/api/securite", "arme"): "Protection du PC", ("/api/emploi", "ed_connecter"): "Connexion à EcoleDirecte",
    ("/api/emploi", "ed_oublier"): "Déconnexion d'EcoleDirecte", ("/api/google", "connecter"): "Connexion à Google",
    ("/api/google", "deconnecter"): "Déconnexion de Google", ("/api/telegram", "jeton"): "Connexion à Telegram",
    ("/api/telegram", "retirer"): "Retrait d'un compte Telegram", ("/api/mcp", "ajouter"): "Ajout d'un serveur d'outils",
    ("/api/mcp", "retirer"): "Retrait d'un serveur d'outils", ("/api/mcp", "confirmer"): "Autorisation d'un outil externe",
    ("/api/mcp", "toujours"): "Autorisation permanente d'un outil externe",
    ("/api/social", "discord_jeton"): "Connexion à Discord", ("/api/social", "instagram_jeton"): "Connexion à Instagram",
    ("/api/social", "discord_oublier"): "Déconnexion de Discord", ("/api/social", "confirmer"): "Publication confirmée par toi",
    ("/api/serveur_mcp", "nouveau_jeton"): "Nouveau jeton d'accès", ("/api/archives", "effacer"): "Effacement des conversations",
    ("/api/souvenirs/effacer", ""): "Effacement de tous les souvenirs", ("/api/souvenir/supprimer", ""): "Oubli d'un souvenir",
    ("/api/evolution", "decider"): "Décision sur une amélioration", ("/api/mission/supprimer", ""): "Suppression d'une mission",
    ("/api/projets", "creer"): "Création d'un projet", ("/api/projets", "retirer"): "Projet retiré de la liste",
    ("/api/recherche", ""): "Connexion à la recherche web",
}
_AUTRES_ROUTES = {"/api/mail": "Mail", "/api/sauvegarde": "Sauvegarde", "/api/telephone": "Téléphone", "/api/profils": "Profils"}
_ACTIONS_NOTEES = re.compile(r"suppr|effac|oubli|retir|revoqu|restaur|export|import|connect|envoy|jumel|appair|bloqu|ajout", re.I)

_QUESTION = re.compile(r"\?\s*$|^\s*(?:quel|quoi|combien|comment|pourquoi|où|qui|est-ce|qu['’]|c['’]est quoi|as-tu|y a-t-il|"
                       r"montre|liste|lis|dis-moi|donne|affiche|explique|résume)", re.I)
_RATE = re.compile(r"^\s*(?:erreur|impossible|échec|je n['’](?:ai|arrive) pas|je ne (?:peux|sais|trouve)|aucun)", re.I)
_NON = re.compile(r"refus|ne reconnais pas|indisponible depuis le téléphone", re.I)


# ---------------------------------------------------------------- fichier
def _chemin() -> str:
    return os.path.join(_core.DOSSIER_DONNEES, FICHIER)


def _charger() -> list:
    global _lignes
    if _lignes is None:
        _lignes = []
        try:
            with open(_chemin(), encoding="utf-8", errors="replace") as f:
                for brut in f:
                    try:
                        d = json.loads(brut)
                        if isinstance(d, dict) and d.get("t"):
                            _lignes.append(d)
                    except ValueError:
                        continue                       # ligne coupée par une extinction brutale
        except FileNotFoundError:
            pass
        except OSError:                                # fichier refusé : relu au prochain appel, jamais réécrit d'ici là
            _core.logger.warning("Journal des actions illisible pour l'instant.")
            _lignes = None
            return []
        _elaguer()
    return _lignes


def _elaguer():
    """Garde 90 jours et 2 000 lignes ; ne réécrit le fichier que s'il y a quelque chose à enlever."""
    global _lignes
    limite = time.time() - MAX_JOURS * 86400
    gardees = [d for d in _lignes if d["t"] >= limite][-MAX_LIGNES:]
    if len(gardees) != len(_lignes):
        _lignes = gardees
        _reecrire()


def _reecrire():
    tmp = _chemin() + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.writelines(json.dumps(d, ensure_ascii=False) + "\n" for d in _lignes)
    os.replace(tmp, _chemin())


def _propre(texte) -> str:
    import happy_diagnostic
    t = re.sub(r"\s+", " ", happy_diagnostic.nettoyer(str(texte or ""))).strip()
    return t if len(t) <= MAX_DETAIL else t[:MAX_DETAIL - 1].rstrip() + "…"


def _canal() -> str:
    lecteur = getattr(_core, "_local_lecteur", None)
    if getattr(lecteur, "distant", False):
        return "telephone"
    return "fond" if getattr(lecteur, "orchestration_role", None) else "pc"


def noter(libelle: str, detail: str = "", statut: str = FAIT, canal: str = "") -> None:
    """Ajoute une ligne. Ne lève jamais : un journal en panne ne doit pas empêcher l'action."""
    try:
        d = {"t": round(time.time(), 1), "quoi": str(libelle)[:80], "detail": _propre(detail), "statut": statut,
             "canal": canal or _canal()}
        with _verrou:
            lignes = _charger()
            lignes.append(d)
            if len(lignes) > MAX_LIGNES + 200:
                _elaguer()
            else:
                with open(_chemin(), "a", encoding="utf-8") as f:
                    f.write(json.dumps(d, ensure_ascii=False) + "\n")
        _core.evenement_interface("journal", ligne=d)
    except Exception:
        _core.logger.exception("Journal des actions indisponible.")


# ---------------------------------------------------------------- les trois entrées
def noter_outil(nom: str, arguments: dict, resultat, ok=True) -> None:
    """Un outil appelé par l'IA. `resultat` : ce que l'outil a répondu ; il ne sert qu'à connaître l'issue."""
    try:
        import happy_registre
        decl = happy_registre.declaration(nom)
        if decl is None:
            import happy_permissions
            if happy_permissions.classify_tool(nom) == "read":
                return
        elif decl[0] == happy_registre.LECTURE:
            return
        texte = str(resultat or "")
        if "EN ATTENTE" in texte[:120] or "NON EXÉCUTÉE" in texte[:120] or (decl and decl[1] == happy_registre.MODULE and ok):
            statut = ATTENTE
        elif _NON.search(texte[:160]):
            statut = REFUSE
        else:
            statut = FAIT if ok and not _RATE.match(texte) else ECHEC
        detail = ""
        if nom not in _SANS_DETAIL:
            detail = next((str(arguments[c]) for c in _CLES_DETAIL if arguments.get(c) not in (None, "")), "")
        noter(LIBELLES.get(nom) or nom.replace("_", " "), detail, statut)
    except Exception:
        _core.logger.exception("Journal : outil %s non noté.", nom)


def noter_reflexe(module: str, demande: str, reponse: str) -> None:
    """Un ordre compris sans IA. Les questions et les réponses d'information ne sont pas des actions."""
    if module == "happy_registre":                     # un « oui » relance l'outil, qui est noté par noter_outil
        import happy_registre
        if happy_registre.est_un_non(demande):
            noter("Action annulée par toi", "", REFUSE)
        return
    domaine = DOMAINES.get(module)
    if not domaine or _QUESTION.search(demande or ""):
        return
    texte = str(reponse or "")
    if re.search(r"\?\s*$|dis « ?oui|dis oui", texte, re.I):
        statut = ATTENTE
    elif _NON.search(texte):
        statut = REFUSE
    else:
        statut = ECHEC if _RATE.match(texte) else FAIT
    noter(domaine, texte, statut)


def noter_api(chemin: str, corps: dict, reponse) -> None:
    """Un bouton de l'interface. Le corps de la demande n'est jamais recopié : il peut contenir une clé."""
    action = str(corps.get("action") or "")
    cle = str(corps.get("cle") or "") if action == "regler" else action
    libelle = SENSIBLES.get((chemin, cle)) or (SENSIBLES.get((chemin, "")) if not action else None)
    if not libelle and chemin in _AUTRES_ROUTES and _ACTIONS_NOTEES.search(action):
        libelle = _AUTRES_ROUTES[chemin]
    if not libelle:
        return
    r = reponse if isinstance(reponse, dict) else {}
    noter(libelle, r.get("message") or "", ECHEC if r.get("ok") is False or r.get("erreur") else FAIT, canal="pc")


# ---------------------------------------------------------------- page et voix
def etat() -> dict:
    with _verrou:
        lignes = list(_charger())
    debut_jour = time.mktime(time.localtime()[:3] + (0, 0, 0, 0, 0, -1))
    return {"lignes": lignes[::-1][:300], "total": len(lignes), "jours": MAX_JOURS,
            "aujourdhui": sum(1 for d in lignes if d["t"] >= debut_jour)}


def regler(cle: str, valeur=None) -> dict:
    if cle == "effacer":
        global _lignes
        with _verrou:
            _lignes = []
            _reecrire()
        return {"ok": True, "message": "Journal effacé."}
    return {"ok": False, "message": "Réglage inconnu."}


_RE_JOURNAL = re.compile(r"\bjournal (?:des|de tes|d['’]) ?actions?\b|\bqu['’]?est[- ]ce que tu as fait aujourd['’]hui\b", re.I)


def traiter_reflexe(t: str, original: str = ""):
    if not _RE_JOURNAL.search(t):
        return None
    e = etat()
    _core.evenement_interface("journal", ouvrir=True)
    if not e["aujourdhui"]:
        return "Je n'ai rien fait de particulier aujourd'hui. Le journal est ouvert à l'écran."
    rates = sum(1 for d in e["lignes"][:e["aujourdhui"]] if d["statut"] == ECHEC)
    if rates:
        return f"Actions notées aujourd'hui : {e['aujourdhui']}, dont {rates} en échec. Le journal est ouvert à l'écran."
    return f"Actions notées aujourd'hui : {e['aujourdhui']}. Le journal est ouvert à l'écran."


def enregistrer(core):
    import sys
    global _core, _lignes
    _core, _lignes = core, None
    core.HOOKS_OUTIL.append(lambda nom, arguments, resultat, ok, ms: noter_outil(nom, arguments, resultat, ok))
    if isinstance(getattr(core, "MODULES", None), list):
        core.MODULES.append(sys.modules[__name__])
