"""H.A.P.P.Y. -- « QU'EST-CE QUE J'AI RATÉ ? »

    « Happy, qu'est-ce que j'ai raté ? »       ce qui est arrivé depuis que tu as quitté ton PC : les mails reçus, tes rappels passés, les
                                               nouvelles des cours, les tâches finies, ce que HAPPY a dit dans une pièce vide.
    « ... depuis ce matin / hier / 14h »       tu choisis le départ toi-même.

Même mise en scène que « fais-moi un point » (happy_point). Ce qui attend une décision passe en dernier, à l'orange, avec ses boutons.
Page fermée, trop petite, ou demandé depuis le téléphone : la même chose par écrit.

Une absence : dix minutes sans clavier, sans souris et sans un mot pour HAPPY, PC éteint compris. Elle se lit après coup, à l'écart entre
deux gestes : rien n'est surveillé d'autre. Seulement du vrai : des mails illisibles sont annoncés comme tels, jamais comptés pour « rien ».
"""
import datetime
import os
import re
import sys
import threading
import time

import happy_disque
import happy_point as P
import happy_scene

_core = None
FICHIER = "absence.json"
SEUIL_S = 600                                         # sans un geste pendant dix minutes : tu étais absent
PAUSE_S = 600                                         # repassé moins de dix minutes entre deux absences : c'est la même
ANCIENNE_S = 12 * 3600                                # une absence finie depuis plus longtemps n'est plus celle dont tu parles
GARDE_S, GARDE_N = 3 * 86400, 80                      # les messages gardés
MAILS_S, SILENCE_S = 9.0, 10.0                        # une boîte mail met quelques secondes à répondre : ici, on l'attend
_verrou = threading.RLock()
_etat = {"geste": 0.0, "absences": [], "messages": []}
_ecrit = [0.0]


# ============================================================
# QUAND ÉTAIS-TU ABSENT ?
# ============================================================
def _chemin() -> str:
    return os.path.join(_core.DOSSIER_DONNEES, FICHIER)


def _sauver():
    _ecrit[0] = time.time()
    try:
        _core._ecrire_json_atomique(_chemin(), _etat)
    except Exception:
        _core.logger.warning("Absence : sauvegarde impossible.", exc_info=True)


def geste(t: float):
    """Tu étais là à cet instant. Un long trou depuis le geste d'avant : c'était une absence."""
    with _verrou:
        avant = _etat["geste"]
        if t <= avant:
            return
        _etat["geste"] = t
        if avant and t - avant >= SEUIL_S:
            _etat["absences"] = (_etat["absences"] + [[avant, t]])[-20:]
            _sauver()
        elif time.time() - _ecrit[0] > 120:           # si le PC s'éteint, l'absence commence là
            _sauver()


def noter(texte: str, module: str = "", genre: str = "alerte"):
    """Une alerte que HAPPY vient de donner (happy_surveillance._alerter) : peut-être dans une pièce vide."""
    texte = " ".join(str(texte or "").split())
    if not texte or "« oui »" in texte:               # une question en attente se lit à sa source, pas ici : tu y as peut-être répondu
        return
    with _verrou:
        now = time.time()
        _etat["messages"] = [m for m in _etat["messages"] if now - m["t"] < GARDE_S and m["texte"] != texte][-GARDE_N:]
        _etat["messages"].append({"t": now, "texte": texte[:400], "module": module, "genre": genre})
        _sauver()


def depuis(now: datetime.datetime) -> datetime.datetime:
    """Le début de ton absence : celle en cours, sinon la dernière. Aucune connue : ce matin."""
    t = now.timestamp()
    with _verrou:
        absences = [list(a) for a in _etat["absences"]]
        if _etat["geste"] and t - _etat["geste"] >= SEUIL_S:                  # demandé depuis le téléphone : elle dure encore
            absences.append([_etat["geste"], t])
    absences = [a for a in absences if a[0] < t]
    if not absences or t - absences[-1][1] > ANCIENNE_S:
        return now.replace(hour=0, minute=0, second=0, microsecond=0)
    debut = absences[-1][0]
    for a, b in reversed(absences[:-1]):
        if debut - b >= PAUSE_S:
            break
        debut = a
    return datetime.datetime.fromtimestamp(debut)


