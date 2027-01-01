"""
HAPPY-DEV, onzième morceau : ton exemple exact, essayé par le programme.

« « minuteur 1 heure » il me répond « Dis-moi une durée. » » : tout est dit, ce qu'on écrit, ce qui sort, et que ce n'est pas bon. Une petite IA à qui on
demande d'écrire cette vérification répond « rien à vérifier », ou en écrit une fausse, que le code est ensuite tordu pour satisfaire. Ici aucune IA :
le programme cherche dans la copie du projet la fonction qui reçoit ta phrase, l'appelle avant tout changement, et regarde si ta plainte sort vraiment.
Si oui, le même appel, après, ne doit plus la donner. S'il ne trouve pas, il ne dit rien : une supposition ne vaut pas mieux que celle d'une IA.

Appelé par happy_dev.py, qui le lance dans la même copie fermée que les autres vérifications (ni réseau, ni fichier en dehors).
"""
import ast
import json
import re
import unicodedata

FONCTIONS_MAX, EXEMPLES_MAX = 12, 8
_TEXTES = set("phrase texte message commande question demande entree saisie text input msg command query prompt".split())
_VEUT = re.compile(r"devrai|\bdoi[st]|\bdoit|\bveux|\bfau(?:t|drait)|voudrai|plut[oô]t|attend", re.I)
_JE_DIS = re.compile(r"\b(?:je|on|tu)\s+(?:l\w+\s+|t\w+\s+)?(?:dis|dit|dise|tape|[ée]cri[st]|demande)\b\W*$", re.I)
_ECRAN = re.compile(r"\b(?:cli\w+|appui\w*|boutons?|touche|case|champs?|menu|onglet|titre|page|[ée]cran|th[èe]me|fichier)\b[^.\n]{0,25}$", re.I)      # « le bouton « Tout effacer » écrit « Sûr ? » » : ça ne se dit pas, ça se clique
_CASSE = re.compile(r"supprim|enl[eè]v|oubli|effac|\bvide|\bstop|arr[eê]t|quitt|[ée]tein", re.I)
_DIT = re.compile(r"r[ée]pond|\bdit\b|\bdi[st]e?\b|affiche|donne|[ée]crit|marque|\bmet\b|\bsort", re.I)


def _coupes(demande: str) -> list:
    """Où commence chaque nouvel exemple : « … tu réponds « Tu as fait 4. », et quand je dis « pile ou face » … » en contient deux."""
    cites = list(re.finditer(r"[«“]\s*([^»”\n]{2,160}?)\s*[»”]", demande))
    debuts, repond = [0], False
    for k, (a, b) in enumerate(zip(cites, cites[1:]), 1):
        entre, apres = demande[a.end():b.start()], demande[b.end():cites[k + 1].start()] if k + 1 < len(cites) else ""
        agit = _DIT.search(entre) or _VEUT.search(entre)
        ligne = entre.rsplit("\n", 1)[-1]
        neuf = repond and (_JE_DIS.search(entre) or re.search(r"\b(?:que|qu')\s*$", entre) or not agit and not re.search(r"\bou\W*$", entre) and len(apres) <= 90 and bool(_DIT.search(apres) or _VEUT.search(apres))
                           or "\n" in entre and not _DIT.search(ligne) and not _VEUT.search(ligne) and not re.match(r"\W*ou\b", ligne))
        if neuf:
            debuts.append(a.end())
        repond = not neuf
    return [demande[a:b] for a, b in zip(debuts, debuts[1:] + [len(demande)])]


def exemples(demande: str) -> list:
    """Tous les exemples de la demande, dans l'ordre. La même phrase redite plus tard corrige la première : « non, « lance un dé » doit répondre … »."""
    vus = {}
    for bout in _coupes(demande or ""):
        x = _lire_un(bout)
        avant = vus.get(x.get("dite", "").lower())
        if x and avant and avant["voulu"]:                               # la nouvelle plainte parle sans doute de la version qu'il vient d'écrire, pas du projet d'avant
            avant["voulu"] = x["voulu"] or avant["voulu"]
        elif x:
            vus[x["dite"].lower()] = x
    return list(vus.values())[:EXEMPLES_MAX]


def lire(demande: str) -> dict:
    """Le premier exemple de la demande, ou {}."""
    return next(iter(exemples(demande)), {})


