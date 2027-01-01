"""
H.A.P.P.Y. -- HAPPY-DEV : NE PAS TOURNER EN ROND
================================================
Relevé sur les grosses demandes ratées : une réponse d'IA sur deux ne changeait rien au code. Ce module trouve ces pertes, sans appeler d'IA :

    segments    les morceaux de code d'une réponse mal mise en forme : l'ancien et le nouveau se reconnaissent en regardant le fichier
    en_une_ligne   « remplacer "a" par "b" dans x.py », sans bloc
    entier      un fichier réécrit en entier est accepté s'il ne perd rien de l'ancien
    autour      les lignes fautives, quand le code proposé ne se lit pas
    chiffres    les exemples chiffrés de la demande (« 31 minutes = 2 € ») : ils doivent être essayés pour de vrai
    renomme     un nom changé dans tout un fichier, sans toucher aux phrases qui contiennent le même mot
    a_essayer   vrai si la demande contient de quoi écrire une vérification
    compter     combien de versions différentes du code ont donné la même erreur
    recherche   ce qu'il faut chercher sur Internet pour une erreur de Windows ou d'une bibliothèque, sans rien dire du projet
"""
import ast
import io
import re
import tokenize

ENTIER_MAX = 400                     # lignes : au-delà, une petite IA qui recopie tout un fichier en perd toujours un morceau
_RESTE = re.compile(r"^\s*(?:#|//|/\*|<!--)?\s*(?:\.{3}|…)\s*(?:\(?(?:le\s+)?(?:reste|suite|existing|rest|code)\b.*)?$|^\s*(?:#|//|/\*|<!--)\s*(?:le\s+)?reste d[ue]\b.*$", re.I | re.M)


def segments(lignes: list) -> list:
    """Les textes rangés entre des repères, quels qu'ils soient, ou à défaut entre deux ```. [] si le dernier n'est pas fermé : la réponse a pu être coupée."""
    for motif in (r"\s*[<=>]{5,}\s*\w*(?:\s+TOUT)?\s*$", r"\s*```[\w+-]*\s*$"):
        ou = [k for k, l in enumerate(lignes) if re.match(motif, l)]
        if not ou:
            continue
        sortie = []
        for a, b in list(zip(ou, ou[1:]))[::1 if "<" in motif else 2]:
            corps = lignes[a + 1:b]
            while corps and (not corps[0].strip() or re.fullmatch(r"\s*```[\w+-]*\s*", corps[0])):
                corps = corps[1:]
            while corps and (not corps[-1].strip() or re.fullmatch(r"\s*```\s*", corps[-1])):
                corps = corps[:-1]
            if corps:
                sortie.append("\n".join(corps))
        fini = not any(l.strip() and not re.match(r"\s*```\s*$", l) for l in lignes[ou[-1] + 1:]) or lignes[ou[-1]].strip()[0] in ">`"
        return sortie if fini and len(ou) > 1 else []
    return []


def ranger(morceaux: list, texte: str):
    """Ces morceaux, devenus des couples (avant, après) d'après ce qui est vraiment dans le fichier ; ou le texte du fichier entier s'il n'y en a qu'un."""
    if len(morceaux) == 1:
        return morceaux[0]
    if len(morceaux) % 2:
        return None
    nu = lambda t: re.sub(r"\s+", " ", t).strip()
    ici, sortie = nu(texte), []
    for a, b in zip(morceaux[::2], morceaux[1::2]):
        sortie.append((b, a) if nu(b) in ici and nu(a) not in ici else (a, b))
    return sortie


def sans_double(rel: str, apres: str) -> str:
    """Le nouveau code écrit deux fois, séparé par « ======= » : la dernière version est la bonne. Dans un texte, cette ligne souligne un titre."""
    if rel.lower().endswith((".md", ".txt", ".rst")) or not re.search(r"^=======$", apres, re.M):
        return apres
    parts = [p.strip("\n") for p in re.split(r"^=======$", apres, flags=re.M) if p.strip()]
    return parts[-1] if len(parts) > 1 and len(parts[-1]) * 2 >= len(parts[0]) else parts[0] if parts else ""


