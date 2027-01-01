"""
H.A.P.P.Y. -- MODES DE VIE
==========================
Un mode règle HAPPY d'un coup, selon le moment de ta journée. Chacun a son allure (couleurs, caractères, sons et passages :
web/modes.js et web/modes.css, les mêmes pour le PC et le téléphone ; écran d'accueil : web/coque.css et web/m/m-hud.css)
et ses réglages de départ :

                     parle   propose    volume   luminosité   notifications   réponses        tâches mises en avant
    Perso            HAPPY tel que tu l'as réglé (le mode habituel)
    Travail          oui     oui        80 %     100 %        importantes     courtes         les 3 qui pressent
    Concentration    non     non        50 %     90 %         urgentes        très courtes    une seule
    Silence          non     (le tien)  40 %     90 %         importantes     courtes         aucune
    Nuit             non     non        30 %     70 %         urgentes        très courtes    celles de demain

Tout se change mode par mode dans Réglages › Modes, et « Réglages d'origine » efface tes changements.

« Passe en mode nuit », « mode concentration pendant 50 minutes », « arrête le mode concentration »,
« reviens en mode normal », « quel mode ? »… marchent à la voix comme à l'écrit ; la nouvelle
interface a aussi un sélecteur, et le geste 🤟 devant la webcam passe au mode suivant (happy_gestes).
Si une routine porte le nom d'un mode, « mode travail » fait les deux (happy_routines).

Nuit automatique (« active la nuit automatique ») : pendant tes heures calmes (23:00 -> 07:00 par
défaut, réglables dans Mémoire › Mes consignes), HAPPY passe en mode Nuit, puis revient le matin au
mode d'avant. Si tu changes de mode toi-même pendant la nuit, il ne te contredit pas.

Les minuteurs, réveils et rappels de l'agenda sonnent dans tous les modes. Le micro n'est jamais
touché : tu peux toujours parler à HAPPY. En quittant le mode Perso, HAPPY note tes réglages ;
en y revenant, il les remet exactement comme avant. Un mode n'assouplit jamais une confirmation.

Le dernier mode est gardé : HAPPY redémarre dedans, avec le temps qui restait s'il était limité.
"""
import datetime
import os
import re
import threading
import time
import unicodedata

_core = None
_verrou = threading.RLock()
_verrou_pc = threading.Lock()
_minuterie = {"arret": None, "fin": 0.0, "duree": 0, "retour": "perso"}      # fin (heure), durée totale (secondes)
_de_cote = {"n": 0}                 # notifications mises de côté depuis le début du mode

# Leviers : ce qu'un mode peut régler dans HAPPY. Chaque mode part de tes réglages « Perso » et n'écrase que les siens.
#   voix                  : HAPPY parle (False = il répond par écrit)
#   discret               : pas d'alertes vocales spontanées (mode silencieux des alertes)
#   proactif_actif        : HAPPY propose des choses de lui-même
#   conversation_continue : HAPPY reste à l'écoute quelques secondes après sa réponse
#
# suggestions : idées de commandes sous la conversation (absent : les habituelles, happy_serveur.SUGGESTIONS)
# taches      : combien l'écran d'accueil en met en avant (voir en_avant)
#
# Valeurs : ce qui n'a pas de réglage habituel à remettre en place, il suffit de quitter le mode.
#   volume, luminosite    : en % de d'habitude (voix et sons de HAPPY, éclat de ses fenêtres ; le PC aussi si tu le demandes)
#   notifications         : toutes, importantes (sans les simples informations), urgentes (minuteurs, rappels, batterie vide)
#   detail                : longueur des réponses
#   couleur, police       : « mode » (celles du mode) ou « mienne » (ton thème, tes caractères) ; couleur accepte aussi un thème
#   sons                  : petits sons de l'interface (les minuteurs sonnent quand même)
MODES = {
    "perso": {"nom": "Perso", "icone": "◉", "reglages": {},
              "valeurs": {"volume": 100, "luminosite": 100, "notifications": "toutes", "detail": "normal",
                          "couleur": "mienne", "police": "mienne", "sons": True},
              "taches": 0,
              "description": "HAPPY tel que tu l'as réglé.",
              "contexte": ""},
    "travail": {"nom": "Travail", "icone": "▣",
                "reglages": {"voix": True, "discret": False, "proactif_actif": True, "conversation_continue": True},
                "valeurs": {"volume": 80, "luminosite": 100, "notifications": "importantes", "detail": "court",
                            "couleur": "mode", "police": "mode", "sons": True},
                "taches": 3, "suggestions": ["Mes tâches", "Mon agenda", "Mes mails non lus", "Regarde mon écran"],
                "description": "Réponses brèves et concrètes, suggestions utiles, pas de bavardage.",
                "contexte": "MODE TRAVAIL : ton professionnel et concret ; va droit au but, propose la prochaine action utile, "
                            "pas de digression ni de plaisanterie. Si tu parles de ses tâches, commence par celles en retard "
                            "et les priorités hautes."},
    "concentration": {"nom": "Concentration", "icone": "◎",
                      "reglages": {"voix": False, "discret": True, "proactif_actif": False, "conversation_continue": False},
                      "valeurs": {"volume": 50, "luminosite": 90, "notifications": "urgentes", "detail": "tres_court",
                                  "couleur": "mode", "police": "mode", "sons": True},
                      "taches": 1, "suggestions": [],
                      "description": "Je me tais, je réponds par écrit et je ne propose rien.",
                      "contexte": "MODE CONCENTRATION : l'utilisateur se concentre. Donne uniquement ce qui est demandé ; "
                                  "ne propose rien d'autre, ne pose pas de question. Si tu parles de ses tâches, n'en cite "
                                  "qu'une : la plus importante."},
    "silence": {"nom": "Silence", "icone": "◌",
                "reglages": {"voix": False, "discret": True},
                "valeurs": {"volume": 40, "luminosite": 90, "notifications": "importantes", "detail": "court",
                            "couleur": "mode", "police": "mode", "sons": False},
                "taches": 0,
                "description": "Je réponds par écrit, sans alertes vocales.",
                "contexte": "MODE SILENCE : l'utilisateur lit tes réponses et ne les entend pas ; il ne peut sans doute pas parler."},
    "nuit": {"nom": "Nuit", "icone": "☾",
             "reglages": {"voix": False, "discret": True, "proactif_actif": False, "conversation_continue": False},
             "valeurs": {"volume": 30, "luminosite": 70, "notifications": "urgentes", "detail": "tres_court",
                         "couleur": "mode", "police": "mode", "sons": False},
             "taches": 3, "suggestions": ["Mon agenda de demain", "Réveille-moi à 7h"],
             "description": "Tout est calme : réponses écrites, aucune alerte, écran assombri.",
             "contexte": "MODE NUIT : il est tard. Reste calme, sans relance ni suggestion. Si tu parles de ses tâches, "
                         "ne cite que celles de demain."},
}
ORDRE = ("perso", "travail", "concentration", "silence", "nuit")
NOTIFICATIONS = ("toutes", "importantes", "urgentes")
DUREE_MAX = 12 * 60                 # minutes
DETAIL = {
    "tres_court": "Réponses très courtes : une phrase, deux au plus, sauf s'il demande un texte long.",
    "court": "Réponses courtes : deux ou trois phrases, sauf s'il demande un texte long.",
    "normal": "",
    "detaille": "Réponses détaillées : explique le pourquoi et donne un exemple quand il aide.",
}


