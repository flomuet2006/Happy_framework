"""
H.A.P.P.Y. -- MODES DE VIE
==========================
Un mode règle HAPPY d'un coup, selon le moment de ta journée :

    Perso          -> HAPPY tel que tu l'as réglé (le mode habituel)
    Travail        -> réponses brèves et concrètes, suggestions utiles, conversation suivie
    Concentration  -> HAPPY se tait (il répond par écrit), ne propose rien, ne relance pas
    Silence        -> HAPPY répond par écrit, sans alertes vocales
    Nuit           -> comme Silence, plus calme encore ; l'interface s'assombrit

« Passe en mode nuit », « mode concentration pendant 50 minutes », « reviens en mode normal »,
« quel mode ? »… marchent à la voix comme à l'écrit ; la nouvelle interface a aussi un sélecteur,
et le geste 🤟 devant la webcam passe au mode suivant (happy_gestes).

Nuit automatique (« active la nuit automatique ») : pendant tes heures calmes (23:00 -> 07:00 par
défaut, réglables dans Mémoire › Mes consignes), HAPPY passe en mode Nuit, puis revient le matin au
mode d'avant. Si tu changes de mode toi-même pendant la nuit, il ne te contredit pas.

Les minuteurs, réveils et rappels de l'agenda sonnent dans tous les modes. Le micro n'est jamais
touché : tu peux toujours parler à HAPPY. En quittant le mode Perso, HAPPY note tes réglages ;
en y revenant, il les remet exactement comme avant. Un mode n'assouplit jamais une confirmation.
"""
import datetime
import os
import re
import threading
import time
import unicodedata

_core = None
_verrou = threading.RLock()
_minuterie = {"arret": None, "fin": 0.0, "retour": "perso"}

# Leviers : ce qu'un mode peut régler. Chaque mode part de tes réglages « Perso » et n'écrase que les siens.
#   voix                  : HAPPY parle (False = il répond par écrit)
#   discret               : pas d'alertes vocales spontanées (mode silencieux des alertes)
#   proactif_actif        : HAPPY propose des choses de lui-même
#   conversation_continue : HAPPY reste à l'écoute quelques secondes après sa réponse
MODES = {
    "perso": {"nom": "Perso", "icone": "◉", "reglages": {},
              "description": "HAPPY tel que tu l'as réglé.",
              "contexte": ""},
    "travail": {"nom": "Travail", "icone": "▣",
                "reglages": {"voix": True, "discret": False, "proactif_actif": True, "conversation_continue": True},
                "description": "Réponses brèves et concrètes, suggestions utiles, pas de bavardage.",
                "contexte": "MODE TRAVAIL : réponds de façon brève, concrète et professionnelle ; va droit au but, "
                            "propose la prochaine action utile, pas de digression ni de plaisanterie."},
    "concentration": {"nom": "Concentration", "icone": "◎",
                      "reglages": {"voix": False, "discret": True, "proactif_actif": False, "conversation_continue": False},
                      "description": "Je me tais, je réponds par écrit et je ne propose rien.",
                      "contexte": "MODE CONCENTRATION : l'utilisateur se concentre. Réponses très courtes, "
                                  "uniquement ce qui est demandé ; ne propose rien d'autre, ne pose pas de question."},
    "silence": {"nom": "Silence", "icone": "◌",
                "reglages": {"voix": False, "discret": True},
                "description": "Je réponds par écrit, sans alertes vocales.",
                "contexte": "MODE SILENCE : réponses écrites et courtes."},
    "nuit": {"nom": "Nuit", "icone": "☾",
             "reglages": {"voix": False, "discret": True, "proactif_actif": False, "conversation_continue": False},
             "description": "Tout est calme : réponses écrites, aucune alerte, écran assombri.",
             "contexte": "MODE NUIT : il est tard. Réponses courtes et calmes, sans relance ni suggestion."},
}
ORDRE = ("perso", "travail", "concentration", "silence", "nuit")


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


# ------------------------------------------------------------------ choix du mode
def actuel() -> str:
    m = str(_core.CONFIG.get("mode_vie", "perso") or "perso") if _core else "perso"
    return m if m in MODES else "perso"


def _appliquer(mode: str):
    base = _core.CONFIG.get("mode_vie_avant")
    base = dict(base) if isinstance(base, dict) else {}
    cible = {**base, **MODES[mode]["reglages"]} if mode != "perso" else base
    for levier, valeur in cible.items():
        if levier in LEVIERS and _lire(levier) != bool(valeur):
            _ecrire(levier, bool(valeur))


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
        _appliquer(mode)
        if mode == "perso":
            _core.CONFIG.pop("mode_vie_avant", None)
        _core.CONFIG["mode_vie"] = mode
        _arreter_minuterie()
        if minutes and mode != "perso":
            _lancer_minuterie(float(minutes), avant if avant != mode else "perso")
        _core.sauvegarder_config()
    e = etat()
    _publier(e)
    return {"ok": True, "message": _phrase(mode, minutes), **e}