_RE = re.compile(r"^(?:alors |bon |et )?(?:(?:dis|raconte|resume|montre)(?: moi)? )?(?:"
                 r"(?:qu'est ce que |ce que |qu'est ce qu')j'ai (?:rate|manque|loupe)|j'ai (?:rate|manque|loupe) quoi|quoi de neuf(?= (?:depuis|pendant))|"
                 r"(?:qu'est ce qui|ce qui) s'est passe(?= (?:depuis|pendant|en mon))|il s'est passe quoi(?= (?:depuis|pendant|en mon))|(?:mon|pendant mon) absence)"
                 r"(?: (?P<quand>depuis .+|aujourd'hui|ce matin|cette nuit|hier|(?:pendant|en) mon absence|pendant que (?:j'etais|je n'etais|j'etais pas).*))?(?: (?:stp|s'il te plait))?$")


def demande(texte: str, now: datetime.datetime):
    """Le départ demandé par ta phrase ; None si elle parle d'autre chose."""
    m = _RE.match(happy_scene._norm(texte))
    if not m:
        return None
    q = re.sub(r"^depuis ", "", m["quand"] or "")
    minuit = now.replace(hour=0, minute=0, second=0, microsecond=0)
    if not q or q.startswith(("pendant", "en mon", "mon depart", "que je suis parti")):
        return depuis(now)
    if q in ("ce matin", "aujourd'hui"):
        return minuit
    if q in ("hier", "cette nuit", "hier soir"):
        return minuit - datetime.timedelta(days=1) if q == "hier" else minuit - datetime.timedelta(hours=6)
    h = re.fullmatch(r"(?:(\d{1,2})|une?) ?(heures?|h|minutes?|min|jours?)", q)
    heure = re.fullmatch(r"(?:(?P<hier>hier) )?(?:a )?(?P<h>\d{1,2}) ?(?:h|heures?) ?(?P<m>\d{2})?", q)
    if h and h[2] != "h" and not (h[2] == "heures" and int(h[1] or 1) > 12):            # « depuis 2 heures » : une durée ; « depuis 14h » : une heure
        n = int(h[1] or 1)
        return now - datetime.timedelta(**{"days" if h[2][0] == "j" else "hours" if h[2][0] == "h" else "minutes": min(n, 3) if h[2][0] == "j" else n})
    if heure and int(heure["h"]) < 24 and int(heure["m"] or 0) < 60:
        d = minuit.replace(hour=int(heure["h"]), minute=int(heure["m"] or 0))
        return d - datetime.timedelta(days=1) if heure["hier"] or d >= now else d
    return None                                       # « depuis la guerre froide » : l'IA répond


# ============================================================
# CE QUI EST ARRIVÉ
# ============================================================
_ECOLE, _TACHES, _RAPPELS = {"happy_devoirs", "happy_emploi"}, {"happy_taches_fond", "happy_missions"}, {"happy_outils", "happy_google"}


def _messages(debut, modules=None) -> list:
    """Ce que HAPPY a dit depuis : [[heure, texte]]. Sans `modules` : tout ce qui n'a pas sa place ailleurs."""
    t = debut.timestamp()
    with _verrou:
        pris = [m for m in _etat["messages"] if m["t"] >= t and (m["module"] in modules if modules else m["module"] not in _ECOLE | _TACHES | _RAPPELS)]
    return [[P._h(datetime.datetime.fromtimestamp(m["t"])), m["texte"]] for m in pris]


def _phrase(texte: str, n: int = 160) -> str:
    """Un message dit à voix haute : court, et terminé par un point."""
    t = texte if len(texte) <= n else texte[:n].rsplit(" ", 1)[0] + "…"
    return t if t[-1:] in ".!?…" else t + "."


