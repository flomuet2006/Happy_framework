"""
H.A.P.P.Y. -- HAPPY-DEV : L'ARCHITECTE ET SES ÉQUIPES
=====================================================
Pour une grosse demande qui touche plusieurs fichiers, et seulement là :

    1. l'architecte (l'IA la plus forte du moment) découpe le travail : un morceau = des points de la liste + ses fichiers à lui
    2. le programme vérifie ce plan, sans IA : aucun point oublié, des fichiers qui existent, un ordre possible
    3. le contrôleur (la deuxième) cherche les trous ; l'architecte corrige une fois
    4. les ingénieurs font un morceau chacun, l'un après l'autre, et chaque morceau est essayé avec tout ce qui est déjà fait
    5. le tableau commun n'est pas une discussion entre IA : c'est le programme qui lit le vrai code et note ce qui existe

Un plan qui ne tient pas debout est abandonné : la demande se fait alors comme avant, sans équipe.
"""
import ast
import re
import sys

MIN_POINTS, MIN_POINTS_GRAND = 9, 5          # en dessous, découper coûte plus que ça ne rapporte
MORCEAUX_MAX, RATES_MAX = 6, 4

ARCHITECTE = """Tu es l'architecte. Tu n'écris pas le code : tu découpes le travail pour des développeurs qui ne se parlent pas. Chacun ne verra bien que son morceau.
Découpe par responsabilité et par fichier, jamais selon le nombre de points : ce qui change ensemble reste ensemble. Le moins de morceaux possible, deux à cinq. Un fichier va dans un seul morceau, sauf si c'est impossible. \
Chaque point va dans UN SEUL morceau : celui dont les fichiers doivent changer pour ce point. Les morceaux dont les autres ont besoin passent d'abord.
Si tout le travail tient dans un seul fichier, ou si les morceaux seraient trop liés, réponds seulement : UN SEUL MORCEAU
Sinon, réponds avec cette forme et rien d'autre :
MORCEAU 1: ce qu'il doit obtenir, en une phrase
FICHIERS: les fichiers du projet à changer, séparés par des virgules (ajoute « (nouveau) » derrière un fichier à créer)
POINTS: les numéros de la liste, séparés par des virgules
APRES: les numéros des morceaux à finir avant, ou -
CONTRAT: fichier.py | nom(parametre, option=1) | ce que ça rend, et les cas particuliers
MORCEAU 2: …
Une ligne CONTRAT par fonction, classe ou élément qu'un AUTRE morceau utilise, ou que la demande nomme. Reprends exactement les noms de la demande et du projet, sans en inventer quand un nom existe déjà. \
Une méthode s'écrit Classe.nom(parametre)."""

CONTROLEUR = """Tu contrôles le plan d'un architecte avant que les développeurs commencent. Cherche seulement ce qui ferait rater le travail : un point de la demande rangé dans un morceau qui n'a pas le bon fichier, \
un fichier à changer qui n'est dans aucun morceau, un contrat faux ou contraire à la demande (mauvais fichier, mauvais nom, mauvais paramètre, mauvaise valeur rendue), un ordre impossible. Ne donne ni avis de style ni autre façon de découper.
Si le plan tient debout, réponds seulement : BON
Sinon, une ligne par vrai problème, trois au plus : PROBLEME: le morceau | ce qui est faux, avec la ligne de la demande ou du code qui le prouve | la plus petite correction"""

REVOIR = """Tu es l'architecte. Un développeur n'arrive pas à tenir un contrat de ton plan. Regarde la demande et le vrai code, puis réponds par UNE seule ligne :
GARDER | pourquoi le développeur se trompe, et quoi faire exactement
RETIRER | si ce contrat est inutile, ou contraire à la demande
CONTRAT: fichier.py | nom(parametre) | ce que ça rend        (le contrat corrigé)"""


