import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# GitHub Manager : domaine de compétence natif (happy_domaines + happy_github). Un FAUX GitHub en mémoire remplace
# l'API (aucun appel réseau) ; un faux modèle rédige. On vérifie : branchement dans tous les contrôles de HAPPY,
# connexion et coffre, lecture et analyse, préparation, « oui » obligatoire avant publication, branche + demande de
# fusion sans toucher à la branche principale, vérification après publication et retour en arrière, annulation,
# secrets refusés, erreurs de GitHub, mission complète en tâche de fond.
import sys, os, time, json, base64, hashlib, re, datetime
os.environ["HOME"] = os.path.abspath("home_gh_%d" % int(time.time())); os.makedirs(os.environ["HOME"], exist_ok=True)
os.environ["USERPROFILE"] = os.environ["HOME"]          # Windows : « ~ » vient de USERPROFILE
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE", "JARVIS_SANS_BILAN"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE)
from types import SimpleNamespace as NS
import happy as j
G = j._github
import happy_registre as R, happy_agent as A, happy_taches_fond as T, happy_coffre as C, happy_permissions as P
j._local = None
j.CONFIG["github_utiliser_gh"] = False            # jamais le vrai GitHub CLI de la machine de test
T.ATTENTE_OUI_S = 30
j.pousser_alerte = lambda t, **k: None
j.pousser_question = lambda *a, **k: "cle"
j.notifier = lambda *a, **k: None
j._alerter = lambda t, **k: None
j.parler = lambda t: None

JETON = "github_pat_" + "A1b2C3d4E5" * 6


# ====================================================================== faux GitHub
def sha_blob(t):
    o = t if isinstance(t, bytes) else t.encode("utf-8")
    return hashlib.sha1(b"blob %d\0" % len(o) + o).hexdigest()


class FauxGitHub:
    def __init__(self):
        self.appels = []
        self.anonymes = 0
        self.panne = {}          # route -> liste de codes à renvoyer d'abord
        self.corrompre_blobs = False
        self.n = 0
        self.depots = {}
        self.pulls = {}
        self.ajouter("flo-dev/HAPPY", "Python", {"README.md": "# HAPPY\nMon assistant.\n", "happy.py": "import pywebview\nprint('HAPPY')\n",
                                                  "requirements.txt": "pywebview\ngroq\nrequests\n", "tests/test_a.py": "def test_a():\n    assert 1\n",
                                                  "web/index.html": "<html></html>\n"}, description="", topics=[])
        self.ajouter("flo-dev/site-bts", "HTML", {"index.html": "<html>BTS</html>\n", ".env": "MDP=1\n"}, description="Mon site", topics=["html"])
        self.ajouter("flo-dev/notes-privees", "Markdown", {"README.md": "# Secret\n"}, prive=True, description="privé")
        self.ajouter("flo-dev/fork-truc", "C", {"a.c": "int main(){}\n"}, fork=True)

    def sha(self):
        self.n += 1
        return hashlib.sha1(str(self.n).encode()).hexdigest()

    def ajouter(self, nom, langage, fichiers, description="", topics=None, prive=False, fork=False):
        c = self.sha()
        self.depots[nom] = {"info": {"full_name": nom, "name": nom.split("/")[1], "private": prive, "fork": fork, "archived": False,
                                     "description": description, "topics": topics or [], "homepage": "", "license": None,
                                     "default_branch": "main", "html_url": "https://github.com/" + nom, "language": langage,
                                     "stargazers_count": 2, "pushed_at": datetime.date.today().isoformat() + "T10:00:00Z"},
                            "branches": {"main": c}, "commits": {c: {"tree": c, "fichiers": dict(fichiers), "parents": []}},
                            "trees": {c: dict(fichiers)}, "blobs": {}}

    def rep(self, code, donnees=None, entetes=None):
        texte = "" if donnees is None else json.dumps(donnees)
        return NS(status_code=code, text=texte, json=lambda: json.loads(texte or "null"), headers=entetes or {})

    def __call__(self, methode, url, headers=None, json=None, params=None, timeout=None):
        chemin = url.replace("https://api.github.com", "")
        self.appels.append((methode, chemin.split("?")[0]))
        assert url.startswith("https://api.github.com/"), url
        anonyme = "Authorization" not in headers
        if not anonyme and headers.get("Authorization") != "Bearer " + JETON:
            return self.rep(401, {"message": "Bad credentials"})
        if anonyme:                              # visiteur : lectures publiques seulement
            self.anonymes += 1
            mo = re.match(r"^/repos/([^/]+/[^/]+)", chemin)
            if methode != "GET" or chemin.startswith("/user") and not chemin.startswith("/users/") or \
                    (mo and self.depots.get(mo.group(1), {}).get("info", {}).get("private")):
                return self.rep(404 if mo else 401, {"message": "Requires authentication"})
        for motif, codes in list(self.panne.items()):
            if re.search(motif, methode + " " + chemin) and codes:
                code = codes.pop(0)
                if code == "reseau":
                    raise ConnectionError("coupé")
                return self.rep(code, {"message": "panne simulée"}, {"X-RateLimit-Remaining": "0", "X-RateLimit-Reset": "0"} if code == 403 else {})
        return self.router(methode, chemin, json or {}, params or {})

    def router(self, m, c, corps, params):
        if c == "/user" and m == "GET":
            return self.rep(200, {"login": "flo-dev", "name": "Flo", "html_url": "https://github.com/flo-dev", "bio": "Étudiant BTS SIO", "followers": 3})
        if c == "/users/flo-dev" and m == "GET":
            return self.rep(200, {"login": "flo-dev", "name": "Flo", "html_url": "https://github.com/flo-dev", "bio": "Étudiant BTS SIO"})
        if c == "/users/flo-dev/repos" and m == "GET":
            return self.rep(200, [d["info"] for d in self.depots.values() if not d["info"]["private"]])
        if c == "/user/repos" and m == "GET":
            liste = [d["info"] for d in self.depots.values()]
            debut = (params.get("page", 1) - 1) * 100
            return self.rep(200, liste[debut:debut + 100])
        if c == "/user/repos" and m == "POST":
            nom = "flo-dev/" + corps["name"]
            self.ajouter(nom, None, {"README.md": "# " + corps["name"] + "\n"}, description=corps.get("description", ""))
            return self.rep(201, self.depots[nom]["info"])
        exact = {k.lower(): k for k in self.depots}                 # GitHub ne regarde pas les majuscules des noms
        c = re.sub(r"^/repos/([^/]+/[^/]+)", lambda x: "/repos/" + exact.get(x.group(1).lower(), x.group(1)), c)
        mo = re.match(r"^/repos/([^/]+/[^/]+)(/.*)?$", c)
        if not mo or mo.group(1) not in self.depots:
            return self.rep(404, {"message": "Not Found"})
        d, reste = self.depots[mo.group(1)], mo.group(2) or ""
        if reste == "" and m == "GET":
            return self.rep(200, d["info"])
        if reste == "" and m == "PATCH":
            d["info"].update(corps)
            return self.rep(200, d["info"])
        if reste == "/topics" and m == "PUT":
            d["info"]["topics"] = sorted(corps["names"])      # GitHub les range à sa façon
            return self.rep(200, {"names": corps["names"]})
        if reste == "/languages":
            return self.rep(200, {d["info"]["language"] or "Markdown": 1000, "HTML": 200})
        mt = re.match(r"^/git/trees/(.+)$", reste)
        if mt and m == "GET":
            cle = mt.group(1)
            fichiers = d["trees"][cle] if cle in d["trees"] and cle not in d["branches"] else d["commits"][d["branches"][cle]]["fichiers"]
            dossiers = sorted({"/".join(p.split("/")[:i]) for p in fichiers for i in range(1, p.count("/") + 1)})
            arbre = [{"path": p, "type": "blob", "size": len(v), "sha": sha_blob(v)} for p, v in fichiers.items()]
            return self.rep(200, {"tree": arbre + [{"path": x, "type": "tree"} for x in dossiers]})
        mc = re.match(r"^/contents/(.+)$", reste)
        if mc and m == "GET":
            ref = params.get("ref") or "main"
            commit = d["branches"].get(ref) or ref
            fichiers = d["commits"][commit]["fichiers"]
            p = mc.group(1)
            if p not in fichiers:
                return self.rep(404, {"message": "Not Found"})
            brut = fichiers[p] if isinstance(fichiers[p], bytes) else fichiers[p].encode()
            return self.rep(200, {"type": "file", "sha": sha_blob(fichiers[p]), "content": base64.b64encode(brut).decode()})
        mr = re.match(r"^/git/ref/heads/(.+)$", reste)
        if mr and m == "GET":
            if mr.group(1) not in d["branches"]:
                return self.rep(404, {"message": "Not Found"})
            return self.rep(200, {"object": {"sha": d["branches"][mr.group(1)]}})
        if reste == "/commits" and m == "GET":
            liste, c = [], d["branches"].get(params.get("sha") or "main")
            while c and len(liste) < 100:
                liste.append({"sha": c, "commit": {"message": d["commits"][c].get("message", "Initial commit")}})
                c = (d["commits"][c].get("parents") or [None])[0]
            return self.rep(200, liste)
        mcm = re.match(r"^/git/commits/(.+)$", reste)
        if mcm and m == "GET":
            return self.rep(200, {"tree": {"sha": d["commits"][mcm.group(1)]["tree"]}})
        mb = re.match(r"^/git/blobs/(.+)$", reste)
        if mb and m == "GET":
            for v in d["commits"][d["branches"]["main"]]["fichiers"].values():
                if sha_blob(v) == mb.group(1):
                    return self.rep(200, {"content": base64.b64encode(v if isinstance(v, bytes) else v.encode()).decode()})
        if reste == "/git/blobs" and m == "POST":
            s = self.sha()
            if corps.get("encoding") == "base64":
                d["blobs"][s] = base64.b64decode(corps["content"]) + (b"CORROMPU" if self.corrompre_blobs else b"")
            else:
                d["blobs"][s] = corps["content"] + ("CORROMPU" if self.corrompre_blobs else "")
            return self.rep(201, {"sha": s})
        if reste == "/git/trees" and m == "POST":
            base = dict(d["trees"][corps["base_tree"]]) if corps.get("base_tree") else {}
            for e in corps["tree"]:
                if "content" not in e and e["sha"] is None:
                    base.pop(e["path"])
                    continue
                base[e["path"]] = e["content"] + ("CORROMPU" if self.corrompre_blobs else "") if "content" in e else d["blobs"][e["sha"]]
            s = self.sha()
            d["trees"][s] = base
            return self.rep(201, {"sha": s})
        if reste == "/git/commits" and m == "POST":
            s = self.sha()
            d["commits"][s] = {"tree": corps["tree"], "fichiers": dict(d["trees"][corps["tree"]]), "parents": corps["parents"], "message": corps["message"]}
            return self.rep(201, {"sha": s})
        if reste == "/git/refs" and m == "POST":
            d["branches"][corps["ref"].replace("refs/heads/", "")] = corps["sha"]
            return self.rep(201, {})
        md = re.match(r"^/git/refs/heads/(.+)$", reste)
        if md and m == "PATCH":
            d["branches"][md.group(1)] = corps["sha"]
            return self.rep(200, {})
        if md and m == "DELETE":
            d["branches"].pop(md.group(1), None)
            return self.rep(204)
        if reste == "/pulls" and m == "POST":
            n = len(self.pulls) + 1
            self.pulls[n] = {"number": n, "state": "open", "merged": False, "head": corps["head"], "base": corps["base"],
                             "title": corps["title"], "html_url": f"https://github.com/{mo.group(1)}/pull/{n}"}
            return self.rep(201, self.pulls[n])
        mp = re.match(r"^/pulls/(\d+)$", reste)
        if mp:
            pr = self.pulls[int(mp.group(1))]
            if m == "PATCH":
                pr.update(corps)
            return self.rep(200, pr)
        return self.rep(404, {"message": "route inconnue du faux GitHub : " + m + " " + reste})


