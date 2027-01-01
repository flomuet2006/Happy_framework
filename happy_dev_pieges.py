"""
H.A.P.P.Y. -- HAPPY-DEV : LES PIÈGES D'UNE DEMANDE
==================================================
Une demande courte cache souvent une raison de la rater : un mot déjà pris, une limite écrite à deux endroits, des données déjà
enregistrées. Une règle par piège ne suffirait pas, il en reste toujours un autre. Quand le travail a l'air fini, une seule fois :

    restes            sans IA : l'ancienne valeur que le travail vient de remplacer, et qui existe encore ailleurs
    sans_traduction   sans IA : le texte nouveau dont les voisins sont traduits, mais pas lui
    cles_renommees    sans IA : une clé interne changée, alors que des données enregistrées contiennent encore l'ancienne
    mots_pris         sans IA : le code nouveau attrape des phrases qu'un autre fichier écoute déjà
    TRADUIRE          une IA traduit, le programme range la traduction au bon endroit
    RECHERCHE, lire   une IA qui n'a pas codé essaie de prendre le travail en défaut

Mesuré : cherchés AVANT de coder et ajoutés à la liste, ces pièges faisaient moins bien et trois fois plus lent. Une IA gratuite en
invente, et le travail tournait autour. Ce ne sont donc que des remarques, à la fin, qui ne retiennent rien.

Ce fichier ne fait que du texte : il n'appelle aucune IA et n'écrit rien.
"""
import ast
import difflib
import json
import re

PIEGES_MAX = 3
TABLE = re.compile(r"(?:^|/)(?:langues?|lang|locales?|i18n|traductions?)/[^/]+\.json$")      # un fichier de traductions
_POLITESSE = set("faut puisse puissent pouvoir doit doivent soit soient bien".split())

RECHERCHE = """Un développeur dit que son travail est fini. Tu es la personne méfiante de l'équipe : tu ne codes pas, tu essaies de le prendre en défaut. \
Lis ce qu'il a changé et le code tel qu'il est maintenant, et cherche ce que l'auteur va rencontrer de cassé ou de manquant en s'en servant :
- la même valeur, limite, liste ou phrase écrite ailleurs et pas changée, alors que c'est la même chose ;
- une chose qui marchait avant et que ce changement a cassée, ou changée sans que l'auteur le demande ;
- un mot ou un nom déjà pris, un autre morceau de code qui répond avant ;
- les données déjà enregistrées avec l'ancien format ou l'ancien nom ;
- un cas du même genre que celui de l'auteur, et raté : impossible, vide, juste à la limite, majuscules, accents ;
- un ajout qui n'arrive pas tel quel devant l'auteur.
Écris de zéro à trois lignes, seulement des problèmes sûrs, que tu peux montrer : « - ce que l'auteur fait, et ce qu'il obtient de faux (fichier : la ligne en cause) ». Ne propose aucune amélioration, \
ne répète pas la demande, ne commente pas ce qui est bien. Le plus souvent il n'y a rien : réponds alors seulement RIEN."""


def lire(reponse: str, deja=()) -> list:
    """Les remarques, sans celles qui répètent la demande."""
    lignes = [m.group(1).strip().replace("**", "") for l in str(reponse or "").split("\n") if (m := re.match(r"\s*(?:[-*•–]|\d+[.)])\s+(.{15,})", l))]
    vus, sortie = set(), []
    for l in (x[:350] for x in lignes):
        cle = re.sub(r"\W+", " ", l.lower()).strip()
        mots = _mots(l.split(" (")[0]) - _POLITESSE
        if cle in vus or re.match(r"(?:rien|aucun)\b", cle) or (mots and any(len(mots & _mots(d)) >= 0.85 * len(mots) for d in deja)):
            continue
        vus.add(cle)
        sortie.append(l)
    return sortie[:PIEGES_MAX]


