# 10.4 : les dates et les heures dites en français, à un seul endroit.
#   separer(phrase)     -> (titre, morceaux de date) ;
#   repetition(quand)   -> ("quotidien" | "hebdomadaire" | "mensuel" | "", le reste, souci) ;
#   analyser(quand)     -> la date (ou None) ;
#   doute(quand)        -> la question à poser quand la phrase peut se comprendre de deux façons (sinon "").
# Un rappel faux est pire que pas de rappel : dans le doute, HAPPY demande et ne note rien.
import datetime
import re
import unicodedata

JOURS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"]
_MOIS = ["janvier", "fevrier", "mars", "avril", "mai", "juin", "juillet", "aout", "septembre", "octobre", "novembre", "decembre"]
# minuscules sans accents, MÊME LONGUEUR que le texte d'origine : les positions trouvées servent à découper la phrase d'origine
_TABLE = str.maketrans("àâäáãéèêëíìîïóòôöõúùûüçñÿ’‘`", "aaaaaeeeeiiiiooooouuuucny'''")

_UNITES = {"un": 1, "une": 1, "deux": 2, "trois": 3, "quatre": 4, "cinq": 5, "six": 6, "sept": 7, "huit": 8, "neuf": 9, "dix": 10,
           "onze": 11, "douze": 12, "treize": 13, "quatorze": 14, "quinze": 15, "seize": 16, "dix-sept": 17, "dix-huit": 18, "dix-neuf": 19}
_DIZAINES = {"vingt": 20, "trente": 30, "quarante": 40, "cinquante": 50}
NOMBRES = {**_UNITES, **_DIZAINES}
for _d, _v in _DIZAINES.items():
    for _u, _w in _UNITES.items():
        if _w < 10:
            for _lien in ((" et ", "-et-") if _w == 1 else ("-", " ")):
                NOMBRES[f"{_d}{_lien}{_u}"] = _v + _w
_LETTRES = "|".join(sorted(NOMBRES, key=len, reverse=True))

# --- les morceaux de phrase qui disent quand (sur le texte sans accents)
_J = "(?:" + "|".join(JOURS) + ")"
_M = "(?:" + "|".join(_MOIS) + ")"
_NB = rf"(?:\d+(?:[.,]\d+)?|{_LETTRES})"
_QJ = rf"(?:\d{{1,2}}(?:er)?|premier|{_LETTRES})"                      # quantième : « 15 », « 1er », « quinze »
_MIN = rf"(?:\d{{2}}(?!\d|\s*/|\s+{_M})|\d(?=\s*min))"
_FRACTION = rf"(?:\s*(?:et\s+(?:demie?|quart)|moins\s+(?:le\s+)?(?:quart|{_NB})))?"
_HEURE_CHIFFRES = rf"\d{{1,2}}\s*(?:h(?![a-z])|heures?\b|:(?=\d))(?:\s*{_MIN}(?:\s*min(?:utes?)?\b)?)?{_FRACTION}"
_HEURE_LETTRES = rf"(?:{_LETTRES})\s+heures?\b(?:\s+{_MIN}|\s+(?:{_LETTRES})\b(?!\s+{_M}))?{_FRACTION}"
_MIDI = rf"(?:midi|minuit)\b{_FRACTION}"
_MOMENT = r"(?:\s+(?:du matin|du soir|de l'apres[- ]?midi))?"
_PARTIE = r"(?:matin|midi|soir|apres[- ]?midi)"
_H = rf"(?:{_HEURE_CHIFFRES}|{_HEURE_LETTRES}|{_MIDI}){_MOMENT}"
_H_NUE = rf"(?:{_HEURE_CHIFFRES}|{_MIDI}){_MOMENT}"                     # sans « à » : « deux heures » serait une durée
_PLAGE = rf"de\s+{_H}\s+a\s+{_H}"
_DANS = (r"dans\s+(?:(?:une\s+)?demi[- ]?heure|(?:(?:un|1|trois|3)\s+)?quarts? d'?\s?heure"
         rf"|{_NB}\s*(?:minutes?|mins?|heures?|h|jours?|semaines?|mois)(?![a-z])(?:\s*et\s+(?:demie?|quart)\b|(?:\s*et)?\s*(?:\d{{1,2}}|{_LETTRES})\s*(?:min(?:utes?)?\b)|\s*\d{{2}}(?!\d|\s*h))?)")
