"""
H.A.P.P.Y. -- HAPPY-DEV : LA MÉTHODE
====================================
Ce qui aide des IA gratuites à finir un travail difficile, sans rien savoir du projet :

    etape           une grosse demande avance par petits groupes de points
    lire_epreuves   de petites vérifications écrites par une autre IA que celle qui code, d'après ta demande et non d'après le code
    lancer_python   … lancées sur une copie, sans réseau et sans accès à tes fichiers
    lancer_page     … ou dans une page sans Internet, pour un projet web
    note            pour comparer deux versions : la meilleure est gardée, une version qui casse est abandonnée
    lecons          ce qu'il retient d'un projet à l'autre bout du travail, pour ne pas refaire la même erreur
"""
import ast
import json
import os
import re
import tempfile

PAR_ETAPE, SANS_ETAPE = 6, 8         # points faits ensemble ; une demande de huit points ou moins se fait d'un seul coup
SANS_MIEUX = 3                      # essais testés sans rien gagner : une autre IA repart de la meilleure version
EPREUVES_MAX, DUREE_MAX_S = 24, 40
LECONS_MAX, LECON_MAX, LECONS_DITES = 40, 220, 8

EPREUVES_PY = """Tu écris les vérifications du travail d'un autre développeur, avant de voir son code. Écris un seul bloc de code Python, avec des \
fonctions sans paramètre nommées point_N_sujet, où N est le numéro du point vérifié. Chacune importe ce qu'il lui faut, vérifie UN comportement \
demandé avec assert et un message court en français, et ne dépend pas des autres. Une à trois par point, 20 au plus. Vérifie aussi les cas limites que la demande écrit.
Passe par les fonctions qui existent déjà dans le projet : celle qui répond à une phrase, qui enregistre, qui fabrique la page. Tu peux aussi lire un fichier du projet pour voir si une valeur y est. Vérifie ce que l'auteur constaterait (la réponse, la page, le fichier relu par le programme), jamais la façon dont c'est rangé dedans, et utilise les vrais modules : pas de faux objets.
Utilise seulement les noms de fichiers, de fonctions et de paramètres écrits dans la demande ou déjà dans le projet : si un nom n'est pas fixé, ne vérifie \
pas ce point. Ne vérifie que ce que la demande dit vraiment, jamais ce que tu supposes : ni un code de couleur, ni une clé, ni un nom que tu aurais choisi toi-même. Calcule chaque résultat attendu avec soin, à la main. Bibliothèque \
standard seulement, sans réseau, sans input, sans fenêtre. Des fichiers temporaires avec tempfile si besoin. Si rien ne peut se vérifier ainsi, réponds seulement RIEN."""

POUR_HAPPY = """

POUR CE PROJET : n'importe jamais « happy » (le programme entier) ni un module qui l'importe, ne lance aucun serveur. Appelle directement les petites fonctions des modules happy_*.py qui se \
suffisent à eux-mêmes. Tu peux aussi lire un fichier du projet (web/, langues) pour vérifier qu'une valeur y figure bien. Si le point ne peut se voir qu'à l'écran, ne le vérifie pas."""

EPREUVES_JS = """Tu écris les vérifications d'une page web faite par un autre développeur, avant de voir son code. Écris un seul bloc de code JavaScript qui \
contient seulement un objet : ({ point_1_sujet: async () => { … }, point_2_sujet: async () => { … } }). N est le numéro du point vérifié. Chaque fonction part \
d'une page toute neuve, agit comme un visiteur (click(), évènements clavier sur document avec bubbles: true), attend un peu si besoin, et lève new Error("message court en français") \
si le comportement demandé n'est pas là. Une ou deux par point, 16 au plus. Trouve les éléments par les id, les classes et les textes écrits dans la demande ou \
déjà dans le projet : si rien n'est fixé, ne vérifie pas ce point. Ne vérifie que ce que la demande dit vraiment. Ne recharge jamais la page. value, max, min et dataset sont des textes : compare avec Number(…). Si rien ne peut se vérifier ainsi, réponds seulement RIEN."""

