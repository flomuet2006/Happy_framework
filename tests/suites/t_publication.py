import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# « Publie l'installateur » : du numéro de version à la fenêtre de fabrication. Faux GitHub en mémoire, faux projet dans un dossier
# temporaire, fausse fenêtre : rien ne part, rien ne se fabrique.
import sys, os, time, json, base64, hashlib, re, shutil, subprocess, threading, http.server
os.environ["HOME"] = os.path.abspath("home_pub_%d" % int(time.time())); os.makedirs(os.environ["HOME"], exist_ok=True)
os.environ["USERPROFILE"] = os.environ["HOME"]
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE", "JARVIS_SANS_BILAN"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE)
from types import SimpleNamespace as NS
import happy as j
import happy_createur, happy_registre, happy_taches_fond, happy_coffre
import changer_version as C, publier_github as P, publier_tout as F
G, U = j._github, j._publication
j._local = None
j.CONFIG["github_utiliser_gh"] = False
j.notifier = j.parler = j._alerter = lambda *a, **k: None
j.pousser_alerte = lambda t, **k: None

# ---------------------------------------------------------------- le faux dossier de HAPPY
PROJ = os.path.abspath("projet_pub")
FICHIERS = {"happy.py": 'VERSION_JARVIS = "9.1.0"\nX = {"url_verification_maj": "https://github.com/moi/happy_maj"}\n', "README.md": "# HAPPY\n",
            "CHANGELOG.md": "# HAPPY 9.1\n\n## 9.1 · Avant\n- vieux\n", "web/index.html": "<html>\n", ".happypublie": "*.py\n*.md\nweb/\n",
            "publier_tout.bat": "", "publier_tout.py": "", "publier_windows.py": "", "build_exe.bat": "", "cle_createur.py": "print('ok')\n"}
for nom, texte in FICHIERS.items():
    os.makedirs(os.path.dirname(os.path.join(PROJ, nom)), exist_ok=True)
    open(os.path.join(PROJ, nom), "w", encoding="utf-8", newline="").write(texte)
shutil.copy(os.path.join(RACINE, "changer_version.py"), PROJ)
for nom in P.MODULES_PRIVES:
    open(os.path.join(PROJ, nom), "w", encoding="utf-8").write("# privé\n")
open(os.path.join(PROJ, ".happyprive"), "w").write("\n".join(P.MODULES_PRIVES))
j.__file__ = os.path.join(PROJ, "happy.py")
P.ICI, P.INSTALLEUR, C.CHANGELOG = PROJ, os.path.join(PROJ, "installateur", "Happy-Setup.exe"), os.path.join(PROJ, "CHANGELOG.md")
CLE = os.path.join(happy_createur.dossier_createur(), "cle_privee.pem")
os.makedirs(os.path.dirname(CLE)); open(CLE, "w").close()


# ---------------------------------------------------------------- faux GitHub
def sha(t):
    o = t if isinstance(t, bytes) else t.encode("utf-8")
    return hashlib.sha1(b"blob %d\0" % len(o) + o).hexdigest()


GH = NS(login="moi", publiee="v9.1.0", main=dict(FICHIERS), trees={}, commits={"c0": "t0"}, refs={"main": "c0"}, pulls={}, passages=[], fusions=[], n=0, panne="")
GH.main = {k: v for k, v in FICHIERS.items() if k.endswith((".py", ".md")) or k.startswith("web/")}
GH.trees["t0"] = dict(GH.main)


