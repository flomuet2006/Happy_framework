"""
HAPPY -- L'INSTALLEUR WINDOWS FABRIQUÉ PAR GITHUB (une aide pour « publie l'installateur »)

Sur le PC, publier_tout.py appelle par_github() avant de fabriquer lui-même :
    1. l'installeur se fabrique dans happy_release (.github/happy_release/workflows/windows.yml), avec les mêmes build_exe.bat,
       build_web.bat et happy_web.iss que sur le PC, sur le code exact qui vient d'être fusionné ;
    2. il passe par une Release en BROUILLON (« fabrication-… ») que seul le propriétaire du dépôt voit, effacée à la fin ;
    3. le PC le télécharge et vérifie son empreinte. La suite ne change pas : ton « o », ta phrase de passe, la mise en ligne.
Au moindre souci, Echec : publier_tout.py fabrique alors sur le PC, comme avant. La phrase de passe ne quitte jamais le PC.

Sur la machine de GitHub :  python publier_windows.py construire    fabrique, refuse un installeur incomplet, essaie l'appli
"""
import os
import re
import secrets
import subprocess
import sys
import tempfile
import time

import publier_github as P

FABRICATION = "windows.yml"
MARQUE = "fabrication-"                  # les brouillons de ce script, et eux seuls, commencent ainsi
SECRET_GOOGLE = "GOOGLE_ACCES"
NOM = "Happy-Setup.exe"
PAUSE_S, ATTENTE_S, PANNE_S, DEPART_S = 20, 100 * 60, 10 * 60, 120
# Ce qui sert à fabriquer l'installeur sans être comparé par publier_github.comparer().
ANNEXES = ("build_exe.bat", "build_web.bat", "happy_web.iss", "lire_version.py", "cle_createur.py", "publier_windows.py", "happy.ico",
           "createur.pub", "LICENCES_TIERCES.md", "LICENCE_OpenJarvis_Apache-2.0.txt")


class Echec(Exception):
    """GitHub n'a pas donné d'installeur : le PC prend le relais."""


# ------------------------------------------------------------ sur le PC
def verifier_annexes(code: str, commit: str):
    """publier_github.py compare le code de l'appli ; ici, les outils et la voix qui entrent aussi dans l'installeur."""
    voix = os.path.join(P.ICI, "voix")
    noms = list(ANNEXES) + [f"voix/{f}" for f in (sorted(os.listdir(voix)) if os.path.isdir(voix) else [])]
    en_ligne = {e["path"]: e["sha"] for e in P.api(f"repos/{code}/git/trees/{commit}?recursive=1").get("tree", [])}
    for nom in noms:
        chemin = os.path.join(P.ICI, *nom.split("/"))
        if not os.path.isfile(chemin):
            continue
        with open(chemin, "rb") as f:
            contenu = f.read()
        if en_ligne.get(nom) not in (P._blob(contenu), P._blob(contenu.replace(b"\r\n", b"\n"))):
            raise Echec(f"{nom} n'est pas le même en ligne et dans ce dossier")


def effacer(depot: str, brouillon: str):
    if brouillon.startswith(MARQUE):
        P.gh("release", "delete", brouillon, "--repo", depot, "--yes", verifier=False)


def lancer(depot: str, v: str, commit: str, gros: list, brouillon: str) -> int:
    """Donne à GitHub ce qu'il lui faut, lance la fabrication et renvoie son numéro."""
    P.accorder_vitrine(depot, v, seulement=(".github/workflows/" + FABRICATION,))
    P.envoyer_prives(depot, v)
    google = os.path.join(P.ICI, "google_acces.json")
    if os.path.isfile(google):
        with open(google, encoding="utf-8") as f:
            P.gh("secret", "set", SECRET_GOOGLE, "--repo", depot, entree=f.read())
    else:
        P.gh("secret", "delete", SECRET_GOOGLE, "--repo", depot, verifier=False)
    with tempfile.TemporaryDirectory() as tmp:
        P.gh("release", "create", brouillon, P.archiver_gros(tmp, gros), "--repo", depot, "--draft",
             "--title", f"Fabrication de HAPPY {v} (brouillon, effacé tout seul)", "--notes", "Brouillon de publier_windows.py.")
    fin = time.time() + DEPART_S
    while True:                                      # GitHub met quelques secondes à découvrir un workflow qui vient d'arriver
        r = P.gh("workflow", "run", FABRICATION, "--repo", depot, "-f", f"version=v{v}", "-f", f"commit={commit}",
                 "-f", f"brouillon={brouillon}", verifier=False)
        if r.returncode == 0:
            break
        if time.time() > fin:
            raise Echec(f"GitHub refuse de lancer la fabrication ({(r.stderr or r.stdout).strip()[-200:]})")
        time.sleep(PAUSE_S / 2)
    while time.time() < fin + DEPART_S:
        r = P.api(f"repos/{depot}/actions/workflows/{FABRICATION}/runs?event=workflow_dispatch&per_page=30", verifier=False) or {}
        for x in r.get("workflow_runs", []):
            if brouillon in str(x.get("display_title", "")):
                return int(x["id"])
        time.sleep(PAUSE_S / 2)
    raise Echec("la fabrication demandée n'apparaît pas sur GitHub")


