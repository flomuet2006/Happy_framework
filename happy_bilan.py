"""
H.A.P.P.Y. 6.0 -- LE BILAN DE LA SEMAINE
===========================================
Chaque dimanche soir (19:00 par défaut), HAPPY fait le point, SANS IA (rien n'est inventé, rien ne part en ligne) :
    * ton temps sur le PC par activité (travail, code, jeu, vidéo...) et l'écart avec la semaine d'avant ;
    * tes séances de concentration (Pomodoro) ;
    * les tâches terminées, ajoutées, et celles qui traînent depuis longtemps ;
    * ce qu'il a appris sur toi cette semaine (souvenirs), les missions faites ;
    * ce qui t'attend les 7 prochains jours (agenda).

Livré en notification sur le PC et le téléphone, dit à voix haute si tu es là (et hors heures calmes),
et gardé dans la page Mémoire (les 8 derniers). À la demande : « fais le bilan de ma semaine ».
"""
import datetime
import json
import os
import re
import threading
import time
import unicodedata

_core = None
_arret = threading.Event()
DOSSIER = "bilans"
GARDES = 8
NOMS = {"travail": "travail", "code": "code", "etudes": "cours", "jeu": "jeu", "video": "vidéo", "web": "navigation",
        "reseaux": "réseaux sociaux", "musique": "musique", "communication": "messages", "reunion": "réunions",
        "presentation": "présentations", "creation": "création", "autre": "autres usages"}
SANS_INTERET = {"inactif", "jarvis", "verrouille"}


def _norm(t: str) -> str:
    t = unicodedata.normalize("NFD", str(t or "").lower())
    return "".join(c for c in t if unicodedata.category(c) != "Mn")