# ------------------------------------------------------------------ leviers
def _proactif():
    return getattr(_core, "_proactif", None)


def _lire(levier: str):
    ext = (getattr(_core, "leviers_modes", None) or {}).get(levier)
    if ext:
        try:
            return bool(ext[0]())
        except Exception:
            _core.logger.exception("Mode : lecture du réglage « %s » impossible.", levier)
    if levier == "discret":
        p = _proactif()
        return bool(p and getattr(p, "_silence_jusqua", 0) > time.time())
    if levier == "voix":
        return not (hasattr(_core, "VOIX_COUPEE") and _core.VOIX_COUPEE.is_set())
    return bool(_core.CONFIG.get(levier, True))


def _ecrire(levier: str, valeur: bool):
    ext = (getattr(_core, "leviers_modes", None) or {}).get(levier)
    if ext:
        try:
            ext[1](bool(valeur))
            return
        except Exception:
            _core.logger.exception("Mode : réglage « %s » impossible.", levier)
            return
    if levier == "discret":
        p = _proactif()
        if p is not None:
            p.mode_silencieux(12 * 60 if valeur else 0)
    elif levier == "voix":
        if hasattr(_core, "VOIX_COUPEE"):
            (_core.VOIX_COUPEE.clear if valeur else _core.VOIX_COUPEE.set)()
    elif levier in ("proactif_actif", "conversation_continue"):
        _core.CONFIG[levier] = bool(valeur)


LEVIERS = ("voix", "discret", "proactif_actif", "conversation_continue")


def _instantane() -> dict:
    return {l: _lire(l) for l in LEVIERS}


# ------------------------------------------------------------------ réglages de chaque mode (Réglages › Modes)
def _pourcent(mini):
    def lire(v):
        n = int(round(float(v)))
        return n if mini <= n <= 100 else None
    return lire


def _parmi(*choix):
    return lambda v: v if v in choix else None


def _oui_non(v):
    return v if isinstance(v, bool) else None


REGLABLES = {
    "volume": _pourcent(0), "luminosite": _pourcent(60), "notifications": _parmi(*NOTIFICATIONS), "detail": _parmi(*DETAIL),
    "couleur": lambda v: v if isinstance(v, str) and re.fullmatch(r"[a-z0-9]{2,20}|perso:[\w-]{1,40}", v) else None,
    "police": _parmi("mode", "mienne"), "sons": _oui_non,
    "voix": _oui_non, "proactif_actif": _oui_non,             # leviers : pas pour Perso, ce sont tes réglages habituels
}
_PAS_PERSO = ("voix", "proactif_actif", "couleur", "police")


