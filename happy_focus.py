"""
H.A.P.P.Y. -- MODE CONCENTRATION (Pomodoro)
=============================================
« Lance un pomodoro », « mode concentration de 50 minutes sur la révision UML » :
    * des cycles travail / pause (25 / 5 par défaut ; longue pause de 15 min tous les 4 cycles) ;
    * pendant le travail, HAPPY se tait (mode silencieux) : seules les alertes urgentes s'affichent ;
    * il annonce les pauses et la reprise, et fait le bilan à la fin ;
    * le temps de concentration est gardé (~/.happy/concentration.json) : « combien de temps je me
      suis concentré aujourd'hui ? ».
« Arrête le pomodoro », « où en est le pomodoro ? », « mets en pause »… marchent à tout moment.
"""
import datetime
import itertools
import json
import os
import re
import threading
import time
import unicodedata

_core = None
_verrou = threading.RLock()
_numeros = itertools.count(1)         # numéro de séance (time.time() peut se répéter sous Windows)
_session = {}          # session en cours (vide sinon)


def _norm(t: str) -> str:
    t = unicodedata.normalize("NFD", str(t or "").lower())
    return "".join(c for c in t if unicodedata.category(c) != "Mn")


def _chemin() -> str:
    return os.path.join(_core.DOSSIER_DONNEES, "concentration.json")


def _historique() -> list:
    try:
        with open(_chemin(), encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, list) else []
    except (OSError, ValueError):
        return []


def _noter(minutes: float, tache: str):
    if minutes < 1:
        return
    h = [x for x in _historique() if x.get("date", "") >= (datetime.date.today() - datetime.timedelta(days=60)).isoformat()]
    h.append({"date": datetime.date.today().isoformat(), "minutes": round(minutes, 1), "tache": tache[:80]})
    try:
        _core._ecrire_json_atomique(_chemin(), h)
    except Exception:
        _core.logger.exception("Concentration : enregistrement impossible.")


def minutes_aujourdhui() -> float:
    jour = datetime.date.today().isoformat()
    return sum(float(x.get("minutes", 0)) for x in _historique() if x.get("date") == jour)


def _duree(m: float) -> str:
    m = int(round(m))
    h, mn = divmod(m, 60)
    if h and mn:
        return f"{h} h {mn:02d}"
    return f"{h} h" if h else f"{mn} minute{'s' if mn > 1 else ''}"


def _dire(texte: str, alerte: bool = False):
    try:
        _core.parler(texte)
    except Exception:
        pass
    if alerte:
        try:
            _core.notifier(texte, "minuteur")                 # fin de séance : elle sonne aussi en mode Concentration
        except Exception:
            pass


def _silence(minutes: float):
    p = getattr(_core, "_proactif", None)
    if p is not None:
        try:
            p.mode_silencieux(minutes)
        except Exception:
            pass


def _deroulement(s: dict):
    """Le chronomètre des cycles (thread). Tout est piloté par s["arret"] et s["pause_demandee"]."""
    try:
        for cycle in range(1, s["cycles"] + 1):
            s.update(cycle=cycle, phase="travail", fin=time.time() + s["travail"] * 60)
            _silence(s["travail"] + 1)
            if not _attendre(s):
                return
            s["minutes_faites"] += s["travail"]
            _noter(s["travail"], s["tache"])
            if cycle == s["cycles"]:
                break
            longue = cycle % 4 == 0
            pause = s["pause_longue"] if longue else s["pause"]
            _silence(0)
            _dire(f"Cycle {cycle} terminé. {'Longue pause' if longue else 'Pause'} de {_duree(pause)} : lève-toi, bois un verre d'eau.", True)
            s.update(phase="pause", fin=time.time() + pause * 60)
            if not _attendre(s):
                return
            _dire(f"Fin de la pause. Cycle {cycle + 1} sur {s['cycles']}" + (f", toujours sur « {s['tache']} »" if s["tache"] else "") + ". C'est reparti.", True)
        _silence(0)
        total = s["minutes_faites"]
        _dire(f"Séance terminée : {_duree(total)} de concentration" + (f" sur « {s['tache']} »" if s["tache"] else "")
              + f". Aujourd'hui, {_duree(minutes_aujourdhui())} en tout. Beau travail.", True)
    finally:
        with _verrou:
            if _session.get("id") == s["id"]:
                _session.clear()