def _lire(nom, defaut):
    try:
        with open(os.path.join(_core.DOSSIER_DONNEES, nom), "r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return defaut


def _duree(minutes: float) -> str:
    m = int(round(minutes))
    if m < 60:
        return f"{m} min"
    h, r = divmod(m, 60)
    return f"{h} h {r:02d}" if r else f"{h} h"


def _duree_parlee(minutes: float) -> str:
    m = int(round(minutes))
    if m < 60:
        return f"{m} minute{'s' if m > 1 else ''}"
    h, r = divmod(m, 60)
    return f"{h} heure{'s' if h > 1 else ''}" + (f" {r}" if r else "")


def _jours(fin: datetime.date, n=7) -> list:
    return [(fin - datetime.timedelta(days=i)).isoformat() for i in range(n)]


# ------------------------------------------------------------------ le calcul (fonction pure sur les fichiers)
def calculer(fin: datetime.date = None) -> dict:
    """Bilan des 7 jours qui finissent le jour `fin` (inclus), comparé aux 7 jours d'avant."""
    fin = fin or datetime.date.today()
    debut = fin - datetime.timedelta(days=6)
    semaine, avant = set(_jours(fin)), set(_jours(debut - datetime.timedelta(days=1)))
    b = {"du": debut.isoformat(), "au": fin.isoformat(), "semaine": "%d-S%02d" % fin.isocalendar()[:2],
         "cree": time.time()}

    # activité sur le PC (relevée par la proactivité)
    jours = (_lire("activite.json", {}) or {}).get("jours", {}) if isinstance(_lire("activite.json", {}), dict) else {}
    cats, cats_avant, apps, actifs = {}, {}, {}, 0
    for j, d in jours.items():
        if not isinstance(d, dict):
            continue
        cible = cats if j in semaine else cats_avant if j in avant else None
        if cible is None:
            continue
        total_jour = 0
        for c, m in (d.get("cats") or {}).items():
            if c in SANS_INTERET:
                continue
            cible[c] = cible.get(c, 0) + float(m or 0)
            total_jour += float(m or 0)
        if j in semaine:
            actifs += total_jour >= 10
            for a, m in (d.get("apps") or {}).items():
                apps[a] = apps.get(a, 0) + float(m or 0)
    total, total_avant = sum(cats.values()), sum(cats_avant.values())
    b["activite"] = {"total": round(total), "total_avant": round(total_avant), "jours_actifs": actifs,
                     "categories": [{"nom": NOMS.get(c, c), "cle": c, "minutes": round(m),
                                     "avant": round(cats_avant.get(c, 0))}
                                    for c, m in sorted(cats.items(), key=lambda x: -x[1]) if m >= 5][:6],
                     "applis": [{"nom": re.sub(r"\.exe$", "", a, flags=re.I), "minutes": round(m)}
                                for a, m in sorted(apps.items(), key=lambda x: -x[1])[:5] if m >= 5]}

    # concentration (Pomodoro)
    conc = _lire("concentration.json", [])
    conc = conc if isinstance(conc, list) else []
    f_sem = [x for x in conc if x.get("date") in semaine]
    f_av = [x for x in conc if x.get("date") in avant]
    b["concentration"] = {"minutes": round(sum(float(x.get("minutes", 0)) for x in f_sem)), "seances": len(f_sem),
                          "minutes_avant": round(sum(float(x.get("minutes", 0)) for x in f_av))}

    # tâches
    taches = _lire("taches.json", [])
    taches = [t for t in taches if isinstance(t, dict)] if isinstance(taches, list) else []
    faites = [t for t in taches if t.get("fait") and str(t.get("fini", ""))[:10] in semaine]
    ajoutees = [t for t in taches if str(t.get("date", ""))[:10] in semaine]
    restantes = [t for t in taches if not t.get("fait")]
    vieilles = sorted([t for t in restantes if str(t.get("date", ""))[:10] and str(t.get("date", ""))[:10] < debut.isoformat()],
                      key=lambda t: str(t.get("date", "")))
    b["taches"] = {"faites": [t["texte"] for t in faites][:8], "nb_faites": len(faites), "nb_ajoutees": len(ajoutees),
                   "nb_restantes": len(restantes),
                   "en_retard": [{"texte": t["texte"], "depuis": str(t.get("date", ""))[:10]} for t in vieilles[:3]]}

    # ce que HAPPY a appris (souvenirs) et les missions
    souv = _lire("souvenirs.json", [])
    souv = souv if isinstance(souv, list) else []
    b["souvenirs"] = [s.get("texte", "") for s in souv if isinstance(s, dict) and str(s.get("date", ""))[:10] in semaine][:5]
    miss = _lire("missions.json", [])
    lim0 = time.mktime(debut.timetuple())
    b["missions"] = [m.get("objectif", "")[:90] for m in (miss if isinstance(miss, list) else [])
                     if isinstance(m, dict) and m.get("etat") == "terminee" and (m.get("fin") or 0) >= lim0][:5]

    # la semaine qui vient (agenda local + Google si connecté)
    b["a_venir"] = []
    extras = getattr(_core, "_extras", None)
    if extras is not None and hasattr(extras, "consulter_agenda"):
        try:
            texte = extras.consulter_agenda("semaine")
            if texte and not texte.startswith("Rien"):
                b["a_venir"] = [l.lstrip("- ").strip() for l in texte.splitlines()[1:] if l.strip()][:6]
        except Exception:
            pass
    b["points"] = _points_forts(b)
    return b


def _ecart(a, b) -> int:
    return int(round(100 * (a - b) / b)) if b >= 30 else 0


def _points_forts(b: dict) -> list:
    """2 à 4 constats simples, sans jugement moral."""
    p = []
    act, conc, t = b["activite"], b["concentration"], b["taches"]
    if conc["minutes"] >= 25:
        e = _ecart(conc["minutes"], conc["minutes_avant"])
        p.append(f"{_duree(conc['minutes'])} de concentration en {conc['seances']} séance{'s' if conc['seances'] > 1 else ''}"
                 + (f" ({'+' if e > 0 else ''}{e} % par rapport à la semaine d'avant)" if e else "") + ".")
    if t["nb_faites"]:
        p.append(f"{t['nb_faites']} tâche{'s' if t['nb_faites'] > 1 else ''} terminée{'s' if t['nb_faites'] > 1 else ''}.")
    if act["categories"]:
        c = act["categories"][0]
        e = _ecart(c["minutes"], c["avant"])
        p.append(f"Activité principale : {c['nom']} ({_duree(c['minutes'])})"
                 + (f", {'+' if e > 0 else ''}{e} %" if abs(e) >= 15 else "") + ".")
    if t["en_retard"]:
        p.append(f"Une tâche attend depuis le {_date_fr(t['en_retard'][0]['depuis'])} : « {t['en_retard'][0]['texte']} ».")
    return p[:4]


def _date_fr(iso: str) -> str:
    try:
        d = datetime.date.fromisoformat(iso)
    except ValueError:
        return iso
    mois = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"]
    return f"{d.day} {mois[d.month - 1]}"


def texte_parle(b: dict) -> str:
    p = _core.interpellation() if _core and hasattr(_core, "interpellation") else ""
    morceaux = [f"Bilan de ta semaine{p}."]
    act = b["activite"]
    if act["total"] >= 30:
        top = ", ".join(f"{_duree_parlee(c['minutes'])} de {c['nom']}" for c in act["categories"][:3])
        morceaux.append(f"Environ {_duree_parlee(act['total'])} sur le PC : {top}.")
    else:
        morceaux.append("Je n'ai pas relevé beaucoup d'activité sur le PC cette semaine.")
    c = b["concentration"]
    if c["minutes"] >= 25:
        morceaux.append(f"{_duree_parlee(c['minutes'])} de concentration.")
    t = b["taches"]
    if t["nb_faites"]:
        morceaux.append(f"{t['nb_faites']} tâche{'s' if t['nb_faites'] > 1 else ''} terminée{'s' if t['nb_faites'] > 1 else ''}"
                        + (f", il en reste {t['nb_restantes']}." if t["nb_restantes"] else ", plus rien en attente."))
    elif t["nb_restantes"]:
        morceaux.append(f"Aucune tâche terminée, {t['nb_restantes']} en attente.")
    if t["en_retard"]:
        morceaux.append(f"La plus ancienne : « {t['en_retard'][0]['texte']} ».")
    if b["a_venir"]:
        morceaux.append(f"La semaine prochaine : {' ; '.join(b['a_venir'][:3])}.")
    return " ".join(morceaux)


# ------------------------------------------------------------------ stockage + livraison
def _dossier() -> str:
    d = os.path.join(_core.DOSSIER_DONNEES, DOSSIER)
    os.makedirs(d, exist_ok=True)
    return d


def sauver(b: dict):
    _core._ecrire_json_atomique(os.path.join(_dossier(), b["semaine"] + ".json"), b)
    fichiers = sorted(f for f in os.listdir(_dossier()) if f.endswith(".json"))
    for vieux in fichiers[:-GARDES]:
        try:
            os.remove(os.path.join(_dossier(), vieux))
        except OSError:
            pass


def historique() -> list:
    sortie = []
    try:
        for f in sorted((f for f in os.listdir(_dossier()) if f.endswith(".json")), reverse=True):
            try:
                with open(os.path.join(_dossier(), f), encoding="utf-8") as fh:
                    sortie.append(json.load(fh))
            except (OSError, ValueError):
                continue
    except OSError:
        pass
    return sortie


def livrer(b: dict = None, a_voix_haute: bool = True) -> dict:
    b = b or calculer()
    sauver(b)
    texte = texte_parle(b)
    resume = " ".join(b["points"]) or "Ton bilan de la semaine est prêt."
    try:
        _core.pousser_alerte("📊 Bilan de la semaine : " + resume[:160])
    except Exception:
        pass
    try:
        _core.evenement_interface("bilan_semaine", semaine=b["semaine"])
    except Exception:
        pass
    if a_voix_haute and hasattr(_core, "_alerter"):
        _core._alerter(texte, differable=True)
    else:
        _core.notifier("Ton bilan de la semaine est prêt (page Mémoire).", "info")
    return b


def _heure():
    m = re.match(r"^\s*(\d{1,2})[:h](\d{2})?\s*$", str(_core.CONFIG.get("bilan_semaine_heure", "19:00")))
    try:
        return datetime.time(min(23, int(m[1])), min(59, int(m[2] or 0))) if m else datetime.time(19, 0)
    except ValueError:
        return datetime.time(19, 0)


def a_livrer(maintenant: datetime.datetime = None) -> bool:
    """Dimanche (ou plus tard si le PC était éteint), après l'heure réglée, une seule fois par semaine."""
    if not _core.CONFIG.get("bilan_semaine_actif", True):
        return False
    n = maintenant or datetime.datetime.now()
    jour_cible = int(_core.CONFIG.get("bilan_semaine_jour", 6))          # 0 = lundi ... 6 = dimanche
    # la semaine « due » : la plus récente occurrence du jour cible à l'heure réglée, passée
    recul = (n.weekday() - jour_cible) % 7
    due = datetime.datetime.combine(n.date() - datetime.timedelta(days=recul), _heure())
    if due > n:
        due -= datetime.timedelta(days=7)
    cle = "%d-S%02d" % due.date().isocalendar()[:2]
    if _core.CONFIG.get("bilan_semaine_dernier") == cle:
        return False
    if n - due > datetime.timedelta(days=2):           # PC éteint tout le week-end : pas de bilan périmé le jeudi
        return False
    return True


def _boucle():
    _arret.wait(90)
    while not _arret.is_set():
        try:
            if a_livrer():
                b = calculer()
                _core.CONFIG["bilan_semaine_dernier"] = b["semaine"]
                _core.sauvegarder_config()
                livrer(b)
        except Exception:
            _core.logger.exception("Bilan de la semaine en échec.")
        _arret.wait(300)


# ------------------------------------------------------------------ voix, réglages, interface
_RE_BILAN = re.compile(r"bilan (de |d[eu] )?(ma |la |cette )?semaine|r[ée]sum[ée] de (ma |la )semaine|comment s.est pass[ée]e? (ma|la|cette) semaine", re.I)


def traiter_reflexe(t: str, original: str = ""):
    if _RE_BILAN.search(_norm(original or t)) or _RE_BILAN.search(original or t or ""):
        b = calculer()
        sauver(b)
        return texte_parle(b)
    return None


def etat() -> dict:
    return {"actif": bool(_core.CONFIG.get("bilan_semaine_actif", True)), "heure": _heure().strftime("%H:%M"),
            "jour": int(_core.CONFIG.get("bilan_semaine_jour", 6)), "historique": historique()}


def regler(cle: str, valeur=None) -> dict:
    if cle == "actif":
        _core.CONFIG["bilan_semaine_actif"] = bool(valeur)
    elif cle == "heure":
        m = re.match(r"^\s*(\d{1,2})[:h](\d{2})?\s*$", str(valeur or ""))
        if not m:
            return {"ok": False, "message": "Heure invalide (format 19:00)."}
        _core.CONFIG["bilan_semaine_heure"] = "%02d:%02d" % (min(23, int(m[1])), min(59, int(m[2] or 0)))
    elif cle == "jour":
        try:
            _core.CONFIG["bilan_semaine_jour"] = max(0, min(6, int(valeur)))
        except (TypeError, ValueError):
            return {"ok": False, "message": "Jour invalide."}
    elif cle == "maintenant":
        b = calculer()
        sauver(b)
        return {"ok": True, "bilan": b}
    else:
        return {"ok": False, "message": "Réglage inconnu."}
    _core.sauvegarder_config()
    return {"ok": True}


def enregistrer(core):
    import sys
    global _core
    _core = core
    for cle, val in (("bilan_semaine_actif", True), ("bilan_semaine_heure", "19:00"), ("bilan_semaine_jour", 6),
                     ("bilan_semaine_dernier", "")):
        core.CONFIG.setdefault(cle, val)
    core.MODULES.append(sys.modules[__name__])
    if not os.environ.get("JARVIS_SANS_BILAN"):
        threading.Thread(target=_boucle, daemon=True, name="jarvis-bilan-semaine").start()
