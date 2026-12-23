"""
Les textes de HAPPY que l'on voit à l'écran, relevés dans le code (sans rien exécuter)
======================================================================================
    from outils import textes
    textes.page("web/index.html")        -> [Texte(cle="Rien de prévu.", fichier=..., ligne=...), ...]
    textes.script("web/app.js")          -> idem ; `${n} notes` et "J'ai " + n + " notes" deviennent « {0} notes », « J'ai {0} notes »
    textes.python("happy_modes.py")      -> idem, à partir des f-strings, des « % » et des additions

La clé d'un texte est le français lui-même, avec {0}, {1}... à la place de ce qui change. C'est aussi la clé du
catalogue web/langues/<langue>.json : t_langue vérifie que chaque clé y a sa traduction.
"""
import ast
import os
import re
import sys
from collections import namedtuple
from html.parser import HTMLParser

RACINE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if RACINE not in sys.path:
    sys.path.insert(0, RACINE)
from happy_langue import noyau, serrer                                      # noqa: E402  (les mêmes règles qu'à l'affichage)

Texte = namedtuple("Texte", "cle fichier ligne")
ATTRIBUTS = ("title", "placeholder", "aria-label", "alt", "label", "aria-description", "data-titre")
MOT = re.compile(r"[A-Za-zÀ-ÖØ-öø-ÿœŒ]{2,}|^à$")
BALISE = re.compile(r"<[a-zA-Z/!][^>]*>|<[a-zA-Z][^<]*$")


def lire(fichier):
    with open(os.path.join(RACINE, fichier), encoding="utf-8") as f:
        return f.read()


def cle_de(texte):
    """« · {3} notes sur {1}. » -> « {0} notes sur {1} » : sans ce qui l'entoure, les trous numérotés dans l'ordre."""
    vus = []

    def f(m):
        vus.append(m.group(0))
        return "{%d}" % (len(vus) - 1)
    return noyau(serrer(re.sub(r"\{\d+\}", f, texte)))[1]


def a_traduire(cle):
    """Reste-t-il un vrai mot une fois les trous enlevés ?"""
    return bool(MOT.search(re.sub(r"\{\d+\}", " ", cle)))


# ------------------------------------------------------------------ HTML
class _Html(HTMLParser):
    MUETS = ("script", "style", "code", "pre", "svg")
    VIDES = ("br", "img", "input", "hr", "meta", "link", "source", "path", "circle", "use", "col", "wbr")

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.sortie, self.pile = [], []

    def _muet(self):
        return any(m for _, m, _ in self.pile)

    def handle_starttag(self, balise, attrs):
        d = {k: v or "" for k, v in attrs}
        perso = d.get("translate") == "no"                       # ce que l'utilisateur a écrit : ni le texte, ni les bulles d'aide
        muet = perso or balise in self.MUETS                     # code, dessins : pas le texte, mais les bulles d'aide oui
        if not perso and not any(p for _, _, p in self.pile):
            for a in ATTRIBUTS:
                if d.get(a):
                    self.sortie.append((serrer(d[a]), self.getpos()[0]))
            if balise == "input" and d.get("type") in ("button", "submit") and d.get("value"):
                self.sortie.append((serrer(d["value"]), self.getpos()[0]))
        if balise not in self.VIDES:
            self.pile.append((balise, muet, perso))

    def handle_startendtag(self, balise, attrs):
        n = len(self.pile)
        self.handle_starttag(balise, attrs)
        del self.pile[n:]

    def handle_endtag(self, balise):
        for i in range(len(self.pile) - 1, -1, -1):
            if self.pile[i][0] == balise:
                del self.pile[i:]
                break

    def handle_data(self, donnees):
        if not self._muet() and donnees.strip():
            self.sortie.append((serrer(donnees), self.getpos()[0]))


def _html(source):
    h = _Html()
    h.feed(source)
    h.close()
    return h.sortie


def page(fichier):
    return [Texte(cle_de(c), fichier, l) for c, l in _html(lire(fichier)) if a_traduire(c)]


def style(fichier):
    """Les textes d'une feuille de style : content: "Échap pour revenir"."""
    s = lire(fichier)
    return [Texte(cle_de(m.group(1)), fichier, s.count("\n", 0, m.start()) + 1)
            for m in re.finditer(r"content:\s*\"([^\"\\]*)\"", s) if a_traduire(m.group(1))]


