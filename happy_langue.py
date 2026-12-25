"""
H.A.P.P.Y. -- LES LANGUES
=========================
Le français est écrit dans le code. Les autres langues sont dans web/langues/<code>.json, avec le français pour clé :

    "Rien de prévu": "Nothing planned",
    "{0} souvenir{1}": "{0} {0|memory|memories}"

    t("Rien de prévu.")            -> "Nothing planned." si l'interface est en anglais, sinon la phrase telle quelle
    active()                       -> "fr", "en"... : la langue affichée
    choisir("en" | "fr" | "auto")  -> change de langue, sans redémarrer ("auto" : celle de Windows)
    consigne_ia()                  -> la phrase qui demande à l'IA de répondre dans cette langue (vide en français)

La page (PC et téléphone) traduit elle-même ce qu'elle affiche : web/langue.js suit exactement les mêmes règles que ce
fichier, et t_langue vérifie qu'ils donnent le même résultat. Ici : ce qui sort sans passer par la page (voix,
notifications de Windows et du téléphone, Telegram...).

Ajouter une langue = ajouter un fichier web/langues/<code>.json. Une phrase sans traduction reste en français.
"""
import contextlib
import json
import locale
import os
import re
import sys
import threading

NOMS = {"fr": "Français", "en": "English", "es": "Español", "de": "Deutsch", "ja": "日本語"}
_DEBUT = set("{(«\"'[@#$_~<+-/\\“‘")
_FIN = set("})»\"']%$€°+_”’*/")
_JOURS = ("lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche")
_MOIS = ("janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre")
_RE_DATE = re.compile(rf"^(?:(le |ce )?({'|'.join(_JOURS)}) )?(?:(le )?(\d{{1,2}})(?:er)? ({'|'.join(_MOIS)})(?: (\d{{4}}))?)?$", re.I)
_RE_HEURE = re.compile(r"^(\d{1,2})(?:h|:)(\d{2})?$")
_ESPACES = "[\\s\u00a0\u202f]"
_RE_PARENTHESE = re.compile(r"^([^()]+) \(([^()]+)\)\Z")
_TROU = re.compile(r"\{\d+\}")
_COLLE = re.compile(r"[^\W\d_]*\{\d+\}[^\W\d_]*")                  # un trou et les lettres qui le touchent

_core = None
_verrou = threading.RLock()
_fil = threading.local()                # langue de la voix pour le fil en cours (vidéos)
_catalogues = {}                       # code -> catalogue prêt à servir (ou None si illisible)
_memo = {}                             # (langue, texte) -> traduction


# ------------------------------------------------------------------ catalogues
def dossier() -> str:
    base = getattr(sys, "_MEIPASS", None) or os.path.dirname(os.path.abspath(__file__))
    return os.path.join(base, "web", "langues")


def disponibles() -> list:
    """Les langues prêtes : le français, puis celles qui ont leur fichier."""
    try:
        presents = {f[:-5] for f in os.listdir(dossier()) if f.endswith(".json")}
    except OSError:
        presents = set()
    return ["fr"] + [c for c in NOMS if c in presents and c != "fr"]


def _mots(s: str, lettres: int = 3) -> list:
    return re.findall(r"[^\W\d_]{%d,}" % lettres, s.lower())


def _ancres(cle: str) -> list:
    """Le mot qui retrouve un motif : le plus long qui ne touche pas un trou ; sinon (« {0} problème{1} ») le mot et ses pluriels."""
    m = _mots(_COLLE.sub(" ", cle), 2)
    if m:
        return [max(m, key=len)]
    m = _mots(_TROU.sub(" ", cle), 2)
    if not m:
        return []
    a = max(m, key=len)
    return [a, a + "s", a + "x", a + "e", a + "es"]