def _phrase(mode: str, minutes: float = 0) -> str:
    m = MODES[mode]
    if mode == "perso":
        return "Mode Perso : je reprends tes réglages habituels."
    if minutes and minutes >= 60 and minutes % 60 == 0:
        h = int(minutes // 60)
        duree = f" pendant {h} heure{'s' if h >= 2 else ''}"
    else:
        duree = f" pendant {int(minutes)} minute{'s' if minutes >= 2 else ''}" if minutes else ""
    return f"Mode {m['nom']}{duree}. {m['description']}"


def _lancer_minuterie(minutes: float, retour: str):
    arret = threading.Event()
    _minuterie.update(arret=arret, fin=time.time() + minutes * 60, retour=retour)

    def attendre():
        if not arret.wait(minutes * 60):
            r = _minuterie.get("retour", "perso")
            choisir(r)
            try:
                _core.notifier(f"Fin du mode, retour en mode {MODES[r]['nom']}.", "info")
            except Exception:
                pass
    threading.Thread(target=attendre, daemon=True, name="happy-mode-minuterie").start()


def _arreter_minuterie():
    if _minuterie["arret"] is not None:
        _minuterie["arret"].set()
    _minuterie.update(arret=None, fin=0.0, retour="perso")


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
    try:
        _core.notifier(texte, "info")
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
    """Au démarrage : remet le mode choisi la dernière fois (la voix coupée, elle, n'est pas mémorisée)."""
    if actuel() != "perso":
        _appliquer(actuel())


def etat() -> dict:
    m = actuel()
    debut, fin = _plage()
    return {"actuel": m, "nom": MODES[m]["nom"], "icone": MODES[m]["icone"], "description": MODES[m]["description"],
            "fin": _minuterie["fin"] or None,
            "nuit_auto": bool(_core.CONFIG.get("mode_nuit_auto")), "plage": f"{debut:%H:%M} → {fin:%H:%M}",
            "modes": [{"id": k, "nom": MODES[k]["nom"], "icone": MODES[k]["icone"], "description": MODES[k]["description"]}
                      for k in ORDRE]}


def _publier(e: dict):
    for hook in list(getattr(_core, "HOOKS_INTERFACE", None) or []):
        try:
            hook("mode", e)
        except Exception:
            _core.logger.exception("Mode : publication vers l'interface impossible.")


def contexte(question: str = "") -> str:
    """Ligne ajoutée aux consignes du modèle (voir happy_consignes.contexte)."""
    c = MODES[actuel()]["contexte"]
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
                      r"(perso|personnel|normal|habituel|classique|travail|boulot|pro|concentration|focus|silence|silencieux|nuit)\b"
                      r"(?:.*?\b(?:pendant|pour)\s+(\d{1,3})\s*(min|minutes?|h|heures?)\b)?")
_RE_QUEL = re.compile(r"\b(?:quel|dans quel)\s+mode\b|\bmode\s+actuel\b")
_RE_AUTO = re.compile(r"\b(active|allume|mets|desactive|coupe|arrete|enleve)\s+(?:la\s+|le\s+)?(?:mode\s+)?nuit\s+automatique\b")


def traiter_reflexe(t: str, original: str = ""):
    n = _norm(original or t)
    a = _RE_AUTO.search(n)
    if a:
        return regler_nuit_auto(a.group(1) in ("active", "allume", "mets"))["message"]
    if _RE_QUEL.search(n):
        m = MODES[actuel()]
        return f"Tu es en mode {m['nom']}. {m['description']}"
    r = _RE_MODE.search(n)
    if not r:
        return None
    # « mode concentration » seul ou avec un verbe ; pas « le mode nuit de mon téléphone… »
    if not re.match(r"^\s*(?:(?:happy|jarvis)[ ,]*)?(?:passe|mets?|bascule|active|lance|reviens?|retourne|mode)\b", n):
        return None
    minutes = 0
    if r.group(2):
        minutes = int(r.group(2)) * (60 if r.group(3).startswith("h") else 1)
    return choisir(_NOMS[r.group(1)], minutes)["message"]


def enregistrer(core):
    import sys
    global _core
    _core = core
    core.CONFIG.setdefault("mode_vie", "perso")
    core.CONFIG.setdefault("mode_nuit_auto", False)
    if not os.environ.get("JARVIS_TEST"):
        threading.Thread(target=_boucle_nuit, daemon=True, name="happy-nuit-auto").start()
    if isinstance(getattr(core, "MODULES", None), list):
        core.MODULES.append(sys.modules[__name__])
