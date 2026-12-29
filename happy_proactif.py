"""
HAPPY — PROACTIVITÉ ET CONSCIENCE DU CONTEXTE
============================================================
HAPPY surveillait déjà la batterie, le disque et les téléchargements.
Ce module lui donne une idée de CE QUE TU FAIS, pour qu'il se comporte
comme un majordome et non comme un répondeur :

  * détection de l'activité (code, navigation, jeu, réunion, vidéo,
    bureautique...) d'après la fenêtre au premier plan ; seuls la
    catégorie et le nom du programme sont conservés (jamais les titres
    de fenêtres, qui peuvent contenir des mails ou des documents) ;
  * alertes ADAPTÉES : en réunion ou en présentation HAPPY se tait, en
    jeu ou en vidéo il ne dit que l'urgent ; le reste est mis de côté et
    résumé dès que tu es de nouveau disponible ;
  * suggestions contextuelles, rares et plafonnées (tâches en attente
    quand tu te mets à coder, pause après une longue partie, il est
    tard...) ;
  * BILAN DE FIN DE JOURNÉE : temps passé par activité, tâches faites et
    restantes, agenda du lendemain -- à la demande, ou tout seul à
    l'heure réglée ("proactif_heure_bilan", 18:30 par défaut) ;
  * un contexte glissé dans le prompt de l'IA : "tu es en train de coder"
    aide à comprendre « corrige ça ».

Réglages (config.json) : proactif_actif, proactif_suggestions,
proactif_bilan, proactif_heure_bilan, proactif_discret.
Données : ~/.happy/activite.json (30 jours, minutes par catégorie).

Branchement : happy.py appelle `enregistrer(core)`. Sans Windows, le
module reste inerte (la détection de fenêtre n'existe pas ailleurs).
"""

import atexit
import datetime
import inspect
import json
import os
import re
import sys
import threading
import time
import unicodedata

import happy_disque

_core = None
_pc = None                        # module happy_pc (détection de fenêtre)
_verrou = threading.RLock()
_arret = threading.Event()
_thread = None

INTERVALLE = 15                   # secondes entre deux relevés de la fenêtre active
SEUIL_INACTIF = 300               # secondes sans clavier/souris => absent
JOURS_CONSERVES = 30
FICHIER = "activite.json"
DELAI_ENTRE_SUGGESTIONS = 45 * 60
DUREE_VIE_DIFFERES = 90 * 60
MAX_DIFFERES = 8

NOMS_CATEGORIES = {
    "code": "programmation", "navigation": "navigation web", "bureautique": "bureautique",
    "communication": "messagerie", "reunion": "réunions", "media": "musique et vidéo",
    "video": "vidéo", "jeu": "jeux", "presentation": "présentation", "autre": "autres usages",
}

_PROCS = {
    "code": {
        "code", "code - insiders", "devenv", "pycharm", "pycharm64", "idea", "idea64",
        "webstorm", "webstorm64", "clion64", "rider64", "goland64", "phpstorm64",
        "datagrip64", "studio64", "sublime_text", "notepad++", "cursor", "windsurf",
        "windowsterminal", "wt", "cmd", "powershell", "pwsh", "githubdesktop", "gitkraken",
        "docker desktop", "postman", "dbeaver", "arduino ide", "unity", "unrealeditor", "godot",
    },
    "navigation": {"chrome", "msedge", "firefox", "brave", "opera", "vivaldi", "arc", "zen"},
    "bureautique": {"winword", "excel", "powerpnt", "onenote", "acrobat", "acrord32", "soffice",
                    "notion", "obsidian", "visio", "mspub", "msaccess"},
    "communication": {"discord", "slack", "telegram", "whatsapp", "signal", "outlook", "olk",
                      "thunderbird", "messenger"},
    "reunion": {"teams", "ms-teams", "zoom", "webex", "webexmta", "skype", "lync", "gotomeeting"},
    "media": {"spotify", "vlc", "wmplayer", "musicbee", "itunes", "foobar2000",
              "potplayermini64", "potplayermini", "mpv", "video.ui", "netflix", "primevideo"},
}
_NAVIGATEURS = _PROCS["navigation"]
_PROCS_JEUX = {
    "cs2", "csgo", "dota2", "r5apex", "overwatch", "eldenring", "gta5", "rdr2", "cyberpunk2077",
    "witcher3", "minecraft", "robloxplayerbeta", "rocketleague", "destiny2", "hogwartslegacy",
    "starfield", "bg3", "bg3_dx11", "helldivers2", "factorio", "terraria", "stardewvalley",
    "hollow knight", "hades", "balatro", "fifa23", "fc24", "fc25", "eurotrucks2", "ats",
}
_PLEIN_ECRAN_NEUTRE = {"mstsc", "vmware", "vmware-vmx", "virtualboxvm", "parsecd", "teamviewer",
                       "anydesk", "citrix", "moonlight"}
_SELF = {"python", "pythonw", "jarvis"}
_ACTIFS_SANS_SAISIE = {"reunion", "presentation", "video", "media"}   # on regarde sans toucher
_RE_MEET = re.compile(r"^meet\s*[-–—]\s*[a-z]{3}-[a-z]{4}-[a-z]{3}|\bzoom meeting\b", re.I)