def _patron(cle: str, vers: str) -> str:
    """« {0} mails. {1} » -> ^(...) mails(?:\\. (...))?$ : un trou vide au bord emporte la ponctuation qui le précède ou le suit.
    Le « s » du pluriel (le trou que la traduction n'a pas) ne prend que des lettres, jamais la suite de la phrase."""
    def trou(i):
        return r"([\s\S]*?)" if re.search(r"\{%d[|}]" % i, vers) else r"([^\W\d_]{0,4})"
    m, avant, apres, premier = _TROU.split(cle), "^", r"\Z", 0
    f = len(m) - 2
    if not m[0]:
        a, n, _ = noyau(m[1])
        if a and n:
            avant, premier = f"^(?:{trou(0)}{re.escape(a)})?", 1
            m = [m[1][len(a):]] + m[2:]
    if not m[-1] and len(m) > 1:
        _, n, z = noyau(m[-2])
        if z and n:
            apres = rf"(?:{re.escape(z)}{trou(f)})?\Z"
            m = m[:-2] + [m[-2][:-len(z)]]
    return avant + "".join(re.escape(x) + (trou(premier + i) if i < len(m) - 1 else "") for i, x in enumerate(m)) + apres


def _compte(vers: str, valeurs) -> bool:
    """« {0} {0|minute|minutes} » : ce qui se compte doit être un nombre."""
    return all(not valeurs[int(i)] or re.match(r"(?:[^\W\d_]+ ){0,2}[-+]?\d[\d\s.,]*\Z", valeurs[int(i)]) for i in re.findall(r"\{(\d+)\|", vers))


def _catalogue(code: str):
    with _verrou:
        if code in _catalogues:
            return _catalogues[code]
        cat = None
        try:
            with open(os.path.join(dossier(), code + ".json"), encoding="utf-8") as f:
                cat = json.load(f)
            index = {}
            for cle in cat["textes"]:
                if _TROU.search(cle):
                    p = [cle, len(_TROU.sub("", cle)) - len(_TROU.split(cle)) / 100, None]      # à mots égaux, le moins de trous
                    for a in _ancres(cle):
                        index.setdefault(a, []).append(p)
            cat["index"] = index
        except (OSError, ValueError, KeyError):
            if _core is not None:
                _core.logger.exception("Langue « %s » illisible : HAPPY reste en français.", code)
        _catalogues[code] = cat
        return cat


# ------------------------------------------------------------------ le texte sans ce qui l'entoure
def noyau(t: str) -> tuple:
    """« ⚠ Rien de prévu. » -> ("⚠ ", "Rien de prévu", ".") : la clé du catalogue est au milieu."""
    a, b = 0, len(t)
    while a < b and not t[a].isalnum() and t[a] not in _DEBUT:
        a += 1
    while b > a and not t[b - 1].isalnum() and t[b - 1] not in _FIN:
        b -= 1
    n = t[a:b]
    if n[:1] == "(" and n[-1:] == ")" and "(" not in n[1:-1]:
        m = noyau(n[1:-1])
        return t[:a + 1] + m[0], m[1], m[2] + t[b - 1:]
    return t[:a], n, t[b:]


def serrer(t: str) -> str:
    return re.sub(_ESPACES + "+", " ", t).strip()


# ------------------------------------------------------------------ dates, heures et nombres écrits en français
def _date(t: str, meta: dict):
    m = _RE_DATE.match(t)
    if not m or not (m.group(2) or m.group(5)):
        return None
    jour = meta["jours"][_JOURS.index(m.group(2).lower())] if m.group(2) else ""
    if not m.group(5):
        return jour[:1].upper() + jour[1:]
    s = (meta["date"].replace("{jour}", jour).replace("{j}", m.group(4)).replace("{mois}", meta["mois"][_MOIS.index(m.group(5).lower())])
         .replace("{a}", m.group(6) or ""))
    return re.sub(r"\s+,", ",", re.sub(r"^[\s,]+|[\s,]+$", "", s))


def _heure(t: str):
    m = _RE_HEURE.match(t)
    return f"{m.group(1)}:{m.group(2) or '00'}" if m and int(m.group(1)) < 25 else None


def _moment(t: str, cat: dict):
    """« demain à 8h30 », « mercredi 23 décembre » : None si ce n'est pas un moment."""
    if re.match(r"à \d", t):
        h = _heure(t[2:])
        return h and f"{cat['meta']['a']} {h}"
    j, sep, h = t.partition(" à ")
    if not sep:
        d = _date(t, cat["meta"])
        return d if d is not None else (_heure(t) if "h" in t else None)
    h = _heure(h)
    if h is None:
        return None
    d = _date(j, cat["meta"])
    if d is None:
        d = cat["textes"].get(j)
    return None if d is None else f"{d} {cat['meta']['a']} {h}"