def _attendre(s: dict) -> bool:
    """Attend la fin de la phase ; False si la séance est arrêtée. La mise en pause gèle le chrono."""
    while True:
        if s["arret"].wait(1):
            return False
        if s.get("gel_depuis"):
            s["fin"] += 1
            continue
        if time.time() >= s["fin"]:
            return True


def demarrer_pomodoro(travail=25, pause=5, cycles=4, tache: str = "") -> str:
    """Démarre une séance de concentration (minutes de travail, de pause, nombre de cycles)."""
    def borne(v, defaut, mini, maxi):
        try:
            return max(mini, min(maxi, int(float(str(v).replace(",", ".")))))
        except (TypeError, ValueError):
            return defaut
    with _verrou:
        if _session:
            return f"Une séance est déjà en cours ({etat_pomodoro()}). Dis « arrête le pomodoro » pour l'arrêter."
        s = {"id": next(_numeros), "travail": borne(travail, 25, 5, 180), "pause": borne(pause, 5, 1, 60),
             "pause_longue": 15, "cycles": borne(cycles, 4, 1, 12), "tache": str(tache or "").strip()[:80],
             "minutes_faites": 0, "cycle": 1, "phase": "travail", "fin": 0.0, "arret": threading.Event(), "gel_depuis": 0.0}
        s["fin"] = time.time() + s["travail"] * 60
        _session.clear()
        _session.update(s)
    threading.Thread(target=_deroulement, args=(s,), daemon=True, name="jarvis-pomodoro").start()
    sur = f" sur « {s['tache']} »" if s["tache"] else ""
    return (f"C'est parti : {s['cycles']} cycle{'s' if s['cycles'] > 1 else ''} de {_duree(s['travail'])}{sur}, "
            f"avec {_duree(s['pause'])} de pause entre chaque. Je me fais discret pendant le travail.")


def arreter_pomodoro() -> str:
    with _verrou:
        if not _session:
            return "Aucune séance de concentration en cours."
        s = dict(_session)
        _session.clear()
    s["arret"].set()
    _silence(0)
    en_cours = 0.0
    if s.get("phase") == "travail" and s.get("fin"):
        en_cours = max(0.0, s["travail"] - (s["fin"] - time.time()) / 60)
        _noter(en_cours, s["tache"])
    total = s["minutes_faites"] + en_cours
    return f"Séance arrêtée. {_duree(total)} de concentration" + (f" sur « {s['tache']} »" if s["tache"] else "") + "."


def geler_pomodoro(geler: bool = True) -> str:
    with _verrou:
        if not _session:
            return "Aucune séance de concentration en cours."
        if geler and not _session.get("gel_depuis"):
            _session["gel_depuis"] = time.time()
            return "Séance mise en pause. Dis « reprends le pomodoro » pour continuer."
        if not geler and _session.get("gel_depuis"):
            _session["gel_depuis"] = 0.0
            return "On reprend."
    return "C'est déjà le cas."


def etat_pomodoro() -> str:
    with _verrou:
        s = dict(_session)
    if not s:
        m = minutes_aujourdhui()
        return f"Pas de séance en cours. Aujourd'hui : {_duree(m)} de concentration." if m else "Pas de séance en cours."
    reste = max(0.0, (s["fin"] - time.time()) / 60)
    gel = " (en pause)" if s.get("gel_depuis") else ""
    return (f"Cycle {s['cycle']} sur {s['cycles']}, {'travail' if s['phase'] == 'travail' else 'pause'}{gel} : "
            f"encore {_duree(max(1, reste))}.")


def etat() -> dict:
    with _verrou:
        s = dict(_session)
    return {"actif": bool(s), "cycle": s.get("cycle", 0), "cycles": s.get("cycles", 0), "phase": s.get("phase", ""),
            "reste_s": int(max(0, s.get("fin", 0) - time.time())) if s else 0, "tache": s.get("tache", ""),
            "duree_s": int((s.get("travail", 25) if s.get("phase") == "travail" else s.get("pause", 5)) * 60) if s else 0,
            "aujourdhui_min": round(minutes_aujourdhui())}