def _dits(liste: list) -> str:
    reste = len(liste) - 2
    return " ".join([_phrase(t) for _h, t in liste[-2:]] + ([f"Il y en a {reste} de plus à l'écran."] if reste > 0 else []))


def _sujet(cle, titre, unite, liste, dit, forme, alerte=None):
    return {"cle": cle, "titre": titre, "chiffre": str(len(liste)), "unite": unite, "sous": "", "lignes": liste[-5:], "dit": dit, "forme": forme, "alerte": alerte}


def _rappels(debut):
    liste = [[h, re.sub(r"^Rappel(?: manqué, prévu [^:]+)? : ", "", t).rstrip(".")] for h, t in _messages(debut, _RAPPELS)]
    if not liste:
        return None
    n = len(liste)
    noms = ", ".join(t for _h, t in liste[-3:])
    dit = f"{n} rappels sont passés : {noms}." if n > 1 else f"Un rappel est passé : {noms}."
    return _sujet("rappels", "Rappels passés", f"rappel{P._s(n)}", liste, dit, {"nombre": n})


def _ecole(debut):
    liste = _messages(debut, _ECOLE)
    return _sujet("ecole", "Côté cours", f"nouvelle{P._s(len(liste))}", liste, _dits(liste), {"feuilles": [False] * min(9, len(liste))}) if liste else None


def _taches(debut):
    liste, TF = _messages(debut, _TACHES), vars(_core).get("_taches_fond")
    attend = [t for t in TF._en_attente()] if TF is not None else []
    if not liste and not attend:
        return None
    s = _sujet("taches", "Tâches confiées", "tâches finies" if len(liste) > 1 else "tâche finie", liste, _dits(liste), {})
    if attend:
        t = attend[0]
        n, quoi = t["id"], t["question"]["libelle"]
        s["lignes"] = [["Attend ton oui", quoi]] + s["lignes"][-4:]
        # sans « faire » : la phrase continue jusqu'aux tâches de fond, avec leurs propres contrôles
        s["alerte"] = {"etat": "Attend ton accord", "gravite": 5, "dit": f"La tâche {n} attend ton accord : {quoi}.", "question": "Je le fais ?",
                       "actions": [{"nom": "Oui, fais-le", "phrase": f"Oui pour la tâche {n}", "faire": None}, {"nom": "Non", "phrase": f"Non pour la tâche {n}", "faire": None}]}
    return s


def _alertes(debut):
    liste = _messages(debut)
    return _sujet("messages", "Je t'ai prévenu", f"message{P._s(len(liste))}", liste, _dits(liste), {"nombre": len(liste)}) if liste else None


def _mails(debut):
    """Les mails reçus depuis et pas encore lus. La boîte ne répond pas : HAPPY le dit."""
    C, boite = vars(_core)["_courrier"], {}

    def lire():
        try:
            boite["r"] = C.recents(5, debut)
        except Exception:
            _core.logger.warning("Absence : mails illisibles.", exc_info=True)
    f = threading.Thread(target=lire, daemon=True, name="happy-absence-mails")
    f.start()
    f.join(MAILS_S)
    r = boite.get("r")
    if r is None:
        return {"cle": "mails", "titre": "Tes mails", "chiffre": "—", "unite": "", "sous": "", "lignes": [], "forme": {"nombre": 0}, "dit": "Ta boîte mail ne répond pas : je ne sais pas si tu as reçu quelque chose."}
    if not r["nombre"]:
        return None
    s = C.sujet(r, "reçus")
    a_repondre = [m for m in r["mails"] if not m["auto"]][:2]
    if a_repondre:
        m = a_repondre[0]
        s["alerte"] = {"etat": "À toi de voir", "gravite": 1, "dit": s["dit"], "question": f"Je prépare une réponse à {m['de']} ?",
                       "actions": [{"nom": f"Répondre à {x['de']}", "phrase": f"Réponds à {x['de']}", "faire": lambda x=x: C.repondre(x)} for x in a_repondre]}
    return s