_FREQUENCES = (
    rf"(?:chaque|tous les|toutes les|les|un)\s+{_J}s?(?:\s+sur\s+(?:deux|2))?(?:\s*(?:,|et|ou)\s*(?:(?:chaque|tous les|les|le)\s+)?{_J}s?)*(?:\s+{_PARTIE}s?)?"
    rf"|du\s+{_J}\s+au\s+{_J}|le\s+{_J}\s+et\s+le\s+{_J}"
    rf"|(?:le\s+)?{_QJ}\s+(?:de\s+chaque|de\s+tous\s+les)\s+mois|tous\s+les\s+{_QJ}\s+du\s+mois"
    rf"|(?:chaque|tous les|toutes les)\s+(?:{_NB}\s+)?(?:jours?|semaines?|mois|ans?|annees?|week[- ]?ends?|matins?|soirs?|midis?|nuits?|heures?|minutes?)(?:\s+(?:ouvres?|ouvrables?|de (?:la )?semaine|de travail|sauf(?:\s+(?:le|les))?\s+(?:{_J}s?|week[- ]?ends?)))?"
    r"|les\s+jours\s+(?:ouvres|ouvrables|de (?:la )?semaine|de travail)"
    r"|(?:en|la)\s+semaine(?=\s*(?:$|,|a\s|de\s|d'))|quotidiennement|mensuellement|un jour sur (?:deux|2)|une fois par (?:jour|semaine|mois|an)")
_JOUR = (
    rf"(?:(?:le|ce)\s+)?{_J}\s+(?:en\s+(?:huit|quinze|8|15)|(?:de\s+)?(?:la\s+)?semaine\s+prochaine)"
    rf"|(?:(?:le|ce)\s+)?(?:{_J}\s+)?(?:le\s+)?{_QJ}\s+{_M}(?:\s+\d{{4}})?|(?:(?:le|ce)\s+)?(?:{_J}\s+)?(?:le\s+)?\d{{1,2}}/\d{{1,2}}(?:/\d{{2,4}})?"
    rf"|(?:(?:le|ce)\s+)?{_J}\s+(?:le\s+)?{_QJ}(?!\s*(?:h|heures?|:|/)(?![a-z]))(?=\s|$|,)"
    rf"|(?:(?:ce|le)\s+)?{_J}(?:\s+(?:prochain|suivant|dernier|passe))?(?:\s+{_PARTIE})?"
    r"|(?:(?:le|ce|cet|cette)\s+)?(?:apres[- ]?demain|demain|aujourd'?hui|ce soir|ce matin|cet apres[- ]?midi|cette nuit|hier)"
    rf"(?:\s+{_PARTIE})?(?:\s+en\s+(?:huit|quinze|8|15))?")
_QUANTIEME = rf"le\s+{_QJ}(?!\s*(?:h|heures?|:|/)(?![a-z]))(?:\s+(?:du\s+mois(?:\s+prochain)?|prochain))?(?=\s|$|,)"
_AVANT = r"(?:a\s+partir\s+(?:de\s+|du\s+|d')?|(?:avant|apres(?!\s+(?:midi|demain))|d'ici|jusqu'a)\s+)?"
_RE_TEMPS = re.compile(
    rf"(?<![\w'])(?:(?P<dans>{_DANS})|(?P<frequence>{_FREQUENCES})|(?P<jour>{_AVANT}(?:{_JOUR}|{_QUANTIEME}))"
    rf"|(?P<heure>{_PLAGE}|{_AVANT}(?:(?:a|vers|pour|des)\s+)?{_H_NUE}|(?:a|vers|pour|des|avant)\s+{_H}))(?![\w])")
# « à 7 » sans unité, ou une heure en lettres sans « à », collés à un jour (« demain sept heures », « demain à 7 »)
_RE_COLLE = re.compile(rf"\s*,?\s*(?:{_H}|(?:a|vers)\s+\d{{1,2}}(?=\s*(?:$|,|de\s|d'|pour\s|que\s|qu')))(?![\w])")
_RE_BLOC = re.compile(r"[\s,]*(?:et\s+)?$")


def _n(texte) -> str:
    return str(texte or "").lower().translate(_TABLE)