# ============================================================
# ÉTAT
# ============================================================
_donnees = {"jours": {}}
_etat = {
    "cat": "autre", "proc": "", "depuis": time.time(),
    "serie_cat": None, "serie_debut": time.time(), "inactif_depuis": None,
    "dernier_releve": None, "derniere_sauvegarde": time.time(),
    "derniere_suggestion": 0.0, "dernier_nudge_jeu": 0.0, "dernier_coach": 0.0,
}
_differes = []                    # [(horodatage, texte)]
_silence_jusqua = 0.0             # mode silencieux demandé à la main
_tour = 0


def _norm(texte) -> str:
    s = unicodedata.normalize("NFD", str(texte).lower())
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    return re.sub(r"['’`]", " ", s).strip()


def _log():
    return getattr(_core, "logger", None)


def _cfg(cle, defaut=True):
    return _core.CONFIG.get(cle, defaut)


def _chemin() -> str:
    return os.path.join(_core.DOSSIER_DONNEES, FICHIER)


def _charger():
    global _donnees
    lu = happy_disque.lire_json(_chemin(), {}, dict, en_memoire=True)
    if isinstance(lu.get("jours"), dict):
        _donnees = lu


def _sauver(force=False):
    maintenant = time.time()
    if not force and maintenant - _etat["derniere_sauvegarde"] < 120:
        return
    with _verrou:
        if happy_disque.a_relire(_chemin()):                # illisible au démarrage : les jours du fichier l'emportent
            depuis = _donnees
            _charger()
            _donnees["jours"] = {**depuis["jours"], **_donnees["jours"]}
        limite = (datetime.date.today() - datetime.timedelta(days=JOURS_CONSERVES)).isoformat()
        for jour in [j for j in _donnees["jours"] if j < limite]:
            del _donnees["jours"][jour]
        try:
            _core._ecrire_json_atomique(_chemin(), _donnees)
        except Exception:
            if _log():
                _log().exception("Sauvegarde de l'activité impossible.")
        _etat["derniere_sauvegarde"] = maintenant


def _jour(date=None) -> dict:
    cle = (date or datetime.date.today()).isoformat()
    with _verrou:
        return _donnees["jours"].setdefault(cle, {"cats": {}, "apps": {}, "flags": []})


# ============================================================
# CLASSIFICATION (fonctions pures, testables)
# ============================================================
def classer(proc: str, titre: str = "", plein_ecran: bool = False) -> str:
    """Catégorie d'activité d'après le nom du processus (sans .exe, en
    minuscules), le titre de la fenêtre et son état plein écran."""
    p = _norm(proc)
    t = _norm(titre)
    if p == "powerpnt" and (plein_ecran or t.startswith(("diaporama", "powerpoint slide show",
                                                       "mode presentateur"))):
        return "presentation"
    if p in _NAVIGATEURS and _RE_MEET.search(titre or ""):
        return "reunion"
    if plein_ecran and p not in _PLEIN_ECRAN_NEUTRE:
        if p in _NAVIGATEURS or p in _PROCS["media"]:
            return "video"
        if p in _PROCS["code"] or p in _PROCS["bureautique"] or p in _PROCS["reunion"]:
            pass                                    # un éditeur en F11 reste un éditeur
        else:
            return "jeu"
    if p in _PROCS_JEUX or p.endswith("-win64-shipping") or "minecraft" in t:
        return "jeu"
    for categorie, procs in _PROCS.items():
        if p in procs:
            return categorie
    return "autre"


def niveau_de(categorie: str) -> str:
    """normal (on parle) / discret (urgent seulement) / silence (rien à voix haute)."""
    if categorie in ("reunion", "presentation"):
        return "silence"
    if categorie in ("jeu", "video"):
        return "discret"
    return "normal"


def niveau() -> str:
    """Niveau de discrétion actuel, en tenant compte du mode silencieux
    manuel et du réglage proactif_discret."""
    if _core is None:
        return "normal"
    if time.time() < _silence_jusqua:
        return "silence"
    calme = getattr(getattr(_core, "_consignes", None), "heures_calmes", None)
    if calme is not None and calme():                  # 6.0 : heures calmes (la nuit) : rien à voix haute
        return "silence"
    if not _cfg("proactif_actif") or not _cfg("proactif_discret"):
        return "normal"
    return niveau_de(_etat["cat"])


def duree_parlee(minutes: float) -> str:
    m = int(round(minutes))
    if m < 60:
        return f"{m} minute{'s' if m > 1 else ''}"
    h, reste = divmod(m, 60)
    texte = f"{h} heure{'s' if h > 1 else ''}"
    return texte + (f" {reste}" if reste else "")


# ============================================================
# ALERTES DIFFÉRÉES
# ============================================================
def differer(texte: str, urgent: bool = False):
    """Met un message de côté (appelé par jarvis._alerter)."""
    with _verrou:
        if any(t == texte for _, t in _differes):
            return
        _differes.append((time.time(), texte))
        del _differes[:-MAX_DIFFERES]


