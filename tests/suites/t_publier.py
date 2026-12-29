import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# Publication de l'installeur sur GitHub : faux « gh » (aucun appel réseau), faux projet dans un dossier temporaire.
import sys, os, time, json, builtins
from types import SimpleNamespace as NS
sys.path.insert(0, RACINE)
import publier_github as P

PROJ = os.path.abspath("projet_%d" % int(time.time()))
os.makedirs(os.path.join(PROJ, "installateur"))
open(os.path.join(PROJ, "happy.py"), "w", encoding="utf-8").write('VERSION_JARVIS = "9.1"\nX = {"url_verification_maj": "https://github.com/moi/happy_maj"}\n')
B = "PRI" + "VE"                     # balises écrites en morceaux : l'édition publique ne doit pas les prendre pour les siennes
open(os.path.join(PROJ, "CHANGELOG.md"), "w", encoding="utf-8").write(
    f"# HAPPY 9.1\n\n## 9.1 · Nouveautés\n- Une fonction.\n<!-- <{B}> -->\n- Un secret.\n<!-- </{B}> -->\n- Une autre.\n\n## 9.0 · Avant\n- vieux\n")
exe = os.path.join(PROJ, "installateur", "Happy-Setup.exe")
open(exe, "wb").write(b"MZ" + b"x" * 1000)
for nom in P.MODULES_PRIVES:
    open(os.path.join(PROJ, nom), "w", encoding="utf-8").write(f"# {nom}\nSECRET = 'code privé'\n")
for nom, contenu in {"web/index.html": "<html>", "web/app.js": "1;\r\n", "web/modeles/gros.glb": "x" * 5000, "construire_app.py": "", "installer.sh": "",
                     ".github/happy_release/README.md": "en", ".github/happy_release/README.fr.md": "fr",
                     ".github/happy_release/index.html": "page", ".github/happy_release/workflows/mac-linux.yml": "name: x", ".github/happy_release/workflows/windows.yml": "name: w"}.items():
    os.makedirs(os.path.dirname(os.path.join(PROJ, nom)), exist_ok=True)
    open(os.path.join(PROJ, nom), "w", encoding="utf-8", newline="").write(contenu)
P.ICI, P.INSTALLEUR = PROJ, exe
P.shutil.which = lambda n: "/faux/gh"
APPELS, ETAT = [], {"public": False, "release": False, "tag": None, "commit": "c1", "vitrine": {}, "secrets": {}, "portees": "'repo', 'workflow'"}


def lire(nom):
    return open(os.path.join(PROJ, nom), "rb").read()


# Le code en ligne : celui du dossier, sans les modules privés ni le gros modèle, et avec des fins de ligne Unix.
CODE = {n: lire(n).replace(b"\r\n", b"\n") for n in ("happy.py", "construire_app.py", "installer.sh", "web/index.html", "web/app.js")}


def faux_api(chemin, methode, corps):
    depot, reste = "/".join(chemin.split("/")[1:3]), "/".join(chemin.split("/")[3:])
    if depot == "moi/Happy_framework":
        if reste == "commits/HEAD":
            return {"sha": ETAT["commit"]}
        if reste.startswith("git/trees/"):
            return {"tree": [{"path": n, "type": "blob", "sha": P._blob(c)} for n, c in CODE.items()]}
        if reste.startswith("git/ref/tags/"):
            return {"object": {"sha": ETAT["tag"]}} if ETAT["tag"] else None
        if reste.startswith("git/refs"):
            ETAT["tag"] = corps["sha"]
            return {}
    if reste == "":
        return {"default_branch": "main"}
    if reste == "git/ref/heads/main":
        return {"object": {"sha": "v1"}}
    if reste.startswith("git/trees/"):
        return {"sha": "a1", "tree": [{"path": n, "sha": P._blob(c.encode())} for n, c in ETAT["vitrine"].items()]}
    if reste == "git/trees":
        ETAT["envoi"] = {e["path"]: e["content"] for e in corps["tree"]}
        return {"sha": "a2"}
    if reste == "git/commits":
        return {"sha": "v2"}
    if reste == "git/refs/heads/main":
        ETAT["vitrine"].update(ETAT["envoi"])
        return {}
    raise AssertionError(chemin)


def faux_gh(*args, verifier=True, entree=None):
    APPELS.append(args)
    if args[:2] == ("auth", "status"):
        return NS(returncode=0, stdout="", stderr=f"- Token scopes: {ETAT['portees']}")
    if args[0] == "api":
        if "contents/happy.py" in args[1]:
            return NS(returncode=0, stdout=CODE["happy.py"].decode(), stderr="")
        r = faux_api(args[1], args[args.index("--method") + 1], json.loads(entree) if entree else None)
        return NS(returncode=0 if r is not None else 1, stdout=json.dumps(r), stderr="")
    if args[0] == "secret":
        ETAT["secrets"].pop(args[2], None)
        if args[1] == "set":
            ETAT["secrets"][args[2]] = entree
    if args[:2] == ("repo", "view"):
        return NS(returncode=0, stdout=json.dumps({"visibility": "PUBLIC" if ETAT["public"] else "PRIVATE"}), stderr="")
    if args[:2] == ("release", "view"):
        if "--json" in args:
            return NS(returncode=0, stdout=json.dumps({"url": "https://github.com/moi/happy_maj/releases/tag/v9.1"}), stderr="")
        return NS(returncode=0 if ETAT["release"] else 1, stdout="", stderr="")
    if args[0] == "release" and args[1] in ("create", "upload"):
        ETAT["fichiers"] = [os.path.basename(a) for a in args if str(a).endswith((".exe", ".sha256", ".zip", ".sig"))]
        for a in args:
            if str(a).endswith(".zip"):
                ETAT["zip"] = open(a, "rb").read()
        if "--notes-file" in args:
            ETAT["notes"] = open(args[args.index("--notes-file") + 1], encoding="utf-8").read()
        ETAT["release"] = True
    return NS(returncode=0, stdout="", stderr="")