def _morceaux(n: str) -> list:
    """[(début, fin, genre)] : les morceaux de date, dans l'ordre de la phrase."""
    sortie, pos = [], 0
    while True:
        m = _RE_TEMPS.search(n, pos)
        if not m:
            return sortie
        fin, genre = m.end(), m.lastgroup
        sortie.append((m.start(), fin, genre))
        if genre != "heure":
            c = _RE_COLLE.match(n, fin)
            if c and c.end() > fin:
                sortie.append((fin, c.end(), "heure"))
                fin = c.end()
        pos = max(fin, m.start() + 1)


def separer(texte: str):
    """('d'appeler Karim', 'à 14h') : le titre sans les morceaux de date, et ces morceaux.
    « rappelle-moi à 8h de préparer la réunion de demain » : ce qui suit « de » fait partie du titre."""
    n = _n(texte)
    tous = _morceaux(n)
    libres = [m for m in tous if not re.search(r"\b(?:de|du|d'|des|que|qu')\s*$", n[:m[0]]) or not n[:m[0]].strip(" ,:")
              or n[m[0]:m[1]].startswith("de ")]
    if len(libres) > 1:                             # « demain de prendre le 15 » : le bus, pas la date
        autres = [m for m in libres if m[2] in ("jour", "dans", "frequence") and not re.fullmatch(_QUANTIEME, n[m[0]:m[1]])]
        if autres:
            heures = [m[0] for m in libres if m[2] == "heure"]
            libres = [m for m in libres if not re.fullmatch(_QUANTIEME, n[m[0]:m[1]]) or "mois" in n[m[0]:m[1]]
                      or any(0 <= h - m[1] < 3 for h in heures)]
    gardes = libres or tous
    dates, reste, pos = [], [], 0
    for debut, fin, _ in gardes:
        dates.append(texte[debut:fin].strip(" ,"))
        reste.append(texte[pos:debut])
        pos = fin
    reste.append(texte[pos:])
    titre = re.sub(r"\s{2,}", " ", " ".join(x.strip() for x in reste if x.strip())).strip(" ,.;:")
    return titre, " ".join(dates)


# ------------------------------------------------------------------ mise au propre : chiffres, sans accents
def _propre(texte) -> str:
    """Minuscules sans accents, apostrophes en espaces, nombres en chiffres : « à sept heures trente » -> « a 7 heures 30 »."""
    s = unicodedata.normalize("NFD", str(texte or "").lower())
    s = re.sub(r"['’`]", " ", "".join(c for c in s if unicodedata.category(c) != "Mn")).strip()
    s = re.sub(r"\ble premier\b", "le 1", s)
    s = re.sub(r"(?<!et )(?<!-)\bune?(?=\s+(?:heures?|minutes?|jours?|semaines?|mois|quart)\b)", "1", s)
    sans_un = [x for x in NOMBRES if x not in ("un", "une")]
    s = re.sub(r"(?<![a-z-])(" + "|".join(sorted(sans_un, key=len, reverse=True)) + r")(?![a-z-])", lambda m: str(NOMBRES[m[1]]), s)
    return re.sub(r"\s{2,}", " ", s)


# ------------------------------------------------------------------ question ou ordre
_RE_IMPERATIF = re.compile(r"(?:ajoute|rajoute|note|mets?|prends|inscris|enregistre|cree|programme|regle|coche|marque|termine|enleve|retire|supprime|efface|vide|barre|raye|fais|rappelle|reveille|previens|nouvelle)\b")
_RE_POLI = re.compile(r"(?:est-ce que )?(?:tu peux|peux[- ]tu|tu pourrais|pourrais[- ]tu|tu veux bien|veux[- ]tu)\b")
_RE_RAPPELLE_QUOI = re.compile(r"rappelle[- ]moi\s+(?:a\s+|de\s+|pour\s+)?(?:quand|quel(?:le)?s?|comment|combien|pourquoi|qu'est[- ]ce|est[- ]ce|c'est (?:quoi|quand|qui|ou)|qui|ce que|ce qu'|s'?il|si|de quoi|avec qui|chez qui|ou)\b")              # « rappelle-moi à quelle heure j'ai cours »
_RE_DEBUT_QUESTION = re.compile(r"(?:(?:et|mais|dis|dis[- ]moi|au fait|happy)\W+)*(?:(?:a|de|depuis|jusqu'a|pour|avec|chez|en|sur) )?(?:quand|quel(?:le)?s?|comment|combien|pourquoi|qui|quoi|qu'|est[- ]ce|c'est (?:quoi|quand|qui|ou)\b)")
_RE_MOT_QUESTION = re.compile(r"\b(?:est[- ]ce qu|quoi\b|quel(?:le)?s?\b|combien\b|comment\b|pourquoi\b|quand\b|(?:avec|chez|pour|de|a) qui\b|a[- ]t[- ](?:il|elle|on)\b"
                              r"|(?:ai|dois|puis|suis|vais|peux|faut|est|a|as|sont|va)[- ](?:je|tu|il|elle|on|ils|elles)\b)|\bou (?:pas|non)$")