# ------------------------------------------------------------------ JavaScript
Jeton = namedtuple("Jeton", "genre valeur ligne")      # genre : mot, chaine, gabarit, regex, signe, nombre
_AVANT_REGEX = {"(", ",", "=", ":", "[", "!", "&", "|", "?", "{", "}", ";", "+", "-", "*", "%", "<", ">", "~", "^"}
_MOTS_AVANT_REGEX = {"return", "typeof", "case", "in", "of", "delete", "void", "throw", "new", "else", "do"}
_ECHAP = {"n": "\n", "t": "\t", "r": "\r", "b": "\b", "f": "\f", "v": "\v", "0": "\0"}


def _echappe(s, i):
    """s[i] suit un antislash : (caractère, nouvelle position)."""
    c = s[i]
    if c == "u":
        if s[i + 1] == "{":
            f = s.index("}", i)
            return chr(int(s[i + 2:f], 16)), f + 1
        return chr(int(s[i + 1:i + 5], 16)), i + 5
    if c == "x":
        return chr(int(s[i + 1:i + 3], 16)), i + 3
    if c == "\n":
        return "", i + 1
    return _ECHAP.get(c, c), i + 1


def jetons(s, i=0, ligne=1, jusqua=None):
    """Découpe du JavaScript. Un gabarit `a${b}c` donne ("gabarit", ["a", [jetons de b], "c"])."""
    sortie, n = [], len(s)
    prof = 0
    while i < n:
        c = s[i]
        if c == "\n":
            ligne += 1
            i += 1
        elif c in " \t\r\ufeff":
            i += 1
        elif s.startswith("//", i):
            i = s.find("\n", i)
            if i < 0:
                break
        elif s.startswith("/*", i):
            f = s.index("*/", i) + 2
            ligne += s.count("\n", i, f)
            i = f
        elif c in "\"'":
            j, t, l0 = i + 1, [], ligne
            while s[j] != c:
                if s[j] == "\\":
                    if s[j + 1] == "\n":
                        ligne += 1
                    if s.startswith("\r\n", j + 1):
                        ligne += 1
                        j += 3
                        continue
                    x, j = _echappe(s, j + 1)
                    t.append(x)
                else:
                    t.append(s[j])
                    j += 1
            sortie.append(Jeton("chaine", "".join(t), l0))
            i = j + 1
        elif c == "`":
            morceaux, t, j, l0 = [], [], i + 1, ligne
            while s[j] != "`":
                if s[j] == "\\":
                    x, j = _echappe(s, j + 1)
                    t.append(x)
                elif s.startswith("${", j):
                    morceaux.append("".join(t))
                    t = []
                    dedans, j, ligne = jetons(s, j + 2, ligne, "}")
                    morceaux.append(dedans)
                else:
                    ligne += s[j] == "\n"
                    t.append(s[j])
                    j += 1
            morceaux.append("".join(t))
            sortie.append(Jeton("gabarit", morceaux, l0))
            i = j + 1
        elif c == "/" and (not sortie or (sortie[-1].genre == "signe" and sortie[-1].valeur[-1] in _AVANT_REGEX)
                           or (sortie[-1].genre == "mot" and sortie[-1].valeur in _MOTS_AVANT_REGEX)):
            j, classe = i + 1, False
            while s[j] != "/" or classe:
                if s[j] == "\\":
                    j += 1
                elif s[j] == "[":
                    classe = True
                elif s[j] == "]":
                    classe = False
                j += 1
            j += 1
            while j < n and s[j].isalpha():
                j += 1
            sortie.append(Jeton("regex", s[i:j], ligne))
            i = j
        elif c.isalpha() or c in "_$#@" or ord(c) > 127:
            j = i + 1
            while j < n and (s[j].isalnum() or s[j] in "_$" or ord(s[j]) > 127):
                j += 1
            sortie.append(Jeton("mot", s[i:j], ligne))
            i = j
        elif c.isdigit():
            j = i + 1
            while j < n and (s[j].isalnum() or s[j] == "."):
                j += 1
            sortie.append(Jeton("nombre", s[i:j], ligne))
            i = j
        else:
            if jusqua and c == jusqua and prof == 0:
                return sortie, i + 1, ligne
            if c in "([{":
                prof += 1
            elif c in ")]}":
                prof -= 1
            for op in ("===", "!==", "...", "=>", "==", "!=", "<=", ">=", "&&", "||", "??", "?.", "+=", "-=", "++", "--"):
                if s.startswith(op, i):
                    sortie.append(Jeton("signe", op, ligne))
                    i += len(op)
                    break
            else:
                sortie.append(Jeton("signe", c, ligne))
                i += 1
    if jusqua:
        raise ValueError("gabarit non fermé")
    return sortie