GH = FauxGitHub()
G._transport = GH

# ====================================================================== faux modèle
REDACTIONS = []
TROP_LONG = []
INVENTE = []


def completion(messages, tache, **k):
    s = messages[0]["content"]
    u = messages[-1]["content"]
    if "traducteur" in s:
        contenu = ("# HAPPY\n\nAssistant vocal personnel en Python, avec une interface web locale.\n\n## Fonctionnalités\n- Voix\n- Agenda\n\n"
                   "## Installation\n`pip install -r requirements.txt`\n\n## Utilisation\n`python happy.py`\n\n## Captures\n[À COMPLÉTER : capture d'écran]\n\n## Licence\nÀ définir.\n")
    elif "README de PROFIL" in s:
        contenu = ("# Hi, I'm Flo\n\nBTS SIO student building HAPPY, a personal voice assistant in Python.\n\n## Projects\n"
                   "- [HAPPY](https://github.com/flo-dev/HAPPY) : voice assistant\n- [site-bts](https://github.com/flo-dev/site-bts) : my website\n\n"
                   "## Contact\n[À COMPLÉTER : LinkedIn]\n\n## En français\nÉtudiant en BTS SIO.\n")
    elif "README.md d'un dépôt" in s:
        REDACTIONS.append(("readme", "FAITS (analyse du dépôt)" in u, "pywebview" in u))
        piege = "SECRET" in s
        contenu = ("# HAPPY\n\nPersonal voice assistant written in Python, with a local web interface.\n\n## Features\n- Voice\n- Calendar\n\n"
                   "## Installation\n`pip install -r requirements.txt`\n\n## Usage\n`python happy.py`\n\n## Screenshots\n[À COMPLÉTER : screenshot]\n\n## License\nTo be defined.\n" + ("token = 'ghp_" + "x" * 36 + "'\n" if piege else ""))
    elif "Découpe-la en 2 à 6 étapes" in s:
        REDACTIONS.append(("plan", "DOMAINE GITHUB MANAGER" in s))
        contenu = json.dumps({"titre": "Préparer le GitHub", "etapes": ["Auditer le compte", "Rédiger le README", "Publier"]})
    elif "VÉRIFICATEUR" in s:
        contenu = json.dumps({"ok": True})
    elif "TÂCHE DE FOND" in s:
        n = sum(m["role"] == "assistant" for m in messages)
        if TROP_LONG:
            TROP_LONG.pop()
            raise RuntimeError("Error code: 413 - request too large for model")
        REDACTIONS.append(("etape", n, "DOMAINE GITHUB MANAGER" in s, "- github_publier(" in s and "[OUI" in s,
                           len(s), "lancer_application" in s))
        if INVENTE:
            INVENTE.append("RÉSULTATS DÉJÀ OBTENUS" in messages[1]["content"])
            fin = {"fin": True, "reponse": "J'ai analysé le compte. Hypothèses (car les données exactes n'étaient pas fournies) : "
                   "Dépôt 1 : happy-core – 120 ★."}
            contenu = json.dumps([{"etape": 1, "outil": "github_audit_compte", "arguments": {}}, fin][min(n, 1)])
            return NS(choices=[NS(message=NS(content=contenu, tool_calls=None), finish_reason="stop")], usage=None), None
        etapes = [{"etape": 1, "outil": "github_audit_compte", "arguments": {}},
                  {"etape": 2, "outil": "github_rediger_readme", "arguments": {"depot": "HAPPY"}},
                  {"etape": 3, "outil": "github_publier", "arguments": {"depot": "HAPPY", "titre": "README bilingue"}},
                  {"fin": True, "reponse": "README bilingue publié sur une branche, demande de fusion ouverte."}]
        contenu = json.dumps(etapes[min(n, len(etapes) - 1)])
    else:
        contenu = "# Document\n\n## Architecture\n" + "Le projet est organisé en modules Python. " * 12 + "\n"
    return NS(choices=[NS(message=NS(content=contenu, tool_calls=None), finish_reason="stop")], usage=None), None


j._orchestrateur.completion = completion


def outil(nom, **arguments):
    """Comme l'IA : l'appel passe par le Guardian et le registre de HAPPY."""
    appel = NS(function=NS(name=nom, arguments=json.dumps(arguments, ensure_ascii=False)))
    return str(j._executer_appel_outil(appel))


def tour(phrase):
    for m in j.MODULES:
        f = getattr(m, "nouveau_tour", None)
        f and f()
    for m in j.MODULES:
        f = getattr(m, "traiter_reflexe", None)
        if f:
            r = f(phrase.lower(), phrase)
            if r:
                return r
    return None


_TEMP = re.compile(r"(?:(?:/private)?(?:/tmp|/var/folders)|[A-Za-z]:\\(?:Users\\[^\s'\"]+?\\AppData|[^\s'\"]*?\\Temp))[^\s'\"]*")


def court(t, n=150):
    # chemins temporaires remplacés AVANT de couper : sous Windows ils sont bien plus longs
    return " ".join(_TEMP.sub("TEMP", str(t)).split())[:n]


print("=== 0) branchement : un domaine, tous les contrôles de HAPPY")
noms = [t["function"]["name"] for t in j.TOOLS if t["function"]["name"].startswith("github_")]
print("   outils :", len(noms), "| mission :", "github_mission" in noms)
print("   registre publier/annuler :", R.OUTILS["github_publier"][:2], R.OUTILS["github_annuler_publication"][:2])
print("   lecture / préparation :", R.OUTILS["github_analyser_depot"][:2], R.OUTILS["github_rediger_readme"][:2])
print("   Guardian :", P.classify_tool("github_publier"), P.classify_tool("github_lire_fichier"))
print("   plans figés : publier interdit", "github_publier" in A.INTERDITS, "| analyse permise", "github_analyser_depot" in A.LECTURE)
print("   tâches de fond : publier avec « oui »", "github_publier" in T.AVEC_OUI, "| mission exclue", "github_mission" in T.EXCLUS)
print("   téléphone : lecture", "github_analyser_depot" in j.OUTILS_DISTANT, "| publier", "github_publier" in j.OUTILS_DISTANT,
      "| mission", "github_mission" in j.OUTILS_DISTANT)
print("   outils proposés à l'IA seulement si on parle de GitHub :",
      bool([g for g in j.GROUPES_OUTILS_MODULES if isinstance(g[1], set) and "github_publier" in g[1]]))
print("   autres compétences intactes :", all(n in j.OUTILS_DISPONIBLES for n in ("confier_tache_fond", "proposer_plan", "utiliser_competence", "rediger_mail")))

print("=== 1) sans connexion : HAPPY lit comme un visiteur, prépare, mais ne publie pas")
print("  ", court(outil("github_compte"), 110))
print("   pseudo donné :", court(tour("Mon pseudo GitHub est flo-dev"), 170))
print("   retenu :", j.CONFIG.get("github_pseudo"), "| état :", {k: G.etat()[k] for k in ("connecte", "pseudo", "pseudo_origine")})
audit = outil("github_audit_compte")
print("   audit :", court(audit.splitlines()[0], 100), "| privé absent :", "notes-privees" not in audit)
print("   analyse :", court(outil("github_analyser_depot", depot="HAPPY").splitlines()[0], 80))
print("   préparer :", court(outil("github_proposer_metadonnees", depot="HAPPY", description="Assistant vocal"), 110))
print("   demande de « oui » :", court(outil("github_publier", depot="HAPPY"), 230))
print("   après « oui » :", court(tour("oui"), 200))
print("   rien d'écrit :", not [x for x in GH.appels if x[0] != "GET"], "| lectures anonymes :", GH.anonymes > 0)
print("   portfolio :", court(G.pour_portfolio("flo-dev", G._mes_depots()), 200))
print("   Atelier, rien coché :", G.regler("lancer", {"depots": [], "actions": ["readme"]})["message"])
print("   Atelier, liste :", [d["nom"] for d in G.regler("depots")["depots"]])
G.github_retirer_modification("HAPPY")
GH.appels.clear()
G._oublier_cache()

print("=== 1b) connexion et coffre")
print("   jeton invalide :", G.regler("jeton", "bonjour")["message"])
r = G.regler("jeton", "github_pat_" + "Z" * 60)
print("   jeton refusé par GitHub :", r["ok"], "| rien gardé :", C.lire("github") == "")
r = G.regler("jeton", JETON)
print("   bon jeton :", r["message"][:45])
brut = open(os.path.join(j.DOSSIER_DONNEES, "coffre.json"), encoding="utf-8").read()
print("   coffre : droits", oct(os.stat(os.path.join(j.DOSSIER_DONNEES, "coffre.json")).st_mode & 0o777) if os.name != "nt" else "0o600",
      "| jeton absent de config.json :", JETON not in open(os.path.join(j.DOSSIER_DONNEES, "config.json"), encoding="utf-8").read()
      if os.path.exists(os.path.join(j.DOSSIER_DONNEES, "config.json")) else True)
e = G.etat()
print("   état :", e["connecte"], e["login"], e["jeton_masque"], "| jeton dans l'état :", JETON in json.dumps(e))
print("  ", court(outil("github_compte"), 110))

print("=== 2) lire : dépôts, audit, analyse")
print("  ", court(outil("github_lister_depots"), 120))
audit = outil("github_audit_compte")
print("   audit, profil absent :", "ABSENT" in audit, "| .env signalé :", "⚠ secrets possibles : .env" in audit, "| fork ignoré :", "fork-truc" not in audit.split("Par dépôt")[1])
a = outil("github_analyser_depot", depot="happy")
for l in a.splitlines()[:7]:
    print("   |", court(l, 140))
print("   conseils :", court(a.split("À améliorer")[1], 150))
print("   privé non lu :", court(outil("github_analyser_depot", depot="notes-privees"), 70))
print("   lecture :", court(outil("github_lire_fichier", depot="HAPPY", chemin="happy.py"), 90))
print("   chemin piégé :", court(outil("github_lire_fichier", depot="HAPPY", chemin="../../etc/passwd"), 80))
print("   dépôt inconnu :", court(outil("github_analyser_depot", depot="inexistant"), 80))
print("   arborescence :", court(outil("github_explorer", depot="HAPPY"), 110))
q = outil("github_qualite_code", depot="HAPPY")
print("   qualité :", court(q.splitlines()[3], 130))

print("=== 3) préparer : README bilingue, rien en ligne")
avant_appels = [x for x in GH.appels if x[0] != "GET"]
r = outil("github_rediger_readme", depot="HAPPY")
print("  ", court(r, 200))
print("   rédigé à partir des faits du dépôt :", REDACTIONS[-1])
print("   aucune écriture sur GitHub :", [x for x in GH.appels if x[0] != "GET"] == avant_appels)
v = outil("github_voir_modifications", depot="HAPPY")
print("   diff :", court(v, 160))
print("   métadonnées :", court(outil("github_proposer_metadonnees", depot="HAPPY", description="Assistant vocal personnel (Python)", topics="python, assistant vocal, IA"), 160))
print("   sujets inventés :", court(G.github_proposer_metadonnees("site-bts", topics="html, genome-assembly, portfolio, haploidy-estimation"), 200))
G.github_retirer_modification("site-bts")
print("   secret dans un fichier :", court(outil("github_modifier_fichier", depot="HAPPY", chemin="config.py", contenu="cle = 'gsk_" + "a" * 40 + "'"), 120))

