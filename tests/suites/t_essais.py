import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# Les tests avant l'envoi sur GitHub : copie, lanceur, second essai, correction par l'IA (jamais des tests), bibliothèques de GitHub.
import json, os, re, sys, tempfile
sys.path.insert(0, RACINE)
import happy_essais as E

GARDE = tempfile.mkdtemp()
E.preparer_python = lambda *a: sys.executable
with open(os.path.join(RACINE, "tests", "lancer.py"), "rb") as f:
    LANCEUR = f.read()
SUITE = b"import os, sys\nsys.path.insert(0, os.environ['JARVIS_RACINE'])\nimport happy_compte\nprint('total :', happy_compte.total([1, 2, 3]))\n"
BON = "def total(liste):\r\n    \"\"\"La somme.\"\"\"\r\n    return sum(liste)\r\n"
CASSE = BON.replace("sum(liste)", "sum(liste[1:])")


def projet(code=BON, **plus):
    return {"tests/lancer.py": LANCEUR, "tests/suites.json": b"{}", "tests/suites/t_compte.py": SUITE, "tests/attendu/t_compte.txt": b"total : 6\n",
            "tests/suites/t_seul.py": b"print('ok')\n", "tests/attendu/t_seul.txt": b"ok\n", "happy_compte.py": code.encode(), **plus}


def court(r):
    return {k: r[k] for k in ("ok", "reussis", "reprises", "avis")}, [E.expliquer(x) for x in r["echecs"]]


print("=== 1) tout passe")
AV = []
print(court(E.essayer(projet(), RACINE, GARDE, lambda f, t: AV.append((f, t)))), AV)
print("rapport gardé :", os.path.isfile(os.path.join(GARDE, "resultat-tests.json")))

print("=== 2) un échec, sans IA")
print(court(E.essayer(projet(CASSE), RACINE, GARDE)))
print(court(E.essayer(projet(**{"happy_compte.py": b"import happy_module_prive\n"}), RACINE, GARDE)))

print("=== 3) l'IA corrige le code, et tout est relancé")
DEMANDES = []


def ia(*reponses):
    file = list(reponses)
    DEMANDES.clear()
    return lambda consigne, contenu: (DEMANDES.append(contenu), file.pop(0))[1]


LIRE = json.dumps({"lire": ["happy_compte.py:total", "../secret.py:x"]})
def corrige(**k): return json.dumps({"fichier": "happy_compte.py", "original": "    return sum(liste[1:])", "modifie": "    return sum(liste)", "explication": "Le premier nombre était oublié.", **k})
r = E.essayer(projet(CASSE), RACINE, GARDE, ia=ia(LIRE, corrige()))
print(court(r), "| raison :", r["corrections"]["happy_compte.py"][1], "| fins de ligne gardées :", r["corrections"]["happy_compte.py"][0] == BON)
print("l'IA a vu l'écart et la fonction :", "+total : 5" in DEMANDES[1], "def total(liste)" in DEMANDES[1])
r = E.essayer(projet(CASSE), RACINE, GARDE, ia=ia(LIRE, corrige(modifie="    return 5"), corrige()))
print("première idée fausse, seconde bonne :", court(r), "PAS SUFFI" in DEMANDES[2])

print("=== 3 bis) une correction qui casse autre chose est retirée, celles qui marchent restent")
AUTRE = b"import os, sys\nsys.path.insert(0, os.environ['JARVIS_RACINE'])\nimport happy_autre\nprint('fois :', happy_autre.fois(3))\n"
DEPEND = b"import os, sys\nsys.path.insert(0, os.environ['JARVIS_RACINE'])\nimport happy_compte\nprint('nom :', happy_compte.total.__name__)\n"
def deux(autre="n * 3", code=CASSE):
    return projet(code, **{"happy_autre.py": f"def fois(n):\n    return {autre}\n".encode(), "tests/suites/t_autre.py": AUTRE, "tests/attendu/t_autre.txt": b"fois : 6\n",
                           "tests/suites/t_nom.py": DEPEND, "tests/attendu/t_nom.txt": b"nom : total\n"})