# Chaînes jamais affichées : premier argument de ces fonctions, comparaisons, clés d'objet, etc.
_TECHNIQUES = {"querySelector", "querySelectorAll", "getElementById", "createElement", "createElementNS", "addEventListener", "removeEventListener",
               "closest", "matches", "getPropertyValue", "setProperty", "removeProperty", "getItem", "setItem", "removeItem", "getContext", "$", "$$",
               "add", "remove", "toggle", "contains", "startsWith", "endsWith", "indexOf", "lastIndexOf", "split", "RegExp", "URL",
               "import", "fetch", "api", "requestFullscreen", "dispatchEvent", "CustomEvent", "cssVar", "append_", "getAttribute", "hasAttribute",
               "removeAttribute", "importModule", "Worker", "getExtension", "getUniformLocation", "getAttribLocation", "matchMedia", "error", "warn", "log", "debug",
               "postMessage", "insertAdjacentHTML_", "Symbol", "getElementsByClassName", "getElementsByTagName", "execCommand"}
_COMPARE = {"===", "!==", "==", "!=", "case"}


def _fin_operande(j, i):
    """Position juste après l'opérande qui commence en i (appels, crochets et points compris)."""
    n = len(j)
    while i < n and ((j[i].genre == "signe" and j[i].valeur in ("!", "-", "+", "~", "++", "--")) or (j[i].genre == "mot" and j[i].valeur in ("typeof", "await", "new", "void"))):
        i += 1
    if i >= n:
        return i
    if j[i].genre == "signe" and j[i].valeur in "([{":
        i = _ferme(j, i)
    else:
        i += 1
    while i < n and j[i].genre == "signe":
        if j[i].valeur in ("(", "["):
            i = _ferme(j, i)
        elif j[i].valeur in (".", "?."):
            i += 2 if not (i + 1 < n and j[i + 1].valeur in ("(", "[")) else 1
        elif j[i].valeur in ("*", "/", "%"):
            i = _fin_operande(j, i + 1)
        else:
            break
    return i


def _ferme(j, i):
    p, n = 0, len(j)
    while i < n:
        if j[i].genre == "signe":
            if j[i].valeur in ("(", "[", "{"):
                p += 1
            elif j[i].valeur in (")", "]", "}"):
                p -= 1
                if p == 0:
                    return i + 1
        i += 1
    return n


_MONTRE = {"textContent", "innerText", "title", "placeholder", "ariaLabel", "alt"}                      # x.textContent = ...
_PASSE = {None, "echapper", "esc", "t", "maj", "capital", "toast", "fillText", "annoncer", "String"}    # f("...") : le texte est affiché


def _trous_montres(m):
    """Pour un gabarit HTML : chaque trou est-il un texte (ou une bulle d'aide) ? None s'il n'y a pas de balise."""
    if not BALISE.search("".join(x for x in m if isinstance(x, str))):
        return None
    vu, r = "", []
    for x in m:
        if isinstance(x, str):
            vu += x
        else:
            dehors = vu.rfind(">") >= vu.rfind("<")
            r.append(dehors or bool(re.search(r"(?:%s)=\"[^\"<>]*$" % "|".join(ATTRIBUTS), vu)))
            vu += "\u0001"
    return r


