"""
H.A.P.P.Y. -- EMPLOI DU TEMPS ET AGENDA QUI SE REMPLIT TOUT SEUL
==================================================================
1. L'emploi du temps du lycée, en ligne (lien iCal de Pronote, Hyperplanning, ENT, Google Agenda…)
   * Réglages › Agenda › « Emploi du temps (lien iCal) », ou « mon emploi du temps c'est https://… ».
   * Relu toutes les 20 minutes : un cours déplacé ou annulé dans les 48 h est signalé tout de suite.
   * Ses cours apparaissent dans l'agenda de HAPPY (« qu'est-ce que j'ai demain ? »), dans le brief du matin…
   * « qu'est-ce que j'ai maintenant ? », « c'est quoi mon prochain cours ? », « je finis à quelle heure ? »
   * Préavis avant chaque cours (10 min par défaut, réglable ; 0 = sans) : « Dans 10 min : PHP, salle B204. »
   Seule l'adresse que TU donnes est lue ; rien n'est envoyé. Le lien iCal donne accès à ton emploi du temps :
   il est gardé dans config.json, sur ce PC.

2. L'agenda se remplit à partir de tes discussions
   * Tu dis « j'ai un oral de PHP jeudi à 10h » ou « je dois rendre le TP pour vendredi » en parlant d'autre chose :
     HAPPY repère le rendez-vous (sans IA, rien ne part en ligne) et te PROPOSE de l'ajouter : bouton dans la
     conversation du PC, notification à boutons sur le téléphone. Rien n'est ajouté sans ton « oui ».
   * Pas de proposition pour une date passée, un doublon de ton agenda, ou quand tu viens de l'ajouter toi-même.
   Désactivable : "emploi_detection": false.

3. EcoleDirecte (pas de lien iCal pour les élèves) : happy_ecoledirecte se connecte avec ton compte et fournit
   les cours à la place du lien. Au lancement puis toutes les 30 min : « Pour info, ton cours de … a été déplacé ».
"""
import datetime
import hashlib
import json
import os
import re
import sys
import threading
import time
import unicodedata

_core = None
_verrou = threading.RLock()
CACHE = "emploi.json"
INTERVALLE_S = 20 * 60
FENETRE_JOURS = (-1, 60)
_propositions = {}                   # id -> {"genre", "titre", "quand", "exp"}
_dernier_ajout_ia = [0.0]            # l'IA vient d'ajouter un événement / une tâche : pas de proposition en double
_annonces = set()                    # préavis déjà donnés (uid + début)
_etat = {"maj": 0.0, "message": "", "nb": 0}


def _n(t) -> str:
    t = unicodedata.normalize("NFD", str(t or "").lower().replace("’", "'"))
    return "".join(c for c in t if unicodedata.category(c) != "Mn")


def _outils():
    return sys.modules.get("happy_outils")


def _ed():
    """happy_ecoledirecte, s'il est chargé."""
    return sys.modules.get("happy_ecoledirecte")


def _devoirs():
    """happy_devoirs (devoirs et notes EcoleDirecte), s'il est chargé."""
    return sys.modules.get("happy_devoirs")


def _ed_relie() -> bool:
    ed = _ed()
    try:
        return bool(ed and ed.relie())
    except Exception:
        return False


def source_relie() -> bool:
    """Un emploi du temps de l'école est configuré (lien iCal ou EcoleDirecte)."""
    return bool(url_valide(_core.CONFIG.get("emploi_ical", ""))) or _ed_relie()


def source_ok() -> bool:
    """Un emploi du temps de l'école a VRAIMENT été lu (un lien qui n'a jamais marché ne compte pas)."""
    return _ed_relie() or bool(url_valide(_core.CONFIG.get("emploi_ical", "")) and _cache().get("maj"))


# ================================================================== iCal
def url_valide(url: str) -> str:
    """Adresse iCal acceptée (https, ou webcal:// réécrit en https), sinon ""."""
    u = str(url or "").strip()
    if u.lower().startswith("webcal://"):
        u = "https://" + u[9:]
    return u if re.match(r"^https://[^\s/@]+\.[^\s/@]+/\S*$", u) and len(u) < 2000 else ""


def _deplier(texte: str) -> list:
    lignes = []
    for l in texte.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        if l[:1] in (" ", "\t") and lignes:
            lignes[-1] += l[1:]
        elif l:
            lignes.append(l)
    return lignes


def _texte_ics(v: str) -> str:
    return v.replace("\\n", " ").replace("\\N", " ").replace("\\,", ",").replace("\\;", ";").replace("\\\\", "\\").strip()


def _date_ics(valeur: str, params: dict):
    """(datetime local naïf, toute_journee) ; UTC (Z) et TZID convertis à l'heure de ce PC."""
    v = valeur.strip()
    if params.get("VALUE") == "DATE" or re.fullmatch(r"\d{8}", v):
        return datetime.datetime.strptime(v[:8], "%Y%m%d"), True
    m = re.fullmatch(r"(\d{8})T(\d{4})(\d{2})?(Z)?", v)
    if not m:
        raise ValueError(v)
    dt = datetime.datetime.strptime(m[1] + m[2] + (m[3] or "00"), "%Y%m%d%H%M%S")
    if m[4]:
        return dt.replace(tzinfo=datetime.timezone.utc).astimezone().replace(tzinfo=None), False
    tz = params.get("TZID")
    if tz:
        try:
            from zoneinfo import ZoneInfo
            return dt.replace(tzinfo=ZoneInfo(tz.strip('"'))).astimezone().replace(tzinfo=None), False
        except Exception:
            pass                                   # fuseau inconnu ici : on le prend comme l'heure locale
    return dt, False


