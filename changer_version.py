"""
HAPPY -- CHANGER LE NUMÉRO DE VERSION (lance-le : python changer_version.py)

    python changer_version.py                       # te demande la nouvelle version (ex. 7.6)
    python changer_version.py 7.6                   # directement
    python changer_version.py 7.6 --titre "Nouveau thème"   # + titre de la section du journal
    python changer_version.py 7.6 --notes description.md    # ta propre description (sinon : générée toute seule)
    python changer_version.py 7.6 --manuel                  # tu écris la description à la main
    python changer_version.py 7.6 --base ..\\HAPPY_7.5.zip    # compare avec ce zip précis
    python changer_version.py --enregistrer                 # garde une photo des sources actuelles (point de départ)
    python changer_version.py 7.6 --oui             # sans confirmation
    python changer_version.py 7.6 --simuler         # montre ce qui changerait, sans rien écrire
    python changer_version.py 7.6 --sans-build --publier   # l'installeur est déjà compilé : on publie directement

Ce qu'il met à jour (un seul endroit à retenir : celui-ci) :
    1. happy.py          : VERSION_JARVIS = "7.6.0"
    2. happy_web.iss     : la version par défaut de l'installeur
    3. README.md         : le titre « H.A.P.P.Y. 7.6 » et la ligne « Version 7.6. »
    4. CHANGELOG.md      : le titre « # HAPPY 7.6 » + ajoute une section « ## 7.6 · ... » en haut (si absente),
                           c'est ELLE qui devient la description de la Release GitHub (publier_github.py la copie telle quelle).
                           Elle est GÉNÉRÉE TOUTE SEULE : le script compare les sources de la version précédente
                           (photo gardée après chaque publication, ou ..\\HAPPY_<version>.zip de verifier_publication.py)
                           avec celles d'aujourd'hui : nouveaux modules, fonctions, textes d'interface, tests, retraits...

Si installateur\\Happy-Setup.exe est DÉJÀ compilé (plus récent que happy.py), il ne relance pas le build : il passe
directement à la publication. Si tu as compilé AVANT de changer le numéro, l'installeur contient l'ancien numéro : il faut
alors recompiler (le script te le dit). Astuce : mets le bon numéro AVANT de compiler, ou relance ce script avec le même
numéro après coup (« Déjà en 7.6.0 ») pour ne mettre à jour que le README/journal et publier.

Puis il te propose d'enchaîner, sans quitter ce fichier :
    5. build_exe.bat       (ton build habituel : .venv + modules, puis build_web.bat -> installateur\\Happy-Setup.exe)
    6. publier_github.py   (publie la Release sur GitHub ; il te redemande ton « o » avant d'envoyer)
    python changer_version.py 7.6 --tout    # change + build + publie, d'une traite
"""
import argparse
import ast
import html
import os
import re
import subprocess
import sys
import zipfile
from collections import Counter

ICI = os.path.dirname(os.path.abspath(__file__))
HAPPY = os.path.join(ICI, "happy.py")
ISS = os.path.join(ICI, "happy_web.iss")
README = os.path.join(ICI, "README.md")
CHANGELOG = os.path.join(ICI, "CHANGELOG.md")

MARQUEUR = "À compléter"          # tant que ce texte est dans la section, la publication est refusée
RE_VERSION_PY = re.compile(r'^(VERSION_JARVIS\s*=\s*")([^"]+)(")', re.M)
RE_VERSION_ISS = re.compile(r'^(\s*#define AppVersion\s+")([^"]+)(")', re.M)
RE_TITRE_README = re.compile(r"^(# H\.A\.P\.P\.Y\.\s+)(\d+(?:\.\d+)*)", re.M)
RE_TITRE_CHANGELOG = re.compile(r"^(# HAPPY\s+)(\d+(?:\.\d+)*)", re.M)
RE_LIGNE_README = re.compile(r"(\*\*Version\s+)(\d+(?:\.\d+)*)(\.\*\*)")


def lire(chemin: str) -> str:
    with open(chemin, encoding="utf-8", newline="") as f:      # newline="" : garde les fins de ligne d'origine
        return f.read()


def ecrire(chemin: str, texte: str) -> None:
    with open(chemin, "w", encoding="utf-8", newline="") as f:
        f.write(texte)