def en_une_ligne(arg: str, texte: str) -> tuple:
    """« remplacer "prune" par "violet" dans nova_themes.py ligne 8 » : tout est dit, sans bloc. (avant, après) avec assez de lignes pour être sûr, ou ()."""
    m = re.search(r"(?<![:=] )(?<![:=])([\"`]|« ?)([^\"`«»\n]{2,120}?)(?:[\"`]| ?»)+\s*(?:par|en|->|→|=>)\s*(?:[\"`]|« ?)+([^\"`«»\n]{1,120}?)(?:[\"`]| ?»)(?!\s*[:=])", arg)
    if not m:
        return ()
    vieux, neuf = m.group(2), m.group(3)
    lignes, n = texte.split("\n"), re.search(r"\blignes?\s*(\d+)", arg, re.I)
    ou = [k for k, l in enumerate(lignes) if vieux in l]
    if n and int(n.group(1)) - 1 in ou:
        ou = [int(n.group(1)) - 1]
    if len(ou) != 1 or vieux == neuf:
        return ()
    exact = next((q for q in (f'"{vieux}"', f"'{vieux}'") if q in lignes[ou[0]]), "")      # la clé "prune", pas le début de "prune_claire"
    if lignes[ou[0]].count(exact or vieux) != 1:
        return ()
    a, b = max(0, ou[0] - 2), min(len(lignes), ou[0] + 3)
    return "\n".join(lignes[a:b]), "\n".join(lignes[a:ou[0]] + [lignes[ou[0]].replace(exact or vieux, exact[:1] + neuf + exact[:1])] + lignes[ou[0] + 1:b])


def _noms(texte: str) -> list:
    """Ce que ce code Python définit : fonctions, classes, méthodes (« Classe.methode »), constantes. None s'il ne se lit pas."""
    try:
        arbre = ast.parse(texte)
    except (SyntaxError, ValueError):
        return None
    sortie = []
    for n in arbre.body:
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            sortie.append(n.name)
            if isinstance(n, ast.ClassDef):
                sortie += [f"{n.name}.{m.name}" for m in n.body if isinstance(m, (ast.FunctionDef, ast.AsyncFunctionDef))]
        elif isinstance(n, ast.Assign):
            sortie += [t.id for t in n.targets if isinstance(t, ast.Name)]
    return sortie


def entier(rel: str, ancien: str, neuf: str) -> str:
    """Ce qui empêche de remplacer tout le fichier par cette version, ou "" si rien ne s'y oppose."""
    if not neuf.strip():
        return "ton nouveau fichier est vide"
    if not ancien.strip():
        return ""
    if len(ancien.split("\n")) > ENTIER_MAX:
        return f"{rel} est trop long pour être réécrit en entier"
    if _RESTE.search(neuf) and not _RESTE.search(ancien):
        return "tu as abrégé une partie du fichier par « … »"
    if rel.lower().endswith(".py"):
        avant, apres = _noms(ancien), _noms(neuf)
        perdus = [n for n in avant or [] if apres is not None and n not in apres]
        return "ta version perd " + ", ".join(perdus[:6]) if perdus else ""
    gardees = {l.strip() for l in neuf.split("\n")}
    vraies = [l.strip() for l in ancien.split("\n") if l.strip()]
    return "ta version perd la plus grande partie du fichier" if sum(l in gardees for l in vraies) * 2 < len(vraies) else ""


def autour(texte: str, erreur: str) -> str:
    """« ligne 62 » d'un code refusé ne dit rien à l'IA, qui ne voit que l'ancien fichier : on lui montre ces lignes."""
    m = re.search(r"ligne (\d+)", erreur or "")
    lignes = texte.split("\n")
    if not m or not 1 <= int(m.group(1)) <= len(lignes):
        return ""
    n = int(m.group(1))
    return "\nDans ta version :\n" + "\n".join(f"{k}| {lignes[k - 1][:160]}" for k in range(max(1, n - 3), min(len(lignes), n + 2) + 1))