# ================================================================ le texte nouveau sans traduction
def sans_traduction(modifies: dict, fichiers) -> list:
    """[(texte, [fichiers de langue où il manque])]. Un texte ne compte que si d'autres textes du même fichier de code sont traduits."""
    tables, fichiers = {}, list(fichiers)
    for nom, texte in fichiers:
        if TABLE.search(nom):
            try:
                t = json.loads(texte)
            except ValueError:
                continue
            t = t.get("textes", t) if isinstance(t, dict) else {}
            if isinstance(t, dict) and t and all(isinstance(v, str) for v in t.values()):
                tables[nom] = t
    sortie = {}
    for nom, (avant, apres) in modifies.items() if tables else ():
        if not nom.endswith(".py"):
            continue
        avant, apres = (re.sub(r"\"\"\"[\s\S]*?\"\"\"", "", x) for x in (avant, apres))      # l'explication en tête d'une fonction ne se traduit pas
        famille = [t for n, t in fichiers if not avant.strip() and "_" in nom and n != nom and n.endswith(".py") and n.startswith(nom.split("_")[0] + "_")]
        textes = lambda c: {a or b for a, b in re.findall(r"(?<![\w])\"([^\"\n{}]{4,200})\"|(?<![\w])'([^'\n{}]{4,200})'", c)}
        ici, remplaces = textes(apres), {}                               # un nom d'un seul mot, « Prune » devenu « Violet » : traduit avant, donc à traduire
        a, b = avant.split("\n"), apres.split("\n")
        for genre, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
            for x, y in zip(a[i1:i2], b[j1:j2]) if genre == "replace" and i2 - i1 == j2 - j1 else ():
                m, n = re.findall(r"[\"']([^\"'\n]{2,200})[\"']", x), re.findall(r"[\"']([^\"'\n]{2,200})[\"']", y)
                remplaces.update({w: v for v, w in zip(m, n) if v != w} if len(m) == len(n) else {})
        for table, t in tables.items():
            for neuf, vieux in remplaces.items():
                if vieux in t and neuf not in t and re.match(r"[A-ZÀ-Ý]", neuf):
                    sortie.setdefault(neuf, []).append(table)
            if len(ici & set(t)) + len(textes(avant) & set(t)) == 0 and sum(bool(textes(f) & set(t)) for f in famille) < 2:      # un module tout neuf : ses frères sont traduits
                continue
            for x in sorted(ici - textes(avant) - set(t) - set(sortie.keys() & remplaces.keys())):
                if re.match(r"[A-ZÀ-Ý]", x) and (" " in x.strip() or x[-1] in ".!?"):
                    sortie.setdefault(x, []).append(table)
    return list(sortie.items())[:6]


TRADUIRE = """Tu traduis les textes d'un logiciel, écrits en français. Garde le ton, la ponctuation et tout ce qui est entre accolades ({0}). \
Réponds seulement par un objet JSON : {"texte français": {"en": "traduction"}}, avec pour chaque texte exactement les langues demandées. Rien d'autre."""


def lire_traductions(reponse: str, textes: list, langues) -> dict:
    """{texte: {langue: traduction}} si tout y est, sinon {}. Une petite IA recopie parfois l'exemple : « … » n'est pas une traduction."""
    m = re.search(r"\{.*\}", str(reponse or ""), re.S)
    try:
        lu = json.loads(m.group(0)) if m else {}
    except ValueError:
        return {}
    net = {k.strip(): v for k, v in lu.items() if isinstance(v, dict)} if isinstance(lu, dict) else {}
    sortie = {t: {l: str(net.get(t.strip(), {}).get(l) or "").strip() for l in langues} for t in textes}
    return sortie if all(vraie(t, x) for v in sortie.values() for t, x in v.items()) else {}


def vraie(langue: str, traduction: str) -> bool:
    return bool(re.search(r"\w", traduction))


