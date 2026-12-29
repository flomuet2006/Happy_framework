import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# L'installeur Windows fabriqué par GitHub : faux « gh » en mémoire, faux projet dans un dossier temporaire. Rien ne part, rien ne se fabrique.
import sys, os, re, json, hashlib, time
from types import SimpleNamespace as NS
sys.path.insert(0, RACINE)
import publier_github as P, publier_windows as W

PROJ = os.path.abspath("projet_%d" % int(time.time()))
FICHIERS = {"build_web.bat": "a\r\n", "happy_web.iss": "b\n", "voix/tom.json": "{}", "web/modeles/gros.glb": "x" * 50,
            ".github/happy_release/workflows/windows.yml": "name: w", ".github/happy_release/workflows/mac-linux.yml": "name: x",
            ".github/happy_release/README.md": "en", ".github/happy_release/README.fr.md": "fr", ".github/happy_release/index.html": "page",
            **{n: "SECRET = 'code privé'\n" for n in P.MODULES_PRIVES}}
for nom, texte in FICHIERS.items():
    os.makedirs(os.path.dirname(os.path.join(PROJ, nom)), exist_ok=True)
    open(os.path.join(PROJ, nom), "w", encoding="utf-8", newline="").write(texte)
P.ICI, P.INSTALLEUR = PROJ, os.path.join(PROJ, "installateur", "Happy-Setup.exe")
EN_LIGNE = {n: FICHIERS[n].replace("\r\n", "\n") for n in ("build_web.bat", "happy_web.iss", "voix/tom.json")}
P.pret = lambda v, depot="": ("moi/happy_maj", "moi/Happy_framework", "c1", ["web/modeles/gros.glb"])
W.time = NS(time=time.time, sleep=lambda s: None)
W.secrets = NS(token_hex=lambda n: f"n{len(BROUILLONS_VUS)}")
EXE = b"MZ" + b"y" * 100
APPELS, BROUILLONS, BROUILLONS_VUS, ENVOIS, SUIVI = [], {}, [], [], {}
G = {"conclusion": "success", "exe": EXE, "muet": 0, "refus": 0}


def faux_api(chemin, methode="GET", corps=None, verifier=True):
    if "git/trees/c1" in chemin:
        return {"tree": [{"path": n, "sha": P._blob(t.encode())} for n, t in EN_LIGNE.items()]}
    if "/workflows/windows.yml/runs" in chemin:
        return {"workflow_runs": [{"id": 7, "display_title": f"Installeur Windows ({b})"} for b in BROUILLONS]}
    if "/actions/runs/7" in chemin:
        if G["muet"]:
            G["muet"] -= 1
            return None
        G["tours"] = G.get("tours", 0) + 1
        return {"status": "completed", "conclusion": G["conclusion"]} if G["tours"] % 2 == 0 else {"status": "in_progress"}
    if methode == "POST" and chemin.endswith("git/trees"):
        ENVOIS.extend(e["path"] for e in corps["tree"])
    return {"default_branch": "main", "object": {"sha": "v1"}, "sha": "a1", "tree": []}


def faux_gh(*a, verifier=True, entree=None):
    APPELS.append(" ".join(a[:2]))
    if a[:2] == ("release", "create"):
        assert "--draft" in a, "le brouillon serait public"
        BROUILLONS[a[2]] = True; BROUILLONS_VUS.append(a[2])
    if a[:2] == ("release", "delete"):
        BROUILLONS.pop(a[2], None)
    if a[:2] == ("workflow", "run") and G["refus"]:
        G["refus"] -= 1
        return NS(returncode=1, stdout="", stderr="pas encore là")
    if a[:2] == ("release", "download"):
        d = a[a.index("--dir") + 1]
        open(os.path.join(d, W.NOM), "wb").write(G["exe"])
        open(os.path.join(d, W.NOM + ".sha256"), "w").write(hashlib.sha256(EXE).hexdigest() + "  Happy-Setup.exe\n")
    return NS(returncode=0, stdout="", stderr="")


P.api, P.gh = faux_api, faux_gh


def essai(nom, sources="s1", **reglages):
    G.update(conclusion="success", exe=EXE, muet=0, refus=0, tours=0); G.update(reglages); APPELS.clear()
    if os.path.exists(P.INSTALLEUR):
        os.remove(P.INSTALLEUR)
    try:
        W.par_github({"version": "9.1.0", **SUIVI}, sources, lambda **k: SUIVI.update(json.loads(json.dumps(k))))
        r = "installeur reçu"
    except (W.Echec, SystemExit) as ex:
        r = f"le PC prend le relais ({ex})"
    print(f"   {nom} : {r}\n      à sa place : {os.path.exists(P.INSTALLEUR)} | lancée : {APPELS.count('workflow run')} fois | brouillons restants : {len(BROUILLONS)}")


print("=== 1) GitHub fabrique, le PC reçoit")
essai("tout va bien")
print("   envoyé avant ton accord :", ENVOIS, "| version.json annoncé trop tôt :", "version.json" in ENVOIS)
print("   déposé ailleurs que sur un brouillon :", any(x in APPELS for x in ("release upload", "release edit")))
essai("workflow tout juste arrivé, connexion qui saute", refus=2, muet=3)

print("\n=== 2) au moindre souci, rien n'est gardé et le PC prend le relais")
essai("fichier abîmé", exe=EXE + b"!")
essai("fabrication ratée", conclusion="failure")
essai("même code : pas retenté pour rien", conclusion="failure")
essai("code corrigé : retenté", sources="s2")
EN_LIGNE["happy_web.iss"] = "autre"
essai("happy_web.iss différent en ligne", sources="s3")
EN_LIGNE["happy_web.iss"] = FICHIERS["happy_web.iss"]

print("\n=== 3) fenêtre fermée pendant l'attente : la même fabrication est reprise")
BROUILLONS["fabrication-9.1.0-la"] = True
SUIVI["windows"] = {"commit": "c1", "sources": "s4", "brouillon": "fabrication-9.1.0-la", "numero": 7}
essai("reprise", sources="s4")
APPELS.clear(); W.effacer("moi/happy_maj", "v9.1.0")
print("   une vraie version peut être effacée :", bool(APPELS))

print("\n=== 4) les vrais fichiers du projet")
lire = lambda n: open(os.path.join(RACINE, *n.split("/")), encoding="utf-8").read()
usine = lire(".github/happy_release/workflows/windows.yml")
print("   lancé seulement à la demande :", not re.search(r"^  (push|pull_request|release|schedule)", usine, re.M), "| archive", P.GROS in usine,
      "| secrets", all(f"secrets.{P.NOM_SECRET}{i} " in usine for i in range(1, P.SECRETS_MAX + 1)))
print("   entrée recopiée dans une commande :", bool(re.search(r"run:[^\n]*\$\{\{|^ {10}[^\n:]*\$\{\{", usine, re.M)), "| artefact public :", "upload-artifact" in usine)
happy, python = W.attendus(lire("build_web.bat"))
print("   modules contrôlés dans l'installeur :", len(happy) > 90, all(m in happy for m in ("happy_mobile", "happy_missions", "happy_point")),
      all(m in python for m in ("dxcam", "cv2", "faster_whisper", "pyaudio")), "| CUDA exigé :", any("nvidia" in m for m in python))
print("   outils et voix comparés, tous présents :", [n for n in W.ANNEXES if not os.path.isfile(os.path.join(RACINE, n))])