def _releve(j, sortie, montre=False):
    """Parcourt les jetons et ajoute à `sortie` (chaîne avec trous, ligne, technique, affichée à coup sûr) pour chaque texte trouvé."""
    n, i = len(j), 0
    pile = []                                                # pour chaque parenthèse ouverte : (fonction appelée, n° d'argument)
    affecte = None                                           # profondeur où commence « x.textContent = »
    while i < n:
        t = j[i]
        if t.genre == "mot" and t.valeur in _MONTRE and i and j[i - 1].valeur == "." and i + 1 < n and j[i + 1].valeur == "=":
            affecte = len(pile)
        elif affecte is not None and t.genre == "signe" and ((t.valeur in (";", ",") and len(pile) <= affecte) or (t.valeur in (")", "]", "}") and len(pile) <= affecte)):
            affecte = None
        if t.genre == "signe":
            if t.valeur in ("(", "[", "{"):
                f = j[i - 1].valeur if i and j[i - 1].genre == "mot" and t.valeur == "(" else None
                pile.append([f, 0, t.valeur])
            elif t.valeur in (")", "]", "}") and pile:
                pile.pop()
            elif t.valeur == "," and pile:
                pile[-1][1] += 1
            i += 1
            continue
        if t.genre not in ("chaine", "gabarit"):
            i += 1
            continue
        # début d'une addition ? on remonte : « x + "abc" » commence par un trou
        parts, k = [], i
        avant = i - 1
        prec = j[avant] if avant >= 0 else None
        debut_trou = prec is not None and prec.genre == "signe" and prec.valeur == "+" and avant > 0
        while True:
            if j[k].genre == "chaine":
                parts.append(j[k].valeur)
                f = k + 1
                if f < n and j[f].genre == "signe" and j[f].valeur in (".", "?.", "["):          # "abc".repeat(3), "a b".split(" ")
                    f = _fin_operande(j, k)
                    parts[-1] = None
            elif j[k].genre == "gabarit":
                m = j[k].valeur
                parts.append([x if isinstance(x, str) else None for x in m])
                montres = iter(_trous_montres(m) or [montre] * len(m))
                for x in m:
                    if not isinstance(x, str):
                        _releve(x, sortie, next(montres))
                f = k + 1
            else:
                f = _fin_operande(j, k)
                _releve(j[k:f], sortie, montre or affecte is not None)
                parts.append(None)
            if f < n and j[f].genre == "signe" and j[f].valeur == "+" and f + 1 < n:
                k = f + 1
                continue
            break
        texte, trous = "", 0
        plat = [None] if debut_trou else []
        for p in parts:
            plat.extend(p if isinstance(p, list) else [p])
        for p in plat:
            if p is None:
                texte += "{%d}" % trous
                trous += 1
            else:
                texte += p.replace("{", "\u2774").replace("}", "\u2775") if re.search(r"\{\d+\}", p) else p
        suiv = j[f] if f < n else None
        fonction, argument, ouvre = pile[-1] if pile else (None, 0, None)
        tech = (prec is not None and prec.valeur in _COMPARE) or (suiv is not None and suiv.genre == "signe" and suiv.valeur in ("===", "!==", "==", "!="))
        tech = tech or (fonction in _TECHNIQUES and argument == 0)
        if not tech and suiv is not None and suiv.valeur == ":" and ouvre == "{" and prec is not None and prec.valeur in ("{", ","):
            tech = "cle"
        tech = tech or (fonction == "setAttribute" and (argument == 0 or not _attribut_visible(j, i)))
        tech = tech or (prec is not None and prec.valeur == "[" and suiv is not None and suiv.valeur == "]" and avant > 0 and j[avant - 1].genre in ("mot",))
        visible = (montre or affecte is not None or (fonction in ("toast", "fillText") and argument == 0)) and all(p[0] in _PASSE and p[2] != "{" for p in pile[affecte or 0:])
        sortie.append((texte, t.ligne, tech, visible))
        i = f
    return sortie


def _attribut_visible(j, i):
    k = i - 1
    while k >= 0 and not (j[k].genre == "signe" and j[k].valeur == "("):
        k -= 1
    return k + 1 < len(j) and j[k + 1].genre == "chaine" and j[k + 1].valeur in ATTRIBUTS


_PHRASE = re.compile(r"[A-Za-zÀ-ÿœŒ'’]{2,},?[ \u00a0][^ ]*[A-Za-zÀ-ÿœŒ]")
_NOM = re.compile(r"^[A-ZÀ-Ý][a-zà-ÿœ]+( [a-zà-ÿœ]+)*$")                    # une clé d'objet qui sert aussi de nom : « Soirée film »
_CODE = re.compile(r"[{}<>=_;#]|^[\w-]*[-/.:][\w./:-]*$|\w\.\w|\d(px|em|s)\b")   # dans un trou affiché : classe, adresse, couleur...
_CSS = re.compile(r"^[\w\s.#:>+~*\[\]=\"'(),%/-]*$")


_UNITES = {"ms", "px", "em", "rem", "deg", "vh", "vw", "fps", "min", "max", "auto", "solid", "center", "none", "linear", "infinite", "tok", "tr"}


