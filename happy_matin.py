"""
H.A.P.P.Y. -- LE POINT DU MATIN
================================
La première fois que tu es devant le PC le matin (entre 6 h et 11 h par défaut), HAPPY fait le point tout seul,
une fois par jour, et ouvre le briefing autour du noyau :

    « Bonjour Flo. Ciel dégagé, de 2 à 9 °C. 3 cours aujourd'hui : tu commences à 8 h, SLAM en B204,
      et tu finis à 16 h. À rendre aujourd'hui : Mathématiques (exercices 3 et 4 page 45).
      Nouvelle note : SLAM 15,50/20 (TP PHP). À l'agenda : basket à 18 h. »

* Seulement des données réelles : une source muette (météo, EcoleDirecte) est passée sous silence, une journée
  sans cours est dite sans cours (« vacances jusqu'au … » quand c'est le cas).
* Discret : en réunion, en jeu ou en vidéo, le point est mis de côté et dit quand tu es de nouveau disponible.
* « fais-moi le point », « le point du jour », « briefing » : le même point, à la demande.
* « désactive le point du matin » / « active le point du matin » ; Réglages : matin_auto, matin_debut (06:00).
"""
import datetime
import os
import re
import sys
import threading
import time
import unicodedata

FIN = datetime.time(11, 0)
PRESENCE_S = 120                                  # geste clavier/souris récent : quelqu'un est devant le PC

_core = None
_verrou = threading.Lock()


def _n(t) -> str:
    t = unicodedata.normalize("NFD", str(t or "").lower().replace("’", "'"))
    return " ".join("".join(c for c in t if unicodedata.category(c) != "Mn").split())


def _h(d: datetime.datetime) -> str:
    return f"{d.hour} h {d.minute:02d}".replace(" h 00", " h")


def _emploi():
    return sys.modules.get("happy_emploi")


def _devoirs():
    return sys.modules.get("happy_devoirs")


# ------------------------------------------------------------------ le texte
def _salut(now) -> str:
    try:
        p = _core.prenom_utilisateur()
    except Exception:
        p = ""
    return f"Bonjour{' ' + p if p else ''}." if now.hour < 18 else f"Bonsoir{' ' + p if p else ''}."


def _meteo() -> str:
    f = getattr(_core, "prevision_meteo", None)
    if not f:
        return ""
    try:
        t = str(f(None, "aujourd'hui") or "")
    except Exception:
        return ""
    if not t or re.search(r"ne repond|indisponible|impossible|pas de prevision", _n(t)):
        return ""
    t = t.split(" : ", 1)[1] if " : " in t[:30] else t
    t = t.strip().rstrip(".")
    return t[:1].upper() + t[1:] + "." if t else ""


def _ecole(d: dict) -> str:
    if not d:
        return ""
    cours = sorted((e for e in d["elements"] if e["genre"] == "cours" and not e["annule"] and not e["journee"]),
                   key=lambda e: e["debut"])
    annules = [e for e in d["elements"] if e["genre"] == "cours" and e["annule"]]
    if not d.get("lien"):
        return ""
    if not cours:
        v = d.get("vacances")
        if v:
            return f"Pas de cours : vacances jusqu'au {v['reprise'].split(' · ')[0]}."
        return "Pas de cours aujourd'hui."
    premier = cours[0]
    debut = datetime.datetime.fromisoformat(premier["debut"])
    fin = max(datetime.datetime.fromisoformat(e["fin"] or e["debut"]) for e in cours)
    salle = f" en {premier['lieu']}" if premier.get("lieu") else ""
    nb = f"{len(cours)} cours aujourd'hui" if len(cours) > 1 else "Un seul cours aujourd'hui"
    texte = f"{nb} : tu commences à {_h(debut)}, {premier['titre']}{salle}, et tu finis à {_h(fin)}."
    if annules:
        texte += " Annulé : " + ", ".join(e["titre"] for e in annules[:3]) + "."
    return texte


def _a_rendre(jour) -> str:
    D = _devoirs()
    if not D:
        return ""
    liste = [d for d in D.devoirs() if d["date"] == jour.isoformat() and not d["fait"]]
    if not liste:
        return ""
    return "À rendre aujourd'hui : " + " ; ".join(D._decrire_devoir(d) for d in liste[:5]) + "."


def _notes(jour) -> str:
    D = _devoirs()
    if not D:
        return ""
    hier = (jour - datetime.timedelta(days=1)).isoformat()
    neuves = sorted((x for x in D.notes() if x.get("saisie") and x["saisie"] >= hier), key=lambda x: x["saisie"], reverse=True)
    if not neuves:
        return ""
    debut = "Nouvelle note" if len(neuves) == 1 else "Nouvelles notes"
    return f"{debut} : " + " ; ".join(f"{x['matiere']} {D._note_txt(x)}" + (f" ({x['devoir']})" if x["devoir"] else "") for x in neuves[:3]) + "."


def _agenda(d: dict) -> str:
    if not d:
        return ""
    autres = [e for e in d["elements"] if e["genre"] == "agenda" and not e["annule"]]
    if not autres:
        return ""
    morceaux = []
    for e in autres[:3]:
        if e["journee"]:
            morceaux.append(e["titre"])
        else:
            morceaux.append(f"{e['titre']} à {_h(datetime.datetime.fromisoformat(e['debut']))}")
    return "À l'agenda : " + ", ".join(morceaux) + ("…" if len(autres) > 3 else ".")