def _changes(mode: str) -> dict:
    tous = _core.CONFIG.get("modes_reglages") if _core else None
    r = tous.get(mode) if isinstance(tous, dict) else None
    return {k: v for k, v in r.items() if k in REGLABLES} if isinstance(r, dict) else {}


def _leviers_de(mode: str) -> dict:
    return {**MODES[mode]["reglages"], **{k: v for k, v in _changes(mode).items() if k in LEVIERS}}


def valeurs(mode: str = None) -> dict:
    """Les réglages d'un mode, tes changements compris (sans les leviers)."""
    mode = mode or actuel()
    return {**MODES[mode]["valeurs"], **{k: v for k, v in _changes(mode).items() if k not in LEVIERS}}


def regler(mode: str, cle: str, valeur) -> dict:
    """Change un réglage d'un mode ; appliqué tout de suite si c'est le mode en cours."""
    mode, cle = str(mode or ""), str(cle or "")
    if mode not in MODES or cle not in REGLABLES or (mode == "perso" and cle in _PAS_PERSO):
        return {"ok": False, "message": "Réglage de mode inconnu.", **etat()}
    try:
        v = REGLABLES[cle](valeur)
    except (TypeError, ValueError):
        v = None
    if v is None:
        return {"ok": False, "message": "Valeur refusée.", **etat()}
    with _verrou:
        r = _changes(mode)
        if v == {**MODES[mode]["valeurs"], **MODES[mode]["reglages"]}.get(cle):
            r.pop(cle, None)
        else:
            r[cle] = v
        _garder(mode, r)
    return _apres_reglage(mode)


def remettre_origine(mode: str) -> dict:
    if mode not in MODES:
        return {"ok": False, "message": f"Mode inconnu : {mode}.", **etat()}
    with _verrou:
        _garder(mode, {})
    return {**_apres_reglage(mode), "message": f"Mode {MODES[mode]['nom']} : réglages d'origine remis."}


def _garder(mode: str, reglages: dict):
    tous = dict(_core.CONFIG.get("modes_reglages") or {})
    if reglages:
        tous[mode] = reglages
    else:
        tous.pop(mode, None)
    _core.CONFIG["modes_reglages"] = tous


def _apres_reglage(mode: str) -> dict:
    if mode == actuel():
        _appliquer(mode)
    _core.sauvegarder_config()
    e = etat()
    _publier(e)
    return {"ok": True, **e}


# ------------------------------------------------------------------ le PC suit aussi (option, coupée au départ)
def _reglages_du_pc() -> dict:
    import happy_pc as pc
    return {"volume": (pc.volume_lire, lambda n: pc.regler_volume("regler", n)),
            "luminosite": (pc.luminosite_lire, lambda n: pc.regler_luminosite(n))}


def _suivre_pc():
    """Volume et luminosité du PC, en proportion de ce qu'ils étaient ; remis en place en revenant en Perso.
    Si tu les as changés toi-même entre-temps, c'est ta valeur qui compte : elle reste."""
    with _verrou_pc:
        mode, v = actuel(), valeurs()
        garde = {k: dict(g) for k, g in (_core.CONFIG.get("modes_pc_avant") or {}).items() if isinstance(g, dict)}
        suivre = bool(_core.CONFIG.get("modes_pc")) and mode != "perso"
        if not suivre and not garde:
            return
        suivis = set(garde)
        for nom, (lire, ecrire) in _reglages_du_pc().items():
            try:
                reel, g = lire(), garde.get(nom)
                if reel is None or (g and abs(reel - g["pose"]) > 3):
                    garde.pop(nom, None)
                    if reel is None or not suivre:
                        continue
                    g = None
                if suivre:
                    avant = g["avant"] if g else reel
                    if round(avant * v[nom] / 100) != reel:
                        ecrire(round(avant * v[nom] / 100))
                    pose = lire()
                    garde[nom] = {"avant": avant, "pose": reel if pose is None else pose}
                elif g:
                    ecrire(g["avant"])
            except Exception:
                _core.logger.exception("Mode : réglage du PC impossible (%s).", nom)
        if suivre:
            _core.CONFIG["modes_pc_avant"] = garde
        else:
            _core.CONFIG.pop("modes_pc_avant", None)
        _core.sauvegarder_config()
    if suivre and set(garde) != suivis:
        _publier(etat())                    # ce que le PC fait lui-même, les pages ne le font plus (voir effectives)


def _en_fond(f):
    if os.environ.get("JARVIS_TEST"):
        f()
    else:
        threading.Thread(target=f, daemon=True, name="happy-mode-pc").start()


def regler_pc(actif: bool) -> dict:
    _core.CONFIG["modes_pc"] = bool(actif)
    _core.sauvegarder_config()
    _en_fond(lambda: (_suivre_pc(), _publier(etat())))
    return {"ok": True, "message": "Le volume et la luminosité du PC suivent maintenant le mode, puis reviennent." if actif
            else "Les modes ne touchent plus au volume ni à la luminosité du PC.", **etat()}