def _nombres(t: str, meta: dict) -> str:
    """« 3,5 Go » -> « 3.5 GB », « 12 800 » -> « 12,800 », « 40 % » -> « 40% »."""
    if not re.search(r"\d", t):
        return t
    t = re.sub("(\\d)[\u00a0\u202f ](?=\\d{3}(?!\\d))", "\\1\x01", t)
    t = re.sub(r"(\d),(?=\d{1,2}(?!\d))", lambda m: m.group(1) + meta["decimale"], t).replace("\x01", meta["milliers"])
    t = re.sub("(\\d)([\u00a0\u202f ]?)(Ko|Mo|Go|To|ko|octets?|jetons|o(?=/s))\\b", lambda m: m.group(1) + m.group(2) + meta["unites"].get(m.group(3), m.group(3)), t)
    return re.sub("(\\d)[\u00a0\u202f ]%", lambda m: m.group(1) + meta["pourcent"], t)


# ------------------------------------------------------------------ traduire
def _motif(t: str, cat: dict):
    """Le motif du catalogue qui colle au texte avec le plus de mots fixes : (clé, valeurs des trous)."""
    mieux = valeurs = None
    for m in dict.fromkeys(_mots(t, 2)):
        for p in cat["index"].get(m, ()):
            if mieux and p[1] <= mieux[1]:
                continue
            if p[2] is None:
                p[2] = re.compile(_patron(p[0], cat["textes"][p[0]]))
            r = p[2].match(t)
            if r and _compte(cat["textes"][p[0]], r.groups()):
                mieux, valeurs = p, r.groups()
    return (mieux[0], valeurs) if mieux else None


def _remplir(modele: str, bruts, traduits, meta: dict) -> str:
    """« {0} {0|memory|memories} » : le pluriel suit le nombre du trou."""
    def f(m):
        i = int(m.group(1))
        if m.group(2) is None:
            return traduits[i] if i < len(traduits) else ""
        try:
            n = abs(float(re.match(r"-?[\d.]+", re.sub(_ESPACES, "", bruts[i]).replace(",", ".")).group(0)))
        except (AttributeError, ValueError, IndexError):
            n = 2
        return m.group(2) if n == 1 or (n == 0 and meta.get("zero_singulier")) else m.group(3)
    return re.sub(r"\{(\d+)(?:\|([^|}]*)\|([^}]*))?\}", f, modele)


def _en_tete(t: str, maj: bool) -> str:
    return (t[0].upper() if maj else t[0].lower()) + t[1:]


def _autre_casse(t: str, chercher):
    """« Autres usages » quand le catalogue connaît « autres usages » (et l'inverse) : seule la première lettre change."""
    maj = t[0] != t[0].lower()
    autre = _en_tete(t, not maj)
    r = None if autre == t else chercher(autre)
    return _en_tete(r, maj) if r else None


def _deux_bouts(t: str, cat: dict, prof: int):
    """« Paris demain », « 25 minutes sur « UML » » : dans « {0}{1} », rien ne dit où finit la première valeur. La coupe est là où
    commence un bout connu ; avant lui, un texte connu, un nombre ou un nom propre."""
    for m in re.finditer(r"(?<=[^\s,])(?=,? )", t):
        tete, queue = t[:m.start()], t[m.start():]
        fin = _brut(queue, cat, prof) if _mots(queue) and tete.count("«") == tete.count("»") else None
        if fin is not None:
            debut = _brut(tete, cat, prof)
            if debut is not None or not _mots(tete) or all(x[0].isupper() for x in tete.split()):
                return (_nombres(tete, cat["meta"]) if debut is None else debut) + fin
    return None