JUGE = """Une vérification automatique échoue. Dis qui a tort en lisant la demande de l'auteur : le CODE, ou la VERIFICATION (elle demande autre chose que \
l'auteur, se trompe dans un calcul, utilise un nom qui n'est écrit nulle part). Pour chaque vérification, une ligne avec son vrai nom : « point_1_exemple: CODE | raison » ou « point_1_exemple: VERIFICATION | raison ». \
Dans le doute : CODE. Rien d'autre."""

DEJA_AVANT = ("\nAVANT LE TRAVAIL : elle échouait déjà exactement comme ça, et {0} autres vérifications de la même demande réussissent. Cherche dans la demande les mots où l'auteur "
              "se plaint de CE cas précis. S'il n'en parle pas : VERIFICATION.")

LECON = """Un développeur vient de finir un travail et il a eu des difficultés. Écris ce qui l'aidera la prochaine fois sur CE projet : zéro, une ou deux leçons, \
une phrase courte chacune, qui commence par « - ». Une leçon dit où se trouve une chose, ce qui va ensemble, ou le piège à éviter, avec les vrais noms de fichiers ou de fonctions. \
Pas de conseil général (« bien tester », « relire le code »), pas de résumé du travail. Si rien n'est propre à ce projet, réponds seulement RIEN."""


# ================================================================ petites étapes
def etape(points: list) -> list:
    """Les numéros des points à faire maintenant. Tous, si la demande est courte."""
    ouverts = [n for n, p in enumerate(points, 1) if p["etat"] == "a_faire"]
    return ouverts if len(points) <= SANS_ETAPE or len(ouverts) <= PAR_ETAPE + 1 else ouverts[:PAR_ETAPE]


# ================================================================ les épreuves
def _bloc(reponse: str) -> str:
    blocs = re.findall(r"```[a-zA-Z]*\s*\n(.*?)```", reponse or "", re.S)
    return max(blocs, key=len).strip() if blocs else (reponse or "").strip()


def _point(nom: str) -> int:
    m = re.match(r"point_(\d+)", nom)
    return int(m.group(1)) if m else 0


def _nom_de_point(n, code: str, combien: int, pris) -> str:
    """« test_04_61_minutes », avec « Point 2 » dans son explication -> « point_2_61_minutes ». De très bonnes vérifications partaient à la poubelle pour leur nom."""
    dit = re.search(r"points?_?(\d+)", n.name, re.I) or re.search(r"\bpoints?\s*(?:n°\s*)?(\d+)", ast.get_source_segment(code, n) or "", re.I) or re.match(r"[a-z]+_?0*(\d+)", n.name, re.I)
    k = int(dit.group(1)) if dit else 1
    nom = f"point_{k if 1 <= k <= combien else combien}_" + (re.sub(r"^[a-zA-Z]+_?\d*_*(?:points?_?\d+_*)?", "", n.name) or "essai")
    return next(x for x in [nom] + [f"{nom}_{i}" for i in range(2, 99)] if x not in pris)