# ================================================================ lire le plan
def _liste(texte: str) -> list:
    return [int(x) for x in re.findall(r"\d+", re.sub(r"(\d+)\s*(?:-|à)\s*(\d+)", lambda m: ",".join(map(str, range(int(m.group(1)), min(int(m.group(2)), int(m.group(1)) + 40) + 1))), texte))]


def lire_contrat(ligne: str) -> dict:
    """« stockage.py | charger(chemin) | rend un Taches » -> {fichier, nom, appel, rend}, ou {}."""
    p = [x.strip().strip("`* ") for x in ligne.split("|")]
    m = re.match(r"(?:(?:async\s+)?(?:def|class|function)\s+)?([\w$]+(?:\.[\w$]+)?)\s*(\(.*\))?", p[1]) if len(p) > 1 else None
    return {"fichier": p[0].replace("\\", "/"), "nom": m.group(1), "appel": m.group(1) + (m.group(2) or ""), "rend": " ".join(p[2:])[:240]} if m and re.fullmatch(r"[\w./-]+\.\w+", p[0].replace("\\", "/")) else {}


def lire_plan(reponse: str) -> list:
    """[{titre, fichiers, neufs, points, apres, contrats}], [] si l'architecte ne veut pas découper, ou si rien ne se lit."""
    morceaux = []
    for l in (reponse or "").replace("**", "").split("\n"):
        m = re.match(r"\W*(MORCEAU|FICHIERS?|POINTS?|APR[EÈ]S|CONTRATS?)\s*(\d*)\s*:\s*(.*)", l.strip(), re.I)
        if not m:
            continue
        quoi, reste = m.group(1).upper(), m.group(3).strip()
        if quoi == "MORCEAU":
            morceaux.append({"titre": reste[:200], "fichiers": [], "neufs": [], "points": [], "apres": [], "contrats": []})
        elif morceaux:
            t = morceaux[-1]
            if quoi.startswith("FICHIER"):
                for x in reste.split(","):
                    f = re.search(r"[\w./\\-]+\.\w+", x)
                    if f:
                        t["fichiers"].append(f.group(0).replace("\\", "/"))
                        if "nouveau" in x.lower():
                            t["neufs"].append(t["fichiers"][-1])
            elif quoi.startswith("POINT"):
                t["points"] += _liste(reste)
            elif quoi.startswith("CONTRAT"):
                k = lire_contrat(reste)
                if k:
                    t["contrats"].append(k)
            else:
                t["apres"] += _liste(reste)
    for t in morceaux:
        for k in ("fichiers", "neufs", "points", "apres"):
            t[k] = list(dict.fromkeys(t[k]))
    return morceaux


