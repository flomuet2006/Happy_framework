"""
H.A.P.P.Y. -- HAPPY-DEV : CONNAÎTRE LE PROJET AVANT D'Y TOUCHER
==============================================================
Une IA gratuite découvre le projet à chaque demande : elle cherche longtemps, puis code sans avoir vu ce qui l'entoure. Ici, le programme
lui donne d'un coup ce qu'un développeur de la maison sait déjà. Tout est relu dans le code à chaque fois, donc toujours juste :

    carte       chaque fichier avec son rôle (la première phrase de sa description)
    dossier     les fichiers utiles à la demande, ouverts, et les lignes des autres fichiers qui s'en servent
    guide       pour HAPPY : ce qui va ensemble et les pièges, sujet par sujet
    recette     le dernier travail réussi qui ressemble à la demande, avec ce qu'il avait changé
    lire_plan   le plan que l'IA écrit avant de coder ; il lui est rappelé jusqu'au bout

Ce fichier ne fait que du texte : il n'appelle aucune IA et n'écrit rien.
"""
import re

ROLE_MAX, OUVERTS_MAX, RECETTES_MAX, RECETTE_MAX, PLAN_MAX = 110, 6, 30, 5000, 2500

DIAGNOSTIC = """Un autre développeur est bloqué. Tu ne codes pas : tu trouves pourquoi. Lis la demande, les fichiers, ce qu'il a essayé et ce qui échoue encore. \
Réponds en trois parties courtes :
CAUSE : la vraie raison de l'échec, avec le fichier et la ligne. Regarde surtout ce qu'il n'a pas vu : une donnée lue ailleurs, une place qui manque, un cas oublié, deux demandes qui se gênent.
MÉTHODE : ce qu'il faut faire à la place, étape par étape, avec les vrais noms.
QUESTION : seulement si l'auteur doit trancher un vrai choix, une question courte en français simple ; sinon écris NON."""

PLAN_DEMANDE = """Avant de modifier, écris ton plan, puis tes actions dans la même réponse :
PLAN:
- Aujourd'hui : comment ça marche, avec les vrais noms (qui garde la donnée, qui la lit, qui la montre)
- Le trajet : suis CHAQUE élément demandé jusqu'à l'endroit où l'auteur le verra ou l'entendra, et compte : combien il en demande, combien le code peut en montrer
- Ce qui coince : pas assez de places (un élément rangé dans un champ qui ne se voit pas est perdu), un format, une liste de noms permis, un ancien cas ; « rien » si tout va
- Je change : chaque fichier, et quoi dedans, y compris ceux qui lisent la donnée, les réglages, l'aide et les traductions
- Preuve : pour chaque point, ce qu'on doit voir ou obtenir
Si le code montre que l'auteur se trompe (ce qu'il décrit n'existe pas, ou c'est déjà comme il veut), ne modifie rien : « ACTION: question ce que tu as vu, et ce qu'il veut ? | première réponse | deuxième réponse »."""


# ================================================================ la carte
def role(nom: str, texte: str) -> str:
    """À quoi sert ce fichier, d'après sa propre description."""
    if nom.endswith((".py", ".pyw")):
        m = re.match(r"(?:\s*#[^\n]*\n)*\s*[rRuU]?(\"\"\"|''')(.*?)\1", texte, re.S)
        lignes = m.group(2).split("\n") if m else [l.lstrip("# ") for l in texte.split("\n")[:3] if l.startswith("#")]
    elif nom.endswith((".js", ".mjs", ".ts", ".css")):
        m = re.match(r"\s*/\*+(.*?)\*/", texte, re.S)
        lignes = m.group(1).split("\n") if m else [l.strip()[2:] for l in texte.split("\n")[:3] if l.strip().startswith("//")]
    elif nom.endswith((".html", ".htm")):
        m = re.search(r"<title>(.*?)</title>", texte, re.S | re.I)
        lignes = [m.group(1)] if m else []
    else:
        lignes = []
    for l in lignes:
        l = re.sub(r"^H\.A\.P\.P\.Y\.\s*(?:REBIRTH)?\s*[\d.]*\s*(?:--|—|-)?\s*", "", l.strip(" *#=-\t")).strip()
        if len(l) > 5:
            return l if len(l) <= ROLE_MAX else l[:ROLE_MAX].rsplit(" ", 1)[0] + "…"
    return ""