def effectives() -> dict:
    """Les valeurs du mode en cours, telles que HAPPY les applique à sa voix et à ses fenêtres : ce que le PC fait
    déjà lui-même (option ci-dessus) n'est pas fait deux fois."""
    v = valeurs()
    if _core.CONFIG.get("modes_pc") and actuel() != "perso":
        for nom in (_core.CONFIG.get("modes_pc_avant") or {}):
            if nom in ("volume", "luminosite"):
                v[nom] = 100
    return v


def volume() -> float:
    """Volume de la voix de HAPPY dans ce mode : 0 (muet) à 1 (comme d'habitude)."""
    return effectives()["volume"] / 100


# ------------------------------------------------------------------ notifications mises de côté
def mettre_de_cote(genre: str) -> bool:
    """Cette notification doit-elle attendre ? Oui : elle est rangée dans la liste, sans s'afficher ni sonner."""
    niveau = valeurs()["notifications"]
    if genre == "minuteur" or niveau == "toutes" or (niveau == "importantes" and genre != "info"):
        return False
    with _verrou:
        _de_cote["n"] += 1
    return True


def _annoncer_de_cote(avant: str, mode: str):
    """En passant à un mode qui en laisse voir plus : combien ont attendu."""
    rang = lambda m: NOTIFICATIONS.index(valeurs(m)["notifications"])
    with _verrou:
        n = _de_cote["n"]
        if not n or avant == mode or rang(mode) >= rang(avant):
            return
        _de_cote["n"] = 0
    _notifier(f"Pendant le mode {MODES[avant]['nom']}, {n} notification{'s' if n > 1 else ''} "
              f"mise{'s' if n > 1 else ''} de côté : tu les retrouves dans Activité.")


# ------------------------------------------------------------------ tâches
_RANG = {"haute": 0, "normale": 1, "basse": 2}


def trier_taches(taches: list, mode: str = None, jour: datetime.date = None) -> list:
    """Les tâches à faire, dans l'ordre qui compte dans ce mode.
    Travail et Concentration : la priorité haute d'abord, puis ce qui est en retard ou pour aujourd'hui, puis le reste.
    Nuit : ce qui est pour demain d'abord. Perso et Silence : ton ordre."""
    mode, jour = mode or actuel(), jour or datetime.date.today()
    limite = (jour + datetime.timedelta(days=1 if mode == "nuit" else 0)).isoformat()

    def cle(t):
        echeance, rang = str(t.get("echeance") or "9999"), _RANG.get(t.get("priorite"), 1)
        presse = echeance <= limite
        return (not presse, rang, echeance) if mode == "nuit" else (rang > 0, not presse, rang, echeance)
    liste = [t for t in taches if isinstance(t, dict) and not t.get("fait")]
    return sorted(liste, key=cle) if MODES[mode]["taches"] else liste


def en_avant(taches: list, mode: str = None, jour: datetime.date = None) -> dict:
    """Ce que l'écran d'accueil met en avant : 3 tâches au travail, une seule en concentration, celles de demain la nuit.
    `ids` : toutes celles qui peuvent y passer, dans l'ordre ; `max` : combien en montrer à la fois."""
    mode, jour = mode or actuel(), jour or datetime.date.today()
    combien = MODES[mode]["taches"]
    liste = trier_taches(taches, mode, jour) if combien else []
    if mode == "nuit":
        demain = (jour + datetime.timedelta(days=1)).isoformat()
        liste = [t for t in liste if jour.isoformat() <= str(t.get("echeance") or "") <= demain]
    return {"max": combien, "ids": [t["id"] for t in liste if t.get("id")]}


def taches_fond_max(habitude: int) -> int:
    """Concentration et Nuit : une seule tâche de fond à la fois, le PC reste disponible et silencieux."""
    return 1 if actuel() in ("concentration", "nuit") else habitude


# ------------------------------------------------------------------ choix du mode
def actuel() -> str:
    m = str(_core.CONFIG.get("mode_vie", "perso") or "perso") if _core else "perso"
    return m if m in MODES else "perso"


def _appliquer(mode: str):
    base = _core.CONFIG.get("mode_vie_avant")
    base = dict(base) if isinstance(base, dict) else {}
    cible = {**base, **_leviers_de(mode)} if mode != "perso" else base
    for levier, valeur in cible.items():
        if levier in LEVIERS and _lire(levier) != bool(valeur):
            _ecrire(levier, bool(valeur))
    if _core.CONFIG.get("modes_pc") or _core.CONFIG.get("modes_pc_avant"):
        _en_fond(_suivre_pc)


def choisir(mode: str, minutes: float = 0, auto: bool = False) -> dict:
    """Passe dans un mode. `minutes` > 0 : retour automatique au mode précédent après ce délai.
    `auto` : changement décidé par la nuit automatique (un choix à la main l'annule)."""
    mode = str(mode or "").strip().lower()
    if mode not in MODES:
        return {"ok": False, "message": f"Mode inconnu : {mode}.", **etat()}
    with _verrou:
        avant = actuel()
        if not auto:
            _core.CONFIG.pop("nuit_auto_en_cours", None)       # ton choix l'emporte : pas de retour automatique au matin
        if avant == "perso" and mode != "perso":
            _core.CONFIG["mode_vie_avant"] = _instantane()        # tes réglages, remis tels quels au retour
        _core.CONFIG["mode_vie"] = mode
        _appliquer(mode)
        if mode == "perso":
            _core.CONFIG.pop("mode_vie_avant", None)
        _arreter_minuterie()
        if minutes and mode != "perso":
            _lancer_minuterie(float(minutes), avant if avant != mode else "perso")
        _core.sauvegarder_config()
    _annoncer_de_cote(avant, mode)
    e = etat()
    _publier(e)
    return {"ok": True, "message": _phrase(mode, minutes), **e}