def lire_epreuves(reponse: str, genre: str, combien: int) -> dict:
    """{genre, code, noms}, ou {} si rien n'est utilisable."""
    code = _bloc(reponse)
    if genre == "python":
        try:
            arbre = ast.parse(code)
        except (SyntaxError, ValueError):
            return {}
        fonctions = [n for n in arbre.body if isinstance(n, ast.FunctionDef) and not n.args.args]
        toutes = {n.name for n in fonctions}
        # « lance_tout » qui appelle les autres une par une : une seule qui rate, et elle rate aussi, pour le mauvais point
        fonctions = [n for n in fonctions if not (len(corps := [x for x in n.body if not (isinstance(x, ast.Expr) and isinstance(x.value, ast.Constant))]) > 1 and all(
            isinstance(x, ast.Expr) and isinstance(x.value, ast.Call) and isinstance(x.value.func, ast.Name) and x.value.func.id in toutes for x in corps))]
        noms = [n.name for n in fonctions]
        for n in [n for n in fonctions if re.match(r"(?:test|verif)", n.name, re.I)]:
            noms.append(_nom_de_point(n, code, combien, noms))
            code += f"\n\ndef {noms[-1]}():\n    {n.name}()\n"
        for k in (n for n in arbre.body if isinstance(n, ast.ClassDef)):   # écrites en « unittest », malgré la consigne : elles sont bonnes, autant s'en servir
            fait = {n.name for n in k.body if isinstance(n, ast.FunctionDef)}
            for n in k.body:
                seul = isinstance(n, ast.FunctionDef) and len(n.args.args) == 1
                m = re.search(r"point_\d+\w*", n.name) if seul else None
                nom = m.group(0) if m else _nom_de_point(n, code, combien, noms) if seul and n.name.startswith("test") else ""
                if nom and nom not in noms:
                    cas = f"{k.name}({n.name!r})" if any("TestCase" in ast.unparse(b) for b in k.bases) else f"{k.name}()"
                    avant, apres = (f"    essai.{x}()\n" if x in fait else "" for x in ("setUp", "tearDown"))
                    code += f"\n\ndef {nom}():\n    essai = {cas}\n{avant}    essai.{n.name}()\n{apres}"
                    noms.append(nom)
    else:
        code = code.rstrip(";").strip()
        noms = re.findall(r"^\s*[\"']?(point_\d+\w*)[\"']?\s*:", code, re.M)
        if not code.startswith(("(", "{")):
            return {}
        code = code if code.startswith("(") else f"({code})"
    noms = [n for n in dict.fromkeys(noms) if 1 <= _point(n) <= combien][:EPREUVES_MAX]
    return {"genre": genre, "code": code[:40_000], "noms": noms} if noms else {}


def sans_invention(epreuves: dict, connu: str) -> dict:
    """Écarte les vérifications qui exigent une valeur que personne n'a donnée : un code de couleur choisi par celui qui vérifie."""
    if not epreuves:
        return epreuves
    connu = connu.lower()
    noms = [n for n in epreuves["noms"] if all(c.lower() in connu for c in re.findall(r"#[0-9a-fA-F]{6}\b|#[0-9a-fA-F]{3}\b", source(epreuves, n)))]
    return {**epreuves, "noms": noms} if noms else {}


def source(epreuves: dict, nom: str) -> str:
    """Le texte d'une épreuve, pour la montrer à l'IA qui corrige ou qui juge."""
    code = epreuves["code"]
    if epreuves["genre"] == "python":
        arbre = ast.parse(code)
        trouve = next((n for n in arbre.body if isinstance(n, ast.FunctionDef) and n.name == nom), None)
        texte = ast.get_source_segment(code, trouve) or "" if trouve else ""
        vrai = re.search(r"^    (?:essai\.)?(test\w*|verif\w*|point_\w+)\(\)$", texte, re.M)      # seulement un renvoi : le vrai texte est plus haut, dans la classe
        if vrai and vrai.group(1) != nom or (vrai and "    essai = " in texte):
            return next((s for k in arbre.body for n in (k.body if isinstance(k, ast.ClassDef) else [k]) if isinstance(n, ast.FunctionDef) and n.name == vrai.group(1) and n is not trouve
                         and (s := ast.get_source_segment(code, n))), texte)
        return texte
    debut = re.search(rf"[\"']?{re.escape(nom)}[\"']?\s*:", code)
    if not debut:
        return ""
    fin = re.search(r"\n\s*[\"']?point_\d+\w*[\"']?\s*:", code[debut.end():])
    return code[debut.start():debut.end() + (fin.start() if fin else 1500)][:1500]


