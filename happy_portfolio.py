"""
H.A.P.P.Y. -- LE PORTFOLIO BTS SIO (mode Atelier) : « fais-moi un portfolio pour mon BTS SIO SLAM »

HAPPY construit TOUT SEUL un site complet, prêt à présenter au jury et à mettre en ligne (GitHub Pages, ou
n'importe quel hébergement de pages statiques) :

    accueil · parcours · le BTS SIO · réalisations (une page par réalisation) · compétences + TABLEAU DE SYNTHÈSE E5
    · veille technologique · contact, plus le tableau de synthèse imprimable seul (A4 paysage, « Imprimer en PDF »)
    et en CSV, et un LISEZMOI avec ce qui reste à compléter.

Comme le studio vidéo, il travaille comme une petite équipe, puis VÉRIFIE dans le code :
    1. RÉDACTEUR : écrit le contenu (présentation, réalisations, veille) à partir de TON profil ;
    2. JURY      : un AUTRE modèle relit comme un jury de BTS SIO (compétences bien justifiées, réalisations
                   crédibles, rien d'inventé) ;
    3. RÉVISION  : le rédacteur corrige (une fois) ;
    4. CONTRÔLES : dans le CODE, pas dans un prompt : les six compétences du bloc 1 couvertes, chaque réalisation
                   rattachée à au moins une compétence, l'option (SLAM/SISR) respectée, longueurs bornées, aucune
                   entreprise, adresse ou lien inventés (ce qui manque est marqué « À compléter », jamais deviné).

Sans IA disponible, il fait quand même le site, avec des réalisations types de l'option marquées « exemple à adapter ».
Le référentiel (les 6 compétences et leurs indicateurs) est écrit ici, dans le code : l'IA ne peut pas le réécrire.
Rien n'est publié : le site est écrit dans Documents/HAPPY/Portfolios ; c'est toi qui le mets en ligne.
"""
import csv
import html
import io
import json
import os
import re
import shutil
import threading
import time
import unicodedata
import zipfile

import happy_disque
from happy_accord import reponse

_core = None
_verrou = threading.Lock()
_etat = {"en_cours": False, "etape": "", "progression": 0.0, "message": "", "dossier": "", "index": "",
         "archive": "", "rapport": None, "t": 0.0}

# ---------------------------------------------------------------- référentiel (BTS SIO, bloc 1, épreuve E5)
COMPETENCES = [
    {"n": 1, "titre": "Gérer le patrimoine informatique", "court": "Patrimoine informatique",
     "indicateurs": ["Recenser et identifier les ressources numériques",
                     "Exploiter des référentiels, normes et standards adoptés par le prestataire informatique",
                     "Mettre en place et vérifier les niveaux d'habilitation associés à un service",
                     "Vérifier les conditions de la continuité d'un service informatique",
                     "Gérer des sauvegardes",
                     "Vérifier le respect des règles d'utilisation des ressources numériques"]},
    {"n": 2, "titre": "Répondre aux incidents et aux demandes d'assistance et d'évolution", "court": "Incidents et assistance",
     "indicateurs": ["Collecter, suivre et orienter des demandes",
                     "Traiter des demandes concernant les services réseau et système, applicatifs",
                     "Traiter des demandes concernant les applications"]},
    {"n": 3, "titre": "Développer la présence en ligne de l'organisation", "court": "Présence en ligne",
     "indicateurs": ["Participer à la valorisation de l'image de l'organisation sur les médias numériques en tenant compte du cadre juridique et des enjeux économiques",
                     "Référencer les services en ligne de l'organisation et mesurer leur visibilité",
                     "Participer à l'évolution d'un site Web exploitant les données de l'organisation"]},
    {"n": 4, "titre": "Travailler en mode projet", "court": "Mode projet",
     "indicateurs": ["Analyser les objectifs et les modalités d'organisation d'un projet",
                     "Planifier les activités",
                     "Évaluer les indicateurs de suivi d'un projet et analyser les écarts"]},
    {"n": 5, "titre": "Mettre à disposition des utilisateurs un service informatique", "court": "Mise à disposition",
     "indicateurs": ["Réaliser les tests d'intégration et d'acceptation d'un service",
                     "Déployer un service",
                     "Accompagner les utilisateurs dans la mise en place d'un service"]},
    {"n": 6, "titre": "Organiser son développement professionnel", "court": "Développement professionnel",
     "indicateurs": ["Mettre en place son environnement d'apprentissage personnel",
                     "Mettre en œuvre des outils et stratégies de veille informationnelle",
                     "Gérer son identité professionnelle",
                     "Développer son projet professionnel"]},
]
NUMEROS = [c["n"] for c in COMPETENCES]

OPTIONS = {
    "SLAM": {"nom": "Solutions logicielles et applications métiers",
             "resume": "conception, développement, test et déploiement d'applications (web, mobiles, logiciels métiers) et de leurs bases de données",
             "epreuve_e6": "Conception et développement d'applications",
             "metiers": ["Développeur d'applications", "Développeur web / full stack", "Analyste programmeur", "Testeur / intégrateur d'applications"]},
    "SISR": {"nom": "Solutions d'infrastructure, systèmes et réseaux",
             "resume": "installation, configuration, sécurisation et supervision des serveurs, réseaux et services d'une organisation",
             "epreuve_e6": "Administration des systèmes et des réseaux",
             "metiers": ["Administrateur systèmes et réseaux", "Technicien d'infrastructure", "Technicien support", "Technicien cybersécurité"]},
}

CADRES = {"formation": "En cours de formation", "perso": "Projet personnel",
          "stage1": "En milieu professionnel, 1re année", "stage2": "En milieu professionnel, 2e année"}
# Les trois parties du tableau de synthèse officiel.
SECTIONS_TABLEAU = [("Réalisations en cours de formation", ("formation", "perso")),
                    ("Réalisations en milieu professionnel en cours de première année", ("stage1",)),
                    ("Réalisations en milieu professionnel en cours de seconde année", ("stage2",))]

A_COMPLETER = "À compléter"

# ---------------------------------------------------------------- profil (ce que TU sais de toi : jamais inventé)
CHAMPS_PROFIL = ("prenom", "nom", "option", "session", "etablissement", "ville", "email", "github", "linkedin",
                 "presentation", "objectif", "projets", "stages", "certifications", "veille_sujet", "couleur",
                 "src_memoire", "src_pc", "src_web", "dossiers", "liens", "cv",
                 "src_recherche", "valides", "src_linkedin", "linkedin_pdf", "telephone", "auto")
PROFIL_DEFAUT = {"prenom": "", "nom": "", "option": "SLAM", "session": "", "etablissement": "", "ville": "",
                 "email": "", "github": "", "linkedin": "", "presentation": "", "objectif": "",
                 "projets": "", "stages": "", "certifications": "", "veille_sujet": "", "couleur": "bleu",
                 "src_memoire": "oui", "src_pc": "", "src_web": "", "dossiers": "", "liens": "", "cv": "",
                 "src_recherche": "", "valides": "", "src_linkedin": "", "linkedin_pdf": "", "telephone": "", "auto": ""}
COULEURS = {"bleu": ("#2563eb", "#7c3aed"), "vert": ("#059669", "#0891b2"), "violet": ("#7c3aed", "#db2777"),
            "orange": ("#ea580c", "#dc2626"), "cyan": ("#0891b2", "#2563eb")}


def _chemin_profil() -> str:
    return os.path.join(_core.DOSSIER_DONNEES, "portfolio.json")


def lire_profil() -> dict:
    p = dict(PROFIL_DEFAUT)
    p.update({k: str(v) for k, v in happy_disque.lire_json(_chemin_profil(), {}, dict).items() if k in CHAMPS_PROFIL and v is not None})
    if not p["prenom"]:
        p["prenom"] = str((_core.CONFIG or {}).get("prenom_utilisateur") or "")
    return p


def nettoyer_profil(brut) -> dict:
    p = dict(PROFIL_DEFAUT)
    if isinstance(brut, dict):
        for k in CHAMPS_PROFIL:
            if brut.get(k) is not None:
                limite = 3000 if k in ("projets", "stages", "presentation", "certifications", "dossiers", "liens", "valides") else \
                    400 if k in ("cv", "linkedin_pdf") else 200
                p[k] = _texte(brut[k], limite, garder_lignes=True)
    p["option"] = "SISR" if p["option"].upper().strip() == "SISR" else "SLAM"
    p["couleur"] = p["couleur"] if p["couleur"] in COULEURS else "bleu"
    for k in ("src_memoire", "src_pc", "src_web", "src_recherche", "src_linkedin"):
        p[k] = "oui" if _oui(p[k]) else ""
    p["email"] = p["email"] if re.fullmatch(r"[^@\s<>\"']+@[^@\s<>\"']+\.[a-zA-Z]{2,}", p["email"]) else ""
    for k in ("github", "linkedin"):
        p[k] = _lien(p[k], k)
    p["telephone"] = _telephone(p["telephone"])
    p["auto"] = p["auto"] if p["auto"] in ("oui", "non") else ""
    m = re.search(r"20\d\d", p["session"])
    p["session"] = m.group(0) if m else ""
    return p


def _telephone(t: str) -> str:
    """Numéro français lisible (06 12 34 56 78 / +33 6 12 34 56 78), sinon ""."""
    chiffres = re.sub(r"[^\d+]", "", t or "")
    if re.fullmatch(r"0[1-9]\d{8}", chiffres):
        return " ".join(chiffres[i:i + 2] for i in range(0, 10, 2))
    if re.fullmatch(r"\+33[1-9]\d{8}", chiffres):
        return "+33 " + chiffres[3] + " " + " ".join(chiffres[i:i + 2] for i in range(4, 12, 2))
    return ""


def enregistrer_profil(p: dict):
    happy_disque.ecrire_json(_chemin_profil(), p, indent=1)


def _lien(v: str, genre: str) -> str:
    v = (v or "").strip()
    if not v:
        return ""
    if genre == "github" and re.fullmatch(r"[A-Za-z0-9-]{1,39}", v):
        return "https://github.com/" + v
    if not re.match(r"https?://", v) and re.match(r"(www\.)?(github\.com|linkedin\.com)/", v):
        v = "https://" + v
    return v if re.fullmatch(r"https://[^\s<>\"']+", v) else ""


def infos_depuis_demande(texte: str) -> dict:
    """Ce que la phrase dit déjà : option, session, prénom (« je m'appelle… »)."""
    t = texte or ""
    r = {}
    if re.search(r"\bsisr\b", t, re.I):
        r["option"] = "SISR"
    elif re.search(r"\bslam\b", t, re.I):
        r["option"] = "SLAM"
    m = re.search(r"\b(?:session|promo(?:tion)?|en)\s+(20\d\d)\b", t, re.I)
    if m:
        r["session"] = m.group(1)
    if re.search(r"\b(regard|lis|li[st]|fouill|utilis|parcour|scann)\w*\b.{0,30}\b(mon pc|mon ordi\w*|mes projets|mes dossiers|mon disque)", t, re.I):
        r["src_pc"] = "oui"                    # tu l'as demandé : c'est ton accord pour lire tes projets
    if re.search(r"\b(regard|lis|li[st]|utilis|va sur)\w*\b.{0,30}\b(mon github|github|mes sites?|mon site|canva|internet)", t, re.I):
        r["src_web"] = "oui"
    if re.search(r"\b(cherche|recherche|regard|sonde|fouill)\w*\b.{0,25}\b(sur internet|sur le web|en ligne)", t, re.I):
        r["src_recherche"] = "oui"            # les résultats te seront quand même montrés pour validation
    if re.search(r"\blinkedin\b", t, re.I) and re.search(r"\b(regard|lis|li[st]|utilis|va sur|ouvr)\w*", t, re.I):
        r["src_linkedin"] = "oui"
    m = re.search(r"\bje m'appelle\s+([A-ZÉÈÀÂÎÔÛÇ][\w'-]+)(?:\s+([A-ZÉÈÀÂÎÔÛÇ][\w'-]+))?", t)
    if m:
        r["prenom"] = m.group(1)
        if m.group(2):
            r["nom"] = m.group(2)
    return r


# ---------------------------------------------------------------- petits outils
def _texte(v, limite: int = 400, garder_lignes: bool = False) -> str:
    if v is None:
        return ""
    if isinstance(v, (list, tuple)):
        v = " ".join(str(x) for x in v)
    s = str(v)
    s = re.sub(r"<[^>]{0,200}>", "", s)                 # aucune balise venue de l'IA ou d'un champ
    s = s.replace("\r", "")
    if garder_lignes:
        s = "\n".join(re.sub(r"[ \t]+", " ", l).strip() for l in s.split("\n"))
        s = re.sub(r"\n{3,}", "\n\n", s).strip()
    else:
        s = re.sub(r"\s+", " ", s).strip()
    if len(s) > limite:
        coupe = s[:limite].rsplit(" ", 1)[0].rstrip(",;:")
        s = coupe + "…"
    return s


def _liste(v, n: int = 8, limite: int = 160) -> list:
    if isinstance(v, str):
        v = [x for x in re.split(r"\n|;|•", v)]
    if not isinstance(v, (list, tuple)):
        return []
    out = []
    for x in v:
        t = _texte(x, limite).lstrip("-*• ").strip()
        if t and t not in out:
            out.append(t)
    return out[:n]