def est_question(texte: str) -> bool:
    """« j'ai cours demain ? », « j'ai rendez-vous à quelle heure », « j'ai fini mes devoirs ou pas » : une question n'écrit jamais rien.
    « ajoute du lait, tu veux bien ? » et « tu peux ajouter du lait ? » restent des ordres."""
    brut = str(texte or "").strip().lower()
    n = _n(brut).rstrip(" ?!.")
    if _RE_RAPPELLE_QUOI.match(n):
        return True
    if _RE_IMPERATIF.match(n) or _RE_POLI.match(n):
        return False
    return brut.endswith("?") or bool(_RE_DEBUT_QUESTION.match(n) or _RE_MOT_QUESTION.search(n) or re.search(r"(?<!\w)où(?!\w)", brut))


# ------------------------------------------------------------------ répétitions
_SOUCI_REPETITION = ("Je sais répéter un rappel tous les jours, du lundi au vendredi, un jour par semaine ou une fois par mois. "
                     "Dis-moi par exemple « chaque lundi à 8h ». Je n'ai rien noté.")
_RE_TROP = re.compile(rf"\bsur 2\b|\bdu {_J} au {_J}\b|(?:tous les|toutes les|chaque) \d+ (?!du mois)|\bsauf\b|\bouvr(?:es?|ables?)\b|\bjours? de (?:(?:la )?semaine|travail)\b"
                      r"|\b(?:en|la) semaine\b(?! prochaine)|\bweek[- ]?ends\b|\bchaque week|(?:tous les|chaque|par) ans?\b|\bannees?\b|(?:chaque|toutes les) (?:heure|minute|nuit)s?\b"
                      rf"|{_J}s? (?:et|ou) (?:(?:chaque|tous les|les|le) )?{_J}|{_J}s?, (?:(?:le|les) )?{_J}")
_RE_SEMAINE = re.compile(r"\b(?:(?:chaque|tous les|les) )?jours? (?:de (?:(?:la )?semaine|travail)|ouvr(?:es?|ables?))\b|\b(?:en|la) semaine\b(?! prochaine)|\bdu lundi au vendredi\b")
_RE_LE_JOUR = rf"\ble ({'|'.join(JOURS)})\b(?! (?:\d|prochain|suivant|dernier|passe|en (?:8|15)|de la semaine prochaine|semaine prochaine|le \d))"