def normaliser(saisie: str) -> str:
    """'7.6' -> '7.6.0' ; '7.6.1' reste '7.6.1' (le 3e chiffre = un correctif)."""
    s = saisie.strip().lower().lstrip("v")
    if not re.fullmatch(r"\d+\.\d+(\.\d+)?", s):
        raise SystemExit(f"[ERREUR] « {saisie} » n'est pas un numéro valide. Exemples : 7.6   ou   7.6.1")
    return s if s.count(".") == 2 else s + ".0"


def affichee(v: str) -> str:
    return ".".join(v.split(".")[:2])


def en_tuple(v: str) -> tuple:
    return tuple(int(x) for x in v.split("."))


def version_actuelle() -> str:
    m = RE_VERSION_PY.search(lire(HAPPY))
    if not m:
        raise SystemExit("[ERREUR] VERSION_JARVIS introuvable dans happy.py.")
    return m.group(2)


def section_changelog(texte: str, nouvelle: str, titre: str, notes: str = "", forcer: bool = False) -> str:
    """Insère « ## X.Y · titre » avant la première section « ## ... ».
    Si la section existe déjà : elle est gardée telle quelle, sauf si `forcer` (alors elle est remplacée)."""
    v = affichee(nouvelle)
    existe = re.search(rf"^## {re.escape(v)}\b.*?(?=^## |\Z)", texte, re.M | re.S)
    if existe and not forcer:
        return texte
    eol = "\r\n" if "\r\n" in texte else "\n"
    corps = "\n".join(notes.strip().splitlines()).replace("\n", eol) if notes.strip() else \
        f"- {MARQUEUR} : décris ici ce qui change dans cette version."
    bloc = f"## {v} · {titre}{eol}{eol}{corps}{eol}{eol}"
    if existe:
        return texte[:existe.start()] + bloc + texte[existe.end():]
    m = re.search(r"^## ", texte, re.M)
    return texte[:m.start()] + bloc + texte[m.start():] if m else texte.rstrip() + eol + eol + bloc


def preparer(nouvelle: str, titre: str, notes: str = "", forcer: bool = False) -> list:
    """Retourne [(fichier, ancien_texte, nouveau_texte, résumé)] pour chaque fichier qui change."""
    changements = []

    def ajouter(chemin, nouveau, resume):
        ancien = lire(chemin)
        if nouveau != ancien:
            changements.append((chemin, ancien, nouveau, resume))

    # 1. happy.py
    texte = lire(HAPPY)
    if not RE_VERSION_PY.search(texte):
        raise SystemExit("[ERREUR] VERSION_JARVIS introuvable dans happy.py.")
    ajouter(HAPPY, RE_VERSION_PY.sub(lambda m: m.group(1) + nouvelle + m.group(3), texte, count=1),
            f'VERSION_JARVIS = "{nouvelle}"')

    # 2. happy_web.iss
    if os.path.isfile(ISS):
        texte = lire(ISS)
        if RE_VERSION_ISS.search(texte):
            ajouter(ISS, RE_VERSION_ISS.sub(lambda m: m.group(1) + nouvelle + m.group(3), texte, count=1),
                    f'AppVersion par défaut = "{nouvelle}"')
        else:
            print("  [!] happy_web.iss : ligne « #define AppVersion » introuvable, ignoré.")

    # 3. README.md
    if os.path.isfile(README):
        v = affichee(nouvelle)
        texte = lire(README)
        texte = RE_TITRE_README.sub(lambda m: m.group(1) + v, texte, count=1)
        texte = RE_LIGNE_README.sub(lambda m: m.group(1) + v + m.group(3), texte, count=1)
        ajouter(README, texte, f"titre et ligne « Version {v}. »")

    # 4. CHANGELOG.md
    if os.path.isfile(CHANGELOG):
        texte = section_changelog(lire(CHANGELOG), nouvelle, titre, notes, forcer)
        texte = RE_TITRE_CHANGELOG.sub(lambda m: m.group(1) + affichee(nouvelle), texte, count=1)
        ajouter(CHANGELOG, texte,
                f"nouvelle section « ## {affichee(nouvelle)} »")
    else:
        print("  [!] CHANGELOG.md introuvable : les notes de la Release seront « HAPPY X.Y » tout court.")
    return changements


