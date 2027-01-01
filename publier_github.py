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

Mac et Linux : GitHub fabrique leurs applis juste après, et les ajoute à la même Release (.github/happy_release/workflows/).
Pour que les deux dépôts disent toujours la même chose, ce script :
    * refuse de publier si le code en ligne (Happy_framework) n'est pas celui de l'installeur ;
    * pose l'étiquette vX.Y.Z sur ce code : c'est lui, et pas un autre, qui sert à fabriquer Mac et Linux ;
    * recopie dans happy_release les consignes, la page et le numéro de version rangés dans .github/happy_release/ ;
    * range les modules privés dans les secrets de happy_release (chiffrés, illisibles, jamais dans un fichier du dépôt).
HAPPY (les installations déjà faites) trouve alors la mise à jour tout seul : il lit la dernière Release du dépôt.
"""
import argparse
import base64
import hashlib
import io
import json
import lzma
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import zipfile

ICI = os.path.dirname(os.path.abspath(__file__))
INSTALLEUR = os.path.join(ICI, "installateur", "Happy-Setup.exe")
MODULES_PRIVES = ("happy_mobile.py", "happy_cerveau_agent.py", "happy_missions.py")
NOM_SECRET = "MODULES_PRIVES_"          # MODULES_PRIVES_1, 2… : GitHub limite chaque secret à 48 Ko
SECRET_TAILLE, SECRETS_MAX = 32_000, 4      # Windows (windows.yml) coupe une variable d'environnement à 32 767 caractères
GROS = "fichiers-pour-la-fabrication.zip"      # fichiers de web/ trop lourds pour Happy_framework
FABRICATION = "mac-linux.yml"
# Hors de web/ et des happy*.py, ce qui sert aussi à fabriquer l'appli.
FABRIQUE = {"construire_app.py", "publier_github.py", "modele_entrainement.py", "installer.sh", "requirements.txt", "requirements-options.txt"}
# Ce que ce dépôt garde pour happy_release -> où ça va là-bas.
VITRINE = {"README.md": "README.md", "README.fr.md": "README.fr.md", "index.html": "index.html",
           "workflows/" + FABRICATION: ".github/workflows/" + FABRICATION,
           "workflows/windows.yml": ".github/workflows/windows.yml"}         # l'installeur Windows (publier_windows.py)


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


INSTALLATION = """

## Installer

- **Windows 10 ou 11 :** télécharge **Happy-Setup.exe** ci-dessous et lance-le.
- **Mac (bêta) :** **HAPPY-Mac-Apple-Silicon.dmg** (puce M1 ou plus récente) ou **HAPPY-Mac-Intel.dmg**.
- **Linux (bêta) :** **HAPPY-Linux-x86_64.AppImage**.