def _slug(t: str) -> str:
    t = unicodedata.normalize("NFKD", t or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-")[:48] or "realisation"


def _e(t) -> str:
    return html.escape(str(t or ""), quote=True)


def _paragraphes(t: str) -> str:
    return "".join(f"<p>{_e(p)}</p>" for p in re.split(r"\n\s*\n|\n", t or "") if p.strip())


def _json(texte: str):
    m = re.search(r"\{.*\}", texte or "", re.S)
    if not m:
        raise ValueError("réponse sans JSON")
    return json.loads(m.group(0))


def _createur() -> bool:
    try:
        import happy_createur
        return bool(happy_createur.lire(_core.DOSSIER_DONNEES)[0])
    except Exception:
        return False


# ---------------------------------------------------------------- contenu de secours (sans IA) : exemples à adapter
def _exemples(option: str) -> list:
    if option == "SISR":
        ex = [("Mise en place d'un domaine Active Directory", ["Windows Server", "Active Directory", "GPO", "DNS", "DHCP"], [1, 5]),
              ("Gestion de parc et de tickets avec GLPI", ["GLPI", "Agent GLPI", "MariaDB"], [1, 2]),
              ("Segmentation du réseau en VLAN et routage", ["Cisco", "VLAN", "Packet Tracer"], [1, 5]),
              ("Supervision des serveurs avec Zabbix", ["Zabbix", "Debian", "SNMP"], [1, 2]),
              ("Site vitrine WordPress d'une association", ["WordPress", "Apache", "SEO"], [3, 4])]
    else:
        ex = [("Application web de gestion en PHP (MVC)", ["PHP", "MySQL", "HTML/CSS", "JavaScript", "MVC", "Git"], [2, 4, 5]),
              ("Application de bureau C# avec base de données", ["C#", ".NET", "SQL Server", "UML"], [2, 5]),
              ("API REST et application mobile", ["API REST", "JSON", "Postman", "Flutter / Kotlin"], [2, 5]),
              ("Site vitrine responsive et référencement", ["HTML/CSS", "JavaScript", "SEO", "Google Search Console"], [3]),
              ("Gestion de parc et de tickets avec GLPI", ["GLPI", "MariaDB"], [1, 2]),
              ("Projet en équipe avec Git et méthode agile", ["Git", "GitHub", "Trello / Kanban", "Scrum"], [4])]
    reals = []
    for titre, technos, comp in ex:
        reals.append({"titre": titre, "cadre": "formation", "periode": "", "lieu": "",
                      "resume": "Exemple type de l'option " + option + " : remplace-le par ce que tu as vraiment fait.",
                      "contexte": "", "objectifs": [], "technos": technos, "etapes": [], "resultat": "",
                      "competences": comp, "documents": [], "a_completer": True})
    return reals


def _realisation_happy() -> dict:
    return {"titre": "HAPPY, assistant personnel vocal", "cadre": "perso", "periode": "", "lieu": "",
            "resume": "Conception et développement d'un assistant personnel vocal en français pour Windows, avec interface web et application téléphone.",
            "contexte": "Projet personnel mené en parallèle de la formation : un assistant qui se pilote à la voix, gère l'agenda, les notes et les révisions, et automatise des tâches sur le PC.",
            "objectifs": ["Comprendre une demande en langage naturel et y répondre", "Proposer une interface web locale et une application téléphone",
                          "Ne jamais faire d'action irréversible sans confirmation"],
            "technos": ["Python", "HTML/CSS", "JavaScript", "API d'IA (Groq)", "Whisper", "Git", "PyInstaller"],
            "etapes": ["Architecture en modules Python indépendants", "Serveur HTTP local et interface web",
                       "Tests automatisés (suites comparées à une sortie attendue)", "Installateur Windows et journal des versions"],
            "resultat": "Application utilisée au quotidien, publiée en versions successives avec un journal des modifications.",
            "competences": [2, 4, 5, 6], "documents": ["Code source (dépôt Git)", "Journal des versions (CHANGELOG)"], "a_completer": False}


def _realisation_portfolio() -> dict:
    return {"titre": "Portfolio professionnel et veille technologique", "cadre": "formation", "periode": "", "lieu": "",
            "resume": "Création et mise en ligne de ce portfolio, et veille technologique suivie tout au long de la formation.",
            "contexte": "Le portfolio présente mon parcours, mes réalisations et mes compétences au jury et aux recruteurs. La veille entretient mes connaissances.",
            "objectifs": ["Valoriser mon profil en ligne", "Rendre mes réalisations consultables", "Suivre l'actualité de mon domaine"],
            "technos": ["HTML5", "CSS3", "JavaScript", "GitHub Pages", "Agrégateur de flux RSS"],
            "etapes": ["Choix de la structure et de la charte graphique", "Rédaction des pages et des fiches de réalisation",
                       "Mise en ligne et vérification sur ordinateur et téléphone", "Mise en place des outils de veille"],
            "resultat": "Un site accessible en ligne, mis à jour à chaque nouvelle réalisation.",
            "competences": [3, 6], "documents": ["Ce site", "Tableau de synthèse E5"], "a_completer": False}


SUGGESTIONS_COMPETENCE = {
    1: "un inventaire du parc (GLPI, OCS), la gestion des droits d'accès ou des sauvegardes",
    2: "le traitement de tickets d'assistance ou d'une demande d'évolution d'une application",
    3: "la création ou l'évolution d'un site web, son référencement, la présence sur les réseaux",
    4: "un projet planifié (Gantt, Kanban, Git), avec suivi des écarts",
    5: "des tests d'acceptation, un déploiement et un guide pour les utilisateurs",
    6: "ta veille technologique, ton portfolio, tes certifications (Pix, ANSSI, CNIL)",
}


def completer_profil(p: dict, deduit: dict, sources_texte: str) -> tuple:
    """Remplit les champs VIDES de ton profil avec ce que tes sources disent (vérifié : la valeur doit y figurer). -> (profil, champs)."""
    if not deduit:
        return p, []
    bas = (sources_texte or "").lower()
    q = dict(p)
    remplis = []
    for k in ("prenom", "nom", "etablissement", "ville", "session", "github"):
        v = _texte(deduit.get(k), 120)
        if not v or q.get(k):
            continue
        if k == "github":
            v = _lien(v, "github")
        elif k == "session":
            m = re.search(r"20\d\d", v)
            v = m.group(0) if m and m.group(0) in bas else ""
        elif v.lower() not in bas:                    # rien d'inventé : la valeur vient mot pour mot de tes sources
            v = ""
        if v:
            q[k] = v
            remplis.append({"prenom": "prénom", "etablissement": "établissement"}.get(k, k))
    if remplis:
        try:
            enregistrer_profil(nettoyer_profil(q))
        except OSError as e:
            _core.logger.warning("Le profil du portfolio n'a pas été enregistré : %s", e)
    return nettoyer_profil(q), remplis


def contenu_de_secours(p: dict, sources: dict = None) -> dict:
    option = p["option"]
    reals = []
    if _createur():
        reals.append(_realisation_happy())
    reals.extend(_profil_vers_realisations(p))
    deja = {_slug(r["titre"]) for r in reals}
    reals.extend(r for r in _realisations_trouvees(sources or {}) if _slug(r["titre"]) not in deja)
    if len(reals) < 4:
        deja = {_slug(r["titre"]) for r in reals}
        reals.extend(r for r in _exemples(option) if _slug(r["titre"]) not in deja)
    return {
        "accroche": f"Étudiant en BTS SIO option {option}, {OPTIONS[option]['resume'].split(',')[0]}.",
        "presentation": p["presentation"] or (
            f"Je prépare le BTS Services informatiques aux organisations, option {option} "
            f"({OPTIONS[option]['nom']}). Ce portfolio rassemble mon parcours, mes réalisations en formation et en "
            "entreprise, les compétences que j'ai mobilisées et ma veille technologique."),
        "projet_pro": p["objectif"] or "",
        "competences_tech": _competences_tech_defaut(option),
        "realisations": reals,
        "veille": {"sujet": p["veille_sujet"] or ("L'intelligence artificielle dans le développement logiciel" if option == "SLAM"
                                                   else "La cybersécurité des petites organisations"),
                   "pourquoi": "", "outils": ["Feedly (flux RSS)", "Google Alertes", "Newsletters spécialisées"],
                   "sources": [], "articles": []},
        "certifications": _liste(p["certifications"], 8),
    }


def _competences_tech_defaut(option: str) -> list:
    if option == "SISR":
        return [{"domaine": "Systèmes", "items": ["Windows Server", "Linux (Debian)", "Active Directory"]},
                {"domaine": "Réseaux", "items": ["TCP/IP", "VLAN", "Routage", "Pare-feu"]},
                {"domaine": "Outils", "items": ["GLPI", "Zabbix", "Git"]}]
    return [{"domaine": "Langages", "items": ["PHP", "JavaScript", "Python", "C#", "SQL"]},
            {"domaine": "Web", "items": ["HTML5", "CSS3", "API REST"]},
            {"domaine": "Bases de données", "items": ["MySQL / MariaDB", "Modélisation (Merise, UML)"]},
            {"domaine": "Outils", "items": ["Git / GitHub", "VS Code", "Postman"]}]


def _profil_vers_realisations(p: dict) -> list:
    """Chaque ligne de « projets » / « stages » du formulaire devient une réalisation (titre — détails)."""
    reals = []
    for cle, cadre in (("projets", "formation"), ("stages", "stage1")):
        for ligne in (p.get(cle) or "").split("\n"):
            ligne = ligne.strip(" -•*\t")
            if len(ligne) < 3:
                continue
            m = re.match(r"(.+?)\s+[—–:-]\s+(.+)", ligne)
            titre, detail = (m.group(1), m.group(2)) if m else (ligne, "")
            c = cadre
            if cle == "stages" and re.search(r"\b(2e|2ème|deuxi[èe]me|seconde)\b", ligne, re.I):
                c = "stage2"
            if cle == "projets" and re.search(r"\bperso", ligne, re.I):
                c = "perso"
            reals.append({"titre": _texte(titre, 90), "cadre": c, "periode": "", "lieu": "",
                          "resume": _texte(detail, 220), "contexte": "", "objectifs": [], "technos": [], "etapes": [],
                          "resultat": "", "competences": [], "documents": [], "a_completer": True})
    return reals


# ---------------------------------------------------------------- SOURCES : ce que HAPPY sait déjà de toi (lecture seule)
# Trois sources, chacune avec TON accord (cases du formulaire, retenues pour la prochaine fois) :
#   * la mémoire de HAPPY (souvenirs + conversations passées) : activée par défaut, ce sont tes données à toi ;
#   * ton PC : les dossiers de projets que tu indiques (ou les emplacements habituels), lus sans rien modifier :
#     langages, README, dates des commits, et quelques documents « CV / stage / rapport / BTS » ;
#   * le web : ton GitHub public, les pages que tu donnes (ancien site, page Canva publiée…) et ton CV exporté
#     de Canva en PDF (ou fait ailleurs), qui est aussi copié dans documents/cv.pdf.
# Rien n'est écrit ailleurs que dans le dossier du portfolio ; les fichiers sensibles (.env, clés…) ne sont jamais lus.
OUI = "oui"
MAX_SOURCE = 7000                     # caractères par source envoyés à l'IA
DOSSIERS_HABITUELS = ("Documents", "Desktop", "Bureau", "source/repos", "Projets", "projets", "Projects", "projects",
                      "dev", "Documents/GitHub", "GitHub", "OneDrive/Documents", "OneDrive/Bureau")
MARQUEURS_PROJET = (".git", "README.md", "README.txt", "readme.md", "package.json", "composer.json", "requirements.txt",
                    "pyproject.toml", "pom.xml", "build.gradle", "pubspec.yaml", "Cargo.toml", "go.mod")
EXT_MARQUEURS = (".sln", ".csproj")
LANGAGES = {".py": "Python", ".php": "PHP", ".js": "JavaScript", ".ts": "TypeScript", ".jsx": "React", ".tsx": "React",
            ".vue": "Vue.js", ".java": "Java", ".kt": "Kotlin", ".cs": "C#", ".cpp": "C++", ".c": "C", ".go": "Go",
            ".rs": "Rust", ".dart": "Dart", ".swift": "Swift", ".rb": "Ruby", ".sql": "SQL", ".html": "HTML",
            ".css": "CSS", ".scss": "CSS", ".ps1": "PowerShell", ".sh": "Bash", ".twig": "Twig", ".blade.php": "Laravel"}
_RE_DOC_BTS = re.compile(r"(cv|curriculum|stage|rapport|e5|e6|bts|sio|portfolio|veille|attestation|projet|cahier[ _-]?des[ _-]?charges)",
                         re.I)
_MOTS_MEMOIRE = ("BTS SIO projet", "stage entreprise", "développement application", "site web", "base de données",
                 "alternance", "certification Pix", "veille technologique", "GitHub", "langage programmation")


def _oui(v) -> bool:
    return str(v or "").strip().lower() in ("oui", "1", "true", "on", "yes")


def _depuis_memoire() -> tuple:
    """(texte, résumé) : souvenirs et passages de conversations utiles au portfolio."""
    lignes, n_souv, n_conv = [], 0, 0
    mem = getattr(_core, "_memoire", None)
    if mem is not None:
        try:
            for s in mem._charger()[-80:]:
                t = _texte(s.get("texte"), 300)
                if t:
                    lignes.append("- " + t)
                    n_souv += 1
        except Exception as e:
            _core.logger.warning("Portfolio : souvenirs illisibles (%s).", e)
    arch = getattr(_core, "_archives", None)
    if arch is not None:
        vus = set()
        try:
            for mots in _MOTS_MEMOIRE:
                for l in arch.chercher(mots, limite=4):
                    if l["id"] in vus:
                        continue
                    vus.add(l["id"])
                    lignes.append(f"- Conversation du {l.get('jour', '')} : moi : {_texte(l.get('question'), 240)} | "
                                  f"HAPPY : {_texte(l.get('reponse'), 200)}")
                    n_conv += 1
                    if n_conv >= 24:
                        break
                if n_conv >= 24:
                    break
        except Exception as e:
            _core.logger.warning("Portfolio : conversations introuvables (%s).", e)
    texte = "\n".join(lignes)[:MAX_SOURCE]
    return texte, (f"Mémoire de HAPPY : {n_souv} souvenir(s), {n_conv} passage(s) de conversations" if lignes else "")


def _racines_pc(p: dict) -> list:
    maison = os.path.expanduser("~")
    donnees = os.path.normcase(os.path.abspath(_core.DOSSIER_DONNEES))
    choisis = [os.path.expanduser(x.strip().strip('"')) for x in (p.get("dossiers") or "").split("\n") if x.strip()]
    if not choisis:
        try:
            import happy_code
            if happy_code.dossier_projet():
                choisis.append(happy_code.dossier_projet())
        except Exception:
            pass
        choisis += [os.path.join(maison, d) for d in DOSSIERS_HABITUELS]
    out = []
    for d in choisis:
        d = os.path.abspath(d)
        if os.path.isdir(d) and os.path.normcase(d) != donnees and d not in out:
            out.append(d)
    return out[:12]


def _infos_git(dossier: str) -> str:
    """Dates du premier et du dernier commit, nombre de commits : lus dans .git/logs/HEAD, sans lancer git."""
    try:
        with open(os.path.join(dossier, ".git", "logs", "HEAD"), encoding="utf-8", errors="replace") as f:
            lignes = [l for l in f if "\t" in l]
    except OSError:
        return ""
    dates = []
    for l in lignes:
        m = re.search(r"> (\d{9,11}) [+-]\d{4}\t", l)
        if m:
            dates.append(int(m.group(1)))
    if not dates:
        return ""
    commits = sum(1 for l in lignes if "\tcommit" in l)
    return (f"commits du {time.strftime('%m/%Y', time.localtime(min(dates)))} au {time.strftime('%m/%Y', time.localtime(max(dates)))}"
            f", {commits} commit(s)")


def _lire_debut(chemin: str, n: int = 900) -> str:
    try:
        import happy_code
        if happy_code.est_fichier_sensible(chemin) or os.path.getsize(chemin) > 400_000:
            return ""
    except Exception:
        pass
    try:
        with open(chemin, encoding="utf-8", errors="replace") as f:
            return _texte(f.read(n * 2), n)
    except OSError:
        return ""


def _decrire_projet(dossier: str, fin: float) -> dict:
    langs, n = {}, 0
    for racine, sous, fichiers in os.walk(dossier):
        sous[:] = [s for s in sous if not s.startswith(".") and s not in _DOSSIERS_IGNORES][:40]
        for f in fichiers:
            n += 1
            low = f.lower()
            ext = ".blade.php" if low.endswith(".blade.php") else os.path.splitext(low)[1]
            if ext in LANGAGES:
                langs[LANGAGES[ext]] = langs.get(LANGAGES[ext], 0) + 1
        if n > 6000 or time.monotonic() > fin:
            break
    readme = ""
    for nom in ("README.md", "readme.md", "README.txt", "README"):
        if os.path.isfile(os.path.join(dossier, nom)):
            readme = _lire_debut(os.path.join(dossier, nom))
            break
    dependances = []
    for nom in ("package.json", "composer.json"):
        try:
            with open(os.path.join(dossier, nom), encoding="utf-8") as f:
                d = json.load(f)
            for cle in ("dependencies", "require", "devDependencies"):
                dependances += [k for k in (d.get(cle) or {}) if k != "php"][:8]
        except (OSError, ValueError, AttributeError):
            pass
    req = os.path.join(dossier, "requirements.txt")
    if os.path.isfile(req):
        dependances += [re.split(r"[<>=~ \[]", l.strip())[0] for l in _lire_debut(req, 400).split(" ") if l.strip()][:8]
    proprietaire = ""
    try:                                               # .git/config : à qui appartient le dépôt GitHub (ton pseudo)
        with open(os.path.join(dossier, ".git", "config"), encoding="utf-8", errors="replace") as f:
            m = re.search(r"github\.com[:/]([A-Za-z0-9-]{1,39})/", f.read())
            proprietaire = m.group(1) if m else ""
    except OSError:
        pass
    return {"nom": os.path.basename(dossier.rstrip("/\\")), "github": proprietaire, "langages": [k for k, _ in sorted(langs.items(), key=lambda x: -x[1])][:5],
            "readme": readme, "git": _infos_git(dossier), "dependances": dependances[:10]}


_DOSSIERS_IGNORES = {".git", "node_modules", "venv", ".venv", "env", "__pycache__", "dist", "build", "out", "bin", "obj",
                     "target", "vendor", ".idea", ".vscode", "site-packages", "AppData", "Library", "Windows", "Program Files"}


def _depuis_pc(p: dict, delai: float = 12.0) -> tuple:
    fin = time.monotonic() + delai
    projets, documents = [], []
    for racine in _racines_pc(p):
        base = racine.rstrip("/\\").count(os.sep)
        for chemin, sous, fichiers in os.walk(racine):
            prof = chemin.rstrip("/\\").count(os.sep) - base
            noms = set(fichiers) | set(sous)                        # avant le filtrage : .git compte
            sous[:] = [s for s in sous if not s.startswith(".") and s not in _DOSSIERS_IGNORES] if prof < 3 else []
            habituel = prof == 0 and any(os.path.normcase(chemin).endswith(os.path.normcase(os.sep + d.replace("/", os.sep)))
                                         for d in DOSSIERS_HABITUELS)
            if not habituel and (any(m in noms for m in MARQUEURS_PROJET) or any(f.endswith(EXT_MARQUEURS) for f in fichiers)):
                d = _decrire_projet(chemin, fin)
                d["chemin"] = chemin
                if d["langages"] or d["readme"]:
                    projets.append(d)
                sous[:] = []                                         # un projet dans un projet : déjà compté
            for f in fichiers:
                if len(documents) < 4 and _RE_DOC_BTS.search(f) and f.lower().endswith((".pdf", ".docx", ".odt", ".txt", ".md")):
                    documents.append(os.path.join(chemin, f))
            if len(projets) >= 15 or time.monotonic() > fin:
                break
        if len(projets) >= 15 or time.monotonic() > fin:
            break
    uniques = {}
    for d in projets:                                  # deux racines qui se recouvrent : un projet une seule fois
        uniques.setdefault(os.path.normcase(d["chemin"]), d)
    projets = list(uniques.values())
    documents = list(dict.fromkeys(documents))
    lignes = []
    for d in projets:
        lignes.append(f"- Projet « {d['nom']} » : langages {', '.join(d['langages']) or '?'}"
                      + (f" ; {d['git']}" if d["git"] else "")
                      + (f" ; dépendances {', '.join(d['dependances'])}" if d["dependances"] else "")
                      + (f" ; README : {d['readme']}" if d["readme"] else ""))
    for chemin in documents:
        t = _lire_document(chemin, 1200)
        if t:
            lignes.append(f"- Document « {os.path.basename(chemin)} » : {t}")
    resume = f"Ton PC : {len(projets)} projet(s)" + (f" ({', '.join(d['nom'] for d in projets[:6])})" if projets else "") + \
             (f", {len(documents)} document(s)" if documents else "")
    return "\n".join(lignes)[:MAX_SOURCE], resume, projets


def _lire_document(chemin: str, n: int) -> str:
    try:
        import happy_code
        t = happy_code.lire_document(chemin)
    except Exception:
        t = _lire_debut(chemin, n)
    return "" if t.startswith("[") else _texte(t, n)


def _http_json(url: str):
    import urllib.request
    req = urllib.request.Request(url, headers={"User-Agent": "HAPPY-portfolio", "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=10) as r:
        return json.loads(r.read(2_000_000).decode("utf-8", "replace"))


def _depuis_github(url_github: str) -> tuple:
    m = re.match(r"https://github\.com/([A-Za-z0-9-]{1,39})/?$", url_github or "")
    if not m:
        return "", "", []
    pseudo = m.group(1)
    try:
        depots = _http_json(f"https://api.github.com/users/{pseudo}/repos?per_page=100&sort=updated")
    except Exception as e:
        _core.logger.warning("Portfolio : GitHub illisible (%s).", e)
        return "", "GitHub : illisible pour l'instant", []
    depots = [d for d in depots if isinstance(d, dict) and not d.get("fork")][:12]
    lignes = []
    for d in depots:
        lignes.append(f"- Dépôt GitHub « {d.get('name')} » ({d.get('html_url')}) : {_texte(d.get('description'), 200) or 'sans description'} ; "
                      f"langage {d.get('language') or '?'} ; créé {str(d.get('created_at', ''))[:7]}, mis à jour {str(d.get('pushed_at', ''))[:7]}"
                      + (f" ; sujets {', '.join(d.get('topics') or [])}" if d.get("topics") else ""))
    try:                                   # GitHub Manager : ce que le CODE des projets montre (technos, tests, présentation)
        import happy_github
        detail = happy_github.pour_portfolio(pseudo, depots)
        if detail:
            lignes.append("Analyse du code par GitHub Manager :\n" + detail)
    except Exception as e:
        _core.logger.info("Portfolio : analyse GitHub Manager indisponible (%s).", e)
    return "\n".join(lignes)[:MAX_SOURCE], f"GitHub : {len(depots)} dépôt(s) public(s)", depots


def _depuis_liens(liens: str) -> tuple:
    try:
        import happy_recherche
    except Exception:
        return "", ""
    lignes, n = [], 0
    for url in [u.strip() for u in (liens or "").split("\n") if u.strip().startswith(("http://", "https://"))][:4]:
        t = happy_recherche.lire_page(url)
        if t and len(t) > 80 and not t.startswith(("Impossible", "La page a répondu", "Page non lisible", "Adresse", "Cette adresse")):
            lignes.append(f"- Page {url} : {_texte(t, 2200)}")
            n += 1
    return "\n".join(lignes)[:MAX_SOURCE], (f"Web : {n} page(s) lue(s)" if n else "")


# ---------------------------------------------------------------- RECHERCHE SUR INTERNET : ce qui te concerne, VALIDÉ par toi
# HAPPY cherche ton nom (avec BTS SIO, ton établissement, ta ville, LinkedIn, GitHub) sur le web public. Un homonyme est
# toujours possible : les résultats sont seulement PROPOSÉS ; seuls ceux que tu coches (champ « valides ») sont lus et
# utilisés. LinkedIn bloque la lecture automatique : donne l'export PDF de ton profil (Plus › Enregistrer au format PDF).
def _chercher_web(requete: str, nombre: int = 6) -> list:
    """{titre, extrait, url} : le service de recherche de HAPPY (Tavily, Brave) s'il a une clé, sinon DuckDuckGo."""
    try:
        import happy_recherche
        if happy_recherche.cle_definie():
            return happy_recherche.chercher(requete, nombre)
    except Exception as e:
        _core.logger.warning("Portfolio : service de recherche indisponible (%s), DuckDuckGo à la place.", e)
    import urllib.parse
    import urllib.request
    url = "https://html.duckduckgo.com/html/?" + urllib.parse.urlencode({"q": requete[:300], "kl": "fr-fr"})
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; HAPPY/1.0)"})
    with urllib.request.urlopen(req, timeout=10) as r:
        page = r.read(1_500_000).decode("utf-8", "replace")
    out = []
    for m in re.finditer(r'class="result__a"[^>]*href="([^"]+)"[^>]*>(.*?)</a>(.*?)(?=class="result__a"|$)', page, re.S):
        lien, titre, reste = html.unescape(m.group(1)), m.group(2), m.group(3)
        q = urllib.parse.parse_qs(urllib.parse.urlparse(lien).query)
        lien = q.get("uddg", [lien])[0]
        if lien.startswith("//"):
            lien = "https:" + lien
        if not lien.startswith(("http://", "https://")) or "duckduckgo.com" in lien:
            continue
        ext = re.search(r'class="result__snippet"[^>]*>(.*?)</a>', reste, re.S)
        out.append({"titre": _texte(html.unescape(titre), 160), "url": lien,
                    "extrait": _texte(html.unescape(ext.group(1)), 400) if ext else ""})
        if len(out) >= nombre:
            break
    return out


_ORGANISATIONS = (
    "Voici ce qu'on sait d'un étudiant en BTS SIO (CV, profil, projets). Liste les ORGANISATIONS et les SIGLES qui y sont "
    "cités et dont la nature n'est pas évidente : entreprises, collectivités, administrations, associations, clubs, "
    "établissements où il a travaillé, fait un stage ou un projet (pas les langages ni les logiciels connus, pas son lycée "
    "s'il est déjà décrit). Pour chacun, donne un indice tiré du texte pour ne pas confondre avec un homonyme (ville, "
    "région, secteur).\n\nTEXTE :\n{texte}\n\n"
    "Réponds UNIQUEMENT en JSON : {{\"organisations\": [{{\"nom\": \"\", \"indice\": \"\"}}]}} (6 au plus, liste vide s'il n'y en a pas)."
)


def rechercher_organisations(texte: str, dire=lambda m: None, n: int = 6) -> tuple:
    """Ce que sont VRAIMENT les organisations de ton CV (une collectivité n'est pas une ESN) : (bloc pour l'IA, résumé)."""
    if not (texte or "").strip():
        return "", ""
    try:
        brut = _json(_appel(_core.MODELE_IA, _ORGANISATIONS.format(texte=texte[:9000]),
                            "Portfolio BTS SIO : organisations à rechercher", max_tokens=600, temperature=0))
        orgs = brut.get("organisations") if isinstance(brut, dict) else None
    except Exception as e:
        _core.logger.warning("Portfolio : liste des organisations impossible (%s).", e)
        return "", ""
    vus, blocs, noms = set(), [], []
    for o in orgs if isinstance(orgs, list) else []:
        if not isinstance(o, dict):
            continue
        nom, indice = _texte(o.get("nom"), 80), _texte(o.get("indice"), 80)
        if not nom or nom.lower() in vus or nom.lower() not in texte.lower():   # seulement ce qui est vraiment dans tes sources
            continue
        vus.add(nom.lower())
        dire(f"Je me renseigne sur {nom}…")
        try:
            res = _chercher_web(f"{nom} {indice}".strip(), 4)
        except Exception as e:
            _core.logger.warning("Portfolio : recherche sur %s impossible (%s).", nom, e)
            continue
        lignes = [f"- {r['titre']} : {r['extrait']}" for r in res if r.get("titre") or r.get("extrait")]
        if lignes:
            blocs.append(f"{nom} ({indice or 'sans indice'}) :\n" + "\n".join(lignes[:4]))
            noms.append(nom)
        if len(noms) >= n:
            break
    if not blocs:
        return "", ""
    return ("CE QUE SONT LES ORGANISATIONS CITÉES (recherche internet ; prends le sens qui correspond au CV, "
            "ignore les homonymes) :\n" + "\n\n".join(blocs)), "Renseigné sur : " + ", ".join(noms)


def sujet_veille(p: dict) -> str:
    return p.get("veille_sujet") or ("L'intelligence artificielle dans le développement logiciel" if p.get("option") == "SLAM"
                                     else "La cybersécurité des petites organisations")


def rechercher_veille(p: dict, dire=lambda m: None) -> tuple:
    """Articles récents sur ton sujet de veille, pour que « Ce que je retiens » parle de vrais articles."""
    sujet = sujet_veille(p)
    dire(f"Je cherche des articles récents pour ta veille ({sujet})…")
    res = [r for r in _chercher_web(f"{sujet} actualité {time.strftime('%Y')}", 8) if r.get("url") and r.get("titre")]
    if not res:
        return "", ""
    return ("ARTICLES RÉCENTS SUR SON SUJET DE VEILLE (" + sujet + ") :\n"
            + "\n".join(f"- {r['titre']} ({r['url']}) : {r.get('extrait', '')}" for r in res[:8])), \
        f"Veille : {min(len(res), 8)} article(s) récent(s) trouvés"


def resultat_fiable(r: dict, p: dict) -> bool:
    """Ton nom complet ET un indice qui n'appartient qu'à toi (BTS SIO, ton lycée, ta ville, ton pseudo GitHub, ton LinkedIn)."""
    if not r.get("nom_present"):
        return False
    t = _norm_nom(r.get("titre", "") + " " + r.get("extrait", "") + " " + r.get("url", ""))
    indices = ["bts sio", "sio slam", "sio sisr"] + [_norm_nom(p.get(k) or "").strip() for k in ("etablissement", "ville")]
    m = re.match(r"https://github\.com/([A-Za-z0-9-]+)", p.get("github") or "")
    if m:
        indices.append(_norm_nom(m.group(1)).strip())
    li = (p.get("linkedin") or "").rstrip("/").lower()
    if li and li in (r.get("url") or "").lower():
        return True
    return any(i and len(i) > 3 and i in t for i in indices)


def requetes_sur_moi(p: dict) -> list:
    nom = " ".join(x for x in (p.get("prenom"), p.get("nom")) if x).strip()
    if not p.get("prenom") or not p.get("nom"):
        return []
    q = [f'"{nom}" BTS SIO', f'"{nom}" linkedin']
    if p.get("etablissement"):
        q.append(f'"{nom}" {p["etablissement"]}')
    elif p.get("ville"):
        q.append(f'"{nom}" {p["ville"]} informatique')
    m = re.match(r"https://github\.com/([A-Za-z0-9-]+)", p.get("github") or "")
    if m:
        q.append(f'"{m.group(1)}" développeur')
    return q[:4]


def chercher_sur_moi(p: dict) -> dict:
    """Résultats PROPOSÉS (rien n'est utilisé avant que tu les coches)."""
    reqs = requetes_sur_moi(p)
    if not reqs:
        return {"ok": False, "message": "Donne ton prénom et ton nom pour que je puisse te chercher.", "resultats": []}
    vus, resultats, erreurs = set(), [], []
    nom = _norm_nom(p.get("prenom", "") + " " + p.get("nom", ""))
    for q in reqs:
        try:
            for r in _chercher_web(q):
                u = r["url"].split("#")[0].rstrip("/")
                if u in vus:
                    continue
                vus.add(u)
                texte = _norm_nom(r["titre"] + " " + r["extrait"] + " " + u)
                mots = set(texte.split()) | set(re.split(r"[ -]+", texte))
                r["nom_present"] = all(x in mots for x in nom.split())      # aide au tri, jamais une preuve
                resultats.append(r)
        except Exception as e:
            erreurs.append(str(e)[:120])
    resultats.sort(key=lambda r: not r["nom_present"])
    resultats = resultats[:15]
    with _verrou:
        _etat["a_valider"] = resultats
    if not resultats:
        return {"ok": False, "resultats": [], "message": "Rien trouvé sur internet" + (f" ({erreurs[0]})." if erreurs else ".")}
    return {"ok": True, "resultats": resultats,
            "message": f"{len(resultats)} résultat(s). Coche seulement ceux qui parlent vraiment de toi (un homonyme est possible)."}


def _norm_nom(t: str) -> str:
    t = unicodedata.normalize("NFKD", t or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9 ]+", " ", t)


_RE_LINKEDIN_BLOQUE = re.compile(r"authwall|s'identifier|sign in|join linkedin|rejoindre linkedin|inscrivez-vous", re.I)


def _depuis_valides(p: dict) -> tuple:
    """Pages que TU as validées : lues (lecture seule) et données à l'IA comme vraies."""
    urls = [u.strip() for u in (p.get("valides") or "").split("\n") if u.strip().startswith(("http://", "https://"))][:8]
    if not urls:
        return "", ""
    try:
        import happy_recherche
    except Exception:
        return "", ""
    lignes, n = [], 0
    for url in urls:
        t = happy_recherche.lire_page(url)
        if "linkedin.com" in url and (len(t) < 400 or _RE_LINKEDIN_BLOQUE.search(t[:600])):
            continue                                   # mur de connexion : l'export PDF du profil prend le relais
        if t and len(t) > 80 and not t.startswith(("Impossible", "La page a répondu", "Page non lisible", "Adresse", "Cette adresse")):
            lignes.append(f"- {url} : {_texte(t, 1800)}")
            n += 1
    return "\n".join(lignes)[:MAX_SOURCE], (f"Internet : {n} page(s) validée(s) par toi" if n else "")


# ---------------------------------------------------------------- LINKEDIN, lu par le navigateur de HAPPY (ton profil, une page)
# LinkedIn ne se lit pas sans connexion. HAPPY ouvre SA fenêtre de navigateur (le profil séparé de l'agent web : aucun de
# tes autres comptes), va sur TON profil, et lit le texte de la page : aucun clic, aucune saisie, rien d'envoyé à LinkedIn.
# La première fois, une fenêtre NORMALE (non pilotée : LinkedIn refuse les connexions dans une fenêtre pilotée) s'ouvre
# sur la page de connexion ; tu te connectes puis tu la fermes. HAPPY ne voit ni ne garde ton mot de passe ; la session
# reste dans ce profil séparé, comme dans n'importe quel navigateur. La lecture ouvre ensuite la fenêtre quelques secondes.
# Sinon : l'export PDF de ton profil.
LINKEDIN_MOI = "https://www.linkedin.com/in/me/"
_RE_PAGE_CONNEXION = re.compile(r"linkedin\.com/(login|checkpoint|authwall|uas/|signup)", re.I)


def _url_linkedin(p: dict) -> str:
    u = (p.get("linkedin") or "").split("?")[0]
    return u if re.fullmatch(r"https://([a-z]{2,3}\.)?(www\.)?linkedin\.com/in/[^/\s]+/?", u) else LINKEDIN_MOI


def _profil_navigateur() -> str:
    d = os.path.join(_core.DOSSIER_DONNEES, "navigateur_profil")
    os.makedirs(d, exist_ok=True)
    return d


def _navigateur_exe() -> str:
    """Edge (ou Chrome) installé : la connexion se fait dans une fenêtre NORMALE, pas pilotée (LinkedIn bloque les fenêtres pilotées)."""
    import shutil as _sh
    candidats = [os.path.expandvars(x) for x in (
        r"%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe", r"%ProgramFiles%\Microsoft\Edge\Application\msedge.exe",
        r"%ProgramFiles%\Google\Chrome\Application\chrome.exe", r"%LocalAppData%\Google\Chrome\Application\chrome.exe",
        "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge", "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")]
    candidats += [_sh.which(x) or "" for x in ("msedge", "microsoft-edge", "google-chrome", "chromium")]
    return next((c for c in candidats if c and os.path.isfile(c)), "")


def _connecte_linkedin(ctx) -> bool:
    try:
        return any(c.get("name") == "li_at" and "linkedin.com" in c.get("domain", "") for c in ctx.cookies())
    except Exception:
        return False


def connecter_linkedin(dire=lambda m: None, attente: float = 300.0) -> bool:
    """Ouvre une fenêtre NORMALE du navigateur (profil séparé de HAPPY) sur la page de connexion LinkedIn. Tu te connectes,
    puis tu FERMES la fenêtre. HAPPY ne pilote rien et ne voit pas ton mot de passe. Vrai si la fenêtre a été fermée à temps."""
    import subprocess
    exe = _navigateur_exe()
    if not exe:
        raise RuntimeError("ni Edge ni Chrome trouvés")
    dire("Connecte-toi à LinkedIn dans la fenêtre qui s'ouvre, puis FERME-LA : je lis ensuite ton profil.")
    try:
        _core.notifier("Connecte-toi à LinkedIn dans la fenêtre qui s'ouvre, puis ferme-la : HAPPY lira ensuite ton profil.", "alerte")
    except Exception:
        pass
    proc = subprocess.Popen([exe, "--user-data-dir=" + _profil_navigateur(), "--no-first-run", "--no-default-browser-check",
                             "--new-window", "https://www.linkedin.com/login"])
    try:
        proc.wait(timeout=attente)
        return True
    except subprocess.TimeoutExpired:
        proc.terminate()
        return False


def _contexte_lecture(pw, invisible: bool):
    canal = str(_core.CONFIG.get("navigateur_canal", "msedge") or "")
    erreur = None
    for e in ([{"channel": canal}] if canal else []) + [{}]:
        try:
            return pw.chromium.launch_persistent_context(
                _profil_navigateur(), headless=invisible, viewport={"width": 1180, "height": 860}, locale="fr-FR",
                accept_downloads=True, ignore_default_args=["--enable-automation"],
                args=["--disable-blink-features=AutomationControlled"], **e)
        except Exception as ex:
            erreur = ex
    raise RuntimeError(f"navigateur introuvable ({str(erreur)[:100]})")


def _telecharger(page, cible, nom: str) -> str:
    """Clique sur `cible` en attendant un téléchargement ; le range dans ~/.happy/nom. "" si rien n'est venu."""
    with page.expect_download(timeout=25000) as dl:
        cible.click(timeout=6000)
    chemin = os.path.join(_core.DOSSIER_DONNEES, nom)
    dl.value.save_as(chemin)
    with open(chemin, "rb") as f:
        return chemin if f.read(5) == b"%PDF-" and os.path.getsize(chemin) > 1000 else ""


_RE_TELECHARGER = re.compile(r"T[ée]l[ée]charger|Download", re.I)


def _cv_depose_linkedin(page, profil_url: str) -> str:
    """TON CV tel que tu l'as mis sur LinkedIn : d'abord un document « CV » de ta section Sélection (Featured),
    puis le CV déposé dans tes préférences de candidature. Clics de lecture seulement (ouvrir, télécharger)."""
    # 1) Section Sélection : un document dont le titre parle de CV / résumé.
    try:
        page.goto(profil_url + "/details/featured/", timeout=25000, wait_until="domcontentloaded")
        page.wait_for_timeout(2500)
        doc = page.locator("main a, main button").filter(has_text=re.compile(r"\bCV\b|curriculum|r[ée]sum[ée]|resume", re.I)).first
        if doc.count():
            doc.click(timeout=6000)
            page.wait_for_timeout(2500)
            bouton = page.locator('[role=dialog] button, [role=dialog] a').filter(has_text=_RE_TELECHARGER).first
            if not bouton.count():
                bouton = page.locator('[role=dialog] [aria-label*="élécharger"], [role=dialog] [aria-label*="ownload"]').first
            if bouton.count():
                chemin = _telecharger(page, bouton, "portfolio_cv_linkedin.pdf")
                if chemin:
                    return chemin
    except Exception as e:
        _core.logger.info("Portfolio : pas de CV dans la section Sélection (%s).", str(e)[:120])
    # 2) CV déposés pour les candidatures (Préférences de candidature › CV).
    try:
        page.goto("https://www.linkedin.com/jobs/application-settings/", timeout=25000, wait_until="domcontentloaded")
        page.wait_for_timeout(3000)
        lien = page.locator('main a[href*="download"], main a[download], main button[aria-label*="élécharger"], '
                            'main button[aria-label*="ownload"]').first
        if lien.count():
            chemin = _telecharger(page, lien, "portfolio_cv_linkedin.pdf")
            if chemin:
                return chemin
    except Exception as e:
        _core.logger.info("Portfolio : pas de CV dans les préférences de candidature (%s).", str(e)[:120])
    return ""


def _exporter_pdf_linkedin(page) -> str:
    """« Plus › Enregistrer au format PDF » de TON profil : LinkedIn fabrique le PDF, HAPPY le range dans ~/.happy.
    Deux clics dans le menu de ton propre profil, rien d'autre (aucun envoi, aucune modification). "" si introuvable."""
    try:
        plus = page.locator('main button[aria-label*="Plus d"], main button[aria-label*="More actions"]').first
        plus.click(timeout=6000)
        page.wait_for_timeout(800)
        item = page.get_by_text(re.compile(r"Enregistrer au format PDF|Save to PDF", re.I)).first
        with page.expect_download(timeout=30000) as dl:
            item.click(timeout=6000)
        chemin = os.path.join(_core.DOSSIER_DONNEES, "portfolio_linkedin.pdf")
        dl.value.save_as(chemin)
        return chemin if os.path.getsize(chemin) > 1000 else ""
    except Exception as e:
        _core.logger.info("Portfolio : export PDF de LinkedIn impossible (%s).", str(e)[:120])
        return ""


def lire_linkedin(p: dict, dire=lambda m: None, attente_connexion: float = 300.0) -> dict:
    """TON profil LinkedIn : {"texte", "pdf", "contact"} (texte vide si tu ne t'es pas connecté à temps).
    Lecture : la page du profil et tes coordonnées ; le seul clic est l'export PDF de ton propre profil."""
    nav = getattr(_core, "_navigateur", None)
    if nav is None or not nav.bibliotheque():
        raise RuntimeError("le navigateur de HAPPY n'est pas installé (playwright)")
    if nav.etat().get("actif"):
        raise RuntimeError("l'agent web est déjà en mission : réessaie quand il a fini")
    from playwright.sync_api import sync_playwright
    url = _url_linkedin(p)
    for essai in range(2):
        with sync_playwright() as pw:
            ctx = _contexte_lecture(pw, invisible=False)   # visible quelques secondes : LinkedIn refuse les fenêtres invisibles
            try:
                if _connecte_linkedin(ctx):
                    dire("Je lis ton profil LinkedIn…")
                    page = ctx.pages[0] if ctx.pages else ctx.new_page()
                    page.goto(url, timeout=30000, wait_until="domcontentloaded")
                    page.wait_for_timeout(2500)
                    if _RE_PAGE_CONNEXION.search(page.url):
                        return {"texte": "", "pdf": "", "contact": ""}
                    profil_url = page.url.split("?")[0].rstrip("/")
                    for _ in range(6):                               # faire charger les sections (lecture seule)
                        page.mouse.wheel(0, 1400)
                        page.wait_for_timeout(700)
                    texte = page.evaluate("() => (document.querySelector('main') || document.body).innerText || ''")
                    page.mouse.wheel(0, -20000)
                    dire("Je récupère ton CV sur LinkedIn…")
                    contact = ""
                    try:                                             # tes coordonnées (e-mail, téléphone) : une page de lecture
                        page.goto(profil_url + "/overlay/contact-info/", timeout=20000, wait_until="domcontentloaded")
                        page.wait_for_timeout(2000)
                        contact = page.evaluate("() => ((document.querySelector('[role=dialog]') || document.body).innerText || '')")
                    except Exception:
                        pass
                    pdf, genre = _cv_depose_linkedin(page, profil_url), "cv"
                    if not pdf:                                      # pas de CV déposé : le PDF de ton profil LinkedIn
                        page.goto(profil_url, timeout=25000, wait_until="domcontentloaded")
                        page.wait_for_timeout(2500)
                        pdf, genre = _exporter_pdf_linkedin(page), "profil"
                    return {"texte": _texte(texte, MAX_SOURCE, garder_lignes=True), "pdf": pdf, "genre": genre if pdf else "",
                            "contact": _texte(contact, 1500)}
            finally:
                ctx.close()                                          # libère le profil avant la fenêtre de connexion
        if essai == 0 and not connecter_linkedin(dire, attente_connexion):
            return {"texte": "", "pdf": "", "contact": ""}
    return {"texte": "", "pdf": "", "contact": ""}


def rassembler(p: dict, dire=lambda m: None) -> dict:
    """Tout ce que les sources autorisées disent de toi. {"texte", "resumes", "projets_pc", "depots"}."""
    blocs, resumes, projets, depots = [], [], [], []
    cv_li = ""
    if _oui(p.get("src_memoire")):
        dire("Je relis ce que je sais de toi (mémoire)…")
        t, r = _depuis_memoire()
        if t:
            blocs.append("CE QUE HAPPY SAIT DE L'ÉTUDIANT (souvenirs, conversations) :\n" + t)
            resumes.append(r)
    if _oui(p.get("src_pc")):
        dire("Je regarde tes projets sur le PC (lecture seule)…")
        try:
            t, r, projets = _depuis_pc(p)
            if t:
                blocs.append("PROJETS ET DOCUMENTS TROUVÉS SUR SON PC :\n" + t)
            resumes.append(r)
        except Exception as e:
            _core.logger.warning("Portfolio : lecture du PC impossible (%s).", e)
    if _oui(p.get("src_web")):
        dire("Je lis ton GitHub et tes pages…")
        t, r, depots = _depuis_github(p.get("github"))
        if t:
            blocs.append("SON GITHUB PUBLIC :\n" + t)
        if r:
            resumes.append(r)
        t, r = _depuis_liens(p.get("liens"))
        if t:
            blocs.append("PAGES WEB DONNÉES PAR L'ÉTUDIANT :\n" + t)
            resumes.append(r)
    if _oui(p.get("src_recherche")):
        dire("Je lis les pages sur toi que tu as validées…")
        t, r = _depuis_valides(p)
        if t:
            blocs.append("PAGES À SON SUJET, VALIDÉES PAR L'ÉTUDIANT (c'est bien lui) :\n" + t)
            resumes.append(r)
    if _oui(p.get("src_linkedin")):
        dire("J'ouvre ton profil LinkedIn dans le navigateur de HAPPY…")
        try:
            li = lire_linkedin(p, dire)
            t = li["texte"]
            if li.get("contact"):
                blocs.append("SES COORDONNÉES SUR LINKEDIN :\n" + li["contact"])
            if li.get("pdf"):
                cv_li = li["pdf"]
                tp = _lire_document(cv_li, 9000)
                if tp:                                       # en TÊTE : c'est la source principale
                    blocs.insert(0, "SON CV (SOURCE PRINCIPALE, récupéré sur son LinkedIn) :\n" + tp)
                resumes.append("LinkedIn : ton CV récupéré" if li.get("genre") == "cv" else "LinkedIn : PDF de ton profil récupéré")
            if t:
                blocs.append("SON PROFIL LINKEDIN (lu dans sa session) :\n" + t)
                resumes.append("LinkedIn : profil lu")
            else:
                resumes.append("LinkedIn : pas connecté à temps (exporte ton profil en PDF à la place)")
        except Exception as e:
            _core.logger.warning("Portfolio : LinkedIn illisible (%s).", e)
            resumes.append(f"LinkedIn : non lu ({str(e)[:90]}) : l'export PDF de ton profil marche aussi")
    lpdf = (p.get("linkedin_pdf") or "").strip().strip('"')
    if lpdf and os.path.isfile(lpdf):
        t = _lire_document(lpdf, 5000)
        if t:
            blocs.append("SON PROFIL LINKEDIN (export PDF) :\n" + t)
            resumes.append("LinkedIn : export PDF lu")
    cv = (p.get("cv") or "").strip().strip('"')
    if cv and os.path.isfile(cv):
        t = _lire_document(cv, 3500)
        if t:
            blocs.insert(0, "SON CV (SOURCE PRINCIPALE) :\n" + t)
            resumes.append("CV : lu (" + os.path.basename(cv) + ")")
    texte = "\n\n".join(blocs)
    deduit = {}
    cv_txt = blocs[0] if blocs and blocs[0].startswith("SON CV") else ""
    if cv_txt and not p.get("nom"):                    # ton nom, en tête de ton CV
        prenom = re.escape(p.get("prenom") or "")
        m = re.search(rf"\b{prenom}\s+([A-ZÉÈÀÂÎÔÛÇ][\w'-]+(?:[ -][A-ZÉÈÀÂÎÔÛÇ][\w'-]+)?)\b", cv_txt) if prenom else \
            re.search(r"^\s*([A-ZÉÈÀÂÎÔÛÇ][a-zéèêëàâîïôöûüç'-]+)\s+([A-ZÉÈÀÂÎÔÛÇ][\w'-]+)\b", cv_txt.split(":", 1)[-1].strip(), re.M)
        if m:
            if prenom:
                deduit_cv = {"nom": m.group(1)}
            else:
                deduit_cv = {"prenom": m.group(1), "nom": m.group(2)}
        else:
            deduit_cv = {}
    else:
        deduit_cv = {}
    deduit.update(deduit_cv)
    proprietaires = [d.get("github") for d in projets if d.get("github")]
    if proprietaires and not p.get("github"):           # ton pseudo GitHub, d'après tes dépôts sur le PC
        deduit["github"] = "https://github.com/" + max(set(proprietaires), key=proprietaires.count)
    return {"texte": texte, "deduit": deduit, "resumes": [r for r in resumes if r], "projets_pc": projets, "depots": depots,
            "cv_pdf": cv_li or (lpdf if lpdf.lower().endswith(".pdf") and os.path.isfile(lpdf) else ""),
            "contact": coordonnees(texte)}


_RE_MAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
_RE_TEL = re.compile(r"(?:\+33[\s.]?|\b0)[1-9](?:[\s.-]?\d{2}){4}\b")


def coordonnees(texte: str) -> dict:
    """E-mail et téléphone trouvés dans TES sources (CV, LinkedIn, mémoire). Seulement proposés : rien n'est affiché sans ton accord."""
    mails = [m for m in _RE_MAIL.findall(texte or "") if not re.search(r"noreply|no-reply|example\.|exemple\.|linkedin\.com|github\.com", m, re.I)]
    tels = [_telephone(t) for t in _RE_TEL.findall(texte or "")]
    return {"email": mails[0] if mails else "", "telephone": next((t for t in tels if t), "")}


def _realisations_trouvees(sources: dict) -> list:
    """Sans IA : les projets du PC et de GitHub deviennent des réalisations à relire."""
    reals, vus = [], set()
    for d in sources.get("projets_pc") or []:
        if _slug(d["nom"]) in vus:
            continue
        vus.add(_slug(d["nom"]))
        reals.append({"titre": _texte(d["nom"], 90), "cadre": "formation", "periode": "", "lieu": "",
                      "resume": _texte(d["readme"], 220) or "Projet trouvé sur ton PC : décris ce que tu as fait.",
                      "contexte": "", "objectifs": [], "technos": d["langages"] + d["dependances"][:4], "etapes": [],
                      "resultat": "", "competences": [], "documents": ["Code source"], "a_completer": True})
    for d in sources.get("depots") or []:
        if _slug(d.get("name")) in vus:
            continue
        vus.add(_slug(d.get("name")))
        reals.append({"titre": _texte(d.get("name"), 90), "cadre": "formation", "periode": "", "lieu": "",
                      "resume": _texte(d.get("description"), 220) or "Dépôt GitHub : décris ce que tu as fait.",
                      "contexte": "", "objectifs": [], "technos": [d.get("language")] if d.get("language") else [],
                      "etapes": [], "resultat": "", "competences": [], "documents": [f"Dépôt GitHub : {d.get('html_url')}"],
                      "a_completer": True})
    return reals[:8]


# ---------------------------------------------------------------- rédaction par l'IA (rédacteur, jury, révision)
_REDACTEUR = (
    "Tu rédiges le contenu du portfolio d'un étudiant en BTS SIO (Services informatiques aux organisations), option {option} "
    "({option_nom}), pour l'épreuve E5 (bloc 1) et les recruteurs. Écris en français, à la première personne, ton professionnel "
    "et simple, phrases courtes, sans superlatifs creux ni emoji.\n\n"
    "LES 6 COMPÉTENCES DU BLOC 1 (numéros à utiliser) :\n{competences}\n\n"
    "CE QUE L'ÉTUDIANT A DIT DE LUI (seule source de vérité) :\n{profil}\n\n"
    "RÈGLES STRICTES :\n"
    "- N'invente AUCUN nom d'entreprise, d'établissement, de personne, de date, de chiffre, d'adresse ni de lien. "
    "S'il en faut un et qu'il n'est ni dans le profil ni dans les informations rassemblées, laisse le champ vide.\n"
    "- Les projets trouvés sur son PC, son GitHub ou dans sa mémoire sont de VRAIES réalisations : préfère-les aux "
    "réalisations types, et reprends leurs vraies technologies et dates (periode au format « mm/aaaa à mm/aaaa »).\n"
    "- SON CV (s'il est fourni) est la SOURCE PRINCIPALE : reprends-en TOUTES les informations, sans en oublier : chaque "
    "formation (diplôme, établissement, dates), chaque expérience et stage (poste, entreprise, dates, missions), chaque "
    "compétence technique, langue, certification et centre d'intérêt. Ses stages et projets deviennent des réalisations "
    "détaillées.\n"
    "- Décris chaque organisation (entreprise, collectivité, association…) pour ce qu'elle EST VRAIMENT, d'après la "
    "partie « CE QUE SONT LES ORGANISATIONS CITÉES » si elle est fournie : par exemple une communauté d'agglomération est "
    "une collectivité, pas une entreprise de services informatiques. Le contexte d'un stage, c'est le service où il "
    "travaillait (souvent le service informatique) DANS cette organisation. Si tu ne sais pas ce qu'elle fait, ne le "
    "devine pas : nomme-la simplement.\n"
    "- Développe les projets et stages (contexte, objectifs, technologies, étapes, résultat) de façon crédible "
    "et cohérente avec leur titre. N'ajoute des réalisations TYPES de l'option {option} que s'il y a moins de 3 "
    "réalisations réelles en tout, avec \"a_completer\": true.\n"
    "- Chaque réalisation est rattachée aux compétences qu'elle mobilise VRAIMENT (1 à 4 numéros), et l'ensemble couvre "
    "les 6 compétences. {regle_option}\n"
    "- Veille : si des ARTICLES RÉCENTS sur son sujet de veille sont fournis, garde ce sujet, choisis-en 3 ou 4 "
    "pertinents et résume ce qu'ils disent vraiment, avec leur url exacte ; sinon écris des thèmes suivis, sans url.\n"
    "- cadre vaut \"formation\", \"perso\", \"stage1\" (stage de 1re année) ou \"stage2\" (stage de 2e année).\n\n"
    "Réponds UNIQUEMENT par un objet JSON de cette forme :\n"
    "{{\"accroche\": \"une phrase (120 caractères max)\", \"presentation\": \"2 à 4 phrases\", \"projet_pro\": \"1 à 3 phrases\", "
    "\"competences_tech\": [{{\"domaine\": \"Langages\", \"items\": [\"PHP\", \"...\"]}}], "
    "\"realisations\": [{{\"titre\": \"\", \"cadre\": \"formation\", \"periode\": \"\", \"lieu\": \"\", \"resume\": \"1 phrase\", "
    "\"contexte\": \"2 à 3 phrases\", \"objectifs\": [\"\"], \"technos\": [\"\"], \"etapes\": [\"\"], \"resultat\": \"1 à 2 phrases\", "
    "\"competences\": [2, 5], \"documents\": [\"documents et productions associés (cahier des charges, code source, guide utilisateur…)\"], "
    "\"a_completer\": false}}], "
    "\"formations\": [{{\"diplome\": \"\", \"etablissement\": \"\", \"periode\": \"\", \"detail\": \"\"}}], "
    "\"experiences\": [{{\"poste\": \"\", \"entreprise\": \"\", \"periode\": \"\", \"missions\": [\"\"]}}], "
    "\"langues\": [\"Anglais : B2\"], \"interets\": [\"\"], "
    "\"profil\": {{\"prenom\": \"\", \"nom\": \"\", \"etablissement\": \"\", \"ville\": \"\", \"session\": \"\"}} "
    "(ce que les informations rassemblées disent de lui, recopié tel quel ; vide si absent), "
    "\"veille\": {{\"sujet\": \"\", \"pourquoi\": \"2 phrases\", \"outils\": [\"\"], \"sources\": [\"noms de sites ou médias reconnus, sans lien\"], "
    "\"articles\": [{{\"titre\": \"\", \"resume\": \"2 phrases\", \"url\": \"\"}}]}}, \"certifications\": [\"\"]}}"
)
_REGLE_OPTION = {
    "SLAM": "Option SLAM : au moins 3 réalisations sont du DÉVELOPPEMENT d'applications (web, bureau ou mobile, avec base de données).",
    "SISR": "Option SISR : au moins 3 réalisations portent sur les systèmes, les réseaux ou la sécurité de l'infrastructure.",
}
_JURY = (
    "Tu es membre d'un jury de BTS SIO (épreuve E5). Voici le contenu d'un portfolio (JSON) et le profil réel de l'étudiant. "
    "Relève au plus 5 problèmes, les plus graves : compétence cochée sans lien réel avec la réalisation, compétence du bloc 1 "
    "non couverte, réalisation vague ou peu crédible pour l'option {option}, fait inventé (entreprise, date, chiffre, lien absent "
    "du profil), organisation décrite à tort (son activité doit correspondre aux recherches fournies), texte trop long ou creux.\n\nPROFIL :\n{profil}\n\nPORTFOLIO :\n{contenu}\n\n"
    "Réponds UNIQUEMENT en JSON : {{\"verdict\": \"ok\" | \"a_corriger\", \"points\": [\"problème précis et correction\"]}}."
)
_REVISION = (
    "Corrige ce contenu de portfolio selon les remarques, sans rien inventer (mêmes règles, même forme JSON). "
    "Les remarques peuvent se tromper : ne change que ce qui est vraiment à corriger.\n\nREMARQUES :\n{remarques}\n\n"
    "CONTENU :\n{contenu}\n\nRéponds UNIQUEMENT par l'objet JSON corrigé."
)


def _appel(modele: str, contenu: str, description: str, max_tokens: int = 6000, temperature: float = 0.5) -> str:
    rep, _m = _core.creer_completion(modele, [{"role": "user", "content": contenu}], max_tokens=max_tokens,
                                     temperature=temperature, description=description)
    return (rep.choices[0].message.content or "").strip()


def _modele_jury() -> str:
    c = getattr(_core, "_conseil", None)
    try:
        return c.critique_modele() if c else _core.MODELE_IA
    except Exception:
        return _core.MODELE_IA


def _profil_pour_ia(p: dict, infos: str = "") -> str:
    lignes = [f"Option : {p['option']}"]
    for cle, lib in (("prenom", "Prénom"), ("session", "Session d'examen"), ("etablissement", "Établissement"),
                     ("ville", "Ville"), ("presentation", "Présentation"), ("objectif", "Projet professionnel"),
                     ("projets", "Projets / réalisations (un par ligne)"), ("stages", "Stages (un par ligne)"),
                     ("certifications", "Certifications"), ("veille_sujet", "Sujet de veille")):
        if p.get(cle):
            lignes.append(f"{lib} : {p[cle]}")
    if _createur():
        lignes.append("Projet personnel réel : HAPPY, assistant personnel vocal en français pour Windows, écrit en Python "
                      "(interface web HTML/CSS/JavaScript, serveur local, API d'IA, reconnaissance vocale Whisper, application "
                      "téléphone, tests automatisés, Git, installateur Windows).")
    infos = (infos or "")[:18000]                   # le CV est en tête : il passe toujours en entier
    if infos:
        lignes.append("\nINFORMATIONS RASSEMBLÉES PAR HAPPY AVEC SON ACCORD (vraies, à utiliser pour être précis : projets, "
                      "technologies, dates, entreprises, certifications ; ignore ce qui ne concerne pas sa formation ou ses projets) :\n"
                      + infos)
    return "\n".join(lignes)


def rediger(p: dict, dire=lambda m: None, infos: str = "") -> tuple:
    """(contenu validé, rapport). Lève une exception si l'IA ne donne rien d'exploitable."""
    option = p["option"]
    comp = "\n".join(f"{c['n']}. {c['titre']} ({'; '.join(c['indicateurs'])})" for c in COMPETENCES)
    profil_txt = _profil_pour_ia(p, infos)
    redacteur, jury = _core.MODELE_IA, _modele_jury()
    dire("Le rédacteur écrit le contenu…")
    brut = _appel(redacteur, _REDACTEUR.format(option=option, option_nom=OPTIONS[option]["nom"], competences=comp,
                                               profil=profil_txt, regle_option=_REGLE_OPTION[option]),
                  "Portfolio BTS SIO : rédaction")
    brut_json = _json(brut)
    contenu = valider(brut_json, p)
    rapport = {"tours": [], "jury": jury, "redacteur": redacteur,
               "profil_deduit": brut_json.get("profil") if isinstance(brut_json.get("profil"), dict) else {}}
    problemes = controles(contenu, p)
    try:
        dire("Le jury relit (un autre modèle)…")
        avis = _json(_appel(jury, _JURY.format(option=option, profil=profil_txt,
                                               contenu=json.dumps(contenu, ensure_ascii=False)[:14000]),
                            "Portfolio BTS SIO : relecture du jury", max_tokens=1200, temperature=0.2))
        points = _liste(avis.get("points"), 5, 300) if isinstance(avis, dict) else []
        rapport["tours"].append({"verdict": str(avis.get("verdict", "")) if isinstance(avis, dict) else "", "points": points})
    except Exception as e:
        _core.logger.warning("Portfolio : relecture du jury impossible (%s).", e)
        points = []
    remarques = points + [pb for pb in problemes if pb not in points]
    if remarques:
        dire("Le rédacteur corrige…")
        try:
            corrige = valider(_json(_appel(redacteur, _REVISION.format(
                remarques="\n".join("- " + r for r in remarques),
                contenu=json.dumps(contenu, ensure_ascii=False)), "Portfolio BTS SIO : révision")), p)
            if len(controles(corrige, p)) <= len(problemes):
                contenu = corrige
        except Exception as e:
            _core.logger.warning("Portfolio : révision inutilisable (%s), première version gardée.", e)
    return contenu, rapport


# ---------------------------------------------------------------- contrôles et validation (dans le code)
def valider(brut, p: dict) -> dict:
    """Borne et nettoie tout ce qui vient de l'IA. Lève ValueError si c'est inutilisable."""
    if not isinstance(brut, dict):
        raise ValueError("le contenu n'est pas un objet")
    reals = []
    for r in brut.get("realisations") or []:
        if not isinstance(r, dict) or not _texte(r.get("titre"), 90):
            continue
        comp = []
        for x in r.get("competences") or []:
            try:
                n = int(str(x).strip().split(".")[0])
            except ValueError:
                continue
            if n in NUMEROS and n not in comp:
                comp.append(n)
        cadre = str(r.get("cadre") or "formation").strip().lower()
        reals.append({"titre": _texte(r.get("titre"), 90), "cadre": cadre if cadre in CADRES else "formation",
                      "periode": _texte(r.get("periode"), 40), "lieu": _texte(r.get("lieu"), 80),
                      "resume": _texte(r.get("resume"), 240), "contexte": _texte(r.get("contexte"), 700),
                      "objectifs": _liste(r.get("objectifs"), 6), "technos": _liste(r.get("technos"), 12, 40),
                      "etapes": _liste(r.get("etapes"), 8, 200), "resultat": _texte(r.get("resultat"), 400),
                      "competences": sorted(comp), "documents": _liste(r.get("documents"), 6, 120),
                      "a_completer": bool(r.get("a_completer"))})
    if not reals:
        raise ValueError("aucune réalisation")
    v = brut.get("veille") if isinstance(brut.get("veille"), dict) else {}
    tech = []
    for g in brut.get("competences_tech") or []:
        if isinstance(g, dict) and _texte(g.get("domaine"), 40) and _liste(g.get("items"), 10, 40):
            tech.append({"domaine": _texte(g.get("domaine"), 40), "items": _liste(g.get("items"), 10, 40)})
    contenu = {
        "accroche": _texte(brut.get("accroche"), 160),
        "presentation": _texte(brut.get("presentation"), 900, garder_lignes=True),
        "projet_pro": _texte(brut.get("projet_pro"), 500),
        "competences_tech": tech[:6] or _competences_tech_defaut(p["option"]),
        "realisations": reals[:10],
        "veille": {"sujet": _texte(v.get("sujet"), 120) or p.get("veille_sujet") or "",
                   "pourquoi": _texte(v.get("pourquoi"), 500), "outils": _liste(v.get("outils"), 6, 80),
                   "sources": _liste(v.get("sources"), 8, 80),
                   "articles": [{"titre": _texte(a.get("titre"), 120), "resume": _texte(a.get("resume"), 400),
                                 "url": _texte(a.get("url"), 300)}
                                for a in (v.get("articles") or []) if isinstance(a, dict) and _texte(a.get("titre"), 120)][:6]},
        "certifications": _liste(brut.get("certifications"), 8, 100),
        "formations": [{"diplome": _texte(f.get("diplome"), 120), "etablissement": _texte(f.get("etablissement"), 120),
                        "periode": _texte(f.get("periode"), 40), "detail": _texte(f.get("detail"), 300)}
                       for f in (brut.get("formations") or []) if isinstance(f, dict) and _texte(f.get("diplome"), 120)][:8],
        "experiences": [{"poste": _texte(x.get("poste"), 120), "entreprise": _texte(x.get("entreprise"), 120),
                         "periode": _texte(x.get("periode"), 40), "missions": _liste(x.get("missions"), 6, 200)}
                        for x in (brut.get("experiences") or []) if isinstance(x, dict) and _texte(x.get("poste"), 120)][:10],
        "langues": _liste(brut.get("langues"), 6, 60),
        "interets": _liste(brut.get("interets"), 8, 60),
    }
    return contenu


_MOTS_DEV = re.compile(r"\b(php|python|java|javascript|typescript|c#|c\+\+|\.net|kotlin|swift|dart|flutter|react|vue|angular|"
                       r"symfony|laravel|django|flask|node|sql|api|application|appli|logiciel|d[ée]velopp)", re.I)
_MOTS_INFRA = re.compile(r"\b(r[ée]seau|vlan|serveur|active directory|windows server|linux|debian|pare-feu|firewall|pfsense|"
                         r"routage|dns|dhcp|supervision|zabbix|glpi|vpn|sauvegarde|cisco|s[ée]curit)", re.I)


def controles(contenu: dict, p: dict) -> list:
    """Ce que le code refuse de laisser passer (en phrases, pour la révision et le rapport)."""
    pbs = []
    reals = contenu["realisations"]
    couvertes = {n for r in reals for n in r["competences"]}
    for c in COMPETENCES:
        if c["n"] not in couvertes:
            pbs.append(f"La compétence {c['n']} « {c['titre']} » n'est couverte par aucune réalisation.")
    for r in reals:
        if not r["competences"]:
            pbs.append(f"La réalisation « {r['titre']} » n'est rattachée à aucune compétence.")
    motif = _MOTS_DEV if p["option"] == "SLAM" else _MOTS_INFRA
    n_option = sum(1 for r in reals if motif.search(r["titre"] + " " + " ".join(r["technos"]) + " " + r["resume"]))
    if n_option < 3:
        pbs.append(f"Pas assez de réalisations propres à l'option {p['option']} ({n_option}, il en faut au moins 3).")
    if len(reals) < 4:
        pbs.append(f"Seulement {len(reals)} réalisation(s) : il en faut au moins 4 pour un portfolio crédible.")
    return pbs


def finaliser(contenu: dict, p: dict, infos: str = "") -> tuple:
    """Dernières garanties, dans le code : rien d'inventé, toutes les compétences couvertes. -> (contenu, à compléter)."""
    connus = (" ".join(str(p.get(k) or "") for k in ("etablissement", "ville", "projets", "stages")) + " " + infos).lower()
    reste = []
    for r in contenu["realisations"]:
        # Une entreprise / un lieu absent du profil n'est jamais affiché comme un fait.
        if r["lieu"] and r["lieu"].lower() not in connus:
            r["lieu"] = ""
        if r["periode"]:                 # chaque date (mm/aaaa, aaaa) doit venir de toi ou de tes sources
            jetons = re.findall(r"\d{1,2}/\d{2,4}|\d{4}", r["periode"])
            if (jetons and any(j not in connus for j in jetons)) or (not jetons and r["periode"].lower() not in connus):
                r["periode"] = ""
        if r["cadre"] in ("stage1", "stage2"):
            if not r["lieu"]:
                r["a_completer"] = True
        if r["a_completer"]:
            reste.append(f"Réalisation « {r['titre']} » : remplace l'exemple par ce que tu as vraiment fait (dates, lieu, captures).")
    def verifie(v: str) -> str:
        return v if v and v.lower() in connus else ""
    def date_ok(v: str) -> str:
        jetons = re.findall(r"\d{1,2}/\d{2,4}|\d{4}", v or "")
        return v if v and jetons and all(j in connus for j in jetons) else ""
    for f in contenu.get("formations") or []:          # parcours du CV : établissements et dates seulement s'ils y sont
        f["etablissement"], f["periode"] = verifie(f["etablissement"]), date_ok(f["periode"])
    for x in contenu.get("experiences") or []:
        x["entreprise"], x["periode"] = verifie(x["entreprise"]), date_ok(x["periode"])
    contenu["experiences"] = [x for x in contenu.get("experiences") or [] if x["entreprise"]]
    for a in (contenu.get("veille") or {}).get("articles") or []:            # lien d'article seulement s'il vient vraiment de la recherche
        u = a.get("url") or ""
        a["url"] = u if u.startswith(("https://", "http://")) and u.lower() in connus else ""
    # Le portfolio lui-même et la veille : présence en ligne + développement professionnel (vrai par construction).
    if not any(_slug(r["titre"]).startswith("portfolio") for r in contenu["realisations"]):
        contenu["realisations"].append(_realisation_portfolio())
    reels = [r for r in contenu["realisations"] if not r["a_completer"]]
    if len(reels) >= 3:                               # assez de vraies réalisations : aucun exemple type sur le site
        contenu["realisations"] = [r for r in contenu["realisations"] if not r["a_completer"] or r["cadre"].startswith("stage")]
    couvertes = {n for r in contenu["realisations"] for n in r["competences"]}
    for n in NUMEROS:
        if n not in couvertes:
            titre = next(c["titre"] for c in COMPETENCES if c["n"] == n)
            reste.append(f"Compétence {n} « {titre} » : ajoute une vraie réalisation ({SUGGESTIONS_COMPETENCE[n]}).")
    for cle, lib in (("prenom", "ton prénom"), ("nom", "ton nom"), ("etablissement", "ton établissement"),
                     ("session", "ta session d'examen"), ("email", "ton adresse e-mail"), ("github", "ton GitHub"),
                     ("linkedin", "ton LinkedIn")):
        if not p.get(cle):
            reste.append(f"Profil : {lib} (Atelier › Portfolio BTS SIO, ou dis-le à HAPPY).")
    if not any(r["cadre"] in ("stage1", "stage2") for r in contenu["realisations"]):
        reste.append("Stages : ajoute tes réalisations en milieu professionnel (elles ont leur partie dans le tableau de synthèse).")
    cv = (p.get("cv") or "").strip().strip('"')
    reste.append("Documents : dépose les productions de chaque réalisation dans documents/." if cv.lower().endswith(".pdf") and os.path.isfile(cv)
                 else "Documents : ton CV est rédigé par HAPPY (cv.html, imprimable en PDF) ; ton vrai CV en PDF (Canva, LinkedIn) "
                      "le remplace si tu le donnes. Dépose aussi les productions de tes réalisations dans documents/.")
    return contenu, reste


# ---------------------------------------------------------------- rendu du site (HTML/CSS/JS statiques, sans dépendance)
PAGES = [("index.html", "Accueil"), ("parcours.html", "Parcours"), ("bts-sio.html", "BTS SIO"),
         ("realisations.html", "Réalisations"), ("competences.html", "Compétences E5"), ("veille.html", "Veille"),
         ("contact.html", "Contact")]

CSS = r""":root{--a:%(a)s;--b:%(b)s;--fond:#f7f8fb;--carte:#fff;--texte:#141824;--doux:#5b6475;--ligne:#e3e7ef;--r:14px;
--ombre:0 1px 2px rgba(16,24,40,.06),0 8px 24px rgba(16,24,40,.06)}
[data-theme=sombre]{--fond:#0d1017;--carte:#151a24;--texte:#e8ecf3;--doux:#9aa4b6;--ligne:#252c3a;--ombre:0 1px 2px rgba(0,0,0,.4)}
*{box-sizing:border-box}html{scroll-behavior:smooth}
body{margin:0;font:16px/1.6 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;background:var(--fond);color:var(--texte)}
a{color:var(--a)}img{max-width:100%%}
.conteneur{max-width:1080px;margin:0 auto;padding:0 20px}
header.haut{position:sticky;top:0;z-index:10;background:color-mix(in srgb,var(--fond) 85%%,transparent);backdrop-filter:blur(10px);border-bottom:1px solid var(--ligne)}
.barre{display:flex;align-items:center;gap:16px;height:64px}
.logo{font-weight:800;text-decoration:none;color:var(--texte);letter-spacing:-.02em;font-size:18px}
.logo span{background:linear-gradient(90deg,var(--a),var(--b));-webkit-background-clip:text;background-clip:text;color:transparent}
nav.menu{margin-left:auto;display:flex;gap:4px;flex-wrap:wrap}
nav.menu a{padding:8px 12px;border-radius:9px;text-decoration:none;color:var(--doux);font-weight:500;font-size:15px}
nav.menu a:hover,nav.menu a[aria-current]{color:var(--texte);background:color-mix(in srgb,var(--a) 12%%,transparent)}
.icone{border:1px solid var(--ligne);background:var(--carte);color:var(--texte);border-radius:9px;width:38px;height:38px;cursor:pointer;font-size:16px}
#menu-bouton{display:none}
@media(max-width:820px){#menu-bouton{display:block;margin-left:auto}nav.menu{display:none;position:absolute;top:64px;left:0;right:0;flex-direction:column;background:var(--carte);padding:10px 20px;border-bottom:1px solid var(--ligne)}nav.menu.ouvert{display:flex}}
.hero{padding:72px 0 40px}
.badge{display:inline-block;padding:5px 12px;border-radius:99px;font-size:13px;font-weight:600;color:var(--a);background:color-mix(in srgb,var(--a) 12%%,transparent)}
h1{font-size:clamp(34px,5vw,54px);line-height:1.1;letter-spacing:-.03em;margin:16px 0}
h1 .grad{background:linear-gradient(90deg,var(--a),var(--b));-webkit-background-clip:text;background-clip:text;color:transparent}
h2{font-size:28px;letter-spacing:-.02em;margin:48px 0 16px}h3{margin:0 0 8px}
.chapo{font-size:19px;color:var(--doux);max-width:720px}
.boutons{display:flex;gap:12px;flex-wrap:wrap;margin-top:24px}
.btn{display:inline-flex;align-items:center;gap:8px;padding:11px 18px;border-radius:10px;font-weight:600;text-decoration:none;border:1px solid var(--ligne);color:var(--texte);background:var(--carte)}
.btn.plein{background:linear-gradient(90deg,var(--a),var(--b));color:#fff;border:0}
.grille{display:grid;gap:18px;grid-template-columns:repeat(auto-fill,minmax(280px,1fr))}
.carte{background:var(--carte);border:1px solid var(--ligne);border-radius:var(--r);padding:22px;box-shadow:var(--ombre)}
a.carte{text-decoration:none;color:inherit;transition:transform .15s,border-color .15s}a.carte:hover{transform:translateY(-3px);border-color:var(--a)}
.chiffres{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:14px;margin-top:36px}
.chiffre b{display:block;font-size:30px;letter-spacing:-.02em}.chiffre span{color:var(--doux);font-size:14px}
.etiquettes{display:flex;flex-wrap:wrap;gap:6px;margin:10px 0 0;padding:0;list-style:none}
.etiquettes li{font-size:12.5px;padding:3px 9px;border-radius:7px;background:color-mix(in srgb,var(--texte) 7%%,transparent)}
.comp{display:inline-flex;align-items:center;justify-content:center;min-width:26px;height:26px;padding:0 6px;border-radius:7px;font-size:12.5px;font-weight:700;color:#fff;background:var(--a)}
.cadre{font-size:12.5px;color:var(--doux);font-weight:600;text-transform:uppercase;letter-spacing:.04em}
.a-completer{border-style:dashed}
.alerte{font-size:13px;color:#b45309;background:#fef3c7;border-radius:8px;padding:6px 10px;display:inline-block;margin-top:10px}
[data-theme=sombre] .alerte{background:#3a2c0b;color:#fbbf24}
.filtres{display:flex;gap:8px;flex-wrap:wrap;margin:0 0 20px}
.filtres button{border:1px solid var(--ligne);background:var(--carte);color:var(--texte);padding:7px 12px;border-radius:99px;cursor:pointer;font:inherit;font-size:14px}
.filtres button.actif{background:var(--a);color:#fff;border-color:var(--a)}
.frise{border-left:2px solid var(--ligne);margin-left:8px;padding-left:22px}
.frise .pas{position:relative;margin-bottom:22px}.frise .pas:before{content:"";position:absolute;left:-29px;top:6px;width:12px;height:12px;border-radius:50%%;background:var(--a)}
table.synthese{width:100%%;border-collapse:collapse;background:var(--carte);font-size:14px}
table.synthese th,table.synthese td{border:1px solid var(--ligne);padding:8px 10px;vertical-align:top}
table.synthese thead th{background:color-mix(in srgb,var(--a) 10%%,var(--carte));font-size:12.5px}
table.synthese td.ok{text-align:center;font-weight:800;color:var(--a)}
table.synthese tr.section td{background:color-mix(in srgb,var(--texte) 5%%,var(--carte));font-weight:700}
.defile{overflow-x:auto;border-radius:var(--r);border:1px solid var(--ligne)}
.detail{display:grid;grid-template-columns:2fr 1fr;gap:22px}@media(max-width:820px){.detail{grid-template-columns:1fr}}
footer{margin-top:80px;padding:28px 0;border-top:1px solid var(--ligne);color:var(--doux);font-size:14px}
.js .apparait{opacity:0;transform:translateY(12px);transition:opacity .5s,transform .5s}.js .apparait.vu{opacity:1;transform:none}
@media(prefers-reduced-motion:reduce){.js .apparait{opacity:1;transform:none;transition:none}}
@media print{.js .apparait{opacity:1;transform:none}header.haut,footer,.boutons,.filtres,.icone{display:none}body{background:#fff;color:#000}.carte{box-shadow:none}}
"""

JS = r"""(function(){
var r=document.documentElement,t=localStorage.getItem("theme");r.classList.add("js");
if(t)r.dataset.theme=t;else if(matchMedia("(prefers-color-scheme: dark)").matches)r.dataset.theme="sombre";
document.addEventListener("DOMContentLoaded",function(){
 var b=document.getElementById("theme");if(b)b.onclick=function(){var s=r.dataset.theme==="sombre"?"clair":"sombre";r.dataset.theme=s;localStorage.setItem("theme",s);};
 var m=document.getElementById("menu-bouton"),n=document.querySelector("nav.menu");if(m&&n)m.onclick=function(){n.classList.toggle("ouvert");};
 var f=document.querySelectorAll(".filtres button");f.forEach(function(x){x.onclick=function(){f.forEach(function(y){y.classList.remove("actif");});x.classList.add("actif");
  var v=x.dataset.filtre;document.querySelectorAll("[data-cadre]").forEach(function(c){var ok=v==="tout"||c.dataset.cadre.indexOf(v)>=0||(" "+c.dataset.comp+" ").indexOf(" "+v+" ")>=0;c.style.display=ok?"":"none";});};});
 if("IntersectionObserver" in window){var o=new IntersectionObserver(function(es){es.forEach(function(e){if(e.isIntersecting){e.target.classList.add("vu");o.unobserve(e.target);}});},{threshold:.08});
  document.querySelectorAll(".apparait").forEach(function(e){o.observe(e);});}else document.querySelectorAll(".apparait").forEach(function(e){e.classList.add("vu");});
});})();
"""


def _nom_complet(p: dict) -> str:
    return " ".join(x for x in (p.get("prenom"), p.get("nom")) if x).strip() or "Mon portfolio"


def _gabarit(p: dict, page: str, titre: str, corps: str, description: str = "") -> str:
    nom = _nom_complet(p)
    nav = "".join(f'<a href="{f}"{" aria-current=page" if f == page else ""}>{_e(lib)}</a>' for f, lib in PAGES)
    initiales = "".join(x[0] for x in nom.split()[:2]).upper() or "P"
    return f"""<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{_e(titre)} · {_e(nom)} · BTS SIO {_e(p['option'])}</title>
<meta name="description" content="{_e(description or f'Portfolio de {nom}, étudiant en BTS SIO option {p["option"]}.')}">
<meta property="og:title" content="{_e(nom)} · Portfolio BTS SIO {_e(p['option'])}">
<link rel="stylesheet" href="assets/style.css">
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 64 64'%3E%3Crect width='64' height='64' rx='14' fill='%23{COULEURS[p['couleur']][0][1:]}'/%3E%3Ctext x='32' y='42' font-size='28' text-anchor='middle' fill='white' font-family='Arial' font-weight='700'%3E{_e(initiales)}%3C/text%3E%3C/svg%3E">
<script src="assets/site.js"></script>
</head>
<body>
<header class="haut"><div class="conteneur barre">
<a class="logo" href="index.html">{_e(nom.split()[0] if nom != "Mon portfolio" else "Portfolio")}<span>.sio</span></a>
<button class="icone" id="menu-bouton" aria-label="Menu">☰</button>
<nav class="menu">{nav}</nav>
<button class="icone" id="theme" aria-label="Thème clair ou sombre" title="Thème clair / sombre">◐</button>
</div></header>
<main class="conteneur">
{corps}
</main>
<footer><div class="conteneur">© {time.strftime('%Y')} {_e(nom)} · BTS SIO option {_e(p['option'])}{(' · ' + _e(p['etablissement'])) if p.get('etablissement') else ''}</div></footer>
</body>
</html>
"""


def _etiquettes(items) -> str:
    return '<ul class="etiquettes">' + "".join(f"<li>{_e(i)}</li>" for i in items) + "</ul>" if items else ""


def _pastilles(comp) -> str:
    return " ".join(f'<span class="comp" title="{_e(COMPETENCES[n - 1]["titre"])}">C{n}</span>' for n in comp)


def _fichier_realisation(i: int, r: dict) -> str:
    return f"realisation-{i + 1}-{_slug(r['titre'])}.html"


def _carte_realisation(i: int, r: dict) -> str:
    alerte = ""                                       # le site ne demande jamais rien : il montre ce qui est sûr
    return (f'<a class="carte apparait" href="{_fichier_realisation(i, r)}" '
            f'data-cadre="{r["cadre"]} {"stage" if r["cadre"].startswith("stage") else ""}" data-comp="{" ".join(map(str, r["competences"]))}">'
            f'<div class="cadre">{_e(CADRES[r["cadre"]])}</div><h3>{_e(r["titre"])}</h3>'
            f'<p>{_e(r["resume"])}</p>{_pastilles(r["competences"])}{_etiquettes(r["technos"][:6])}{alerte}</a>')


def _page_accueil(p, c) -> str:
    nom = _nom_complet(p)
    reals = c["realisations"]
    couvertes = len({n for r in reals if not r.get("manquante") for n in r["competences"]})
    stages = sum(1 for r in reals if r["cadre"].startswith("stage"))
    prenom = p.get("prenom") or ""
    titre = f'Bonjour, je suis <span class="grad">{_e(prenom)}</span>.' if prenom else f'<span class="grad">Portfolio</span> BTS SIO {_e(p["option"])}'
    corps = f"""<section class="hero">
<span class="badge">BTS SIO · option {_e(p['option'])}{(' · session ' + _e(p['session'])) if p.get('session') else ''}</span>
<h1>{titre}</h1>
<p class="chapo">{_e(c['accroche'] or f"Étudiant en BTS SIO option {p['option']}.")}</p>
<div class="boutons"><a class="btn plein" href="realisations.html">Voir mes réalisations →</a><a class="btn" href="competences.html">Tableau de synthèse E5</a><a class="btn" href="{_lien_cv(p)}">Mon CV</a></div>
<div class="chiffres">
<div class="carte chiffre"><b>{sum(1 for r in reals if not r.get("manquante"))}</b><span>réalisations présentées</span></div>
<div class="carte chiffre"><b>{couvertes}/6</b><span>compétences du bloc 1 couvertes</span></div>
<div class="carte chiffre"><b>{stages}</b><span>réalisation{'s' if stages > 1 else ''} en entreprise</span></div>
<div class="carte chiffre"><b>{_e(p['option'])}</b><span>{_e(OPTIONS[p['option']]['nom'])}</span></div>
</div></section>
<h2>À propos</h2><div class="carte apparait">{_paragraphes(c['presentation'])}{('<h3 style="margin-top:14px">Mon projet professionnel</h3>' + _paragraphes(c['projet_pro'])) if c['projet_pro'] else ''}</div>
<h2>Réalisations récentes</h2><div class="grille">{''.join(_carte_realisation(i, r) for i, r in enumerate(reals[:3]))}</div>
"""
    return _gabarit(p, "index.html", "Accueil", corps, f"Portfolio de {nom}, BTS SIO option {p['option']}.")


def _page_parcours(p, c) -> str:
    """Tout ton CV : formations, expériences, compétences, langues, certifications, centres d'intérêt."""
    form = []
    for f in c.get("formations") or []:
        form.append(f'<div class="pas"><b>{_e(f["diplome"])}</b>{(" · " + _e(f["etablissement"])) if f["etablissement"] else ""}'
                    f'<br><span class="cadre">{_e(f["periode"])}</span>{("<p>" + _e(f["detail"]) + "</p>") if f["detail"] else ""}</div>')
    if not any(re.search(r"\bsio\b", f["diplome"], re.I) for f in c.get("formations") or []):
        form.insert(0, f'<div class="pas"><b>BTS SIO option {_e(p["option"])}</b>{(" · " + _e(p["etablissement"])) if p.get("etablissement") else ""}'
                       f'{(" · " + _e(p["ville"])) if p.get("ville") else ""}<br><span class="cadre">{("Session " + _e(p["session"])) if p.get("session") else ""}</span></div>')
    exp = []
    for x in c.get("experiences") or []:
        exp.append(f'<div class="pas"><b>{_e(x["poste"])}</b> · {_e(x["entreprise"])}<br><span class="cadre">{_e(x["periode"])}</span>'
                   + ("<ul>" + "".join(f"<li>{_e(m)}</li>" for m in x["missions"]) + "</ul>" if x["missions"] else "") + "</div>")
    if not exp:
        exp = [f'<div class="pas"><b>{_e(r["titre"])}</b><br><span class="cadre">{_e(CADRES[r["cadre"]])}</span>'
               f'{(" · " + _e(r["lieu"])) if r["lieu"] else ""}<p>{_e(r["resume"])}</p></div>'
               for r in c["realisations"] if r["cadre"].startswith("stage") and r["lieu"]]
    st = "".join(exp)
    certifs = c["certifications"] or []
    cote = ""
    if certifs:
        cote += f'<h2>Certifications</h2><div class="carte">{_etiquettes(certifs)}</div>'
    if c.get("langues"):
        cote += f'<h2>Langues</h2><div class="carte">{_etiquettes(c["langues"])}</div>'
    if c.get("interets"):
        cote += f'<h2>Centres d\'intérêt</h2><div class="carte">{_etiquettes(c["interets"])}</div>'
    tech = "".join(f'<div class="carte apparait"><h3>{_e(g["domaine"])}</h3>{_etiquettes(g["items"])}</div>' for g in c["competences_tech"])
    corps = f"""<h1 style="margin-top:48px">Mon <span class="grad">parcours</span></h1>
<p class="chapo">Formation, expériences en entreprise et compétences techniques.</p>
<div class="detail"><div><h2>Formation</h2><div class="frise">{''.join(form)}</div>
{('<h2>Expériences professionnelles</h2><div class="frise">' + st + '</div>') if st else ''}</div>
<div>{cote}
<h2>Curriculum vitæ</h2><div class="carte"><p>{"La version PDF de mon CV." if _lien_cv(p).endswith(".pdf") else "Mon CV, prêt à imprimer ou à enregistrer en PDF."}</p><a class="btn plein" href="{_lien_cv(p)}">Télécharger mon CV</a></div></div></div>
<h2>Compétences techniques</h2><div class="grille">{tech}</div>"""
    return _gabarit(p, "parcours.html", "Parcours", corps)


def _page_bts(p, c) -> str:
    o = OPTIONS[p["option"]]
    autre = "SISR" if p["option"] == "SLAM" else "SLAM"
    comp = "".join(f'<div class="carte apparait"><span class="comp">C{x["n"]}</span><h3 style="margin-top:10px">{_e(x["titre"])}</h3></div>' for x in COMPETENCES)
    corps = f"""<h1 style="margin-top:48px">Le <span class="grad">BTS SIO</span></h1>
<p class="chapo">Le BTS Services informatiques aux organisations forme en deux ans des techniciens supérieurs capables de
répondre aux besoins informatiques des entreprises et des administrations. Il comprend des stages en milieu professionnel en première et en deuxième année.</p>
<div class="grille" style="margin-top:28px">
<div class="carte"><span class="badge">Mon option</span><h3 style="margin-top:10px">{p['option']} · {_e(o['nom'])}</h3><p>{_e(o['resume'][0].upper() + o['resume'][1:])}.</p>{_etiquettes(o['metiers'])}</div>
<div class="carte"><span class="badge">L'autre option</span><h3 style="margin-top:10px">{autre} · {_e(OPTIONS[autre]['nom'])}</h3><p>{_e(OPTIONS[autre]['resume'][0].upper() + OPTIONS[autre]['resume'][1:])}.</p></div>
</div>
<h2>Les compétences du bloc 1</h2>
<p>Communes aux deux options, elles sont évaluées à l'épreuve E5 (Support et mise à disposition de services informatiques), à partir de ce portfolio et du tableau de synthèse de mes réalisations.</p>
<div class="grille">{comp}</div>
<h2>Les épreuves professionnelles</h2>
<div class="grille"><div class="carte"><h3>E5 · Support et mise à disposition de services informatiques</h3><p>Oral appuyé sur le portfolio et le tableau de synthèse : présentation de réalisations professionnelles et entretien avec le jury.</p><a href="competences.html">Voir mon tableau de synthèse →</a></div>
<div class="carte"><h3>E6 · {_e(o['epreuve_e6'])}</h3><p>Épreuve pratique de l'option {p['option']} (bloc 2), sur des réalisations professionnelles de l'option.</p></div>
<div class="carte"><h3>Cybersécurité des services informatiques</h3><p>Bloc 3 : protection des données, de l'identité numérique et des services, commun aux deux options avec des attendus propres à chacune.</p></div></div>"""
    return _gabarit(p, "bts-sio.html", "BTS SIO", corps)


def _page_realisations(p, c) -> str:
    reals = c["realisations"]
    filtres = '<button class="actif" data-filtre="tout">Toutes</button><button data-filtre="formation">En formation</button>' \
              '<button data-filtre="stage">En entreprise</button><button data-filtre="perso">Projets personnels</button>' + \
              "".join(f'<button data-filtre="{x["n"]}" title="{_e(x["titre"])}">C{x["n"]}</button>' for x in COMPETENCES)
    corps = f"""<h1 style="margin-top:48px">Mes <span class="grad">réalisations</span></h1>
<p class="chapo">En formation et en entreprise. Chaque fiche détaille le contexte, les technologies, les étapes, le résultat et les compétences du bloc 1 mobilisées.</p>
<div class="filtres">{filtres}</div>
<div class="grille">{''.join(_carte_realisation(i, r) for i, r in enumerate(reals))}</div>"""
    return _gabarit(p, "realisations.html", "Réalisations", corps)


def _page_realisation(p, c, i, r) -> str:
    def bloc(titre, contenu):
        return f"<h2>{titre}</h2>{contenu}" if contenu else ""
    comp = "".join(
        f'<div style="margin-bottom:12px"><span class="comp">C{n}</span> <b>{_e(COMPETENCES[n - 1]["titre"])}</b>'
        f'<ul>{"".join(f"<li>{_e(ind)}</li>" for ind in COMPETENCES[n - 1]["indicateurs"])}</ul></div>' for n in r["competences"])
    alerte = ""
    reals = c["realisations"]
    prec = f'<a class="btn" href="{_fichier_realisation(i - 1, reals[i - 1])}">← Précédente</a>' if i > 0 else ""
    suiv = f'<a class="btn" href="{_fichier_realisation(i + 1, reals[i + 1])}">Suivante →</a>' if i + 1 < len(reals) else ""
    docs = _etiquettes(r["documents"]) if r["documents"] else ""
    vide = ""
    corps = f"""<p style="margin-top:40px"><a href="realisations.html">← Toutes les réalisations</a></p>
<div class="cadre">{_e(CADRES[r['cadre']])}{(' · ' + _e(r['lieu'])) if r['lieu'] else ''}{(' · ' + _e(r['periode'])) if r['periode'] else ''}</div>
<h1>{_e(r['titre'])}</h1><p class="chapo">{_e(r['resume'])}</p>{alerte}
<div class="detail"><div>{vide}
{bloc('Contexte', _paragraphes(r['contexte']))}
{bloc('Objectifs', ('<ul>' + ''.join(f'<li>{_e(x)}</li>' for x in r['objectifs']) + '</ul>') if r['objectifs'] else '')}
{bloc('Étapes de réalisation', ('<ol>' + ''.join(f'<li>{_e(x)}</li>' for x in r['etapes']) + '</ol>') if r['etapes'] else '')}
{bloc('Résultat', _paragraphes(r['resultat']))}
</div><aside>
<div class="carte"><h3>Environnement technique</h3>{_etiquettes(r['technos']) or '<p>—</p>'}</div>
<div class="carte" style="margin-top:16px"><h3>Documents et productions</h3>{docs or '<p>Ajoute-les dans le dossier documents/.</p>'}</div>
</aside></div>
<h2>Compétences du bloc 1 mobilisées</h2><p>Avec les indicateurs du référentiel correspondants.</p><div class="carte">{comp}</div>
<div class="boutons">{prec}{suiv}</div>"""
    return _gabarit(p, _fichier_realisation(i, r), r["titre"], corps, r["resume"])


def _lignes_tableau(c) -> str:
    out = []
    for titre, cadres in SECTIONS_TABLEAU:
        out.append(f'<tr class="section"><td colspan="8">{_e(titre)}</td></tr>')
        lignes = [r for r in c["realisations"] if r["cadre"] in cadres]
        if not lignes:
            out.append('<tr><td>&nbsp;</td><td></td>' + "<td></td>" * 6 + "</tr>")
        for r in lignes:
            if r.get("manquante"):              # une idée de réalisation n'est jamais cochée dans le tableau officiel
                out.append(f'<tr><td></td><td><i>{A_COMPLETER} : {_e(r["titre"])}</i></td>' + "<td></td>" * 6 + "</tr>")
                continue
            docs = ("<br><small>" + _e(", ".join(r["documents"])) + "</small>") if r["documents"] else ""
            out.append(f'<tr><td>{_e(r["periode"])}</td><td><b>{_e(r["titre"])}</b>{docs}</td>' +
                       "".join(f'<td class="ok">{"X" if n in r["competences"] else ""}</td>' for n in NUMEROS) + "</tr>")
    return "".join(out)


def _tableau(c) -> str:
    tete = "".join(f'<th title="{_e(x["titre"])}">C{x["n"]}<br>{_e(x["titre"])}</th>' for x in COMPETENCES)
    return (f'<div class="defile"><table class="synthese"><thead><tr><th>Période</th><th>Réalisation professionnelle '
            f'(intitulé, documents et productions associés)</th>{tete}</tr></thead><tbody>{_lignes_tableau(c)}</tbody></table></div>')


def _page_competences(p, c) -> str:
    reals = c["realisations"]
    cartes = []
    for x in COMPETENCES:
        liees = [(i, r) for i, r in enumerate(reals) if x["n"] in r["competences"]]
        liens = "".join(f'<li><a href="{_fichier_realisation(i, r)}">{_e(r["titre"])}</a></li>' for i, r in liees) or "<li>—</li>"
        cartes.append(f'<div class="carte apparait"><span class="comp">C{x["n"]}</span><h3 style="margin-top:10px">{_e(x["titre"])}</h3>'
                      f'<details><summary>Indicateurs</summary><ul>{"".join(f"<li>{_e(i)}</li>" for i in x["indicateurs"])}</ul></details>'
                      f'<p class="cadre" style="margin:12px 0 4px">Mobilisée dans {len(liees)} réalisation{"s" if len(liees) > 1 else ""}</p><ul>{liens}</ul></div>')
    corps = f"""<h1 style="margin-top:48px">Compétences et <span class="grad">tableau de synthèse</span></h1>
<p class="chapo">Les six compétences du bloc 1 du BTS SIO et les réalisations dans lesquelles je les ai mobilisées (épreuve E5).</p>
<div class="boutons"><a class="btn plein" href="tableau-synthese.html">Version imprimable (PDF)</a><a class="btn" href="tableau_synthese.csv">Télécharger (CSV)</a></div>
<h2>Tableau de synthèse</h2>{_tableau(c)}
<h2>Détail par compétence</h2><div class="grille">{''.join(cartes)}</div>"""
    return _gabarit(p, "competences.html", "Compétences E5", corps)


def _page_tableau_imprimable(p, c) -> str:
    nom = _nom_complet(p)
    def champ(v):
        return _e(v) if v else "&nbsp;" * 24
    return f"""<!DOCTYPE html>
<html lang="fr"><head><meta charset="utf-8"><title>Tableau de synthèse E5 · {_e(nom)}</title>
<style>@page{{size:A4 landscape;margin:10mm}}body{{font:11px/1.35 Arial,sans-serif;color:#000;margin:16px}}h1{{font-size:15px;text-align:center;margin:0 0 4px}}
h2{{font-size:12px;text-align:center;margin:0 0 10px;font-weight:normal}}.id{{display:grid;grid-template-columns:1fr 1fr;gap:4px 24px;margin-bottom:10px}}
table{{width:100%;border-collapse:collapse}}th,td{{border:1px solid #000;padding:4px 5px;vertical-align:top}}th{{background:#e8e8e8;font-size:10px}}
td.ok{{text-align:center;font-weight:bold}}tr.section td{{background:#f2f2f2;font-weight:bold}}.imprimer{{margin:10px 0}}@media print{{.imprimer{{display:none}}}}</style></head>
<body><div class="imprimer"><button onclick="print()">Imprimer / Enregistrer en PDF</button> Vérifie avec le modèle officiel de ta session (annexe de la circulaire nationale du BTS SIO) avant de le rendre.</div>
<h1>BTS SERVICES INFORMATIQUES AUX ORGANISATIONS{(' · SESSION ' + _e(p['session'])) if p.get('session') else ''}</h1>
<h2>Épreuve E5 · Support et mise à disposition de services informatiques · Tableau de synthèse des réalisations professionnelles</h2>
<div class="id"><div><b>Nom et prénom :</b> {champ(" ".join(x for x in (p.get('nom', '').upper(), p.get('prenom')) if x))}</div><div><b>N° candidat :</b> {"&nbsp;" * 24}</div>
<div><b>Centre de formation :</b> {champ(p.get('etablissement'))}</div><div><b>Option :</b> {_e(p['option'])}</div>
<div><b>Adresse URL du portfolio :</b> {"&nbsp;" * 24}</div></div>
<table><thead><tr><th style="width:12%">Période</th><th>Réalisation professionnelle (intitulé, documents et productions associés)</th>
{''.join(f'<th style="width:9%">{_e(x["titre"])}</th>' for x in COMPETENCES)}</tr></thead><tbody>{_lignes_tableau(c)}</tbody></table>
</body></html>
"""


def _csv(c) -> str:
    sortie = io.StringIO()
    w = csv.writer(sortie, delimiter=";")
    w.writerow(["Partie", "Période", "Réalisation professionnelle", "Documents et productions"] + [x["titre"] for x in COMPETENCES])
    for titre, cadres in SECTIONS_TABLEAU:
        for r in (r for r in c["realisations"] if r["cadre"] in cadres):
            if r.get("manquante"):
                continue
            w.writerow([titre, r["periode"], r["titre"], ", ".join(r["documents"])] + ["X" if n in r["competences"] else "" for n in NUMEROS])
    return "\ufeff" + sortie.getvalue()           # BOM : Excel ouvre les accents correctement


def _page_veille(p, c) -> str:
    v = c["veille"]
    articles = "".join(f'<div class="carte apparait"><h3>{_e(a["titre"])}</h3><p>{_e(a["resume"])}</p>'
                       + (f'<p><a href="{_e(a["url"])}" target="_blank" rel="noopener">Lire l\'article</a></p>' if a.get("url") else "")
                       + '</div>' for a in v["articles"]) \
        or ""
    corps = f"""<h1 style="margin-top:48px">Veille <span class="grad">technologique</span></h1>
<p class="chapo">Sujet suivi : <b>{_e(v['sujet'] or ("L'intelligence artificielle dans le développement logiciel" if p["option"] == "SLAM" else "La cybersécurité des petites organisations"))}</b></p>
{('<div class="carte">' + _paragraphes(v['pourquoi']) + '</div>') if v['pourquoi'] else ''}
<div class="grille" style="margin-top:22px"><div class="carte"><h3>Méthode et outils</h3>{_etiquettes(v['outils']) or '<p>Agrégateur RSS, alertes, newsletters.</p>'}</div>
{('<div class="carte"><h3>Sources</h3>' + _etiquettes(v['sources']) + '</div>') if v['sources'] else ''}</div>
{('<h2>Ce que je retiens</h2><div class="grille">' + articles + '</div>') if articles else ''}"""
    return _gabarit(p, "veille.html", "Veille technologique", corps)


def _cv_pdf(p) -> str:
    cv = (p.get("cv") or "").strip().strip('"')
    return cv if cv.lower().endswith(".pdf") and os.path.isfile(cv) else ""


def _lien_cv(p) -> str:
    """Ton vrai CV (Canva, LinkedIn…) s'il existe, sinon le CV que HAPPY a rédigé (cv.html, imprimable en PDF)."""
    return "documents/cv.pdf" if _cv_pdf(p) else "cv.html"


def _page_cv(p, c) -> str:
    """CV d'une page, à partir de tout ce que HAPPY sait (imprimable : Ctrl+P › Enregistrer en PDF)."""
    nom = _nom_complet(p)
    coord = " · ".join(_e(x) for x in (p.get("email"), p.get("telephone"), p.get("ville"), p.get("linkedin"), p.get("github")) if x)
    stages = [r for r in c["realisations"] if r["cadre"].startswith("stage") and not r.get("manquante")]
    projets = [r for r in c["realisations"] if not r["cadre"].startswith("stage") and not r.get("manquante") and not r["a_completer"]][:5]
    def ligne(r):
        return (f'<div class="it"><b>{_e(r["titre"])}</b>{(" · " + _e(r["lieu"])) if r["lieu"] else ""}'
                f'<span>{_e(r["periode"])}</span><p>{_e(r["resume"])}</p></div>')
    tech = "".join(f'<p><b>{_e(g["domaine"])} :</b> {_e(", ".join(g["items"]))}</p>' for g in c["competences_tech"])
    return f"""<!DOCTYPE html>
<html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>CV · {_e(nom)}</title>
<style>@page{{size:A4;margin:14mm}}body{{font:13px/1.45 system-ui,"Segoe UI",Arial,sans-serif;color:#111;max-width:800px;margin:24px auto;padding:0 20px}}
h1{{margin:0;font-size:28px}}.sous{{color:{COULEURS[p['couleur']][0]};font-weight:600;margin:2px 0 6px}}.coord{{color:#555;font-size:12px}}
h2{{font-size:14px;text-transform:uppercase;letter-spacing:.06em;color:{COULEURS[p['couleur']][0]};border-bottom:2px solid currentColor;padding-bottom:3px;margin:20px 0 8px}}
.it{{margin-bottom:8px}}.it span{{float:right;color:#666;font-size:12px}}.it p{{margin:2px 0 0}}.imprimer{{margin-bottom:14px}}@media print{{.imprimer{{display:none}}body{{margin:0}}}}</style></head>
<body><div class="imprimer"><button onclick="print()">Imprimer / Enregistrer en PDF</button> <a href="index.html">← Portfolio</a></div>
<h1>{_e(nom)}</h1><div class="sous">Étudiant en BTS SIO option {_e(p['option'])}{(' · ' + _e(p['etablissement'])) if p.get('etablissement') else ''}</div>
<div class="coord">{coord}</div>
{('<h2>Profil</h2><p>' + _e(c['presentation']) + '</p>') if c['presentation'] else ''}
<h2>Formation</h2><div class="it"><b>BTS SIO option {_e(p['option'])}</b>{(' · ' + _e(p['etablissement'])) if p.get('etablissement') else ''}<span>{('Session ' + _e(p['session'])) if p.get('session') else ''}</span></div>
{('<h2>Expériences en entreprise</h2>' + ''.join(ligne(r) for r in stages)) if stages else ''}
{('<h2>Projets</h2>' + ''.join(ligne(r) for r in projets)) if projets else ''}
<h2>Compétences techniques</h2>{tech}
{('<h2>Certifications</h2><p>' + _e(', '.join(c['certifications'])) + '</p>') if c['certifications'] else ''}
{('<h2>Objectif</h2><p>' + _e(c['projet_pro']) + '</p>') if c['projet_pro'] else ''}
</body></html>
"""


def _page_contact(p, c) -> str:
    liens = []
    if p.get("email"):
        liens.append(f'<a class="btn plein" href="mailto:{_e(p["email"])}">✉ {_e(p["email"])}</a>')
    if p.get("telephone"):
        liens.append(f'<a class="btn" href="tel:{_e(re.sub(r"[^0-9+]", "", p["telephone"]))}">☎ {_e(p["telephone"])}</a>')
    if p.get("linkedin"):
        liens.append(f'<a class="btn" href="{_e(p["linkedin"])}" rel="noopener" target="_blank">LinkedIn</a>')
    if p.get("github"):
        liens.append(f'<a class="btn" href="{_e(p["github"])}" rel="noopener" target="_blank">GitHub</a>')
    corps = f"""<h1 style="margin-top:48px">Me <span class="grad">contacter</span></h1>
<p class="chapo">{'Recherche de stage, d’alternance ou simple question : écrivez-moi.' if not c['projet_pro'] else _e(c['projet_pro'])}</p>
<div class="boutons">{''.join(liens)}</div>
<div class="carte" style="margin-top:28px"><h3>Documents</h3><p><a href="{_lien_cv(p)}">Curriculum vitæ</a> · <a href="tableau-synthese.html">Tableau de synthèse E5</a></p></div>"""
    return _gabarit(p, "contact.html", "Contact", corps)


def _lisezmoi(p, c, reste, sources=()) -> str:
    l = [f"# Portfolio BTS SIO {p['option']} de {_nom_complet(p)}", "",
         f"Généré par HAPPY le {time.strftime('%d/%m/%Y à %H:%M')}. Site statique : ouvre `index.html` dans ton navigateur.", "",
         "## Ce que HAPPY a utilisé", ""] + [f"- {x}" for x in (sources or ["Ton profil seulement"])] + [
         "", "## Reste à compléter", ""] + [f"- [ ] {x}" for x in reste] + [
         "", "## Mettre en ligne gratuitement (GitHub Pages)", "",
         "1. Crée un dépôt public nommé `ton-pseudo.github.io` sur GitHub.",
         "2. Dépose tout le contenu de ce dossier à la racine du dépôt (bouton « Add file › Upload files »).",
         "3. Ouvre `https://ton-pseudo.github.io` après une minute, puis reporte cette adresse dans le tableau de synthèse.", "",
         "Le tableau de synthèse imprimable est `tableau-synthese.html` (Ctrl+P › Enregistrer en PDF). "
         "Compare-le au modèle officiel de ta session (annexe de la circulaire nationale du BTS SIO) avant de le rendre.", ""]
    return "\n".join(l)


def construire_site(p: dict, c: dict, dossier: str, reste: list, sources=()) -> dict:
    os.makedirs(os.path.join(dossier, "assets"), exist_ok=True)
    os.makedirs(os.path.join(dossier, "documents"), exist_ok=True)
    a, b = COULEURS[p["couleur"]]
    fichiers = {
        "assets/style.css": CSS % {"a": a, "b": b}, "assets/site.js": JS,
        "index.html": _page_accueil(p, c), "parcours.html": _page_parcours(p, c), "bts-sio.html": _page_bts(p, c),
        "realisations.html": _page_realisations(p, c), "competences.html": _page_competences(p, c),
        "veille.html": _page_veille(p, c), "contact.html": _page_contact(p, c), "cv.html": _page_cv(p, c),
        "tableau-synthese.html": _page_tableau_imprimable(p, c), "tableau_synthese.csv": _csv(c),
        "LISEZMOI.md": _lisezmoi(p, c, reste, sources),
        "documents/LISEZMOI.txt": "Dépose ici ton CV (cv.pdf) et les documents de tes réalisations "
                                  "(cahiers des charges, captures, guides utilisateur, code source).\n",
    }
    for i, r in enumerate(c["realisations"]):
        fichiers[_fichier_realisation(i, r)] = _page_realisation(p, c, i, r)
    if _cv_pdf(p):                                  # ton CV (Canva, LinkedIn…) : le bouton « Mon CV » le télécharge
        shutil.copyfile(_cv_pdf(p), os.path.join(dossier, "documents", "cv.pdf"))
    for rel, texte in fichiers.items():
        with open(os.path.join(dossier, *rel.split("/")), "w", encoding="utf-8", newline="\n") as f:
            f.write(texte)
    with open(os.path.join(dossier, "contenu.json"), "w", encoding="utf-8") as f:   # pour le refaire ou le retoucher
        json.dump({"profil": p, "contenu": c}, f, ensure_ascii=False, indent=1)
    return {"fichiers": sorted(fichiers) + ["contenu.json"]}


def _zipper(dossier: str) -> str:
    archive = dossier.rstrip("/\\") + ".zip"
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as z:
        for racine, _d, fichiers in os.walk(dossier):
            for f in fichiers:
                chemin = os.path.join(racine, f)
                z.write(chemin, os.path.relpath(chemin, dossier))
    return archive


def dossier_portfolios() -> str:
    import happy_chemins
    d = os.path.join(happy_chemins.dossier_documents(), "Portfolios")
    os.makedirs(d, exist_ok=True)
    return d


# ---------------------------------------------------------------- tâche complète
def generer(profil: dict, dire=lambda m, x=None: None, avec_ia: bool = True) -> dict:
    """Profil -> site complet sur le disque. Synchrone (lancer() l'exécute en arrière-plan)."""
    p = nettoyer_profil(profil)
    rapport = {"ia": False, "problemes_corriges": [], "tours": []}
    contenu = None
    auto = p.get("auto") == OUI
    sources = rassembler(p, lambda m: dire(m, None))
    rapport["sources"] = sources["resumes"]
    p, complete = completer_profil(p, sources.get("deduit") or {}, sources.get("texte") or "")
    if complete:
        rapport["sources"].append("Deviné dans tes sources : " + ", ".join(complete))
    if auto and _oui(p.get("src_recherche")) and not (p.get("valides") or "").strip():
        dire("Je cherche ce qui parle de toi sur internet…", None)
        try:                                           # mode « tout seul » : seuls les résultats SÛREMENT à toi servent
            fiables = [r["url"] for r in chercher_sur_moi(p)["resultats"] if resultat_fiable(r, p)]
            with _verrou:
                _etat["a_valider"] = []
            if fiables:
                p = dict(p, valides="\n".join(fiables))
                t, r_ = _depuis_valides(p)
                if t:
                    sources["texte"] += "\n\nPAGES À SON SUJET (son nom et sa formation y figurent) :\n" + t
                    rapport["sources"].append(r_.replace("validée(s) par toi", "sûrement à toi"))
        except Exception as e:
            _core.logger.warning("Portfolio : recherche sur internet impossible (%s).", e)
    cv_actuel = (p.get("cv") or "").strip().strip('"')
    if not (cv_actuel.lower().endswith(".pdf") and os.path.isfile(cv_actuel)) and sources.get("cv_pdf"):
        p = dict(p, cv=sources["cv_pdf"])          # le CV de ton LinkedIn devient « Télécharger mon CV »
    proposes = {k: v for k, v in (sources.get("contact") or {}).items() if v and v != p.get(k)}
    if auto and proposes:                              # tu l'as voulu : tes coordonnées de ton CV / LinkedIn vont dans Contact
        p = dict(p, **{k: v for k, v in proposes.items() if not p.get(k)})
        try:
            enregistrer_profil(nettoyer_profil(p))
        except OSError as e:
            _core.logger.warning("Les coordonnées du portfolio n'ont pas été enregistrées : %s", e)
        rapport["sources"].append("Contact : " + ", ".join(v for v in proposes.values()) + " (de ton CV / LinkedIn)")
        proposes = {}
    with _verrou:
        _etat["contact_trouve"] = proposes
    infos_ia = sources.get("texte") or ""
    if avec_ia and _core.ia_disponible() and (_oui(p.get("src_web")) or _oui(p.get("src_recherche"))):
        try:                                           # une collectivité n'est pas une ESN : HAPPY se renseigne d'abord
            t, r_ = rechercher_organisations(sources.get("texte") or "", lambda m: dire(m, None))
            if t:
                sources["texte"] += "\n\n" + t
                rapport["sources"].append(r_)
        except Exception as e:
            _core.logger.warning("Portfolio : recherche sur les organisations impossible (%s).", e)
        try:                                           # une vraie veille : des articles récents sur ton sujet
            t, r_ = rechercher_veille(p, lambda m: dire(m, None))
            if t:
                sources["texte"] += "\n\n" + t
                rapport["sources"].append(r_)
        except Exception as e:
            _core.logger.warning("Portfolio : recherche pour la veille impossible (%s).", e)
    if avec_ia and _core.ia_disponible():
        try:
            recherches = sources["texte"][len(infos_ia):][:8000]  # jamais coupées, même si tes sources sont très longues
            contenu, r_ia = rediger(p, lambda m: dire(m, None), infos_ia[:18000 - len(recherches)] + recherches)
            rapport.update(ia=True, tours=r_ia["tours"])
            p, complete2 = completer_profil(p, r_ia.get("profil_deduit") or {}, sources.get("texte") or "")
            if complete2:
                rapport["sources"].append("Deviné dans tes sources : " + ", ".join(complete2))
        except Exception as e:
            _core.logger.warning("Portfolio : contenu de l'IA inutilisable (%s), contenu type à la place.", e)
            rapport["erreur_ia"] = str(e)[:200]
    if contenu is None:
        contenu = valider(contenu_de_secours(p, sources), p)
    dire("Contrôles du référentiel…", 0.8)
    rapport["problemes_corriges"] = controles(contenu, p)
    contenu, reste = finaliser(contenu, p, sources["texte"])
    rapport["reste"] = reste
    if proposes:
        reste.insert(0, "Contact : j'ai trouvé " + " et ".join(f"ton {'e-mail' if k == 'email' else 'numéro'} ({v})" for k, v in proposes.items())
                     + ". Confirme dans l'Atelier pour l'afficher sur le site (il sera public).")
    rapport["couverture"] = {n: sum(1 for r in contenu["realisations"] if n in r["competences"] and not r.get("manquante"))
                             for n in NUMEROS}
    dire("Construction du site…", 0.9)
    nom = _slug(_nom_complet(p)) if p.get("prenom") or p.get("nom") else "portfolio"
    dossier = os.path.join(dossier_portfolios(), f"portfolio_bts_sio_{p['option'].lower()}_{nom}"[:80])
    if os.path.isdir(dossier):                        # l'ancienne version est gardée à côté, jamais écrasée sans copie
        ancien = dossier + time.strftime("_avant_%Y-%m-%d_%Hh%M")
        if not os.path.exists(ancien):
            shutil.move(dossier, ancien)
        else:
            shutil.rmtree(dossier)
    if not auto and _oui(p.get("src_recherche")) and not (p.get("valides") or "").strip():
        dire("Je cherche ce qui parle de toi sur internet (à valider)…", 0.92)
        try:
            prop = chercher_sur_moi(p)
            if prop["resultats"]:
                reste.insert(0, f"Internet : {len(prop['resultats'])} résultat(s) à valider dans l'Atelier (coche ceux qui sont "
                                "vraiment toi, puis « Utiliser et refaire »). Rien n'a été utilisé sans ton accord.")
        except Exception as e:
            _core.logger.warning("Portfolio : recherche sur internet impossible (%s).", e)
    construire_site(p, contenu, dossier, reste, sources["resumes"])
    archive = _zipper(dossier)
    n = sum(1 for r in contenu["realisations"] if not r.get("manquante"))
    couv = sum(1 for v in rapport["couverture"].values() if v)
    phrase = "les 6 compétences du bloc 1 couvertes" if couv == 6 else f"{couv}/6 compétences du bloc 1 couvertes (idées pour les autres dans LISEZMOI)"
    return {"ok": True, "dossier": dossier, "index": os.path.join(dossier, "index.html"), "archive": archive,
            "rapport": rapport, "realisations": n,
            "message": f"Ton portfolio BTS SIO {p['option']} est prêt : {n} réalisations, {phrase}, "
                       "tableau de synthèse E5 inclus." + ("" if auto else f" {len(reste)} remarque(s) dans le LISEZMOI.")}


def lancer(profil=None, demande: str = "", avec_ia: bool = True) -> dict:
    """En arrière-plan, une seule génération à la fois. Le profil fourni est retenu pour la prochaine fois."""
    p = lire_profil()
    if isinstance(profil, dict):
        p.update({k: v for k, v in profil.items() if k in CHAMPS_PROFIL and v is not None})
    explicite = infos_depuis_demande(demande)
    p.update(explicite)
    p = nettoyer_profil(p)
    if demande and not p["auto"] and not any(k.startswith("src_") for k in explicite):
        # Première demande « fais-moi un portfolio » : UNE question, puis HAPPY fait le nécessaire à chaque fois.
        with _verrou:
            _etat["question_auto"] = {"demande": demande, "t": time.time(), "tour": _tour[0]}
        _evenement()
        return {"ok": True, "question": True, "message": QUESTION_AUTO}
    if p["auto"] == OUI:
        for k in SOURCES_AUTO:
            p[k] = OUI
    with _verrou:
        _etat["question_auto"] = None
        if _etat["en_cours"]:
            return {"ok": False, "message": "Un portfolio est déjà en cours de fabrication."}
        _etat.update(en_cours=True, etape="Préparation…", progression=0.05, message="", rapport=None, t=time.time())
    try:
        enregistrer_profil(p)
    except OSError:
        _core.logger.warning("Portfolio : profil non enregistré.")
    _evenement()

    def dire(m, x=None):
        _etat["etape"] = m
        if x is not None:
            _etat["progression"] = x
        else:
            _etat["progression"] = min(0.75, _etat["progression"] + 0.2)
        _evenement()

    def tache():
        try:
            r = generer(p, dire, avec_ia=avec_ia)
        except Exception as e:
            _core.logger.exception("Portfolio impossible.")
            r = {"ok": False, "message": f"Portfolio impossible : {e}"}
        _etat.update(en_cours=False, progression=1.0, etape="", message=r["message"], dossier=r.get("dossier", _etat["dossier"]),
                     index=r.get("index", _etat["index"]), archive=r.get("archive", _etat["archive"]), rapport=r.get("rapport"))
        _evenement()
        try:
            _core.notifier(("🎓 " if r.get("ok") else "") + r["message"], "info" if r.get("ok") else "alerte")
        except Exception:
            pass

    threading.Thread(target=tache, daemon=True, name="happy-portfolio").start()
    return {"ok": True, "message": f"Je construis ton portfolio BTS SIO {p['option']} (1 à 2 minutes) : rédaction, relecture par un "
                                   "autre modèle, contrôles du référentiel, puis le site. Je te préviens quand il est prêt."}


def ouvrir(quoi: str = "site") -> dict:
    cible = _etat["index"] if quoi == "site" else _etat["dossier"]
    if not cible or not os.path.exists(cible):
        return {"ok": False, "message": "Aucun portfolio généré pour l'instant."}
    try:
        if hasattr(os, "startfile"):
            os.startfile(cible)  # noqa
        else:
            import webbrowser
            webbrowser.open("file://" + cible)
        return {"ok": True, "message": "Ouvert."}
    except Exception as e:
        return {"ok": False, "message": f"Ouverture impossible : {e}"}


def _evenement():
    try:
        _core.evenement_interface("portfolio", portfolio=etat())
    except Exception:
        pass


# ---------------------------------------------------------------- branchement
_RE_DEMANDE = re.compile(r"\b(?:fais|fait|cr[ée]e|cr[ée]er|g[ée]n[èe]re|pr[ée]pare|construis|r[ée]alise|monte|refais)[- ]?(?:moi|nous)?\s+"
                         r"(?:un|mon|le|une nouvelle version de mon)\s+(?:site\s+)?port[eo]?folio\b", re.I)


def est_demande(texte: str) -> bool:
    return bool(_RE_DEMANDE.search(texte or ""))


SOURCES_AUTO = ("src_memoire", "src_pc", "src_web", "src_recherche", "src_linkedin")
QUESTION_AUTO = ("Je fais le nécessaire tout seul. Pour un portfolio vraiment précis, je peux lire ma mémoire de toi, tes projets "
                 "sur le PC, ton GitHub, ton LinkedIn, et chercher ton nom sur internet (tu cocheras ce qui est vraiment toi). "
                 "Tout en lecture seule. Je fais ça à chaque fois sans te redemander ? Réponds « oui », ou « non » pour "
                 "seulement ma mémoire.")
_RE_NON = re.compile(r"^(?:non|nan|pas question|seulement (?:ta|la) memoire)\b")
_tour = [0]                                              # n° de ton message (PC)


def nouveau_tour():
    _tour[0] += 1


def repondre_question(oui: bool) -> dict:
    """Ta réponse à la question « je fais le nécessaire à chaque fois ? » : retenue, puis le portfolio part."""
    q = _etat.get("question_auto") or {}
    p = lire_profil()
    p["auto"] = OUI if oui else "non"
    enregistrer_profil(nettoyer_profil(p))
    with _verrou:
        _etat["question_auto"] = None
    r = lancer(None, q.get("demande") or "")
    if r.get("ok"):
        r["message"] = ("D'accord, je fais le nécessaire à chaque fois. " if oui else "D'accord, seulement ma mémoire. ") + r["message"]
    return r


def reponse_en_attente(texte: str):
    """« oui » / « non » à la question du portfolio, où qu'il soit tapé ou dit (voix, Atelier, Chat IA). None sinon.
    Seulement au message juste après : ensuite, redemande ton portfolio ou réponds avec les boutons."""
    q = _etat.get("question_auto")
    if not q or q.get("passee") or time.time() - q["t"] >= 900 or est_demande(texte):
        return None
    dit = reponse(texte, 1, non=_RE_NON) if _tour[0] - q.get("tour", _tour[0]) <= 1 else ""
    if dit:
        return repondre_question(dit == "oui")
    q["passee"] = True                                   # tu parles d'autre chose : un « oui » plus tard n'est plus pour elle
    return None


def traiter_reflexe(t: str, original: str = ""):
    texte = original or t or ""
    r = reponse_en_attente(texte)
    if r is not None:
        return r["message"]
    if not est_demande(texte):
        return None
    return lancer(None, texte)["message"]


def etat() -> dict:
    rap = _etat.get("rapport") or {}
    return {"en_cours": _etat["en_cours"], "etape": _etat["etape"], "progression": _etat["progression"],
            "message": _etat["message"], "dossier": _etat["dossier"], "index": _etat["index"],
            "archive": os.path.basename(_etat["archive"] or ""), "profil": lire_profil() if _core else {},
            "question": QUESTION_AUTO if _etat.get("question_auto") else "",
            "a_valider": _etat.get("a_valider") or [], "contact_trouve": _etat.get("contact_trouve") or {},
            "competences": [{"n": c["n"], "titre": c["titre"]} for c in COMPETENCES],
            "rapport": {"ia": rap.get("ia"), "reste": rap.get("reste") or [], "couverture": rap.get("couverture") or {},
                        "sources": rap.get("sources") or [],
                        "tours": len(rap.get("tours") or [])} if rap else None}


def regler(cle: str, valeur=None) -> dict:
    if cle == "lancer":
        v = valeur if isinstance(valeur, dict) else {}
        return lancer(v.get("profil") if isinstance(v.get("profil"), dict) else v, str(v.get("demande") or ""))
    if cle == "profil":
        p = lire_profil()
        if isinstance(valeur, dict):
            p.update({k: v for k, v in valeur.items() if k in CHAMPS_PROFIL})
        p = nettoyer_profil(p)
        enregistrer_profil(p)
        return {"ok": True, "message": "Profil du portfolio enregistré.", "profil": p}
    if cle == "chercher_moi":                      # propositions seulement : rien n'est utilisé avant ta validation
        p = lire_profil()
        if isinstance(valeur, dict):
            p.update({k: v for k, v in valeur.items() if k in CHAMPS_PROFIL})
        return chercher_sur_moi(nettoyer_profil(p))
    if cle == "valider":                           # les adresses que TU as cochées, puis on refait le portfolio
        urls = [u for u in (valeur if isinstance(valeur, list) else []) if isinstance(u, str) and u.startswith(("http://", "https://"))]
        p = lire_profil()
        p["valides"] = "\n".join(dict.fromkeys([u.strip() for u in (p.get("valides") or "").split("\n") if u.strip()] + urls))
        p["src_recherche"] = OUI
        with _verrou:
            _etat["a_valider"] = []
        return lancer(p)
    if cle == "auto":                              # boutons Oui / Non de l'Atelier
        return repondre_question(_oui(valeur))
    if cle == "contact":                           # TU choisis ce qui s'affiche sur la page Contact (site public)
        v = valeur if isinstance(valeur, dict) else {}
        p = lire_profil()
        for k in ("email", "telephone"):
            if v.get(k) is not None:
                p[k] = str(v[k])
        with _verrou:
            _etat["contact_trouve"] = {}
        return lancer(p)
    if cle == "connecter_linkedin":                # avant de générer : se connecter tranquillement, sans minuterie
        def tache():
            try:
                connecter_linkedin()
                _core.notifier("Connexion LinkedIn enregistrée dans le navigateur de HAPPY : coche « Lire mon profil LinkedIn ».", "info")
            except Exception as e:
                _core.notifier(f"Connexion LinkedIn impossible : {e}. L'export PDF de ton profil marche aussi.", "alerte")
        threading.Thread(target=tache, daemon=True, name="happy-portfolio-linkedin").start()
        return {"ok": True, "message": "Connecte-toi à LinkedIn dans la fenêtre qui s'ouvre, puis ferme-la."}
    if cle in ("ouvrir", "ouvrir_dossier"):
        return ouvrir("site" if cle == "ouvrir" else "dossier")
    return {"ok": False, "message": "Action inconnue."}


def enregistrer(core):
    import sys
    global _core
    _core = core
    core.MODULES.append(sys.modules[__name__])