# ======================================================================================================
#  DESCRIPTION AUTOMATIQUE : compare les sources de la version précédente à celles d'aujourd'hui
# ======================================================================================================
PUBLICATIONS = os.path.join(ICI, ".publications")        # photos des sources, une par version publiée
EXT_CODE = {".py", ".pyw", ".js", ".css", ".html"}
EXT_TEXTE = EXT_CODE | {".md", ".txt", ".json", ".iss", ".spec", ".bat", ".webmanifest"}
DOSSIERS_IGNORES = {".git", ".venv", "venv", "build", "dist", "installateur", "__pycache__", "node_modules", ".idea",
                    ".vscode", ".publications", "vendor", "attendu", "donnees", "captures", "Notes de cours", "voix",
                    "Hologrammes", "anciennes_notes"}
OUTILS = {"publier_github.py", "publier_tout.py", "publier_tout.bat", "publier_windows.py", "verifier_publication.py", "changer_version.py", "lire_version.py", "CHANGELOG.md",
          "README.md", "happy_web.iss", "HappyWeb.spec", "00_REPERAGE_FICHIERS.txt", "LISEZ_MOI.txt"}
TAILLE_MAX = 600_000
MOTS_MAJ = ("API", "IA", "HAPPY", "PC", "MCP", "TTS", "GPU", "DPAPI", "SMS", "OAuth", "JSON", "HTML", "URL", "UI", "WhatsApp")


def _garder(rel: str) -> bool:
    parties = rel.split("/")
    if any(p in DOSSIERS_IGNORES or p.startswith(("home_", "jarvis_test_")) for p in parties[:-1]):
        return False
    return os.path.splitext(parties[-1])[1].lower() in EXT_TEXTE


def sources_dossier(racine: str) -> dict:
    """{chemin relatif: texte} de tous les fichiers texte du projet (sans venv, build, vendor, etc.)."""
    res = {}
    for dossier, sous, fichiers in os.walk(racine):
        sous[:] = [d for d in sous if d not in DOSSIERS_IGNORES and not d.startswith(("home_", "jarvis_test_"))]
        for f in fichiers:
            chemin = os.path.join(dossier, f)
            rel = os.path.relpath(chemin, racine).replace("\\", "/")
            if _garder(rel) and os.path.getsize(chemin) <= TAILLE_MAX:
                with open(chemin, encoding="utf-8", errors="replace", newline="") as fh:
                    res[rel] = fh.read().replace("\r\n", "\n")
    return res


def sources_zip(chemin: str) -> dict:
    """Même chose depuis un zip (HAPPY_7.5.zip de verifier_publication.py, ou une photo de .publications)."""
    res = {}
    with zipfile.ZipFile(chemin) as z:
        noms = [n for n in z.namelist() if not n.endswith("/")]
        racine = ""
        premiers = {n.split("/")[0] for n in noms}
        if len(premiers) == 1 and all("/" in n for n in noms):
            racine = premiers.pop() + "/"
        for n in noms:
            rel = n[len(racine):]
            info = z.getinfo(n)
            if rel and _garder(rel) and info.file_size <= TAILLE_MAX:
                res[rel] = z.read(n).decode("utf-8", errors="replace").replace("\r\n", "\n")
    return res


def sauver_snapshot(version: str) -> str:
    """Garde une photo des sources : point de comparaison pour la prochaine description."""
    os.makedirs(PUBLICATIONS, exist_ok=True)
    chemin = os.path.join(PUBLICATIONS, f"sources_{version}.zip")
    with zipfile.ZipFile(chemin, "w", zipfile.ZIP_DEFLATED) as z:
        for rel, texte in sources_dossier(ICI).items():
            z.writestr(rel, texte)
    gi = os.path.join(ICI, ".gitignore")
    if os.path.isfile(gi) and ".publications" not in lire(gi):
        with open(gi, "a", encoding="utf-8", newline="") as f:
            f.write(("" if lire(gi).endswith("\n") else "\n") + ".publications/\n")
    return chemin


def _tuple3(v: str) -> tuple:
    t = tuple(int(x) for x in v.split("."))
    return t + (0,) * (3 - len(t))