print("=== 4) publier : le « oui » de l'utilisateur, jamais celui de l'IA")
r = outil("github_publier", depot="HAPPY", titre="README bilingue")
print("   l'IA demande :", court(r, 330))
print("   rien en ligne avant le oui :", list(GH.depots["flo-dev/HAPPY"]["branches"]) == ["main"])
r = tour("oui")
print("   après « oui » :", court(r, 260))
d = GH.depots["flo-dev/HAPPY"]
branches = [b for b in d["branches"] if b != "main"]
print("   branche créée :", bool(branches) and branches[0].startswith("happy/readme-bilingue-"), "| main inchangée :",
      d["commits"][d["branches"]["main"]]["fichiers"]["README.md"] == "# HAPPY\nMon assistant.\n")
fb = d["commits"][d["branches"][branches[0]]]["fichiers"]
print("   sur la branche :", sorted(k for k in fb if k.startswith("README")), "| en-tête des langues :", fb["README.md"].splitlines()[0])
print("   demande de fusion :", GH.pulls[1]["head"] == branches[0], GH.pulls[1]["base"], "| sujets :", d["info"]["topics"])
print("   préparation vidée :", G.preparation() == {}, "| journal :", [(x["numero"], x["etat"]) for x in G._journal()])

print("=== 5) la préparation change après la demande de « oui » : rien n'est publié")
outil("github_modifier_fichier", depot="HAPPY", chemin="docs/NOTE.md", contenu="# Note\nversion 1\n")
print("   demande :", court(outil("github_publier", depot="HAPPY"), 90))
G.github_modifier_fichier("HAPPY", "docs/NOTE.md", "# Note\nversion 2 (changée en douce)\n")
print("   oui :", court(tour("oui"), 150))
print("   « oui » tout seul sans demande : rien", tour("oui") is None)

print("=== 6) conflit : le fichier a changé sur GitHub depuis la préparation")
outil("github_modifier_fichier", depot="HAPPY", chemin="happy.py", contenu="import pywebview\nprint('HAPPY 2')\n", raison="test")
main = d["branches"]["main"]
nouveau = GH.sha()
d["commits"][nouveau] = {"tree": nouveau, "fichiers": dict(d["commits"][main]["fichiers"], **{"happy.py": "print('modifié sur GitHub')\n"}), "parents": [main]}
d["trees"][nouveau] = d["commits"][nouveau]["fichiers"]
d["branches"]["main"] = nouveau
outil("github_publier", depot="HAPPY")
print("  ", court(tour("oui"), 170))
G.github_retirer_modification("HAPPY")

print("=== 7) vérification après publication : écart -> la branche créée est supprimée")
outil("github_modifier_fichier", depot="HAPPY", chemin="docs/A.md", contenu="# A\n")
GH.corrompre_blobs = True
outil("github_publier", depot="HAPPY")
print("  ", court(tour("oui"), 200))
GH.corrompre_blobs = False
print("   branches restantes :", len(d["branches"]), "(main + la publication n°1)", "| préparation gardée :", "docs/A.md" in G.preparation()["flo-dev/HAPPY"]["fichiers"])
G.github_retirer_modification("HAPPY")

print("=== 8) annuler la dernière publication (avec « oui »)")
print("   demande :", court(outil("github_annuler_publication"), 200))
print("  ", court(tour("oui"), 230))
print("   demande de fusion :", GH.pulls[1]["state"], "| branche supprimée :", branches[0] not in d["branches"], "| sujets remis :", d["info"]["topics"])
print("   « non » : ", court((outil("github_annuler_publication"), tour("non"))[1], 60))

print("=== 9) README de profil : le dépôt spécial est créé à la publication")
print("  ", court(outil("github_preparer_profil"), 200))
print("   demande :", court(outil("github_publier", depot="flo-dev/flo-dev"), 160))
print("  ", court(tour("oui"), 140))
print("   créé :", "flo-dev/flo-dev" in GH.depots, "| PR ouverte :", any(p["html_url"].endswith("flo-dev/flo-dev/pull/" + str(n)) for n, p in GH.pulls.items()))

print("=== 10) erreurs de GitHub : réessai, messages clairs, aucun secret")
G._oublier_cache()
GH.panne[r"GET /user/repos"] = [502, "reseau"]
print("   panne passagère :", court(outil("github_lister_depots"), 50))
G._oublier_cache()
GH.panne[r"GET /user$"] = [403]
print("   quota :", court(outil("github_compte"), 110))
G._oublier_cache()
GH.panne[r"GET /user$"] = [401]
print("   jeton révoqué :", court(outil("github_compte"), 120))
G._oublier_cache()
print("   masquage :", G.masquer("erreur avec " + JETON + " et ghp_" + "Q" * 36))
print("   README piégé par l'IA :", court(j.OUTILS_DISPONIBLES["github_rediger_readme"](depot="site-bts", public="recruteur SECRET"), 140))

print("=== 10b) portfolio : l'analyse du code de GitHub Manager enrichit la source GitHub")
import happy_portfolio
happy_portfolio._http_json = lambda url: [d["info"] for d in GH.depots.values() if not d["info"]["private"]]
t_pf, r_pf, _ = happy_portfolio._depuis_github("https://github.com/flo-dev")
print("  ", r_pf, "| analyse du code :", "Analyse du code par GitHub Manager" in t_pf, "| technos :", "pywebview" in t_pf)

print("=== 11) mission complète : « Prépare-moi mon GitHub »")
REDACTIONS.clear()
TROP_LONG.append(1)                      # le premier appel est refusé : « requête trop volumineuse »
r = tour("Prépare-moi mon GitHub")
print("  ", court(r, 120))
num = max(T._taches)
t0 = time.time()
while time.time() - t0 < 10 and T.detail(num).get("etat") != "attend_oui":
    time.sleep(0.05)
q = T.detail(num)
print("   domaine :", T._taches[num].get("domaine"), "| budget :", T._max_actions(T._taches[num]), "| consignes du domaine dans le plan :",
      ("plan", True) in REDACTIONS)
print("   pause avant publication :", q.get("etat"), "|", court((q.get("question") or {}).get("libelle", ""), 170))
print("   réponse :", court(tour("oui"), 60))
t0 = time.time()
while time.time() - t0 < 10 and T.detail(num).get("etat") not in ("terminee", "echec"):
    time.sleep(0.05)
q = T.detail(num)
print("   fin :", q.get("etat"), "|", court(q.get("resume"), 90))
print("   étapes vues par l'IA avec les consignes GitHub :", all(x[2] for x in REDACTIONS if x[0] == "etape"),
      "| publier marqué « oui » dans le catalogue :", all(x[3] for x in REDACTIONS if x[0] == "etape"))
etapes = [x for x in REDACTIONS if x[0] == "etape"]
print("   requête d'une étape courte (< 7 000 caractères) :", all(x[4] < 7000 for x in etapes),
      "| seulement les outils GitHub :", not any(x[5] for x in etapes))
print("   requête trop longue : fil raccourci puis reprise :", any("fil raccourci" in l for l in T._taches[num]["journal"]))
print("   nouvelle demande de fusion :", len(GH.pulls), "| journal :", [x["etat"] for x in G._journal()])
print("   état réel ajouté par HAPPY :", court(T._taches[num]["resultat"].split("Constaté par HAPPY : ")[-1], 200))
print("=== 11b) bilan inventé par l'IA (« hypothèses », dépôts imaginaires) : refusé")
INVENTE.append("go")
r = T.confier_tache_fond("Prépare des README pour un recruteur", domaine="github")
num = max(T._taches)
t0 = time.time()
while time.time() - t0 < 10 and T.detail(num).get("etat") not in ("terminee", "echec"):
    time.sleep(0.05)
q = T._taches[num]
print("   résultats d'outils rappelés à l'IA :", any(x is True for x in INVENTE[1:]))
print("   bilan :", court(q["resultat"], 260))
print("   « happy-core » absent :", "happy-core" not in q["resultat"], "| vérification :", court(q.get("verification"), 60))
INVENTE.clear()
print("   annuler absent d'une tâche qui ne le demande pas :", "github_annuler_publication" not in T._permis_tache({"domaine": "github", "objectif": "Publie le code de HAPPY"}, False),
      "| présent si demandé :", "github_annuler_publication" in T._permis_tache({"domaine": "github", "objectif": "annule la dernière publication"}, False))
print("=== 12) bouton « Mon GitHub » de l'Atelier")
r = G.regler("lancer", {"depots": ["HAPPY", "../piege"], "actions": ["readme", "presentation", "profil"], "public": "un recruteur"})
dernier = T._taches[max(T._taches)]
print("   lancé :", r["ok"], "| domaine :", dernier.get("domaine"), "| dépôt piégé ignoré :", "piege" not in dernier["objectif"])
print("   objectif :", court(dernier["objectif"], 230))
T.annuler_tache_fond(dernier["id"])
print("=== 12b) phrases directes et suite de conversation")


def mission_lancee(phrase):
    avant = max(T._taches) if T._taches else 0
    r = tour(phrase)
    nouveau = max(T._taches) if T._taches else 0
    if nouveau > avant:
        objectif = T._taches[nouveau]["objectif"]
        T.annuler_tache_fond(nouveau)
        return objectif
    return None


for phrase in ["Publie le code de HAPPY sur GitHub", "documente mon dépot H.A.P.P.Y", "Prépare ce projet pour un recruteur",
               "Vérifie si mes dépôts sont correctement organisés", "documente ce code python", "améliore la présentation de ma lettre"]:
    o = mission_lancee(phrase)
    print("  ", phrase, "->", "mission" if o else "conversation", "|", court(o or "", 150))
j.historique_conversation[:] = [{"role": "user", "content": "je voudrais de la doc pour mon dépôt H.A.P.P.Y"},
                                {"role": "assistant", "content": "Quel type de documentation veux-tu : un README bilingue, "
                                 "un document d'architecture ou d'installation ?"}]
print("   « un readme bilingue svp » après la question :", court(mission_lancee("un readme bilingue svp") or "conversation", 200))
print("   « oui » laissé aux demandes d'accord :", mission_lancee("oui, vas-y") or "pas de mission")
j.historique_conversation[:] = [{"role": "user", "content": "Publie le code de HAPPY sur GitHub"},
                                {"role": "assistant", "content": "Tu veux créer un dépôt GitHub avec le code de HAPPY ? Où se trouve "
                                 "ce code, et sous quel nom aimerais-tu le dépôt ?"}]
print("   « oui, … H.A.P.P.Y comme nom » :", court(mission_lancee("oui, ce code se trouve dans le Dossier HAPPY sur mon pc, et "
                                                                 "j'aimerais H.A.P.P.Y comme nom") or "conversation", 330))
j.historique_conversation[:] = [{"role": "user", "content": "il fait quel temps demain ?"},
                                {"role": "assistant", "content": "Tu veux la météo de Paris ou de Lyon ?"}]
print("   réponse à une question sans rapport :", mission_lancee("Paris, et fais-moi un readme") or "conversation")
j.historique_conversation[:] = [{"role": "user", "content": "documente mon dépôt"},
                                {"role": "assistant", "content": "C'est fait, la documentation est prête."}]
print("   échange déjà conclu :", mission_lancee("merci") or "conversation")
import happy_domaines as DOM
j.historique_conversation[:] = [{"role": "user", "content": "rappelle-moi d'appeler le garage"},
                                {"role": "assistant", "content": "D'accord. Pour quel jour ?"}]
