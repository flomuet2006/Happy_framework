"""
H.A.P.P.Y. -- LE QUOTIDIEN, SANS ATTENDRE L'IA
================================================
Les demandes de tous les jours ont une forme simple et un résultat certain : HAPPY les traite
lui-même, tout de suite, sans réseau ni IA, et les mêmes phrases marchent au micro du PC, au
clavier, depuis le téléphone (discussion, Live, raccourci Siri) et sur Telegram :

    rappels       « rappelle-moi d'appeler Karim à 14h », « fais-moi penser à sortir le linge dans 20 min »,
                  « mets un rappel pour 19h10 »
    réveil        « réveille-moi demain à 7h », « mets une alarme à 6h45 »
    agenda        « ajoute dentiste vendredi à 10h à mon agenda », « j'ai rendez-vous chez le coiffeur
                  jeudi à 18h », « c'est quand mon prochain rendez-vous ? », « qu'est-ce que j'ai demain ? »
    tâches        « ajoute payer le loyer à ma liste de tâches », « j'ai fini payer le loyer »,
                  « qu'est-ce que j'ai à faire ? » (agenda du jour + tâches)
    notes         « note que le code du portail est 4521 », « lis mes notes »
    courses       « ajoute du lait et des œufs à la liste de courses », « qu'est-ce qu'il y a sur ma liste
                  de courses ? », « enlève le lait de la liste », « j'ai acheté les œufs », « vide la liste de courses »
    pratique      « convertis 50 dollars en euros », « est-ce qu'il va pleuvoir demain ? »

Une phrase qui ne rentre pas exactement dans ces formes (ou dont la date est incomprise) n'est PAS
devinée : elle repart vers l'IA, comme avant. Les rappels et le réveil arrivent à l'heure sur le PC
et en notification sur le téléphone (agenda de HAPPY, persistant).

Branchement : réflexe du PC (avant tout le reste) et intercepteur de question (téléphone, Telegram).
"""
import datetime
import re
import sys
import threading
import uuid

_core = None
_verrou = threading.Lock()

# minuscules sans accents, MÊME LONGUEUR que le texte d'origine : les positions trouvées dans le
# texte normalisé servent à découper le texte d'origine (on garde « Karim » avec sa majuscule)
_TABLE = str.maketrans("àâäáãéèêëíìîïóòôöõúùûüçñÿ’‘`", "aaaaaeeeeiiiiooooouuuucny'''")
_MOIS = "janvier|fevrier|mars|avril|mai|juin|juillet|aout|septembre|octobre|novembre|decembre"
_JOURS = "lundi|mardi|mercredi|jeudi|vendredi|samedi|dimanche"
_NB = r"(?:\d+(?:[.,]\d+)?|une?|deux|trois|quatre|cinq|six|sept|huit|neuf|dix|onze|douze|quinze|vingt|trente|quarante|cinquante|soixante)"
# les morceaux de date/heure qu'on retire du titre d'un rappel
_RE_TEMPS = re.compile(
    r"\b(?:dans\s+(?:une\s+)?(?:demi[- ]?heure|quart d'?heure)"
    rf"|dans\s+{_NB}\s*(?:minutes?|mins?|heures?|h|jours?|semaines?)(?:\s*(?:et\s+)?\d{{1,2}}(?:\s*min(?:utes?)?)?)?"
    r"|(?:(?:le|ce|cet|cette)\s+)?(?:apres[- ]?demain|demain|aujourd'?hui|ce soir|ce matin|cet apres[- ]?midi|cette nuit)"
    r"(?:\s+(?:matin|midi|soir|apres[- ]?midi))?"
    rf"|(?:(?:ce|le)\s+)?(?:{_JOURS})(?:\s+prochain)?(?:\s+(?:matin|midi|soir|apres[- ]?midi))?"
    rf"|(?:le\s+)?\d{{1,2}}(?:er)?\s+(?:{_MOIS})(?:\s+\d{{4}})?|(?:le\s+)?\d{{1,2}}/\d{{1,2}}(?:/\d{{2,4}})?"
    r"|(?:(?:a|vers|pour|des)\s+)?(?:\d{1,2}\s*(?:h|heures?|:)\s*(?:\d{2})?(?:\s*et\s+(?:demie?|quart))?|midi(?:\s+et\s+demie?)?|minuit)"
    r"(?:\s+(?:du matin|du soir|de l'apres[- ]?midi))?)(?![\w])")