# ================================================================ le vérifier, sans IA
def verifier(plan: list, combien: int, noms, interdit=lambda f: False) -> tuple:
    """(plan remis d'aplomb et dans l'ordre, [problèmes]). Ce qui se corrige sans réfléchir l'est ici ; le reste retourne à l'architecte."""
    noms, soucis = set(noms), []
    par_fin = {}
    for n in noms:
        par_fin.setdefault(n.rsplit("/", 1)[-1], []).append(n)
    for k, t in enumerate(plan, 1):
        for i, f in enumerate(t["fichiers"]):                            # « app.js » au lieu de « web/app.js »
            if f not in noms and f not in t["neufs"] and len(par_fin.get(f.rsplit("/", 1)[-1], [])) == 1:
                t["fichiers"][i] = par_fin[f.rsplit("/", 1)[-1]][0]
        for c in t["contrats"]:
            if c["fichier"] not in noms and len(par_fin.get(c["fichier"].rsplit("/", 1)[-1], [])) == 1:
                c["fichier"] = par_fin[c["fichier"].rsplit("/", 1)[-1]][0]
        t["neufs"] = [f for f in t["neufs"] if f not in noms]
        soucis += [f"morceau {k} : le fichier {f} n'existe pas (écris « (nouveau) » s'il faut le créer)" for f in t["fichiers"] if f not in noms and f not in t["neufs"]]
        soucis += [f"morceau {k} : le fichier {f} est protégé, personne ne peut le changer" for f in t["fichiers"] if interdit(f)]
        soucis += [f"morceau {k} : il n'a aucun fichier"] if not t["fichiers"] else []
        soucis += [f"morceau {k} : le point {n} n'existe pas" for n in t["points"] if not 1 <= n <= combien]
    groupes = [dict(t, vieux={k}) for k, t in enumerate(plan, 1)]        # un fichier dans deux morceaux ne gêne pas : ils passent l'un après l'autre, jamais ensemble
    vus = {}
    for t in groupes:
        for n in t["points"]:
            vus.setdefault(n, []).append(t)
    for n, ou in vus.items():
        for t in ou[:-1]:                                                # un point dans deux morceaux : il ne peut être vérifié qu'au dernier des deux
            t["points"].remove(n)
    oublies = [n for n in range(1, combien + 1) if n not in vus]
    if oublies:
        soucis.append("aucun morceau ne s'occupe des points " + ", ".join(map(str, oublies)))
    for t in groupes:
        for c in list(t["contrats"]):                                    # un contrat est tenu par le morceau qui a son fichier
            if c["fichier"] not in t["fichiers"]:
                t["contrats"].remove(c)
                ailleurs = next((u for u in groupes if c["fichier"] in u["fichiers"]), None)
                if ailleurs is not None and c["nom"] not in [x["nom"] for x in ailleurs["contrats"]]:
                    ailleurs["contrats"].append(c)
    # l'ordre
    reste, ordre = list(groupes), []
    while reste:
        faits = set().union(*(t["vieux"] for t in ordre)) if ordre else set()
        pret = next((t for t in reste if all(a in faits or a in t["vieux"] or not 1 <= a <= len(plan) for a in t["apres"])), None)
        if pret is None:
            soucis.append("les morceaux s'attendent les uns les autres : aucun ne peut commencer")
            ordre += reste
            break
        reste.remove(pret)
        ordre.append(pret)
    for t in [t for t in ordre if not t["points"]]:                      # rien à vérifier à part : son travail va avec le morceau qui suit
        if len(ordre) > 1:
            k = ordre.index(t)
            voisin = ordre[k + 1] if k + 1 < len(ordre) else ordre[k - 1]
            ordre.remove(t)
            for x in ("fichiers", "neufs", "contrats"):
                voisin[x] = voisin[x] + [y for y in t[x] if y not in voisin[x]]
    for t in ordre:
        t.pop("vieux", None)
    if len(ordre) > MORCEAUX_MAX:
        soucis.append(f"trop de morceaux : {MORCEAUX_MAX} au plus")
    return ordre, soucis


def lire_controle(reponse: str) -> list:
    return [m.group(1).strip()[:400] for l in (reponse or "").split("\n") if (m := re.match(r"\W*PROBL[EÈ]ME\s*\d*\s*:\s*(.{12,})", l, re.I))][:3]


def ecrire_plan(plan: list) -> str:
    """Le plan, tel que le relisent le contrôleur et l'architecte."""
    return "\n".join(f"MORCEAU {k}: {t['titre']}\nFICHIERS: " + ", ".join(f + (" (nouveau)" if f in t["neufs"] else "") for f in t["fichiers"]) + "\nPOINTS: " + ", ".join(map(str, t["points"]))
                     + "".join(f"\nCONTRAT: {c['fichier']} | {c['appel']} | {c['rend']}" for c in t["contrats"]) for k, t in enumerate(plan, 1))