def analyser_ics(texte: str) -> list:
    """Liste de cours/événements : {"uid", "debut", "fin", "titre", "lieu", "annule", "journee"} (dates ISO)."""
    sortie, ev = [], None
    for ligne in _deplier(texte):
        if ligne == "BEGIN:VEVENT":
            ev = {}
            continue
        if ligne == "END:VEVENT":
            if ev and "DTSTART" in ev:
                try:
                    debut, journee = _date_ics(*ev["DTSTART"])
                    fin = _date_ics(*ev["DTEND"])[0] if "DTEND" in ev else debut + datetime.timedelta(hours=0 if journee else 1)
                    titre = _texte_ics(ev.get("SUMMARY", ("", {}))[0]) or "(sans titre)"
                    statut = ev.get("STATUS", ("", {}))[0].upper()
                    annule = statut == "CANCELLED" or bool(re.search(r"\b(annul|prof\.? absent|absence du prof|cours supprim)", _n(titre)))
                    item = {"uid": ev.get("UID", ("", {}))[0] or hashlib.sha1((titre + str(debut)).encode()).hexdigest()[:16],
                            "debut": debut.isoformat(timespec="minutes"), "fin": fin.isoformat(timespec="minutes"),
                            "titre": titre[:160], "lieu": _texte_ics(ev.get("LOCATION", ("", {}))[0])[:80],
                            "annule": annule, "journee": journee}
                    if "RRULE" in ev:
                        item["_rrule"] = ev["RRULE"][0]
                        exclus = []
                        for v, prm in ev.get("EXDATE", []):
                            for morceau in v.split(","):
                                try:
                                    exclus.append(_date_ics(morceau, prm)[0].isoformat(timespec="minutes"))
                                except ValueError:
                                    pass
                        item["_exdates"] = exclus
                    if "RECURRENCE-ID" in ev:
                        item["_recid"] = _date_ics(*ev["RECURRENCE-ID"])[0].isoformat(timespec="minutes")
                    sortie.append(item)
                except (ValueError, KeyError):
                    pass
            ev = None
            continue
        if ev is None or ":" not in ligne:
            continue
        tete, valeur = ligne.split(":", 1)
        nom, *brut = tete.split(";")
        params = dict(p.split("=", 1) for p in brut if "=" in p)
        if nom.upper() in ("DTSTART", "DTEND", "SUMMARY", "LOCATION", "UID", "STATUS", "RRULE", "RECURRENCE-ID"):
            ev[nom.upper()] = (valeur, {k.upper(): v for k, v in params.items()})
        elif nom.upper() == "EXDATE":
            ev.setdefault("EXDATE", []).append((valeur, {k.upper(): v for k, v in params.items()}))
    return sortie


_JOURS_ICS = {"MO": 0, "TU": 1, "WE": 2, "TH": 3, "FR": 4, "SA": 5, "SU": 6}