def _par_motif(t: str, cat: dict, prof: int):
    """« Il reste 3 min » avec le motif « Il reste {0} » : ce qui remplit les trous est traduit à son tour, sauf ce qui est cité entre « »."""
    r = _motif(t, cat)
    if not r:
        return None
    morceaux, traduits = _TROU.split(r[0]), []
    for i, v in enumerate(r[1]):
        x = "" if not v else v if re.search(r"«\s*$", morceaux[i]) else _brut(v, cat, prof + 1)
        if x is None and (i and not morceaux[i] or i + 1 < len(r[1]) and not morceaux[i + 1]):
            x = _deux_bouts(v, cat, prof + 1)
        traduits.append(x)
    if traduits[0] is None and not morceaux[0] and len("".join(morceaux)) < 14 and len(re.findall(r"(?<![^\W\d_])[a-zà-öø-ÿœ]+", r[1][0])) > 1:
        return None                                                    # un petit motif après une phrase inconnue : pas de mélange
    traduits = [_nombres(v, cat["meta"]) if x is None else x for x, v in zip(traduits, r[1])]
    x = _remplir(cat["textes"][r[0]], [v or "" for v in r[1]], traduits, cat["meta"])
    return noyau(x)[1] if None in r[1] else x


def _phrase(t: str, cat: dict, prof: int):
    exact = cat["textes"].get(t)
    if exact is None:
        exact = _autre_casse(t, cat["textes"].get)
    if exact is not None:
        return exact
    mo = _moment(t, cat)
    if mo is not None:
        return mo
    if prof >= 5:
        return None
    coupes = {s: _couper(t, s, cat, prof) for s in ("\n", ". ", " · ", " — ") if s in t}
    for s, r in coupes.items():                                        # chaque morceau est connu : plus sûr qu'un motif à trous
        if None not in r:
            return s.join(r)
    r = _par_motif(t, cat, prof)
    if r is None:
        r = _autre_casse(t, lambda x: _par_motif(x, cat, prof))
    if r is not None:
        return r
    pr = _RE_PARENTHESE.match(t)                                       # « Tes IA (3) »
    tete = _brut(pr.group(1), cat, prof + 1) if pr and _mots(pr.group(1)) else None
    if tete is not None:
        dedans = _brut(pr.group(2), cat, prof + 1)
        return f"{tete} ({_nombres(pr.group(2), cat['meta']) if dedans is None else dedans})"
    for s in ("\n", " · ", " — ", " : ", " ; ", ", "):
        if s not in t:
            continue
        p, r = t.split(s), coupes.get(s) or _couper(t, s, cat, prof)
        bruts = [_nombres(x, cat["meta"]) for x in p]
        traduits = [x is not None and x != b for x, b in zip(r, bruts)]
        if None not in r or (s in (" · ", " — ", "\n") and any(traduits)) or (s == " : " and traduits[0]) \
                or (s == ", " and any(_moment(noyau(x)[1], cat) is not None for x in p)):
            r = [b if x is None else x for x, b in zip(r, bruts)]
            return (cat["meta"]["deux_points"] if s == " : " else "; " if s == " ; " else s).join(r)
    return None


def _couper(t: str, s: str, cat: dict, prof: int) -> list:
    """Chaque morceau traduit ; None pour un morceau inconnu (un nombre, une adresse, un sigle passent tels quels)."""
    r = []
    for x in t.split(s):
        v = _brut(x, cat, prof + 1)
        r.append(_nombres(x, cat["meta"]) if v is None and not _mots(x) else v)
    return r


def _brut(s: str, cat: dict, prof: int):
    t = serrer(s)
    if not t:
        return s
    a, n, z = noyau(t)
    if not n:
        return s
    r = _phrase(n, cat, prof)
    if r is None:
        return None
    a = re.match(r"^\s*", s).group(0) + a
    if cat["meta"].get("ponctuation_collee"):
        a, z = re.sub(r"^ (?=[:;?!])", "", a), re.sub(r"^ (?=[:;?!])", "", z)
    return a + r + z + re.search(r"\s*$", s).group(0)