def attendre(depot: str, numero: int) -> bool:
    """True si la fabrication a réussi, False si elle a échoué."""
    debut, muet, dit = time.time(), None, -1
    while True:
        r = P.api(f"repos/{depot}/actions/runs/{numero}", verifier=False)
        if r is None:
            muet = muet or time.time()
            if time.time() - muet > PANNE_S:
                raise Echec("GitHub ne répond plus")
        else:
            muet = None
            if r.get("status") == "completed":
                return r.get("conclusion") == "success"
        if time.time() - debut > ATTENTE_S:
            P.gh("run", "cancel", str(numero), "--repo", depot, verifier=False)
            raise Echec("GitHub met trop de temps")
        minutes = int(time.time() - debut) // 60
        if minutes // 5 != dit:
            dit = minutes // 5
            print(f"     GitHub fabrique l'installeur… ({minutes} min)", flush=True)
        time.sleep(PAUSE_S)


def recevoir(depot: str, brouillon: str):
    """Télécharge l'installeur et ne le met à sa place que si son empreinte est la bonne."""
    dossier = os.path.dirname(P.INSTALLEUR)
    os.makedirs(dossier, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dossier) as tmp:
        P.gh("release", "download", brouillon, "--repo", depot, "--pattern", NOM, "--pattern", NOM + ".sha256", "--dir", tmp)
        exe = os.path.join(tmp, NOM)
        try:
            with open(exe + ".sha256", encoding="ascii") as f:
                annoncee = f.read().split()[0]
            with open(exe, "rb") as f:
                programme = f.read(2) == b"MZ"
        except (OSError, ValueError, IndexError):
            raise Echec("l'installeur de GitHub n'est pas arrivé entier") from None
        if not programme or P.sha256(exe) != annoncee:
            raise Echec("l'installeur de GitHub est arrivé abîmé")
        os.utime(exe)
        os.replace(exe, P.INSTALLEUR)
        os.replace(exe + ".sha256", P.INSTALLEUR + ".sha256")


def par_github(e: dict, sources: str, noter):
    """Met dans installateur\\ l'installeur de la version e["version"] fabriqué par GitHub. Lève Echec (ou SystemExit) sinon.
    Fenêtre fermée en route : la fabrication déjà lancée est reprise. Fabrication ratée : pas retentée tant que rien n'a changé."""
    v = e["version"]
    depot, code, commit, gros = P.pret(v)
    suivi = e.get("windows") or {}
    if (suivi.get("commit"), suivi.get("sources")) != (commit, sources):
        effacer(depot, suivi.get("brouillon", ""))
        suivi = {}
    if suivi.get("rate"):
        raise Echec(f"GitHub n'a pas réussi à fabriquer ce même code la dernière fois : {suivi['rate']}")
    reprise = bool(suivi.get("numero"))
    if not reprise:
        verifier_annexes(code, commit)
        effacer(depot, suivi.get("brouillon", ""))
        suivi = {"commit": commit, "sources": sources, "brouillon": f"{MARQUE}{v}-{secrets.token_hex(4)}"}
        noter(windows=suivi)
    try:
        if not reprise:
            suivi["numero"] = lancer(depot, v, commit, gros, suivi["brouillon"])
            noter(windows=suivi)
        page = f"https://github.com/{depot}/actions/runs/{suivi['numero']}"
        print(f"     HAPPY reste ouvert. Pour suivre : {page}")
        if not attendre(depot, suivi["numero"]):
            suivi["rate"] = page
            raise Echec(f"la fabrication a échoué, le détail est ici : {page}")
        recevoir(depot, suivi["brouillon"])
    except (Exception, SystemExit):
        noter(windows={**suivi, "numero": 0})
        effacer(depot, suivi["brouillon"])
        raise
    noter(windows={})
    effacer(depot, suivi["brouillon"])