# ================================================================ un nom que rien ne crée
def _absents(texte: str) -> dict:
    """{nom: ligne} : lus dans ce fichier, créés nulle part."""
    import ast
    import builtins
    try:
        arbre = ast.parse(texte.lstrip("\ufeff"))
    except (SyntaxError, ValueError):
        return {}
    crees, lus = set(dir(builtins)) | {"__file__", "__name__", "__doc__", "__path__", "__spec__", "__package__", "__class__", "__builtins__"}, {}
    for n in ast.walk(arbre):
        if isinstance(n, ast.Name):
            if isinstance(n.ctx, ast.Load):
                lus.setdefault(n.id, n.lineno)
            else:
                crees.add(n.id)
        elif isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            crees.add(n.name)
        elif isinstance(n, ast.arg):
            crees.add(n.arg)
        elif isinstance(n, (ast.Import, ast.ImportFrom)):
            if any(a.name == "*" for a in n.names):
                return {}
            crees.update((a.asname or a.name).split(".")[0] for a in n.names)
        elif isinstance(n, (ast.Global, ast.Nonlocal)):
            crees.update(n.names)
        else:                                                            # « except … as e », « case … as x »
            crees.update(x for x in (getattr(n, "name", None), getattr(n, "rest", None)) if isinstance(x, str))
    return {} if re.search(r"globals\(\)\s*(?:\[|\.update|\.setdefault)", texte) else {n: l for n, l in lus.items() if n not in crees}


def noms_absents(modifies: dict) -> list:
    """[(fichier, ligne, nom)] : ceux que le changement ajoute. « _RE_DE.match(n) » sans « _RE_DE = … » : le fichier se lit, et plante dès qu'on s'en sert."""
    return [(nom, l, mot) for nom, (avant, apres) in modifies.items() if nom.endswith(".py") for mot, l in _absents(apres).items() if mot not in _absents(avant)]


# ================================================================ un mot déjà pris
def mots_pris(modifies: dict, fichiers) -> list:
    """[(mot, fichier, numéro, ligne)] : le code ajouté attrape tout ce qui commence par « stop » (ou le contient), et un autre fichier écoute déjà
    « stop la musique »."""
    neufs = {}
    for nom, (avant, apres) in modifies.items():
        if nom.endswith((".py", ".js")):
            for l in set(apres.split("\n")) - set(avant.split("\n")):
                for a, b in re.findall(r"""\.starts_?with\(\s*["'](\w[^"'\n]{2,30})["']|["'](\w[^"'\n]{2,30})["']\s+in\s+\w""", l, re.I):
                    if f'"{a or b}"' not in avant and f"'{a or b}'" not in avant:
                        neufs.setdefault((a or b).strip().lower(), nom)
    sortie = []
    for nom, texte in fichiers if neufs else ():
        if not nom.endswith((".py", ".js")):
            continue
        for n, l in enumerate(texte.split("\n"), 1):
            for mot, ici in neufs.items():
                if nom != ici and re.search(r"\bre\.|==|\bin\b|starts_?with|\.test\(|\.match\(|includes", l, re.I) \
                        and any(re.search(rf"(?<!\w){re.escape(mot)}(?!\w)", x.lower()) for x in re.findall(r"\"[^\"\n]*\"|'[^'\n]*'", l)):
                    sortie.append((mot, nom, n, l.strip()[:200]))
    return sortie[:4]


# ================================================================ une clé interne renommée
def cles_renommees(modifies: dict) -> list:
    """[(fichier, ancienne clé, nouvelle clé)] : « "prune": {…} » devenu « "violet": {…} ». Ce que l'utilisateur a déjà enregistré garde l'ancienne."""
    cle, sortie = re.compile(r"""^\s*["']([\w-]+)["']\s*:\s*(.+)$"""), []
    for nom, (avant, apres) in modifies.items():
        if not avant or not nom.endswith((".py", ".js")):
            continue
        a, b = avant.split("\n"), apres.split("\n")
        for genre, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
            if genre != "replace" or i2 - i1 != j2 - j1:
                continue
            for x, y in zip(a[i1:i2], b[j1:j2]):
                m, n = cle.match(x), cle.match(y)
                if m and n and m.group(1) != n.group(1) and difflib.SequenceMatcher(None, m.group(2), n.group(2)).ratio() > 0.7 \
                        and not re.search(rf"[\"']{re.escape(m.group(1))}[\"']", apres):
                    sortie.append((nom, m.group(1), n.group(1)))
    return sortie[:4]