_POLI = re.compile(r"^(?:(?:hey|ok|dis|eh)\s+)?(?:happy|kairo|jarvis)\s*[,:!]?\s*|^(?:s'il te plait|stp|svp)\s*,?\s*", re.I)
_FIN_POLIE = re.compile(r"[\s,]*(?:s'il te plait|s'il vous plait|stp|svp|merci)?[\s.!?]*$")


def _n(texte: str) -> str:
    return (texte or "").lower().translate(_TABLE)


def _nettoyer(texte: str) -> str:
    """Retire « Happy, », les formules de politesse et la ponctuation finale, en gardant la casse."""
    t = (texte or "").strip()
    for _ in range(2):
        m = _POLI.match(_n(t))
        if m:
            t = t[m.end():]
    m = _FIN_POLIE.search(_n(t))
    return t[:m.start()].strip() if m else t.strip()


def _outils():
    return sys.modules.get("happy_outils") or getattr(_core, "_extras", None)


def _separer_quand(texte: str):
    """('d'appeler Karim', 'à 14h') : le titre sans les morceaux de date, et ces morceaux."""
    n = _n(texte)
    morceaux, reste, pos = [], [], 0
    for m in _RE_TEMPS.finditer(n):
        morceaux.append(texte[m.start():m.end()])
        reste.append(texte[pos:m.start()])
        pos = m.end()
    reste.append(texte[pos:])
    titre = re.sub(r"\s{2,}", " ", " ".join(x.strip() for x in reste if x.strip())).strip(" ,.;:")
    return titre, " ".join(morceaux)


def _titre(brut: str) -> str:
    t = re.sub(r"^(?:de\s+|d'|qu'|que\s+|a\s+|à\s+|pour\s+|:\s*)", "", brut.strip(" ,.;:"), flags=re.I).strip(" ,.;:")
    t = re.sub(r"\s+(?:de|d'|a|à|pour|le|la|les)$", "", t, flags=re.I).strip()
    return t[:1].upper() + t[1:] if t else ""


def _creer_evenement(titre: str, quand: str, avant: int = 0):
    """Crée l'événement si la date est comprise, sinon None (la phrase repart vers l'IA)."""
    O = _outils()
    if O is None or not titre or not quand or O.analyser_quand(quand) is None:
        return None
    return O.ajouter_evenement(titre, quand, rappel_avant_minutes=avant)


# ------------------------------------------------------------------ rappels, réveil, agenda
_RE_RAPPEL = re.compile(r"^(?:(?:tu peux|peux[- ]tu)\s+)?(?:rappelle[- ]moi|fais[- ]moi penser|pense a me rappeler|"
                        r"n'oublie pas de me rappeler|(?:mets?|mettre|cree|ajoute|programme|fais|note)(?:[- ]moi)? (?:un |le )?rappel|rappel(?=\s+(?:pour |a |dans |demain|ce |\d)))\b\s*(?:a\s+(?=\D))?")
_RE_REVEIL = re.compile(r"^(?:(?:tu peux|peux[- ]tu)\s+)?(?:reveille[- ]moi|(?:mets?|programme|regle|cree)(?:[- ]moi)?\s+(?:un |le |une )?(?:reveil|alarme))\b")
_RE_AGENDA_AJOUT = re.compile(r"^(?:ajoute|rajoute|mets?|note|inscris|enregistre|cree)\s+(?P<a>.+?)\s+(?:a|dans|sur)\s+(?:mon|l'|le)\s*(?:agenda|calendrier)\b(?P<b>.*)$"
                              r"|^(?:ajoute|note|mets?|inscris)\s+(?:dans|a|sur)\s+(?:mon|l'|le)\s*(?:agenda|calendrier)\s*:?\s*(?P<c>.+)$")