def base_precedente(nouvelle: str, explicite: str = ""):
    """(version, chemin, origine) de la version publiée juste avant `nouvelle`, ou None."""
    if explicite:
        return ("?", explicite, "zip donné avec --base")
    cible, trouves = _tuple3(nouvelle), []
    if os.path.isdir(PUBLICATIONS):
        for f in os.listdir(PUBLICATIONS):
            m = re.fullmatch(r"sources_(\d+\.\d+(?:\.\d+)?)\.zip", f)
            if m and _tuple3(m.group(1)) < cible:
                trouves.append((_tuple3(m.group(1)), 1, m.group(1), os.path.join(PUBLICATIONS, f), "photo des sources de la dernière publication"))
    parent = os.path.abspath(os.path.join(ICI, ".."))
    for f in os.listdir(parent) if os.path.isdir(parent) else []:
        m = re.fullmatch(r"HAPPY_(\d+\.\d+(?:\.\d+)?)\.zip", f)
        if m and _tuple3(m.group(1)) < cible:
            trouves.append((_tuple3(m.group(1)), 0, m.group(1), os.path.join(parent, f), f"..\\{f} (verifier_publication.py)"))
    if not trouves:
        return None
    _, _, v, chemin, origine = max(trouves, key=lambda t: (t[0], t[1]))
    return (v, chemin, origine)


# ---------- lecture des modules : titre lisible, phrase de présentation ----------
def _phrase_casse(t: str) -> str:
    tete, sep, queue = t.partition(" (")
    lettres = [c for c in tete if c.isalpha()]
    if lettres and sum(c.isupper() for c in lettres) / len(lettres) > 0.7:
        tete = tete.lower()
        for m in MOTS_MAJ:
            tete = re.sub(rf"\b{m}\b", m, tete, flags=re.I)
    t = tete + sep + queue
    return t[:1].upper() + t[1:]


def libelle_module(rel: str, texte: str) -> tuple:
    """(titre, phrase) du module : depuis sa docstring (py) ou son premier commentaire (js/css/html)."""
    ext = os.path.splitext(rel)[1].lower()
    lignes = []                                     # lignes de la docstring, vides gardées
    if ext in (".py", ".pyw"):
        try:
            doc = ast.get_docstring(ast.parse(texte)) or ""
        except SyntaxError:
            doc = ""
        lignes = [l.strip() for l in doc.splitlines()]
        if not any(lignes) and rel.startswith("tests/"):
            lignes = [l.lstrip("# ").strip() for l in texte.splitlines() if l.startswith("# ") and len(l) > 25][:1]
    else:
        for l in texte.splitlines()[:12]:
            m = re.match(r"^(?://|/\*|<!--)\s*(.+?)\s*(?:\*/|-->)?$", l.strip())
            if m and len(m.group(1)) > 8 and not set(m.group(1)) <= set("=-* "):
                lignes = [m.group(1)]
                break
    lignes = [l for l in lignes]
    while lignes and not lignes[0]:
        lignes.pop(0)
    if not lignes:
        return os.path.basename(rel), ""
    titre = lignes[0]
    paragraphe = []
    for l in lignes[1:]:
        if not l:
            if paragraphe:
                break
            continue
        if set(l) <= set("=-*_ "):
            continue
        paragraphe.append(l)
    phrase = re.split(r"(?<=[.!?])\s", " ".join(paragraphe), maxsplit=1)[0] if paragraphe else ""
    titre = re.sub(r"^(?:H\.A\.P\.P\.Y\.?|HAPPY)\s*\d+(?:\.\d+)*\s*(?:--|—|-|:)\s*", "", titre)
    titre = re.sub(r"^(?:H\.A\.P\.P\.Y\.?|HAPPY)\s*(?:--|—|-|:)\s*", "", titre)
    if len(phrase) > 220:
        phrase = phrase[:220].rsplit(" ", 1)[0].rstrip(" ,;:") + " …"
    return _phrase_casse(titre.rstrip(".")), phrase


def _court(t: str) -> str:
    t = re.split(r"\s\(|\s:\s|,|\.\s", t)[0].strip()
    return t[:60].rstrip(" .,;:-")


# ---------- analyse des lignes ajoutées ----------
def lignes_ajoutees(a: str, b: str) -> tuple:
    """(lignes de b absentes de a, nombre de lignes de a absentes de b)."""
    ca = Counter(a.splitlines())
    ajout = []
    for l in b.splitlines():
        if ca.get(l, 0) > 0:
            ca[l] -= 1
        else:
            ajout.append(l)
    return [l for l in ajout if len(l.strip()) > 1], sum(ca.values())