def t(texte, langue: str = None):
    """Le texte dans la langue affichée (inchangé en français, ou s'il n'a pas de traduction)."""
    langue = langue or active()
    if langue == "fr" or not isinstance(texte, str) or not texte:
        return texte
    cat = _catalogue(langue)
    if not cat:
        return texte
    cle = (langue, texte)
    r = _memo.get(cle)
    if r is None:
        r = _brut(texte, cat, 0) if re.search(r"[^\W\d_]{2}|\dh|^\s*à(?: \d|\s*$)", texte) else None
        if r is None:
            r = _nombres(texte, cat["meta"])
        if cat["meta"].get("point"):                                        # le point final du japonais
            r = re.sub(r"(?<=[\u3040-\u30ff\u4e00-\u9fff」）)])\.(?=\s|$) ?", cat["meta"]["point"], r)
        if len(_memo) > 6000:
            _memo.clear()
        _memo[cle] = r
    return r


# ------------------------------------------------------------------ la langue choisie
def _systeme() -> str:
    """Langue de Windows (ou du système), parmi celles qui sont prêtes ; le français sinon."""
    code = ""
    if os.name == "nt":
        try:
            import ctypes
            code = {0x0C: "fr", 0x09: "en", 0x0A: "es", 0x07: "de", 0x11: "ja"}.get(ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3FF, "")
        except Exception:
            code = ""
    if not code:
        code = (os.environ.get("LC_ALL") or os.environ.get("LC_MESSAGES") or os.environ.get("LANG") or (locale.getlocale()[0] or ""))[:2].lower()
    return code if code in disponibles() else "fr"


def choix() -> str:
    """Ce qui est réglé : "fr" (par défaut), "en"..., ou "auto"."""
    c = str((_core.CONFIG.get("langue") if _core is not None else "") or "fr")
    return c if c == "auto" or c in NOMS else "fr"


def active() -> str:
    c = choix()
    c = _systeme() if c == "auto" else c
    return c if c in disponibles() else "fr"


def page(html: bytes) -> bytes:
    """La page dit déjà la langue de HAPPY : elle s'ouvre traduite, même sur un téléphone qui n'est pas encore relié."""
    langue = active()
    return html if langue == "fr" else html.replace(b'<html lang="fr"', b'<html lang="fr" data-langue="%s"' % langue.encode(), 1)


def choisir(code: str) -> dict:
    code = str(code or "").strip().lower()
    if code != "auto" and code not in disponibles():
        return {"ok": False, "message": f"Je ne parle pas encore cette langue ({NOMS.get(code, code[:20])}).", **etat()}
    _core.CONFIG["langue"] = code
    _core.sauvegarder_config()
    _core._voix_piper = None                                           # la voix de l'autre langue se charge à la prochaine phrase
    st = getattr(_core, "_pocket", None)
    if (st is not None and _core.CONFIG.get("voix_moteur") in st.VOIX and _core.CONFIG.get("voix_homme_telechargement_auto", True)
            and st.langue_parlee() in st.LANGUES and not st.modele_present() and not os.environ.get("JARVIS_TEST")):
        st.telecharger()                                               # la voix naturelle de cette langue, une seule fois
    e = etat()
    for hook in list(getattr(_core, "HOOKS_INTERFACE", None) or []):       # les pages ouvertes changent aussitôt
        try:
            hook("langue", e)
        except Exception:
            _core.logger.exception("Langue : publication vers l'interface impossible.")
    sans_voix = " Il manque la voix de cette langue : je réponds par écrit (Réglages › Audio pour la télécharger)." if not e["voix"] else ""
    return {"ok": True, "message": f"Langue : {NOMS[e['langue']]}.{sans_voix}", **e}


def etat() -> dict:
    return {"langue": active(), "choix": choix(), "systeme": _systeme(), "voix": not getattr(_core, "_sans_voix", bool)(),
            "disponibles": [{"code": c, "nom": NOMS[c]} for c in disponibles()]}


def langue_du_fil() -> str:
    """La langue imposée à ce fil par en_langue(), ou "" si c'est celle de HAPPY."""
    code = getattr(_fil, "langue", None)
    return code if code and code != active() else ""


@contextlib.contextmanager
def en_langue(code: str):
    """Dans ce fil seulement, la voix parle cette langue (une vidéo en anglais pendant que HAPPY reste en français)."""
    avant, _fil.langue = getattr(_fil, "langue", None), code
    try:
        yield
    finally:
        _fil.langue = avant