print("   autre compétence, suite reconnue :", DOM.demande_d_origine(j.historique_conversation, "demain matin"))
print("   nouvelle question pas prise pour une suite :", DOM.demande_d_origine(j.historique_conversation, "quelle heure est-il ?"))
_H = [{"role": "user", "content": "mets à jour le dépôt sur github"}, {"role": "assistant", "content": "Que veux-tu changer sur le dépôt GitHub ?"}]
print("   rappel demandé pendant une question GitHub, traité à part :", DOM.demande_d_origine(_H, "met moi un rappel pour 19h10") is None, "| vraie réponse :", DOM.demande_d_origine(_H, "le README")["demandes"])
VUS = []
_avant, _dispo_ia = j._completion_outils, j.ia_disponible
j.ia_disponible = lambda: True
j._completion_outils = lambda messages, *a, **k: (VUS.append(messages[-1]["content"]),
                                                  NS(choices=[NS(message=NS(content="C'est noté pour demain matin.", tool_calls=None))]))[1]
try:
    import happy_conversation as HC
    print("   réponse :", HC.demander_a_lia("demain matin"))
except Exception as ex:
    VUS.append(f"erreur {type(ex).__name__}")
j._completion_outils, j.ia_disponible = _avant, _dispo_ia
print("   l'IA de conversation reçoit la demande de départ :", court(VUS[0] if VUS else "rien", 230))
print("   historique gardé tel quel :", j.historique_conversation[-2]["content"] if len(j.historique_conversation) > 1 else "?")
j.historique_conversation.clear()
print("=== 13) « Connecter GitHub » : HAPPY crée le jeton dans sa fenêtre")
import happy_connexion_auto as CA
print("  ", G.regler("deconnecter")["message"][:30], "| connecté :", G.etat()["connecte"])
from urllib.parse import urlparse, parse_qs
q = parse_qs(urlparse(G.URL_JETON).query)
print("   page pré-remplie :", urlparse(G.URL_JETON).netloc + urlparse(G.URL_JETON).path, "|", {k: v[0] for k, v in sorted(q.items())})


class FenetreFactice:
    def __init__(self):
        self.montree = self.fermee = False

    def montrer(self):
        self.montree = True

    def fermer(self):
        self.fermee = True


VUES = []
SEQUENCE = [{"phase": "humain", "raison": "connexion"}, {"phase": "attente"}, {"phase": "cle", "cle": JETON}]
_dispo, _ouvrir, _pas, _pas_s = CA.pilote.dispo, CA.pilote.ouvrir, CA.pilote.pas, CA.PAS_S
CA.pilote.dispo = lambda: True
CA.pilote.ouvrir = lambda titre, url: VUES.append((titre, url, FenetreFactice())) or VUES[-1][2]
CA.pilote.pas = lambda nav, cfg, st: dict(SEQUENCE.pop(0) if SEQUENCE else {"phase": "attente"}, etat=dict(st, cfg=cfg))
CA.PAS_S = 0.01
print("   sans fenêtre HAPPY :", (lambda d: (setattr(CA.pilote, "dispo", lambda: False), G.connecter_auto()["message"], setattr(CA.pilote, "dispo", d))[1])(CA.pilote.dispo))
r = G.regler("connecter_auto")
print("   lancé :", r["message"], "| déjà en cours :", G.regler("connecter_auto")["message"])
t0 = time.time()
while time.time() - t0 < 5 and G.etat()["auto"].get("actif"):
    time.sleep(0.02)
e = G.etat()
f = VUES[0][2]
print("   fenêtre : titre", VUES[0][0], "| sur la page du jeton :", VUES[0][1] == G.URL_JETON, "| montrée pour la connexion :", f.montree, "| fermée :", f.fermee)
print("   fin :", e["auto"]["ok"], court(e["auto"]["message"], 60), "| connecté :", e["connecte"], e["login"], "| chiffré au coffre :", C.lire("github") == JETON)
print("   jeton absent de l'état :", JETON not in json.dumps(e))
print("   déjà connecté :", G.connecter_auto()["message"])
G.regler("deconnecter")
SEQUENCE[:] = [{"phase": "cle", "cle": "github_pat_" + "Z" * 60}]
G.regler("connecter_auto")
t0 = time.time()
while time.time() - t0 < 5 and G.etat()["auto"].get("actif"):
    time.sleep(0.02)
print("   jeton refusé par GitHub :", G.etat()["auto"]["message"][:45], "| rien gardé :", C.lire("github") == "")
CA.pilote.dispo, CA.pilote.ouvrir, CA.pilote.pas, CA.PAS_S = _dispo, _ouvrir, _pas, _pas_s
cfg = CA.pilote.config(G.URL_JETON, G.FORME_JETON)
print("   pilote : hôtes", cfg["hotes"], "| la recherche web garde son pilote :", CA.etat("recherche")["actif"] is False)
print("=== 14) mettre le code d'un projet du PC dans un nouveau dépôt public")
import tempfile, shutil
G.regler("jeton", JETON)
PROJ = tempfile.mkdtemp(prefix="projet_")
def ecrire(chemin, contenu):
    complet = os.path.join(PROJ, *chemin.split("/"))
    os.makedirs(os.path.dirname(complet), exist_ok=True)
    with open(complet, "wb") as f:
        f.write(contenu if isinstance(contenu, bytes) else contenu.encode("utf-8"))
ecrire("happy.py", "import os\r\nprint('HAPPY')\r\n")
ecrire("README.md", "# HAPPY\n\nAssistant.\n")
ecrire("web/app.js", "console.log('ok');\n")
ecrire("web/logo.png", bytes(range(256)) * 4)
ecrire(".env", "GROQ=gsk_" + "a" * 40 + "\n")
ecrire("Notes de cours/math/transcription.txt", "cours de maths\n")
ecrire("web/modeles/IronMan-MarkII.glb", b"glTF" + b"x" * 100)
ecrire("outils/config_locale.py", "api" + "_key = " + "'abcdefghijklmnop'\n")      # faux secret, assemblé ici
ecrire("web/vendor/gros.wasm", b"\0" * 2_100_000)
ecrire("__pycache__/happy.cpython-313.pyc", b"\0\1")
ecrire("installateur/Happy-Setup.exe", b"MZ")
print("  ", court(outil("github_preparer_projet", dossier=PROJ, nom_depot="mon-projet", description="Personal AI assistant"), 900))
q = G.preparation()["flo-dev/mon-projet"]
print("   à envoyer :", sorted(q["projet"]["fichiers"]) + sorted(q["fichiers"]))
print("   déjà existant refusé :", court(outil("github_preparer_projet", dossier=PROJ, nom_depot="HAPPY"), 120))
print("   dossier personnel refusé :", court(outil("github_preparer_projet", dossier=os.path.expanduser("~")), 140))
print("   demande de « oui » :", court(outil("github_publier", depot="mon-projet"), 400))
ecrire("web/app.js", "console.log('changé');\n")
print("   fichier changé après l'accord :", court(tour("oui"), 160))
ecrire("web/app.js", "console.log('ok');\n")
outil("github_publier", depot="mon-projet")
r = tour("oui")
print("   publié :", court(r, 330))
dep = GH.depots.get("flo-dev/mon-projet")
en_ligne = dep["commits"][dep["branches"]["main"]]["fichiers"] if dep else {}
print("   en ligne :", sorted(en_ligne), "| public :", dep and not dep["info"]["private"])
print("   octets identiques :", all(sha_blob(en_ligne[c]) == G._sha_git(open(os.path.join(PROJ, *c.split("/")), "rb").read())
                                  for c in en_ligne if c != ".gitignore"), "| image binaire intacte :", en_ligne.get("web/logo.png") == bytes(range(256)) * 4)
print("   aucun secret ni donnée perso en ligne :", not any(x in en_ligne for x in (".env", "outils/config_locale.py", "Notes de cours/math/transcription.txt")))
print("   annulation :", court(outil("github_annuler_publication"), 60), "|", court(tour("oui"), 230), "| privé :", dep["info"]["private"])
print("=== 15) envoyer les modifications du PC sur un dépôt existant")
print("   rien de changé :", court(outil("github_synchroniser_projet", depot="mon-projet", dossier=PROJ), 90))
ecrire("web/app.js", "console.log('corrigé');\n")
ecrire("docs/NOUVEAU.md", "# Nouveau\n")
ecrire("web/logo.png", bytes(range(255, -1, -1)) * 4)
ecrire("web/config.py", "TOKEN = 'ghp_" + "b" * 36 + "'\n")
c_main = dep["branches"]["main"]
nf = dict(dep["trees"][dep["commits"][c_main]["tree"]], **{"README.md": "# HAPPY\n\nBilingual README (fusionné sur GitHub).\n"})
dep["trees"]["fusion1"] = nf
dep["commits"]["fusion1"] = {"tree": "fusion1", "fichiers": dict(nf), "parents": [c_main], "message": "Merge pull request #1"}
dep["branches"]["main"] = "fusion1"
os.remove(os.path.join(G._dossier_github(), "envoyes.json"))      # dépôt publié avant ce registre : base lue sur GitHub
ecrire("README.md", "# HAPPY\n\nAncien README du PC.\n")
os.remove(os.path.join(PROJ, "happy.py"))
print("  ", court(outil("github_synchroniser_projet", depot="mon-projet", dossier=PROJ), 400))
print("   modifications :", court(outil("github_voir_modifications", depot="mon-projet"), 300))
outil("github_publier", depot="mon-projet", titre="Corrections depuis le PC")
r = tour("oui")
print("   publié :", court(r, 200))
autres = [b for b in dep["branches"] if b != "main"]
fb = dep["commits"][dep["branches"][autres[-1]]]["fichiers"] if autres else {}
print("   branche :", autres[-1][:12] if autres else "aucune", "| app.js :", fb.get("web/app.js"), "| image remplacée intacte :",
      fb.get("web/logo.png") == bytes(range(255, -1, -1)) * 4, "| nouveau :", "docs/NOUVEAU.md" in fb)
print("   README fusionné sur GitHub pas écrasé :", fb.get("README.md", "").startswith("# HAPPY\n\nBilingual"), "| supprimé du PC gardé en ligne :", "happy.py" in fb, "| secret pas envoyé :", "web/config.py" not in fb,
      "| main inchangée :", dep["commits"][dep["branches"]["main"]]["fichiers"].get("web/app.js") == "console.log('ok');\n")
ecrire("web/app.js", "console.log('corrigé 2');\n")
print("   second envoi avant la fusion du premier (dossier retenu) :", court(outil("github_synchroniser_projet", depot="mon-projet"), 140))
G._preparer_fichier("flo-dev/mon-projet", "README.md", "# README écrit par l'IA\n[À COMPLÉTER]\n", "README anglais")
r = outil("github_synchroniser_projet", depot="mon-projet")
print("   préparé avant par une autre demande, retiré de l'envoi :", "README.md" in r.split("Retiré de l'envoi")[-1] if "Retiré de l'envoi" in r else False,
      "| plus dans l'envoi :", "README.md" not in G.preparation()["flo-dev/mon-projet"]["fichiers"])
outil("github_retirer_modification", depot="mon-projet")
r = tour("mets à jour le dépôt mon-projet")
print("   « mets à jour le dépôt mon-projet » (sans IA) :", court(r, 120), "|", court(r.split("\n\n")[-1], 160))
print("   « non » :", court(tour("non"), 60))
outil("github_retirer_modification", depot="mon-projet")
print("=== 15b) « mets à jour le dépôt » ajoute les nouveautés dans les README")
IA_README = []
IA_ETAT = {"resume": "- Le carnet exporte tes notes en PDF.\n- Une recherche par mot-clé.", "panne": False}


