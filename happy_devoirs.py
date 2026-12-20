"""
H.A.P.P.Y. -- DEVOIRS ET NOTES (ECOLEDIRECTE)
==============================================
Quand EcoleDirecte est relié (happy_ecoledirecte), HAPPY lit aussi ton cahier de texte et tes notes :

* « Nouvelle note en SLAM : 15/20 (TP PHP), moyenne de la classe 12,3. » une seule fois par note ;
* « Nouveau devoir en Anglais pour jeudi : … » quand un prof en ajoute un ;
* la veille au soir (18 h par défaut, Réglages : devoirs_rappel_h) : « Pour demain : Maths (exercice 3 p. 45) … »,
  seulement pour les devoirs que tu n'as pas cochés comme faits sur EcoleDirecte ;
* « quels sont mes devoirs ? », « j'ai quoi à faire pour lundi ? », « ma dernière note ? », « ma moyenne en maths ? »
  -> réponse immédiate ; les devoirs apparaissent aussi dans l'agenda (consulter_agenda) et dans le briefing.

Seulement ce qu'EcoleDirecte publie : pas de note ni de moyenne inventée ou recalculée. À la toute première lecture,
rien n'est annoncé (sinon toutes les notes de l'année tomberaient d'un coup) : HAPPY retient ce qui existe déjà.
Lecture seule, toutes les 30 minutes au plus.
"""
import datetime
import os
import re
import sys
import threading
import time
import unicodedata

CACHE = "scolaire.json"
INTERVALLE_S = 30 * 60

_core = None
_verrou = threading.RLock()
_etat = {"message": "", "maj": 0.0}


def _n(t) -> str:
    t = unicodedata.normalize("NFD", str(t or "").lower().replace("’", "'"))
    return "".join(c for c in t if unicodedata.category(c) != "Mn")


def _ed():
    import happy_ecoledirecte
    return happy_ecoledirecte


def relie() -> bool:
    try:
        return _ed().relie()
    except Exception:
        return False


def _chemin() -> str:
    return os.path.join(_core.DOSSIER_DONNEES, CACHE)