_COUPLES = ((r"2[34]", r"(?:59|60)", "l'heure", "les minutes", "12h75"), (r"(?:59|60)", r"2[34]", "les minutes", "l'heure", "25h10"),
            (r"(?:31|32)", r"1[23]", "le jour", "le mois", "12/15"), (r"1[23]", r"(?:28|29|30|31|32)", "le mois", "le jour", "45/06"))


def bornes_voisines(modifies: dict) -> list:
    """[(fichier, ce qui est vérifié, ce qui ne l'est pas, exemple)] : le nouveau code borne l'heure, et laisse passer « 12h75 »."""
    borne, sortie = r"(?:<=?|>=?|range\(|between\W+)\s*{0}\b|\b{0}\s*(?:<=?|>=?)", []
    for nom, (avant, apres) in modifies.items():
        if not nom.endswith((".py", ".js", ".html")):
            continue
        neuves = "\n".join(l[2:] for l in difflib.ndiff(avant.split("\n"), apres.split("\n")) if l.startswith("+ "))
        for a, b, fait, oublie, exemple in _COUPLES:
            sujet = r"heure|minute|\dh|hour" if "h" in exemple else r"\bdates?\b|\bmois\b|\bjours?\b|month"
            if re.search(borne.format(a), neuves) and re.search(sujet, neuves, re.I) and len(re.findall(r"\\d", apres)) > 1 and not re.search(borne.format(b), apres) \
                    and not re.search(r"strptime|fromisoformat|datetime\(|\btime\(|new Date", neuves):
                sortie.append((nom, fait, oublie, exemple))
                break
    return sortie


def singuliers(modifies: dict) -> list:
    """[(fichier, mot accepté, [mots oubliés])] : « heures » accepte maintenant « heure », mais « minutes », juste à côté, refuse toujours « minute »."""
    def listes(texte):
        for m in re.finditer(r"\w{3,}\??(?:\|\w{3,}\??)+", texte):
            mots = m.group(0).split("|")
            yield {x[:-2] if x.endswith("s?") else x for x in mots if not x.endswith("s")} & {x.rstrip("?")[:-1] for x in mots if x.rstrip("?").endswith("s")}, {x[:-1] for x in mots if x.endswith("s")}
    sortie = []
    for nom, (avant, apres) in modifies.items():
        deja = set().union(*(seuls for seuls, _ in listes(avant)))
        for seuls, pluriels in listes(apres):
            neufs, oublies = seuls - deja, sorted(pluriels - seuls)
            if neufs and oublies and any(neufs <= x for _, x in listes(avant)):
                sortie.append((nom, sorted(neufs)[0], oublies[:4]))
    return sortie[:2]


CLE_VOULUE = re.compile(r"\b(?:cl[ée]s?|identifiants?|internes?|variables?|dans le code)\b", re.I)      # l'auteur parle du code lui-même : on ne touche à rien


def cle_normale(reproche: str, modifies: dict, demande: str) -> bool:
    """« La clé reste « prune » au lieu de « violet » » : c'est voulu, ce que l'auteur a enregistré la contient. Vrai seulement si l'ancien texte affiché,
    lui, a bien disparu des fichiers modifiés. Sinon une IA qui relit et le programme se contredisaient sans fin."""
    if CLE_VOULUE.search(demande) or not re.search(r"\bcl[ée]s?\b|dictionnaire|\bliste\b|[A-Z]{3,}_[A-Z]+", reproche or ""):
        return False
    for mot in set(re.findall(r"[\"'`«]\s*([a-z][\w-]{2,})\s*[\"'`»]", reproche)):
        cle = re.compile(rf"""["']{re.escape(mot)}["']\s*:""")
        if any(cle.search(a) and cle.search(b) for a, b in modifies.values()):
            affiche = re.compile(rf"""["']{re.escape(mot[:1].upper() + mot[1:])}["']""")
            code = [x for n, x in modifies.items() if not n.endswith(".json")]      # une traduction de l'ancien nom peut rester : personne ne la voit
            return any(affiche.search(a) for a, b in code) and not any(affiche.search(b) for a, b in code)
    return False