def action(c: dict, minutes: float = 0) -> dict:
    """Ce que demande la page : changer de mode, ou régler les modes (Réglages › Modes)."""
    a, mode = c.get("action"), str(c.get("mode") or "")
    if a == "regler":
        return regler(mode, c.get("cle"), c.get("valeur"))
    if a == "origine":
        return remettre_origine(mode)
    if a in ("nuit_auto", "pc"):
        return (regler_nuit_auto if a == "nuit_auto" else regler_pc)(bool(c.get("valeur")))
    return choisir(mode, minutes)


def _phrase(mode: str, minutes: float = 0) -> str:
    m, (h, reste) = MODES[mode], divmod(int(minutes), 60)
    if mode == "perso":
        return "Mode Perso : je reprends tes réglages habituels."
    titre = f"Mode {m['nom']}"
    if h and reste:
        titre = f"Mode {m['nom']} pendant {h} h {reste:02d}"
    elif h:
        titre = f"Mode {m['nom']} pendant {h} heure{'s' if h > 1 else ''}"
    elif reste:
        titre = f"Mode {m['nom']} pendant {reste} minute{'s' if reste > 1 else ''}"
    return f"{titre}. {m['description']}"


def _lancer_minuterie(minutes: float, retour: str, duree: int = 0):
    arret = threading.Event()
    _minuterie.update(arret=arret, fin=time.time() + minutes * 60, duree=duree or round(minutes * 60), retour=retour)
    _core.CONFIG["mode_vie_fin"] = {"t": round(_minuterie["fin"]), "duree": _minuterie["duree"], "retour": retour}   # après un redémarrage

    def attendre():
        if not arret.wait(minutes * 60):
            r, fini = _minuterie.get("retour", "perso"), MODES[actuel()]["nom"]
            choisir(r)
            message = f"⏰ Fin du mode {fini}, retour en mode {MODES[r]['nom']}."      # sonne comme un minuteur, dans tous les modes
            _core.pousser_alerte(message)
            _core.parler(message)
    threading.Thread(target=attendre, daemon=True, name="happy-mode-minuterie").start()


def _arreter_minuterie():
    if _minuterie["arret"] is not None:
        _minuterie["arret"].set()
    _minuterie.update(arret=None, fin=0.0, duree=0, retour="perso")
    _core.CONFIG.pop("mode_vie_fin", None)


# ------------------------------------------------------------------ nuit automatique
def _plage():
    c = getattr(_core, "_consignes", None)
    try:
        return c.plage_calme() if c is not None else (datetime.time(23, 0), datetime.time(7, 0))
    except Exception:
        return datetime.time(23, 0), datetime.time(7, 0)


def _dans_plage(maintenant: datetime.datetime) -> bool:
    debut, fin = _plage()
    h = maintenant.time()
    if debut == fin:
        return False
    return debut <= h < fin if debut < fin else (h >= debut or h < fin)


def verifier_nuit_auto(maintenant: datetime.datetime = None):
    """Appelée chaque minute : entre en Nuit au début des heures calmes, en sort à la fin.
    Renvoie le mode choisi, ou None si rien ne change."""
    if not _core or not _core.CONFIG.get("mode_nuit_auto"):
        return None
    maintenant = maintenant or datetime.datetime.now()
    debut, _ = _plage()
    nuit = (maintenant.date() - datetime.timedelta(days=1 if maintenant.time() < debut else 0)).isoformat()
    with _verrou:
        retour = _core.CONFIG.get("nuit_auto_en_cours")
        if _dans_plage(maintenant):
            if retour is None and actuel() != "nuit" and _core.CONFIG.get("nuit_auto_derniere") != nuit:
                avant = actuel()
                _core.CONFIG["nuit_auto_derniere"] = nuit       # une seule fois par nuit
                choisir("nuit", auto=True)
                _core.CONFIG["nuit_auto_en_cours"] = avant
                _core.sauvegarder_config()
                _notifier("Heures calmes : je passe en mode Nuit.")
                return "nuit"
        elif retour is not None:
            _core.CONFIG.pop("nuit_auto_en_cours", None)
            if actuel() == "nuit":
                choisir(retour if retour in MODES else "perso", auto=True)
                _notifier(f"Bonjour ! Fin des heures calmes, retour en mode {MODES[actuel()]['nom']}.")
                return actuel()
            _core.sauvegarder_config()
    return None