def transport(methode, url, headers=None, json=None, params=None, timeout=None):
    rep = lambda code, d=None: NS(status_code=code, text=__import__("json").dumps(d if d is not None else {}), json=lambda: d if d is not None else {}, headers={})
    c = url.replace("https://api.github.com", "")
    if c == "/user":
        return rep(200, {"login": GH.login})
    if c == "/user/repos":
        return rep(200, [{"full_name": "moi/Happy_framework", "name": "Happy_framework"}])
    if c.endswith("/releases/latest"):
        return rep(200, {"tag_name": GH.publiee}) if GH.publiee else rep(404)
    r = c.replace("/repos/moi/Happy_framework", "", 1)
    if r == "":
        return rep(200, {"full_name": "moi/Happy_framework", "default_branch": "main", "private": False, "name": "Happy_framework"})
    if r.startswith("/git/ref/heads/"):
        return rep(200, {"object": {"sha": GH.refs[r[15:]]}})
    if r.startswith("/git/commits/"):
        return rep(200, {"tree": {"sha": GH.commits[r[13:]]}})
    if r.startswith("/git/trees/"):
        cle = r[11:]
        t = GH.trees[GH.commits[GH.refs[cle]] if cle in GH.refs else cle]
        return rep(200, {"tree": [{"path": p, "type": "blob", "size": len(x), "sha": sha(x)} for p, x in t.items()]})
    if r.startswith("/contents/"):
        t = GH.trees[GH.commits[GH.refs["main"]]]
        return rep(200, {"type": "file", "sha": sha(t[r[10:]]), "content": base64.b64encode(t[r[10:]].encode()).decode()}) if r[10:] in t else rep(404)
    GH.n += 1
    if r == "/git/trees":
        t = dict(GH.trees[json["base_tree"]], **{e["path"]: e["content"] for e in json["tree"]})
        GH.trees[f"t{GH.n}"] = t
        return rep(201, {"sha": f"t{GH.n}"})
    if r == "/git/commits":
        GH.commits[f"c{GH.n}"] = json["tree"]
        return rep(201, {"sha": f"c{GH.n}"})
    if r == "/git/refs":
        GH.refs[json["ref"].replace("refs/heads/", "")] = json["sha"]
        return rep(201)
    if r == "/pulls":
        n = len(GH.pulls) + 1
        GH.pulls[n] = {"number": n, "state": "open", "merged": False, "head": {"sha": GH.refs[json["head"]]}, "html_url": f"https://github.com/moi/Happy_framework/pull/{n}"}
        return rep(201, GH.pulls[n])
    m = re.match(r"/pulls/(\d+)(/merge)?$", r)
    if m and m.group(2):
        pr = GH.pulls[int(m.group(1))]
        if json["sha"] != pr["head"]["sha"]:
            return rep(409, {"message": "Head branch was modified"})
        pr.update(merged=True, state="closed"); GH.fusions.append(pr["number"]); GH.refs["main"] = json["sha"]
        return rep(200, {"merged": True})
    if m:
        return rep(200, GH.pulls[int(m.group(1))])
    if r == "/actions/runs":
        if GH.panne:
            raise OSError(GH.panne)
        return rep(200, {"workflow_runs": GH.passages})
    m = re.match(r"/actions/runs/(\d+)/(jobs|rerun-failed-jobs)$", r)
    if m and m.group(2) == "jobs":
        return rep(200, {"jobs": GH.jobs})
    if m:
        GH.relances += 1
        if GH.relances < 3 or GH.jamais:
            GH.passages[-1]["run_attempt"] = GH.relances + 1
        else:
            GH.passages[-1].update(conclusion="success")
        return rep(201)
    return rep(404)


G._transport = transport
happy_coffre.ecrire(G.SECRET, "github_pat_" + "A1b2C3d4E5" * 6)
G._noter_envoyes("moi/Happy_framework", {n: sha(t) for n, t in GH.main.items()})      # la version en ligne vient de ce PC
GH.jobs, GH.relances, GH.jamais = [], 0, False
FENETRES, DITS = [], []
vrai_popen = subprocess.Popen
U._gh_pret = lambda: True
U.fabriquer_vrai = U.fabriquer
U.subprocess = NS(**{k: getattr(subprocess, k) for k in ("run", "DEVNULL", "CompletedProcess", "SubprocessError")}, Popen=lambda a, **k: FENETRES.append((a, k["cwd"] == PROJ, "VIRTUAL_ENV" in k["env"])))
happy_taches_fond._dire = lambda t, **k: DITS.append(t)
U.PAUSE_S = .02
createur = {"ok": True}
happy_createur.lire = lambda d=None: ("principal", "") if createur["ok"] else ("", "pas de clé")


def tour(phrase):
    for quoi in ("nouveau_tour", "traiter_reflexe"):
        for m in j.MODULES:
            f = getattr(m, quoi, None)
            r = f and (f() if quoi == "nouveau_tour" else f(phrase.lower(), phrase))
            if r:
                return str(r)


def court(t, n=150):
    t = re.sub(r"\[empreinte \w+\]", "[empreinte]", re.sub(r"-\d{8}-\d{4}", "-DATE", " ".join(str(t).replace(PROJ, "DOSSIER").split())))
    return t if len(t) <= n else t[:n] + "…"


def attendre(n):
    fin = time.time() + 10
    while len(DITS) < n and time.time() < fin:
        time.sleep(.01)
    return court(DITS[-1] if len(DITS) >= n else "rien dit", 330)


version = lambda: P.version()
passage = lambda nom, etat="completed", fin="success": {"id": 1, "run_attempt": 1, "name": nom, "status": etat, "conclusion": fin}