def _listes_decalees(modifies: dict) -> list:
    """[(clé, nom inventé)] : la clé est restée « prune », mais une liste de noms permis dit maintenant « violet ». Plus rien ne la reconnaît."""
    texte, sortie = re.compile(r"""["']([a-z][\w-]+)["'](?!\s*:)"""), []
    cles = lambda t: set(re.findall(r"""["']([a-z][\w-]+)["']\s*:""", t))
    toujours = set().union(*(cles(a) & cles(b) for a, b in modifies.values())) if modifies else set()
    connues = set().union(*(cles(b) for _, b in modifies.values())) if modifies else set()
    for nom, (avant, apres) in modifies.items():
        a, b = avant.split("\n"), apres.split("\n")
        for genre, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
            if genre == "replace" and i2 - i1 == j2 - j1:
                for x, y in zip(a[i1:i2], b[j1:j2]):
                    m, n = texte.findall(x), texte.findall(y)
                    if len(m) == len(n) > 1:                              # une liste : une seule valeur, c'est peut-être un choix
                        sortie += [(v, w) for v, w in zip(m, n) if v != w and v in toujours and w not in connues and v not in n]
    return sortie


def perimes(modifies: dict) -> list:
    """[(fichier, ligne, ligne corrigée)] : la limite passe de 100 à 150, et le message juste à côté dit encore « entre 0 et 100 »."""
    nombre, sortie = re.compile(r"(?<![\w.#])\d{2,}(?![\w.])"), []
    for nom, (avant, apres) in modifies.items():
        a, b = avant.split("\n"), apres.split("\n")
        for genre, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
            if genre != "replace" or i2 - i1 != j2 - j1:
                continue
            for i, j in zip(range(i1, i2), range(j1, j2)):
                m, n = nombre.findall(a[i]), nombre.findall(b[j])
                changes = {(v, w) for v, w in zip(m, n) if v != w} if len(m) == len(n) else set()
                if len(changes) != 1:
                    continue
                vieux, neuf = changes.pop()
                for k in range(max(0, j - 2), min(len(b), j + 3)):
                    dedans = re.search(rf"""(["'`])[^"'`]*[^\W\d_]{{3,}} [^"'`]*(?<![\w.]){vieux}(?!\w)[^"'`]*\1""", b[k]) if k != j else None
                    if dedans and b[k] in a and b.count(b[k]) == 1 and _mots(b[k]) & _mots(b[j]):
                        sortie.append((nom, b[k], re.sub(rf"(?<![\w.]){vieux}(?!\w)", neuf, b[k])))
    return list(dict.fromkeys(sortie))[:4]


def remettre_cles(modifies: dict) -> dict:
    """{fichier: texte corrigé} : le programme remet l'ancienne clé là où une IA l'a renommée, sans toucher au texte affiché. Lui le répéter ne suffisait pas."""
    texte, corriges = re.compile(r"""(["'])([\w-]+)\1(\s*:)?"""), {}
    for vieille, neuve in list(dict.fromkeys([(v, n) for _, v, n in cles_renommees(modifies)] + _listes_decalees(modifies))):
        for nom, (avant, apres) in modifies.items():
            a, b = avant.split("\n"), corriges.get(nom, apres).split("\n")
            for genre, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
                if genre != "replace" or i2 - i1 != j2 - j1:
                    continue
                for i, j in zip(range(i1, i2), range(j1, j2)):
                    x, y = list(texte.finditer(a[i])), list(texte.finditer(b[j]))
                    if len(x) != len(y):
                        continue
                    for m, n in reversed(list(zip(x, y))):               # « "prune": "prune" » : la clé seulement, jamais le texte à côté
                        if m.group(2) == vieille and n.group(2) == neuve and (n.group(3) or not any(z.group(3) for z in y)):
                            b[j] = b[j][:n.start(2)] + vieille + b[j][n.end(2):]
            if "\n".join(b) != apres:
                corriges[nom] = "\n".join(b)
    return corriges