# ------------------------------------------------------------ sur la machine de GitHub
def attendus(texte: str) -> tuple:
    """(modules de HAPPY, modules Python) que build_web.bat met dans l'appli. Sans CUDA : GitHub n'a pas de carte NVIDIA."""
    happy = sorted(set(re.findall(r"--hidden-import (happy_\w+)", texte)))
    python = [m.strip() for ligne in re.findall(r'python -c "import ([^"]+)" >nul 2>&1 && set EXTRA', texte) for m in ligne.split(",")]
    for liste in re.findall(r"for %%m in \(([^)]+)\)", texte):
        python += liste.split()
    return happy, sorted({m for m in python if not m.startswith("nvidia")})


def construire() -> int:
    google = os.environ.pop(SECRET_GOOGLE, "")
    if google:
        with open(os.path.join(P.ICI, "google_acces.json"), "w", encoding="utf-8") as f:
            f.write(google)
    lignes = []
    with subprocess.Popen(["cmd", "/c", "build_exe.bat"], cwd=P.ICI, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                          text=True, encoding="utf-8", errors="replace") as p:
        for ligne in p.stdout:
            print(ligne, end="", flush=True)
            lignes.append(ligne)
    # Sur le PC, un module manquant n'est qu'une info. Ici personne ne regarde : mieux vaut rien qu'un installeur incomplet.
    refus = [x.strip() for x in lignes if x.startswith(("[ERREUR]", "[Info] Non installes"))]
    if refus or not os.path.isfile(P.INSTALLEUR):
        raise SystemExit("[ERREUR] Installeur absent ou incomplet : " + (" | ".join(refus) or "aucun fichier fabriqué"))
    with open(os.path.join(P.ICI, "build_web.bat"), encoding="utf-8", errors="replace") as f:
        happy, python = attendus(f.read())
    py = os.path.join(P.ICI, ".venv", "Scripts", "python.exe")
    absents = [m for m in python if subprocess.run([py, "-c", f"import {m}"], stdout=subprocess.DEVNULL, timeout=300).returncode]
    if absents:
        raise SystemExit("[ERREUR] Modules illisibles ici, donc absents de l'installeur : " + ", ".join(absents))
    essayer(os.path.join(P.ICI, "dist", "HappyWeb", "HappyWeb.exe"), happy)
    with open(P.INSTALLEUR + ".sha256", "w", encoding="ascii", newline="\n") as f:
        f.write(f"{P.sha256(P.INSTALLEUR)}  {NOM}\n")
    return 0


def essayer(exe: str, modules: list):
    """L'appli fabriquée démarre-t-elle, dans un dossier personnel vide ? (happy_web.verifier_appli)"""
    with tempfile.TemporaryDirectory(prefix="happy_verif_", ignore_cleanup_errors=True) as maison:
        rapport = os.path.join(maison, "rapport.txt")
        env = {c: x for c, x in os.environ.items() if not c.upper().startswith(("PYTHON", "VIRTUAL_ENV"))}
        env.update(HOME=maison, USERPROFILE=maison, JARVIS_SANS_RESEAU="1", HAPPY_MODULES_ATTENDUS=",".join(modules), HAPPY_VERIFIER_RAPPORT=rapport)
        try:
            code = subprocess.run([exe, "--verifier-appli"], env=env, timeout=300).returncode
        except subprocess.TimeoutExpired:
            code = "aucune réponse en 5 minutes"
        try:
            with open(rapport, encoding="utf-8") as f:
                print("  ", f.read().strip())
        except OSError:
            print("   (aucun rapport)")
    if code != 0:
        raise SystemExit(f"[ERREUR] L'appli fabriquée ne démarre pas correctement ({code}) : elle n'est pas livrée.")


if __name__ == "__main__":
    if sys.argv[1:] != ["construire"]:
        print(__doc__)
        sys.exit(1)
    sys.exit(construire())