def _cache() -> dict:
    try:
        import json
        with open(_chemin(), encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def devoirs() -> list:
    return list(_cache().get("devoirs") or [])


def notes() -> list:
    return list(_cache().get("notes") or [])


def periodes() -> list:
    return list(_cache().get("periodes") or [])


# ------------------------------------------------------------------ mise en forme
_JOURS = ("lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche")
_MOIS = ("janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre")


def _jour_fr(date, now) -> str:
    ecart = (date - now.date()).days
    if ecart == 0:
        return "aujourd'hui"
    if ecart == 1:
        return "demain"
    if 1 < ecart < 7:
        return _JOURS[date.weekday()]
    return f"{_JOURS[date.weekday()]} {date.day}{'er' if date.day == 1 else ''} {_MOIS[date.month - 1]}"


def _resume(d, longueur=90) -> str:
    t = d.get("contenu") or ""
    if d.get("interro") and not re.search(r"(?i)interro|contr[oô]le|\bds\b|\beval", t):
        t = ("interro" + (f" : {t}" if t else "")).strip()
    if len(t) > longueur:
        t = t[:longueur].rsplit(" ", 1)[0] + "…"
    return t


def _decrire_devoir(d) -> str:
    r = _resume(d)
    return f"{d['matiere']} ({r})" if r else d["matiere"]


def _note_txt(n) -> str:
    v = n["valeur"] or "?"
    return f"{v}/{n['sur']}" if re.match(r"^\d", v) else v


def _note_phrase(n) -> str:
    detail = f" ({n['devoir']})" if n["devoir"] else ""
    classe = f", moyenne de la classe {n['classe']}" if n.get("classe") else ""
    coef = f", coef {n['coef'].rstrip('0').rstrip('.,')}" if n.get("coef") and _nombre(n["coef"]) not in (None, 1.0) else ""
    return f"{n['matiere']} : {_note_txt(n)}{detail}{coef}{classe}"


def _nombre(v):
    try:
        return float(str(v).replace(",", "."))
    except (TypeError, ValueError):
        return None


def prochain_jour_classe(aujourd: datetime.date) -> datetime.date:
    """Demain, ou lundi si on est vendredi ou samedi."""
    j = aujourd + datetime.timedelta(days=1)
    while j.weekday() >= 5:
        j += datetime.timedelta(days=1)
    return j


# ------------------------------------------------------------------ lecture et annonces
def _alerter(texte: str):
    alerter = getattr(_core, "_alerter", None)
    try:
        if alerter:
            alerter(texte, urgent=False)
        else:
            _core.notifier(texte, "info")
    except Exception:
        _core.logger.exception("Devoirs : alerte impossible.")


def actualiser(signaler: bool = True, maintenant=None) -> dict:
    """Relit devoirs et notes sur EcoleDirecte ; annonce les nouveautés (jamais deux fois)."""
    if not relie():
        _etat["message"] = ""
        return {"ok": False, "message": "EcoleDirecte n'est pas relié."}
    now = maintenant or datetime.datetime.now()
    ED = _ed()
    try:
        dv = ED.devoirs(maintenant=now)
        nt = ED.notes()
    except Exception as e:
        _etat["message"] = f"Devoirs et notes injoignables ({str(e)[:140]})."
        return {"ok": False, "message": _etat["message"]}
    phrases = []
    with _verrou:
        ancien = _cache()
        premier = not ancien.get("maj")
        dits = set(ancien.get("annonces") or [])
        if signaler and not premier:
            vus = {n["id"] for n in ancien.get("notes") or []}
            neuves = [n for n in nt["notes"] if n["id"] not in vus and f"note|{n['id']}" not in dits]
            for n in neuves:
                dits.add(f"note|{n['id']}")
            if len(neuves) == 1:
                phrases.append("Nouvelle note en " + _note_phrase(neuves[0]) + ".")
            elif neuves:
                phrases.append(f"{len(neuves)} nouvelles notes : " + " ; ".join(_note_phrase(n) for n in neuves[:4])
                               + (" …" if len(neuves) > 4 else "") + ".")
            connus = {d["id"] for d in ancien.get("devoirs") or []}
            nouveaux = [d for d in dv if d["id"] not in connus and not d["fait"] and f"devoir|{d['id']}" not in dits]
            for d in nouveaux:
                dits.add(f"devoir|{d['id']}")
            if len(nouveaux) == 1:
                d = nouveaux[0]
                r = _resume(d)
                phrases.append(f"Nouveau devoir en {d['matiere']} pour {_jour_fr(datetime.date.fromisoformat(d['date']), now)}"
                               + (f" : {r}." if r else "."))
            elif nouveaux:
                phrases.append(f"{len(nouveaux)} nouveaux devoirs : "
                               + " ; ".join(f"{d['matiere']} pour {_jour_fr(datetime.date.fromisoformat(d['date']), now)}" for d in nouveaux[:5])
                               + (" …" if len(nouveaux) > 5 else "") + ".")
        limite = (now - datetime.timedelta(days=60)).date().isoformat()
        garder = {f"note|{n['id']}" for n in nt["notes"]} | {f"devoir|{d['id']}" for d in dv}
        dits = sorted(k for k in dits if k in garder or (k.startswith("veille|") and k.split("|")[-1] >= limite))
        _core._ecrire_json_atomique(_chemin(), {"maj": time.time(), "devoirs": dv, "notes": nt["notes"],
                                                "periodes": nt["periodes"], "annonces": dits[-3000:]})
    _etat.update(maj=time.time(), message="")
    for p in phrases:
        _alerter(p)
    return {"ok": True, "message": f"{len(dv)} devoir(s) à venir, {len(nt['notes'])} note(s).", "annonces": phrases}


def _premier_cours(jour):
    """Premier vrai cours de ce jour (happy_emploi), ou None."""
    E = sys.modules.get("happy_emploi")
    if not E:
        return None
    try:
        liste = sorted((c for c in E.cours() if not c["annule"] and not c["journee"] and c["debut"][:10] == jour.isoformat()),
                       key=lambda c: c["debut"])
    except Exception:
        return None
    return liste[0] if liste else None


def rappel_veille(maintenant=None):
    """Le soir (à partir de devoirs_rappel_h), une fois : de quoi préparer le prochain jour de classe.
    « Demain tu commences à 8 h : SLAM en B204. À rendre : … ». Rien pendant les vacances (ni cours ni devoir)."""
    heure = int(_core.CONFIG.get("devoirs_rappel_h", 18) or 0)
    now = maintenant or datetime.datetime.now()
    if heure <= 0 or now.hour < heure:
        return None
    cible = prochain_jour_classe(now.date())
    a_faire = [d for d in devoirs() if d["date"] == cible.isoformat() and not d["fait"]]
    premier = _premier_cours(cible)
    if not a_faire and not premier:
        return None
    with _verrou:
        c = _cache()
        dits = set(c.get("annonces") or [])
        cle = f"veille|{cible.isoformat()}"
        if cle in dits:
            return None
        c["annonces"] = sorted(dits | {cle})
        _core._ecrire_json_atomique(_chemin(), c)
    quand = "demain" if (cible - now.date()).days == 1 else _JOURS[cible.weekday()]
    morceaux = []
    if premier:
        d = datetime.datetime.fromisoformat(premier["debut"])
        salle = f" en {premier['lieu']}" if premier.get("lieu") else ""
        morceaux.append(f"{quand[:1].upper() + quand[1:]} tu commences à {d.hour} h{f' {d.minute:02d}' if d.minute else ''} : "
                        f"{premier['titre']}{salle}.")
    if a_faire:
        liste = " ; ".join(_decrire_devoir(d) for d in a_faire[:6]) + (" …" if len(a_faire) > 6 else "")
        morceaux.append(f"À rendre : {liste}." if premier else f"Pour {quand} : {liste}.")
    texte = " ".join(morceaux)
    _alerter(texte)
    return texte


def _boucle(arret: threading.Event):
    prochaine, attente = 0.0, 40                     # après la première lecture de l'emploi du temps
    while not arret.wait(attente):
        attente = 60
        try:
            if relie() and time.time() >= prochaine:
                actualiser()
                prochaine = time.time() + INTERVALLE_S
            E = sys.modules.get("happy_emploi")
            if relie() or (E is not None and E.source_ok()):
                rappel_veille()                      # même sans EcoleDirecte : le premier cours du lendemain
        except Exception:
            _core.logger.exception("Devoirs : passage en échec.")


# ------------------------------------------------------------------ questions directes
_RE_ORDRE = re.compile(r"^(?:(?:hey |dis |ok )?happy[ ,]+)?(?:ajoute|note|mets|rappelle|programme|cree|enleve|supprime|annule|ecris)\b")
_RE_DEVOIRS = re.compile(r"\b(?:mes|les|des|quels?|mon|ces) devoirs?\b|^devoirs?\b|\bdevoirs? (?:pour|a faire|a rendre|de)\b|"
                         r"(?:qu'est[- ]ce que j'ai|j'ai quoi|qu'est[- ]ce qu'il y a|y a quoi|il y a quoi) (?:a faire|a rendre|comme devoirs?|comme travail)|"
                         r"\btravail a faire\b|\bcahier de texte\b|\bj'ai (?:des|un) devoirs?\b|\bj'ai une interro\b")
_RE_NOTES = re.compile(r"\b(?:derniere|dernieres|nouvelle|nouvelles) notes?\b|\bma (?:derniere )?moyenne\b|\bmes moyennes\b|\bmoyenne generale\b|"
                       r"\bj'ai eu combien\b|\bcombien j'ai eu\b|\bmon bulletin\b|\bmes notes (?:en|de|d'|du|ecoledirecte|scolaires|a l'ecole|de cours)\b|"
                       r"\bnotes? (?:en |d')\w+")


def _jour_vise(n: str, now):
    if re.search(r"apres[- ]demain", n):
        return now.date() + datetime.timedelta(days=2)
    if "demain" in n:
        return now.date() + datetime.timedelta(days=1)
    if "aujourd'hui" in n or "ce soir" in n:
        return now.date()
    for i, nom in enumerate(_JOURS):
        if re.search(rf"\b{nom}\b", n):
            return now.date() + datetime.timedelta(days=(i - now.weekday()) % 7 or 7)
    return None


def _matiere_visee(n: str, noms):
    """« en maths », « d'anglais », « de SLAM » -> le nom de matière d'EcoleDirecte (Mathematiques, Anglais LV1, SLAM)."""
    for nom in sorted(set(noms), key=len, reverse=True):
        m = _n(nom)
        cle = re.sub(r"[^a-z0-9 ]", " ", m).split()
        if not cle:
            continue
        if re.search(rf"\b{re.escape(m)}\b", n) or (len(cle[0]) >= 4 and re.search(rf"\b(?:en|de|d'|du) ?{re.escape(cle[0][:4])}", n)):
            return nom
    return None


def repondre_devoirs(texte: str, maintenant=None) -> str:
    now = maintenant or datetime.datetime.now()
    n = _n(texte)
    if not _cache().get("maj"):
        return ("Je n'ai pas encore lu ton cahier de texte : connecte EcoleDirecte (Réglages › Agenda) et je m'en occupe."
                if not relie() else "Je lis ton cahier de texte sur EcoleDirecte, redemande-moi dans un instant.")
    liste = [d for d in devoirs() if d["date"] >= now.date().isoformat()]
    jour = _jour_vise(n, now)
    mat = _matiere_visee(n, [d["matiere"] for d in liste])
    if mat:
        liste = [d for d in liste if d["matiere"] == mat]
    if jour:
        liste = [d for d in liste if d["date"] == jour.isoformat()]
        quand = _jour_fr(jour, now)
        if not liste:
            return f"Rien à rendre pour {quand}{' en ' + mat if mat else ''} d'après EcoleDirecte."
        faits = sum(1 for d in liste if d["fait"])
        reste = f" ({faits} déjà coché{'s' if faits > 1 else ''} comme fait{'s' if faits > 1 else ''})" if faits else ""
        return f"Pour {quand}{reste} : " + " ; ".join(_decrire_devoir(d) for d in liste) + "."
    if not liste:
        return f"Aucun devoir{' en ' + mat if mat else ''} à venir sur EcoleDirecte."
    a_faire = [d for d in liste if not d["fait"]]
    lignes, vus = [], []
    for d in (a_faire or liste):
        if d["date"] not in vus:
            vus.append(d["date"])
    for date in vus[:5]:
        du_jour = [d for d in (a_faire or liste) if d["date"] == date]
        lignes.append(f"{_jour_fr(datetime.date.fromisoformat(date), now)} : " + " ; ".join(_decrire_devoir(d) for d in du_jour))
    total = len(a_faire)
    tete = f"{total} devoir{'s' if total > 1 else ''} à faire" if a_faire else "Tout est coché comme fait"
    return f"{tete}{' en ' + mat if mat else ''}. " + ". ".join(l[0].upper() + l[1:] for l in lignes) + ("…" if len(vus) > 5 else ".")


def _periode_courante(now):
    ps = [p for p in periodes() if not p["annuel"] and p["debut"] and p["debut"] <= now.date().isoformat() <= (p["fin"] or "9999")]
    if ps:
        return ps[0]
    passees = [p for p in periodes() if not p["annuel"] and p["debut"] and p["debut"] <= now.date().isoformat()]
    return passees[-1] if passees else None


def repondre_notes(texte: str, maintenant=None) -> str:
    now = maintenant or datetime.datetime.now()
    n = _n(texte)
    if not _cache().get("maj"):
        return ("Je n'ai pas accès à tes notes : connecte EcoleDirecte (Réglages › Agenda)."
                if not relie() else "Je lis tes notes sur EcoleDirecte, redemande-moi dans un instant.")
    toutes = sorted(notes(), key=lambda x: (x["saisie"], x["id"]), reverse=True)
    mat = _matiere_visee(n, [x["matiere"] for x in toutes] + [m["matiere"] for p in periodes() for m in p["matieres"]])
    if "moyenne" in n or "bulletin" in n:
        p = _periode_courante(now)
        if not p:
            return "EcoleDirecte ne donne pas encore de période de notes."
        if mat:
            m = next((m for m in p["matieres"] if m["matiere"] == mat), None)
            if not m or not m["moyenne"]:
                return f"EcoleDirecte n'affiche pas de moyenne en {mat} pour le {p['nom'].lower() or 'moment'}."
            classe = f" (classe : {m['classe']})" if m["classe"] else ""
            return f"Ta moyenne en {mat}, {p['nom'].lower()} : {m['moyenne']}{classe}."
        if not p["moyenne"]:
            avec = [m for m in p["matieres"] if m["moyenne"]]
            if not avec:
                return f"Ton école n'affiche pas de moyenne sur EcoleDirecte pour le {p['nom'].lower() or 'moment'}."
            return (f"Ton école n'affiche pas de moyenne générale. Par matière, {p['nom'].lower()} : "
                    + " ; ".join(f"{m['matiere']} {m['moyenne']}" for m in avec[:8]) + ".")
        classe = f" (classe : {p['classe']})" if p["classe"] else ""
        return f"Moyenne générale, {p['nom'].lower()} : {p['moyenne']}{classe}."
    if mat:
        toutes = [x for x in toutes if x["matiere"] == mat]
    if not toutes:
        return f"Aucune note{' en ' + mat if mat else ''} sur EcoleDirecte pour l'instant."
    if re.search(r"\bderniere note\b|\bj'ai eu combien\b|\bcombien j'ai eu\b", n):
        x = toutes[0]
        quand = _jour_fr(datetime.date.fromisoformat(x["date"]), now) if x["date"] else ""
        return f"Dernière note : {_note_phrase(x)}{', ' + quand if quand and quand != _jour_fr(now.date(), now) else ''}."
    return f"Tes dernières notes{' en ' + mat if mat else ''} : " + " ; ".join(_note_phrase(x) for x in toutes[:5]) + "."


def repondre(texte: str, maintenant=None):
    n = _n(texte).strip(" ?!.")
    n = re.sub(r"^(?:(?:hey |dis |ok )?happy[ ,]+)", "", n)
    if _RE_ORDRE.search(n) or re.search(r"https?://", n):
        return None
    try:
        if _RE_NOTES.search(n):
            return repondre_notes(n, maintenant)
        if _RE_DEVOIRS.search(n):
            return repondre_devoirs(n, maintenant)
    except Exception:
        _core.logger.exception("Devoirs : réponse impossible.")
    return None


# ------------------------------------------------------------------ agenda et briefing
def source_agenda(debut, fin):
    """Pour consulter_agenda : les devoirs à rendre, en toute journée."""
    for d in devoirs():
        jour = datetime.datetime.fromisoformat(d["date"])
        if debut.date() <= jour.date() and jour < fin:
            r = _resume(d, 60)
            yield jour, f"À rendre : {d['matiere']}{' — ' + r if r else ''}{' (fait)' if d['fait'] else ''}", True
source_agenda._scolaire = True                       # la frise les montre à part (happy_emploi.journee)


def pour_journee(jour, maintenant=None) -> dict:
    """Ce que le briefing affiche : devoirs du jour, prochains devoirs, dernière note récente."""
    now = maintenant or datetime.datetime.now()
    tous = devoirs()
    du_jour = [{"matiere": d["matiere"], "resume": _resume(d, 60), "fait": d["fait"], "interro": d["interro"]}
               for d in tous if d["date"] == jour.isoformat()]
    suivants = sorted({d["date"] for d in tous if d["date"] > jour.isoformat() and not d["fait"]})
    suite = None
    if suivants:
        date = datetime.date.fromisoformat(suivants[0])
        liste = [d for d in tous if d["date"] == suivants[0] and not d["fait"]]
        suite = {"quand": _jour_fr(date, now), "date": suivants[0], "nb": len(liste),
                 "matieres": [d["matiere"] for d in liste][:6]}
    recentes = sorted((x for x in notes() if x["saisie"] and x["saisie"] >= (now.date() - datetime.timedelta(days=7)).isoformat()),
                      key=lambda x: (x["saisie"], x["id"]), reverse=True)
    note = None
    if recentes:
        x = recentes[0]
        note = {"matiere": x["matiere"], "note": _note_txt(x), "devoir": x["devoir"], "classe": x["classe"]}
    return {"devoirs": du_jour, "devoirs_suite": suite, "derniere_note": note, "scolaire": bool(_cache().get("maj"))}


# ------------------------------------------------------------------ outil de l'IA (questions de forme libre)
def consulter_ecole(sujet: str = "devoirs", quand: str = "", matiere: str = "") -> str:
    """Pour l'IA : « est-ce que j'ai un contrôle bientôt ? », « j'ai bien bossé en maths ce trimestre ? »…"""
    sujet = _n(sujet or "devoirs")
    if not relie() and not _cache().get("maj"):
        return ("EcoleDirecte n'est pas relié : aucun devoir ni note disponible. "
                "Dis à l'utilisateur de le connecter dans Réglages › Agenda (bouton « Connecter EcoleDirecte »).")
    now = datetime.datetime.now()
    q = " ".join(x for x in (quand, f"en {matiere}" if matiere else "") if x)
    if sujet.startswith("moyenne"):
        return repondre_notes(_n("ma moyenne " + q), now)
    if sujet.startswith("note"):
        return repondre_notes(_n("mes dernieres notes " + q), now)
    if sujet.startswith("interro") or sujet.startswith("controle"):
        liste = [d for d in devoirs() if d["date"] >= now.date().isoformat() and d["interro"]]
        if matiere:
            m = _matiere_visee(_n("en " + matiere), [d["matiere"] for d in liste])
            liste = [d for d in liste if d["matiere"] == m] if m else []
        if not liste:
            return "Aucune interro ni contrôle signalé dans le cahier de texte EcoleDirecte (à venir)."
        return "Interros et contrôles à venir : " + " ; ".join(
            f"{_jour_fr(datetime.date.fromisoformat(d['date']), now)} : {_decrire_devoir(d)}" for d in liste[:8]) + "."
    return repondre_devoirs(_n("mes devoirs " + q), now)


_OUTIL = {"type": "function", "function": {
    "name": "consulter_ecole",
    "description": ("Lit le cahier de texte et les notes de l'utilisateur sur EcoleDirecte (données réelles de son lycée). "
                    "À utiliser pour toute question sur ses devoirs, ce qu'il a à rendre, ses interros ou contrôles à venir, "
                    "ses notes ou ses moyennes, même formulée librement (« j'ai un contrôle bientôt ? », « j'ai bien bossé en maths ? »). "
                    "Renvoie une phrase prête à dire, ou la raison pour laquelle l'info manque (EcoleDirecte non relié). "
                    "N'invente jamais une note ou un devoir absent de la réponse. Pour l'emploi du temps (cours, salles), utilise consulter_agenda."),
    "parameters": {"type": "object", "properties": {
        "sujet": {"type": "string", "enum": ["devoirs", "interros", "notes", "moyennes"],
                  "description": "devoirs (défaut) : travail à faire ; interros : contrôles annoncés ; notes : dernières notes ; moyennes : moyennes de la période."},
        "quand": {"type": "string", "description": "Pour les devoirs : « demain », « lundi », « aujourd'hui » ; vide = tout ce qui vient."},
        "matiere": {"type": "string", "description": "Matière, mots de l'utilisateur acceptés : « maths », « anglais », « SLAM » ; vide = toutes."}},
        "required": []}}}
_GROUPE = r"devoir|cahier de texte|[àa] rendre|interro|contr[ôo]le|\bds\b|\bnotes?\b|moyenne|bulletin|trimestre|semestre|bossé|bosse|r[ée]vis"


def etat() -> dict:
    c = _cache()
    return {"relie": relie(), "maj": c.get("maj", 0), "nb_devoirs": sum(1 for d in c.get("devoirs") or [] if not d["fait"]),
            "nb_notes": len(c.get("notes") or []), "message": _etat["message"], "rappel_h": _core.CONFIG.get("devoirs_rappel_h", 18)}


def enregistrer(core):
    global _core
    _core = core
    core.MODULES.append(sys.modules[__name__])
    core.CONFIG.setdefault("devoirs_rappel_h", 18)
    core.INTERCEPTEURS_QUESTION.append(repondre)
    if "consulter_ecole" not in {t["function"]["name"] for t in core.TOOLS}:
        core.OUTILS_DISPONIBLES["consulter_ecole"] = lambda **k: consulter_ecole(**{c: v for c, v in k.items() if c in ("sujet", "quand", "matiere")})
        core.TOOLS.append(_OUTIL)
        if isinstance(getattr(core, "OUTILS_DISTANT", None), set):
            core.OUTILS_DISTANT.add("consulter_ecole")          # lecture seule : aussi depuis le téléphone
        if isinstance(getattr(core, "GROUPES_OUTILS_MODULES", None), list):
            core.GROUPES_OUTILS_MODULES.append((_GROUPE, {"consulter_ecole"}))
    try:
        import happy_outils as O
        if source_agenda not in O.SOURCES_AGENDA:
            O.SOURCES_AGENDA.append(source_agenda)
    except Exception:
        pass
    if not os.environ.get("JARVIS_TEST"):
        threading.Thread(target=_boucle, args=(threading.Event(),), daemon=True, name="happy-devoirs").start()
