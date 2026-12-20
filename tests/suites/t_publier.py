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
P.ICI, P.INSTALLEUR = PROJ, exe
P.shutil.which = lambda n: "/faux/gh"
APPELS, ETAT = [], {"public": False, "release": False}


def faux_gh(*args, verifier=True):
    APPELS.append(args)
    if args[:2] == ("auth", "status"):
        return NS(returncode=0, stdout="", stderr="")
    if args[:2] == ("repo", "view"):
        return NS(returncode=0, stdout=json.dumps({"visibility": "PUBLIC" if ETAT["public"] else "PRIVATE"}), stderr="")
    if args[:2] == ("release", "view"):
        if "--json" in args:
            return NS(returncode=0, stdout=json.dumps({"url": "https://github.com/moi/happy_maj/releases/tag/v9.1"}), stderr="")
        return NS(returncode=0 if ETAT["release"] else 1, stdout="", stderr="")
    if args[0] == "release" and args[1] in ("create", "upload"):
        ETAT["fichiers"] = [os.path.basename(a) for a in args if str(a).endswith((".exe", ".sha256"))]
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
    actions = [" ".join(a[:2]) for a in APPELS if a[0] == "release" and a[1] in ("create", "upload")]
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

print("\n=== 3) refus")
ETAT["public"] = True
essai("dépôt public", ["--oui"])
os.utime(exe, (time.time() - 3600, time.time() - 3600))
essai("installeur plus vieux que le code", ["--oui"])
os.remove(exe)
essai("pas d'installeur", ["--oui"])