def _livrer_differes():
    with _verrou:
        limite = time.time() - DUREE_VIE_DIFFERES
        a_dire = [t for h, t in _differes if h >= limite]
        _differes.clear()
    if not a_dire:
        return
    retenus = a_dire[-3:]
    intro = "Pendant que tu étais occupé" + _core.interpellation() + " : "
    _core.parler(intro + " ".join(retenus))


# ============================================================
# RELEVÉ DE L'ACTIVITÉ
# ============================================================
def _echantillon():
    """(catégorie, processus, titre) ou None si indisponible. 'jarvis' =
    la fenêtre active est HAPPY lui-même (on ne compte pas)."""
    if _pc is None or not getattr(_pc, "WINDOWS", False):
        return None
    info = _pc.fenetre_active_info()
    if not info:
        return None
    titre, proc = info
    stem = _norm(os.path.splitext(proc or "")[0])
    if stem in _SELF or _norm(titre).startswith("jarvis"):
        return "jarvis", stem, titre
    plein = _pc.fenetre_active_plein_ecran()
    categorie = classer(stem, titre, plein)
    if categorie not in _ACTIFS_SANS_SAISIE and _pc.inactivite_secondes() > SEUIL_INACTIF:
        categorie = "inactif"
    return categorie, stem, titre


def _enregistrer_releve(categorie, proc, dt_secondes):
    if categorie in ("jarvis", "inactif") or dt_secondes <= 0:
        return
    jour = _jour()
    minutes = dt_secondes / 60.0
    with _verrou:
        jour["cats"][categorie] = round(jour["cats"].get(categorie, 0.0) + minutes, 3)
        if proc:
            jour["apps"][proc] = round(jour["apps"].get(proc, 0.0) + minutes, 3)


def _mettre_a_jour_serie(categorie, maintenant):
    if categorie == "jarvis":
        return
    if categorie == "inactif":
        if _etat["inactif_depuis"] is None:
            _etat["inactif_depuis"] = maintenant
        elif maintenant - _etat["inactif_depuis"] > 600:     # absent > 10 min : nouvelle série
            _etat["serie_cat"] = None
        return
    _etat["inactif_depuis"] = None
    if categorie != _etat["serie_cat"]:
        _etat["serie_cat"], _etat["serie_debut"] = categorie, maintenant


def minutes_serie() -> float:
    return (time.time() - _etat["serie_debut"]) / 60.0 if _etat["serie_cat"] else 0.0


# ============================================================
# TÂCHES, AGENDA (lecture seule des fichiers de happy_outils)
# ============================================================
def _taches():
    """(faites_aujourd'hui, restantes) depuis taches.json."""
    try:
        with open(os.path.join(_core.DOSSIER_DONNEES, "taches.json"), "r", encoding="utf-8") as f:
            taches = json.load(f)
    except Exception:
        return [], []
    aujourdhui = datetime.date.today().isoformat()
    faites = [t for t in taches if t.get("fait") and str(t.get("fini", "")).startswith(aujourdhui)]
    restantes = [t for t in taches if not t.get("fait")]
    modes = getattr(_core, "_modes", None)
    if modes is not None:                                   # au travail, ce qui presse d'abord
        restantes = modes.trier_taches(restantes)
    return faites, restantes


def _agenda_demain() -> str:
    extras = getattr(_core, "_extras", None)
    if not extras:
        return ""
    try:
        texte = extras.consulter_agenda("demain")
    except Exception:
        return ""
    if texte.startswith("Rien"):
        return "Rien de prévu demain."
    lignes = [l.lstrip("- ").strip() for l in texte.splitlines()[1:] if l.strip()]
    return "Demain : " + " ; ".join(lignes[:4]) + "." if lignes else ""


# ============================================================
# BILAN DE JOURNÉE
# ============================================================
def bilan_de_journee() -> str:
    """Résumé parlé de la journée : activité, tâches, agenda du lendemain."""
    p = _core.interpellation()
    cats = dict(_jour()["cats"])
    total = sum(cats.values())
    parties = []
    if total >= 5:
        principaux = [(c, m) for c, m in sorted(cats.items(), key=lambda x: -x[1])[:4] if m >= 3]
        detail = ", ".join(f"{duree_parlee(m)} de {NOMS_CATEGORIES.get(c, c)}" for c, m in principaux)
        parties.append(f"Bilan de la journée{p}. J'ai relevé environ {duree_parlee(total)} "
                       f"d'activité : {detail}.")
    else:
        parties.append(f"Bilan de la journée{p}. Je n'ai pas relevé beaucoup d'activité aujourd'hui.")
    faites, restantes = _taches()
    if faites:
        parties.append(f"{len(faites)} tâche{'s' if len(faites) > 1 else ''} "
                       f"terminée{'s' if len(faites) > 1 else ''} aujourd'hui.")
    if restantes:
        parties.append(f"Il en reste {len(restantes)}, dont « {restantes[0]['texte']} ».")
    elif faites:
        parties.append("Plus aucune tâche en attente.")
    demain = _agenda_demain()
    if demain:
        parties.append(demain)
    parties.append(_core.replique("fin_bilan"))
    return " ".join(parties)