Les fichiers Mac et Linux sont fabriqués par GitHub et arrivent un peu après celui de Windows. La première ouverture demande \
une autorisation : les étapes sont dans le [mode d'emploi](https://github.com/flomuet2006/happy_release/blob/main/README.fr.md#installer)."""


def notes(v: str) -> str:
    """La section « ## X.Y » du journal (version affichée)."""
    v = affichee(v)
    try:
        with open(os.path.join(ICI, "CHANGELOG.md"), encoding="utf-8") as f:
            texte = f.read()
    except OSError:
        return f"HAPPY {v}"
    m = re.search(rf"^## {re.escape(v)}\b.*?(?=^## |\Z)", texte, re.M | re.S)
    return (m.group(0).strip() if m else f"HAPPY {v}") + INSTALLATION


def gh(*args, verifier=True, entree=None) -> subprocess.CompletedProcess:
    r = subprocess.run(["gh", *args], capture_output=True, text=True, encoding="utf-8", errors="replace", input=entree)
    if verifier and r.returncode != 0:
        raise SystemExit(f"[ERREUR] gh {' '.join(args[:2])} : {(r.stderr or r.stdout).strip()[-400:]}")
    return r


def sha256(chemin: str) -> str:
    h = hashlib.sha256()
    with open(chemin, "rb") as f:
        for bloc in iter(lambda: f.read(1 << 20), b""):
            h.update(bloc)
    return h.hexdigest()


def api(chemin: str, methode: str = "GET", corps=None, verifier=True):
    """Un appel à l'API GitHub par « gh ». Renvoie le JSON, ou None si ça échoue et que verifier=False."""
    args = ["api", chemin, "--method", methode] + (["--input", "-"] if corps is not None else [])
    r = gh(*args, verifier=verifier, entree=None if corps is None else json.dumps(corps))
    return json.loads(r.stdout or "{}") if r.returncode == 0 else None


# ------------------------------------------------------------ les deux dépôts disent-ils la même chose ?
def _blob(contenu: bytes) -> str:
    """L'empreinte que git donne à un fichier."""
    return hashlib.sha1(b"blob %d\0" % len(contenu) + contenu).hexdigest()


def _dans_appli(chemin: str) -> bool:
    return chemin.startswith("web/") or chemin in FABRIQUE or bool(re.fullmatch(r"happy\w*\.py", chemin))


TROP_GROS = 2_000_000          # au-delà, HAPPY n'envoie pas un fichier dans Happy_framework (happy_github.PROJET_FICHIER_MAX)


def _retires() -> set:
    """Les fichiers de .happyretires : HAPPY ne les envoie plus, même s'ils sont encore sur ce PC."""
    try:
        with open(os.path.join(ICI, ".happyretires"), encoding="utf-8") as f:
            return {x.strip() for x in f if x.strip() and not x.startswith("#")}
    except OSError:
        return set()


def fichiers_appli() -> list:
    """Les fichiers de ce dossier qui entrent dans l'appli, modules privés compris."""
    locaux = [f for f in os.listdir(ICI) if _dans_appli(f)]
    for dossier, sous, fichiers in os.walk(os.path.join(ICI, "web")):
        sous[:] = [d for d in sous if not d.startswith((".", "__pycache__"))]
        locaux += [os.path.relpath(os.path.join(dossier, f), ICI).replace(os.sep, "/") for f in fichiers if not f.startswith(".") and f.lower() not in ("thumbs.db", "desktop.ini")]
    return locaux


def comparer(en_ligne: dict) -> dict:
    """Le code en ligne ({chemin: empreinte git}) face à celui de l'installeur, pour ce qui entre dans l'appli.
    {"differents", "absents" (à envoyer), "en_trop", "gros" (fichiers de web/ jamais publiés dans le code, ou trop lourds pour y être mis à jour)}"""
    locaux, retires = fichiers_appli(), _retires()
    r = {"differents": [], "absents": [], "en_trop": [], "gros": []}
    for chemin in sorted(c for c in locaux if c not in MODULES_PRIVES and not c.endswith((".bak", ".pyc"))):
        local = os.path.join(ICI, *chemin.split("/"))
        lourd = chemin.startswith("web/") and os.path.getsize(local) > TROP_GROS
        if chemin not in en_ligne:
            if chemin not in retires:
                r["gros" if lourd or chemin.startswith(("web/modeles/", "web/vendor/")) else "absents"].append(chemin)
            continue
        with open(local, "rb") as f:
            contenu = f.read()
        if en_ligne[chemin] not in (_blob(contenu), _blob(contenu.replace(b"\r\n", b"\n"))):
            r["gros" if lourd else "differents"].append(chemin)
    r["en_trop"] = sorted(c for c in en_ligne if _dans_appli(c) and c not in locaux)
    return r


def verifier_code(code: str, v: str) -> tuple:
    """(commit, gros fichiers) du code en ligne, après avoir vérifié que c'est bien celui de l'installeur."""
    aide = ("Dis d'abord à HAPPY « mets à jour le dépôt Happy_framework », fusionne la demande sur GitHub, puis relance publier_github.bat.\n"
            "         Rien n'a été publié.")
    commit = api(f"repos/{code}/commits/HEAD")["sha"]
    r = gh("api", f"repos/{code}/contents/happy.py?ref={commit}", "-H", "Accept: application/vnd.github.raw")
    m = re.search(r'^VERSION_JARVIS\s*=\s*"([^"]+)"', r.stdout or "", re.M)
    la_bas = m.group(1) if m else "inconnue"
    if la_bas != v:
        raise SystemExit(f"[ERREUR] Les deux dépôts ne coïncident pas : l'installeur est en {v}, le code en ligne en {la_bas}.\n         {aide}")
    arbre = api(f"repos/{code}/git/trees/{commit}?recursive=1")
    c = comparer({e["path"]: e["sha"] for e in arbre.get("tree", []) if e.get("type") == "blob"})
    ecarts = [(f, "différent") for f in c["differents"]] + [(f, "pas en ligne") for f in c["absents"]] + [(f, "seulement en ligne") for f in c["en_trop"]]
    if ecarts:
        liste = "\n".join(f"           {f} ({quoi})" for f, quoi in ecarts[:10]) + (f"\n           … et {len(ecarts) - 10} autres" if len(ecarts) > 10 else "")
        raise SystemExit(f"[ERREUR] Les deux dépôts ne coïncident pas : le code en ligne n'est pas celui de ce dossier.\n{liste}\n         {aide}")
    return commit, c["gros"]


def pret(v: str, depot: str = "") -> tuple:
    """(dépôt, dépôt du code, commit, gros fichiers) si tout est prêt pour publier la version v ; sinon arrête en disant pourquoi."""
    if not shutil.which("gh"):
        raise SystemExit("[ERREUR] GitHub CLI absent : installe-le (cli.github.com, ou « winget install GitHub.cli »), "
                         "puis lance une fois « gh auth login ».")
    if gh("auth", "status", verifier=False).returncode != 0:
        raise SystemExit("[ERREUR] Tu n'es pas connecté à GitHub : lance une fois « gh auth login » (connexion dans le navigateur).")
    depot = depot or depot_par_defaut()
    if not re.fullmatch(r"[\w.-]+/[\w.-]+", depot or ""):
        raise SystemExit("[ERREUR] Dépôt inconnu : précise-le avec --depot propriétaire/nom.")
    manquants = [m for m in MODULES_PRIVES if not os.path.isfile(os.path.join(ICI, m))]
    if manquants:
        raise SystemExit(f"[ERREUR] Modules privés absents de ce dossier : {', '.join(manquants)}. Publie depuis ton dossier HAPPY complet.")
    droit_workflow()
    code = depot.split("/")[0] + "/Happy_framework"
    return depot, code, *verifier_code(code, v)


def droit_workflow():
    """Déposer la fabrication dans happy_release demande le droit « workflow » : on le demande une fois, dans le navigateur."""
    def manque():
        r = gh("auth", "status", verifier=False)
        portees = re.search(r"Token scopes:(.*)", (r.stdout or "") + (r.stderr or ""))
        return bool(portees) and "workflow" not in portees.group(1)
    if manque():
        print("\n  GitHub demande ton accord, une seule fois, pour la fabrication des versions Mac et Linux (droit « workflow »).")
        subprocess.run(["gh", "auth", "refresh", "-h", "github.com", "-s", "workflow"])
        if manque():
            raise SystemExit("[ERREUR] Droit « workflow » refusé. Lance « gh auth refresh -s workflow », puis recommence. Rien n'a été publié.")


def etiqueter(code: str, tag: str, commit: str, publiee: bool):
    """L'étiquette de la version, sur le code exact de l'installeur."""
    ref = api(f"repos/{code}/git/ref/tags/{tag}", verifier=False)
    actuel = ((ref or {}).get("object") or {}).get("sha")
    if actuel == commit:
        return
    if actuel and publiee:
        raise SystemExit(f"[ERREUR] Le code a changé depuis la publication de {tag} : passe au numéro suivant avec changer_version.py. "
                         "Rien n'a été publié.")
    if actuel:
        api(f"repos/{code}/git/refs/tags/{tag}", "PATCH", {"sha": commit, "force": True})
    else:
        api(f"repos/{code}/git/refs", "POST", {"ref": f"refs/tags/{tag}", "sha": commit})


def accorder_vitrine(depot: str, v: str, seulement: tuple = ()) -> bool:
    """Recopie .github/happy_release/ dans happy_release, en un seul commit. False si tout y était déjà.
    « seulement » : ces fichiers-là et pas les autres (avant la publication, version.json ne doit pas encore annoncer la version)."""
    fichiers = {"version.json": json.dumps({"version": v, "url": f"https://github.com/{depot}/releases/latest", "notes": f"HAPPY {affichee(v)}"},
                                           ensure_ascii=False, indent=2) + "\n"}
    for ici, la_bas in VITRINE.items():
        with open(os.path.join(ICI, ".github", "happy_release", *ici.split("/")), encoding="utf-8") as f:
            fichiers[la_bas] = f.read()
    if seulement:
        fichiers = {c: t for c, t in fichiers.items() if c in seulement}
    branche = api(f"repos/{depot}")["default_branch"]
    commit = api(f"repos/{depot}/git/ref/heads/{branche}")["object"]["sha"]
    arbre = api(f"repos/{depot}/git/trees/{commit}?recursive=1")
    deja = {e["path"]: e["sha"] for e in arbre.get("tree", [])}
    change = {c: t for c, t in fichiers.items() if deja.get(c) != _blob(t.encode("utf-8"))}
    if not change:
        return False
    nouveau = api(f"repos/{depot}/git/trees", "POST", {"base_tree": arbre["sha"], "tree": [
        {"path": c, "mode": "100644", "type": "blob", "content": t} for c, t in sorted(change.items())]})
    fait = api(f"repos/{depot}/git/commits", "POST", {"message": f"HAPPY {v} : consignes et fabrication accordées à Happy_framework",
                                                      "tree": nouveau["sha"], "parents": [commit]})
    api(f"repos/{depot}/git/refs/heads/{branche}", "PATCH", {"sha": fait["sha"]})
    return True


# ------------------------------------------------------------ ce qui manque au code public pour fabriquer l'appli complète
def emballer_prives(v: str) -> list:
    """Les modules privés, compressés et découpés en morceaux assez petits pour des secrets GitHub."""
    tampon = io.BytesIO()
    with tarfile.open(fileobj=tampon, mode="w") as t:
        for nom in MODULES_PRIVES:
            t.add(os.path.join(ICI, nom), arcname=nom, filter=lambda i: i.replace(uname="", gname="", uid=0, gid=0))
        i = tarfile.TarInfo("VERSION")
        i.size = len(v)
        t.addfile(i, io.BytesIO(v.encode("ascii")))
    texte = base64.b64encode(lzma.compress(tampon.getvalue(), preset=9 | lzma.PRESET_EXTREME)).decode("ascii")
    morceaux = [texte[i:i + SECRET_TAILLE] for i in range(0, len(texte), SECRET_TAILLE)]
    if len(morceaux) > SECRETS_MAX:
        raise SystemExit(f"[ERREUR] Les modules privés sont devenus trop gros pour {SECRETS_MAX} secrets GitHub : préviens Claude.")
    return morceaux


def envoyer_prives(depot: str, v: str):
    """Range les modules privés dans les secrets du dépôt."""
    morceaux = emballer_prives(v)
    for i in range(1, SECRETS_MAX + 1):
        if i <= len(morceaux):
            gh("secret", "set", f"{NOM_SECRET}{i}", "--repo", depot, entree=morceaux[i - 1])
        else:
            gh("secret", "delete", f"{NOM_SECRET}{i}", "--repo", depot, verifier=False)      # reste d'une version plus grosse


def archiver_gros(dossier: str, gros: list) -> str:
    """Les gros fichiers de web/ dans une archive. Renvoie son chemin."""
    archive = os.path.join(dossier, GROS)
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as z:
        for f in gros:
            z.write(os.path.join(ICI, *f.split("/")), f)
    return archive


def deballer_prives() -> int:
    """Sur la machine de GitHub : écrit les modules privés à partir des secrets. N'affiche jamais leur contenu."""
    texte = "".join(os.environ.get(f"{NOM_SECRET}{i}", "") for i in range(1, SECRETS_MAX + 1))
    if not texte:
        raise SystemExit("[ERREUR] Les secrets MODULES_PRIVES_1, 2… sont absents de ce dépôt : relance publier_github.bat sur le PC.")
    try:
        with tarfile.open(fileobj=io.BytesIO(lzma.decompress(base64.b64decode(texte)))) as t:
            contenu = {n: t.extractfile(n).read() for n in (*MODULES_PRIVES, "VERSION")}
    except Exception as e:
        raise SystemExit(f"[ERREUR] Secrets illisibles ({type(e).__name__}) : relance publier_github.bat sur le PC.") from None
    la_leur = contenu.pop("VERSION").decode("ascii")
    if la_leur != version():
        raise SystemExit(f"[ERREUR] Les modules privés sont ceux de la version {la_leur}, pas de la {version()}.")
    for nom, octets in contenu.items():
        with open(os.path.join(ICI, nom), "wb") as f:
            f.write(octets)
    print(f"{len(contenu)} modules privés en place.")
    return 0


def deballer_gros(archive: str) -> int:
    with zipfile.ZipFile(archive) as z:
        for nom in z.namelist():
            if not nom.startswith("web/") or ".." in nom.split("/") or "\\" in nom:
                raise SystemExit(f"[ERREUR] Fichier inattendu dans l'archive : {nom}")
        z.extractall(ICI)
        print(f"{len(z.namelist())} gros fichiers en place.")
    return 0


def a_signer() -> bool:
    """Ce HAPPY contient-il une clé publique de créateur, ou la clé privée est-elle sur ce PC ? Alors chaque publication est signée."""
    import cle_createur
    import happy_createur
    return bool(happy_createur.cle_programme(ICI)) or os.path.exists(cle_createur.PRIVEE)


def main(argv=None, signature=None) -> int:
    """`signature` : celle de ton téléphone (happy_signature), revérifiée ici. Sans elle, ta phrase de passe est demandée."""
    a = argparse.ArgumentParser(description="Publie installateur\\Happy-Setup.exe dans une Release GitHub.")
    a.add_argument("--depot", default="", help="propriétaire/dépôt (par défaut : celui des mises à jour de HAPPY)")
    a.add_argument("--oui", action="store_true", help="ne pas demander de confirmation")
    a.add_argument("--sans-signature", action="store_true", help="publier sans signer (les HAPPY installés n'installeront pas tout seuls)")
    a.add_argument("--version", action="store_true", help="afficher le numéro complet, puis quitter")
    a.add_argument("--deballer", metavar="ZIP", help="(GitHub) mettre les gros fichiers en place")
    a.add_argument("--deballer-prives", action="store_true", help="(GitHub) mettre les modules privés en place")
    o = a.parse_args(argv)
    if o.version:
        print(version())
        return 0
    if o.deballer:
        return deballer_gros(o.deballer)
    if o.deballer_prives:
        return deballer_prives()

    v = version()
    tag = f"v{v}"
    if not os.path.isfile(INSTALLEUR):
        raise SystemExit("[ERREUR] installateur\\Happy-Setup.exe introuvable : lance d'abord build_web.bat.")
    if os.path.getmtime(INSTALLEUR) < os.path.getmtime(os.path.join(ICI, "happy.py")):
        raise SystemExit("[ERREUR] L'installeur est plus vieux que happy.py : relance build_web.bat pour qu'il contienne la version "
                         f"{v}.")
    depot, code, commit, gros = pret(v, o.depot)
    info = json.loads(gh("repo", "view", depot, "--json", "visibility,url").stdout or "{}")
    public = str(info.get("visibility", "")).upper() == "PUBLIC"
    empreinte = sha256(INSTALLEUR)
    existe = gh("release", "view", tag, "--repo", depot, verifier=False).returncode == 0
    taille = os.path.getsize(INSTALLEUR) / 1e6
    print(f"\n  Dépôt      : {depot} ({'public' if public else 'privé'})")
    print(f"  Release    : {tag} {'(existe déjà : le fichier sera REMPLACÉ)' if existe else '(nouvelle)'}")
    print(f"  Fichier    : installateur\\Happy-Setup.exe ({taille:.1f} Mo)")
    print(f"  SHA-256    : {empreinte}")
    signer = a_signer() and not o.sans_signature
    print("  Signature  :", "avec ta clé créateur" if signer else "AUCUNE" if a_signer() else "aucune (pas de clé créateur dans ce HAPPY)")
    print("  Notes      :", notes(v).splitlines()[0][:90])
    print(f"  Code       : {code}, même version, mêmes fichiers")
    print("  Mac, Linux : fabriqués par GitHub juste après, avec les modules privés rangés dans les secrets du dépôt")
    if not o.oui:
        if input("\n  Publier sur GitHub ? (o/N) ").strip().lower() not in ("o", "oui", "y", "yes"):
            print("  Rien n'a été publié.")
            return 1
    if signature:
        import happy_createur
        if happy_createur.verifier_maj(signature, v, os.path.basename(INSTALLEUR), happy_createur.cle_programme(ICI)) != empreinte:
            raise SystemExit("[ERREUR] La signature du téléphone ne se vérifie pas : rien n'a été publié.")
    elif signer:                                     # avant tout envoi : une phrase fausse ne laisse rien à moitié publié
        import cle_createur
        cle_createur.ICI = ICI
        signature = cle_createur.signer_maj(v, os.path.basename(INSTALLEUR), empreinte)
    etiqueter(code, tag, commit, existe)
    print("  Consignes  :", "mises à jour dans " + depot if accorder_vitrine(depot, v) else "déjà à jour")
    envoyer_prives(depot, v)
    with tempfile.TemporaryDirectory() as tmp:
        archive = archiver_gros(tmp, gros)
        fichier_sha = os.path.join(tmp, "Happy-Setup.exe.sha256")
        with open(fichier_sha, "w", encoding="ascii") as f:
            f.write(f"{empreinte}  Happy-Setup.exe\n")
        fichiers = [INSTALLEUR, fichier_sha, archive]
        if signature:
            fichiers.append(os.path.join(tmp, "Happy-Setup.exe.sig"))
            with open(fichiers[-1], "w", encoding="utf-8") as f:
                json.dump(signature, f, indent=1)
        fichier_notes = os.path.join(tmp, "notes.md")
        with open(fichier_notes, "w", encoding="utf-8") as f:
            f.write(notes(v))
        if existe:
            gh("release", "upload", tag, *fichiers, "--repo", depot, "--clobber")
            gh("workflow", "run", FABRICATION, "--repo", depot, "-f", f"version={tag}")      # une Release remplacée ne la lance pas seule
        else:
            gh("release", "create", tag, *fichiers, "--repo", depot, "--title",
               f"HAPPY {affichee(v)}" + (f" (correctif {v.split('.')[2]})" if v.split(".")[2:] not in ([], ["0"]) else ""),
               "--notes-file", fichier_notes, "--latest")
    url = (gh("release", "view", tag, "--repo", depot, "--json", "url", verifier=False).stdout or "")
    try:
        url = json.loads(url).get("url", "")
    except ValueError:
        url = ""
    print(f"\n  [OK] HAPPY {v} est en ligne : {url or depot}")
    print("  Les HAPPY déjà installés la proposeront d'eux-mêmes (Réglages › Système › Mises à jour).")
    print(f"  Mac et Linux : GitHub les fabrique, suis-le sur https://github.com/{depot}/actions")
    return 0


if __name__ == "__main__":
    sys.exit(main())