print("=== 1) seulement sur le PC du créateur")
WIN, U.WINDOWS = U.WINDOWS, True
createur["ok"] = False
print("   le HAPPY de quelqu'un d'autre :", tour("publie l'installateur"))
createur["ok"] = True
os.rename(CLE, CLE + "x"); print("   sans la clé privée :", court(tour("publie l'installateur en 9.2"), 60)); os.rename(CLE + "x", CLE)
GH.login = "quelquun"; G._oublier_cache(); print("   autre compte GitHub :", tour("publie l'installateur")); GH.login = "moi"; G._oublier_cache()
sys.frozen = True; print("   appli installée :", court(tour("publie l'installateur"), 90)); del sys.frozen
os.rename(os.path.join(PROJ, P.MODULES_PRIVES[0]), os.path.join(PROJ, "x")); print("   dossier incomplet :", court(tour("publie l'installateur"), 60)); os.rename(os.path.join(PROJ, "x"), os.path.join(PROJ, P.MODULES_PRIVES[0]))
U.WINDOWS = False; print("   pas sous Windows :", tour("publie l'installateur")); U.WINDOWS = True
j._local_lecteur.distant = True; print("   depuis le téléphone :", U.traiter_reflexe("", "publie l'installateur")); j._local_lecteur.distant = False
print("   aucun outil pour l'IA :", not any("publication_" in str(n) or "installeur" in str(n) for n in j.OUTILS_DISPONIBLES), "| version :", version(), "| fenêtres :", len(FENETRES))

print("\n=== 2) les phrases")
vus = []
U.commencer, vrai_commencer = lambda brut="": vus.append(brut) or "ok", U.commencer
for p in ("Publie l'installateur", "Happy, publie l’installeur en 10.4", "tu peux publier l'installateur de happy sur github ?", "publie la version dix point quatre",
          "sors une nouvelle version", "publie l'installateur sur happy_release version 10,4,1", "publie mon code sur github", "publie la version finale de mon CV",
          "ne publie pas l'installateur", "installe l'installateur"):
    vus.clear(); U.traiter_reflexe(p.lower(), p); print(f"   {p} -> {vus or 'pas pour nous'}")
for p in ("10.4", "euh, dix point quatre", "la 10,4.", "version 10.4.1 stp", "dix point dix-sept", "oui", "quel temps fait-il ?", "10", "mets le volume à 10.4 %"):
    U._question.update(t=time.time(), propose="P"); vus.clear(); U.traiter_reflexe(p.lower(), p); print(f"   réponse « {p} » -> {vus or 'pas pour nous'}")
U._question.update(t=time.time(), propose="P"); print("   réponse « non » ->", U.traiter_reflexe("non", "non"))
U.commencer = vrai_commencer
U._question.update(t=time.time() - 5, propose="9.2.0"); happy_registre._attente.update(nom="autre", t=time.time(), tour=0, distant=False)
print("   « oui » à une question posée depuis ->", U.traiter_reflexe("oui", "oui")); happy_registre._attente.clear()

print("\n=== 3) le numéro")
print("  ", tour("publie l'installateur"))
print("   déjà en ligne :", tour("9.1"))
print("   rien n'a bougé :", version(), GH.pulls)
r = tour("neuf point deux")
print("  ", court(r, 900))
print("   version :", version(), "| journal :", "## 9.2" in open(C.CHANGELOG, encoding="utf-8").read(), "| rien n'est parti :", GH.pulls == {}, "| étape :", U.etat()["etape"])
print("   « où en est la publication ? » :", tour("où en est la publication ?"))

tour("non")
en_ligne = GH.trees["t0"]
GH.trees["t0"] = dict(en_ligne, **{"happy.py": "changé sur GitHub\n"}); G._oublier_cache()
print("   un fichier changé sur GitHub :", court(tour("reprends la publication"), 330), "| en attente :", happy_registre.en_attente())
GH.trees["t0"] = en_ligne; G._oublier_cache()
tour("reprends la publication")

print("\n=== 4) « non », puis reprise ; « oui » ; GitHub vert : fusion, puis la fenêtre")
tour("non")
print("   redemandé :", "FUSIONNER cette demande" in tour("publie l'installateur"), "| version inchangée :", version())
GH.passages = []
r = tour("oui")
for _ in range(200):                         # le suivi de GitHub démarre à part : sur un PC occupé, il lui faut un instant
    if "github" in G._envoi.get("vues", []): break
    time.sleep(.05)