def ia_readme(messages, tache, **k):
    s, u = messages[0]["content"], messages[-1]["content"]
    if "Traduis chaque ligne numérotée" in s:
        IA_README.append("traduction")
        if IA_ETAT["panne"]:
            raise RuntimeError("aucune IA disponible")
        contenu = re.sub(r"^(\d+)\. ", r"\1. EN ", u, flags=re.M)
    elif "Tu nommes un envoi" in s:
        contenu = IA_ETAT.get("titre", "« Ajoute l'export PDF des notes. »")
    elif "Tu résumes pour un README" in s:
        IA_README.append(("résumé", "+def exporter" in u))
        IA_ETAT["deja"] = u.split("FICHIER ")[0]
        contenu = IA_ETAT["resume"]
    else:
        return completion(messages, tache, **k)
    return NS(choices=[NS(message=NS(content=contenu, tool_calls=None), finish_reason="stop")], usage=None), None


def en_ligne_carnet(**fichiers):
    """Une fusion ou une correction faite sur GitHub."""
    d = GH.depots["flo-dev/carnet"]
    c0 = d["branches"]["main"]
    c1 = GH.sha()
    f = dict(d["commits"][c0]["fichiers"], **{k.replace("__", "."): v for k, v in fichiers.items()})
    d["trees"][c1] = f
    d["commits"][c1] = {"tree": c1, "fichiers": dict(f), "parents": [c0], "message": "Merge pull request"}
    d["branches"]["main"] = c1
    G._oublier_cache()


def prepares():
    return G.preparation().get("flo-dev/carnet", {}).get("fichiers", {})


def lire_carnet(nom):
    with open(os.path.join(CARNET, nom), "rb") as f_:
        return f_.read().decode("utf-8")


def ecrire_carnet(nom, contenu):
    with open(os.path.join(CARNET, nom), "wb") as f_:
        f_.write(contenu.encode("utf-8"))


j._orchestrateur.completion = ia_readme
CARNET = tempfile.mkdtemp(prefix="carnet_")
FR = "# Carnet\n\nUn carnet pour les notes de cours.\n\n## Présentation\nLe carnet range les notes.\n\n## Installer\n```\n## pas un titre\n```\n"
EN = "# Notebook\n\nA notebook for the notes of your courses.\n\n## Overview\nIt is for the notes.\n\n## Install\nRun it.\n"
JOURNAL = ("# Changements\n\n## 1.1 · Exporter et chercher\n\n**Nouveau**\n- Le carnet exporte les notes en PDF. Le réglage est dans le menu.\n"
           "- À la voix : « exporte mes notes ».\n- La recherche trouve une note par son titre.\n\n**Corrigé**\n- Un bug de la marge.\n\n"
           "## Détail technique de la 1.1\n\n- **Interne** : rien à dire.\n\n## 1.0 · Première version\n\n**Nouveau**\n- Un carnet pour les cours.\n")
for n_, c_ in (("README.md", EN), ("README.fr.md", FR), ("carnet.py", "print('carnet')\n"), ("CHANGELOG.md", JOURNAL)):
    ecrire_carnet(n_, c_)
GH.ajouter("flo-dev/carnet", "Python", {"README.md": EN, "README.fr.md": FR, "carnet.py": "print('carnet')\n", "CHANGELOG.md": "# Changements\n"})
G._oublier_cache()
G._noter_envoyes("flo-dev/carnet", {"README.md": sha_blob(EN), "README.fr.md": sha_blob(FR), "CHANGELOG.md": sha_blob("# Changements\n"),
                                    "carnet.py": sha_blob("print('carnet')\n")})
r = outil("github_synchroniser_projet", depot="carnet", dossier=CARNET)
print("  ", court(r, 400))
q = prepares()
print(q["README.fr.md"]["contenu"])
en = q["README.md"]["contenu"]
print("   anglais traduit :", "- EN Le carnet exporte les notes en PDF." in en, "| titre :", "## What is new" in en, "| une traduction par version :", IA_README)
print("   README du PC inchangé :", lire_carnet("README.md") == EN, "| diff montré :", court(G._resume_fichier(q["README.fr.md"]), 40))
en_ligne_carnet(**{"README__md": en, "README__fr__md": q["README.fr.md"]["contenu"], "CHANGELOG__md": JOURNAL})
G._noter_envoyes("flo-dev/carnet", {c: sha_blob(q[c]["contenu"]) for c in q})
outil("github_retirer_modification", depot="carnet")
IA_README.clear()
print("   après la fusion, rien de plus :", court(outil("github_synchroniser_projet", depot="carnet"), 60), "| IA appelée :", IA_README)
corrige = en.replace("Run it.", "Run it twice (fixed on GitHub).")
en_ligne_carnet(README__md=corrige)
ecrire_carnet("CHANGELOG.md", JOURNAL.replace("# Changements\n", "# Changements\n\n## 1.2\n\n### Ajouté\n- Les notes ont des couleurs pour les cours.\n", 1))
r = tour("mets à jour le dépôt carnet sur github avec les nouveautés")
q = prepares()
en = q["README.md"]["contenu"]
print("   nouvelle version, README corrigé en ligne :", "fixed on GitHub" in en, "| 1.2 puis 1.1 puis 1.0 :", re.findall(r"^### (\S+)", en, re.M),
      "| un seul bloc :", en.count("nouveautes:debut"), "| seule la nouvelle est traduite :", IA_README)
print("  ", court(r, 700))
print("   « non » :", court(tour("non"), 40))
outil("github_retirer_modification", depot="carnet")
IA_ETAT["panne"] = True
r = outil("github_synchroniser_projet", depot="carnet")
print("   IA en panne :", court(r[r.index(" Nouveautés"):], 260), "| README anglais laissé en ligne :", "README.md" not in prepares())
IA_ETAT["panne"] = False
outil("github_retirer_modification", depot="carnet")
os.remove(os.path.join(CARNET, "CHANGELOG.md"))
en_ligne_carnet(README__md=EN, README__fr__md=FR)
ecrire_carnet("README.fr.md", FR.replace("\n", "\r\n"))
ecrire_carnet("carnet.py", "def exporter():\n    pass\n")
IA_README.clear()
r = outil("github_synchroniser_projet", depot="carnet")
fr = prepares()["README.fr.md"]["contenu"]
print("   sans CHANGELOG, résumé des fichiers changés :", "- Une recherche par mot-clé." in fr, IA_README,
      "| fins de ligne gardées :", fr.count("\r\n") == fr.count("\n"))
outil("github_retirer_modification", depot="carnet")
IA_ETAT["resume"] = "AUCUNE"
ecrire_carnet("README.fr.md", FR)
r = outil("github_synchroniser_projet", depot="carnet")
print("   rien de nouveau pour l'utilisateur :", sorted(prepares()), "| note :", "Nouveautés" in r)
outil("github_retirer_modification", depot="carnet")
IA_ETAT["resume"] = "- Écris à flo." + "perso@gmail.com pour l'aide."
r = outil("github_synchroniser_projet", depot="carnet")
print("   information personnelle refusée :", sorted(prepares()), "|", "information personnelle" in r)
outil("github_retirer_modification", depot="carnet")
j.CONFIG["github_nouveautes_readme"] = False
outil("github_synchroniser_projet", depot="carnet")
print("   réglage coupé :", sorted(prepares()))
j.CONFIG["github_nouveautes_readme"] = True
outil("github_retirer_modification", depot="carnet")
print("=== 15c) la liste des capacités du README suit le CHANGELOG")
TABLE_FR = ("# Carnet\n\nUn carnet pour les notes de cours.\n\n## Ce qu'il fait\n\n1 capacités, dans la liste.\n\n<details>\n<summary><b>Écrire</b> : les notes</summary>\n\n"
            "| | | Tu peux dire |\n|---|---|---|\n| **Notes** <sup>1.0</sup> | Il range les notes. | « Note ça » |\n\n</details>\n\n## Installer\nLance-le.\n")
TABLE_EN = ("# Notebook\n\nA notebook for the notes of your courses.\n\n## What it does\n\n1 capabilities, in the list.\n\n<details>\n<summary><b>Write</b>: the notes</summary>\n\n"
            "| | |\n|---|---|\n| **Notes** <sup>1.0</sup> | It keeps the notes. |\n\n</details>\n\n## Install\nRun it.\n")
en_ligne_carnet(README__md=TABLE_EN, README__fr__md=TABLE_FR)
ecrire_carnet("README.md", TABLE_EN)
ecrire_carnet("README.fr.md", TABLE_FR)
ecrire_carnet("CHANGELOG.md", JOURNAL)
G._noter_envoyes("flo-dev/carnet", {"README.md": sha_blob(TABLE_EN), "README.fr.md": sha_blob(TABLE_FR)})
BONNE = {"nouveaute": 1, "domaine": 1, "fr": {"nom": "Export PDF", "texte": "Tes notes deviennent un fichier PDF.", "dire": "Exporte mes notes"},
         "en": {"nom": "PDF export", "texte": "Your notes become a PDF file.", "dire": "Export my notes"}}
MAUVAISES = [dict(BONNE, domaine=9), dict(BONNE, fr=dict(BONNE["fr"], nom="Notes")), dict(BONNE, fr=dict(BONNE["fr"], nom="Rapide", texte="Il est 40 fois plus rapide qu'avant.")),
             dict(BONNE, en=dict(BONNE["en"], nom="Link", texte="See https://exemple.test for more.")), dict(BONNE, fr="rien"), "rien"]
IA_CAP = []


def ia_capacites(messages, tache, **k):
    if "liste des capacités" not in messages[0]["content"]:
        return ia_readme(messages, tache, **k)
    IA_CAP.append(messages[-1]["content"].split("NOUVEAUTÉS\n")[1].count("\n") + 1)
    if IA_ETAT["panne"]:
        raise RuntimeError("aucune IA disponible")
    return NS(choices=[NS(message=NS(content="Voici : " + json.dumps(MAUVAISES + [BONNE]), tool_calls=None), finish_reason="stop")], usage=None), None


def lignes_cap(nom):
    return [l for l in prepares()[nom]["contenu"].split("\n") if "<!-- cap:" in l]


j._orchestrateur.completion = ia_capacites
IA_ETAT["panne"] = True
r = outil("github_synchroniser_projet", depot="carnet")
print("   IA en panne, l'envoi part quand même :", "Préparé" in r, "| dit :", "liste des capacités non complétée" in r)
IA_ETAT["panne"] = False
outil("github_retirer_modification", depot="carnet")
IA_CAP.clear()
r = outil("github_synchroniser_projet", depot="carnet")
print("  ", lignes_cap("README.fr.md"), lignes_cap("README.md"))
q = prepares()
fr, en = q["README.fr.md"]["contenu"], q["README.md"]["contenu"]
print("   total recompté :", "\n2 capacités" in fr, "\n2 capabilities" in en, "| annoncé :", "Capacités ajoutées à la liste du README : Export PDF." in r, "| nouveautés lues :", IA_CAP)
en_ligne_carnet(**{"README__md": en, "README__fr__md": fr, "CHANGELOG__md": JOURNAL})
G._noter_envoyes("flo-dev/carnet", {c: sha_blob(q[c]["contenu"]) for c in q})
outil("github_retirer_modification", depot="carnet")
IA_CAP.clear()
r = outil("github_synchroniser_projet", depot="carnet")
print("   après la fusion, README plus envoyés :", not [c for c in prepares() if c.startswith("README")], "| IA appelée :", IA_CAP)
ecrire_carnet("README.fr.md", TABLE_FR.replace("Lance-le.", "Lance-le deux fois."))
outil("github_synchroniser_projet", depot="carnet")
print("   README changé sur le PC, capacité ajoutée en ligne gardée :", len(lignes_cap("README.fr.md")), "deux fois" in prepares()["README.fr.md"]["contenu"], "| IA appelée :", IA_CAP)
outil("github_retirer_modification", depot="carnet")
ecrire_carnet("README.fr.md", TABLE_FR)
ecrire_carnet("carnet.py", "def ranger_par_matiere():\n    pass\n")
IA_CAP.clear()
IA_ETAT["resume"] = "- Les notes se rangent en PDF par cours."
r = outil("github_synchroniser_projet", depot="carnet")
fr = prepares()["README.fr.md"]["contenu"]
print("   fonction absente du CHANGELOG : en haut des nouveautés :", re.findall(r"^### (\S+)", fr, re.M)[:1] == [time.strftime("%Y-%m-%d")], "- Les notes se rangent en PDF par cours." in fr,
      "| les versions restent dessous :", re.findall(r"^### (1\.\d)", fr, re.M), "| proposée à la liste des capacités :", IA_CAP, "| l'IA sait ce qui est déjà annoncé :", "DÉJÀ ANNONCÉ" in IA_ETAT["deja"])