def regler_nuit_auto(actif: bool) -> dict:
    _core.CONFIG["mode_nuit_auto"] = bool(actif)
    if not actif:
        _core.CONFIG.pop("nuit_auto_en_cours", None)
    _core.sauvegarder_config()
    verifier_nuit_auto()
    e = etat()
    _publier(e)
    debut, fin = _plage()
    message = (f"Nuit automatique activée : mode Nuit de {debut:%H:%M} à {fin:%H:%M}." if actif
               else "Nuit automatique désactivée.")
    return {"ok": True, "message": message, **e}


def _notifier(texte: str):
    """Une information du mode lui-même : jamais mise de côté."""
    try:
        _core.notifier(texte, "mode")
    except Exception:
        pass


def _boucle_nuit():
    while True:
        time.sleep(60)
        try:
            verifier_nuit_auto()
        except Exception:
            _core.logger.exception("Nuit automatique : vérification impossible.")


def reappliquer():
    """Au démarrage : remet le mode choisi la dernière fois (la voix coupée, elle, n'est pas mémorisée).
    Mode limité dans le temps : il continue pour ce qui restait, ou s'arrête s'il s'est terminé entre-temps."""
    fin = _core.CONFIG.get("mode_vie_fin")
    if actuel() == "perso":
        _core.CONFIG.pop("mode_vie_fin", None)
    elif isinstance(fin, dict):
        retour = fin.get("retour") if fin.get("retour") in MODES else "perso"
        reste = (float(fin.get("t") or 0) - time.time()) / 60
        if reste <= 0:
            choisir(retour)
        else:
            _appliquer(actuel())
            _lancer_minuterie(reste, retour, int(fin.get("duree") or 0))
    if actuel() != "perso" and not isinstance(fin, dict):
        _appliquer(actuel())
    verifier_nuit_auto()                    # HAPPY était éteint au moment de passer en Nuit, ou d'en sortir


def etat() -> dict:
    m = actuel()
    debut, fin = _plage()
    return {"actuel": m, "nom": MODES[m]["nom"], "icone": MODES[m]["icone"], "description": MODES[m]["description"],
            "fin": _minuterie["fin"] or None, "duree": _minuterie["duree"], "suggestions": MODES[m].get("suggestions"),
            "nuit_auto": bool(_core.CONFIG.get("mode_nuit_auto")), "plage": f"{debut:%H:%M} → {fin:%H:%M}",
            "valeurs": effectives(), "pc": bool(_core.CONFIG.get("modes_pc")),
            "modes": [{"id": k, "nom": MODES[k]["nom"], "icone": MODES[k]["icone"], "description": MODES[k]["description"],
                       "reglages": {**valeurs(k), **{l: v for l, v in _leviers_de(k).items() if l in REGLABLES}},
                       "change": bool(_changes(k))}
                      for k in ORDRE]}


def _publier(e: dict):
    for hook in list(getattr(_core, "HOOKS_INTERFACE", None) or []):
        try:
            hook("mode", e)
        except Exception:
            _core.logger.exception("Mode : publication vers l'interface impossible.")


def contexte(question: str = "") -> str:
    """Ligne ajoutée aux consignes du modèle (voir happy_consignes.contexte) : ton du mode et longueur des réponses."""
    c = " ".join(x for x in (MODES[actuel()]["contexte"], DETAIL.get(valeurs()["detail"], "")) if x)
    return f"\n\n{c}" if c else ""


# ------------------------------------------------------------------ à la voix
def _norm(t: str) -> str:
    t = unicodedata.normalize("NFD", str(t or "").lower())
    return "".join(c for c in t if unicodedata.category(c) != "Mn")


_NOMS = {"perso": "perso", "personnel": "perso", "normal": "perso", "habituel": "perso", "classique": "perso",
         "travail": "travail", "boulot": "travail", "pro": "travail",
         "concentration": "concentration", "focus": "concentration",
         "silence": "silence", "silencieux": "silence", "nuit": "nuit"}
_RE_MODE = re.compile(r"\b(?:(?:passe|mets?|bascule|active|lance|reviens?|retourne)(?:[- ]toi|[- ]moi)?\s+(?:en|au|sur)\s+)?mode\s+"
                      rf"({'|'.join(_NOMS)})\b(?:.*?\b(?:pendant|pour|durant|de)\s+(.*(?:\b|\d)(?:min|minutes?|h|heures?)\b.*|\d+\s*h\s*\d+))?")
_RE_QUITTER = re.compile(r"^\s*(?:(?:happy|jarvis)[ ,]*)?(?:arrete|stoppe?|coupe|desactive|enleve|quitte|sors|termine|fin)\s+(?:du\s+|de\s+|le\s+)?mode\s+"
                         rf"({'|'.join(_NOMS)})\b")
_RE_QUEL = re.compile(r"\b(?:quel|dans quel)\s+mode\b|\bmode\s+actuel\b")
_RE_AUTO = re.compile(r"\b(active|allume|mets|desactive|coupe|arrete|enleve)\s+(?:la\s+|le\s+)?(?:mode\s+)?nuit\s+automatique\b")