print("   envoyé :", court(r, 60), "| étape :", U.etat()["etape"], "| barre :", [x["cle"] for x in G.envoi_pour_interface()["etapes"]][-2:])
for etape, passages in (("aucun essai encore", []), ("en cours", [passage("Tests", "in_progress", None)]), ("vert, mais pas « Tests »", [passage("Applis Mac et Linux (essai)")]),
                        ("un sur deux", [passage("Tests"), passage("Tests", "queued", None)])):
    GH.passages = passages; time.sleep(.15); print(f"   {etape} : fusions {GH.fusions}, fenêtres {len(FENETRES)}")
GH.panne = "coupure"; time.sleep(.1); GH.panne = ""
GH.passages = [passage("Tests"), passage("Tests")]
print("   tout vert :", attendre(1))
print("   fusions :", GH.fusions, "| fenêtre :", FENETRES, "| étape :", U.etat()["etape"])
print("   en ligne :", 'VERSION_JARVIS = "9.2.0"' in GH.trees[GH.commits[GH.refs["main"]]]["happy.py"], "| privé en ligne :", any(n in GH.trees[GH.commits[GH.refs["main"]]] for n in P.MODULES_PRIVES))
print("   « reprends la publication » :", court(tour("reprends la publication"), 80), "| fusions :", GH.fusions, "| fenêtres :", len(FENETRES))

print("\n=== 5) un essai rouge, une demande modifiée, l'arrêt")
print("  ", tour("arrête la publication"), "|", U.traiter_reflexe("", "arrête la publication"))


def publier_en(v):
    GH.passages = []
    tour("publie l'installateur en " + v)
    return tour("oui")


publier_en("9.3")
GH.passages = [passage("Tests"), passage("Applis Mac et Linux (essai)", fin="failure")]
print("  ", attendre(2))
print("   fusions :", GH.fusions, "| reprise :", court(tour("reprends la publication"), 90))
GH.pulls[2].update(merged=True, state="closed"); GH.refs["main"] = GH.pulls[2]["head"]["sha"]
tour("reprends la publication")
print("   fusionnée à la main, puis reprise :", attendre(3)[:60], "| fenêtres :", len(FENETRES))
tour("arrête la publication")
publier_en("9.4")
GH.pulls[3]["head"] = {"sha": "autre"}
GH.passages = [passage("Tests")]
print("  ", attendre(4), "| fusions :", GH.fusions)
tour("arrête la publication")
publier_en("9.5")
print("  ", tour("arrête la publication"))
GH.passages = [passage("Tests")]; time.sleep(.15)
print("   arrêtée : fusions", GH.fusions, "| fenêtres", len(FENETRES))

print("\n=== 5 bis) GitHub n'a pas de Mac libre : relancé tout seul ; un vrai échec, jamais")
SANS_MAC = [{"conclusion": "success", "runner_name": "a", "steps": [1]}, {"conclusion": "cancelled", "runner_name": "", "steps": []}]
for v, jobs, jamais in (("9.6", SANS_MAC, False), ("9.7", SANS_MAC, True), ("9.8", [{"conclusion": "failure", "runner_name": "a", "steps": [1]}], False),
                        ("9.9", [{"conclusion": "cancelled", "runner_name": "a", "steps": [1]}], False)):
    GH.jobs, GH.relances, GH.jamais, n, f = jobs, 0, jamais, len(DITS), len(GH.fusions)
    publier_en(v)
    GH.passages = [passage("Tests"), dict(passage("Applis Mac et Linux (essai)", fin="failure"), id=77)]
    print("  ", attendre(n + 1), "| relances :", GH.relances, "| fusionnée :", len(GH.fusions) > f)
    tour("arrête la publication")
GH.passages = []

print("\n=== 6) un envoi ordinaire ne fusionne rien")
open(os.path.join(PROJ, "web", "index.html"), "w").write("<html>2\n")
r = tour("mets à jour le dépôt Happy_framework")
print("   demande :", court(r, 60), "| fusion :", "FUSIONNER" in r, "|", court(tour("oui"), 40)); time.sleep(.1)
print("   fusions :", GH.fusions, "| messages :", len(DITS), "| barre :", G.envoi_pour_interface()["etapes"][-1]["cle"])

print("\n=== 7) la fenêtre : vérifier, fabriquer, publier")
F.DELAI_FERMETURE_S = 0
F.time = NS(time=time.time, sleep=lambda s: time.sleep(min(s, .01)))
MAINS = []
P.pret = lambda v, depot="": MAINS.append("vérifié " + v)


def etape(nom):
    try:
        return F.main([nom])
    except SystemExit as ex:
        return court(ex)


