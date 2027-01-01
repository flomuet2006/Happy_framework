"""
H.A.P.P.Y. -- HAPPY-DEV : CE QUE L'AUTEUR CROIT, ET CE QUI EST VRAI
==================================================================
« Le thème Braise est vert, corrige-le » alors qu'il est déjà orange : une IA qui code obéit, et abîme ce qui était bon.

    a_verifier        sans IA : la demande dit-elle comment les choses sont aujourd'hui ?
    DIT, lire_dit     une IA range la phrase de l'auteur, sans voir le code : la chose, ce qu'il croit, ce qu'il veut
    CONSTAT, lire     une IA décrit cette chose d'après le code, sans savoir ce qu'il croit. Le programme compare, avec une vraie ligne comme preuve
    couleurs          sans IA : le nom des couleurs écrites en code, qu'une petite IA lit mal
    traces            sans IA : « enlève les blagues », et le mot est encore écrit ailleurs

D'où vient l'idée : « Proceeding After Seeing » (arXiv 2612.01056) : interrogées à part, les IA voient toutes les affirmations fausses, mais en
codant elles les suivent presque toujours. « Coding Agents Don't Know When to Act » (arXiv 2605.07769) : dire clairement qu'on a le droit de
ne rien changer évite beaucoup de modifications inutiles. Le nettoyage de DoorDash (arXiv 2610.31351) : on cherche toutes les traces, puis on vérifie.

Ce fichier ne fait que du texte : il n'appelle aucune IA et n'écrit rien.
"""
import colorsys
import re
import unicodedata

GARDER = "C'est bien comme ça, ne change rien"
QUAND_MEME = "Change-le quand même"

DIT = """Quelqu'un demande un changement dans son logiciel. Tu ne vois pas le logiciel, et tu ne donnes pas ton avis : tu ranges seulement sa phrase, avec ses mots. Écris ces trois lignes, rien d'autre :
CHOSE: la chose dont il parle, assez précise pour la retrouver, sans dire comment elle est ni comment il la veut
AUJOURD'HUI: comment c'est maintenant, d'après lui, en un à quatre mots ; RIEN s'il ne le dit pas
IL VEUT: comment il veut que ce soit, en un à quatre mots
Exemples :
« la page Contact est en gris, je la veux en noir »
CHOSE: la couleur de la page Contact
AUJOURD'HUI: gris
IL VEUT: noir

« ça garde que 30 mails, faut en garder 90 »
CHOSE: le nombre de mails gardés
AUJOURD'HUI: 30
IL VEUT: 90

« quand je clique sur Envoyer sans objet ça plante »
CHOSE: cliquer sur Envoyer sans objet
AUJOURD'HUI: ne marche pas
IL VEUT: marche

« ajoute un bouton Imprimer »
CHOSE: un bouton Imprimer
AUJOURD'HUI: RIEN
IL VEUT: un bouton"""

CONSTAT = """Tu lis le code d'un projet et tu réponds à une seule question : comment est cette chose aujourd'hui ? Tu ne codes pas, tu ne proposes rien.
Écris ces trois lignes, rien d'autre :
CHEMIN: la suite de ce qui se passe dans le code pour cette chose, avec les vraies valeurs, étape par étape
LIGNE: la ligne du code qui décide, recopiée mot pour mot
AUJOURD'HUI: la réponse, en un à cinq mots (une couleur, un nombre, une phrase entre « », ou bien « marche » / « ne marche pas »)"""

_ETAT = re.compile(r"\b(?:est|sont|a|ont|fait|font|va|vont|marche|marchent|affiche|affichent|garde|gardent|dit|disent|répond|répondent|reste|restent|manque|manquent|sert|existe|était|c'est|y'a|s'arrête|s'appelle)\b", re.I)


def a_verifier(demande: str) -> bool:
    """Une demande qui n'est qu'un ordre (« ajoute un thème ») ne contient rien à vérifier : aucune IA n'est dérangée."""
    return bool(_ETAT.search(demande or ""))


_VIDES = set("les des une est sont dans pour avec aux par sur que qui".split())


def _mots(t: str) -> set:
    return {m[:-1] if m.endswith("s") else m for m in re.findall(r"\w+", t.lower()) if len(m) > 2 or m.isdigit()} - _VIDES