LIRE2 = json.dumps({"lire": ["happy_autre.py:fois"]})
AUTRE_BON = json.dumps({"fichier": "happy_autre.py", "original": "    return n * 3", "modifie": "    return n * 2", "explication": "Fois deux."})
CASSEUR = corrige(modifie="    return sum(liste)\n\n\ntotal.__name__ = 'cassé'")
r = E.essayer(deux(), RACINE, GARDE, ia=ia(LIRE2, AUTRE_BON, LIRE, CASSEUR))
print("une bonne, une qui casse t_nom :", court(r), "| gardées :", {c: v[1] for c, v in r["corrections"].items()})
r = E.essayer(deux("n * 2"), RACINE, GARDE, ia=ia(LIRE, CASSEUR))
print("la seule casse t_nom, retour au départ :", court(r), "| gardées :", r["corrections"])
archive = E.chemin_version(RACINE, GARDE)
import zipfile
def en_reserve():
    with zipfile.ZipFile(archive) as z: return z.read("happy_compte.py").decode() == BON
print("version qui marche en réserve, malgré ces échecs :", en_reserve())
E.essayer(projet(CASSE), RACINE, GARDE, ia=ia(LIRE, corrige()))
print("remplacée après un essai réussi, correction comprise :", en_reserve(), sorted(zipfile.ZipFile(archive).namelist())[0])

print("=== 4) ce qu'elle ne peut pas faire")
for nom, rep in (("changer le test", corrige(fichier="tests/suites/t_compte.py", original="print('total :', happy_compte.total([1, 2, 3]))", modifie="print('total : 6')")),
                 ("changer le résultat attendu", corrige(fichier="tests/attendu/t_compte.txt", original="total : 6", modifie="total : 5")),
                 ("sortir du projet", corrige(fichier="../../x.py")), ("casser le code", corrige(modifie="    return sum(")), ("répondre n'importe quoi", "je ne sais pas")):
    r = E.essayer(projet(CASSE), RACINE, GARDE, ia=ia(LIRE, rep, rep, rep))
    print(f"{nom:28}:", r["ok"], r["corrections"])
r = E.essayer(projet(CASSE), RACINE, GARDE, ia=ia(LIRE, json.dumps({"rien": "Le test attend une ancienne valeur."})))
print("elle le dit quand le test est faux :", r["ok"], r["avis"])


def en_panne(*a): raise RuntimeError("quota")
print("IA en panne :", E.essayer(projet(CASSE), RACINE, GARDE, ia=en_panne)["avis"])

print("=== 4 bis) une seconde IA, seulement pour ce que la première n'a pas su corriger")
def jamais(*a): raise AssertionError("appelée pour rien")
print("la première suffit :", court(E.essayer(projet(CASSE), RACINE, GARDE, ia=[ia(LIRE, corrige()), jamais])))
r = E.essayer(projet(CASSE), RACINE, GARDE, ia=[en_panne, ia(LIRE, corrige())])
print("la première en panne :", court(r), list(r["corrections"]))
r = E.essayer(deux(), RACINE, GARDE, ia=[ia(LIRE2, AUTRE_BON, LIRE, json.dumps({"rien": "Pas trouvé."})), ia(LIRE, corrige())])
print("chacune la sienne :", court(r), {c: v[1] for c, v in r["corrections"].items()})
r = E.essayer(deux("n * 2"), RACINE, GARDE, ia=[ia(LIRE, CASSEUR), ia(LIRE, corrige())])
print("la première cassait t_nom :", court(r), r["corrections"]["happy_compte.py"][0] == BON)
r = E.essayer(deux(), RACINE, GARDE, ia=[ia(LIRE2, AUTRE_BON, LIRE, json.dumps({"rien": "Pas trouvé."})), en_panne])
print("aucune n'a trouvé la seconde :", court(r), list(r["corrections"]))