def repetition(quand: str):
    """(« quotidien », « ouvres » (du lundi au vendredi), « hebdomadaire », « mensuel » ou "", le texte de la première date, souci à dire ou "")."""
    t = _propre(quand)
    m = _RE_SEMAINE.search(t)
    if m:                                                   # « tous les jours de semaine » : le reste de la phrase peut encore poser souci
        t = re.sub(r"\s{2,}", " ", t[:m.start()] + " " + t[m.end():]).strip()
        return ("", t, _SOUCI_REPETITION) if _RE_TROP.search(t) else ("ouvres", t, "")
    if _RE_TROP.search(t):
        return "", t, _SOUCI_REPETITION
    m = re.search(rf"\b(?:chaque|tous les|les) ({'|'.join(JOURS)})s?\b", t) or re.search(_RE_LE_JOUR, t)
    if m:
        reste = t[:m.start()] + m[1] + t[m.end():]
        reste = re.sub(r"\b(?:chaque|toutes les|1 fois par|une fois par) semaines?\b", " ", reste)
        return "hebdomadaire", re.sub(r"\b(matin|soir)s\b", r"\1", reste).strip(), ""
    m = re.search(r"\b(?:chaque|tous les) (jour|matin|soir|midi)s?\b|\bquotidiennement\b|\b(?:1|une) fois par jour\b", t)
    if m:
        partie = m[1] if m[1] in ("matin", "soir", "midi") else ""
        return "quotidien", (t[:m.start()] + partie + t[m.end():]).strip(), ""
    m = re.search(r"\b(?:tous les|le) (\d{1,2})(?:er)? (?:du mois|de chaque mois|de tous les mois)\b", t)
    if m and (m[0].startswith("tous") or "chaque" in m[0] or "tous les mois" in m[0]):
        return "mensuel", (t[:m.start()] + "le " + m[1] + t[m.end():]).strip(), ""
    m = re.search(r"\b(?:chaque|tous les|une fois par|1 fois par) mois\b|\bmensuellement\b", t)
    if m:
        return "mensuel", (t[:m.start()] + t[m.end():]).strip(), ""
    m = re.search(r"\b(?:chaque|toutes les|une fois par|1 fois par) semaines?\b", t)
    if m:
        return "hebdomadaire", (t[:m.start()] + t[m.end():]).strip(), ""
    return "", t, ""


def jour_ouvre(dt):
    """Un samedi ou un dimanche devient le lundi qui suit, à la même heure."""
    return dt + datetime.timedelta(days=max(0, 7 - dt.weekday()) if dt.weekday() > 4 else 0)


def regle_fr(code: str, dt) -> str:
    """« tous les jours », « chaque lundi », « le 5 de chaque mois »."""
    if code == "quotidien":
        return "tous les jours"
    if code == "ouvres":
        return "du lundi au vendredi"
    if code == "hebdomadaire":
        return f"chaque {JOURS[dt.weekday()]}"
    if code == "mensuel":
        return f"le {'1er' if dt.day == 1 else dt.day} de chaque mois"
    return ""


# ------------------------------------------------------------------ heure
_RE_H = re.compile(rf"\b(\d{{1,2}})\s*(?:h(?![a-z])|:|heures?\b)\s*(\d{{2}}(?!\d|\s*/| {_M})|\d(?=\s*min))?"
                   r"(?:\s*min(?:utes?)?\b)?(?:\s*et (demie?|quart)\b|\s*moins (?:le )?(quart|\d{1,2})\b)?")
_RE_MIDI = re.compile(r"(?<!apres )(?<!apres-)\b(midi|minuit)\b(?: et (demie?|quart)\b| moins (?:le )?(quart|\d{1,2})\b)?")


def _heure(t: str):
    """(heure, minute), None sans heure, False si l'heure n'existe pas (« 25h »)."""
    m = _RE_MIDI.search(t)
    if m:
        h, mn, plus, moins = (12 if m[1] == "midi" else 0), 0, m[2], m[3]
    else:
        m = _RE_H.search(t)
        if not m:
            return None
        h, mn, plus, moins = int(m[1]), int(m[2] or 0), m[3], m[4]
        h = 0 if h == 24 else h
        if h > 23 or mn > 59:
            return False
        if h < 12 and re.search(r"\b(?:soir|apres[- ]?midi)\b", t):
            h += 12
    total = h * 60 + mn + (30 if (plus or "").startswith("demi") else 15 if plus else 0) - (15 if moins == "quart" else int(moins or 0))
    total %= 1440
    return total // 60, total % 60


# ------------------------------------------------------------------ jour
def _ajouter_mois(dt, n):
    a, m = dt.year + (dt.month - 1 + n) // 12, (dt.month - 1 + n) % 12 + 1
    dernier = (datetime.date(a + (m == 12), m % 12 + 1, 1) - datetime.timedelta(days=1)).day
    return dt.replace(year=a, month=m, day=min(dt.day, dernier))


def _quantieme(j: int, depuis):
    """Le prochain « 15 » à partir du jour donné (compris) ; le 31 saute les mois trop courts."""
    a, m = depuis.year, depuis.month
    for _ in range(13):
        try:
            d = datetime.date(a, m, j)
            if d >= depuis:
                return d
        except ValueError:
            pass
        a, m = a + (m == 12), m % 12 + 1
    return None