# ================================================================ le tableau commun : ce qui existe vraiment
def definitions(rel: str, texte: str) -> dict:
    """{nom: (paramètres, combien sont obligatoires, accepte tout)} lus dans le code. Les méthodes s'écrivent « Classe.methode »."""
    sortie = {}
    if rel.lower().endswith(".py"):
        try:
            arbre = ast.parse(texte)
        except (SyntaxError, ValueError):
            return {}

        def f(n, methode=False):
            a = n.args
            noms = [x.arg for x in a.posonlyargs + a.args]
            if methode and noms and not any(isinstance(d, ast.Name) and d.id == "staticmethod" for d in n.decorator_list):
                noms = noms[1:]
            return noms + [x.arg for x in a.kwonlyargs], max(0, len(noms) - len(a.defaults)), bool(a.vararg or a.kwarg)
        for n in arbre.body:
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
                sortie[n.name] = f(n)
            elif isinstance(n, ast.ClassDef):
                sortie[n.name] = ([], 0, True)
                for m in n.body:
                    if isinstance(m, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        sortie[f"{n.name}.{m.name}"] = f(m, True)
                        if m.name == "__init__":
                            sortie[n.name] = f(m, True)
            elif isinstance(n, (ast.Import, ast.ImportFrom)):
                sortie.update({(x.asname or x.name).split(".")[0]: ([], 0, True) for x in n.names})
            else:
                for x in ast.walk(n):
                    if isinstance(x, ast.Name) and isinstance(x.ctx, ast.Store):
                        sortie[x.id] = ([], 0, True)
                    elif isinstance(x, (ast.FunctionDef, ast.ClassDef)):
                        sortie[x.name] = ([], 0, True)
                    elif isinstance(x, (ast.Import, ast.ImportFrom)):
                        sortie.update({(y.asname or y.name).split(".")[0]: ([], 0, True) for y in x.names})
    else:
        for m in re.finditer(r"\bfunction\s+([\w$]+)\s*\(([^)]*)\)|\b(?:const|let|var|class)\s+([\w$]+)|\bid=[\"']([\w-]+)[\"']", texte):
            sortie[m.group(1) or m.group(3) or m.group(4)] = ([x.strip().split("=")[0].strip() for x in (m.group(2) or "").split(",") if x.strip()], 0, True)
    return sortie


def contrat_rate(contrat: dict, texte: str) -> str:
    """Ce qui manque pour que ce contrat soit tenu, lu dans le vrai code, ou ""."""
    if texte is None:
        return f"le fichier {contrat['fichier']} n'existe pas encore"
    rel, nom = contrat["fichier"], contrat["nom"]
    if not rel.lower().endswith(".py"):
        return "" if re.search(rf"(?<![\w$]){re.escape(nom.split('.')[-1])}(?![\w$])", texte) else f"« {nom} » n'est nulle part dans {rel}"
    defs = definitions(rel, texte)
    if nom not in defs:
        voisin = next((n for n in defs if n.split(".")[-1] == nom.split(".")[-1]), "")
        return f"{rel} ne définit pas « {nom} »" + (f" (il y a « {voisin} », ce n'est pas le même appel)" if voisin else "")
    noms, obliges, tout = defs[nom]
    dedans = re.search(r"\((.*)\)", contrat["appel"])
    if not dedans or tout:
        return ""
    try:
        appel = ast.parse(f"f({re.sub(r':[^,=)]+', '', dedans.group(1))})", mode="eval").body
    except (SyntaxError, ValueError):
        return ""
    places = [a for a in appel.args if not (isinstance(a, ast.Name) and a.id in ("self", "cls"))]
    if len(places) + len(appel.keywords) > len(noms) or any(k.arg and k.arg not in noms for k in appel.keywords):
        return f"« {nom} » de {rel} accepte ({', '.join(noms)}), il doit pouvoir s'appeler ainsi : {contrat['appel']}"
    return f"« {nom} » de {rel} demande {obliges} paramètres obligatoires ({', '.join(noms)}), il doit pouvoir s'appeler ainsi : {contrat['appel']}" if obliges > len(places) + len(appel.keywords) else ""


def imports_casses(fichiers: dict) -> list:
    """« from stockage import chargeur », alors que stockage.py ne le définit pas : les morceaux ne s'emboîtent pas."""
    sortie = []
    for rel, texte in fichiers.items():
        if not rel.lower().endswith(".py"):
            continue
        try:
            arbre = ast.parse(texte)
        except (SyntaxError, ValueError):
            continue
        for n in ast.walk(arbre):
            cible = n.module.replace(".", "/") + ".py" if isinstance(n, ast.ImportFrom) and n.module and not n.level else ""
            if cible in fichiers:
                defs = definitions(cible, fichiers[cible])
                paquet = cible[:-3] + "/"
                sortie += [f"{rel}, ligne {n.lineno} : {cible} ne définit pas « {x.name} »" for x in n.names
                           if defs and x.name != "*" and x.name not in defs and "__getattr__" not in defs and not any(f.startswith(paquet) for f in fichiers)]
    return sortie[:4]


def redresser(code: str, fichiers: dict, demande: str = "") -> str:
    """Une vérification qui écrit « from parking import prix, ticket » alors que ticket est dans borne.py : treize bonnes vérifications échouaient
    pour cette seule ligne. Le nom n'existe que dans un autre fichier du projet : on le prend là. Pareil pour « taches.charger(…) ».
    Un fichier nommé dans la demande n'est jamais remplacé par un autre."""
    try:
        arbre = ast.parse(code)
    except (SyntaxError, ValueError):
        return code
    defs = {rel: definitions(rel, t) for rel, t in fichiers.items() if rel.lower().endswith(".py")}
    lignes = code.split("\n")
    modules = {x.asname or x.name: x.name.replace(".", "/") + ".py" for n in ast.walk(arbre) if isinstance(n, ast.Import) for x in n.names if x.asname or "." not in x.name}
    for n in sorted((n for n in ast.walk(arbre) if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.lineno == n.end_lineno), key=lambda n: (-n.lineno, -n.col_offset)):
        ici = modules.get(n.value.id, "")
        if not defs.get(ici) or n.attr in defs[ici] or ici in demande or re.search(rf"^{re.escape(n.attr)}\b", fichiers[ici], re.M):
            continue
        ailleurs = [r for r in defs if n.attr in defs[r]]
        if len(ailleurs) == 1:
            octets = lignes[n.lineno - 1].encode()
            lignes[n.lineno - 1] = (octets[:n.col_offset] + f"__import__('importlib').import_module('{ailleurs[0][:-3].replace('/', '.')}').{n.attr}".encode() + octets[n.end_col_offset:]).decode()
    for n in sorted((n for n in ast.walk(arbre) if isinstance(n, ast.ImportFrom) and n.module and not n.level), key=lambda n: -n.lineno):
        ici = n.module.replace(".", "/") + ".py"
        if ici not in defs or not defs[ici] or ici in demande:
            continue
        par = {}
        for x in n.names:
            ailleurs = [r for r in defs if x.name in defs[r]] if x.name != "*" and x.name not in defs[ici] else []
            par.setdefault(ailleurs[0] if len(ailleurs) == 1 else ici, []).append(x.name + (f" as {x.asname}" if x.asname else ""))
        if set(par) != {ici}:
            marge = lignes[n.lineno - 1][:n.col_offset]
            lignes[n.lineno - 1:n.end_lineno] = [f"{marge}from {r[:-3].replace('/', '.')} import {', '.join(noms)}" for r, noms in par.items()]
    return "\n".join(lignes)


_CONNUS = {"timedelta": "datetime", "Path": "pathlib", "defaultdict": "collections", "Counter": "collections"}


def import_manquant(rel: str, nom: str, fichiers: dict) -> str:
    """La ligne qui manque en haut de `rel` pour que `nom` existe : « from taches import Taches », « import json ». "" si on ne peut pas en être sûr."""
    texte = fichiers.get(rel) or ""
    if nom == "datetime" and re.search(r"\bdatetime\.(?!datetime\b|date\b|time\b|timedelta\b|timezone\b)\w", texte):
        return "from datetime import datetime"
    if nom in _CONNUS:
        return f"from {_CONNUS[nom]} import {nom}"
    if nom in sys.stdlib_module_names and re.search(rf"\b{re.escape(nom)}\.\w", texte):
        return f"import {nom}"
    chez = []
    for f, t in fichiers.items():
        if f != rel and f.lower().endswith(".py") and not f.startswith("tests/"):
            try:
                if any(isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and n.name == nom for n in ast.parse(t).body):
                    chez.append(f)
            except (SyntaxError, ValueError):
                pass
    if len(chez) != 1:
        return ""
    module, moi = chez[0][:-3].replace("/", "."), rel[:-3].replace("/", ".")
    vus, a_voir = set(), [chez[0]]                                       # s'il a lui-même besoin de ce fichier, les deux s'attendraient au démarrage
    while a_voir:
        f = a_voir.pop()
        if f in vus or f not in fichiers:
            continue
        vus.add(f)
        noms = re.findall(r"^\s*(?:from\s+([\w.]+)\s+import|import\s+([\w.]+))", fichiers[f], re.M)
        a_voir += [(a or b).replace(".", "/") + ".py" for a, b in noms]
        if moi in [a or b for a, b in noms]:
            return ""
    return f"from {module} import {nom}"


def avec_import(texte: str, ligne: str) -> str:
    """Le fichier avec cette ligne, rangée après les imports du haut, ou après son explication."""
    try:
        corps = ast.parse(texte).body
    except (SyntaxError, ValueError):
        return texte
    fin = 0
    for n in corps:
        if isinstance(n, (ast.Import, ast.ImportFrom)) or (n is corps[0] and isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant) and isinstance(n.value.value, str)):
            fin = n.end_lineno
        else:
            break
    lignes = texte.split("\n")
    return "\n".join(lignes[:fin] + [ligne] + ([""] if not fin and lignes[0].strip() else []) + lignes[fin:])