# Lancé dans la copie. Ce programme-là vient d'une IA : pas de réseau, pas d'autre programme, aucun fichier hors de la copie et du dossier temporaire.
_LANCEUR = r'''
import importlib, json, os, sys, traceback
ici, noms, maison = os.path.realpath(os.getcwd()), json.loads(sys.argv[1]), os.path.realpath(sys.argv[2])
sys.path.insert(0, ici)
sys.dont_write_bytecode = True
import asyncio, contextlib, io, tempfile, threading, unittest
tempfile.tempdir = maison
_norm = lambda p: os.path.normcase(os.path.realpath(os.fsdecode(p)))
_ecrire = [_norm(ici), _norm(maison)]
_lire = _ecrire + [_norm(p) for p in {sys.prefix, sys.base_prefix, sys.exec_prefix, os.path.dirname(os.__file__), "/usr/lib", "/usr/share/zoneinfo", "/etc/localtime"} if p and len(_norm(p)) > 3]
_dedans = lambda p, zones: isinstance(p, int) or any(_norm(p) == z or _norm(p).startswith(z + os.sep) for z in zones)
_INTERDITS = ("socket.connect", "socket.bind", "socket.getaddrinfo", "socket.sendto", "subprocess.", "os.system", "os.exec", "os.spawn", "os.posix_spawn", "os.startfile", "os.fork", "os.kill",
              "ctypes.", "winreg.", "webbrowser.", "urllib.", "ftplib.", "smtplib.", "http.client", "pty.", "syslog.", "_winapi.CreateProcess")
_FICHIERS = ("os.remove", "os.rename", "os.rmdir", "os.mkdir", "os.chmod", "os.chown", "os.link", "os.symlink", "os.truncate", "os.utime", "shutil.")
_occupe, _refus = False, []
def _garde(quoi, args):
    global _occupe
    if _occupe:
        return
    if quoi.startswith(_INTERDITS):
        _refus.append((threading.get_ident(), quoi))
        raise PermissionError("interdit pendant une vérification : " + quoi)
    if quoi != "open" and quoi not in ("os.listdir", "os.scandir") and not quoi.startswith(_FICHIERS):
        return
    _occupe = True
    try:
        if quoi == "open":
            mode, options = args[1] or "", args[2] or 0
            ecrit = any(x in mode for x in "wax+") if isinstance(mode, str) and mode else bool(options & (os.O_WRONLY | os.O_RDWR | os.O_CREAT))
            bon = args[0] is None or _dedans(args[0], _ecrire if ecrit else _lire)
        else:
            chemins = [a for a in args if isinstance(a, (str, bytes, os.PathLike))]
            bon = all(_dedans(a, _lire if quoi in ("os.listdir", "os.scandir") else _ecrire) for a in chemins)
    finally:
        _occupe = False
    if not bon:
        _refus.append((threading.get_ident(), quoi))
        raise PermissionError("fichier hors du projet")
import encodings.idna, locale, zoneinfo
try:                                                                     # sous Windows, « import ctypes » appelle lui-même Windows : une fois l'enceinte fermée, il échouerait
    import ctypes, ctypes.util, ctypes.wintypes
except Exception:
    pass
_dire = os.fdopen(os.dup(1), "w", encoding="utf-8")
def note(nom, ok, erreur=""):
    _dire.write("\n@@" + json.dumps({"nom": nom, "ok": ok, "erreur": erreur[:500]}) + "\n"); _dire.flush()
def raison(e):
    lieu = next((f"{os.path.basename(c.filename)}, ligne {c.lineno} : {c.line}" for c in reversed(traceback.extract_tb(e.__traceback__)) if _norm(c.filename).startswith(_norm(ici)) and "lanceur_happy_dev" not in c.filename), "")
    return f"{type(e).__name__} : {e}" + (f" ({lieu})" if lieu else "")
class _DeuxCotes(__import__("ast").NodeTransformer):
    """« assert a == b, 'incorrect' » : dit aussi ce que valaient a et b, sinon l'IA qui corrige ne sait pas ce que son code a rendu."""
    def visit_Assert(self, n):
        import ast
        t = n.test
        if not (isinstance(t, ast.Compare) and len(t.ops) == 1 and isinstance(t.ops[0], ast.Eq)):
            return n
        nom = lambda x: ast.Name(x, ast.Load())
        rien = ast.arguments(posonlyargs=[], args=[], kwonlyargs=[], kw_defaults=[], defaults=[])
        neuf = ast.Assert(ast.Call(nom("_egal_"), [t.left, t.comparators[0]], []), ast.Call(nom("_dit_"), [ast.Lambda(rien, n.msg or ast.Constant(""))], []))
        return ast.fix_missing_locations(ast.copy_location(neuf, n))
_cotes = [None, None]
def _egal(a, b):
    _cotes[:] = [a, b]
    return a == b
def _dit(message):
    a, b = _cotes
    m = message()
    return f"{repr(a)[:220]} != {repr(b)[:220]}" + (f" : {m}" if m else "")
def _charger():
    import ast, types
    chemin = os.path.join(ici, "verif_happy_dev.py")
    with open(chemin, encoding="utf-8") as f:
        code = compile(_DeuxCotes().visit(ast.parse(f.read())), chemin, "exec")
    m = types.ModuleType("verif_happy_dev"); m.__file__ = chemin; m._egal_, m._dit_ = _egal, _dit
    sys.modules["verif_happy_dev"] = m
    exec(code, m.__dict__)
    return m
sys.addaudithook(_garde)
with contextlib.redirect_stdout(io.StringIO()):
    try:
        module = _charger()
    except BaseException as e:
        for n in noms:
            note(n, False, raison(e))
        _dire.flush(); os._exit(0)
    for n in noms:
        try:
            r = getattr(module, n)()
            note(n, True)
        except BaseException as e:
            note(n, False, raison(e))
_dire.flush()
os._exit(0)
'''