def _jour(t: str, now):
    """(date, « semaine » si seul le nom du jour est dit) ; (None, "") sans jour ; (False, "") si la date n'existe pas."""
    auj = now.date()
    saut = {"8": 7, "15": 14}
    m = re.search(rf"\b(\d{{1,2}})(?:er)? ({'|'.join(_MOIS)})(?: (\d{{4}}))?\b", t)
    s = None if m else re.search(r"\b(\d{1,2})/(\d{1,2})(?:/(\d{2,4}))?\b", t)
    if m or s:
        j, mo, a = (int(m[1]), _MOIS.index(m[2]) + 1, m[3]) if m else (int(s[1]), int(s[2]), s[3])
        annee = int(a) + (2000 if a and len(a) == 2 else 0) if a else now.year
        try:
            d = datetime.date(annee, mo, j)
            return (datetime.date(annee + 1, mo, j) if not a and d < auj else d), ""
        except ValueError:
            return False, ""
    nom = next((i for i, x in enumerate(JOURS) if re.search(rf"\b{x}\b", t)), None)
    m = re.search(rf"\b{_J} (?:le )?(\d{{1,2}})(?:er)?\b(?! ?(?:h\b|h\d|heures?|:|/))", t) or \
        re.search(r"\ble (\d{1,2})(?:er)?\b(?! ?(?:h\b|h\d|heures?|:|/))", t)
    if m:
        depuis = _ajouter_mois(auj.replace(day=1), 1) if "mois prochain" in t else auj
        return (_quantieme(int(m[1]), depuis) or False), ""
    en = re.search(r"\ben (8|15)\b", t)
    for motif, ecart in ((r"\bhier\b", -1), (r"apres[- ]?demain", 2), (r"\bdemain\b", 1),
                         (r"aujourd ?hui|ce soir|cet apres[- ]?midi|ce matin|tout a l heure", 0)):
        if re.search(motif, t):
            return auj + datetime.timedelta(days=ecart + (saut[en[1]] if en else 0)), ""
    if nom is None:
        return None, ""
    ecart = (nom - auj.weekday()) % 7
    if re.search(rf"\b{JOURS[nom]} (?:dernier|passe)\b", t):
        return auj - datetime.timedelta(days=(auj.weekday() - nom) % 7 or 7), ""
    if "semaine prochaine" in t:
        return auj + datetime.timedelta(days=7 - auj.weekday() + nom), ""
    if en:
        return auj + datetime.timedelta(days=ecart + saut[en[1]]), ""
    if re.search(rf"\b{JOURS[nom]} (?:prochain|suivant)\b", t):
        return auj + datetime.timedelta(days=ecart or 7), ""
    return auj + datetime.timedelta(days=ecart), "semaine"


# ------------------------------------------------------------------ analyse
_RE_ISO = re.compile(r"(\d{4})-(\d{1,2})-(\d{1,2})(?:[t ]+(?:a )?(\d{1,2})(?:[:h](\d{2}))?)?")
_RE_DANS = re.compile(r"\bdans (\d+(?:[.,]\d+)?)\s*(minutes?|mins?|heures?|h|jours?|semaines?|mois)(?![a-z])"
                      r"(?:\s*et (demie?|quart)\b|\s*(?:et )?(\d{1,2})(?!\d|\s*h|\s*:|\s*heures?))?")