def carte(roles: dict, place: int, devant=()) -> str:
    """« fichier : son rôle », les plus utiles d'abord. Quand la place manque, les derniers n'ont plus que leur nom."""
    noms = [n for n in devant if n in roles] + sorted(n for n in roles if n not in devant)
    longues = [f"{n} : {roles[n]}" if roles[n] else n for n in noms]
    reste = place - sum(len(n) + 1 for n in noms)
    if reste < 0:
        texte = "\n".join(noms)
        return texte[:place].rsplit("\n", 1)[0] + "\n… (utilise lister)"
    sortie = []
    for n, l in zip(noms, longues):
        reste -= len(l) - len(n)
        sortie.append(l if reste >= 0 else n)
    return "\n".join(sortie)


# ================================================================ les fichiers ouverts
def lire_ouvrir(reponse: str, noms) -> list:
    """Les fichiers que l'IA veut voir avant de coder. Seulement des fichiers qui existent."""
    par_nom, sortie = {n.lower(): n for n in noms}, []
    for n in noms:
        par_nom.setdefault(n.rsplit("/", 1)[-1].lower(), n)
    for l in re.findall(r"^\W*OUVRIR\s*:\s*(.+)$", str(reponse or ""), re.M | re.I):
        for x in re.split(r"[,;\s]+", l):
            n = par_nom.get(x.strip("`'\"«».*").lower())
            if n and n not in sortie:
                sortie.append(n)
    return sortie[:OUVERTS_MAX]


def _noms_definis(nom: str, texte: str) -> set:
    if nom.endswith(".py"):
        return {a or b for a, b in re.findall(r"^(?:async\s+)?(?:def|class)\s+([A-Za-z]\w{3,})|^([A-Z][A-Z_]{3,})\s*=", texte, re.M)}
    donnes = re.findall(r"^\s*(?:racine|window|globalThis)\.(\w{4,})\s*=|^export\s+(?:async\s+)?(?:function\*?|class|const|let)\s+(\w{4,})", texte, re.M)
    if donnes:                                                           # le fichier dit lui-même ce que les autres peuvent utiliser
        return {a or b for a, b in donnes}
    return set(re.findall(r"^(?:async\s+)?(?:function\*?|class|const|let|var)\s+([A-Za-z]\w{3,})", texte, re.M))