def _fonctions(rel: str, ajout: list) -> list:
    if rel.endswith((".py", ".pyw")):
        motif = r"\s*(?:async\s+)?def\s+([A-Za-z]\w*)\s*\(|\s*class\s+([A-Za-z]\w*)"
    elif rel.endswith(".js"):
        motif = r"\s*(?:async\s+)?function\s+([A-Za-z][\w$]*)\s*\("
    else:
        return []
    noms = []
    for l in ajout:
        m = re.match(motif, l)
        n = m and next((g for g in m.groups() if g), None)
        if n and n not in noms:
            noms.append(n)
    return noms


def _textes_visibles(ajout: list) -> list:
    res = []
    for l in ajout:
        for m in re.finditer(r"<(h[1-4]|button|summary|label|p|span|option)\b[^>]*>(.*?)</\1>", l):
            t = " ".join(html.unescape(re.sub(r"<[^>]+>", "", m.group(2))).split())
            if len(t) >= 6 and not re.search(r"[{}$]|&&|=>", t) and t not in res:
                res.append(t)
    return res


def _notes_code(ajout: list) -> list:
    res = []
    for l in ajout:
        s = l.strip()
        if s.startswith(("#", "//")) and re.search(r"\b\d+\.\d+(?:\.\d+)?\b", s) and len(s) >= 30:
            t = s.lstrip("#/ ").strip()
            if t not in res and not set(t) <= set("=-* "):
                res.append(t[:200])
    return res


def decrire(ancien: dict, nouveau: dict, v_prec: str, v_nouvelle: str) -> tuple:
    """(titre, corps markdown) : ce qui change entre `ancien` et `nouveau`."""
    neutre = lambda t: re.sub(r'^(VERSION_JARVIS\s*=\s*)"[^"]+"', r'\1"X"', t, flags=re.M)     # le numéro lui-même n'est pas une nouveauté
    ancien = {r: neutre(t) if r == "happy.py" else t for r, t in ancien.items()}
    nouveau = {r: neutre(t) if r == "happy.py" else t for r, t in nouveau.items()}
    ajoutes = sorted(set(nouveau) - set(ancien))
    supprimes = sorted(set(ancien) - set(nouveau))
    modifies = sorted(r for r in nouveau if r in ancien and nouveau[r] != ancien[r])
    total_plus = total_moins = 0
    details = {}
    for r in modifies:
        ajout, moins = lignes_ajoutees(ancien[r], nouveau[r])
        details[r] = (ajout, moins)
        if os.path.splitext(r)[1] in EXT_CODE and r not in OUTILS:
            total_plus += len(ajout)
            total_moins += moins
    est_code = lambda r: os.path.splitext(r)[1].lower() in EXT_CODE and r not in OUTILS and not r.startswith("tests/")
    est_test = lambda r: r.startswith("tests/")
    out = []
    nb = len([r for r in modifies + ajoutes + supprimes if r not in OUTILS])
    out.append(f"Depuis la {affichee(v_prec)} : {nb} fichiers touchés ({len([r for r in ajoutes if r not in OUTILS])} nouveaux, "
               f"{len([r for r in supprimes if r not in OUTILS])} retirés), environ +{total_plus} / −{total_moins} lignes de code.")
    out.append("")

    nouveautes = [r for r in ajoutes if est_code(r) and r.endswith((".py", ".pyw", ".js"))]
    titres_nouveautes = []
    for r in sorted(nouveautes, key=lambda r: -len(nouveau[r]))[:10]:
        titre, phrase = libelle_module(r, nouveau[r])
        titres_nouveautes.append(titre)
        out.append(f"- **Nouveau : {_court(titre)}** : {phrase or titre} (`{r}`)")
    autres_ajoutes = [r for r in ajoutes if est_code(r) and r not in nouveautes]
    if autres_ajoutes:
        out.append("- **Nouveaux fichiers** : " + ", ".join(f"`{r}`" for r in autres_ajoutes[:12]))

    mods_code = sorted((r for r in modifies if est_code(r)), key=lambda r: -(len(details[r][0]) + details[r][1]))
    if mods_code:
        out.append("- **Améliorations** :")
    for r in mods_code[:12]:
        ajout, moins = details[r]
        titre, _ = libelle_module(r, nouveau[r])
        out.append(f"  - **{_court(titre)}** (`{r}`, +{len(ajout)} −{moins})")
        fonc = _fonctions(r, ajout)
        if fonc:
            out.append("    - nouvelles fonctions : " + ", ".join(f"`{n}`" for n in fonc[:8]) + (" …" if len(fonc) > 8 else ""))
        if r.endswith(".html"):
            tv = _textes_visibles(ajout)
            if tv:
                out.append("    - textes et boutons ajoutés : " + ", ".join(f"« {t[:90].strip()} »" for t in tv[:6]))
        for n in _notes_code(ajout)[:3]:
            out.append(f"    - {n}")
    if len(mods_code) > 12:
        out.append(f"  - … et {len(mods_code) - 12} autres fichiers.")

    tests_n = [r for r in ajoutes if est_test(r) and r.endswith(".py")]
    tests_m = [r for r in modifies if est_test(r) and r.endswith(".py")]
    if tests_n or tests_m:
        morceaux = []
        if tests_n:
            morceaux.append(f"{len(tests_n)} nouveau{'x' if len(tests_n) > 1 else ''} (" + ", ".join(f"`{os.path.basename(r)[:-3]}`" for r in tests_n[:8]) + ")")
        if tests_m:
            morceaux.append(f"{len(tests_m)} mis à jour")
        out.append("- **Tests** : " + ", ".join(morceaux) + ".")
    reqs = [r for r in modifies + ajoutes if r.startswith("requirements") and r.endswith(".txt")]
    for r in reqs:
        nouveaux_paquets = [l.strip() for l in lignes_ajoutees(ancien.get(r, ""), nouveau[r])[0] if not l.strip().startswith("#")]
        if nouveaux_paquets:
            out.append(f"- **Dépendances** (`{r}`) : " + ", ".join(f"`{p}`" for p in nouveaux_paquets[:8]) + ".")
    supp_code = [r for r in supprimes if est_code(r) or est_test(r)]
    if supp_code:
        out.append("- **Retiré** : " + ", ".join(f"`{r}`" for r in supp_code[:10]) + ".")
    v = affichee(v_nouvelle)
    out.append(f"- Numéro de version : `{v_nouvelle}` pour les mises à jour et l'installeur ; `{v}` dans l'application.")
    if not (nouveautes or mods_code or tests_n or tests_m or supp_code):
        out.insert(2, "- Petites corrections et ajustements.")
    titre = _court(titres_nouveautes[0]) if titres_nouveautes else "Améliorations et corrections"
    return titre, "\n".join(out)