def analyser(texte, maintenant=None):
    """Convertit un texte français en datetime (ou None). Une date passée est rendue telle quelle : c'est à l'appelant de la refuser.

    Comprend : 'dans 20 minutes', 'dans une heure et demie', 'dans trois semaines à 14h', 'demain à sept heures', 'après-demain à 7h moins
    le quart', 'vendredi 18h', 'lundi en huit', 'dimanche prochain', 'ce soir', 'le 15 à 10h', 'le 25 octobre à 14h', '25/10 à 9h',
    '2026-10-25 14:30', 'à 18h'."""
    now = maintenant or datetime.datetime.now()
    t = _propre(texte)
    if not t:
        return None
    m = _RE_ISO.search(t)
    if m:
        try:
            return datetime.datetime(int(m[1]), int(m[2]), int(m[3]), int(m[4] or 9), int(m[5] or 0))
        except ValueError:
            return None

    if re.search(r"\bdans\b", t):
        if re.search(r"demi[- ]?heure", t):
            return now + datetime.timedelta(minutes=30)
        m = re.search(r"\b(?:([13]) )?quarts? d ?heure", t)
        if m:
            return now + datetime.timedelta(minutes=15 * int(m[1] or 1))
        m = _RE_DANS.search(t)
        if m:
            n, unite = float(m[1].replace(",", ".")), m[2]
            if unite.startswith("min"):
                return now + datetime.timedelta(minutes=n)
            if unite.startswith("h"):
                return now + datetime.timedelta(hours=n, minutes=30 if (m[3] or "").startswith("demi") else 15 if m[3] else int(m[4] or 0))
            if unite == "mois":
                cible = _ajouter_mois(now, int(n))
            else:
                cible = now + datetime.timedelta(days=n * (7 if unite.startswith("s") else 1))
            heure = _heure(t[m.end(2):])            # « dans trois semaines à 14h »
            if heure is False:
                return None
            return cible.replace(hour=heure[0], minute=heure[1], second=0, microsecond=0) if heure else cible

    jour, genre = _jour(t, now)
    heure = _heure(t)
    if jour is False or heure is False:
        return None
    if heure is None:
        if jour is None:
            return None
        heure = (20, 0) if re.search(r"\bsoir\b", t) else (15, 0) if re.search(r"apres[- ]?midi", t) else (8, 0) if "matin" in t else (9, 0)
    elif heure == (0, 0) and jour is not None and "minuit" in t and (re.search(r"\bsoir\b", t) or "aujourd" in t):
        jour += datetime.timedelta(days=1)          # « ce soir à minuit » : la fin de la journée
    if jour is None:                                # heure seule : aujourd'hui si elle est à venir, sinon demain
        cible = now.replace(hour=heure[0], minute=heure[1], second=0, microsecond=0)
        return cible if cible > now else cible + datetime.timedelta(days=1)
    cible = datetime.datetime.combine(jour, datetime.time(*heure))
    if genre == "semaine" and cible <= now:
        cible += datetime.timedelta(days=7)
    return cible


def a_une_heure(quand: str) -> bool:
    t = _propre(quand)
    m = _RE_ISO.search(t)
    if m:
        return bool(m[4])
    return bool(_heure(t)) or bool(re.search(r"\bdans\b.*(?:heure|minute|\bh\b|\dh|min)", t))


# ------------------------------------------------------------------ dates impossibles
def impossible(quand: str, maintenant=None) -> str:
    """« Le 31 février n'existe pas… » : le jour ou l'heure qui n'existe pas, dit en clair. "" si tout existe."""
    now = maintenant or datetime.datetime.now()
    for a, b, genre in _morceaux(_n(quand)):
        dit, p = str(quand)[a:b], _propre(str(quand)[a:b])
        if genre == "jour" and _jour(p, now)[0] is False:
            m = re.search(rf"(?<!\w)(?:\d|{_LETTRES})", _n(dit))          # « lundi 31 février » : le 31 février
            dit = dit[m.start():] if m else dit
            annee = f" en {now.year}" if re.search(r"\b29 fevrier\b(?! \d)|\b29/0?2\b(?!/)", p) else ""
            return f"« {dit.strip(' ,')} » n'existe pas{annee}. Redis-moi le rappel avec une vraie date. Je n'ai rien noté."
        if genre == "heure" and _heure(p) is False:
            m = _RE_H.search(p)
            return f"« {m[0].strip()} » n'existe pas : les heures vont de 0h à 23h59. Redis-moi le rappel avec la bonne heure. Je n'ai rien noté."
    return ""


# ------------------------------------------------------------------ doutes
_QUELLE_HEURE = "À quelle heure exactement ? Redis-moi le rappel en entier, par exemple « demain à 7h » ou « demain à 19h ». Je n'ai rien noté."


def date_fr(d) -> str:
    return f"{JOURS[d.weekday()]} {'1er' if d.day == 1 else d.day} {MOIS[d.month - 1]}"