# « Mets le thème rouge », « thème suivant », « passe en clair » : les mêmes thèmes que dans Réglages › Général (web/palette.js).
THEMES = {
    "stark": ("Cyan Arc", "cyan|stark|arc|bleu clair|d'origine|par defaut|zyan|cian|シアン"),
    "mark3": ("Rouge Forge", "forge|iron ?man|mark ?(?:3|iii)|rouge et or"),
    "vert": ("Vert Néon", "vert(?: neon)?|neon|green|verde|grun|緑"),
    "violet": ("Violet Veronica", "violet|veronica|mauve|purple|morado|violeta|lila|violett|紫"),
    "or": ("Or impérial", "or(?: imperial)?|dore|gold|dorado|oro|金"),
    "rouge": ("Rouge alerte", "rouge(?: alerte)?|red|rojo|rot|赤い?"),
    "orange": ("Orange fusion", "orange(?: fusion)?|naranja|オレンジ"),
    "rose": ("Rose néon", "rose(?: neon)?|pink|rosa|ピンク"),
    "magenta": ("Magenta", "magenta|fuchsia|マゼンタ"),
    "bleu": ("Bleu abysse", "bleu(?: abysse)?|abysse|blue|azul|blau|青い?"),
    "turquoise": ("Turquoise", "turquoise|turquesa|turkis|ターコイズ"),
    "emeraude": ("Émeraude", "emeraude|emerald|esmeralda|smaragd|エメラルド"),
    "citron": ("Citron", "citron|jaune|yellow|lemon|amarillo|limon|gelb|zitrone|黄色い?|黄"),
    "arctique": ("Arctique", "arctique|blanc|argent|white|blanco|weiss?|白い?"),
    "sable": ("Sable", "sable|beige|sand|arena|砂"),
    "nuit": ("Minuit", "minuit|nuit|midnight|medianoche|mitternacht|真夜中"),
    "bbr": ("Bleu Blanc Rouge", "bleu,? blanc,?(?: et)? rouge|tricolore|france|francais|bbr"),
}
_TETE = r"^\W*(?:(?:ok|dis|hey)\W+)?(?:(?:happy|jarvis)\W+)?(?:(?:est-ce que )?tu peux |peux[- ]tu |je veux |je voudrais )?"
_VERBE = r"(?:mets?|mettre|mettez|passe|passer|change|changer|choisis|applique|active|affiche|prends|utilise)(?:[- ](?:moi|toi))?"
_RE_THEME = re.compile(_TETE + rf"(?:{_VERBE} )?(?:(?:de|pour|en|sur|dans) )?(?:(?:le|la|un|mon|ton|l') ?)?(?:theme|couleurs?|palette)(?: de l'interface| de happy)?(?: (?:en|sur|de|pour|avec|a))?(?: (?:le|la|les|l'|couleur))* ?(?P<quoi>[^?.!]{{2,40}}?)\s*[?.!]*$")
_RE_THEME_FIN = re.compile(_TETE + rf"{_VERBE} (?:(?:l'interface|l'ecran|happy|tout|les couleurs) )?(?:en|sur) (?:(?:theme|mode|couleur) )?(?P<quoi>[^?.!]{{2,30}}?)\s*[?.!]*$")
_RE_LUMIERE = re.compile(_TETE + rf"(?:{_VERBE} )?(?:(?:l'interface|happy|l'ecran) )?(?:(?:en|au|sur) )?(?:(?:le|un) )?(?:(?:theme|mode) )?(?:en )?(?P<quoi>clair|sombre|fonce)\s*[?.!]*$")
_RE_THEME_AUTRE = re.compile(_TETE + rf"(?:{_VERBE} )?(?:(?:de|le|au|un|une) )*(?:(?P<sens>autre) )?(?:theme|couleurs?)(?: (?P<sens2>suivante?|precedente?|d'avant|d'apres|au hasard))?\s*[?.!]*$")
_RE_THEMES = re.compile(r"^\W*(?:happy\W+)?(?:quels|liste|montre|donne|dis)(?:[- ]moi)? (?:sont )?(?:les |tes |mes |la liste des )*themes(?: (?:as[- ]tu|tu as|il y a|disponibles|possibles|de happy))?\s*[?.!]*$|^\W*(?:happy\W+)?quel (?:est )?(?:le |ton |mon )?theme(?: (?:as[- ]tu|tu as|actuel|en ce moment|est actif))?\s*[?.!]*$")


def _themes_a_toi() -> dict:
    liste = _core.CONFIG.get("themes_perso")
    return {"perso:" + str(t.get("id")): str(t.get("nom") or "Mon thème") for t in liste if isinstance(t, dict)} if isinstance(liste, list) else {}


def _nom_theme(cle: str) -> str:
    return THEMES[cle][0] if cle in THEMES else _themes_a_toi().get(cle, THEMES["stark"][0])


def _trouver_theme(quoi: str):
    q = re.sub(r"^(?:couleur|theme) ", "", quoi.strip(" '\"«»"))
    for cle, nom in _themes_a_toi().items():                    # les tiens d'abord : tu les as nommés toi-même
        if _norm(nom) == q:
            return cle
    for cle, (nom, mots) in THEMES.items():
        if q == _norm(nom) or re.fullmatch("|".join(_norm(m) for m in mots.split("|")) if "(" not in mots else _norm(mots), q):
            return cle
    return None