def deplier_repetitions(liste: list, debut, fin) -> list:
    """Événements qui se répètent (agendas perso : Apple, Google…) -> une occurrence par date entre debut et fin.
    Gère FREQ DAILY/WEEKLY/MONTHLY/YEARLY, INTERVAL, COUNT, UNTIL, BYDAY (hebdo), EXDATE et les occurrences
    modifiées une seule fois (RECURRENCE-ID). Une règle plus exotique : seule la première date est gardée."""
    modifiees = {(e["uid"], e["_recid"]) for e in liste if e.get("_recid")}
    sortie = []
    for e in liste:
        regle = e.pop("_rrule", None)
        exclus = set(e.pop("_exdates", []) or [])
        e.pop("_recid", None)
        if not regle:
            sortie.append(e)
            continue
        r = dict(x.split("=", 1) for x in regle.upper().split(";") if "=" in x)
        d0 = datetime.datetime.fromisoformat(e["debut"])
        duree = datetime.datetime.fromisoformat(e["fin"]) - d0
        pas = max(1, int(r.get("INTERVAL", "1") or 1))
        compte = int(r["COUNT"]) if r.get("COUNT", "").isdigit() else None
        jusqua = None
        if r.get("UNTIL"):
            try:
                jusqua = _date_ics(r["UNTIL"], {})[0]
            except ValueError:
                pass
        freq = r.get("FREQ", "")
        jours = sorted(_JOURS_ICS[j[-2:]] for j in r.get("BYDAY", "").split(",") if j[-2:] in _JOURS_ICS) if freq == "WEEKLY" else []
        dates, n, k = [], 0, 0
        while k < 3000:
            if freq == "DAILY":
                lot = [d0 + datetime.timedelta(days=k * pas)]
            elif freq == "WEEKLY":
                lundi = d0 - datetime.timedelta(days=d0.weekday()) + datetime.timedelta(weeks=k * pas)
                lot = [lundi + datetime.timedelta(days=j) for j in (jours or [d0.weekday()])]
                lot = [x for x in lot if x >= d0]
            elif freq == "MONTHLY":
                m = d0.month - 1 + k * pas
                try:
                    lot = [d0.replace(year=d0.year + m // 12, month=m % 12 + 1)]
                except ValueError:
                    lot = []                         # 31 d'un mois qui n'en a pas : sauté, comme dans les agendas
            elif freq == "YEARLY":
                try:
                    lot = [d0.replace(year=d0.year + k * pas)]
                except ValueError:
                    lot = []
            else:
                lot = [d0] if k == 0 else []
                if k > 0:
                    break
            k += 1
            fini = False
            for x in lot:
                if (jusqua and x > jusqua) or (compte is not None and n >= compte):
                    fini = True
                    break
                n += 1
                dates.append(x)
            if fini or (lot and lot[0] > fin) or (not lot and k > 400):
                break
        for x in dates:
            iso = x.isoformat(timespec="minutes")
            if iso in exclus or (e["uid"], iso) in modifiees or x + duree < debut or x > fin:
                continue
            sortie.append({**e, "uid": f"{e['uid']}@{x:%Y%m%dT%H%M}", "debut": iso, "fin": (x + duree).isoformat(timespec="minutes")})
    return sortie


def _chemin() -> str:
    return os.path.join(_core.DOSSIER_DONNEES, CACHE)


def _cache() -> dict:
    try:
        with open(_chemin(), encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def cours() -> list:
    return _cache().get("cours", [])


# ------------------------------------------------------------------ agenda perso (Apple iCloud, Google, Outlook…)
CACHE_PERSO = "agenda_perso.json"
_etat_perso = {"message": ""}


def _chemin_perso() -> str:
    return os.path.join(_core.DOSSIER_DONNEES, CACHE_PERSO)


def perso() -> list:
    try:
        with open(_chemin_perso(), encoding="utf-8") as f:
            d = json.load(f)
        return d.get("evenements", []) if isinstance(d, dict) else []
    except (OSError, ValueError):
        return []


def actualiser_perso() -> dict:
    """Relit l'agenda perso (lien iCal en lecture seule). Les événements qui se répètent sont dépliés."""
    url = url_valide(_core.CONFIG.get("agenda_perso_ical", ""))
    if not url:
        return {"ok": False, "message": ""}
    try:
        import requests
        r = requests.get(url, timeout=20, headers={"User-Agent": "HAPPY-agenda"})
        r.raise_for_status()
        if len(r.content) > 8_000_000 or "BEGIN:VCALENDAR" not in r.text[:2000]:
            raise ValueError("ce lien ne renvoie pas un calendrier iCal")
        now = datetime.datetime.now()
        debut, fin = now - datetime.timedelta(days=1), now + datetime.timedelta(days=FENETRE_JOURS[1])
        liste = deplier_repetitions(analyser_ics(r.text), debut, fin)
        liste = sorted((e for e in liste if datetime.datetime.fromisoformat(e["fin"]) >= debut
                        and datetime.datetime.fromisoformat(e["debut"]) <= fin and not e["annule"]), key=lambda e: e["debut"])
    except Exception as e:
        _etat_perso["message"] = f"Agenda perso injoignable ({str(e)[:120]})."
        return {"ok": False, "message": _etat_perso["message"]}
    _core._ecrire_json_atomique(_chemin_perso(), {"maj": time.time(), "evenements": liste[:2000]})
    _etat_perso["message"] = ""
    return {"ok": True, "message": f"Agenda perso à jour : {len(liste)} événements."}


def source_perso(debut, fin):
    """Pour consulter_agenda : l'agenda perso, avec le lieu."""
    for e in perso():
        d, f = datetime.datetime.fromisoformat(e["debut"]), datetime.datetime.fromisoformat(e["fin"])
        if (debut <= d < fin) or (e["journee"] and d < fin and f > debut):
            lieu = f" ({e['lieu']})" if e.get("lieu") else ""
            yield max(d, debut) if e["journee"] else d, f"{e['titre']}{lieu}", e["journee"]


def actualiser(signaler: bool = True) -> dict:
    """Relit l'emploi du temps en ligne. Signale les cours annulés ou déplacés dans les 48 h."""
    url = url_valide(_core.CONFIG.get("emploi_ical", ""))
    par_ed = _ed_relie()                             # EcoleDirecte connecté : il passe avant un lien iCal
    if not url and not par_ed:
        _etat.update(message="", nb=0)
        return {"ok": False, "message": "Aucun emploi du temps relié : colle ton lien iCal ou connecte EcoleDirecte (Réglages › Agenda)."}
    now = datetime.datetime.now()
    try:
        if par_ed:
            liste = _ed().cours(now.date() - datetime.timedelta(days=1), now.date() + datetime.timedelta(days=35))   # 5 semaines : au-delà des vacances
        else:
            import requests
            r = requests.get(url, timeout=20, headers={"User-Agent": "HAPPY-agenda"})
            r.raise_for_status()
            if len(r.content) > 8_000_000 or "BEGIN:VCALENDAR" not in r.text[:2000]:
                raise ValueError("ce lien ne renvoie pas un calendrier iCal")
            liste = deplier_repetitions(analyser_ics(r.text), now - datetime.timedelta(days=1), now + datetime.timedelta(days=FENETRE_JOURS[1]))
    except Exception as e:
        _etat["message"] = f"{'EcoleDirecte' if par_ed else 'Emploi du temps'} injoignable ({str(e)[:140]})."
        return {"ok": False, "message": _etat["message"]}
    debut, fin = now + datetime.timedelta(days=FENETRE_JOURS[0]), now + datetime.timedelta(days=FENETRE_JOURS[1])
    liste = sorted((c for c in liste if debut <= datetime.datetime.fromisoformat(c["debut"]) <= fin), key=lambda c: c["debut"])
    with _verrou:
        ancien = _cache()
        anciens = {c["uid"]: c for c in ancien.get("cours", [])}
        dits = set(ancien.get("annonces", []))
        changements, cles = _changements(anciens, liste, now, dits) if signaler else ([], [])
        dits = sorted(k for k in dits | set(cles) if k[-16:] >= (now - datetime.timedelta(days=2)).isoformat(timespec="minutes"))
        _core._ecrire_json_atomique(_chemin(), {"maj": time.time(), "cours": liste, "annonces": dits[-200:]})
    _etat.update(maj=time.time(), message="", nb=len(liste))
    for texte in changements:
        _alerter(texte)
    return {"ok": True, "message": f"Emploi du temps à jour : {len(liste)} cours ou événements.", "changements": changements}


def _heures(c) -> str:
    d, f = datetime.datetime.fromisoformat(c["debut"]), datetime.datetime.fromisoformat(c["fin"])
    return f"de {d.hour}h{d.minute:02d} à {f.hour}h{f.minute:02d}".replace("h00", "h")


def _changements(anciens: dict, liste: list, now, dits=frozenset()):
    """Cours des 48 prochaines heures annulés, déplacés ou modifiés, jamais annoncés deux fois.
    Compare avec la dernière lecture (même si HAPPY était éteint entre-temps) et lit les marques
    « annulé / modifié » données par l'école. -> (phrases, clés annoncées)."""
    O = _outils()
    limite = now + datetime.timedelta(hours=48)
    sortie, cles = [], []
    for c in liste:
        d = datetime.datetime.fromisoformat(c["debut"])
        if c.get("journee") or not (now <= d <= limite):
            continue
        a = anciens.get(c["uid"])
        quand = O._quand_fr(d, now).split(" à ")[0] if O else c["debut"][:10]
        salle = f", salle {c['lieu']}" if c.get("lieu") else ""
        if c["annule"] and not (a and a.get("annule")):
            genre = "annule"
            texte = f"Pour info, ton cours de {c['titre']} {quand} {_heures(c)} est annulé."
        elif a and not c["annule"] and (a["debut"] != c["debut"] or a.get("fin") != c.get("fin")):
            genre = "deplace"
            texte = (f"Pour info, ton cours de {c['titre']} {_heures(a)} a été déplacé : "
                     f"maintenant {quand} {_heures(c)}{salle}.")
        elif a and not c["annule"] and (a.get("lieu") or "") != (c.get("lieu") or ""):
            genre = "salle"
            texte = f"Pour info, ton cours de {c['titre']} {quand} {_heures(c)} change de salle{salle or ' (salle non précisée)'}."
        elif c.get("modifie") and not (a and a.get("modifie")):
            genre = "modifie"
            texte = f"Pour info, ton cours de {c['titre']} {quand} {_heures(c)} a été modifié par l'école{salle}."
        else:
            continue
        cle = f"{genre}|{c['uid']}|{c['debut']}"
        if cle in dits:
            continue
        cles.append(cle)
        sortie.append(texte)
    return sortie[:5], cles


def _alerter(texte: str):
    alerter = getattr(_core, "_alerter", None)
    try:
        if alerter:
            alerter(texte, urgent=True)
        else:
            _core.notifier(texte, "info")
    except Exception:
        _core.logger.exception("Emploi du temps : alerte impossible.")


def vacances(jour, maintenant=None):
    """Déduit des VRAIS cours : ce jour n'a pas cours et il n'y en a aucun pendant au moins 5 jours de semaine
    jusqu'au prochain -> {"jusqua": "AAAA-MM-JJ", "reprise": "lundi 4 janvier · 8h", "cours", "lieu"}, sinon None.
    Un simple week-end ne compte pas ; sans emploi du temps lu, rien n'est déduit."""
    if not source_ok():
        return None
    now = maintenant or datetime.datetime.now()
    utiles = [c for c in cours() if not c["annule"] and not c["journee"]]
    if not utiles or any(datetime.datetime.fromisoformat(c["debut"]).date() == jour for c in utiles):
        return None
    suite = sorted((c for c in utiles if datetime.datetime.fromisoformat(c["debut"]).date() > jour), key=lambda c: c["debut"])
    if not suite:
        return None
    d = datetime.datetime.fromisoformat(suite[0]["debut"])
    ouvres = sum(1 for k in range((d.date() - jour).days) if (jour + datetime.timedelta(days=k)).weekday() < 5)
    if ouvres < 5:
        return None
    return {"jusqua": d.date().isoformat(), "reprise": f"{_nom_jour(d.date(), now)[1]} · {d.hour}h{d.minute:02d}".replace("h00", "h"),
            "cours": suite[0]["titre"], "lieu": suite[0].get("lieu", "")}


def source_agenda(debut, fin):
    """Pour consulter_agenda (happy_outils.SOURCES_AGENDA) : (datetime, intitulé, toute_journée)."""
    v = vacances(debut.date()) if (fin - debut) <= datetime.timedelta(days=8) else None
    if v:                                          # HAPPY le dit avant l'agenda perso
        yield debut, f"Vacances : pas de cours jusqu'au {v['reprise']} ({v['cours']})", True
    for c in cours():
        d = datetime.datetime.fromisoformat(c["debut"])
        if debut <= d < fin or (c["journee"] and debut.date() <= d.date() < fin.date()):
            salle = f" ({c['lieu']})" if c.get("lieu") else ""
            yield d, f"{c['titre']}{salle}{' — ANNULÉ' if c['annule'] else ''}", c["journee"]


def _boucle(arret: threading.Event):
    prochaine, attente = 0.0, 12                     # première lecture ~12 s après le lancement de HAPPY
    while not arret.wait(attente):
        attente = 30
        try:
            if (source_relie() or url_valide(_core.CONFIG.get("agenda_perso_ical", ""))) and time.time() >= prochaine:
                if source_relie():
                    actualiser()
                actualiser_perso()
                prochaine = time.time() + (INTERVALLE_S if url_valide(_core.CONFIG.get("emploi_ical", "")) else 30 * 60)
            _preavis()
        except Exception:
            _core.logger.exception("Emploi du temps : passage en échec.")


def _preavis(maintenant=None):
    """« Dans 10 min : PHP, salle B204. » une seule fois par cours."""
    minutes = int(_core.CONFIG.get("emploi_preavis_min", 10) or 0)
    if minutes <= 0:
        return []
    now = maintenant or datetime.datetime.now()
    dits = []
    for c in cours():
        if c["annule"] or c["journee"]:
            continue
        d = datetime.datetime.fromisoformat(c["debut"])
        cle = c["uid"] + c["debut"]
        if cle not in _annonces and now <= d <= now + datetime.timedelta(minutes=minutes):
            _annonces.add(cle)
            reste = max(1, round((d - now).total_seconds() / 60))
            salle = f", salle {c['lieu']}" if c.get("lieu") else ""
            texte = f"Dans {reste} min : {c['titre']}{salle}."
            _alerter(texte)
            dits.append(texte)
    return dits


# ------------------------------------------------------------------ « qu'est-ce que j'ai maintenant ? »
_RE_MAINTENANT = re.compile(r"(?:qu'est[- ]ce que j'ai|j'ai quoi|c'est quoi|quel(?:le)? (?:cours|salle)|je suis en quel(?:le)? (?:cours|salle)|j'ai cours de quoi)\s*(?:la\s+)?(?:maintenant|en ce moment|actuellement|la)?\s*\??$|"
                            r"^(?:je suis en quel(?:le)? (?:cours|salle)|j'ai cours (?:la|maintenant))")
_RE_ENSUITE = re.compile(r"(?:mon |le )?(?:prochain cours|cours suivant)|(?:qu'est[- ]ce que j'ai|j'ai quoi) (?:apres|ensuite|juste apres)")
_RE_FIN = re.compile(r"je (?:finis|termine|sors)(?: les cours)? a quelle heure|a quelle heure (?:je finis|je termine|finissent les cours)|quand est[- ]ce que je finis")


def _du_jour(now):
    return [c for c in cours() if not c["journee"] and datetime.datetime.fromisoformat(c["debut"]).date() == now.date() and not c["annule"]]


def _decrire(c) -> str:
    d, f = datetime.datetime.fromisoformat(c["debut"]), datetime.datetime.fromisoformat(c["fin"])
    salle = f", salle {c['lieu']}" if c.get("lieu") else ""
    return f"{c['titre']}{salle}, de {d.hour}h{d.minute:02d} à {f.hour}h{f.minute:02d}".replace("h00", "h")


def repondre(texte: str, maintenant=None):
    """Réponse rapide (maintenant / prochain cours / fin) + la frise de la journée dans la conversation."""
    r = _repondre(texte, maintenant)
    now = maintenant or datetime.datetime.now()
    try:
        jour = now.date() if r else jour_demande(texte, now)   # sinon l'IA répond, la frise s'affiche déjà
        if r and _RE_ENSUITE.search(_n(texte)):
            suite = [c for c in cours() if not c["annule"] and not c["journee"] and datetime.datetime.fromisoformat(c["debut"]) > now]
            if suite:
                jour = datetime.datetime.fromisoformat(suite[0]["debut"]).date()
        if jour:
            montrer_journee(jour, now)
    except Exception:
        _core.logger.exception("Frise de la journée : échec.")
    return r


def _repondre(texte: str, maintenant=None):
    if not cours():
        return None
    n = _n(texte).strip(" ?!.")
    n = re.sub(r"^(?:(?:hey |dis |ok )?happy[ ,]+)", "", n)
    now = maintenant or datetime.datetime.now()
    jour = _du_jour(now)
    if _RE_ENSUITE.search(n):
        suite = [c for c in cours() if not c["annule"] and not c["journee"] and datetime.datetime.fromisoformat(c["debut"]) > now]
        if not suite:
            return "Je ne vois plus de cours à venir dans ton emploi du temps."
        O = _outils()
        d = datetime.datetime.fromisoformat(suite[0]["debut"])
        quand = O._quand_fr(d, now) if O else suite[0]["debut"]
        salle = f", salle {suite[0]['lieu']}" if suite[0].get("lieu") else ""
        return f"Prochain cours : {suite[0]['titre']}{salle}, {quand}."
    if _RE_FIN.search(n):
        if not jour:
            return "Tu n'as pas cours aujourd'hui d'après ton emploi du temps."
        f = max(datetime.datetime.fromisoformat(c["fin"]) for c in jour)
        return (f"Tu as fini pour aujourd'hui (dernier cours jusqu'à {f.hour}h{f.minute:02d})." if f <= now
                else f"Tu finis à {f.hour}h{f.minute:02d} aujourd'hui.").replace("h00", "h")
    if _RE_MAINTENANT.search(n) and re.search(r"maintenant|en ce moment|actuellement|quel(?:le)? (?:cours|salle)|cours (?:la|de quoi)", n):
        encours = [c for c in jour if datetime.datetime.fromisoformat(c["debut"]) <= now < datetime.datetime.fromisoformat(c["fin"])]
        if encours:
            return "En ce moment : " + _decrire(encours[0]) + "."
        suite = [c for c in jour if datetime.datetime.fromisoformat(c["debut"]) > now]
        if suite:
            return "Pas de cours en ce moment. Ensuite : " + _decrire(suite[0]) + "."
        return "Pas de cours en ce moment, et plus rien aujourd'hui."
    return None


def traiter_reflexe(t: str, original: str = ""):
    return repondre(original or t)


# ================================================================== l'agenda se remplit à partir des discussions
_EVENEMENTS = (r"oral|partiel|examen|exam|controle|ds|devoir surveille|interro|epreuve|soutenance|bts blanc|e4|e5|e6|"
               r"rendez[- ]vous|rdv|entretien|reunion|stage|conseil de classe|journee portes ouvertes|jpo|"
               r"dentiste|medecin|docteur|kine|ophtalmo|coiffeur|permis|code|match|entrainement|anniversaire|"
               r"soiree|concert|resto|restaurant|diner|train|avion|vol|cine|cinema|seance")
_RE_EVENEMENT = re.compile(rf"\b(?:j'ai|j ai|on a|il y a|y a|y'a|nous avons|je passe|je vais|j'irai|je dois aller)\b[^.?!]{{0,40}}?\b(?:un |une |le |la |l'|mon |ma |mes |des |au |a la |chez (?:le |la )?)?(?P<ev>{_EVENEMENTS})\b")
_RE_RENDU = re.compile(r"\b(?:je dois|il faut que je|faut que je|j'ai a|je dois encore)\s+(?P<v>rendre|finir|terminer|envoyer|reviser|preparer|imprimer)\b")
_RE_ORDRE = re.compile(r"^(?:(?:hey |dis |ok )?happy[ ,]+)?(?:ajoute|note|mets|rappelle|programme|cree|enleve|supprime|annule)\b")


def _date_dans(phrase: str):
    """(titre sans la date, date comprise) ou (None, None)."""
    Q, O = sys.modules.get("happy_quotidien"), _outils()
    if Q is None or O is None:
        return None, None
    titre, quand = Q._separer_quand(phrase)
    if not quand:
        return None, None
    dt = O.analyser_quand(quand)
    return (titre, dt) if dt else (None, None)


def detecter(texte: str, maintenant=None):
    """Rendez-vous ou rendu repéré dans une phrase de l'utilisateur : {"genre", "titre", "quand"} ou None."""
    now = maintenant or datetime.datetime.now()
    n = _n(texte)
    if _RE_ORDRE.search(n.strip()):
        return None                                 # c'est une demande : HAPPY la traite déjà
    for phrase in re.split(r"(?<=[.!?;])\s+|\s+(?:et|mais|puis)\s+(?=(?:j'ai|je|on|il|y))", texte):
        p = _n(phrase)
        m = _RE_EVENEMENT.search(p)
        r = _RE_RENDU.search(p) if not m else None
        if not (m or r):
            continue
        titre, dt = _date_dans(phrase)
        if not dt or dt <= now or dt > now + datetime.timedelta(days=366):
            continue
        if m:
            debut = m.start("ev")
            brut = _n(titre)
            k = brut.find(m.group("ev"))
            reste = re.split(r"[,;:!?(]| - ", titre[k:] if k >= 0 else phrase[debut:])[0]
            intitule = " ".join(reste.split()[:6]).strip(" ,.;:!?")
            Q = sys.modules.get("happy_quotidien")
            intitule = Q._titre(intitule) if Q else intitule
            return {"genre": "evenement", "titre": intitule, "quand": dt.isoformat(timespec="minutes")}
        k = _n(titre).find(r.group("v"))
        intitule = " ".join(titre[k:].split()[:7]).strip(" ,.;:!?") if k >= 0 else r.group("v")
        intitule = re.sub(r"\s+(?:pour|avant|d'ici)$", "", intitule, flags=re.I)
        return {"genre": "tache", "titre": intitule[:1].upper() + intitule[1:], "quand": dt.isoformat(timespec="minutes")}
    return None


def _deja_la(p: dict) -> bool:
    O = _outils()
    if O is None:
        return True
    cle = set(_n(p["titre"]).split()) - {"le", "la", "les", "de", "du", "un", "une", "d'"}
    jour = p["quand"][:10]
    if p["genre"] == "evenement":
        for ev in O._lire("agenda.json", []):
            if str(ev.get("quand", ""))[:10] == jour and cle & set(_n(ev.get("titre", "")).split()):
                return True
        for c in cours():
            if c["debut"][:10] == jour and cle & set(_n(c["titre"]).split()):
                return True
    else:
        for t in O._lire("taches.json", []):
            if not t.get("fait") and len(cle & set(_n(t.get("texte", "")).split())) >= max(1, len(cle) // 2):
                return True
    return any(q["titre"] == p["titre"] and q["quand"] == p["quand"] for q in _propositions.values())


def apres_echange(question: str, reponse: str):
    """Après chaque échange : propose d'ajouter un rendez-vous dont tu as parlé (jamais sans ton accord)."""
    if not _core.CONFIG.get("emploi_detection", True) or time.time() - _dernier_ajout_ia[0] < 90:
        return
    p = detecter(question)
    if not p or _deja_la(p):
        return
    proposer(p)


def proposer(p: dict) -> str:
    O = _outils()
    ident = hashlib.sha1((p["genre"] + p["titre"] + p["quand"]).encode()).hexdigest()[:10]
    dt = datetime.datetime.fromisoformat(p["quand"])
    quand = O._quand_fr(dt) if O else p["quand"]
    with _verrou:
        for k in [k for k, v in _propositions.items() if v["exp"] < time.time()]:
            del _propositions[k]
        _propositions[ident] = {**p, "exp": time.time() + 24 * 3600}
    question = (f"Ajouter à ton agenda : « {p['titre']} », {quand} ?" if p["genre"] == "evenement"
                else f"Ajouter à tes tâches : « {p['titre']} », pour {quand.split(' à ')[0]} ?")
    try:
        _core.evenement_interface("agenda_propose", id=ident, genre=p["genre"], titre=p["titre"], quand=quand, question=question)
    except Exception:
        pass
    pousser = getattr(_core, "pousser_question", None)
    if pousser is not None:
        try:
            pousser("📅 " + question, "emploi", ident, [("oui", "Ajouter"), ("non", "Non merci")])
        except Exception:
            _core.logger.exception("Proposition d'agenda : notification impossible.")
    return ident


def repondre_proposition(ident: str, action: str) -> str:
    with _verrou:
        p = _propositions.pop(str(ident or ""), None)
    if not p:
        return "Cette proposition a déjà été traitée."
    if action != "oui":
        return "D'accord, je ne l'ajoute pas."
    O = _outils()
    if p["genre"] == "evenement":
        examen = re.search(r"oral|partiel|exam|controle|ds|interro|epreuve|soutenance|entretien", _n(p["titre"]))
        return O.ajouter_evenement(p["titre"], p["quand"], rappel_avant_minutes=60 if examen else 30)
    return O.ajouter_tache(p["titre"], echeance=p["quand"][:10])


def _apres_outil(nom, arguments, resultat, ok, ms):
    if ok and nom in ("ajouter_evenement", "ajouter_tache"):
        _dernier_ajout_ia[0] = time.time()
    elif ok and nom == "consulter_agenda":
        jour = jour_de_periode((arguments or {}).get("periode") or "aujourd'hui")
        if jour:
            montrer_journee(jour)


# ================================================================== frise de la journée (carte de la conversation)
# Quand tu demandes ton emploi du temps, la conversation affiche ta journée sur une frise : vrais cours (iCal),
# vrais rendez-vous de l'agenda de HAPPY, trait « maintenant » à l'heure du PC. Rien n'est inventé : une journée
# vide est montrée vide.
_JOURS = ("lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche")
_MOIS = ("janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre")
_RE_JOURNEE = re.compile(r"emploi du temps|\bedt\b|planning|\bmes cours\b|\bmon agenda\b|ma journee|"
                         r"(?:qu'est[- ]ce que j'ai|j'ai quoi|j'ai cours|c'est quoi mon programme|qu'est[- ]ce qu'il y a)"
                         r"\s+(?:de prevu\s+)?(?:aujourd'hui|demain|apres[- ]demain|ce matin|cet apres[- ]midi|cette apres[- ]midi|(?:ce |le )?(?:" + "|".join(_JOURS) + r"))")
_derniere_frise = {"jour": "", "t": 0.0}


def jour_de_periode(periode: str, maintenant=None):
    """Le jour visé par « aujourd'hui », « demain », « jeudi »… ; None pour une semaine, un mois, « à venir »."""
    now = maintenant or datetime.datetime.now()
    p = _n(periode or "")
    if re.search(r"semaine|mois|\b7\b|\btout|prochains|a venir", p):
        return None
    if re.search(r"apres[- ]demain", p):
        return now.date() + datetime.timedelta(days=2)
    if "demain" in p:
        return now.date() + datetime.timedelta(days=1)
    for i, nom in enumerate(_JOURS):
        if re.search(rf"\b{nom}\b", p):
            ecart = (i - now.weekday()) % 7
            return now.date() + datetime.timedelta(days=ecart)
    O = _outils()
    if O is not None and hasattr(O, "_mois_seul") and O._mois_seul(_n(periode or "").replace("'", " "), now):
        return None                                  # « en janvier » : un mois entier, pas une journée
    if O is not None and re.search(r"\d", p):
        try:
            precis = O.analyser_quand(p, now)
            if precis:
                return precis.date()
        except Exception:
            pass
    return now.date()


def jour_demande(question: str, maintenant=None):
    """La question parle-t-elle de l'emploi du temps d'un jour ? -> ce jour, sinon None."""
    n = _n(question)
    if not _RE_JOURNEE.search(n) or re.search(r"https?://|webcal", n) or _RE_ORDRE.search(n.strip()):
        return None
    return jour_de_periode(n, maintenant)


def _nom_jour(jour, now) -> str:
    ecart = (jour - now.date()).days
    nom = {0: "aujourd'hui", 1: "demain", -1: "hier", 2: "après-demain"}.get(ecart)
    complet = f"{_JOURS[jour.weekday()]} {jour.day}{'er' if jour.day == 1 else ''} {_MOIS[jour.month - 1]}"
    return nom or complet, complet


def journee(jour=None, maintenant=None) -> dict:
    """La journée telle qu'elle est : cours de l'emploi du temps + événements de l'agenda de HAPPY."""
    now = maintenant or datetime.datetime.now()
    jour = jour or now.date()
    elements = []
    def _ajouter(genre, e):
        d = datetime.datetime.fromisoformat(e["debut"])
        f = datetime.datetime.fromisoformat(e["fin"]) if e.get("fin") else d
        dernier = (f - datetime.timedelta(minutes=1)).date() if f > d else d.date()
        if d.date() == jour:
            elements.append({"genre": genre, "titre": e["titre"], "lieu": e.get("lieu", ""), "debut": e["debut"],
                             "fin": e.get("fin", "") if f.date() == jour or e["journee"] else "",
                             "annule": bool(e.get("annule")), "journee": bool(e["journee"]) or dernier > d.date()})
        elif d.date() < jour <= dernier:               # stage, vacances, voyage : chaque jour jusqu'à la fin
            elements.append({"genre": genre, "titre": f"{e['titre']} (jusqu'au {dernier.day}/{dernier.month})",
                             "lieu": e.get("lieu", ""), "debut": datetime.datetime.combine(jour, datetime.time.min).isoformat(timespec="minutes"),
                             "fin": "", "annule": bool(e.get("annule")), "journee": True})
    for c in cours():
        _ajouter("cours", c)
    for e in perso():
        _ajouter("agenda", e)
    O = _outils()
    if O is not None:
        lies = set()
        for ev in O._lire("agenda.json", []):
            try:
                dt = datetime.datetime.fromisoformat(ev["quand"])
            except (KeyError, ValueError, TypeError):
                continue
            if ev.get("google_id"):
                lies.add(ev["google_id"])
            rep, n = ev.get("repete", "aucune"), 0
            while rep != "aucune" and dt.date() < jour and n < 800:
                dt, n = O._suivante(dt, rep), n + 1
            if dt.date() == jour:
                elements.append({"genre": "agenda", "titre": str(ev.get("titre", ""))[:160], "lieu": "",
                                 "debut": dt.isoformat(timespec="minutes"), "fin": "", "annule": False, "journee": False})
        debut = datetime.datetime.combine(jour, datetime.time.min)
        for source in getattr(O, "SOURCES_AGENDA", []):
            if source in (source_agenda, source_perso) or getattr(source, "_scolaire", False):
                continue                             # devoirs : montrés à part (« À rendre »)
            try:
                for item in source(debut, debut + datetime.timedelta(days=1)) or []:
                    if len(item) > 3 and item[3] in lies:
                        continue
                    elements.append({"genre": "agenda", "titre": str(item[1])[:160], "lieu": "",
                                     "debut": item[0].isoformat(timespec="minutes"), "fin": "", "annule": False,
                                     "journee": bool(item[2])})
            except Exception as e:
                _core.logger.warning("Frise : agenda externe indisponible : %s", str(e)[:200])
    elements.sort(key=lambda e: (not e["journee"], e["debut"]))
    horaires = [e for e in elements if not e["journee"]]
    debut_h, fin_h = 8, 18
    for e in horaires:
        d = datetime.datetime.fromisoformat(e["debut"])
        f = datetime.datetime.fromisoformat(e["fin"]) if e["fin"] else d
        debut_h = min(debut_h, d.hour)
        fin_h = 24 if f.date() > jour else max(fin_h, min(24, f.hour + (1 if f.minute else 0)))
    def _fini(e):
        f = datetime.datetime.fromisoformat(e["fin"] or e["debut"])
        return f <= now
    restants = sum(1 for e in horaires if not e["annule"] and not _fini(e))
    nom, complet = _nom_jour(jour, now)
    fin_jour = datetime.datetime.combine(jour, datetime.time.max)
    suivant = next((c for c in sorted(cours(), key=lambda c: c["debut"]) if not c["annule"] and not c["journee"]
                    and datetime.datetime.fromisoformat(c["debut"]) > max(fin_jour, now)), None)
    prochain = None
    if suivant:
        d = datetime.datetime.fromisoformat(suivant["debut"])
        prochain = {"titre": suivant["titre"], "lieu": suivant.get("lieu", ""), "debut": suivant["debut"],
                    "quand": f"{_nom_jour(d.date(), now)[0]} · {d.hour}h{d.minute:02d}".replace("h00", "h")}
    return {"jour": jour.isoformat(), "nom": nom, "date_fr": complet, "debut_h": debut_h, "fin_h": fin_h,
            "maintenant": now.isoformat(timespec="minutes"), "elements": elements, "restants": restants,
            "nb_cours": sum(1 for e in elements if e["genre"] == "cours" and not e["annule"] and not e["journee"]),
            "nb_agenda": sum(1 for e in elements if e["genre"] == "agenda"),
            "lien": source_ok(), "relier": False, "erreur": _etat["message"], "prochain_cours": prochain,
            "vacances": vacances(jour, now), **_scolaire(jour, now)}


def _scolaire(jour, now) -> dict:
    dv = _devoirs()
    if not dv:
        return {"devoirs": [], "devoirs_suite": None, "derniere_note": None, "scolaire": False}
    try:
        return dv.pour_journee(jour, now)
    except Exception:
        _core.logger.exception("Briefing : devoirs illisibles.")
        return {"devoirs": [], "devoirs_suite": None, "derniere_note": None, "scolaire": False}


def montrer_journee(jour=None, maintenant=None, relier=False):
    """Envoie la frise à la conversation (question + outil de l'IA dans la même minute = une seule carte).
    relier=True : le formulaire pour relier l'emploi du temps est montré même si un lien existe déjà."""
    d = journee(jour, maintenant)
    d["relier"] = bool(relier)
    if not relier and _derniere_frise["jour"] == d["jour"] and time.time() - _derniere_frise["t"] < 60:
        return d
    _derniere_frise.update(jour=d["jour"], t=time.time())
    _core.evenement_interface("emploi_journee", **d)
    return d


# ================================================================== écran et réglages
def etat() -> dict:
    url = url_valide(_core.CONFIG.get("emploi_ical", ""))
    return {"lien": bool(url), "relie": source_relie(), "hote": re.sub(r"^https://([^/]+)/.*$", r"\1", url) if url else "",
            "maj": _etat["maj"], "nb": len(cours()), "message": _etat["message"],
            "preavis": int(_core.CONFIG.get("emploi_preavis_min", 10) or 0),
            "detection": bool(_core.CONFIG.get("emploi_detection", True)),
            "propositions": [{"id": k, **{x: v[x] for x in ("genre", "titre", "quand")}} for k, v in _propositions.items()],
            "ecoledirecte": _ed().etat() if _ed() else None, "scolaire": _devoirs().etat() if _devoirs() else None,
            "perso": {"lien": bool(url_valide(_core.CONFIG.get("agenda_perso_ical", ""))),
                      "hote": re.sub(r"^https://([^/]+)/.*$", r"\1", url_valide(_core.CONFIG.get("agenda_perso_ical", ""))),
                      "nb": len(perso()), "message": _etat_perso["message"]}}


def regler(cle: str, valeur=None) -> dict:
    message = ""
    if cle == "lien":
        url = url_valide(valeur) if valeur else ""
        if valeur and not url:
            message = "Lien refusé : il doit commencer par https:// ou webcal:// (copie le lien iCal de Pronote ou de ton ENT)."
        else:
            avant = _core.CONFIG.get("emploi_ical", "")
            _core.CONFIG["emploi_ical"] = url
            _core.sauvegarder_config()
            if not url:
                try:
                    os.remove(_chemin())
                except OSError:
                    pass
                message = "Emploi du temps retiré."
            else:
                lu = actualiser(signaler=False)
                message = lu["message"]
                if not lu["ok"]:                     # un lien qui ne donne pas d'emploi du temps n'est pas gardé
                    _core.CONFIG["emploi_ical"] = avant if avant != url else ""
                    _core.sauvegarder_config()
                    _etat["message"] = ""
                    message += " Lien non gardé : vérifie que c'est bien le lien iCal (« Exporter … au format iCal »)."
    elif cle == "perso_lien":
        url = url_valide(valeur) if valeur else ""
        if valeur and not url:
            message = "Lien refusé : il doit commencer par https:// ou webcal:// (iPhone : Calendrier › Calendriers › ⓘ › Calendrier public › Envoyer le lien)."
        elif not url:
            _core.CONFIG["agenda_perso_ical"] = ""
            _core.sauvegarder_config()
            try:
                os.remove(_chemin_perso())
            except OSError:
                pass
            _etat_perso["message"] = ""
            message = "Agenda perso retiré."
        else:
            avant = _core.CONFIG.get("agenda_perso_ical", "")
            _core.CONFIG["agenda_perso_ical"] = url
            lu = actualiser_perso()
            if not lu["ok"]:
                _core.CONFIG["agenda_perso_ical"] = avant      # l'ancien lien (s'il marchait) reste
                _etat_perso["message"] = ""
                message = lu["message"] + " Lien non gardé."
            else:
                message = lu["message"]
            _core.sauvegarder_config()
    elif cle == "actualiser":
        message = actualiser(signaler=False)["message"] if source_relie() else ""
        if _devoirs() and _ed_relie():
            message = (message + " " + _devoirs().actualiser(signaler=False)["message"]).strip()
        if url_valide(_core.CONFIG.get("agenda_perso_ical", "")):
            message = (message + " " + actualiser_perso()["message"]).strip()
    elif cle == "preavis":
        _core.CONFIG["emploi_preavis_min"] = max(0, min(60, int(valeur or 0)))
        _core.sauvegarder_config()
    elif cle == "detection":
        _core.CONFIG["emploi_detection"] = bool(valeur)
        _core.sauvegarder_config()
    elif cle in ("ed_connecter", "ed_repondre") and _ed():
        v = valeur if isinstance(valeur, dict) else {}
        r = _ed().connecter(v.get("identifiant"), v.get("mdp")) if cle == "ed_connecter" else _ed().repondre_question(valeur)
        if r["etat"] == "ok":
            lu = actualiser(signaler=True)              # tout de suite : cours lus, changements des 48 h annoncés
            r["message"] += " " + lu["message"]
            dv = _devoirs()
            if dv:                                     # devoirs et notes : lus aussi, sans tout annoncer d'un coup
                r["message"] += " " + dv.actualiser(signaler=True)["message"]
        return {**etat(), "message": r["message"], "ed": r}
    elif cle == "ed_oublier" and _ed():
        message = _ed().oublier()["message"]
        dv = _devoirs()
        if dv:
            try:
                os.remove(dv._chemin())
            except OSError:
                pass
        if not url_valide(_core.CONFIG.get("emploi_ical", "")):
            try:
                os.remove(_chemin())
            except OSError:
                pass
    elif cle == "apercu":                             # l'anneau du jour autour du noyau : la journée, sans ouvrir le briefing
        return {"lien": source_ok(), "jour": journee()}
    elif cle in ("journee", "journee_relier"):        # le briefing redemande sa journée (après avoir relié, ou pour relier)
        try:
            jour = datetime.date.fromisoformat(str(valeur or ""))
        except ValueError:
            jour = None
        _derniere_frise.update(jour="", t=0.0)
        if not _etat["message"] and source_relie() and not source_ok():
            actualiser(signaler=False)               # un lien jamais lu : on essaie, pour montrer la vraie erreur
        montrer_journee(jour, relier=cle == "journee_relier")
    elif cle in ("oui", "non"):
        message = repondre_proposition(str(valeur or ""), cle)
    return {**etat(), "message": message or _etat["message"]}


def enregistrer(core):
    global _core
    _core = core
    core.MODULES.append(sys.modules[__name__])
    core.INTERCEPTEURS_QUESTION.append(repondre)
    for cle, val in (("emploi_ical", ""), ("emploi_preavis_min", 10), ("emploi_detection", True), ("agenda_perso_ical", "")):
        core.CONFIG.setdefault(cle, val)
    core.HOOKS_APRES_ECHANGE.append(apres_echange)
    core.HOOKS_OUTIL.append(_apres_outil)
    O = _outils()
    if O is not None and source_agenda not in O.SOURCES_AGENDA:
        O.SOURCES_AGENDA.append(source_agenda)
    if O is not None and source_perso not in O.SOURCES_AGENDA:
        O.SOURCES_AGENDA.append(source_perso)
    actions = getattr(core, "ACTIONS_NOTIF", None)
    if isinstance(actions, dict):
        actions["emploi"] = repondre_proposition
    try:
        import happy_ecoledirecte
        happy_ecoledirecte.enregistrer(core)
        import happy_devoirs
        happy_devoirs.enregistrer(core)
    except Exception:
        core.logger.exception("EcoleDirecte indisponible.")
    try:
        import happy_matin                           # le point du matin, au courant des cours et des devoirs
        happy_matin.enregistrer(core)
    except Exception:
        core.logger.exception("Point du matin indisponible.")
    if not os.environ.get("JARVIS_TEST"):
        threading.Thread(target=_boucle, args=(threading.Event(),), daemon=True, name="happy-emploi").start()