def doute(quand: str, maintenant=None) -> str:
    """La question à poser quand la date peut se comprendre de deux façons, sinon ""."""
    now = maintenant or datetime.datetime.now()
    code, t, souci = repetition(quand)
    if souci:
        return souci
    if _RE_ISO.search(t):
        return ""
    faux = impossible(quand, now)
    if faux:
        return faux
    if re.search(r"\b(?:avant|apres|d ici|jusqu|depuis)\b(?![- ]?(?:midi|demain))", t) or re.search(r"\b(?:a|vers) \d{1,2}$|\b(?:a|vers) \d{1,2} (?!h|:|min|et |moins|\d)", t):
        return _QUELLE_HEURE
    # deux jours, ou deux heures, différents dans la même phrase
    jours, heures = {}, {}
    for a, b, genre in _morceaux(_n(quand)):
        dit, p = str(quand)[a:b].strip(" ,"), _propre(str(quand)[a:b])
        if genre == "dans":
            d = analyser(p, now)
            if d:
                jours.setdefault(d.date(), dit)
            if re.search(r"heure|min|\d ?h", p):
                heures.setdefault(p, dit)
        elif genre == "heure":
            h = _heure(p)
            if h:
                heures.setdefault(h, dit)
        elif genre == "jour" and "partir" not in p:
            d = _jour(p, now)[0]
            if d:
                jours.setdefault(d, dit)
        elif genre == "frequence" and re.search(_J, p):
            jours.setdefault(_jour(re.search(_J, p)[0], now)[0], dit)
    for trouves in (jours, heures):
        if len(trouves) > 1:
            un, deux = list(trouves.values())[:2]
            return f"J'ai compris deux moments différents : « {un} » et « {deux} ». Redis-moi le rappel en entier avec un seul. Je n'ai rien noté."
    # « vendredi prochain » dit un mercredi : après-demain, ou la semaine d'après ?
    m = re.search(rf"\b({'|'.join(JOURS)}) (prochain|suivant|en 8|en 15)\b", t)
    if m:
        ecart = (JOURS.index(m[1]) - now.weekday()) % 7
        un = now.date() + datetime.timedelta(days=ecart or 7)
        if m[2].startswith("en"):
            un = now.date() + datetime.timedelta(days=7 if m[2] == "en 8" else 14)
            hesite = ecart == 0
        else:
            hesite = 0 < ecart < 7 - now.weekday()
        if hesite:
            dit = f"{m[1]} {m[2]}".replace("en 8", "en huit").replace("en 15", "en quinze")
            return f"« {dit} », c'est le {date_fr(un)} ou le {date_fr(un + datetime.timedelta(days=7))} ? Redis-moi le rappel avec la date. Je n'ai rien noté."
    # « lundi 5 janvier » alors que le 5 est un mardi
    m = re.search(rf"\b({'|'.join(JOURS)}) (?:le )?\d", t)
    if m:
        d = _jour(t, now)[0]
        if d and re.search(rf"\b{m[1]} (?:le )?\d{{1,2}}(?:er)?(?:/| {_M}| (?!h|:)|$)", t) and d.weekday() != JOURS.index(m[1]):
            return f"Le {date_fr(d)[len(JOURS[d.weekday()]) + 1:]} tombe un {JOURS[d.weekday()]}, pas un {m[1]}. Redis-moi le rappel avec la bonne date. Je n'ai rien noté."
    heure = _heure(t)
    if heure == (0, 0) and "minuit" in t and _jour(t, now)[0] and not re.search(r"\bsoir\b|aujourd", t):
        return "Minuit, c'est au début ou à la fin de ce jour-là ? Dis-moi par exemple « à 0h01 » ou « à 23h59 ». Je n'ai rien noté."
    if code:
        if code == "mensuel" and not _jour(t, now)[0] and not re.search(r"\bdans\b", t):
            return "Quel jour du mois, et à quelle heure ? Redis-moi le rappel en entier, par exemple « le 5 de chaque mois à 9h ». Je n'ai rien noté."
        if not a_une_heure(t):
            return _QUELLE_HEURE
        if code not in ("quotidien", "ouvres") and not _jour(t, now)[0] and not re.search(r"\bdans\b", t):
            return _SOUCI_REPETITION
    elif not a_une_heure(t) and not re.search(r"\bdans\b", t):
        dt = analyser(t, now)
        if dt is not None and dt <= now and _jour(t, now)[0] == now.date():
            return _QUELLE_HEURE                    # « aujourd'hui », et l'heure habituelle est déjà passée
    return ""