def section_ecrite(v: str):
    """Texte de la section « ## X.Y » du journal, ou None si elle n'existe pas."""
    if not os.path.isfile(CHANGELOG):
        return None
    m = re.search(rf"^## {re.escape(affichee(v))}\b.*?(?=^## |\Z)", lire(CHANGELOG), re.M | re.S)
    return m.group(0) if m else None


INSTALLEUR = os.path.join(ICI, "installateur", "Happy-Setup.exe")


def etat_installeur() -> str:
    """'absent' | 'ancien' (plus vieux que happy.py : il contient l'ancien numéro) | 'ok'."""
    if not os.path.isfile(INSTALLEUR):
        return "absent"
    return "ok" if os.path.getmtime(INSTALLEUR) >= os.path.getmtime(HAPPY) else "ancien"


def construire() -> bool:
    """Lance build_exe.bat (ton build principal : prépare .venv + modules, puis appelle build_web.bat).

    Le code retour de build_exe.bat n'est pas fiable (il finit par un « pause »), donc on juge le résultat
    sur le fichier : installateur\\Happy-Setup.exe doit exister et être plus récent que happy.py.
    """
    bat = os.path.join(ICI, "build_exe.bat")
    if not os.path.isfile(bat):
        print("  [ERREUR] build_exe.bat introuvable.")
        return False
    if os.name != "nt":
        print("  [!] Le build se lance sous Windows uniquement.")
        return False
    subprocess.run(["cmd", "/c", "build_exe.bat"], cwd=ICI)
    if etat_installeur() != "ok":
        print("  [!] installateur\\Happy-Setup.exe n'a pas été refait par ce build.")
        return False
    return True