q = prepares()
en_ligne_carnet(**{"README__md": q["README.md"]["contenu"], "README__fr__md": fr, "carnet__py": q["carnet.py"]["contenu"]})
G._noter_envoyes("flo-dev/carnet", {c: sha_blob(q[c]["contenu"]) for c in q})
outil("github_retirer_modification", depot="carnet")
print("   après la fusion, elle reste en ligne :", "déjà à jour" in outil("github_synchroniser_projet", depot="carnet"))
ecrire_carnet("carnet.py", "def colorier():\n    pass\n")
IA_ETAT["resume"] = "- Les notes prennent des couleurs."
outil("github_synchroniser_projet", depot="carnet")
fr = prepares()["README.fr.md"]["contenu"]
print("   deuxième envoi du jour, rien n'est perdu :", len(re.findall(r"^### \d{4}-", fr, re.M)), "(2)" in fr, "PDF par cours" in fr, re.findall(r"^### (1\.\d)", fr, re.M), "| capacité gardée :", len(lignes_cap("README.fr.md")))
IA_ETAT["resume"] = "AUCUNE"
outil("github_retirer_modification", depot="carnet")
print("=== 15f) chaque envoi porte un nom qui dit ce qu'il change")
_changes = [("carnet.py", b"", "def exporter():\n    pass\n", None), ("docs/a.md", b"", "a", None), ("tests/t.py", b"", "t = 1", None)]
print("   nom de l'IA :", G._titre_envoi("flo-dev/carnet", _changes, {}, {}))
for mauvais in ("Voici un titre :\nAjoute tout", "Ajoute https://exemple.test", "Ok", "x" * 200):
    IA_ETAT["titre"] = mauvais
    print("   réponse inutilisable :", G._titre_envoi("flo-dev/carnet", _changes, {}, {}))
print("   sans IA :", G._titre_envoi("flo-dev/carnet", _changes[:1], {}, {}, False), "|", G._titre_envoi("flo-dev/carnet", [], {"vieux.py": "x"}, {}, False))
IA_ETAT.pop("titre")
ecrire_carnet("carnet.py", "def exporter():\n    pass\n")
r = outil("github_synchroniser_projet", depot="carnet")
print("   annoncé :", "Nom de l'envoi : « Ajoute l'export PDF des notes »" in r, "| utilisé pour la demande de fusion :", G._titre_prepare("flo-dev/carnet"))
outil("github_retirer_modification", depot="carnet")
print("=== 15g) les tests passent avant l'envoi")
import happy_essais
ESSAI = {"ok": True, "reussis": 12, "ignores": 1, "echecs": [], "reprises": [], "corrections": {}, "avis": []}
EN_LIGNE, IAS = [], []
_vrai_essayer, VUS, SUIVANT, ANNONCES = happy_essais.essayer, [], [], []
import threading; LIBRE = threading.Event(); LIBRE.set()                          # les vrais tests durent : ils ne finissent pas avant la réponse de HAPPY


def faux_essayer(fichiers, racine, garde, avance, dire, ia, en_ligne, suivre):
    EN_LIGNE[:] = [en_ligne().get('carnet.py')]; IAS[:] = ia
    if len(ia) > 1:
        ia[1]('consigne', 'contenu')
    VUS.append({c: v if isinstance(v, bytes) else open(v, "rb").read() for c, v in fichiers.items()})
    avance(3, 12)
    LIBRE.wait(10)
    r = SUIVANT.pop(0)
    if isinstance(r, Exception):
        raise r
    return dict(ESSAI, **r)


def finir_essais():
    fin = time.time() + 10
    while (G._essais.get("flo-dev/carnet") or {}).get("etat") == "en_cours" or len(ANNONCES) < finir_essais.n:
        if time.time() > fin:
            return "trop long"
        time.sleep(0.01)
    finir_essais.n += 1
    return ANNONCES[-1]


finir_essais.n = 1
happy_essais.essayer = faux_essayer
import happy_taches_fond as _TF
_dire_vrai, _TF._dire = _TF._dire, lambda t, **k: ANNONCES.append(G._essais["flo-dev/carnet"]["annonce"])
os.makedirs(os.path.join(CARNET, "tests"), exist_ok=True)
ecrire_carnet("carnet.py", "def compter():\n    return 1\n")
ecrire_carnet("tests/lancer.py", "print('tests')\n")
en_ligne_carnet(**{"vieux__txt": "seulement en ligne\n"})
SUIVANT.append({"reprises": ["t_lent"], "deja": ["t_du_pc"]})
r = tour("mets à jour le dépôt carnet")
print("   d'abord les tests :", court(r.split("\n\n")[-1], 90))
r = finir_essais()
print("   ensuite :", court(r, 100), "| question :", r.endswith("Réponds « oui » pour publier, ou « non »."), "| dit dans la demande :", "tests : 12 tests réussis" in r)
_e = G.envoi_pour_interface()
print("   la barre :", _e["etape"], _e["etat"], _e["fait"], _e["total"], G._envoi["vues"])
v = VUS[-1]
print("   testé : ce que GitHub aura :", v["carnet.py"] == b"def compter():\n    return 1\n", v["vieux.txt"] == b"seulement en ligne\n", sorted(v))
print("   « non » :", court(tour("non"), 40), "| la barre :", G.envoi_pour_interface()["etat"])
r = tour("mets à jour le dépôt carnet")
print("   rien n'a changé, pas de second essai :", len(VUS), "Réponds « oui »" in r)
# le « oui » arrive trop tard (Flo, 26/12) : l'IA répondait « finalise sur la page », puis « je n'ai pas de fonction pour envoyer »
import happy_registre as _REG


def tard(minutes=31):
    _REG._attente["t"] -= minutes * 60
    return G.envoi_pour_interface()


def ia(phrase):                                                 # aucun réflexe n'a répondu : ce que HAPPY dit avant de demander à l'IA
    return tour(phrase) or G._pendant_les_essais(phrase)


print("   dix minutes après, la demande tient :", tard(10)["etat"], _REG.en_attente()["nom"])
_e = tard()
print("   trop tard, la barre :", _e["etape"], _e["etat"], _e["detail"])
_n, _essais_faits = len(GH.pulls), len(VUS)
r = ia("oui")
print("   « oui » :", r.split("\n\n")[0], "| question :", r.endswith("Réponds « oui » pour publier, ou « non »."), "| rien envoyé :", len(GH.pulls) == _n, "| pas de nouveaux tests :", len(VUS) == _essais_faits,
      "| la barre :", G.envoi_pour_interface()["etape"], G.envoi_pour_interface()["etat"])
tard()
r = ia("j'ai dit oui tu peux publier")
print("   « j'ai dit oui tu peux publier » :", "trop tard" in r and "Réponds « oui »" in r, len(GH.pulls) == _n)
tard()
j.historique_conversation.append({"role": "assistant", "content": "Je mets de la musique ?"})
print("   « oui » à une autre question :", ia("oui"))
j.historique_conversation.pop()
print("   on parle d'autre chose :", ia("parle-moi des volcans"), "| puis « oui » :", ia("oui"), "| puis « publie » :", "Je te repose la question" in str(ia("publie")))
tard()
print("   « non » :", ia("non"), "| c'est fini :", ia("oui"))
r = tour("mets à jour le dépôt carnet")
tard()
ecrire_carnet("carnet.py", "def compter():\n    return 1  # relu\n")
SUIVANT.append({})
LIBRE.clear(); r = ia("oui"); LIBRE.set()
print("   le code a changé, les tests d'abord :", "Je te repose" not in r, court(r.split("\n\n")[-1], 60), "|", court(finir_essais(), 200), len(VUS) - _essais_faits)
VUS.pop()
tour("non")
ecrire_carnet("carnet.py", "def compter():\n    return 2\n")
PANNE = {"ok": False, "reussis": 11, "echecs": [{"suite": "t_compter", "raison": "la sortie a changé", "ecarts": ["--- attendu", "+++ obtenu", "-un", "+deux"], "brut": ""}], "avis": ["t_compter : le test attend 1"]}
print("   pas de tests en cours, « oui » ne nous regarde pas :", G._pendant_les_essais("oui"))
_suivi = G._essais["flo-dev/carnet"]
_garde_suivi = dict(_suivi)
_suivi.update(etat="en_cours", fait=0, total=0, etape="", avant=(j.historique_conversation or [None])[-1])
print("   « oui » pendant la préparation :", G._pendant_les_essais("oui"))
_suivi.update(fait=34, total=91)
print("   « oui » trop tôt :", G._pendant_les_essais("Oui, vas-y !"))
print("   « où en sont les tests ? » :", G._pendant_les_essais("où en sont les tests ?") == G._pendant_les_essais("oui"),
      "| autre demande :", G._pendant_les_essais("ouvre mes documents"))
j.historique_conversation.append({"role": "assistant", "content": "Je mets de la musique ?"})
print("   « oui » à une autre question :", G._pendant_les_essais("oui"))
j.historique_conversation.pop()
print("   avant l'IA :", G._pendant_les_essais in j.INTERCEPTEURS_QUESTION, "| rien envoyé :", len(GH.pulls))
_suivi.clear()
_suivi.update(_garde_suivi)
SUIVANT.append(PANNE)
tour("mets à jour le dépôt carnet")
n = len(GH.pulls)
print("   un test échoue :", finir_essais().replace(G._dossier_github(), "DOSSIER").replace("\\", "/"))
print("   comparé à la version en ligne :", EN_LIGNE)
for phrase in ("les erreurs sur github", "pourquoi ça bloque ?", "répare mon wifi", "corrige l'orthographe de ce texte", "quel temps fait-il ?"):
    print(f"   « {phrase} » :", court(str(tour(phrase) or G._pendant_les_essais(phrase)), 60))
print("   « c'est voulu », mais rien d'acceptable :", court(str(G._pendant_les_essais("c'est voulu")), 60))
VOULU = dict(PANNE, echecs=[{**PANNE["echecs"][0], "complet": "deux"}])
SUIVANT.append(VOULU); tour("mets à jour le dépôt carnet"); print("   réponse changée exprès :", "dis « c'est voulu »" in finir_essais())
attendu = os.path.join(CARNET, "tests", "attendu", "t_compter.txt"); os.makedirs(os.path.dirname(attendu), exist_ok=True); ecrire_carnet("tests/attendu/t_compter.txt", "un\n"); lu = lambda: open(attendu, encoding="utf-8").read().strip()
print("   sans avoir vu la liste, « j'accepte » ne fait rien :", G._pendant_les_essais("j'accepte ces résultats"), lu())
G._essais["flo-dev/carnet"]["montre"] = True; print("   fichiers changés depuis : refusé :", court(str(G._accepter_les_changements("flo-dev/carnet", dict(G._essais["flo-dev/carnet"], cle="autre"))), 60), lu()); G._essais["flo-dev/carnet"]["montre"] = False
print("   " + str(G._pendant_les_essais("non, c'est voulu")).replace("\n", "\n   ")); print("   rien d'enregistré encore :", lu(), "| un simple « oui » n'accepte pas :", "nregistré" not in str(G._pendant_les_essais("oui")), lu())
SUIVANT.append(PANNE); print("   accepté :", court(str(G._pendant_les_essais("j'accepte ces résultats")), 60), "|", lu(), "| l'ancien est gardé :", any(d.startswith("attendus_avant_") for d in os.listdir(os.path.join(G._dossier_github(), "essais")))); finir_essais()
for phrase in ("tu peux y régler ?", "corrige les erreurs", "règle ça", "répare-le toi-même"):
    SUIVANT.append(PANNE)
    print(f"   « {phrase} » :", court(str(tour(phrase) or G._pendant_les_essais(phrase)), 60), "| tests relancés :", finir_essais() == ANNONCES[0] or len(VUS))