def _verdicts(epreuves: dict, recus: dict) -> list:
    """[{nom, point, ok, erreur}]. ok None : la vérification n'a pas pu tourner, ce n'est la faute de personne."""
    sortie = []
    for nom in epreuves["noms"]:
        r = recus.get(nom)
        ok, erreur = (r["ok"], r["erreur"]) if r else (False, "trop long, ou le programme s'est arrêté")
        manque = re.search(r"ModuleNotFoundError : No module named '([^']+)'", erreur)
        if "interdit pendant une vérification" in erreur or "fichier hors du projet" in erreur or (manque and manque.group(1).split(".")[0] not in epreuves.get("modules", ())):
            ok = None
        sortie.append({"nom": nom, "point": _point(nom), "ok": ok, "erreur": erreur})
    return sortie


def lancer_python(python: str, copie: str, epreuves: dict) -> list:
    import happy_essais as E
    with open(os.path.join(copie, "verif_happy_dev.py"), "w", encoding="utf-8") as f:
        f.write(epreuves["code"])
    lanceur = os.path.join(copie, "lanceur_happy_dev.py")
    with open(lanceur, "w", encoding="utf-8") as f:
        f.write(_LANCEUR)
    recus, epreuves = {}, {**epreuves, "modules": {n.split(".")[0] for n in os.listdir(copie)}}

    def ligne(l):
        if l.startswith("@@"):
            try:
                r = json.loads(l[2:])
                recus.setdefault(r["nom"], r)
            except (ValueError, KeyError):
                pass
    with tempfile.TemporaryDirectory(prefix="happy_verif_", ignore_cleanup_errors=True) as maison:
        try:
            E._executer([python, "-I", "-X", "utf8", lanceur, json.dumps(epreuves["noms"]), maison], DUREE_MAX_S, copie, ligne)
        except E.Impossible:                                             # trop long : ce qui a répondu compte
            pass
    return _verdicts(epreuves, recus)