def publier() -> int:
    """Lance publier_github.py (importé : même code que si tu le lançais toi-même)."""
    sys.path.insert(0, ICI)
    try:
        import publier_github
    except ImportError:
        print("  [ERREUR] publier_github.py introuvable.")
        return 1
    n = publier_github.notes(publier_github.version())
    print("\n  Description qui sera publiée sur GitHub :\n  " + "-" * 60)
    print("\n".join("  " + ligne for ligne in n.splitlines()))
    print("  " + "-" * 60)
    if MARQUEUR in n:
        print(f"\n  [ERREUR] La description n'est pas écrite (« {MARQUEUR} » est encore dans CHANGELOG.md).")
        print("  Complète la section de cette version dans CHANGELOG.md, puis relance : python publier_github.py")
        return 1
    return publier_github.main([])


def oui(question: str, defaut: bool = False) -> bool:
    r = input(f"\n  {question} ({'O/n' if defaut else 'o/N'}) ").strip().lower()
    return defaut if not r else r in ("o", "oui", "y", "yes")


def main(argv=None) -> int:
    a = argparse.ArgumentParser(description="Change le numéro de version de HAPPY partout.")
    a.add_argument("version", nargs="?", help="nouvelle version, ex. 7.6 (ou 7.6.1 pour un correctif)")
    a.add_argument("--titre", default="", help="titre de la section du journal (CHANGELOG.md)")
    a.add_argument("--manuel", action="store_true", help="écrire la description à la main (pas de génération automatique)")
    a.add_argument("--base", default="", help="zip de la version précédente à comparer (sinon : détecté tout seul)")
    a.add_argument("--enregistrer", action="store_true", help="garder une photo des sources actuelles comme point de départ, puis quitter")
    a.add_argument("--notes", default="", help="fichier texte/markdown : la description détaillée de la version")
    a.add_argument("--oui", action="store_true", help="ne pas demander de confirmation")
    a.add_argument("--simuler", action="store_true", help="afficher les changements sans rien écrire")
    a.add_argument("--build", action="store_true", help="lancer build_exe.bat après le changement")
    a.add_argument("--sans-build", action="store_true", help="installeur déjà compilé : ne pas lancer build_exe.bat")
    a.add_argument("--publier", action="store_true", help="lancer publier_github.py à la fin")
    a.add_argument("--tout", action="store_true", help="changement + build + publication")
    o = a.parse_args(argv)
    if o.tout:
        o.build = o.publier = True

    if o.enregistrer:
        print(f"\n  Photo des sources enregistrée : {sauver_snapshot(version_actuelle())}")
        return 0
    actuelle = version_actuelle()
    print(f"\n  Version actuelle : {actuelle}  (affichée : {affichee(actuelle)})")
    saisie = o.version or input("  Nouvelle version (ex. 7.6) : ")
    nouvelle = normaliser(saisie)

    if nouvelle == actuelle:
        print(f"  Déjà en {nouvelle} : happy.py ne change pas, donc un installeur déjà compilé reste valable.")
    elif en_tuple(nouvelle) < en_tuple(actuelle):
        if not o.oui and input(f"  [!] {nouvelle} est PLUS ANCIENNE que {actuelle}. Continuer ? (o/N) ").strip().lower() not in ("o", "oui"):
            print("  Rien n'a été modifié.")
            return 1

    # --- titre et description : AUTOMATIQUES (comparaison avec la version précédente) ---
    ecrite = section_ecrite(nouvelle)
    redige = bool(ecrite) and MARQUEUR not in ecrite          # une vraie description est déjà dans le journal
    titre, notes, forcer = o.titre, "", False
    if redige and not o.notes:
        print(f"  Le journal contient déjà la description de la « {affichee(nouvelle)} » : je la garde telle quelle.")
    else:
        forcer = True
        if o.notes:
            try:
                notes = lire(o.notes)
            except OSError as e:
                raise SystemExit(f"[ERREUR] Fichier --notes illisible : {e}")
        elif o.manuel:
            if not titre and not o.oui and not o.simuler:
                titre = input("  Titre pour le journal (Entrée = « Nouvelle version ») : ").strip()
            if not o.oui and not o.simuler:
                print("\n  Description (elle devient le texte de la Release GitHub). Colle-la, puis une ligne vide pour finir :")
                lignes = []
                while True:
                    try:
                        l = input("  > ")
                    except EOFError:
                        break
                    if not l.strip():
                        break
                    lignes.append(l)
                notes = "\n".join(lignes)
        else:
            base = base_precedente(nouvelle, o.base)
            ancien = None
            if base:
                try:
                    ancien = sources_zip(base[1])
                except (OSError, zipfile.BadZipFile) as e:
                    print(f"  [!] Impossible de lire {base[1]} : {e}")
            if ancien is not None:
                vprec = base[0] if base[0] != "?" else "précédente"
                titre_auto, notes = decrire(ancien, sources_dossier(ICI), vprec, nouvelle)
                titre = titre or titre_auto
                print(f"  Description générée toute seule en comparant avec la {affichee(vprec)} ({base[2]}).")
            else:
                titre = titre or "Mises à jour et améliorations"
                notes = ("- Mises à jour et améliorations de HAPPY.\n"
                         f"- Numéro de version : `{nouvelle}` pour les mises à jour et l'installeur ; `{affichee(nouvelle)}` dans l'application.")
                print("  [!] Aucune version précédente trouvée pour comparer : description très courte cette fois.")
                print("      Elle sera détaillée dès la prochaine version (une photo des sources est gardée après chaque publication).")
                print("      Pour une description détaillée maintenant : python changer_version.py X.Y --base ..\\HAPPY_<ancienne>.zip")
        if notes.strip():
            print("\n  Description de la version :\n  " + "-" * 60)
            print("\n".join("  " + l for l in notes.splitlines()))
            print("  " + "-" * 60)

    changements = preparer(nouvelle, titre or "Nouvelle version", notes, forcer)
    if changements:
        print(f"\n  {actuelle}  ->  {nouvelle}\n")
        for chemin, _, _, resume in changements:
            print(f"    {os.path.basename(chemin):<16} {resume}")
        if o.simuler:
            print("\n  Simulation : rien n'a été écrit.")
            return 0
        if not o.oui and not oui("Appliquer ?", True):
            print("  Rien n'a été modifié.")
            return 1
        for chemin, _, nouveau, _ in changements:
            ecrire(chemin, nouveau)
        print(f"\n  [OK] HAPPY est en {nouvelle}.")
        if any(c[0] == CHANGELOG for c in changements) and not notes.strip():
            print("  Pense à écrire la description de la version dans CHANGELOG.md : c'est elle qui sera publiée sur GitHub.")
    else:
        print("  Rien à modifier : tout est déjà à jour.")
        if o.simuler:
            return 0

    # --- la suite de la chaîne : build (sauf s'il est déjà fait) puis publication ---
    etat = etat_installeur()
    if o.sans_build:
        faire_build = False
        if etat != "ok":
            print(f"\n  [!] installateur\\Happy-Setup.exe est {'absent' if etat == 'absent' else 'plus vieux que happy.py (il contient l ancien numéro)'} : "
                  "publier_github.py refusera de publier.")
    elif o.build:
        faire_build = True
    elif etat == "ok":
        print("\n  L'installeur est déjà compilé et à jour (plus récent que happy.py) : pas besoin de recompiler.")
        faire_build = False
    elif o.oui:
        faire_build = False
    else:
        if etat == "ancien":
            print("\n  L'installeur existe mais il est plus vieux que happy.py : il contient l'ancien numéro, il faut le recompiler.")
        faire_build = oui("Lancer maintenant build_exe.bat (construit l'exe et l'installeur) ?")

    if faire_build and not construire():
        print("  [!] Build non terminé : publication annulée.")
        return 1
    pret = faire_build or etat == "ok" or o.sans_build
    if o.publier or (not o.oui and pret and oui("Publier sur GitHub maintenant ?", True)):
        code = publier()
        if code == 0:
            chemin = sauver_snapshot(version_actuelle())
            print(f"\n  Photo des sources gardée ({os.path.relpath(chemin, ICI)}) : point de comparaison de la prochaine description.")
        return code
    return 0


if __name__ == "__main__":
    code = main()
    if len(sys.argv) == 1:                      # lancé sans argument (double-clic) : garder la fenêtre ouverte
        try:
            input("\n  Entrée pour fermer...")
        except EOFError:
            pass
    sys.exit(code)