def _existe(preuve: str, textes) -> str:
    """La vraie ligne du projet qu'elle cite, ou "". Une petite IA recopie à peu près (« const MAX = 200; » pour « MAX = 200 ») : les mots comptent."""
    def mots(l):
        return [m for m in re.findall(r"\w+", re.sub(r"^\s*\d+\|", "", l)) if m not in ("const", "let", "var")]
    cite = " " + " ".join(mots(preuve)) + " "
    if len(cite.split()) < 2:
        return ""
    for t in textes:
        for l in t.split("\n"):
            ici = " " + " ".join(mots(l)) + " "
            if cite in ici or (len(ici.split()) > 1 and ici in cite):
                return l.strip()[:200]
    return ""


def _champs(reponse: str, noms: str) -> dict:
    sortie = {}
    texte = re.sub(rf"\s/\s+(?=(?:{noms})\s*:)", "\n", str(reponse or "").replace("’", "'"))      # tout sur une ligne, parfois
    for m in re.finditer(rf"^[\s*\-]*({noms})[\s*]*:[\s*]*(.+)$", texte, re.M):
        sortie.setdefault(m.group(1), m.group(2).strip(" *`"))
    return sortie


def lire_dit(reponse: str):
    """(la chose, ce qu'il croit, ce qu'il veut), ou None s'il ne dit pas comment c'est aujourd'hui."""
    x = _champs(reponse, "CHOSE|AUJOURD'HUI|IL VEUT")
    if len(x) < 3 or re.match(r"\W*RIEN\W*$", x["AUJOURD'HUI"]) or not _mots(x["AUJOURD'HUI"]) or not _mots(x["IL VEUT"]) or _mots(x["AUJOURD'HUI"]) == _mots(x["IL VEUT"]):
        return None
    return x["CHOSE"][:200], x["AUJOURD'HUI"][:120], x["IL VEUT"][:120]


def lire(reponse: str, dit: tuple, textes):
    """(ce que voit le code, la ligne) si c'est DÉJÀ comme il le veut ; () si le code dit comme lui ou autre chose ; None si la réponse n'est pas claire.
    L'IA ne fait que décrire, sans savoir ce que l'auteur croit : c'est le programme qui compare. Interrogée directement (« est-ce faux ? »), une petite
    IA confond « il se trompe » et « il veut autre chose »."""
    x = _champs(reponse, "CHEMIN|LIGNE|AUJOURD'HUI")
    if "LIGNE" not in x or "AUJOURD'HUI" not in x:
        return None
    if re.search(rf"\b(?:{_NOMS})", dit[1] + " " + dit[2], re.I):         # « #ff6a3a » : la même réponse, écrite comme dans le code
        x["AUJOURD'HUI"] = re.sub(r"#[0-9a-fA-F]{6}\b", lambda m: nom_couleur(m.group(0)), x["AUJOURD'HUI"])
    croit, vrai, veut = _mots(dit[1]), _mots(x["AUJOURD'HUI"]), _mots(dit[2])
    if vrai <= {"marche"} or not vrai or (vrai <= {"marche", "pas", "vide", "aucun", "aucune", "inconnu"} and not veut <= vrai):
        return None                                                      # « ne marche pas » n'est ni une couleur ni un nombre : elle n'a pas répondu, une autre lira
    for sorte in (r"\d", rf"^(?:{_NOMS})e?$"):
        if all(any(re.search(sorte, x) for x in y) for y in (croit, veut)) and not any(re.search(sorte, x) for x in vrai):
            return None
    if not veut <= vrai or croit <= vrai or ("pas" in vrai) != ("pas" in veut):
        return ()
    preuve = _existe(x["LIGNE"], textes)
    return (x["AUJOURD'HUI"][:200].strip(), preuve) if preuve else None


def indice(reponse: str, textes) -> str:
    """Le programme ne peut pas conclure, mais cette lecture a cité une vraie ligne : celle qui code la reçoit. Lire à part, sans rien avoir à corriger,
    une petite IA trouve souvent la vraie cause que celle qui code rate."""
    x = _champs(reponse, "CHEMIN|LIGNE|AUJOURD'HUI")
    if len(x.get("CHEMIN", "")) < 20 or "LIGNE" not in x:
        return ""
    ou = [(nom, l) for nom, t in textes if (l := _existe(x["LIGNE"], [t]))]
    return f"UNE AUTRE IA A LU LE CODE AVANT TOI (vérifie-le, elle peut se tromper)\n{x['CHEMIN'][:900]}\nLa ligne qui compte, d'après elle : {ou[0][0]} : {ou[0][1].strip()[:200]}" if len(ou) == 1 else ""