def activite_du_jour() -> str:
    cats = _jour()["cats"]
    if not cats or sum(cats.values()) < 1:
        return "Je n'ai encore rien relevé aujourd'hui."
    lignes = [f"- {NOMS_CATEGORIES.get(c, c)} : {duree_parlee(m)}"
              for c, m in sorted(cats.items(), key=lambda x: -x[1]) if m >= 1]
    actuel = ""
    if _etat["serie_cat"]:
        actuel = (f"\nEn ce moment : {NOMS_CATEGORIES.get(_etat['cat'], _etat['cat'])} "
                  f"({_etat['proc'] or '?'}).")
    return "Activité du jour :\n" + "\n".join(lignes) + actuel


# ============================================================
# SUGGESTIONS
# ============================================================
def _flag(nom: str) -> bool:
    return nom in _jour()["flags"]


def _poser_flag(nom: str):
    with _verrou:
        if nom not in _jour()["flags"]:
            _jour()["flags"].append(nom)


def _heure_bilan():
    brut = str(_cfg("proactif_heure_bilan", "18:30"))
    m = re.match(r"^\s*(\d{1,2})[:h](\d{2})?\s*$", brut)
    if not m:
        return datetime.time(18, 30)
    try:
        return datetime.time(min(23, int(m[1])), min(59, int(m[2] or 0)))
    except ValueError:
        return datetime.time(18, 30)


def _suggestions(maintenant: float):
    """Une seule suggestion par passage, plafonnée dans le temps."""
    if not _cfg("proactif_actif"):
        return
    ouverture = datetime.datetime.now()

    # --- bilan automatique : dans les 3 heures qui suivent l'heure réglée ---
    if _cfg("proactif_bilan") and not _flag("bilan") and _etat["cat"] not in ("inactif", "jarvis") \
            and not os.environ.get("JARVIS_SANS_BILAN"):          # tests : pas de bilan parlé selon l'heure
        cible = datetime.datetime.combine(ouverture.date(), _heure_bilan())
        if cible <= ouverture <= cible + datetime.timedelta(hours=3):
            if niveau() == "normal":
                _poser_flag("bilan")
                _core.parler(bilan_de_journee())
                return
    if not _cfg("proactif_suggestions") or niveau() != "normal":
        return
    if maintenant - _etat["derniere_suggestion"] < DELAI_ENTRE_SUGGESTIONS:
        return

    categorie, minutes = _etat["cat"], minutes_serie()
    # --- début d'une session de code : les tâches en attente ---
    if categorie == "code" and minutes >= 5 and not _flag("taches"):
        _poser_flag("taches")
        _faites, restantes = _taches()
        if restantes:
            _etat["derniere_suggestion"] = maintenant
            n = len(restantes)
            _core.parler(f"Au passage{_core.interpellation()}, tu as {n} tâche{'s' if n > 1 else ''} "
                         f"en attente, dont « {restantes[0]['texte']} ».")
            return
    # --- tard le soir ---
    if categorie == "code" and ouverture.hour >= 23 and minutes >= 30 and not _flag("tard"):
        _poser_flag("tard")
        _etat["derniere_suggestion"] = maintenant
        _core.parler(_core.replique("code_tard"))


def _nudge_jeu(maintenant: float):
    """Longue partie : une pause est proposée toutes les heures après 2 h.
    Marqué 'urgent' : autorisé en mode discret, jamais en réunion."""
    if not _cfg("proactif_actif") or not _cfg("proactif_suggestions"):
        return
    if _etat["cat"] != "jeu" or niveau() == "silence":
        return
    minutes = minutes_serie()
    if minutes >= 120 and maintenant - _etat["dernier_nudge_jeu"] >= 3600:
        _etat["dernier_nudge_jeu"] = maintenant
        _core.parler(_core.replique("pause_jeu", heures=duree_parlee(minutes)))


# ============================================================
# MODE COACH : il te relance sur tes tâches (idée virale « l'assistant qui te pousse à faire la vaisselle »)
# ============================================================
COACH = {   # {tache}, {n}, {qui} ; choisies selon le niveau d'humour
    "sobre": ["Petit rappel{qui} : la tâche « {tache} » attend toujours.",
              "Tu as {n} tâche{s} en attente, dont « {tache} »."],
    "pince-sans-rire": ["Je me permets{qui} : « {tache} » ne va pas se faire toute seule. J'ai vérifié.",
                        "« {tache} » attend toujours. Avec une patience admirable, je dois dire.",
                        "Simple observation{qui} : {n} tâche{s} en attente. Dont « {tache} », pour ne citer qu'elle."],
    "sarcastique": ["Toujours pas fait « {tache} »{qui} ? Je note, je note.",
                    "« {tache} »… Je dis ça, je dis rien. Enfin si, je le dis.",
                    "{n} tâche{s} en attente. Mais je suis sûr que cette pause était indispensable."],
    "tres-sarcastique": ["« {tache} ». Ça te dit quelque chose{qui} ? Moi oui, je la vois depuis un moment.",
                         "À ce rythme, « {tache} » sera faite pour la prochaine décennie. Optimiste, je sais.",
                         "{n} tâche{s} en attente. Rassure-moi : c'est une stratégie ?"],
}
DISTRACTIONS = ("jeu", "video", "media", "navigation")