# « pendant {0} heure{1} », « , par {0} » : un bout ajouté au milieu d'une phrase
_BOUT = re.compile(r"^,? (?:sur|pendant|pour|dans|avec|sans|depuis|jusqu|en|de|du|chez|vers|à|toujours|dont|et|ou|par|encore|reste|dès|au|aux|contre|entre|environ"
                   r"|tous|toutes?|chaque|je|tu|il|ce|cette|le|la|les|un|une|plus|moins|déjà)\b.*\{\d+\}")


def ressemble(s):
    """Une chaîne sans balise est-elle un texte pour un humain (et pas un nom de classe, une couleur, une adresse...) ?"""
    c = serrer(s)
    nu = serrer(re.sub(r"\{\d+\}", " ", c))
    if not MOT.search(nu) or re.match(r"^(https?:|data:|blob:|\.{0,2}/|#|--|var\(|rgba?\(|M\d)", c) or re.search(r"^[\w.-]+/[\w.+-]+([;,]|$)", c) \
            or re.match(r"^[\w.-]+\.(md|txt|json|py|exe|log|zip)$", c):
        return False
    if re.search(r"\[[\w-]+([\^*$~|]?=|\])|\]:not\(|\bprecision (high|medium|low)p\b|\buniform \w+ \w+;", nu):          # sélecteurs CSS, programmes graphiques
        return False
    if re.search(r"[àâçéèêëîïôùûüÿœÀÂÇÉÈÊËÎÏÔÙÛÜŸŒ’«»…]", nu):
        return True
    if re.search(r"(px|em|rem|deg|vh|vw|\ds)\b|cubic-bezier|\btranslate|\bscale\(|gradient|\bsolid\b|\binset\b|[{};]", nu):
        return False
    if _PHRASE.search(nu):
        return not re.match(r"^[a-z0-9_-]+( [a-z0-9_-]+)*$", nu.strip()) or bool(re.search(r"\b(le|la|les|un|une|des|de|du|en|et|ou|au|aux|pour|par|sur|dans|avec|sans|ce|ton|ta|tes|rien|pas|plus"
                                                                                          r"|chaque|trop|moins|jamais|encore|introuvable|indisponible|atteinte|perdue|aucune?|impossible|absente?|manquante?"
                                                                                          r"|inconnue?s?|invalides?|illisibles?|interrompue|inattendu|inutilisable|requise|remplie)\b", nu))
    if re.match(r"^\{\d+\} [a-zà-ÿœ]{3,}(\{\d+\})?$", c) and nu not in _UNITES:                 # « {0} devoir{1} »
        return True
    if re.match(r"^\W*[A-ZÀ-Ý]{4,}(?![\w-])", nu):                                          # « TOUT · 12 », « ◆ INJOIGNABLE »
        return True
    return bool(re.match(r"^[^\w]*[A-ZÀ-Ý][a-zà-ÿœ]{2,}", nu)) and not re.search(r"[a-z][A-Z]|_|\.\w", nu)


def script(fichier, source=None):
    s = lire(fichier) if source is None else source
    trouve = []
    for texte, ligne, tech, montre in _releve(jetons(s.replace("\r\n", "\n")), []):
        if BALISE.search(texte):
            for c, l in _html(texte):
                if a_traduire(c) and not re.match(r"^[\w-]*(=\"?|\")$", c):
                    trouve.append(Texte(cle_de(c), fichier, ligne + l - 1))
        elif (ressemble(texte) or _BOUT.match(texte)) if not tech else tech == "cle" and _NOM.search(texte):
            trouve.append(Texte(cle_de(texte), fichier, ligne))
        elif not tech and montre:                                     # « {0} souvenir{1} » : un seul mot, mais affiché à coup sûr
            nu = re.sub(r"\{\d+\}", " ", texte).strip()
            if re.search(r"[a-zà-ÿœ]{2,}", nu) and nu not in _UNITES and not _CODE.search(nu):
                trouve.append(Texte(cle_de(texte), fichier, ligne))
    return trouve