def chiffres(demande: str) -> list:
    """« 31 minutes = 2 €, 60 minutes = 2 € » -> les exemples que l'auteur a déjà calculés lui-même."""
    vus = [" ".join(m.group(0).split()) for m in re.finditer(r"(?:[^,;:()\n=«»]|,(?=\d)){1,50}(?:(?<![<>!=])=(?!=)|->|→)\s*(?:[^,;()\n=«»]|,(?=\d)){1,40}", demande or "")]
    return list(dict.fromkeys(x.strip(" .") for x in vus if re.match(r".*\w.*(?:=|->|→).*\d", x) and not re.search(r"\w=\"", x) and not re.fullmatch(r"\s*\w+\s*=\s*\w+\s*", x)))[:12]


def _nombres(texte: str) -> set:
    return {float(x.replace(",", ".")) for x in re.findall(r"(?<![\w.,])\d+(?:[.,]\d+)?", texte or "")}


def son_exemple(code: str, erreur: str, demande: str) -> str:
    """« 61 minutes = 4 € » si la vérification qui échoue attend justement 4 pour 61 minutes. L'auteur a fait le calcul lui-même : que le code
    insiste ne prouve rien, et la vérification ne s'en va pas à l'usure."""
    textes = re.match(r"AssertionError ?: ?'([^'\\]{3,})' != '([^'\\]{3,})'", erreur or "")
    cites = [x.strip() for x in re.findall(r"«\s*([^»\n]{3,160}?)\s*»", demande or "") if re.search(r"\d", x)]
    if textes and sum(x in cites for x in textes.groups()) == 1:         # « -5,00 € », écrit tel quel dans la demande
        return "« " + next(x for x in textes.groups() if x in cites) + " »"
    m = re.match(r"AssertionError ?: ?(.{1,80}?) != (.{1,80}?)(?: : | within | \(|\n|$)", erreur or "")
    if not m:
        return ""
    cotes = [_nombres(x.strip("'\"")) for x in m.groups()]
    if any(len(x) != 1 for x in cotes) or cotes[0] == cotes[1]:
        return ""
    ecrits = _nombres(re.sub(r"(?<=\d)_|_(?=\d)|(?<=\d)(?=[a-zA-Z])", " ", code or ""))
    for ligne in chiffres(demande):
        gauche, droite = re.split(r"=|->|→", ligne, maxsplit=1)
        if _nombres(droite) in cotes and _nombres(gauche) and _nombres(gauche) | _nombres(droite) <= ecrits:
            return ligne
    return ""


def a_essayer(demande: str) -> bool:
    """Il y a de quoi vérifier : un exemple calculé, un texte exact, une erreur nommée. « RIEN » n'est alors pas une réponse."""
    return bool(chiffres(demande) or re.search(r"«[^»]{2,}»|\b[A-Z]\w*(?:Error|Exception)\b", demande or ""))


def dire_chiffres(demande: str) -> str:
    x = chiffres(demande)
    return "\n\nEXEMPLES CALCULÉS PAR L'AUTEUR LUI-MÊME (vérifie chacun d'eux, avec sa valeur à lui, sans la recalculer)\n" + "\n".join("- " + l for l in x) if x else ""


def a_renommer(demande: str) -> list:
    """« renomme formater en ecrire_montant partout » -> [("formater", "ecrire_montant")]. Le programme le fait seul, avant toute IA."""
    q = r"[`«\"'\s]*"
    return re.findall(rf"(?<!ne )(?<!pas )\brenomm\w+\s+(?:(?:la|le|les|fonction|méthode|classe|variable)\s+|l')*{q}([A-Za-z_]\w{{3,}})(?:\(\))?{q}\s(?:en|par)\s{q}([A-Za-z_]\w{{3,}})", demande or "", re.I)[:4]