def _lire_un(demande: str) -> dict:
    """{dite, plainte, voulu} : la phrase de l'exemple, ce qui sort et ne va pas, [ce qui devrait sortir]. {} s'il n'y a pas d'exemple complet."""
    cites = [(m.start(), m.end(), m.group(1).strip()) for m in re.finditer(r"[«“]\s*([^»”\n]{2,160}?)\s*[»”]", demande or "")]
    if not cites:
        return {}
    tete = demande[max(0, cites[0][0] - 40):cites[0][0]]
    if _ECRAN.search(tete.rstrip()):
        return {}
    if re.search(r"\b(?:dire|dise|dit|r[ée]pond\w*|affich\w+|[ée]crit|marque|sort)\s*(?:encore|toujours|juste|seulement)?\s*:?\s*$", tete, re.I) \
            and (re.findall(r"\b(je|on|tu|pouvoir|il|elle|[cç]a|doit|devrait)\b", tete, re.I) or ["il"])[-1].lower() not in ("je", "on", "tu", "pouvoir"):
        return {}                                                        # « ça dit « C'est noté. », je veux « … » » : la première citation est déjà une réponse
    x = {"dite": cites[0][2], "plainte": "", "voulu": []}
    veut = bool(_VEUT.search(demande[:cites[0][0]].rsplit("\n", 1)[-1][-120:]))      # « je veux que « mes notes » affiche « … » »
    for (_, fin, _), (debut, _, texte) in zip(cites, cites[1:]):
        entre = demande[fin:debut]
        if len(entre) > 90:
            break
        if re.search(r"au lieu|[aà] la place", entre, re.I):
            x["plainte"] = x["plainte"] or texte
        elif veut or _VEUT.search(entre) or x["voulu"] or re.search(r"\bgenre\b|par exemple|comme ça", entre, re.I) and re.match(r"\W", texte):                    # « … dit « Minuteur arrêté. », ou « Aucun minuteur. » » : les deux conviennent
            x["voulu"].append(texte)
        elif _DIT.search(entre):
            x["plainte"] = x["plainte"] or texte
    return x if x["plainte"] or x["voulu"] else {}


def _net(texte: str) -> str:
    return texte.rstrip(".! ")


def _variable(textes: list) -> bool:
    """« - pain (30/12) » dépend de ce qui est déjà enregistré, et du jour : le programme ne peut pas l'exiger."""
    return any(re.search(r"\d|^\W|…", t) for t in textes)


def fonctions(fichiers) -> list:
    """[(module, fonction)] : celles du premier niveau qui reçoivent une phrase, et rien d'autre d'obligatoire. `fichiers` : [(nom, texte)]."""
    sortie = []
    for nom, texte in fichiers:
        if not re.fullmatch(r"[A-Za-z_]\w*\.py", nom) or nom.startswith(("test", "verif_")):
            continue
        try:
            corps = ast.parse(texte).body
        except (SyntaxError, ValueError):
            continue
        for f in corps:
            if isinstance(f, ast.FunctionDef) and f.args.args and f.args.args[0].arg.lower() in _TEXTES \
                    and len(f.args.args) - len(f.args.defaults) == 1 and not any(d is None for d in f.args.kw_defaults):
                sortie.append((nom[:-3], f.name))
    return sorted(sortie, key=lambda x: x[0].count("_"))[:FONCTIONS_MAX]      # « nova » avant « nova_minuteur » : celle qui voit passer toutes les phrases


def phrases(fichiers, dite: str, casse: bool = False) -> list:
    """Les phrases que le projet comprend, telles que ses fichiers les citent : « rappelle-moi de sortir le pain à 18h30 ». De quoi remplir une liste avant de la demander.
    `casse` : celles qui enlèvent ou arrêtent quelque chose, à dire en dernier."""
    sortie = []
    for nom, texte in fichiers:
        if not re.fullmatch(r"[A-Za-z_]\w*\.py", nom):
            continue
        try:
            arbre = ast.parse(texte)
        except (SyntaxError, ValueError):
            continue
        for n in ast.walk(arbre):
            if isinstance(n, (ast.Module, ast.FunctionDef)):
                sortie += re.findall(r"«\s*([^»\n]{4,80}?)\s*»", ast.get_docstring(n) or "")
            elif isinstance(n, ast.Dict):
                sortie += [k.value for k in n.keys if isinstance(k, ast.Constant) and isinstance(k.value, str) and " " in k.value and len(k.value) < 80]
    sortie = [p for p in dict.fromkeys(sortie) if " " in p and p.lower() != dite.lower() and bool(_CASSE.search(p)) == casse][:24]
    nues = [unicodedata.normalize("NFD", p).encode("ascii", "ignore").decode() for p in sortie]
    return [q for p, nue in zip(sortie, nues) for q in dict.fromkeys((p, nue))]      # sans accents aussi : le projet a peut-être un autre défaut avec eux