# ================================================================ l'ancienne valeur restée ailleurs
_VIDES = set("return self none true false import from const function document this else pour dans avec classe class style text value".split())


def _valeurs(ligne: str) -> set:
    """Les nombres et les textes écrits dans une ligne de code."""
    textes = {v for a, b in re.findall(r"\"([^\"\n]{4,80})\"|'([^'\n]{4,80})'", ligne) if re.search(r"[^\W_]{2}", v := a or b)}      # « ) + " » entre deux textes n'est pas un texte
    return textes | set(re.findall(r"(?<![\w.#])\d{2,}(?![\w.])", re.sub(r"\"[^\"]*\"|'[^']*'", lambda m: m.group(0) if re.fullmatch(r".\d+.", m.group(0)) else " ", ligne)))


def _mots(texte: str) -> set:
    return {m for m in re.findall(r"[^\W\d_]{4,}", texte.lower()) if m not in _VIDES}


def restes(modifies: dict, fichiers) -> list:
    """Ce qui a été remplacé ici, mais qui est encore écrit ailleurs : [(fichier, numéro, ligne, ancienne valeur)]. `modifies` : {fichier: (avant, après)}."""
    parties = {}                                                         # ancienne valeur -> mots autour
    for nom, (avant, apres) in modifies.items():
        if not avant or "langues/" in nom:
            continue
        a, b = avant.split("\n"), apres.split("\n")
        for genre, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
            if genre in ("equal", "insert"):
                continue
            nouveau = "\n".join(b[j1:j2])
            autour = _mots("\n".join(a[max(0, i1 - 3):i2 + 3]))
            for l in a[i1:i2]:
                for v in _valeurs(l):
                    if v not in nouveau:
                        parties.setdefault(v, set()).update(autour | _mots(nom.rsplit("/", 1)[-1].replace("_", " ")))
    if not parties:
        return []
    trouves = {v: [] for v in parties}
    for nom, texte in fichiers:
        present = [v for v in parties if v in texte]
        if not present:
            continue
        lignes, du_nom = texte.split("\n"), _mots(nom.rsplit("/", 1)[-1].replace("_", " "))
        for n, l in enumerate(lignes):
            for v in present:
                if v not in l or len(l) > 2000 or not re.search(rf"(?<![\w.#]){re.escape(v)}(?![\w])", l):
                    continue
                if v.isdigit() and not (_mots("\n".join(lignes[max(0, n - 2):n + 3])) | du_nom) & parties[v]:
                    continue                                             # le même nombre par hasard
                trouves[v].append((nom, n + 1, l.strip()[:200], v))
    return [x for v, l in trouves.items() if len(l) <= 8 for x in l][:10]   # écrit partout : un mot courant, pas un oubli


def traduction(reste: tuple) -> bool:
    """« "C'est noté.": "Noted." » : l'ancien texte est la clé d'une traduction. La garder ne montre rien à personne, l'enlever casse l'autre phrase qui s'en sert."""
    return re.match(rf"""\s*["']{re.escape(reste[3])}["']\s*:""", reste[2]) is not None and re.search(r"(?:langues?|locales?|lang|i18n)/|\b[a-z]{2}\.json$", reste[0]) is not None


def autre_usage(reste: tuple, demande: str, changes) -> bool:
    """« quand j'ajoute une note, dis X au lieu de « C'est noté. » » : les rappels disent aussi « C'est noté. ». L'auteur a dit quand : le reste, il décide."""
    nom, _, _, valeur = reste
    return nom not in changes and " " in valeur and valeur.rstrip()[-1:] in ".!?…" and valeur in demande \
        and re.search(r"\b(?:quand|lorsqu\w*|si (?:je|on)|pour les?|dans)\b", demande, re.I) is not None \
        and not re.search(r"\b(?:partout|tous|toutes|toujours|chaque|n'importe)\b", demande, re.I)