print("   « oui » n'envoie rien :", "Publié" not in str(tour("oui")), len(GH.pulls) == n)
SUIVANT.append(PANNE)
outil("github_publier", depot="carnet", titre="En douce")
r = str(tour("oui"))
print("   l'IA ne passe pas à côté :", court(r, 60), "| envoyé :", len(GH.pulls) - n)
finir_essais()
r = tour("publie sans les tests")
print("   ta décision, écrite dans la demande :", "ATTENTION, à ta demande, SANS tests réussis : 1 test(s) en échec" in r)
tour("non")
from types import SimpleNamespace as NS_
_P, n_ias = G.happy_passerelle, len(IAS)
_vrais_P = _P.plus_fortes, _P.completion_forte
_P.plus_fortes = lambda: [("gemini", "gemini-4-hydrogen")]
_P.completion_forte = lambda m: (NS_(choices=[NS_(message=NS_(content="{}"))]), "gemini-4-hydrogen")
ecrire_carnet("carnet.py", "def compter():\n    return 4\n")
SUIVANT.append(PANNE); tour("mets à jour le dépôt carnet"); r = finir_essais()
print("   une IA plus forte en renfort :", n_ias, "sans elle,", len(IAS), "avec | dit :", "IA gratuite appelée en renfort : gemini-4-hydrogen" in r)
_P.plus_fortes, _P.completion_forte = _vrais_P
ecrire_carnet("carnet.py", "def compter():\n    return 3\n")
SUIVANT.append({"corrections": {"carnet.py": ("def compter():\n    return 1\n", "le compte repart de un")}})
tour("mets à jour le dépôt carnet")
r = finir_essais()
print("   corrigé par HAPPY :", "J'ai corrigé carnet.py (le compte repart de un), aussi sur ton PC après ton « oui »" in r, "| PC pas encore changé :", "return 3" in lire_carnet("carnet.py"))
r = str(tour("oui"))
_e = G.envoi_pour_interface()
print("   la barre à la fin :", _e["etape"], _e["etat"], "/pull/" in _e["lien"], G._envoi["vues"])
print("   après le « oui » :", r.startswith("Publié sur GitHub"), "Corrigé aussi sur ton PC : carnet.py" in r, "return 1" in lire_carnet("carnet.py"))
gardes = [open(os.path.join(d_, f_), encoding="utf-8").read() for d_, _s, fs_ in os.walk(os.path.join(G._dossier_github(), "essais", "avant_correction")) for f_ in fs_]
print("   ancienne version gardée :", gardes)
ecrire_carnet("carnet.py", "def compter():\n    return 7\n")
SUIVANT.append(dict(PANNE, corrections={"carnet.py": ("def compter():\n    return 8\n", "compte juste")}))
tour("mets à jour le dépôt carnet")
r = finir_essais()
print("   un test réparé, un autre non :", "Déjà réparé, gardé pour le prochain essai : carnet.py (compte juste)" in r, "| PC pas changé :", "return 7" in lire_carnet("carnet.py"))
SUIVANT.append({})
tour("mets à jour le dépôt carnet")
finir_essais()
print("   essai suivant, la réparation est déjà là :", VUS[-1]["carnet.py"])
tour("non")
p_ = G.preparation(); p_["FLO-dev/Carnet"] = {"fichiers": {"vieux.py": {"contenu": "ancien", "depuis_pc": True, "sha_base": None}}, "metadonnees": {}, "t": 1}; p_.pop("flo-dev/carnet"); G._sauver_prep(p_)
ecrire_carnet("carnet.py", "def compter():\n    return 9\n")
SUIVANT.append({})
tour("mets à jour le dépôt carnet")
finir_essais()
print("   une ancienne préparation, écrite autrement, n'est pas mélangée :", sorted(G.preparation()), "vieux.py" not in VUS[-1], VUS[-1]["carnet.py"])
tour("non")
import zipfile
HAPPY_ = tempfile.mkdtemp(prefix="happy_"); vrai_dossier, G._dossier_happy = G._dossier_happy, lambda: HAPPY_
print("   rien en réserve :", court(tour("reviens à la version qui marche"), 60))
with zipfile.ZipFile(happy_essais.chemin_version(HAPPY_, os.path.join(G._dossier_github(), "essais")), "w") as z_:
    z_.writestr("happy.py", "bon"); z_.writestr("web/app.js", "bon")
open(os.path.join(HAPPY_, "happy.py"), "w").write("cassé")
print("  ", court(tour("Happy, reviens à la version qui marche"), 95), "|", open(os.path.join(HAPPY_, "happy.py")).read())
print("   l'ancien est gardé :", [f_ for _d, _s, fs_ in os.walk(os.path.join(G._dossier_github(), "essais", "avant_retour")) for f_ in fs_], "| encore :", tour("reviens à la version qui marche"))
G._dossier_happy = vrai_dossier
ecrire_carnet("carnet.py", "def compter(:\n")
r = tour("mets à jour le dépôt carnet")
print("   code illisible, tout de suite :", court(r.split("\n\n")[-1], 130))
ecrire_carnet("carnet.py", "def compter():\n    return 4\n")
SUIVANT.append(happy_essais.Impossible("il faut Python"))
tour("mets à jour le dépôt carnet")
print("   tests impossibles :", court(finir_essais(), 110))
print("   conversation :", j.historique_conversation[-1]["content"] == ANNONCES[-1])
outil("github_retirer_modification", depot="carnet")
os.remove(os.path.join(CARNET, "tests", "lancer.py"))
en_ligne_carnet(**{"README__md": TABLE_EN, "README__fr__md": TABLE_FR})
G._noter_envoyes("flo-dev/carnet", {"README.md": sha_blob(TABLE_EN), "README.fr.md": sha_blob(TABLE_FR)})
happy_essais.essayer, _TF._dire = _vrai_essayer, _dire_vrai
print("=== 15e) un fichier abandonné quitte GitHub, pas le PC")
en_ligne_carnet(vieux__py="x = 1\n", ailleurs__py="y = 2\n")
G._noter_envoyes("flo-dev/carnet", {"vieux.py": sha_blob("x = 1\n")})
ecrire_carnet("vieux.py", "x = 1\n")
ecrire_carnet(".happyretires", "# abandonnés\nvieux.py\nailleurs.py\nweb/\n*.md\n")
r = tour("mets à jour le dépôt carnet")
print("   annoncé :", "Retirés de GitHub, plus utilisés : vieux.py." in r or "plus utilisés : vieux.py" in r, "| dans le « oui » :", "retiré(s) du dépôt : vieux.py" in r)
tour("oui")
b = GH.depots["flo-dev/carnet"]["branches"]
f = GH.depots["flo-dev/carnet"]["commits"][next(v for k_, v in b.items() if k_.startswith("happy/"))]["fichiers"]
print("   retiré en ligne :", "vieux.py" not in f, "| encore sur le PC :", os.path.isfile(os.path.join(CARNET, "vieux.py")),
      "| jamais envoyé par le PC, gardé :", "ailleurs.py" in f, "| motifs ignorés :", "README.md" in f)
for k_ in [k_ for k_ in b if k_.startswith("happy/")]:
    b.pop(k_)
print("=== 15d) un gros envoi passe, un mauvais dossier non")
for i_ in range(180):
    ecrire_carnet(f"module_{i_:03d}.py", f"N = {i_}\n")
paquet, G.PAQUET_ARBRE = G.PAQUET_ARBRE, 400
r = tour("mets à jour le dépôt carnet")
print("   nombre annoncé dans la demande de « oui » :", re.search(r"dans flo-dev/carnet : (\d+) fichier", r).group(1))
r = tour("oui")
G.PAQUET_ARBRE = paquet
b = GH.depots["flo-dev/carnet"]["branches"]
f = GH.depots["flo-dev/carnet"]["commits"][next(v for k_, v in b.items() if k_.startswith("happy/"))]["fichiers"]
print("  ", court(r, 60), "| tous là :", sum(k_.startswith("module_") for k_ in f), "| le reste gardé :", "carnet.py" in f)
en_ligne_carnet(**{f"autre_{i_}__py": "x\n" for i_ in range(400)})
ecrire_carnet("module_999.py", "N = 999\n")
r = outil("github_synchroniser_projet", depot="carnet")
print("   autre dossier :", "ne ressemble pas à flo-dev/carnet" in r)
print("   identifiant Windows pris pour un téléphone :", G.donnees_perso_dans("{e22ad333-b25f-460c-83d0-0581107395c9}"), "| vrai numéro :", G.donnees_perso_dans("Appelle le 05 81 10 73 95"))
print("   versions du PC reconnues :", G._deja_du_pc(CARNET, G._README_LIVRES | {"a" * 40}) == G._README_LIVRES)
GH.depots.pop("flo-dev/carnet")
G._oublier_cache()
shutil.rmtree(CARNET, ignore_errors=True)
j._orchestrateur.completion = completion
print("=== 16) HAPPY photographie ses pages pour le README")


class FenetreHappy:
    title = "H.A.P.P.Y 9.5"

    def __init__(self):                 # nouvelle interface : état de la coque + page de l'interface classique
        self.etat, self.page, self.vues = "conversation", "chat", []

    def evaluate_js(self, code):
        if code == G._JS_OU:
            return json.dumps({"c": self.etat, "p": self.page})
        m = re.search(r'\}\)\("(\w+)"\)$', code)
        if m and code.startswith(G._JS_ALLER.split("%s")[0]):
            p = m.group(1)
            if p in ("repos", "conversation"):
                self.etat = p
            else:
                self.etat, self.page = "travail", p
            self.vues.append(p)
            return "ok"
        raise RuntimeError("ReferenceError")


FEN = FenetreHappy()
_fen, _photo = G._fenetre_happy, G._photographier
HAPPY_PC = tempfile.mkdtemp(prefix="happy_pc_")          # le dossier de HAPPY sur le PC (jamais le vrai dépôt)
os.makedirs(os.path.join(HAPPY_PC, "docs", "captures"))
with open(os.path.join(HAPPY_PC, "docs", "captures", "vieille.jpg"), "wb") as f:
    f.write(b"\xff\xd8ancienne")
with open(os.path.join(HAPPY_PC, "README.md"), "wb") as f:
    f.write(b"# HAPPY\r\n![Ancienne](docs/captures/vieille.jpg)\r\n![Console](docs/captures/console.jpg)\r\n")
with open(os.path.join(HAPPY_PC, "happy.py"), "w") as f:
    f.write("print('HAPPY')\n")
_dossier_happy = G._dossier_happy
G._dossier_happy = lambda: HAPPY_PC
G._fenetre_happy = lambda: None
print("   sans fenêtre :", court(outil("github_captures", depot="mon-projet"), 100))
G._fenetre_happy = lambda: FEN
G._photographier = lambda f: b"\xff\xd8\xff\xe0JPEG " + f.page.encode() + b"\x00\xff" * 50
print("  ", court(outil("github_captures", depot="mon-projet"), 300))
prep = G.preparation()["flo-dev/mon-projet"]["fichiers"]
print("   préparées :", sorted(c for c in prep if c.startswith("docs/captures/")))
print("   pages visitées :", FEN.vues, "| remis comme avant :", FEN.etat, FEN.page)
print("   pages perso évitées :", not set(FEN.vues[:-1]) & G.PAGES_PERSONNELLES, "| copie sur le PC :",
      sorted(os.listdir(os.path.join(G._dossier_github(), "captures")))[:3])