# ============================================================
# ÉCRAN PROACTIF : une fenêtre d'erreur apparaît -> HAPPY propose de regarder (rien n'est capturé sans « oui »)
# ============================================================
_RE_FENETRE_ERREUR = re.compile(r"\b(?:erreur|error|exception|traceback|fatal|plantage|crash|"
                                r"a cesse de fonctionner|has stopped working|ne repond pas|not responding|"
                                r"echec de|failed to|impossible de (?:demarrer|lancer|charger|trouver))\b")
_PROCS_ERREUR = {"werfault", "werfaultsecure"}
_CATEGORIES_SANS_OFFRE = ("navigation", "code", "media", "video", "jeu", "bureautique", "reunion", "presentation",
                          "communication", "jarvis", "inactif")
_offre = {}                       # {"t", "titre"} : proposition de regarder en attente d'un « oui »
_offres_faites = {}               # titre -> horodatage (pas deux fois la même fenêtre dans l'heure)
_RE_OUI = re.compile(r"^(?:oui|ouais|vas[- ]y|regarde|d'accord|d accord|ok|okay|je veux bien|volontiers|stp|s'il te plait)\b")
_RE_NON = re.compile(r"^(?:non|pas maintenant|laisse|c'est bon|ca va|ça va|plus tard)\b")


def fenetre_erreur(categorie: str, proc: str, titre: str) -> bool:
    """Une fenêtre d'erreur d'une application (pas un onglet de navigateur ni un fichier ouvert dans un éditeur)."""
    if _norm(proc) in _PROCS_ERREUR:
        return True
    return categorie not in _CATEGORIES_SANS_OFFRE and bool(_RE_FENETRE_ERREUR.search(_norm(titre or "")))


def _ecran_proactif(categorie: str, proc: str, titre: str, maintenant: float):
    if not _cfg("proactif_ecran", True) or not _cfg("vision_ecran_active", True) or niveau() != "normal":
        return
    if not fenetre_erreur(categorie, proc, titre):
        return
    cle = _norm(titre)[:80]
    if maintenant - _offres_faites.get(cle, 0) < 3600:
        return
    _offres_faites[cle] = maintenant
    _offre.update(t=maintenant, titre=(titre or "")[:60])
    _core.parler(f"Je vois une fenêtre d'erreur{_core.interpellation()} : « {(titre or '')[:50]} ». Tu veux que je regarde ?")


def repondre_offre(t: str):
    """« oui » dans les 2 minutes qui suivent la proposition : HAPPY regarde l'écran et explique l'erreur."""
    if not _offre or time.time() - _offre.get("t", 0) > 120:
        _offre.clear()
        return None
    n = _norm(t).strip(" .!?")
    if _RE_NON.match(n):
        _offre.clear()
        return "Très bien, je n'y touche pas."
    if not _RE_OUI.match(n):
        return None
    titre = _offre.get("titre", "")
    _offre.clear()
    regarder = _core.OUTILS_DISPONIBLES.get("regarder_ecran")
    if not regarder:
        return "Je ne peux pas regarder l'écran : la vision est indisponible."
    texte = regarder(question=f"Une fenêtre d'erreur est ouverte (« {titre} »). Lis le message d'erreur, explique "
                              "simplement ce qu'il veut dire et propose la solution la plus probable, en 3 phrases au plus.")
    return re.sub(r"\s*\(Contenu issu de l'écran[^)]*\)\s*$", "", str(texte or "")).strip()