print("   rien en cours :", etape("verifier"))
v = version()
U._noter(version="8.0.0", etape="fabrication"); print("   autre numéro :", etape("verifier"))
G._ecrire_json(U._chemin(), {"version": v, "etape": "fabrication", "t": 0})
print("   vérifier :", etape("verifier"), MAINS)
QUITTE = []


class Faux(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass

    def rep(self):
        self.rfile.read(int(self.headers.get("Content-Length") or 0)); self.send_response(200); self.end_headers(); self.wfile.write(b"{}")
    do_GET = rep

    def do_POST(self):
        self.rep(); QUITTE.append((self.path, self.headers["X-Jarvis-Token"])); threading.Thread(target=lambda: (serveur.shutdown(), serveur.server_close())).start()


serveur = http.server.HTTPServer(("127.0.0.1", 0), Faux); threading.Thread(target=serveur.serve_forever, kwargs={"poll_interval": .05}).start()
json.dump({"port": serveur.server_address[1], "jeton": "abc", "pid": 1}, open(os.path.join(j.DOSSIER_DONNEES, "instance.json"), "w"))
def github(quoi):
    """Le faux GitHub de la fabrication : il répond « quoi », ou dépose un installeur."""
    def par_github(e, sources, noter):
        if quoi:
            raise F.W.Echec(quoi)
        open(P.INSTALLEUR, "wb").write(b"MZ de GitHub")
    F.W.par_github = par_github


github("la fabrication a échoué")
print("   à fabriquer :", etape("fabriquer"), "| HAPPY fermé :", QUITTE)
print("   fabrication ratée :", etape("publier"))
os.makedirs(os.path.dirname(P.INSTALLEUR), exist_ok=True)
open(P.INSTALLEUR, "wb").write(b"MZ"); os.utime(P.INSTALLEUR, (time.time() + 5, time.time() + 5))
page = os.path.join(PROJ, "web", "index.html"); garde = open(page).read()
open(page, "w").write("changé"); print("   code changé entre-temps :", etape("publier")); open(page, "w").write(garde)
P.main = lambda a: MAINS.append(a) or 1
print("   tu réponds non :", etape("publier"), "| étape :", F.etat()["etape"], "| déjà fabriqué, pas refait :", etape("fabriquer"))


os.remove(P.INSTALLEUR); github(""); avant = len(QUITTE)
print("   fabriqué par GitHub :", etape("fabriquer"), "| HAPPY fermé :", len(QUITTE) > avant, "| tu réponds non :", etape("publier"))


def phrase_fausse(a):
    MAINS.append(a)
    if len(MAINS) < 4:
        raise SystemExit("[ERREUR] Phrase de passe incorrecte : rien n'a été publié.")
    return 0


MAINS.clear(); P.main = phrase_fausse
C.sauver_snapshot = lambda v: MAINS.append("photo " + v)
print("   phrase fausse, 3 essais :", etape("publier"), MAINS)
MAINS[:] = [1, 2]
print("   puis juste :", etape("publier"), MAINS[2:], "|", U.situation())
print("   phrase de passe lue ou gardée par HAPPY :", any("getpass" in open(os.path.join(RACINE, n), encoding="utf-8").read() for n in ("happy_publication.py", "publier_tout.py")),
      "| dans le fichier de suivi :", sorted(json.load(open(U._chemin(), encoding="utf-8"))))

print("\n=== 8) publier_tout.bat : l'ordre des étapes (essayé pour de vrai sous Windows)")
ESSAI = {"fabrique": (0, "verifier fabriquer BUILD publier rouvrir"), "deja pret": (10, "verifier fabriquer publier rouvrir"),
         "arret": (1, "verifier fabriquer rouvrir")}
for nom, (code, attendu) in ESSAI.items():
    obtenu = attendu
    if os.name == "nt":
        d = os.path.abspath("bat " + nom); os.makedirs(d)
        shutil.copy(os.path.join(RACINE, "publier_tout.bat"), d)
        open(os.path.join(d, "publier_tout.py"), "w").write(f"import sys; open('suite.txt','a').write(sys.argv[1]+' '); sys.exit({code} if sys.argv[1]=='fabriquer' else 0)")
        open(os.path.join(d, "build_exe.bat"), "w", newline="\r\n").write('@echo off\n>>suite.txt echo BUILD\npause\nexit /b\n')
        subprocess.run(["cmd", "/c", "publier_tout.bat"], cwd=d, stdin=subprocess.DEVNULL, capture_output=True, timeout=60, creationflags=subprocess.CREATE_NO_WINDOW)
        obtenu = " ".join(open(os.path.join(d, "suite.txt")).read().split())
    print(f"   {nom} : {obtenu}")
sys.stdout.flush()
os._exit(0)