def _mails_permis() -> bool:
    """Depuis le téléphone, tes mails ne se lisent que si tu l'as autorisé (Réglages › Connexions › Google)."""
    return not getattr(_core._local_lecteur, "distant", False) or bool(_core.CONFIG.get("google_mails_distant", False))


def sources(debut) -> list:
    C, O = vars(_core).get("_courrier"), vars(_core).get("_extras")
    mails = [("mails", lambda now: _mails(debut))] if C is not None and O is not None and O.mails_configures() and _mails_permis() else []
    return [("rappels", lambda now: _rappels(debut)), ("ecole", lambda now: _ecole(debut)), ("taches", lambda now: _taches(debut)),
            ("messages", lambda now: _alertes(debut))] + mails


def _depuis_fr(debut, now) -> str:
    if debut.date() == now.date():
        return "ce matin" if (debut.hour, debut.minute) == (0, 0) else P._h(debut)
    if debut.date() == now.date() - datetime.timedelta(days=1):
        return "hier" if (debut.hour, debut.minute) == (0, 0) else f"hier à {P._h(debut)}"
    return sys.modules["happy_outils"]._quand_fr(debut, now)


def scene(debut, now) -> dict:
    """Ce que happy_point joue à la place du point habituel."""
    S = sources(debut)
    rien = "Tu n'as rien raté." if any(c == "mails" for c, _f in S) else "Rien à signaler, mais je n'ai pas accès à tes mails d'ici."
    return {"titre": "Ce que tu as raté", "accueil": f"Voici ce qui s'est passé depuis {_depuis_fr(debut, now)}.", "sources": S, "fin": "C'est tout.", "rien": rien, "silence": SILENCE_S}


def par_ecrit(debut, now) -> str:
    """La même chose, sans la scène."""
    q = scene(debut, now)
    sujets = P.rassembler(now, MAILS_S + 1.5, q["sources"])
    phrases = [f"{s['alerte']['dit']} {s['alerte']['question']}" if s.get("alerte") and s["cle"] == "taches" else s["dit"] for s in sujets]
    return " ".join([q["accueil"]] + ([x for x in phrases if x] or [q["rien"]]))


# ============================================================
# À LA DEMANDE
# ============================================================
def traiter_reflexe(t: str, original: str = ""):
    now = datetime.datetime.now()
    debut = demande(original or t, now)
    if debut is None:
        return None
    if getattr(_core._local_lecteur, "capture", None) is not None or getattr(_core._local_lecteur, "distant", False):
        return par_ecrit(debut, now)
    return P.jouer(now, scene(debut, now)) or par_ecrit(debut, now)


def repondre(texte: str):
    """Depuis le téléphone (INTERCEPTEURS_QUESTION) ; sur le PC, traiter_reflexe a déjà répondu."""
    now = datetime.datetime.now()
    debut = demande(texte, now)
    return par_ecrit(debut, now) if debut is not None else None


def nouveau_tour():
    if not getattr(_core._local_lecteur, "distant", False):
        geste(time.time())                            # tu parles à HAPPY sans toucher au clavier : tu es là


def _boucle():
    while True:
        try:
            geste(time.time() - _core._pc.inactivite_secondes())
        except Exception:
            _core.logger.warning("Absence : relevé impossible.", exc_info=True)
        time.sleep(20)


def enregistrer(core):
    global _core
    _core = core
    lu = happy_disque.lire_json(_chemin(), {}, dict, en_memoire=True)
    if isinstance(lu.get("absences"), list) and isinstance(lu.get("messages"), list):
        _etat.update(geste=float(lu.get("geste") or 0), absences=lu["absences"], messages=lu["messages"])
    core.MODULES.append(sys.modules[__name__])
    core.INTERCEPTEURS_QUESTION.append(repondre)
    if not os.environ.get("JARVIS_TEST") and core._pc is not None:
        threading.Thread(target=_boucle, daemon=True, name="happy-absence").start()