def _coach(maintenant: float, heure: int = None):
    """Une relance de temps en temps, si des tâches attendent : plus vite quand tu es sur un jeu, une
    vidéo ou en train de surfer depuis 30 minutes ; jamais en réunion, la nuit, ni en mode silencieux."""
    if not _cfg("personnalite_coach", False) or niveau() == "silence":
        return                          # comme la suggestion de pause en jeu : discret oui, silence non
    h = datetime.datetime.now().hour if heure is None else heure
    if not 9 <= h < 22 or _etat["cat"] in ("inactif", "jarvis", "reunion", "presentation"):
        return
    try:
        intervalle = max(20, int(_cfg("coach_intervalle_min", 90))) * 60
    except (TypeError, ValueError):
        intervalle = 90 * 60
    distrait = _etat["cat"] in DISTRACTIONS and minutes_serie() >= 30
    if maintenant - _etat["dernier_coach"] < (intervalle // 2 if distrait else intervalle):
        return
    _faites, restantes = _taches()
    if not restantes:
        return
    _etat["dernier_coach"] = maintenant
    _core.parler(phrase_coach(restantes))


def phrase_coach(restantes: list, tirage: int = None) -> str:
    humour = _core.humour_actuel() if hasattr(_core, "humour_actuel") else "pince-sans-rire"
    choix = COACH.get(humour, COACH["pince-sans-rire"])
    i = (int(time.time() // 60) if tirage is None else tirage) % len(choix)
    plus_ancienne = min(restantes, key=lambda t: str(t.get("cree", t.get("date", "")))) if restantes else {}
    n = len(restantes)
    return choix[i].format(tache=plus_ancienne.get("texte", "ta tâche"), n=n, s="s" if n > 1 else "",
                           qui=_core.interpellation() if hasattr(_core, "interpellation") else "")


NIVEAUX_HUMOUR = ("sobre", "pince-sans-rire", "sarcastique", "tres-sarcastique")


def regler_personnalite(humour=None, coach=None, plus=None) -> str:
    """Niveau d'humour (sobre, pince-sans-rire, sarcastique, tres-sarcastique) ; plus=True/False le monte ou
    le baisse d'un cran ; coach=True/False active le mode coach."""
    changements = []
    actuel = _core.humour_actuel() if hasattr(_core, "humour_actuel") else "pince-sans-rire"
    if plus is not None and _booleen(plus) is not None:
        i = NIVEAUX_HUMOUR.index(actuel) + (1 if _booleen(plus) else -1)
        humour = NIVEAUX_HUMOUR[max(0, min(len(NIVEAUX_HUMOUR) - 1, i))]
    if humour:
        h = _norm(str(humour)).replace(" ", "-").replace("tres-", "tres-")
        h = {"normal": "pince-sans-rire", "serieux": "sobre", "tres-sarcastique": "tres-sarcastique"}.get(h, h)
        if h not in NIVEAUX_HUMOUR:
            return "Niveaux d'humour possibles : sobre, pince-sans-rire, sarcastique, très sarcastique."
        _core.CONFIG["personnalite_humour"] = h
        changements.append({"sobre": "je reste sobre", "pince-sans-rire": "humour pince-sans-rire",
                            "sarcastique": "plus sarcastique", "tres-sarcastique": "très sarcastique"}[h])
    if coach is not None and _booleen(coach) is not None:
        _core.CONFIG["personnalite_coach"] = _booleen(coach)
        changements.append("mode coach " + ("activé : je te relancerai sur tes tâches" if _booleen(coach) else "désactivé"))
    if not changements:
        return f"Humour actuel : {actuel.replace('-', ' ')} ; mode coach {'activé' if _cfg('personnalite_coach', False) else 'désactivé'}."
    _core.sauvegarder_config()
    return "C'est noté : " + ", ".join(changements) + "."


def etat() -> dict:
    """Réglages › Général › Personnalité."""
    return {"humour": _core.humour_actuel() if hasattr(_core, "humour_actuel") else "pince-sans-rire",
            "coach": bool(_cfg("personnalite_coach", False)),
            "intervalle": int(_cfg("coach_intervalle_min", 90) or 90)}


def regler(cle: str, valeur) -> dict:
    if cle == "humour":
        regler_personnalite(humour=valeur)
    elif cle == "coach":
        regler_personnalite(coach=bool(valeur))
    elif cle == "intervalle":
        _core.CONFIG["coach_intervalle_min"] = max(20, min(480, int(valeur or 90)))
        _core.sauvegarder_config()
    return etat()


# ============================================================
# BOUCLE PRINCIPALE
# ============================================================
def _cycle():
    if not _cfg("proactif_actif"):
        return
    resultat = _echantillon()
    maintenant = time.time()
    if resultat is not None:
        categorie, proc, _titre = resultat
        dernier = _etat["dernier_releve"]
        dt = min(maintenant - dernier, 2 * INTERVALLE) if dernier else 0
        _etat["dernier_releve"] = maintenant
        _enregistrer_releve(categorie, proc, dt)
        _mettre_a_jour_serie(categorie, maintenant)
        if categorie not in ("jarvis", "inactif"):
            if categorie != _etat["cat"]:
                _etat["depuis"] = maintenant
            _etat["cat"], _etat["proc"] = categorie, proc
        try:
            _ecran_proactif(categorie, proc, _titre, maintenant)
        except Exception:
            if _log():
                _log().exception("Écran proactif en échec")
    if niveau() == "normal" and _differes:
        _livrer_differes()
    _suggestions(maintenant)
    _nudge_jeu(maintenant)
    _coach(maintenant)
    _sauver()


def _boucle():
    _arret.wait(20)                    # laisse l'application finir de démarrer
    while not _arret.is_set():
        try:
            _cycle()
        except Exception:
            if _log():
                _log().exception("Erreur dans la boucle de proactivité")
        _arret.wait(INTERVALLE)


# ============================================================
# OUTILS DE L'IA
# ============================================================
def _booleen(valeur):
    if valeur is None or valeur == "":
        return None
    if isinstance(valeur, str):
        return valeur.strip().lower() in ("true", "vrai", "oui", "1", "on", "actif", "active")
    return bool(valeur)


def mode_silencieux(minutes=60) -> str:
    """Coupe les alertes vocales pendant X minutes (0 = reprendre)."""
    global _silence_jusqua
    try:
        m = float(str(minutes).replace(",", "."))
    except (TypeError, ValueError):
        m = 60.0
    if m <= 0:
        _silence_jusqua = 0.0
        return "Très bien, je reprends les alertes normalement."
    m = min(m, 12 * 60)
    _silence_jusqua = time.time() + m * 60
    return (f"Compris, je me fais discret pendant {duree_parlee(m)}. "
            "Ce qui ne peut pas attendre s'affichera, sans voix.")


def regler_proactivite(suggestions=None, bilan=None, discret=None, heure_bilan=None) -> str:
    """Active / désactive suggestions, bilan automatique, mode discret
    (jeu / réunion), et règle l'heure du bilan (ex: '18:30')."""
    changements = []
    for cle, valeur, nom in (("proactif_suggestions", _booleen(suggestions), "suggestions"),
                             ("proactif_bilan", _booleen(bilan), "bilan automatique"),
                             ("proactif_discret", _booleen(discret), "mode discret")):
        if valeur is not None:
            _core.CONFIG[cle] = valeur
            changements.append(f"{nom} {'activé' if valeur else 'désactivé'}")
    if heure_bilan:
        if not re.match(r"^\s*\d{1,2}[:h]\d{0,2}\s*$", str(heure_bilan)):
            return "Je n'ai pas compris l'heure du bilan. Exemple : 18:30."
        _core.CONFIG["proactif_heure_bilan"] = str(heure_bilan).replace("h", ":").strip()
        if _core.CONFIG["proactif_heure_bilan"].endswith(":"):
            _core.CONFIG["proactif_heure_bilan"] += "00"
        changements.append(f"bilan à {_core.CONFIG['proactif_heure_bilan']}")
    if not changements:
        return "Rien à modifier."
    _core.sauvegarder_config()
    return "C'est réglé : " + ", ".join(changements) + "."


def contexte(question: str = "") -> str:
    """Ajouté au prompt vocal : ce que fait l'utilisateur en ce moment."""
    if _core is None or not _cfg("proactif_actif") or _etat["serie_cat"] is None:
        return ""
    cat = _etat["cat"]
    if cat in ("autre", "inactif", "jarvis"):
        return ""
    return (f" Contexte : l'utilisateur est actuellement sur {NOMS_CATEGORIES.get(cat, cat)} "
            f"({_etat['proc']}) depuis {duree_parlee(minutes_serie())}. "
            "Sers-t'en seulement si cela éclaire sa demande.")


# ============================================================
# RÉFLEXES LOCAUX
# ============================================================
_RE_BILAN = re.compile(r"\bbilan\b.{0,25}\b(?:journ[ée]e|jour|soir)\b|\bfais(?:[- ]moi)? le bilan\b|"
                       r"\bmon bilan\b|\br[ée]sum[ée] de ma journ[ée]e\b")
_RE_ACTIVITE = re.compile(r"\bqu'est[- ]ce que j'ai fait (?:aujourd'hui|aujourd hui)\b|"
                          r"\bcombien de temps (?:j'ai|ai[- ]je) (?:pass[ée]|travaill[ée]|cod[ée])\b|"
                          r"\bmon activit[ée]\b")
_RE_HUMOUR = re.compile(r"\b(?:sois|deviens|fais) (?:un peu |encore )?(?:plus|moins) (?:sarcastique|ironique|drole|marrant)\b|"
                        r"\b(?:arrete|stop) (?:le|ton|avec le) sarcasme\b")
_RE_COACH = re.compile(r"\b(?:active|desactive|arrete|coupe|enleve|lance|mets)(?: le)? mode coach\b|\bmode coach (?:active|desactive|on|off)\b")
_RE_SILENCE = re.compile(r"\bne me d[ée]range (?:plus|pas)\b|\bmode (?:silencieux|discret|ne pas d[ée]ranger)\b|"
                         r"\bsois discret\b")
_RE_FIN_SILENCE = re.compile(r"\b(?:fin du mode (?:silencieux|discret)|tu peux me reparler|"
                             r"reprends les alertes|sors du mode (?:silencieux|discret)|"
                             r"(?:d[ée]sactive|arr[êe]te|coupe|enl[èe]ve|annule|quitte|stoppe?) (?:le )?mode (?:silencieux|discret))\b")
_RE_DUREE = re.compile(r"(\d+(?:[.,]\d+)?)\s*(heures?|h|minutes?|min)\b")
_RE_SUGGESTIONS = re.compile(r"\b(d[ée]sactive|coupe|arr[êe]te|active|remets?)\s+les\s+suggestions\b")
_RE_BILAN_AUTO = re.compile(r"\b(d[ée]sactive|coupe|arr[êe]te|active|remets?)\s+le\s+bilan(?:\s+automatique)?\b")


def nouveau_tour():
    global _tour
    _tour += 1


def traiter_reflexe(t: str, original: str = ""):
    reponse = repondre_offre(original or t)
    if reponse:
        return reponse
    if _RE_FIN_SILENCE.search(t):
        modes = getattr(_core, "_modes", None)               # « sors du mode silencieux » : le mode de vie Silence, s'il est en cours
        return None if modes is not None and modes.actuel() == "silence" and "silencieux" in t else mode_silencieux(0)
    if _RE_SILENCE.search(t):
        m = _RE_DUREE.search(t)
        minutes = 60
        if m:
            minutes = float(m[1].replace(",", ".")) * (60 if m[2].startswith("h") else 1)
        return mode_silencieux(minutes)
    m = _RE_HUMOUR.search(_norm(t))
    if m:
        if re.search(r"arrete|stop", m.group(0)):
            return regler_personnalite(humour="pince-sans-rire")
        return regler_personnalite(plus=not re.search(r"moins|calme", m.group(0)))
    m = _RE_COACH.search(_norm(t))
    if m:
        return regler_personnalite(coach=not re.search(r"desactive|arrete|stop|coupe|enleve", m.group(0)))
    m = _RE_SUGGESTIONS.search(t)
    if m:
        return regler_proactivite(suggestions=m[1] in ("active", "remets", "remet"))
    m = _RE_BILAN_AUTO.search(t)
    if m:
        return regler_proactivite(bilan=m[1] in ("active", "remets", "remet"))
    if _RE_BILAN.search(t) and "semaine" not in t:            # (« bilan de ma semaine » : happy_bilan)
        return bilan_de_journee()
    if _RE_ACTIVITE.search(t):
        return activite_du_jour()
    return None


# ============================================================
# BRANCHEMENT SUR happy.py
# ============================================================
def _schema(nom, description, props=None, requis=()):
    return {"type": "function", "function": {
        "name": nom, "description": description,
        "parameters": {"type": "object", "properties": props or {}, "required": list(requis)}}}


_S, _N, _B = "string", "number", "boolean"
_DEFINITIONS = [
    (bilan_de_journee,
     "Bilan de la journée : temps passé par activité, tâches terminées et restantes, agenda de demain.",
     None, []),
    (activite_du_jour, "Dit combien de temps l'utilisateur a passé aujourd'hui par activité (code, web, jeux...).",
     None, []),
    (mode_silencieux,
     "Coupe les alertes vocales pendant un temps donné (réunion, concentration). 0 = les reprendre.",
     {"minutes": {"type": _N, "description": "Durée en minutes (0 pour reprendre)."}}, []),
    (regler_personnalite,
     "Règle la personnalité de HAPPY : niveau d'humour (sobre, pince-sans-rire, sarcastique, tres-sarcastique), "
     "ou d'un cran (plus=true/false), et le mode coach qui relance sur les tâches en attente.",
     {"humour": {"type": _S, "enum": list(NIVEAUX_HUMOUR), "description": "Niveau d'humour."},
      "plus": {"type": _B, "description": "true = un cran plus sarcastique, false = un cran moins."},
      "coach": {"type": _B, "description": "Activer / désactiver le mode coach."}}, []),
    (regler_proactivite,
     "Règle les comportements proactifs : suggestions, bilan automatique du soir, mode discret "
     "(jeu / réunion), heure du bilan.",
     {"suggestions": {"type": _B, "description": "Activer / désactiver les suggestions."},
      "bilan": {"type": _B, "description": "Activer / désactiver le bilan automatique."},
      "discret": {"type": _B, "description": "Se taire en réunion, rester discret en jeu."},
      "heure_bilan": {"type": _S, "description": "Heure du bilan, ex: '18:30'."}}, []),
]


def _tolerant(fonction):
    acceptes = set(inspect.signature(fonction).parameters)

    def appel(**kwargs):
        return fonction(**{k: v for k, v in kwargs.items() if k in acceptes})
    return appel


def enregistrer(core):
    """Branche l'outil, charge l'historique et lance le relevé d'activité."""
    global _core, _pc, _thread
    _core = core
    try:
        import happy_pc as pc
        _pc = pc
    except Exception:
        _pc = None
    deja = {t["function"]["name"] for t in core.TOOLS}
    for fonction, description, props, requis in _DEFINITIONS:
        nom = fonction.__name__
        core.OUTILS_DISPONIBLES[nom] = _tolerant(fonction)
        if nom not in deja:
            core.TOOLS.append(_schema(nom, description, props, requis))
    core.CONTEXTES_VOIX.append(contexte)
    core.MODULES.append(sys.modules[__name__])
    if isinstance(getattr(core, "GROUPES_OUTILS_MODULES", None), list):
        core.GROUPES_OUTILS_MODULES.append((r"sarcas|humour|ironi|personnalit|coach|dr[ôo]le|blague", {"regler_personnalite"}))
    _charger()
    atexit.register(lambda: _sauver(force=True))
    # Pendant les tests, rien ne part tout seul selon l'heure (bilan du soir, suggestions) : ils appellent les fonctions.
    if not os.environ.get("JARVIS_TEST") and (_thread is None or not _thread.is_alive()):
        _arret.clear()
        _thread = threading.Thread(target=_boucle, daemon=True, name="jarvis-proactif")
        _thread.start()