def renomme(rel: str, texte: str, ancien: str, neuf: str) -> tuple:
    """(texte changé, lignes où le mot reste dans une phrase). « total » le nom de fonction change, « au total » dans un message, non."""
    mot = rf"(?<![\w$]){re.escape(ancien)}(?![\w$])"
    if "_" in ancien or re.search(r"[a-z][A-Z]", ancien) or rel.lower().endswith((".js", ".mjs", ".ts")):      # aucune phrase ne contient « prix_total »
        return re.sub(mot, lambda _: neuf, texte), []
    code = rf"{mot}(?=\s*\()|(?<=`){re.escape(ancien)}(?=[`.(])"
    if rel.lower().endswith(".py"):
        try:
            jetons = list(tokenize.generate_tokens(io.StringIO(texte).readline))
        except (tokenize.TokenError, SyntaxError, IndentationError):
            jetons = []
        lignes = texte.split("\n")
        for j in reversed(jetons):
            if j.type == tokenize.NAME and j.string == ancien:
                l, d = j.start
                lignes[l - 1] = lignes[l - 1][:d] + neuf + lignes[l - 1][d + len(ancien):]
        texte = "\n".join(lignes)
        code += rf"|(?<=[\"']){re.escape(ancien)}(?=[\"'])"               # __all__ = ["total"], getattr(x, "total")
    texte = re.sub(code, lambda _: neuf, texte)
    return texte, [n for n, l in enumerate(texte.split("\n"), 1) if re.search(mot, l)]


REVIENT = 2                          # la même erreur avec deux codes différents : on aide
INSISTE = 3                          # une autre IA prend le relais
ABANDON = 4                          # trois corrections n'y ont rien fait : on rend la main, au lieu d'y passer la journée


def meme(erreur: str) -> str:
    """L'erreur, sans ce qui change d'un essai à l'autre : numéros de ligne, adresses, durées."""
    return " ".join(re.sub(r"0x[0-9a-fA-F]+|\d+", "N", erreur or "").split())[:1500]


def compter(suivi: dict, version: str, erreurs: dict) -> int:
    """Note les erreurs {nom: texte} de cette version. Rend le nombre d'essais qu'a déjà résisté la plus récente : une erreur neuve
    remet donc à 1, elle prouve que le travail avance. Le total ne s'efface jamais : A, B, A, B est aussi une boucle."""
    vues, cles = suivi.setdefault("vues", {}), [n + "|" + meme(e) for n, e in erreurs.items()]
    if cles and version not in suivi.setdefault("versions", []):         # relancer le même code n'est pas un nouvel essai
        suivi["versions"].append(version)
        for cle in cles:
            vues[cle] = vues.get(cle, 0) + 1
    return min((vues.get(cle, 1) for cle in cles), default=0)


_SANS_INTERET = ("AssertionError", "NameError", "UnboundLocalError", "SyntaxError", "IndentationError", "TabError", "KeyError", "IndexError", "ZeroDivisionError", "RecursionError")
_ERREUR = re.compile(r"(?:^|(?<=[\s:+]))((?:[a-z_]\w*\.)*[A-Z]\w*(?:Error|Exception|Refused|Denied))\s*:\s*([^\n]+)", re.M)


def recherche(erreur: str, du_projet) -> str:
    """Les mots à chercher sur Internet, ou "" si l'erreur vient du code du projet : personne d'autre ne l'a. Seuls partent le nom de
    l'erreur, son message et la bibliothèque. Jamais un chemin, une adresse, un texte entre guillemets ni un nom du projet."""
    trouve = _ERREUR.findall(erreur or "")
    if not trouve:
        return ""
    genre, message = trouve[-1]
    if genre.split(".")[-1] in _SANS_INTERET:
        return ""
    message = re.sub(r"\s*\((?:[^()]*, ligne \d+ .*|\w+\.py.*)$", "", message)
    biblis = re.findall(r"site-packages[\\/](\w+)", erreur) + re.findall(r"module '([\w.]+)'|No module named '([\w.]+)'|from '([\w.]+)'", message)
    biblis = [b.split(".")[0] for x in biblis for b in ([x] if isinstance(x, str) else x) if b]
    if any(du_projet(b) for b in biblis) or not (biblis or re.search(r"\bWinError \d+", message) or "." in genre):
        return ""
    message = re.sub(r"\S*(?:[\\/]|@)\S*", " ", message)                 # chemins, adresses, courriels
    message = re.sub(r"(['\"`«])\s*(.*?)\s*(['\"`»])", lambda m: m.group(2) if re.fullmatch(r"[A-Za-z_][\w.]{1,40}", m.group(2)) else " ", message)
    mots = [m for m in message.split() if not any(du_projet(x) for x in re.findall(r"[A-Za-z_]\w{2,}", m))]
    if len(mots) < 2:
        return ""
    return " ".join(dict.fromkeys(["python", *biblis[-1:], genre.split(".")[-1], *mots]))[:150]