_RE_RDV = re.compile(r"^j'ai\s+(?:un |une )?(?P<t>rendez[- ]vous|rdv|reunion|entretien|diner|dejeuner|cours|match|seance|visite|consultation)\b(?P<r>.+)$")
_MOTS_PREAVIS = re.compile(r"rendez[- ]vous|rdv|reunion|entretien|consultation|visite|dentiste|medecin|docteur|coiffeur")
_RE_PROCHAIN = re.compile(r"\b(?:mon|le|ma)\s+prochaine?\s+(?:rendez[- ]vous|rdv|evenement|rappel|reunion)\b")
_RE_PROGRAMME = re.compile(r"^(?:qu'est[- ]ce que j'ai|j'ai quoi|qu'ai[- ]je|c'est quoi mon programme|quel est mon programme|"
                           r"qu'est[- ]ce qui est prevu|qu'est[- ]ce que j'ai de prevu)(?:\s+de prevu)?"
                           r"\s*(?P<p>aujourd'?hui|demain|apres[- ]demain|cette semaine|ce week[- ]end|ce soir)?$")
_RE_A_FAIRE = re.compile(r"^(?:qu'est[- ]ce que j'ai a faire|j'ai quoi a faire|qu'ai[- ]je a faire|qu'est[- ]ce qu'il me reste a faire|"
                         r"(?:lis|donne|montre)[- ]?(?:moi )?(?:ma liste de taches|mes taches|ma to[- ]?do(?: list)?)|ma liste de taches|mes taches)"
                         r"(?:\s+aujourd'?hui)?$")


def _rappel(c: str, n: str):
    m = _RE_RAPPEL.match(n)
    if not m:
        return None
    titre, quand = _separer_quand(c[m.end():])
    # « mets-moi un rappel pour 19 h 10 », sans dire de quoi : il sonne quand même à l'heure
    seul = "rappel" in n[:m.end()].replace("rappelle", "").replace("rappeler", "")
    return _creer_evenement(_titre(titre) or ("C'est l'heure" if seul else ""), quand)


def _reveil(c: str, n: str):
    m = _RE_REVEIL.match(n)
    if not m:
        return None
    _, quand = _separer_quand(c[m.end():])
    r = _creer_evenement("Réveil", quand)
    return r and r.replace("C'est noté : « Réveil »", "Réveil programmé") + " Je sonnerai sur le PC et en notification sur ton téléphone."


def _agenda_ajout(c: str, n: str):
    m = _RE_AGENDA_AJOUT.match(n)
    if m:
        if m.group("c") is not None:
            brut = c[m.start("c"):m.end("c")]
        else:
            brut = c[m.start("a"):m.end("a")] + " " + c[m.start("b"):m.end("b")]
    else:
        m = _RE_RDV.match(n)
        if not m:
            return None
        brut = c[m.start("t"):]
    titre, quand = _separer_quand(brut)
    titre = _titre(re.sub(r"^(?:un|une|le|la)\s+", "", titre, flags=re.I))
    return _creer_evenement(titre, quand, 30 if _MOTS_PREAVIS.search(_n(titre)) and re.search(r"\d|midi|minuit", _n(quand)) else 0)


def _prochain(n: str):
    if not _RE_PROCHAIN.search(n) or not re.search(r"\b(?:quand|quel|quelle|c'est quoi|a quelle heure|ou)\b|\?$", n):
        return None
    O = _outils()
    lignes = [l for l in O.consulter_agenda("prochain").splitlines() if l.startswith("- ")]
    return f"Prochain dans ton agenda : {lignes[0][2:]}." if lignes else "Rien de prévu dans ton agenda pour l'instant."


def _programme(n: str):
    m = _RE_PROGRAMME.match(n.rstrip(" ?"))
    if not m:
        return None
    p = m.group("p") or "aujourd'hui"
    O = _outils()
    periode = "demain" if p == "demain" else "semaine" if ("semaine" in p or "week" in p) else "après-demain" if "apres" in p else "aujourd'hui"
    texte = O.consulter_agenda(periode)
    if periode == "aujourd'hui":
        taches = [t for t in O._lire("taches.json", []) if isinstance(t, dict) and not t.get("fait")]
        if taches:
            texte += f"\nEt {len(taches)} tâche(s) à faire, dont « {taches[0]['texte']} »."
    return texte


def _a_faire(n: str):
    if not _RE_A_FAIRE.match(n.rstrip(" ?")):
        return None
    O = _outils()
    agenda = O.consulter_agenda("aujourd'hui")
    return (agenda + "\n" if not agenda.startswith("Rien") else "") + O.lister_taches()