_PANNE = re.compile(r"\b(?:plusieurs|deux|trois) fois\b|en double|\b(?:ne|n')?\s*\w+ (?:pas|plus|rien|jamais)\b|\bpas\b|\bplus\b|plante|bug|erreur|cass|bloqu", re.I)


def panne(dit: tuple) -> bool:
    return bool(_PANNE.search(dit[1]))


def _nu(t: str) -> str:
    return t.strip("« »\"")


def deja(dit: tuple, sur: tuple) -> str:
    return f"{dit[0][:1].upper()}{dit[0][1:]} : tu dis « {_nu(dit[1])} », mais dans le code c'est déjà « {_nu(sur[0])} »."


def marche(dit: tuple) -> str:
    return f"{dit[0][:1].upper()}{dit[0][1:]} : tu dis « {_nu(dit[1])} », mais j'ai essayé sur ton projet tel qu'il est, et ça marche."


def meme_sujet(dit: tuple, points: list) -> bool:
    """La demande ne contient-elle rien d'autre ? Une petite IA fait parfois quatre points, un par fichier, d'une seule chose."""
    sujet = _mots(dit[0]) | _mots(dit[2])
    return len(points) == 1 or all(_mots(p) & sujet for p in points)


def question(vu: str) -> str:
    return "J'ai regardé avant de toucher au code, et je ne vois pas la même chose que toi.\n" + vu + "\nJe n'ai rien modifié. Si tu vois autre chose à l'écran, dis-moi exactement ce que tu fais et ce que tu vois."


def rappel(vu: str) -> str:
    """Quand la demande contient aussi autre chose : le reste se fait, ceci se dit."""
    return "L'AUTEUR SE TROMPE SUR CECI (vérifié dans le code). Ne modifie rien pour ça, fais le reste, et dis-le-lui dans ton résumé :\n" + vu


# ================================================================ les couleurs
_NOMS = "rouge|orange|jaune|vert|turquoise|bleu|violet|rose|blanc|noir|gris|marron"


def nom_couleur(code: str) -> str:
    """« #ff6a3a » -> « orange »."""
    c = code.lstrip("#")
    c = "".join(x * 2 for x in c) if len(c) == 3 else c
    t, l, s = colorsys.rgb_to_hls(*(int(c[k:k + 2], 16) / 255 for k in (0, 2, 4)))
    t *= 360
    if l < 0.13:
        return "presque noir"
    if l > 0.93:
        return "blanc"
    if s < 0.12:
        return "gris"
    nom = next(n for fin, n in ((12, "rouge"), (42, "orange"), (68, "jaune"), (160, "vert"), (190, "turquoise"), (250, "bleu"), (292, "violet"), (340, "rose"), (361, "rouge")) if t < fin)
    if nom in ("rouge", "orange") and l < 0.35 and s < 0.8:
        return "marron"
    return nom + (" foncé" if l < 0.3 else " clair" if l > 0.75 else "")


def couleurs(demande: str, texte: str) -> str:
    """Si la demande parle d'une couleur : le nom de celles écrites dans le code montré."""
    if not re.search(rf"\b(?:{_NOMS}|couleur)", demande or "", re.I):
        return ""
    codes = list(dict.fromkeys(re.findall(r"#(?:[0-9a-fA-F]{6}|[0-9a-fA-F]{3})\b", texte)))[:40]
    return "\n\nLES COULEURS DU CODE (calculé par le programme, c'est sûr)\n" + ", ".join(f"{c} = {nom_couleur(c)}" for c in codes) if codes else ""


def couleur_vue(dit: tuple, textes):
    """(la couleur, la ligne) si le code dit déjà ce qu'il veut : « le thème Braise est vert, mets-le orange », et une seule ligne nomme Braise, avec #ff6a3a.
    Aucune IA : deux petites IA de suite répondaient à côté, et la troisième changeait un orange pour un autre orange. None si ce n'est pas aussi net."""
    croit, veut = (re.findall(rf"\b({_NOMS})e?s?\b", x, re.I) for x in dit[1:3])
    if len(croit) != 1 or len(veut) != 1 or croit[0].lower() == veut[0].lower():
        return None
    noms = [m for m in re.findall(r"[^\W\d_]{3,}", dit[0]) if nu(m) not in _COMMUNS and nu(m) not in ("theme", "titre", "fond", "les", "des", "une", "dans", "pour")]
    lignes = [l for t in textes for l in t.split("\n") if len(l) < 400 and re.search(r"#[0-9a-fA-F]{6}\b", l)
              and any(re.search(rf"""["'>]{re.escape(nu(m))}["'<]""", nu(l)) for m in noms)]
    if len(lignes) != 1:
        return None
    vues = [nom_couleur(c).split()[0] for c in re.findall(r"#[0-9a-fA-F]{6}\b", lignes[0])]
    return (veut[0].lower(), lignes[0].strip()[:200]) if vues[0] == veut[0].lower() and croit[0].lower() not in vues else None