def tableau(plan: list, ici: int, lire, points: list) -> str:
    """Ce que l'ingénieur doit savoir : son morceau, ses contrats, et ce que les autres ont vraiment écrit."""
    t = plan[ici]
    lignes = [f"TON MORCEAU ({ici + 1} sur {len(plan)}) : {t['titre']}", "Tes fichiers : " + ", ".join(f + (" (à créer)" if lire(f) is None else "") for f in t["fichiers"])]
    if t["contrats"]:
        lignes += ["Ce que les autres attendent de toi, exactement sous ces noms :"] + [f"- {c['fichier']} : {c['appel']}" + (f" -> {c['rend']}" if c["rend"] else "") for c in t["contrats"]]
    autres = []
    for k, u in enumerate(plan):
        if k == ici:
            continue
        fini = all(1 <= n <= len(points) and points[n - 1]["etat"] != "a_faire" for n in u["points"])
        if k < ici or fini:                                              # déjà fait : on montre le vrai code, pas le plan
            for f in u["fichiers"]:
                defs = definitions(f, lire(f) or "")
                noms = [f"{n}({', '.join(x if i < o else x + '=…' for i, x in enumerate(a))})" if a else n for n, (a, o, _) in defs.items() if not n.split(".")[-1].startswith("__")][:14]
                autres.append(f"- {f}, déjà fait. Il contient vraiment : " + (", ".join(noms) or "rien de réutilisable"))
        else:
            autres.append(f"- {', '.join(u['fichiers'])}, pas encore fait, n'y touche pas" + "".join(f" ; il aura {c['appel']}" + (f" -> {c['rend']}" if c["rend"] else "") for c in u["contrats"]))
    return "\n".join(lignes + (["Le reste du travail, fait par d'autres :"] + autres if autres else []))