# ------------------------------------------------------------------ tâches et notes
_RE_TACHE_AJOUT = re.compile(r"^(?:ajoute|rajoute|mets?|note)\s+(?P<a>.+?)\s+(?:a|dans|sur)\s+(?:ma|la)\s+(?:liste de taches|liste des taches|to[- ]?do(?: list)?|liste des choses a faire)$"
                             r"|^(?:ajoute|nouvelle|cree|rajoute)\s+(?:une\s+)?tache\s*(?:que|:)?\s*(?P<b>.+)$")
_RE_TACHE_FINIE = re.compile(r"^(?:j'ai (?:fini|termine|fait|regle|paye|envoye|appele)|c'est fait\s*:?|coche|marque comme (?:faite?|terminee?))\s+(?:la tache\s+)?(?P<a>.+)$"
                             r"|^(?P<b>.+?)\s*,?\s*c'est (?:fait|regle|bon)$")
_RE_NOTE = re.compile(r"^(?:note|prends note|note bien|ajoute une note|nouvelle note)\s*(?:que|:|,)\s*(?P<a>.+)$")
_RE_NOTES_LIRE = re.compile(r"^(?:lis|relis|donne|montre)[- ]?(?:moi\s+)?(?:mes|les)\s+notes$|^mes notes$")
_VIDES = {"le", "la", "les", "l", "de", "du", "des", "un", "une", "d", "a", "au", "aux", "et", "mon", "ma", "mes"}


def _mots(texte: str) -> set:
    return {m for m in re.findall(r"[a-z0-9]+", _n(texte)) if m not in _VIDES and len(m) > 1}


def _meilleure(cible: str, textes: list):
    """Indice du texte le plus proche de `cible` (mots en commun), ou None si rien ne ressemble assez."""
    voulu = _mots(cible)
    if not voulu:
        return None
    meilleur, score = None, 0.0
    for i, t in enumerate(textes):
        mots = _mots(t)
        if not mots:
            continue
        commun = len(voulu & mots) + .5 * sum(1 for a in voulu for b in mots if a != b and len(a) > 3 and (a.startswith(b[:4]) or b.startswith(a[:4])))
        s = commun / max(1, min(len(voulu), len(mots)))
        if s > score:
            meilleur, score = i, s
    return meilleur if score >= .6 else None


def _tache(c: str, n: str):
    m = _RE_TACHE_AJOUT.match(n)
    if m:
        g = "a" if m.group("a") is not None else "b"
        return _outils().ajouter_tache(_titre(c[m.start(g):m.end(g)]))
    m = _RE_TACHE_FINIE.match(n)
    if not m:
        return None
    g = "a" if m.group("a") is not None else "b"
    O = _outils()
    a_faire = [t for t in O._lire("taches.json", []) if isinstance(t, dict) and not t.get("fait")]
    i = _meilleure(c[m.start(g):m.end(g)], [t["texte"] for t in a_faire])
    return None if i is None else O.terminer_tache(i + 1)       # rien de ressemblant : on laisse l'IA comprendre


def _note(c: str, n: str):
    m = _RE_NOTE.match(n)
    if m:
        return _outils().ajouter_note(c[m.start("a"):m.end("a")].strip())
    if _RE_NOTES_LIRE.match(n):
        return _outils().lire_notes()
    return None


# ------------------------------------------------------------------ liste de courses
_LISTE = r"(?:ma |la |notre )?(?:liste de courses|liste des courses|liste de course|courses)"
_RE_COURSES_AJOUT = re.compile(rf"^(?:ajoute|rajoute|mets?|note|inscris)\s+(?P<a>.+?)\s+(?:a|dans|sur|aux)\s+{_LISTE}$"
                               r"|^(?:il faut|faut|je dois|il faudra)\s+(?:que j'achete|que je rachete|acheter|racheter|prendre)\s+(?P<b>.+)$")
_RE_COURSES_LIRE = re.compile(rf"^(?:qu'est[- ]ce qu'il y a|qu'y a[- ]t[- ]il|c'est quoi|il y a quoi|quoi)\s+(?:sur|dans)\s+{_LISTE}$"
                              rf"|^(?:lis|relis|donne|montre|dis)[- ]?(?:moi\s+)?{_LISTE}$|^{_LISTE}$|^qu'est[- ]ce que je dois acheter$")