def choisir_theme(cle: str = "", lumiere: str = "") -> str:
    """Le thème et le clair ou sombre, comme dans les Réglages : gardés, et changés tout de suite sur le PC."""
    if cle:
        _core.CONFIG["theme_couleur"] = cle
    if lumiere:
        _core.CONFIG["theme_mode"] = lumiere
    _core.sauvegarder_config()
    if cle and actuel() != "perso" and valeurs().get("couleur") != "mienne":        # ce mode a ses couleurs à lui : sans ça, rien ne bougerait
        regler(actuel(), "couleur", "mienne")
    if hasattr(_core, "evenement_interface"):
        _core.evenement_interface("theme", nom=cle or str(_core.CONFIG.get("theme_couleur", "stark")), mode=lumiere or str(_core.CONFIG.get("theme_mode", "sombre")))
    if lumiere == "clair" and actuel() == "nuit":
        return "C'est noté : clair. En mode Nuit, l'écran reste sombre."
    return f"Thème {_nom_theme(cle)}." if cle else ("Me voilà en clair." if lumiere == "clair" else "Me voilà en sombre.")


def _parler_theme(n: str):
    n = re.sub(r"\s+", " ", n.replace("’", "'")).strip()
    if _RE_THEMES.search(n):
        noms = [nom for nom, _ in THEMES.values()] + list(_themes_a_toi().values())
        return f"Tu as le thème {_nom_theme(str(_core.CONFIG.get('theme_couleur', 'stark')))}. Il y a aussi : {', '.join(noms)}. Dis par exemple « mets le thème violet »."
    m = _RE_LUMIERE.match(n)
    if m and n.split()[-1] != n and (m["quoi"] != "fonce" or "theme" in n):
        return choisir_theme(lumiere="clair" if m["quoi"] == "clair" else "sombre")
    m = _RE_THEME_AUTRE.match(n)
    if m and (m["sens"] or m["sens2"] or re.search(r"\bchange", n)):
        ordre, ici = list(THEMES) + list(_themes_a_toi()), str(_core.CONFIG.get("theme_couleur", "stark"))
        if m["sens2"] == "au hasard":
            import random
            return choisir_theme(random.choice([c for c in ordre if c != ici]))
        i = ordre.index(ici) if ici in ordre else 0
        return choisir_theme(ordre[(i + (-1 if (m["sens2"] or "").startswith(("prec", "d'av")) else 1)) % len(ordre)])
    m = _RE_THEME.match(n)
    if m:
        cle = _trouver_theme(m["quoi"])
        if cle:
            return choisir_theme(cle)
        if re.search(r"\btheme\b", n) and re.match(_TETE + _VERBE, n) and len(m["quoi"].split()) <= 2:
            return f"Je n'ai pas de thème « {m['quoi']} ». Dis « quels thèmes as-tu ? » pour la liste."
    m = _RE_THEME_FIN.match(n)                                   # « mets-toi en violet » : seulement si c'est bien une couleur
    cle = m and _trouver_theme(m["quoi"])
    return choisir_theme(cle) if cle and cle not in ("nuit", "stark", "bbr") else None


def traiter_reflexe(t: str, original: str = ""):
    n = _norm(original or t)
    theme = _parler_theme(n)
    if theme:
        return theme
    a = _RE_AUTO.search(n)
    if a:
        return regler_nuit_auto(a.group(1) in ("active", "allume", "mets"))["message"]
    if _RE_QUEL.search(n):
        m = MODES[actuel()]
        return f"Tu es en mode {m['nom']}. {m['description']}"
    q = _RE_QUITTER.search(n)
    if q and _NOMS[q.group(1)] != "perso":
        demande = _NOMS[q.group(1)]
        return choisir("perso")["message"] if actuel() == demande else (
            f"Tu n'es pas en mode {MODES[demande]['nom']}, tu es en mode {MODES[actuel()]['nom']}.")
    r = _RE_MODE.search(n)
    if not r:
        return None
    # « mode concentration » seul ou avec un verbe ; pas « le mode nuit de mon téléphone… »
    if not re.match(r"^\s*(?:(?:happy|jarvis)[ ,]*)?(?:passe|mets?|bascule|active|lance|reviens?|retourne|mode)\b", n):
        return None
    minutes = round((_core.analyser_duree(r.group(2)) or 0) / 60) if r.group(2) else 0      # « 50 minutes », « une heure et demie »
    return choisir(_NOMS[r.group(1)], min(minutes, DUREE_MAX))["message"]


def enregistrer(core):
    import sys
    global _core
    _core = core
    core.CONFIG.setdefault("mode_vie", "perso")
    core.CONFIG.setdefault("mode_nuit_auto", False)
    core.CONFIG.setdefault("modes_pc", False)                  # le volume et la luminosité du PC ne bougent que si tu le demandes
    if not os.environ.get("JARVIS_TEST"):
        threading.Thread(target=_boucle_nuit, daemon=True, name="happy-nuit-auto").start()
    if isinstance(getattr(core, "MODULES", None), list):
        core.MODULES.append(sys.modules[__name__])