# ------------------------------------------------------------------ Python
def _plat(n):
    """Une expression de texte -> « ... {0} ... » (None si ce n'en est pas une)."""
    if isinstance(n, ast.Constant) and isinstance(n.value, str):
        return [n.value]
    if isinstance(n, ast.JoinedStr):
        r = []
        for v in n.values:
            r.append(v.value if isinstance(v, ast.Constant) else None)
        return r
    if isinstance(n, ast.BinOp) and isinstance(n.op, ast.Add):
        a, b = _plat(n.left), _plat(n.right)
        if a is None and b is None:
            return None
        return (a or [None]) + (b or [None])
    if isinstance(n, ast.BinOp) and isinstance(n.op, ast.Mod):
        a = _plat(n.left)
        if a and all(isinstance(x, str) for x in a):
            morceaux = re.split(r"%(?:\(\w+\))?[-+ 0#]*\d*(?:\.\d+)?[sdifrgxXeE]", "".join(a))
            r = []
            for i, m in enumerate(morceaux):
                r += ([None] if i else []) + [m.replace("%%", "%")]
            return r
        return None
    if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == "format":
        a = _plat(n.func.value)
        if a and all(isinstance(x, str) for x in a):
            morceaux = re.split(r"\{[^{}]*\}", "".join(a))
            r = []
            for i, m in enumerate(morceaux):
                r += ([None] if i else []) + [m]
            return r
    return None


_CONSTANTE = re.compile(r"^[A-Z][A-Z0-9]*$")                               # une constante, un en-tête : « PATCH », « APPDATA »
_PY_TECH = {"debug", "info", "warning", "error", "exception", "critical", "log", "compile", "match", "search", "sub", "findall", "fullmatch", "finditer", "split",
            "getattr", "setattr", "hasattr", "environ", "getenv", "strip", "lstrip", "rstrip", "startswith", "endswith", "encode", "decode", "join_", "Thread",
            "add_argument", "ArgumentParser", "namedtuple", "TypeVar", "__import__", "import_module", "open", "isinstance", "strftime", "strptime", "count", "index", "find"}


def python(fichier, source=None):
    s = lire(fichier) if source is None else source
    arbre = ast.parse(s)
    docs = set()
    for n in ast.walk(arbre):
        if isinstance(n, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and n.body and isinstance(n.body[0], ast.Expr) and isinstance(n.body[0].value, ast.Constant):
            docs.add(id(n.body[0].value))
    trouve = []

    def visite(n, tech=False):
        if id(n) in docs:
            return
        if isinstance(n, ast.Call):
            nom = n.func.attr if isinstance(n.func, ast.Attribute) else getattr(n.func, "id", "")
            t = nom in _PY_TECH
            p = _plat(n)
            if p is not None and not t:
                garde(p, n, tech)
                for a in n.args + [k.value for k in n.keywords]:
                    visite(a, tech)
                return
            for c in ast.iter_child_nodes(n):
                visite(c, tech or t)
            return
        if isinstance(n, ast.Compare):
            for c in ast.iter_child_nodes(n):
                visite(c, True)
            return
        if isinstance(n, ast.Dict):
            for k in n.keys:
                if k is not None and not isinstance(k, ast.Constant):
                    visite(k, tech)
            for v in n.values:
                visite(v, tech)
            return
        if isinstance(n, ast.Subscript):
            visite(n.value, tech)
            visite(n.slice, True)
            return
        p = _plat(n)
        if p is not None:
            garde(p, n, tech)
            for c in ast.walk(n):                              # les textes rangés dans les trous : {'s' if n > 1 else ''}
                if isinstance(c, ast.FormattedValue):
                    visite(c.value, tech)
            if isinstance(n, ast.BinOp):
                for c in (n.left, n.right):
                    if _plat(c) is None:
                        visite(c, tech)
            return
        for c in ast.iter_child_nodes(n):
            visite(c, tech)

    def garde(p, n, tech):
        texte, trous = "", 0
        for x in p:
            if x is None:
                texte += "{%d}" % trous
                trous += 1
            else:
                for k, m in enumerate(re.split(r"\{[a-z_]+\}", x)):          # « Bonjour{v}. » attend un .format(v=...) plus loin
                    texte += ("{%d}" % trous if k else "") + m
                    trous += bool(k)
        if tech:
            return
        if BALISE.search(texte):
            for c, _ in _html(texte):
                if a_traduire(c):
                    trouve.append(Texte(cle_de(c), fichier, n.lineno))
        elif (ressemble(texte) or _BOUT.match(texte)) and not _CONSTANTE.match(texte):
            trouve.append(Texte(cle_de(texte), fichier, n.lineno))
    visite(arbre)
    return trouve