print("=== 5) un ordinateur lent : second essai, et le rapport le dit")
FOIS = os.path.join(GARDE, "fois").replace("\\", "/")
LENT = f"import os\np = {FOIS!r}\nprint('ok' if os.path.exists(p) else 'trop lent')\nopen(p, 'w').close()\n".encode()
print(court(E.essayer(projet(**{"tests/suites/t_seul.py": LENT}), RACINE, GARDE)))

print("=== 5 ter) un test qui bloque, avec un programme oublié qui garde sa sortie ouverte : tout s'arrête à l'heure")
import time
BLOQUE = b"import subprocess, sys, time\nprint('debut')\nsubprocess.Popen([sys.executable, '-c', 'import time; time.sleep(120)'])\ntime.sleep(120)\n"
OUBLI = BLOQUE.replace(b"time.sleep(120)\n", b"")
bloque = projet(**{"tests/suites/t_bloque.py": BLOQUE, "tests/attendu/t_bloque.txt": b"debut\n", "tests/suites/t_oubli.py": OUBLI, "tests/attendu/t_oubli.txt": b"debut\n",
                   "tests/suites.json": b'{"t_bloque": {"duree_max_s": 3}}'})
t0, DITS, SUIVI = time.time(), [], []
print(court(E.essayer(bloque, RACINE, GARDE, dire=DITS.append, suivre=lambda *a: SUIVI.append(a))), DITS, "| vite :", time.time() - t0 < 60)
with open(os.path.join(GARDE, "journal-tests.txt"), encoding="utf-8") as f:
    print("on sait où il en était :", "second essai de t_bloque" in f.read())
print("la ligne des tests :", SUIVI)
sys.path.insert(0, os.path.join(RACINE, "tests"))
import lancer, subprocess
vrai, p = (subprocess.run if os.name == "nt" else os.killpg), subprocess.Popen([sys.executable, "-c", "import time; time.sleep(120)"], start_new_session=os.name != "nt")
def muet(*a, **k): raise subprocess.TimeoutExpired("taskkill", 30)
if os.name == "nt": subprocess.run = muet
else: os.killpg = muet
lancer.arreter(p)
if os.name == "nt": subprocess.run = vrai
else: os.killpg = vrai
print("le PC ne répond pas à l'arrêt : le lanceur continue, test arrêté :", p.poll() is not None)
t0 = time.time()
try:
    E._executer([sys.executable, "-c", BLOQUE.decode()], 3, GARDE)
except E.Impossible as ex:
    print("limite générale :", ex, "| vite :", time.time() - t0 < 40)

print("=== 5 bis) un test déjà en échec avec la version en ligne ne vient pas de cet envoi")
DU_PC = b"print('ce PC', 45.57)\n"
def avec(suite=DU_PC, code=BON): return projet(code, **{"tests/suites/t_seul.py": suite})
def voir(r): return court(r), "déjà :", r["deja"]
print("même échec :", *voir(E.essayer(avec(), RACINE, GARDE, ia=en_panne, en_ligne=lambda: avec(b"print('ce PC', 45.61)\n"))))
print("échec différent :", *voir(E.essayer(avec(), RACINE, GARDE, en_ligne=lambda: avec(b"print('autre chose')\n"))))
print("il réussissait en ligne :", *voir(E.essayer(projet(CASSE), RACINE, GARDE, en_ligne=projet)))
print("test nouveau :", *voir(E.essayer(avec(), RACINE, GARDE, en_ligne=lambda: {k: v for k, v in projet().items() if "t_seul" not in k})))
def coupee(): raise OSError("pas de connexion")
print("GitHub injoignable :", *voir(E.essayer(avec(), RACINE, GARDE, en_ligne=coupee)))
r = E.essayer(avec(code=CASSE), RACINE, GARDE, ia=ia(LIRE, corrige()), en_ligne=avec)
print("les deux à la fois :", *voir(r), "| corrigé :", list(r["corrections"]))