# ================================================================ enlever, sans laisser de trace
_ENLEVER = re.compile(r"\b(?:enl[eè]ve(?:r|s|z)?|supprime(?:r|s|z)?|retire(?:r|s|z)?|vire(?:r|s|z)?)(?:[- ]moi)?\s+(?:les?|la|l'|mes|mon|ma|ces?|cette|toute?s? les?)\s*([^,.;:!?\n]+)", re.I)
_FIN = re.compile(r"\s(?:des?|du|dans|sur|aux?|pour|car|et|qui|que|je|de la|à|en|partout)\s", re.I)
_COMMUNS = set("bouton couleur couleurs texte page option options ligne lignes module fonction partie phrase message messages truc".split())
TRACES_MAX = 12


def nu(texte: str) -> str:
    """Sans majuscules ni accents : « météo » et « module_meteo » parlent de la même chose."""
    return "".join(x for x in unicodedata.normalize("NFD", (texte or "").lower()) if not unicodedata.combining(x))


def enleves(demande: str) -> list:
    """Les mots de ce que l'auteur veut voir disparaître, sans accent : « enlève les blagues, … » -> [« blague »]."""
    mots = []
    for m in _ENLEVER.finditer(demande or ""):
        for x in re.findall(r"[^\W\d_]{5,}", _FIN.split(m.group(1) + " ")[0].lower()):
            if x not in _COMMUNS:
                mots.append(nu(x[:-1] if x.endswith(("s", "x")) else x))
    return list(dict.fromkeys(mots))


def traces(demande: str, fichiers) -> list:
    """[(fichier, numéro, ligne)] où le mot est encore écrit. Écrit partout : c'est un mot courant du projet, pas une trace."""
    mots = enleves(demande)
    if not mots:
        return []
    trouves = {m: [] for m in mots}
    for nom, texte in fichiers:
        for m in mots:
            if m in nu(nom.rsplit("/", 1)[-1]):                       # son propre fichier : il ne sert plus si personne ne l'appelle
                continue
            trouves[m] += [(nom, n, l.strip()[:200]) for n, l in enumerate(texte.split("\n"), 1) if m in nu(l)]
    return list(dict.fromkeys(x for l in trouves.values() if len(l) <= TRACES_MAX for x in l))


def regrette(remarque: str, demande: str) -> bool:
    """Une IA qui relit s'étonne que ce que l'auteur fait enlever n'existe plus. L'écouter le faisait remettre."""
    bas = nu(remarque)
    return any(m in bas for m in enleves(demande)) and bool(re.search(r"\bplus\b|supprim|retir|enlev|manqu|absent|disparu", bas))


def depassee(erreur: str, demande: str) -> bool:
    """Une vérification se sert de ce que l'auteur fait enlever, et plante parce que ce n'est plus là : c'est la preuve que c'est enlevé, pas un défaut.
    L'écouter faisait remettre ce qui venait d'être retiré comme il faut."""
    m = re.match(r"(\w*(?:Error|Exception|NotFound\w*)) ?: ?([^\n]*)", erreur or "")
    return bool(m and m.group(1) != "AssertionError" and any(x in nu(m.group(2)) for x in enleves(demande)))


def actions_traces(lignes, fichiers: dict) -> str:
    """Les retraits tout prêts pour les traces simples : une ligne entière d'une liste ou d'un réglage. Une petite IA écrivait « ACTION: retirer la ligne… »."""
    sortie = []
    for nom, n, _ in lignes:
        l = (fichiers.get(nom, "").split("\n") + [""] * n)[n - 1]
        if re.fullmatch(r"""\s*["'][^"']+["']\s*:\s*[^\[{(]+,\s*""", l) and fichiers[nom].count(l) == 1:
            sortie.append(f"ACTION: remplacer {nom}\n<<<<<<< AVANT\n{l}\n=======\n>>>>>>> APRES")
    return "\n".join(sortie[:6])