def _rappels(now) -> str:
    """Les rappels des sept jours, quand il y en a après aujourd'hui (ceux du jour sont déjà dans l'agenda)."""
    point = sys.modules.get("happy_point")
    liste = [x for x in point._rappels_a_venir(now) if x[0].date() > now.date()] if point else []
    return point.phrase_rappels(now, liste) if liste else ""


def point_du_matin(maintenant=None) -> str:
    """Le point du jour en phrases courtes, sans IA et sans rien inventer."""
    now = maintenant or datetime.datetime.now()
    E = _emploi()
    d = None
    if E:
        try:
            d = E.journee(now.date(), now)
        except Exception:
            _core.logger.exception("Point du matin : journée illisible.")
    morceaux = [_salut(now), _meteo(), _ecole(d), _a_rendre(now.date()), _notes(now.date()), _agenda(d), _rappels(now)]
    texte = " ".join(m for m in morceaux if m)
    if len(texte) <= len(morceaux[0]) + 1:
        texte += " Rien de prévu aujourd'hui."
    return texte


# ------------------------------------------------------------------ déclenchement
def doit_parler(maintenant=None, cfg=None) -> bool:
    now = maintenant or datetime.datetime.now()
    cfg = cfg if cfg is not None else _core.CONFIG
    if not cfg.get("matin_auto", True) or cfg.get("matin_dernier") == now.date().isoformat():
        return False
    try:
        h, m = (int(x) for x in str(cfg.get("matin_debut", "06:00")).split(":")[:2])
        debut = datetime.time(h, m)
    except ValueError:
        debut = datetime.time(6, 0)
    return debut <= now.time() < FIN


def _present() -> bool:
    pc = sys.modules.get("happy_pc")
    f = getattr(pc, "inactivite_secondes", None)
    try:
        return f is None or f() < PRESENCE_S
    except Exception:
        return True


def _montrer(now):
    E = _emploi()
    if E:
        try:
            E.montrer_journee(now.date(), now)
        except Exception:
            _core.logger.exception("Point du matin : briefing visuel impossible.")


def lancer_matin(maintenant=None, dire=True) -> str:
    """Le point du matin, une fois : noté comme fait, briefing à l'écran, puis dit (ou mis de côté si occupé)."""
    now = maintenant or datetime.datetime.now()
    with _verrou:
        _core.CONFIG["matin_dernier"] = now.date().isoformat()
        _core.sauvegarder_config()
    pro = sys.modules.get("happy_proactif")
    niveau = pro.niveau() if pro and hasattr(pro, "niveau") else "normal"
    scene = getattr(_core, "_point", None)
    if dire and niveau == "normal" and scene is not None:
        joue = scene.jouer(now)                      # le point mis en scène, si la page est ouverte et assez grande
        if joue:
            _core.parler(joue)                       # déjà dit : écrit dans la conversation
            return joue
    texte = point_du_matin(now)
    _montrer(now)
    if dire:
        if niveau != "normal" and pro is not None:
            pro.differer(texte)
        else:
            try:
                _core.parler(texte)
            except Exception:
                _core.logger.exception("Point du matin : synthèse vocale impossible.")
    return texte


def _boucle(arret: threading.Event):
    attente = 20                                     # l'emploi du temps et les devoirs se lisent d'abord
    while not arret.wait(attente):
        attente = 30
        try:
            if doit_parler() and _present():
                lancer_matin()
        except Exception:
            _core.logger.exception("Point du matin : passage en échec.")


# ------------------------------------------------------------------ à la demande
_RE_POINT = re.compile(r"^(?:(?:hey |dis |ok )?happy[ ,]+)?(?:fais[- ]moi |fait[- ]moi |on fait |tu peux me faire )?"
                       r"(?:le |un |mon )?(?:point(?: du (?:matin|jour))?|briefing(?: du (?:matin|jour))?)(?: stp| s'il te plait)?$")
_RE_REGLE = re.compile(r"^(?:(?:hey |dis |ok )?happy[ ,]+)?(?P<v>active|reactive|remets|desactive|coupe|arrete)\s+(?:le\s+)?point du matin$")


def repondre(texte: str, maintenant=None):
    n = _n(texte).strip(" ?!.")
    m = _RE_REGLE.match(n)
    if m:
        actif = m.group("v") in ("active", "reactive", "remets")
        _core.CONFIG["matin_auto"] = actif
        _core.sauvegarder_config()
        return ("Point du matin activé : je te le fais chaque jour la première fois que tu es devant le PC."
                if actif else "Point du matin désactivé. Dis « fais-moi le point » quand tu veux.")
    if _RE_POINT.match(n):
        now = maintenant or datetime.datetime.now()
        _montrer(now)
        return point_du_matin(now)
    return None


def traiter_reflexe(t: str, original: str = ""):
    return repondre(original or t)


def enregistrer(core):
    global _core
    _core = core
    core.MODULES.append(sys.modules[__name__])
    for cle, val in (("matin_auto", True), ("matin_debut", "06:00"), ("matin_dernier", "")):
        core.CONFIG.setdefault(cle, val)
    core.INTERCEPTEURS_QUESTION.insert(0, repondre)
    if not os.environ.get("JARVIS_TEST"):
        threading.Thread(target=_boucle, args=(threading.Event(),), daemon=True, name="happy-matin").start()