def lancer_page(fichiers, page: str, epreuves: dict) -> list:
    """Chaque épreuve dans une page neuve, sans Internet."""
    import happy_dev_voir
    return _verdicts(epreuves, happy_dev_voir.epreuves_page(fichiers, page, epreuves["code"], epreuves["noms"]))


def ecart(erreur: str) -> str:
    """« 1 234.50 € » contre « 1 234,50 € » : une petite IA relit les deux dix fois sans voir le point. Le programme lui montre le caractère."""
    m = re.match(r"AssertionError ?: ?('(?:[^'\\]|\\.)*'|\"(?:[^\"\\]|\\.)*\") != ('(?:[^'\\]|\\.)*'|\"(?:[^\"\\]|\\.)*\")", erreur or "")
    try:
        a, b = (ast.literal_eval(x) for x in m.groups())
    except (AttributeError, ValueError, SyntaxError):
        return ""
    na, nb = (re.sub(r"\D", "", x) for x in (a, b))
    pair = (" Python arrondit une moitié vers le chiffre PAIR : round(1234.5) et f\"{1234.5:.0f}\" donnent 1234. Si c'est la cause, arrondis avec "
            "Decimal(str(x)).quantize(Decimal(\"1\"), ROUND_HALF_UP)." if na and nb and len(na) < 16 and len(nb) < 16 and abs(int(na) - int(nb)) == 1 and re.sub(r"\d", "", a) == re.sub(r"\d", "", b) else "")
    k = next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))
    if a == b or (k == 0 and a[-1:] != b[-1:]):                          # rien en commun : rien à montrer
        return ""

    def dit(t):
        c = t[k:k + 1]
        return "plus rien" if not c else "un retour à la ligne" if c == "\n" else f"une espace spéciale (U+{ord(c):04X})" if c.isspace() and c != " " else "une espace" if c == " " else f"« {c} »"
    return f"La première différence est au caractère {k + 1}" + (f", juste après « {a[max(0, k - 12):k]} »" if k else "") + f" : {dit(a)} à gauche, {dit(b)} à droite.{pair}\n"


def bilan(resultats: list, epreuves: dict, numeros=None) -> str:
    """Ce que lit l'IA qui code : ce qui échoue, avec le texte de la vérification."""
    vus = [r for r in resultats if r["ok"] is not None and (numeros is None or r["point"] in numeros)]
    rates = [r for r in vus if not r["ok"]]
    if not vus:
        return ""
    lignes = [f"VÉRIFICATIONS écrites par une autre IA d'après la demande : {len(vus) - len(rates)} sur {len(vus)} réussies."]
    for r in rates[:5]:
        lignes.append(f"ÉCHEC {r['nom']} (point {r['point']}) : {r['erreur']}\n{ecart(r['erreur'])}{source(epreuves, r['nom'])[:1200]}")
    return "\n".join(lignes)


def nom_invente(erreur: str, connu: str) -> str:
    """La vérification appelle un nom que ni la demande ni le projet d'avant ne connaissent : elle se trompe, sans qu'une IA ait à juger."""
    m = re.match(r"AttributeError : .*has no attribute '(\w+)'|ImportError : cannot import name '(\w+)'|NameError : name '(\w+)' is not defined|TypeError : .*unexpected keyword argument '(\w+)'"
                 r"|AssertionError : (?:None is None : |.{0,60}!= .{0,60} : )?\W{0,3}(?:la fonction |la méthode )?\W?(\w+_\w+)(?:\(\))?\W? (?:n'existe pas|est introuvable|est absente?|manque)\b", erreur or "", re.I)
    nom = next((x for x in m.groups() if x), "") if m else ""
    return nom if nom and not re.search(rf"\b{re.escape(nom)}\b", connu) else ""


def phrases(demande: str) -> list:
    """Ce que l'auteur cite entre guillemets : ses propres mots, à dire ou à obtenir."""
    return [x.strip() for x in re.findall(r"[«“]\s*([^»”\n]{3,160}?)\s*[»”]", demande or "")]


