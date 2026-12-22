"""
HAPPY -- PUBLIER L'INSTALLEUR SUR GITHUB (une Release, d'un double-clic sur publier_github.bat)

    python publier_github.py                    # publie installateur\\Happy-Setup.exe dans la Release vX.Y
    python publier_github.py --depot moi/happy  # sur un autre dépôt que celui des mises à jour
    python publier_github.py --oui              # sans la question de confirmation (à éviter)

Ce qu'il fait :
    1. lit la version dans happy.py et vérifie que installateur\\Happy-Setup.exe existe et n'est pas plus vieux que le code ;
    2. vérifie GitHub CLI (« gh ») et ta connexion (« gh auth login », une seule fois) : AUCUN jeton n'est écrit
       dans un fichier ;
    3. prend les notes de la version dans CHANGELOG.md (sans les passages privés) ;
    4. te montre tout et attend ton « o » ;
    5. crée la Release vX.Y avec l'installeur et son empreinte SHA-256, ou remplace le fichier si la Release existe.
HAPPY (les installations déjà faites) trouve alors la mise à jour tout seul : il lit la dernière Release du dépôt.
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

ICI = os.path.dirname(os.path.abspath(__file__))
INSTALLEUR = os.path.join(ICI, "installateur", "Happy-Setup.exe")


def version() -> str:
    with open(os.path.join(ICI, "happy.py"), encoding="utf-8") as f:
        m = re.search(r'^VERSION_JARVIS\s*=\s*"([^"]+)"', f.read(), re.M)
    if not m:
        raise SystemExit("[ERREUR] Version introuvable dans happy.py.")
    return m.group(1)


def depot_par_defaut() -> str:
    """Le dépôt où HAPPY cherche ses mises à jour (url_verification_maj de happy.py)."""
    with open(os.path.join(ICI, "happy.py"), encoding="utf-8") as f:
        m = re.search(r'"url_verification_maj":\s*"https://github\.com/([\w.-]+/[\w.-]+)', f.read())
    return m.group(1) if m else ""


def affichee(v: str) -> str:
    """« 7.5 »"""
    return ".".join(v.split(".")[:2])


def notes(v: str) -> str:
    """La section « ## X.Y » du journal (version affichée)."""
    v = affichee(v)
    try:
        with open(os.path.join(ICI, "CHANGELOG.md"), encoding="utf-8") as f:
            texte = f.read()
    except OSError:
        return f"HAPPY {v}"
    m = re.search(rf"^## {re.escape(v)}\b.*?(?=^## |\Z)", texte, re.M | re.S)
    return (m.group(0).strip() if m else f"HAPPY {v}") + "\n\nInstallation : télécharge **Happy-Setup.exe** ci-dessous et lance-le."


def gh(*args, verifier=True) -> subprocess.CompletedProcess:
    r = subprocess.run(["gh", *args], capture_output=True, text=True, encoding="utf-8", errors="replace")
    if verifier and r.returncode != 0:
        raise SystemExit(f"[ERREUR] gh {' '.join(args[:2])} : {(r.stderr or r.stdout).strip()[-400:]}")
    return r


def sha256(chemin: str) -> str:
    h = hashlib.sha256()
    with open(chemin, "rb") as f:
        for bloc in iter(lambda: f.read(1 << 20), b""):
            h.update(bloc)
    return h.hexdigest()


def main(argv=None) -> int:
    a = argparse.ArgumentParser(description="Publie installateur\\Happy-Setup.exe dans une Release GitHub.")
    a.add_argument("--depot", default="", help="propriétaire/dépôt (par défaut : celui des mises à jour de HAPPY)")
    a.add_argument("--oui", action="store_true", help="ne pas demander de confirmation")
    o = a.parse_args(argv)

    v = version()
    tag = f"v{v}"
    if not os.path.isfile(INSTALLEUR):
        raise SystemExit("[ERREUR] installateur\\Happy-Setup.exe introuvable : lance d'abord build_web.bat.")
    if os.path.getmtime(INSTALLEUR) < os.path.getmtime(os.path.join(ICI, "happy.py")):
        raise SystemExit("[ERREUR] L'installeur est plus vieux que happy.py : relance build_web.bat pour qu'il contienne la version "
                         f"{v}.")
    if not shutil.which("gh"):
        raise SystemExit("[ERREUR] GitHub CLI absent : installe-le (cli.github.com, ou « winget install GitHub.cli »), "
                         "puis lance une fois « gh auth login ».")
    if gh("auth", "status", verifier=False).returncode != 0:
        raise SystemExit("[ERREUR] Tu n'es pas connecté à GitHub : lance une fois « gh auth login » (connexion dans le navigateur).")
    depot = o.depot or depot_par_defaut()
    if not re.fullmatch(r"[\w.-]+/[\w.-]+", depot or ""):
        raise SystemExit("[ERREUR] Dépôt inconnu : précise-le avec --depot propriétaire/nom.")
    info = json.loads(gh("repo", "view", depot, "--json", "visibility,url").stdout or "{}")
    public = str(info.get("visibility", "")).upper() == "PUBLIC"
    empreinte = sha256(INSTALLEUR)
    existe = gh("release", "view", tag, "--repo", depot, verifier=False).returncode == 0
    taille = os.path.getsize(INSTALLEUR) / 1e6
    print(f"\n  Dépôt      : {depot} ({'public' if public else 'privé'})")
    print(f"  Release    : {tag} {'(existe déjà : le fichier sera REMPLACÉ)' if existe else '(nouvelle)'}")
    print(f"  Fichier    : installateur\\Happy-Setup.exe ({taille:.1f} Mo)")
    print(f"  SHA-256    : {empreinte}")
    print("  Notes      :", notes(v).splitlines()[0][:90])
    if not o.oui:
        if input("\n  Publier sur GitHub ? (o/N) ").strip().lower() not in ("o", "oui", "y", "yes"):
            print("  Rien n'a été publié.")
            return 1
    with tempfile.TemporaryDirectory() as tmp:
        fichier_sha = os.path.join(tmp, "Happy-Setup.exe.sha256")
        with open(fichier_sha, "w", encoding="ascii") as f:
            f.write(f"{empreinte}  Happy-Setup.exe\n")
        fichier_notes = os.path.join(tmp, "notes.md")
        with open(fichier_notes, "w", encoding="utf-8") as f:
            f.write(notes(v))
        if existe:
            gh("release", "upload", tag, INSTALLEUR, fichier_sha, "--repo", depot, "--clobber")
        else:
            gh("release", "create", tag, INSTALLEUR, fichier_sha, "--repo", depot, "--title",
               f"HAPPY {affichee(v)}" + (f" (correctif {v.split('.')[2]})" if v.split(".")[2:] not in ([], ["0"]) else ""),
               "--notes-file", fichier_notes, "--latest")
    url = (gh("release", "view", tag, "--repo", depot, "--json", "url", verifier=False).stdout or "")
    try:
        url = json.loads(url).get("url", "")
    except ValueError:
        url = ""
    print(f"\n  [OK] HAPPY {v} est en ligne : {url or depot}")
    print("  Les HAPPY déjà installés la proposeront d'eux-mêmes (Réglages › Système › Mises à jour).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