P.gh = faux_gh
REPONSES = []
builtins.input = lambda q="": REPONSES.pop(0) if REPONSES else "n"


def essai(nom, argv=(), reponse=None):
    APPELS.clear()
    if reponse is not None:
        REPONSES.append(reponse)
    try:
        code = P.main(list(argv))
    except SystemExit as e:
        code = str(e).splitlines()[0][:110]
    actions = [" ".join(a[:2]) for a in APPELS if a[0] == "release" and a[1] in ("create", "upload") or a[0] == "workflow"]
    print(f"   {nom:34} -> {code} | publié : {actions or 'rien'}")


print("=== 1) dépôt des mises à jour lu dans happy.py, notes de la version SANS les passages privés")
print("   dépôt :", P.depot_par_defaut(), "| version :", P.version())
n = P.notes("9.1")
print("   notes :", n.splitlines()[0], "| secret retiré :", "secret" not in n, "| autre version absente :", "vieux" not in n)

print("\n=== 2) publication (dépôt privé) : demande ton « o », puis crée la Release avec l'exe et son SHA-256")
essai("tu réponds non", reponse="n")
essai("tu réponds oui", reponse="o")
print("   fichiers envoyés :", ETAT.get("fichiers"), "| titre :", "HAPPY 9.1" in str(APPELS), "| notes :", ETAT["notes"].splitlines()[0])
essai("Release déjà là : fichier remplacé", reponse="o")

print("\n=== 3) Mac et Linux : ce que GitHub reçoit pour les fabriquer")
print("   étiquette posée sur le code en ligne :", ETAT["tag"] == "c1", "| secrets :", sorted(ETAT["secrets"]))
print("   dans happy_release :", sorted(ETAT["vitrine"]), "| version.json :", json.loads(ETAT["vitrine"]["version.json"])["version"])
import io, zipfile
z = zipfile.ZipFile(io.BytesIO(ETAT["zip"]))
prive = "code privé"
print("   gros fichiers :", z.namelist())
print("   code privé visible quelque part :", any(prive in str(x) for x in (ETAT["vitrine"], ETAT["secrets"], ETAT["notes"], z.namelist(), APPELS)))
os.environ.update(ETAT["secrets"])
avant = {n: lire(n) for n in P.MODULES_PRIVES}
for n in P.MODULES_PRIVES:
    os.remove(os.path.join(PROJ, n))
P.main(["--deballer-prives"])
print("   modules privés remis à l'identique :", avant == {n: lire(n) for n in P.MODULES_PRIVES})
piege = os.path.join(PROJ, "piege.zip")
with zipfile.ZipFile(piege, "w") as z:
    z.writestr("web/../happy.py", "x")
essai("archive piégée", ["--deballer", piege])

print("\n=== 4) les deux dépôts ne coïncident pas : rien ne part")
bon = dict(CODE)
CODE["happy.py"] = b'VERSION_JARVIS = "9.0"\n'
essai("code en ligne plus vieux", ["--oui"])
CODE.update(bon)
CODE["web/app.js"] = b"2;"
essai("un fichier différent", ["--oui"])
CODE.update(bon)
del CODE["web/index.html"]
essai("un fichier pas en ligne", ["--oui"])
CODE.update(bon)
ETAT["commit"] = "c2"
essai("code changé après la publication", ["--oui"])
ETAT["commit"] = "c1"

print("\n=== 4 bis) avec une clé créateur : l'installeur est signé, sinon rien ne part")
import cle_createur
with open(os.path.join(PROJ, "createur.pub"), "w") as f:
    f.write("A" * 43 + "=")
cle_createur.signer_maj = lambda v, f, sha: {"version": v, "fichier": f, "sha256": sha, "signature": "x"}
essai("signé", ["--oui"])
print("   fichiers envoyés :", ETAT.get("fichiers"))
def phrase_fausse(*a): raise SystemExit("[ERREUR] Phrase de passe incorrecte : rien n'a été publié.")
cle_createur.signer_maj = phrase_fausse
essai("phrase de passe fausse", ["--oui"])
essai("--sans-signature", ["--oui", "--sans-signature"])
os.remove(os.path.join(PROJ, "createur.pub"))

print("\n=== 5) les mêmes noms partout (vrais fichiers du projet)")
import happy_os
vrai = lambda n: open(os.path.join(RACINE, *n.split("/")), encoding="utf-8").read()
for nom in ("README.md", "README.fr.md", ".github/happy_release/README.md", ".github/happy_release/README.fr.md", ".github/happy_release/index.html"):
    t = vrai(nom)
    print(f"   {nom:40}", all(f in t for f in happy_os.FICHIERS_APPLI.values()) and "Happy-Setup.exe" in t)
usine = vrai(".github/happy_release/workflows/mac-linux.yml")
print("   fabrication : archive", P.GROS in usine, "| secrets", all(f"secrets.{P.NOM_SECRET}{i} " in usine for i in range(1, P.SECRETS_MAX + 1)),
      "| ni push ni demande de fusion", "pull_request" not in usine and "push:" not in usine)

print("\n=== 6) refus")
ETAT["public"] = True
essai("dépôt public", ["--oui"])
os.utime(exe, (time.time() - 3600, time.time() - 3600))
essai("installeur plus vieux que le code", ["--oui"])
os.remove(exe)
essai("pas d'installeur", ["--oui"])