def recherche(x: dict, ou: list, point: int = 1) -> dict:
    """Le petit programme qui appelle chaque fonction avec la phrase, puis avec une phrase qui ne veut rien dire, sur le projet d'avant."""
    code = ["import importlib, json", "def _essai(m, f, p):", "    try:", "        r = getattr(importlib.import_module(m), f)(p)",
            "        return r[:200] if isinstance(r, str) else None", "    except Exception as e:", "        return '!' + type(e).__name__"]
    for n, (module, nom) in enumerate(ou):
        code += [f"def point_{point}_essai{n}():", f"    raise AssertionError(json.dumps([_essai({module!r}, {nom!r}, {x['dite']!r}), _essai({module!r}, {nom!r}, 'zqx blip vlom')])[:380] + '@@')"]
    return {"genre": "python", "code": "\n".join(code) + "\n", "noms": [f"point_{point}_essai{n}" for n in range(len(ou))]}


def muet(resultats: list) -> str:
    """Pourquoi la copie du projet n'a rien pu répondre, à rien. "" si elle a répondu."""
    ratees = [r["erreur"][:300] for r in resultats if not re.match(r'AssertionError : \[(?!"!\w+", "!)', r["erreur"])]
    return " | ".join(ratees[:2]) if resultats and len(ratees) == len(resultats) else "" if resultats else "aucune réponse à temps"


def conclure(x: dict, ou: list, resultats: list) -> dict:
    """{ou, etat} : « panne » si ta plainte sort vraiment, « marche » si elle ne sort pas ou si ce que tu veux sort déjà. {} si aucune fonction ne comprend ta phrase."""
    muette = {}
    for (module, nom), r in zip(ou, resultats):
        try:
            sort, vide = json.loads(re.match(r"AssertionError : (.*?)@@", r["erreur"], re.S).group(1))
        except (AttributeError, ValueError, TypeError):
            continue
        if sort is None or x["plainte"] in x["voulu"] or x["dite"].lower() in sort.lower() and not module.startswith("jumeau_"):      # elle répète la phrase : celle qui traduit, celle qui nettoie
            continue
        if sort == vide and sort.startswith("!") and module.startswith("jumeau_"):      # la copie de HAPPY plante quoi qu'on lui dise : c'est elle qui ne démarre pas ici, le code n'y est pour rien
            continue
        if sort == vide:                                                 # « Je n'ai pas compris. » : elle reçoit bien les phrases, et ne connaît pas encore celle-ci
            if x["voulu"] and not x["plainte"] and len(sort) > 3 and not muette:
                muette = {"module": module, "fonction": nom, "etat": "panne", "sort": sort[:200]}
            elif x["plainte"] and _net(x["plainte"]) in sort:
                return {"module": module, "fonction": nom, "etat": "panne", "sort": sort[:200]}
            continue
        if sort.startswith("!"):                                         # elle plante sur ta phrase
            etat = "panne"
        elif x["plainte"]:
            etat = "panne" if _net(x["plainte"]) in sort else "marche"
        else:
            etat = "marche" if any(_net(v) in sort for v in x["voulu"]) else "panne"
        return {"module": module, "fonction": nom, "etat": etat, "sort": sort[:200]}
    return muette


def _forme(x: dict, vu: dict, nom: str, dites: list) -> str:
    """« mes rappels » doit donner « - sortir le pain à 18:30 » : les mots et les chiffres changent, pas la forme. Le programme dit au projet les phrases qu'il
    comprend, regarde quelles lignes arrivent, et compare. S'il n'en arrive aucune, il ne conclut rien."""
    f = f"{vu['module']}.{vu['fonction']}"
    return "\n".join([
        f"def {nom}():", f"    import re, {vu['module']}", "    def forme(t):",
        "        return re.sub(r'\\d+', '0', re.sub(r\"[^\\W\\d_]+(?:[ '’-]+[^\\W\\d_]+)*\", 'X', t.strip()))",
        f"    r = {f}({x['dite']!r})", f"    assert r is not None and r != {f}('zqx blip vlom'), {'« ' + x['dite'] + ' » : aucune réponse'!r}", "    vues = []",
        f"    for p in {dites!r}:", f"        avant = str({f}({x['dite']!r})).split('\\n')", "        try:", f"            {f}(p)", "        except Exception:", "            continue",
        f"        vues += [(p, l) for l in str({f}({x['dite']!r})).split('\\n') if l.strip() and l not in avant]",
        f"    assert not vues or any(forme(l) == forme(v) for _, l in vues for v in {x['voulu']!r}), "
        f"{'« ' + x['dite'] + ' » doit écrire exactement comme « ' + ' » ou « '.join(x['voulu']) + ' ». Après « '!r} + vues[0][0] + ' », il écrit : ' + vues[0][1][:120]"]) + "\n"