print("=== 5 quater) ce que TU peux accepter : une réponse changée, la même à chaque essai. Jamais un défaut.")
def a_accepter(**plus): return [(x["suite"], E.changements(x)) for x in E.essayer(projet(**plus), RACINE, GARDE)["echecs"]]
print("réponse changée :", a_accepter(**{"tests/suites/t_seul.py": b"print('mieux')\n"}))
print("test nouveau :", a_accepter(**{"tests/suites/t_neuf.py": b"print('ok  tout va bien')\n"}))
print("vérification fausse :", a_accepter(**{"tests/suites/t_seul.py": b"print('FAUX le calcul')\n"}), "| erreurs dans la page :", a_accepter(**{"tests/suites/t_seul.py": b"print('erreurs : [\\'x is undefined\\']')\n"}))
print("réponse qui change à chaque essai :", a_accepter(**{"tests/suites/t_seul.py": b"import uuid\nprint(uuid.uuid4())\n"}), "| plantage :", a_accepter(**{"tests/suites/t_seul.py": b"print('ok')\n1/0\n"}))

print("=== 5 quinquies) un module gardé sur le PC")
PRIVE = {".happyprive": b"happy_secret.py\n", "tests/suites/t_prive.py": b"import happy_secret\n", "tests/attendu/t_prive.txt": b"x\n"}
r = E.essayer(projet(**PRIVE), RACINE, GARDE); print("le test en a besoin, ignoré :", r["ok"], r["ignores"])
r = E.essayer(projet("import happy_secret\n" + BON, **PRIVE), RACINE, GARDE); print("le code publié en a besoin, vrai défaut :", r["ok"], [E.expliquer(x) for x in r["echecs"]])
LIT = {".happypublie": b"*.py\ntests/\nweb/\n", "tests/attendu/t_seul.txt": b"ok\n"}
lit = lambda chemin: E.essayer(projet(**{**LIT, "tests/suites/t_seul.py": f"import os\nopen(os.path.join(os.environ['JARVIS_RACINE'], {chemin!r}))\nprint('ok')\n".encode()}), RACINE, GARDE)
print("un fichier jamais publié, ignoré :", lit("store/a.xml")["ignores"], "| un fichier qui devrait l'être, vrai défaut :", lit("web/a.js")["ignores"], lit("happy_x.py")["ignores"])
piste = {"suite": "t_seul", "brut": "ERREURS DANS LA PAGE\nTypeError: x\n    at f (http://127.0.0.1:5000/a.js?v=2:3:7)\n    at g (http://127.0.0.1:5000/../secret.js:1:1)"}
d = tempfile.mkdtemp(); E.ecrire_copie({"web/a.js": b"1\n2\n3\n", "tests/suites/t_seul.py": b""}, d)
print("une erreur de la page mène au bon fichier :", E._pistes(piste, d))

print("=== 6) avant même de lancer")
print(E.erreurs_de_syntaxe({"a.py": "x = 1\n", "b.py": "def f(:\n", "c.md": "def f(:\n"})[0][:15])
try:
    E.ecrire_copie({"../dehors.py": b""}, tempfile.mkdtemp())
except E.Impossible as ex:
    print("refusé :", ex)
besoin, paquets = E.bibliotheques(RACINE)
print("comme GitHub :", besoin, paquets)
os.environ.update(GROQ_API_KEY="x", GH_TOKEN="x")
print("aucune clé donnée aux tests :", not {"GROQ_API_KEY", "GH_TOKEN"} & set(E._env()))
print("rien de HAPPY installé dans l'environnement des tests :", not [k for k in E._env() if re.match(r"PYTHONPATH|PYTHONHOME|_PYI|_MEI", k)])