def sure(code: str, erreur: str, demande: str) -> bool:
    """La vérification dit la phrase exacte de l'auteur, et le projet plante. Une petite IA appelée pour juger la déclarait fausse, et un programme
    cassé passait pour fini. Une réponse différente ne suffit pas : c'est peut-être la vérification qui attend autre chose."""
    if not any(x in (code or "") for x in phrases(demande)):
        return False
    return bool(re.match(r"(?!Assertion|Import|ModuleNotFound|Attribute|Name|Type)\w+(?:Error|Exception) ?:", erreur or "") and "(verif_happy_dev.py" not in (erreur or ""))


def lire_jugement(reponse: str, noms) -> dict:
    """{nom: raison} des vérifications qui se trompent."""
    faux, noms = {}, list(noms)
    if len(noms) == 1:                                                   # « nom: … » recopié tel quel, ou le verdict seul : il n'y en a qu'une
        reponse = re.sub(r"^\W*(?:nom\W*:\W*)?(?=(?:CODE|V[EÉ]RIFICATION)\b)", noms[0] + ": ", reponse or "", flags=re.M)
    for l in (reponse or "").split("\n"):
        m = re.match(r"\W*(point_\d+\w*)\W*:\W*V[EÉ]RIFICATION\b\W*(.*)", l.strip(), re.I)
        if m and m.group(1) in noms:
            faux[m.group(1)] = m.group(2).strip()[:200]
    return faux


# ================================================================ comparer deux versions
def note(tests: str, points: list, resultats: list) -> tuple:
    """Plus grand = meilleur. D'abord ce qui casse, puis ce qui se vérifie en vrai, puis la relecture."""
    vus = [r for r in resultats if r["ok"] is not None]
    return (tests != "echec", sum(bool(r["ok"]) for r in vus) if vus else 0, sum(p["etat"] in ("fait", "a_verifier") for p in points))


# ================================================================ ce qu'il retient
_VIDES = set("avec dans pour cette comme mais plus sont fichier fichiers code faut quand aussi toujours projet leur elle sans doit être".split())


def _mots(t: str) -> set:
    return {m for m in re.findall(r"\w{4,}", t.lower()) if m not in _VIDES}


def lire_lecons(reponse: str) -> list:
    lignes = [re.sub(r"\s+", " ", l.strip()[1:]).strip() for l in (reponse or "").split("\n") if l.strip()[:1] in "-•*" and l.strip()]
    return [l[:LECON_MAX] for l in lignes if len(l) > 15 and "RIEN" not in l][:2]


def ajouter_lecons(lecons: list, neuves: list, date: float) -> list:
    """Une leçon déjà connue n'est pas répétée : la plus récente la remplace."""
    for t in neuves:
        m = _mots(t)
        lecons = [x for x in lecons if len(m & _mots(x["texte"])) < 0.7 * max(1, min(len(m), len(_mots(x["texte"]))))] + [{"texte": t, "date": date}]
    return lecons[-LECONS_MAX:]


def choisir_lecons(lecons: list, demande: str) -> list:
    """Celles qui parlent de la demande d'abord, puis les plus récentes."""
    m = _mots(demande)
    return [x["texte"] for _, x in sorted(enumerate(lecons), key=lambda e: (-len(m & _mots(e[1]["texte"])), -e[0]))[:LECONS_DITES]]


# ================================================================ mesurer
def reussite(histoire: list, combien: int = 10) -> dict:
    """Sur les derniers chantiers : combien sont finis, et combien du premier coup."""
    vus = [h for h in histoire if isinstance(h, dict) and "fini" in h][-combien:]
    return {"total": len(vus), "finis": sum(bool(h["fini"]) for h in vus), "premier": sum(bool(h["fini"]) and not h.get("reprises") for h in vus)}