def verification(x: dict, vu: dict, point: int = 1, dites=(), suite: str = "ton_exemple") -> tuple:
    """(nom, code) de la vérification de ton exemple. `dites` : les phrases que le projet comprend, pour ce qui dépend de ce qui est déjà enregistré."""
    nom = f"point_{point}_{suite}"
    if vu.get("etat") != "panne":
        return "", ""
    if not x["plainte"] and _variable(x["voulu"]):
        if all(re.match(r"\W", v) for v in x["voulu"]):
            return (nom, _forme(x, vu, nom, list(dites))) if dites else ("", "")
        if any("…" in v or len(re.findall(r"[^\W\d_]{2,}", v)) < 2 for v in x["voulu"]):
            return "", ""
        nus = [re.sub(r"\d+", "0", _net(v)) for v in x["voulu"]]          # « Il est 18:30. » : les mots sont les tiens, seuls les chiffres changent
        return nom, "\n".join([f"def {nom}():", f"    import re, {vu['module']}", f"    r = {vu['module']}.{vu['fonction']}({x['dite']!r})",
                              f"    assert any(v in re.sub(r'\\d+', '0', str(r)) for v in {nus!r}), {'« ' + x['dite'] + ' » devrait répondre comme « ' + ' » ou « '.join(x['voulu']) + ' », et répond : '!r} + str(r)[:120]"]) + "\n"
    lignes = [f"def {nom}():", f"    import {vu['module']}", f"    r = {vu['module']}.{vu['fonction']}({x['dite']!r})",
              f"    assert r is not None, {'« ' + x['dite'] + ' » : aucune réponse'!r}"]
    if x["plainte"]:
        lignes.append(f"    assert {_net(x['plainte'])!r} not in str(r), {'« ' + x['dite'] + ' » répond encore « ' + x['plainte'] + ' »'!r}")
    if x["voulu"] and not _variable(x["voulu"]):
        lignes.append(f"    assert any(v in str(r) for v in {[_net(v) for v in x['voulu']]!r}), {'« ' + x['dite'] + ' » devrait répondre « ' + ' » ou « '.join(x['voulu']) + ' », et répond : '!r} + str(r)[:120]")
    return nom, "\n".join(lignes) + "\n"