# ================================================================ une fonction disparue
def _tetes(nom: str, texte: str):
    """Les fonctions et classes du premier niveau. None si le fichier ne se lit pas."""
    if nom.endswith(".py"):
        try:
            return {x.name for x in ast.parse(texte).body if isinstance(x, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))}
        except (SyntaxError, ValueError):
            return None
    return set(re.findall(r"^(?:export\s+)?(?:async\s+)?function\s+(\w+)", texte, re.M)) if nom.endswith(".js") else None


def disparues(modifies: dict, fichiers) -> list:
    """[(fichier, fonction, qui s'en sert encore)] : une petite IA qui recopie un fichier en perd un morceau, ou le vide. Tout le reste l'appelle toujours."""
    parties = {nom: (_tetes(nom, avant) or set()) - apres_ for nom, (avant, apres) in modifies.items() if (apres_ := _tetes(nom, apres)) is not None}
    parties = {n: x for n, x in parties.items() if x}
    if not parties:
        return []
    fichiers, sortie = list(fichiers), []
    tetes = {n: _tetes(n, t) or set() for n, t in fichiers if n.endswith((".py", ".js"))}
    for nom, noms in parties.items():
        module = re.escape(nom.rsplit("/", 1)[-1].rsplit(".", 1)[0])
        for f in sorted(noms):
            ailleurs = [n for n, x in tetes.items() if f in x and n != nom]
            appel = rf"(?<![\w.]){f}\s*\("
            for n, t in fichiers:
                if n == nom:
                    vu = not ailleurs and re.search(appel, t)
                elif nom.endswith(".js"):
                    vu = not ailleurs and n.endswith((".js", ".html")) and re.search(appel, t)
                else:                                                    # nova.py fait tourner la liste de ses modules : « module.traiter(phrase) », et ses frères l'ont tous
                    vu = n.endswith(".py") and (re.search(rf"\b{module}\.{f}\b|\bfrom\s+[\w.]*\b{module}\s+import\b[^\n]*\b{f}\b", t)
                                                or len(ailleurs) > 1 and re.search(rf"[\"']{module}[\"']", t) and re.search(rf"\.{f}\s*\(|[\"']{f}[\"']", t))
                if vu:
                    sortie.append((nom, f, n))
                    break
    return sortie[:4]


def copie_de(nom: str, texte: str, fichiers) -> str:
    """Le fichier que ce « nouveau » recopie en le corrigeant : même première ligne, et toutes ses fonctions. "" si c'est vraiment un nouveau fichier."""
    tetes = _tetes(nom, texte) or set()
    premiere = texte.strip().split("\n")[0].strip()
    trouves = [n for n, t in fichiers if n != nom and n.rsplit("/", 1)[:-1] == nom.rsplit("/", 1)[:-1] and n.rsplit(".", 1)[-1] == nom.rsplit(".", 1)[-1]
               and len(premiere) > 12 and t.strip().split("\n")[0].strip() == premiere and len(x := _tetes(n, t) or set()) > 0 and x <= tetes] if tetes else []
    return trouves[0] if len(trouves) == 1 else ""


def jamais_appeles(modifies: dict, fichiers) -> list:
    """Les modules créés dont aucun autre fichier ne parle, dans un projet qui en a déjà plusieurs."""
    neufs = [n for n, (avant, _) in modifies.items() if not avant.strip() and n.endswith(".py") and not re.search(r"(?:^|/)(?:tests?|verif)[/_]|__init__|__main__", n)
             and "__name__" not in modifies[n][1]]
    fichiers = list(fichiers) if neufs else []
    if sum(n.endswith(".py") and n not in neufs for n, _ in fichiers) < 2:
        return []
    return [n for n in neufs if not any(re.search(rf"(?<!\w){re.escape(n.rsplit('/', 1)[-1][:-3])}(?!\w)", t) for m, t in fichiers if m != n)][:2]