def voix() -> dict:
    """De quoi parler dans la langue affichée : {} en français (les voix et les mots d'origine), sinon la rubrique « voix » du catalogue."""
    langue = getattr(_fil, "langue", None) or active()
    cat = None if langue == "fr" else _catalogue(langue)
    return dict(cat["meta"].get("voix") or {}, langue=langue) if cat else {}


# ------------------------------------------------------------------ ce que l'utilisateur dit
def code_google() -> str:
    """Langue demandée à la reconnaissance vocale en ligne : « fr-FR », « es-ES »..."""
    import happy_polyglotte
    return happy_polyglotte.CODES_GOOGLE.get(active(), "fr-FR")


def commande(texte: str) -> str:
    """Une commande dite dans la langue affichée (« set a timer for 5 minutes ») devient celle que les réflexes connaissent,
    en français. Tout le reste passe tel quel : l'IA comprend les cinq langues."""
    langue = active()
    if langue == "fr":
        return texte
    try:
        import happy_polyglotte
        return happy_polyglotte.en_francais(texte, langue) or texte
    except Exception:
        _core.logger.exception("Langue : commande non comprise.")
        return texte


# ------------------------------------------------------------------ l'IA répond dans la langue affichée
def consigne_ia(langue: str = None) -> str:
    langue = langue or active()
    cat = _catalogue(langue) if langue != "fr" else None
    if not cat:
        return ""
    nom = cat["meta"]["ia"]
    return (f"LANGUE : l'utilisateur a choisi {nom}. Tout ce qui lui est destiné doit être écrit en {nom}, même si une consigne plus haut "
            "dit « en français ». Ne traduis pas les noms, les commandes, le code, les clés JSON ni les mots imposés mot pour mot ; "
            "s'il demande lui-même un texte dans une autre langue, suis sa demande.")


def pour_ia(messages: list) -> list:
    """Les messages d'une demande à l'IA, avec la consigne de langue à la fin de la consigne système (rien en français)."""
    c = consigne_ia()
    if not c or not messages:
        return messages
    if any(isinstance(m, dict) and m.get("role") == "system" and "LANGUE : l'utilisateur a choisi" in str(m.get("content")) for m in messages):
        return messages
    m0 = messages[0]
    if isinstance(m0, dict) and m0.get("role") == "system" and isinstance(m0.get("content"), str):
        return [{**m0, "content": m0["content"] + "\n\n" + c}] + list(messages[1:])
    return [{"role": "system", "content": c}] + list(messages)


# ------------------------------------------------------------------ à l'écrit et à la voix
_LANGUES_DITES = {"francais": "fr", "french": "fr", "anglais": "en", "english": "en", "espagnol": "es", "spanish": "es",
                  "allemand": "de", "german": "de", "japonais": "ja", "japanese": "ja"}
_RE_CHANGER = re.compile(r"^\s*(?:(?:happy|jarvis)[ ,]*)?(?:(?:passe|mets?|bascule|remets?|repasse|reviens?|affiche)(?:[- ]toi)?(?:\s+(?:l'interface|l'appli(?:cation)?|happy|tout))?"
                         r"\s+en\s+|change\s+(?:la\s+)?langue\s+(?:en|pour)\s+(?:l'|le\s+)?|(?:switch|change)\s+(?:the\s+)?(?:language\s+)?(?:back\s+)?to\s+)"
                         r"(francais|french|anglais|english|espagnol|spanish|allemand|german|japonais|japanese)\s*[.!]?\s*$")


def traiter_reflexe(texte: str, original: str = ""):
    """« Mets l'interface en anglais », « repasse en français », « switch to English »."""
    import unicodedata
    n = "".join(c for c in unicodedata.normalize("NFD", (original or texte or "").lower().replace("’", "'")) if unicodedata.category(c) != "Mn")
    m = _RE_CHANGER.match(n)
    if not m:
        return None
    r = choisir(_LANGUES_DITES[m.group(1)])
    return r["message"]


def enregistrer(core):
    global _core
    _core = core
    core.CONFIG.setdefault("langue", "fr")
    if isinstance(getattr(core, "MODULES", None), list):
        core.MODULES.append(sys.modules[__name__])