# ------------------------------------------------------------ réflexes (sans IA)
_RE_LANCER = re.compile(r"\b(?:lance|demarre|commence|active|mets)(?: moi)?(?: un| une| le| la| en)? (?:pomodoro|mode concentration|session de (?:travail|concentration)|seance de (?:travail|concentration))\b|^(?:mode concentration|pomodoro)\b")
_RE_ARRET = re.compile(r"\b(?:arrete|stop|stoppe|termine|annule|coupe)(?: le| la)? (?:pomodoro|mode concentration|seance|session de travail)\b")
_RE_GEL = re.compile(r"\b(?:mets? en pause|pause)(?: le| la)? (?:pomodoro|seance)\b")
_RE_REPRISE = re.compile(r"\breprends?(?: le| la)? (?:pomodoro|seance)\b")
_RE_ETAT = re.compile(r"\b(?:ou en est|il reste combien)(?: de temps)?(?: (?:sur|dans))?(?: le| la)? (?:pomodoro|seance|cycle)|"
                      r"\bcombien de temps (?:je me suis|j'ai ete) concentre")

_RE_DUREE = re.compile(r"^(?:environ )?(?:\d|une?\b|deux|trois|quatre|cinq|dix|quinze|vingt|trente|quarante|cinquante|soixante).*(?:h\d*|heures?|min|minutes?)\b")


def traiter_reflexe(t: str, original: str = ""):
    n = _norm(original or t)
    # « mode concentration », seul ou « pendant 50 minutes », est un mode de vie (happy_modes) ; avec un sujet, des pauses ou des
    # cycles, c'est une séance.
    modes = getattr(_core, "_modes", None) if "mode concentration" in n else None
    if _RE_ARRET.search(n):
        return None if modes is not None and modes.actuel() == "concentration" else arreter_pomodoro()
    if _RE_GEL.search(n):
        return geler_pomodoro(True)
    if _RE_REPRISE.search(n):
        return geler_pomodoro(False)
    if _RE_ETAT.search(n):
        return etat_pomodoro()
    if _RE_LANCER.search(n):
        travail = re.search(r"(\d+)\s*(?:min|minutes?)(?! de pause)", n)
        pause = re.search(r"(\d+)\s*(?:min|minutes?) de pause|pause de (\d+)", n)
        cycles = re.search(r"(\d+)\s*(?:cycles?|sessions?|pomodoros?)", n)
        sur = re.search(r"\b(?:sur|pour) (?:la |le |les |l')?(.{3,60})$", (original or t).strip(" .!?"), re.I)
        if sur and _RE_DUREE.search(_norm(sur.group(1))):                  # « pour 50 minutes »
            sur = None
        if modes is not None and not (sur or pause or cycles):
            return None
        return demarrer_pomodoro(travail.group(1) if travail else 25,
                                 (pause.group(1) or pause.group(2)) if pause else 5,
                                 cycles.group(1) if cycles else 4, sur.group(1) if sur else "")
    return None


def _schema(nom, description, props=None):
    return {"type": "function", "function": {"name": nom, "description": description,
                                             "parameters": {"type": "object", "properties": props or {}, "required": []}}}


def enregistrer(core):
    import sys
    global _core
    _core = core
    outils = [
        (demarrer_pomodoro, _schema("demarrer_pomodoro", "Démarre une séance de concentration Pomodoro (cycles travail/pause, "
                                    "HAPPY se tait pendant le travail).",
                                    {"travail": {"type": "integer", "description": "Minutes de travail (25 par défaut)."},
                                     "pause": {"type": "integer", "description": "Minutes de pause (5 par défaut)."},
                                     "cycles": {"type": "integer", "description": "Nombre de cycles (4 par défaut)."},
                                     "tache": {"type": "string", "description": "Sur quoi l'utilisateur travaille."}})),
        (arreter_pomodoro, _schema("arreter_pomodoro", "Arrête la séance de concentration en cours.")),
        (etat_pomodoro, _schema("etat_pomodoro", "Où en est la séance de concentration ; temps de concentration du jour.")),
    ]
    deja = {t["function"]["name"] for t in core.TOOLS}
    for f, schema in outils:
        core.OUTILS_DISPONIBLES[f.__name__] = (lambda _f=f, **kw: _f(**{k: v for k, v in kw.items()
                                                                       if k in _f.__code__.co_varnames[:_f.__code__.co_argcount]}))
        if f.__name__ not in deja:
            core.TOOLS.append(schema)
    if isinstance(getattr(core, "MODULES", None), list):
        core.MODULES.append(sys.modules[__name__])
    if isinstance(getattr(core, "GROUPES_OUTILS_MODULES", None), list):
        core.GROUPES_OUTILS_MODULES.append((r"pomodoro|concentr|focus|session de travail|r[ée]viser pendant",
                                            {"demarrer_pomodoro", "arreter_pomodoro", "etat_pomodoro"}))