def usages(ouverts: dict, fichiers, combien: int = 30) -> list:
    """Les lignes des AUTRES fichiers qui se servent de ce que définissent les fichiers ouverts : [(fichier, numéro, ligne)]."""
    noms = {}
    for n, t in ouverts.items():
        base = n.rsplit("/", 1)[-1].rsplit(".", 1)[0]
        definis = _noms_definis(n, t)
        if n.endswith(".py"):                                            # « module.nom » : un nom courant ne suffit pas
            noms[n] = re.compile(rf"\b{re.escape(base)}\.\w+|\bimport\s+{re.escape(base)}\b|[\"']{re.escape(base)}[\"']")
        elif definis:
            noms[n] = re.compile(r"\b(?:" + "|".join(map(re.escape, sorted(definis)[:60])) + r")\b")
    par_source = {n: [] for n in noms}
    for nom, texte in fichiers if noms else ():
        for source, motif in noms.items():
            if nom == source or nom in ouverts or len(par_source[source]) >= combien or not motif.search(texte):
                continue
            if source.endswith(".js") and not nom.endswith((".js", ".html")):
                continue
            par_source[source] += [(nom, k, l.strip()[:160]) for k, l in enumerate(texte.split("\n"), 1) if motif.search(l)][:4]
    sortie, part = [], max(4, combien // max(1, len(noms)))
    for v in par_source.values():
        sortie += v[:part]
    return sorted(dict.fromkeys(sortie))[:combien]


def montrer(nom: str, texte: str, reperes, place: int) -> str:
    """Le fichier numéroté : en entier s'il tient, sinon son début et les passages autour des repères."""
    lignes = texte.split("\n")
    entier = "\n".join(f"{k}| {l[:400]}" for k, l in enumerate(lignes, 1))
    if len(entier) <= place:
        return f"=== {nom} (en entier, {len(lignes)} lignes)\n{entier}"
    gardees, total = set(), 0
    for autour in (6, 14, 30):                                           # d'abord un peu partout, puis plus large tant qu'il y a de la place
        for r in reperes:
            for k in range(max(1, r - autour), min(len(lignes), r + 2 * autour) + 1):
                if k not in gardees and total + len(lignes[k - 1][:400]) + 7 < place:
                    gardees.add(k)
                    total += len(lignes[k - 1][:400]) + 7
    if not gardees:
        return ""
    bloc, avant = [f"=== {nom} (passages, {len(lignes)} lignes en tout : « lire » donne le reste)"], 0
    for k in sorted(gardees):
        if k != avant + 1:
            bloc.append("…")
        bloc.append(f"{k}| {lignes[k - 1][:400]}")
        avant = k
    return "\n".join(bloc)


def dossier(choisis: list, reperes: dict, lire, fichiers, place: int) -> str:
    """Tout ce qu'il faut avoir sous les yeux. `choisis` : du plus utile au moins utile. `lire(nom)` rend le texte actuel, ou None."""
    sortie, ouverts, reste = [], {}, int(place * 0.88)
    for k, n in enumerate(choisis):
        texte = lire(n)
        if texte is None:
            continue
        part = reste if k == len(choisis) - 1 else max(reste // 2, 3000)
        vu = montrer(n, texte, reperes.get(n) or [], min(part, reste))
        if vu:
            sortie.append(vu)
            ouverts[n] = texte
            reste -= len(vu)
        if reste < 1500:
            break
    if not sortie:
        return ""
    cites, texte = [], ""
    for nom, k, l in usages(ouverts, fichiers):
        cites.append(f"{nom}:{k}: {l}")
    if cites:
        texte = "\n\nQUI S'EN SERT DANS LES AUTRES FICHIERS (à adapter si tu changes ce qu'ils lisent)\n" + "\n".join(cites)[:max(1200, int(place * 0.12) + max(0, reste))]
    return ("FICHIERS OUVERTS POUR TOI, TELS QU'ILS SONT MAINTENANT (avec tes modifications : ne les relis pas, agis directement)\n" + "\n\n".join(sortie) + texte)


# ================================================================ le plan, les questions, le déblocage
def lire_plan(dit: str) -> str:
    m = re.search(r"^\W*PLAN\W*:?\W*\n(.+)", dit or "", re.S | re.M | re.I)
    if not m:
        return ""
    lignes = []
    for l in m.group(1).split("\n"):
        if not l.strip() and lignes and len(lignes) > 3:
            break
        if l.strip():
            lignes.append(l.rstrip())
    texte = "\n".join(lignes)[:PLAN_MAX]
    return texte if len(texte) > 40 else ""


def lire_question(arg: str) -> tuple:
    """« Quelle couleur ? | Rouge | Bleu » -> (question, choix)."""
    morceaux = [x.strip(" -*\t") for x in re.split(r"\s*\|\s*|\n\s*[-*]\s+", arg or "") if x.strip(" -*\t")]
    if len(morceaux) < 3:
        return (arg or "").strip(), []
    return morceaux[0], list(dict.fromkeys(x[:140] for x in morceaux[1:5]))


def lire_diagnostic(reponse: str) -> tuple:
    """(cause et méthode, question pour l'auteur ou "")."""
    t = str(reponse or "").strip()
    m = re.search(r"^\W*QUESTION\W*:\W*(.+)", t, re.S | re.M | re.I)
    question = m.group(1).strip().split("\n")[0].strip("* ") if m else ""
    corps = (t[:m.start()] if m else t).strip()
    return corps[:4000], question if len(question) > 12 and "?" in question and not re.match(r"NON\b", question, re.I) else ""


# ================================================================ les recettes
_VIDES = set("avec dans pour cette comme mais plus sont faire fais veux nouveau nouvelle ajoute ajouter mettre peut quand aussi toujours projet elle sans doit être moi".split())


def _mots(t: str) -> set:
    return {m[:-1] if m.endswith("s") else m for m in re.findall(r"[^\W\d_]{4,}", (t or "").lower()) if m not in _VIDES}


def nouvelle_recette(demande: str, points: list, diff: str, date: float) -> dict:
    return {"demande": " ".join(demande.split())[:400], "points": [p[:160] for p in points][:12], "diff": diff[:RECETTE_MAX], "fichiers": re.findall(r"^### (\S+)", diff, re.M)[:20], "date": date}


def ajouter_recette(recettes: list, neuve: dict) -> list:
    return [r for r in recettes if r["demande"] != neuve["demande"]][-(RECETTES_MAX - 1):] + [neuve]


def choisir_recette(recettes: list, demande: str):
    """Le travail réussi le plus proche, ou None si rien ne ressemble vraiment."""
    m, meilleure = _mots(demande), (0.0, None)
    for r in recettes:
        autres = _mots(r["demande"] + " " + " ".join(r["points"]))
        note = len(m & autres) / max(3, min(len(m), len(autres)))
        if note >= meilleure[0]:
            meilleure = (note, r)
    return meilleure[1] if meilleure[0] >= 0.3 else None


def dire_recette(r: dict, place: int) -> str:
    return ("UN TRAVAIL DÉJÀ RÉUSSI SUR CE PROJET, QUI RESSEMBLE (il montre où l'on touche ; vérifie que sa forme suffit pour la demande d'aujourd'hui)\n"
            f"Demande : {r['demande']}\nCe qui avait changé :\n{r['diff'][:max(800, place)]}")


# ================================================================ le guide de HAPPY
# (mots de la demande, ce qu'il faut savoir). Écrit à la main, vérifié par t_dev_savoir : chaque fichier et chaque nom cité doit exister.
GUIDE_HAPPY = [
    ("thème thèmes couleur couleurs palette teinte tricolore clair sombre",
     "Les thèmes : web/palette.js. Un thème de NOUVEAUX a accent (boutons, titres), second (devient --gold, et --amber mélangé) et fond (toujours assombri par fondSombre, "
     "donc un fond clair ne se verra pas). Il n'y a donc que DEUX couleurs vives. Pour trois couleurs visibles : ajoute un champ facultatif au thème, passe-le à `deriver`, "
     "et donne-le à --amber et à --soft ; sans ce champ, le calcul reste le même. `palette()` appelle `deriver` à trois endroits. Un thème se déclare aussi dans THEMES_PRETS "
     "(happy_serveur.py), sinon le choix n'est pas enregistré. Son libellé se traduit. Le mode clair recalcule tout dans `versionClaire`. On le voit dans Réglages, section Couleurs (web/index.html, id rg-couleurs)."),
    ("réglage réglages option paramètre paramètres activer couper désactiver",
     "Un réglage : sa valeur vit dans core.CONFIG, avec sa valeur par défaut posée par `core.CONFIG.setdefault(...)` dans `enregistrer(core)` du module, et `core.sauvegarder_config()` après "
     "un changement. À l'écran, c'est une section <details class=\"rg-pli\"> de web/index.html, avec des mots de recherche dans data-mots. web/reglages.js s'occupe seulement d'ouvrir et de chercher les sections ; "
     "les boutons sont branchés dans web/app.js ou dans le fichier de la fonction. Côté Python, la page appelle une adresse /api/… de happy_serveur.py."),
    ("module fonction commande phrase voix dire comprendre répond réponse question",
     "Une nouvelle capacité : son propre fichier happy_nom.py avec `enregistrer(core)`, qui ajoute le module à core.MODULES et, pour répondre sans IA à une phrase, une fonction à core.INTERCEPTEURS_QUESTION "
     "(elle rend le texte à dire, ou None ; elle n'appelle pas parler, sinon HAPPY le dirait deux fois). Exemple court à suivre : happy_devoirs.py. Il se branche dans happy.py avec `_brancher` et une fonction `_importer_…` de happy_conversation.py, et s'ajoute à build_web.bat (deux endroits) et à "
     "HappyWeb.spec. Un outil appelé par l'IA s'ajoute à core.TOOLS et core.OUTILS_DISPONIBLES ; son niveau de risque est dans happy_registre.py, qui est protégé : dis à l'auteur la ligne à y ajouter."),
    ("page onglet menu bouton interface écran fenêtre affichage",
     "L'interface : web/index.html contient toutes les pages (<section class=\"page\" id=\"p-…\">) et le menu (data-page). web/coque.js fait la présentation générale, web/app.js les échanges avec le serveur, "
     "un fichier par fonction ensuite. Les couleurs viennent toujours des variables --accent, --gold, --text, --card… jamais d'une couleur écrite en dur, sinon le mode clair devient illisible. Pas de script ni de style venu d'Internet : "
     "la page l'interdit (test t_csp_page). L'état doit se lire aussi sur une petite fenêtre."),
    ("texte traduction langue anglais espagnol allemand japonais mot message",
     "Les textes : écrits en français dans le code, traduits dans web/langues/en.json, es.json, de.json et ja.json avec « ACTION: traduire ». Une phrase avec un nombre garde le même texte autour. Le test t_langue liste ce qui manque : ne lis pas ces fichiers, ils sont énormes."),
    ("hologramme modèle pièce atelier main geste scène noyau",
     "La 3D : web/hologramme.js (l'atelier), web/holo-*.js (modèles, gestes, scène), web/noyau3d.js (le noyau), happy_modeles3d.py et happy_forge.py (chercher et fabriquer). Tout ce qui est créé doit être libéré (dispose), et un "
     "changement doit rester léger : le PC de l'auteur est modeste, et le mode Économie coupe les animations."),
    ("voix parler écouter micro entendre réveil",
     "La voix : happy_ecoute.py (entendre), happy_voix.py (parler), happy_pocket.py et happy_kokoro.py (les voix). La conversation passe ensuite par happy_conversation.py."),
    ("agent agents équipe plan mission routine automatisation",
     "Les agents : happy_agent.py (plans validés par l'auteur), happy_routines.py (à heure fixe), web/equipe-scene.js (la salle en 3D). Une action risquée attend toujours le « oui » de l'auteur."),
    ("donnée données fichier sauvegarde enregistrer mémoire souvenir",
     "Les données : toujours par happy_disque (lire_json, ecrire_json), qui écrit d'un coup et garde l'ancien fichier s'il est abîmé. Elles vivent dans le dossier .happy de l'utilisateur, jamais dans le projet. Un ancien fichier doit toujours se relire après ton changement."),
    ("ia modèle service clé quota gemini mistral groq",
     "Les IA : happy_ia.py et happy_passerelle.py (services gratuits, bascule quand l'un refuse), happy_local.py (sur le PC). La page est web/passerelle.js. N'écris jamais une clé dans le code."),
]
GUIDE_TOUJOURS = ("Pièges de tous les jours : une nouveauté se déclare souvent à plusieurs endroits (la liste, les noms permis, le menu, les traductions) ; une ancienne donnée doit toujours marcher ; "
                  "Windows écrit les fichiers en « utf-8 » seulement si on le demande ; un test qui échoue montre presque toujours un vrai oubli.")


def _sujets(demande: str, sujets, combien: int) -> list:
    m = _mots(demande)
    notes = sorted(((len(m & {x[:-1] if x.endswith("s") else x for x in mots.split()}), -k) for k, (mots, _) in enumerate(sujets)), reverse=True)
    return [sujets[-k][1] for note, k in notes[:combien] if note]


def guide(demande: str, sujets=GUIDE_HAPPY, combien: int = 3) -> str:
    return "\n".join("- " + x for x in _sujets(demande, sujets, combien) + [GUIDE_TOUJOURS])


def guide_fichiers(demande: str, sujets=GUIDE_HAPPY) -> tuple:
    """(les premiers fichiers que cite le guide sur ce sujet, les noms à y chercher)."""
    texte = " ".join(_sujets(demande, sujets, 1))
    fichiers = list(dict.fromkeys(re.findall(r"\b(?:web/[\w./-]+\.(?:js|html)\b|happy\w*\.py)", texte)))
    return [f for f in fichiers if f != "happy_nom.py"][:3], re.findall(r"\b[A-Z][A-Z_]{5,}\b|(?<=`)\w{5,}(?=[`(])|\brg-[a-z]{5,}\b", texte)