_DEJA = """def point_1_deja_enregistre():
    import importlib, os, re, sys, time
    la, dites, autres = os.path.join(os.getcwd(), '_avant'), DITES, AUTRES
    siens = {n.split('.')[0] for n in os.listdir(la)}
    def charger():
        for n in [n for n in sys.modules if n.split('.')[0] in siens]:
            del sys.modules[n]
        importlib.invalidate_caches()
        return getattr(importlib.import_module(MODULE), FONCTION)
    def lignes(r):
        return [l for l in str(r).split('\\n') if re.match(r'\\s*(?:[-•]|\\d+[.)])\\s?\\S', l)]
    def melange(dire):
        fin = time.monotonic() + 4                                       # beaucoup de phrases, un gros projet : au-delà, on ne conclut rien
        for p in [p for p in dites if lignes(avant.get(p))]:
            for w in dites:
                if time.monotonic() > fin:
                    return None
                try:
                    mots = [max(re.findall(r"[^\\W\\d_]+(?:[ '’-]+[^\\W\\d_]+)*", l) or [''], key=len) for l in lignes(dire(p))]
                    t = next((t for t in mots if len(t) > 2 and t in w and p != w), '')
                    if not t:
                        continue
                    for suite in (' un', ' deux', ' trois'):
                        vieilles = lignes(dire(p))
                        dire(w.replace(t, t + suite))
                        la_suite = lignes(dire(p))
                        a, b = [l for l in vieilles if vieilles.count(l) == 1 and la_suite.count(l) == 1], [l for l in la_suite if vieilles.count(l) == 1 and la_suite.count(l) == 1]
                        if a != b:
                            return p, w.replace(t, t + suite)
                except Exception:
                    continue
        return None
    avant = {}
    sys.path.insert(0, la)
    try:
        for tour in (1, 2):                                              # relancé entre les deux : ce qui n'est gardé qu'en mémoire ne compte pas
            dire = charger()
            for p in dites if tour == 1 else sorted(dites, key=lambda p: not lignes(avant.get(p))):
                try:
                    avant[p] = dire(p)
                except Exception:
                    avant.pop(p, None)
            dites = [p for p in dites if '[au vrai PC]' not in str(avant.get(p))]      # la météo, une touche : la copie n'y a pas droit, et attendre ne dit rien
            avant = {p: r for p, r in avant.items() if p in dites}
        rien, deja_melange = dire('zqx blip vlom'), melange(dire)
    except Exception:
        return
    finally:
        sys.path.remove(la)
    dire, neuves = charger(), {}
    for p in sorted(avant, key=lambda p: not lignes(avant[p])):
        try:
            r = neuves[p] = dire(p)
        except Exception as e:
            raise AssertionError(f"« {p} » plante avec ce que l'auteur avait déjà enregistré avant ton changement ({type(e).__name__} : {e}). Ses anciennes données n'ont pas ton nouveau format : ton code doit lire les deux")
        assert not (lignes(avant[p]) and p == DITE and not RETRAIT and r == dire('zqx blip vlom')), f"« {p} » ne répond plus dès que l'auteur a déjà enregistré quelque chose (avant : « {str(avant[p])[:80]} »)"
        if lignes(avant[p]) and r != dire('zqx blip vlom'):
            for l in lignes(avant[p]):
                mots = max(re.findall(r"[^\\W\\d_]+(?:[ '’-]+[^\\W\\d_]+)*", l) or [''], key=len)
                assert mots.lower() in str(r).lower(), f"« {p} » ne montre plus « {l} », que l'auteur avait déjà enregistré avant ton changement. Ses anciennes données doivent rester"
    m = None if deja_melange else melange(dire)
    assert not m, f"« {m[0]} » se mélange tout seul : après « {m[1]} », les anciennes lignes changent de place entre elles. Tu ranges sans doute la liste dans la fonction qui sert aussi à enregistrer. Laisse-la comme avant, et change l'ordre seulement au moment d'afficher"
    dite, demande = DITE, DEMANDE
    for ou, ici in ((la, avant), ('', neuves)):                          # « stop la musique », « enlève lait » : en dernier, elles changent ce qui est gardé
        if ou:
            sys.path.insert(0, ou)
        dire = charger()
        for p in autres:
            try:
                ici[p] = dire(p)
            except Exception:
                ici[p] = None
        if ou:
            sys.path.remove(ou)
    vide, voulue = dire('zqx blip vlom'), dire(dite) if dite else None
    for p, r in neuves.items():
        if '[au vrai PC]' in f"{avant[p]}{r}":
            continue
        if p.lower() in demande.lower() or avant[p] in (None, rien) or r == avant[p]:
            continue
        assert RETRAIT or r != vide, f"« {p} » marchait avant ton changement (« {str(avant[p])[:80]} »), et n'est plus compris du tout. Ce qui marchait doit marcher encore"
        assert not dite or voulue == vide or r != voulue, f"« {p} » répondait « {str(avant[p])[:80]} » avant ton changement, et répond maintenant « {str(r)[:80]} », comme « {dite} ». Ton code attrape une phrase qui n'est pas la sienne : compare la phrase entière"
"""


def deja(ou: tuple, dites: list, autres=(), dite: str = "", demande: str = "", retrait: bool = False) -> dict:
    """Ce qui marchait marche-t-il encore ? La version d'avant, rangée dans _avant, enregistre et répond ; la nouvelle doit relire la même chose sans planter, et ne pas
    voler les phrases des autres : « stop la musique » ne doit pas arrêter les minuteurs parce que tu as demandé « stop »."""
    code = _DEJA
    for nom, valeur in (("DITES", dites), ("AUTRES", list(autres)), ("MODULE", ou[0]), ("FONCTION", ou[1]), ("RETRAIT", retrait), ("DITE", dite), ("DEMANDE", demande)):
        code = re.sub(rf"\b{nom}\b", lambda m: repr(valeur), code)
    return {"genre": "python", "noms": ["point_1_deja_enregistre"], "code": code}