_RE_COURSES_RETIRE = re.compile(rf"^(?:enleve|retire|supprime|barre|raye|efface)\s+(?P<a>.+?)\s+(?:de|des|du)\s+{_LISTE}$|^j'ai (?:achete|pris|trouve)\s+(?P<b>.+)$")
_RE_COURSES_VIDE = re.compile(rf"^(?:vide|efface|supprime|remets? a zero|reinitialise)\s+{_LISTE}$|^j'ai fait les courses$")
_ARTICLE = re.compile(r"^(?:du|de la|de l'|des|un|une|le|la|les|l'|d'|quelques|encore|aussi|deux|trois)\s*", re.I)


def _articles(brut: str) -> list:
    morceaux = re.split(r"\s*,\s*|\s+et\s+|\s+puis\s+|\s+avec\s+", brut.strip(" .!?"))
    sortie = []
    for m in morceaux:
        m = _ARTICLE.sub("", m.strip()).strip(" .")
        if m and len(m) <= 60:
            sortie.append(m)
    return sortie


def courses() -> list:
    O = _outils()
    return [x for x in O._lire("courses.json", []) if isinstance(x, dict) and x.get("texte")]


def courses_ajouter(articles: list) -> str:
    O = _outils()
    with _verrou:
        liste = courses()
        deja = {_n(x["texte"]) for x in liste}
        ajoutes = []
        for a in articles:
            if _n(a) not in deja:
                liste.append({"id": uuid.uuid4().hex[:10], "texte": a, "date": datetime.datetime.now().isoformat(timespec="minutes")})
                deja.add(_n(a)); ajoutes.append(a)
        O._ecrire("courses.json", liste)
    if not ajoutes:
        return "C'est déjà sur la liste de courses."
    return f"Ajouté à la liste de courses : {', '.join(ajoutes)}. {len(liste)} article(s) en tout."


def courses_retirer(articles: list, strict: bool = False):
    O = _outils()
    with _verrou:
        liste = courses()
        retires = []
        for a in articles:
            i = _meilleure(a, [x["texte"] for x in liste])
            if i is not None:
                retires.append(liste.pop(i)["texte"])
        if not retires:
            return None if strict else "Je ne trouve pas ça sur la liste de courses."
        O._ecrire("courses.json", liste)
    reste = f" Il reste {len(liste)} article(s)." if liste else " La liste est vide."
    return f"Retiré de la liste : {', '.join(retires)}.{reste}"


def courses_retirer_id(ident: str) -> str:
    """Coché sur le téléphone : on retire l'article par son identifiant."""
    O = _outils()
    with _verrou:
        liste = courses()
        garde = [x for x in liste if x.get("id") != ident]
        if len(garde) == len(liste):
            return "Déjà retiré."
        O._ecrire("courses.json", garde)
    return f"{len(garde)} article(s) restant(s)."


def courses_lire() -> str:
    liste = courses()
    if not liste:
        return "La liste de courses est vide."
    return f"Sur la liste de courses ({len(liste)}) : " + ", ".join(x["texte"] for x in liste) + "."


def courses_vider() -> str:
    O = _outils()
    with _verrou:
        n = len(courses())
        O._ecrire("courses.json", [])
    return f"Liste de courses vidée ({n} article(s))." if n else "La liste de courses était déjà vide."


def _courses(c: str, n: str):
    if _RE_COURSES_VIDE.match(n):
        return courses_vider()
    if _RE_COURSES_LIRE.match(n.rstrip(" ?")):
        return courses_lire()
    m = _RE_COURSES_RETIRE.match(n)
    if m:
        g = "a" if m.group("a") is not None else "b"
        return courses_retirer(_articles(c[m.start(g):m.end(g)]), strict=(g == "b"))   # « j'ai acheté une voiture » : pas une course
    m = _RE_COURSES_AJOUT.match(n)
    if m:
        g = "a" if m.group("a") is not None else "b"
        articles = _articles(c[m.start(g):m.end(g)])
        return courses_ajouter(articles) if articles else None
    return None