print("   dans le dossier de HAPPY :", sorted(os.listdir(os.path.join(HAPPY_PC, "docs", "captures"))))
print("   README du PC :", open(os.path.join(HAPPY_PC, "README.md"), "rb").read())
print("   marquées « depuis le PC » :", all(prep[c].get("depuis_pc") for c in prep if c.startswith("docs/captures/")))
FEN.vues.clear()
outil("github_captures", depot="mon-projet", pages="memoire")
print("   page perso demandée :", FEN.vues)
FEN.vues.clear()
outil("github_captures", depot="mon-projet", pages="toutes les pages non personnelles")
print("   liste mal écrite par l'IA -> pages par défaut :", FEN.vues[:-1] == [sc[0] for sc in G.SCENES_CAPTURES])
FEN.vues.clear()
outil("github_captures", depot="mon-projet", pages="Plans, Docteur PC, Mes IA")
print("   noms affichés compris :", FEN.vues[:-1])
print("   aperçu avant le oui :", court(outil("github_publier", depot="mon-projet"), 260))
tour("non")
G._photographier = lambda f: (_ for _ in ()).throw(OSError("écran verrouillé"))
print("   photo ratée :", court(outil("github_captures", depot="mon-projet", pages="docteur"), 160))
outil("github_retirer_modification", depot="mon-projet")
G._photographier = lambda f: b"\xff\xd8\xff\xe0JPEG " + f.page.encode() + b"\x00\xff" * 50
c_main = dep["branches"]["main"]
nf = dict(dep["trees"][dep["commits"][c_main]["tree"]], **{"README.md": (
    "# HAPPY\n![La console de HAPPY](docs/captures/console.jpg)\n"
    '<p><img src="docs/captures/plan.jpg" width="49%" alt="Un plan"> <img src="docs/captures/memoire.jpg" width="49%" alt="Ce que HAPPY sait de toi"></p>\n'
    '<p><img src="docs/captures/couleurs.jpg" width="49%" alt="Atelier de couleurs"></p>\n![Révision](docs/captures/revision.jpg)\n')})
dep["trees"]["fusion2"] = nf
dep["commits"]["fusion2"] = {"tree": "fusion2", "fichiers": dict(nf), "parents": [c_main], "message": "README avec images"}
dep["branches"]["main"] = "fusion2"
FEN.vues.clear()
r = tour("mets les nouvelles captures dans le README de mon-projet")
print("   phrase directe (sans IA) :", court(r, 400))
readme = G.preparation()["flo-dev/mon-projet"]["fichiers"].get("README.md", {}).get("contenu", "")
print("   README : images citées :", re.findall(r"docs/captures/([\w.-]+)\.jpg", readme))
print("   textes alternatifs :", re.findall(r'alt="([^"]*)"', readme) + re.findall(r"!\[([^\]]*)\]", readme))
print("   « non » :", court(tour("non"), 40))
G._fenetre_happy, G._photographier = _fen, _photo
outil("github_retirer_modification", depot="mon-projet")
for phrase in ["il a mis d'anciennes images dans le readme, mets les nouvelles captures",
               "mets de nouvelles captures dans le README de HAPPY-code", "envoie mes modifications sur GitHub",
               "synchronise HAPPY-code", "met a jour le dépot Happy_framework", "mets à jour le README de mon dépôt HAPPY-code",
               "ajoute une image de chat dans mes notes"]:
    o = mission_lancee(phrase)
    print("  ", phrase, "->", "mission" if o else "conversation", "|", court((o or "").split(" — ")[-1], 110))
print("16b. Fichiers privés (.happyprive) : jamais publiés ni synchronisés")
ecrire(".happyprive", "# modules de la version complète\nhappy_prive.py\nprive/\n")
ecrire("happy_prive.py", "print('privé')\n")
ecrire("prive/cle.py", "x = 1\n")
pv = G._prives(PROJ)
print("   motifs :", [m.pattern for m in pv["prives"]], "| liste blanche :", pv["publie"])
for c in ["happy_prive.py", "prive/cle.py", "HAPPY_PRIVE.PY", "happy.py", ".happyprive"]:
    print("  ", c, "->", G._raison_exclusion(c, 10, pv) or "publié")
print("  ", court(outil("github_synchroniser_projet", depot="mon-projet", dossier=PROJ), 300))
q = G.preparation().get("flo-dev/mon-projet", {}).get("fichiers", {})
print("   préparés :", sorted(q), "| privés absents :", not any("prive" in c and c != ".happyprive" for c in q))
outil("github_retirer_modification", depot="mon-projet")
print("16c. Liste blanche (.happypublie), informations personnelles, anciennes captures")
ecrire(".happypublie", "# seuls ceux-ci partent\n*.py\n*.md\nweb/\ndocs/\ntests/\n.happypublie\n")
ecrire("Portfolio/contact.html", "<p>Mon CV</p>\n")
ecrire("docs/captures/console.jpg", b"\xff\xd8a")
ecrire("docs/captures/memoire.jpg", b"\xff\xd8b")
ecrire("README.md", "# HAPPY\n\n![Console](docs/captures/console.jpg)\n")
ecrire("docs/contact.md", "Écris-moi : flo." + "perso@gmail.com ou au 07 49 14 32 11\n")
ecrire("docs/aide.md", "Exemple : toi@gmail.com, 06 12 34 56 78\n")
ecrire("web/vendor/lib.js", "// (c) auteur.lib@gmail.com\n")
ecrire("tests/faux.txt", "faux : jean." + "dupont@gmail.com 07 11 22 33 44\n")
pv = G._prives(PROJ)
for c in ["Portfolio/contact.html", "happy.py", "web/app.js", "outils/config_locale.py", "docs/captures/console.jpg",
          "docs/captures/memoire.jpg", ".happyprive"]:
    print("  ", c, "->", G._raison_exclusion(c, 10, pv) or "autorisé")
for t in ["flo." + "perso@gmail.com", "toi@gmail.com", "07 49 14 32 11", "+3374" + "9143211", "06 12 34 56 78",
          "1267650600228229401496703205376", "contact@example.com"]:
    print("   perso ?", t, "->", G.donnees_perso_dans(t))
print("  ", court(outil("github_synchroniser_projet", depot="mon-projet", dossier=PROJ), 400))
q = G.preparation().get("flo-dev/mon-projet", {}).get("fichiers", {})
print("   préparés :", sorted(q))
outil("github_retirer_modification", depot="mon-projet")
os.remove(os.path.join(PROJ, ".happypublie"))
print("16d. Publier le code de HAPPY : captures reprises d'abord (fenêtre ouverte)")
with open(os.path.join(HAPPY_PC, "docs", "captures", "plan.jpg"), "wb") as f:
    f.write(b"\xff\xd8ancien plan")
G._fenetre_happy = lambda: FEN
G._photographier = lambda f: b"\xff\xd8\xff\xe0JPEG " + f.page.encode() + b"\x00\xff" * 50
FEN.vues.clear()
r = outil("github_preparer_projet", dossier=HAPPY_PC, nom_depot="happy-pc")
print("  ", court(r, 500))
print("   pages photographiées :", FEN.vues[:-1] == [sc[0] for sc in G.SCENES_CAPTURES],
      "| plan.jpg remplacé :", open(os.path.join(HAPPY_PC, "docs", "captures", "plan.jpg"), "rb").read()[:12])
FEN.vues.clear()
outil("github_preparer_projet", dossier=PROJ, nom_depot="autre-projet")
print("   autre projet : pas de captures :", FEN.vues == [])
j.CONFIG["github_captures_auto"] = False
outil("github_preparer_projet", dossier=HAPPY_PC, nom_depot="happy-pc")
print("   réglage coupé : pas de captures :", FEN.vues == [])
j.CONFIG["github_captures_auto"] = True
G._fenetre_happy = lambda: None
print("   sans fenêtre, l'envoi continue :", court(outil("github_preparer_projet", dossier=HAPPY_PC, nom_depot="happy-pc"), 70))
G._fenetre_happy, G._photographier, G._dossier_happy = _fen, _photo, _dossier_happy
for d in ("flo-dev/happy-pc", "flo-dev/autre-projet"):
    G.preparation().pop(d, None)
shutil.rmtree(HAPPY_PC, ignore_errors=True)
shutil.rmtree(PROJ, ignore_errors=True)
print("17. Les tests échouent sur GitHub, mais pas ici")
_api_vrai, _infos_vrai, _plateforme = G._api, G._infos, sys.platform
G._infos = lambda d: {"default_branch": "main"}
def essai_github(plateforme, *rates):
    G._api = lambda m, c, **k: ({"jobs": [{"name": f"Tests ({s})", "conclusion": "failure" if s in rates else "success"} for s in ("Windows", "Linux", "macOS")]}
                                if c.endswith("/runs/7/jobs") else {"workflow_runs": [{"id": 7, "html_url": "https://github.com/x/y/actions/runs/7"}]})
    sys.platform = plateforme
    try:
        return G._echecs_ailleurs("flo-dev/happy")
    finally:
        sys.platform = _plateforme
print("   PC Windows, Linux en échec :", essai_github("win32", "Linux"))
print("   PC Windows, Linux et macOS en échec :", essai_github("win32", "Linux", "macOS")[0])
print("   PC Windows, Windows aussi en échec :", essai_github("win32", "Windows", "Linux"), "| aucun échec :", essai_github("win32"))
print("   PC Linux, Windows en échec :", essai_github("linux", "Windows")[0])
G._api, G._infos = _api_vrai, _infos_vrai
print("18. Un jeton sans le droit « Workflows » : le reste part, et HAPPY dit quoi ajouter")
CI = ".github/workflows/tests.yml"
def sans_droit(methode, url, json=None, **k):               # comme GitHub : 403 dès que l'envoi touche aux tests automatiques
    if methode == "POST" and url.endswith("/git/trees") and any(x["path"] == CI for x in json["tree"]):
        return GH.rep(403, {"message": "Resource not accessible by personal access token"})
    return GH(methode, url, json=json, **k)
def publier_ci(*fichiers):
    G._oublier_cache()
    for c in fichiers:
        G.github_modifier_fichier("site-bts", c, "name: Tests\n")
    p = G.preparation()["flo-dev/site-bts"]
    G._approbations["flo-dev/site-bts"] = (G._empreinte("flo-dev/site-bts", p), time.time())
    avant = set(GH.depots["flo-dev/site-bts"]["branches"])
    r = G.github_publier("site-bts", "Tests partout")
    b = [x for x in GH.depots["flo-dev/site-bts"]["branches"] if x not in avant]
    en_ligne = GH.depots["flo-dev/site-bts"]["commits"][GH.depots["flo-dev/site-bts"]["branches"][b[0]]]["fichiers"] if b else {}
    G.github_retirer_modification("site-bts")
    for x in b: GH.depots["flo-dev/site-bts"]["branches"].pop(x)
    return r, [c for c in fichiers if c in en_ligne]
G._transport = sans_droit
r, partis = publier_ci(CI, "docs/ci.md"); print("   partis :", partis, "|", r[r.find("Le reste"):][:120])
r, partis = publier_ci(CI); print("   rien d'autre à envoyer :", partis, "|", r[:60])
G._transport = GH
r, partis = publier_ci(CI, "docs/ci.md"); print("   avec le droit :", partis, "| rien à signaler :", "Workflows" not in r)
print("=== fin")