# ------------------------------------------------------------------ pratique
_RE_DEVISE = re.compile(r"^(?:convertis|convertir|conversion de|combien (?:font|fait|valent|vaut|ca fait))\s+(?P<m>\d+(?:[.,]\d+)?)\s*(?P<de>[a-z€$£¥ ]{1,20}?)\s+(?:en|vers)\s+(?P<vers>[a-z€$£¥ ]{1,20})$")
_SYMBOLES = {"€": "euros", "$": "dollars", "£": "livres", "¥": "yens"}
_RE_PLUIE = re.compile(r"\b(?:va[- ]t[- ]il|est[- ]ce qu'il va|il va|risque[- ]t[- ]il de|est[- ]ce qu'il risque de)\s+(?:pleuvoir|neiger)\b"
                       r"|\b(?:faut[- ]il|il faut|dois[- ]je|je prends?|besoin d')\s*(?:un |prendre (?:un |mon )?)?parapluie\b")


def _pratique(c: str, n: str):
    m = _RE_DEVISE.match(n.rstrip(" ?"))
    if m and getattr(_core, "convertir_devise", None):
        de, vers = (_SYMBOLES.get(m["de"].strip(), m["de"].strip()), _SYMBOLES.get(m["vers"].strip(), m["vers"].strip()))
        if _core._code_devise(de) and _core._code_devise(vers):
            return _core.convertir_devise(float(m["m"].replace(",", ".")), de, vers)
    if _RE_PLUIE.search(n) and getattr(_core, "prevision_meteo", None):
        jour = next((j for j in ("apres-demain", "demain", "aujourd'hui", "lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche")
                     if j in n.replace("apres demain", "apres-demain").replace("aujourdhui", "aujourd'hui")), "aujourd'hui")
        return _core.prevision_meteo(None, jour.replace("apres-demain", "après-demain"))
    return None


# ------------------------------------------------------------------ entrée


def repondre(texte: str):
    """Réponse immédiate pour une demande du quotidien, ou None (la phrase continue son chemin)."""
    if not texte or len(texte) > 300 or _outils() is None:
        return None
    c = _nettoyer(texte)
    n = _n(c)
    if not n:
        return None
    try:
        for f in (_brief_regle, _courses, _rappel, _reveil, _agenda_ajout, _tache, _note, _pratique):
            r = f(c, n)
            if r:
                return r
        return _prochain(n) or _programme(n) or _a_faire(n)
    except Exception:
        _core.logger.exception("Quotidien : « %s » non traité.", texte[:80])
        return None


def traiter_reflexe(t: str, original: str = ""):
    return repondre(original or t)


# ------------------------------------------------------------------ brief du matin (sur le téléphone)
# Chaque jour à l'heure réglée (7:30 par défaut), une notification courte, SANS IA : météo, agenda du jour,
# tâches, liste de courses. Une seule fois par jour ; rattrapée jusqu'à 11 h si le PC était éteint.
def brief_matin() -> str:
    O = _outils()
    morceaux = []
    try:
        meteo = _core.prevision_meteo(None, "aujourd'hui") if getattr(_core, "prevision_meteo", None) else ""
        if meteo and "," in meteo and not re.search(r"ne repond|indisponible|impossible", _n(meteo)):
            ciel = meteo.split(",", 1)[1].strip().rstrip(".")
            morceaux.append(ciel[:1].upper() + ciel[1:])
    except Exception:
        pass
    agenda = [l[2:] for l in O.consulter_agenda("aujourd'hui").splitlines() if l.startswith("- ")]
    if agenda:
        morceaux.append(f"{len(agenda)} à l'agenda : " + " · ".join(a.replace("aujourd'hui à ", "") for a in agenda[:3]))
    else:
        morceaux.append("Rien à l'agenda")
    taches = [t for t in O._lire("taches.json", []) if isinstance(t, dict) and not t.get("fait")]
    if taches:
        morceaux.append(f"{len(taches)} tâche(s), dont « {taches[0]['texte']} »")
    if courses():
        morceaux.append(f"{len(courses())} article(s) sur la liste de courses")
    return ". ".join(morceaux) + "."


def _boucle_brief(arret: threading.Event):
    while not arret.wait(60):
        try:
            cfg = _core.CONFIG
            if not cfg.get("brief_matin_actif", True):
                continue
            maintenant = datetime.datetime.now()
            h, m = (int(x) for x in str(cfg.get("brief_matin_heure", "07:30")).split(":")[:2])
            aujourdhui = maintenant.date().isoformat()
            if cfg.get("brief_matin_dernier") == aujourdhui or not (datetime.time(h, m) <= maintenant.time() < datetime.time(11, 0)):
                continue
            push = sys.modules.get("happy_push")
            cfg["brief_matin_dernier"] = aujourdhui
            _core.sauvegarder_config()
            if push is not None:
                n = push.envoyer("Bonjour ☀", brief_matin(), extra={"lien": "/"})
                _core.logger.info("Brief du matin envoyé (%s téléphone(s)).", n)
        except Exception:
            _core.logger.exception("Brief du matin impossible.")


_RE_BRIEF_REGLE = re.compile(r"^(?P<v>active|desactive|coupe|arrete|remets)\s+(?:le\s+)?(?:brief|briefing|resume)\s+du\s+matin$"     # « point du matin » : happy_matin (au PC)
                             r"|^(?:envoie[- ]moi\s+|mets?\s+|regle\s+)?(?:le\s+)?(?:brief|briefing)\s+du\s+matin\s+a\s+(?P<h>\d{1,2})\s*(?:h|:)\s*(?P<mn>\d{2})?$")


def _brief_regle(c: str, n: str):
    m = _RE_BRIEF_REGLE.match(n)
    if not m:
        return None
    if m.group("h"):
        heure = f"{int(m['h']):02d}:{int(m['mn'] or 0):02d}"
        if not (0 <= int(m["h"]) <= 10):
            return "Le brief du matin part entre minuit et 10 h : choisis une heure du matin."
        _core.CONFIG.update(brief_matin_heure=heure, brief_matin_actif=True)
        _core.sauvegarder_config()
        return f"Brief du matin réglé à {heure.replace(':', ' h ')} sur ton téléphone."
    actif = m.group("v") in ("active", "remets")
    _core.CONFIG["brief_matin_actif"] = actif
    _core.sauvegarder_config()
    return "Brief du matin activé : je te l'envoie chaque jour sur le téléphone." if actif else "Brief du matin désactivé."


# outils pour l'IA, quand la phrase sort des formes reconnues (« on n'a plus de café »)
def liste_courses_ajouter(articles: str) -> str:
    return courses_ajouter(_articles(articles or "")) if _articles(articles or "") else "Aucun article à ajouter."


def liste_courses_lire() -> str:
    return courses_lire()


def liste_courses_retirer(articles: str) -> str:
    return courses_retirer(_articles(articles or ""))


def liste_courses_vider() -> str:
    return courses_vider()


_OUTILS = [
    (liste_courses_ajouter, "Ajoute un ou plusieurs articles à la liste de courses.",
     {"articles": {"type": "string", "description": "Articles séparés par des virgules, ex : 'lait, café, piles'."}}, ["articles"]),
    (liste_courses_lire, "Lit la liste de courses.", {}, []),
    (liste_courses_retirer, "Retire des articles de la liste de courses (achetés ou plus nécessaires).",
     {"articles": {"type": "string", "description": "Articles séparés par des virgules."}}, ["articles"]),
    (liste_courses_vider, "Vide toute la liste de courses (seulement si l'utilisateur le demande).", {}, []),
]


def enregistrer(core):
    global _core
    _core = core
    core.MODULES.append(sys.modules[__name__])
    core.INTERCEPTEURS_QUESTION.append(repondre)        # téléphone, Telegram : même réponse immédiate
    for cle, val in (("brief_matin_actif", True), ("brief_matin_heure", "07:30"), ("brief_matin_dernier", "")):
        core.CONFIG.setdefault(cle, val)
    import os
    if not (os.environ.get("JARVIS_SANS_BRIEF") or os.environ.get("JARVIS_TEST")):
        threading.Thread(target=_boucle_brief, args=(threading.Event(),), daemon=True, name="happy-brief-matin").start()
    deja = {t["function"]["name"] for t in core.TOOLS}
    for f, description, props, requis in _OUTILS:
        if f.__name__ in deja:
            continue
        core.OUTILS_DISPONIBLES[f.__name__] = f
        core.TOOLS.append({"type": "function", "function": {"name": f.__name__, "description": description,
                           "parameters": {"type": "object", "properties": props, "required": requis}}})
        if isinstance(getattr(core, "OUTILS_DISTANT", None), set):
            core.OUTILS_DISTANT.add(f.__name__)           # sans risque depuis le téléphone (sinon : liste de happy.py)
