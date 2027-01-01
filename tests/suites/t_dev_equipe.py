import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# HAPPY-DEV : une grosse demande est découpée par un architecte, contrôlée par le programme, et assemblée morceau par morceau ; une IA qui répète
# la même chose laisse sa place. Les IA sont jouées d'avance.
import os, re, sys, tempfile, time
os.environ["HOME"] = os.environ["USERPROFILE"] = tempfile.mkdtemp(prefix="home_dev_equipe_")
if os.name == "nt": os.makedirs(os.path.join(os.environ["USERPROFILE"], "AppData", "Local"), exist_ok=True)      # Edge refuse de s'ouvrir sans ce dossier
for v in ("JARVIS_TEST", "JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE)
import happy as j
import happy_dev as D
_OUVERT, D._ouvert_ici = D._ouvert_ici, lambda: True
import happy_dev_boucle as B
import happy_dev_constat as G
import happy_dev_equipe as E
import happy_dev_methode as M
import happy_dev_points as P

print("=== 1) un bon code n'est plus refusé pour un repère de travers")
for r in ("ACTION: remplacer a.py\n<<<<<<< AVANT\nx = 1\n=======\nx = 2\n=======\nFICHIER APRES MODIFICATION\n>>>>>>> APRES\nACTION: tester",
          "ACTION: remplacer a.py\n<<<<<<< AVANT\nx = 1\n=======\nx = 2\n=======\nACTION: tester",
          "ACTION: remplacer a.py\n<<<<<<< CONTENU\nx = 2\ny = 3\n>>>>>>> FIN\nACTION: tester",
          "ACTION: remplacer a.py\n<<<<<<< AVANT\nx = 2\ny = 3\n>>>>>>> APRES\nACTION: tester",
          "ACTION: remplacer a.py\n<<<<<<< AVANT\nx = 1\n>>>>>>> APRES\nx = 2\n>>>>>>> FIN\nACTION: tester",
          "ACTION: remplacer a.md\n<<<<<<< AVANT\nvieux\n=======\n>>>>>>> APRES",
          "ACTION: remplacer a.md\n<<<<<<< AVANT\nvieux\n=======\nTitre\n=======\nune\ndeux\ntrois\n>>>>>>> APRES"):
    print("  ", D.analyser(r)[1])
for r in ("<<<<<<< AVANT\nx = 1\n>>>>>>> APRES\n<<<<<<< AVANT\nx = 2\n>>>>>>> APRES", "<<<<<<< CONTENU\nx = 2\n<<<<<<< AVANT\nx = 1\n>>>>>>> APRES", "Voici :\n```python\nx = 2\n```", "<<<<<<< AVANT\nx = 1\n=======\nx = 2 et la réponse est coup"):
    bloc = D.analyser("ACTION: remplacer a.py\n" + r + "\nACTION: tester" * ("coup" not in r))[1][0][2]
    print("  ", bloc, "->", B.ranger(bloc["morceaux"], "x = 1\n") if isinstance(bloc, dict) else bloc)
THEMES = 'T = {\n    "ocean": {"nom": "Océan"},\n    "prune": {"nom": "Prune"},\n}\nP = "prune"\n'
for a in ('la clé "prune" par "violet" dans a.py ligne 3', 'la clé "prune" par "violet" dans a.py', '`"Prune"` -> `"Violet"` dans a.py', 'a.py ligne 3 "nom": "Prune" par "nom": "Violet"', "la gestion de « stop » dans a.py"):
    print("  ", a, "->", [x for x in (B.en_une_ligne(a, THEMES) or ("", ""))[1].split("\n") if "iolet" in x])
print("  ", [B.sans_double(r, x) for r, x in (("a.py", "x = 2\n=======\nx = 3"), ("a.md", "Titre\n=======\nx"), ("a.py", "x = 222222\n=======\nok"))])
VIEUX = "A = 1\n\n\nclass T:\n    def un(self):\n        pass\n\n    def deux(self):\n        pass\n"
for n in (VIEUX.replace("A = 1", "A = 2"), VIEUX.replace("deux", "trois"), "A = 1\n# ... le reste du code\n", "", VIEUX * 60):
    print("  ", repr(E and B.entier("a.py", VIEUX if len(n) < 2000 else n, n)))
print("  ", B.entier("a.md", "un\ndeux\ntrois", "un"), "|", repr(B.entier("a.md", "un\ndeux\ntrois", "un\ndeux\nquatre")))
print(B.autour("a\nb\nc\nd\ne\nf", "x.py, ligne 4 : invalid syntax"))

print("\n=== 2) les exemples calculés par l'auteur")
for d in ("au-delà c'est 2 € par heure (31 minutes = 2 €, 60 minutes = 2 €). plus rien", "« convertis 10 km » répond « 10 km = 6,21 miles »", 'ajouter("a", priorite=2) et DEVISE = "EUR"', "un bouton rouge"):
    print("  ", B.chiffres(d), B.a_essayer(d))

print("\n=== 3) le plan, vérifié sans IA")
PLAN = """Voici.
MORCEAU 1: les tâches
FICHIERS: taches.py
POINTS: 1-4
APRES: -
CONTRAT: stockage.py | charger(chemin) | rend un Taches
**MORCEAU 2:** le stockage
FICHIERS: `stockage.py`, export.py (nouveau)
POINTS: 4, 5
APRES: 1
MORCEAU 3: la page
FICHIERS: app.js
POINTS: 6
APRES: 2"""
NOMS = ["taches.py", "stockage.py", "web/app.js", "README.md"]
plan, soucis = E.verifier(E.lire_plan(PLAN), 6, NOMS)
print(E.ecrire_plan(plan), "\n  ", soucis)
for change, combien in ((("POINTS: 6", "POINTS: 9"), 7), (("app.js", "inconnu.js"), 6), (("APRES: -", "APRES: 3"), 6), (("app.js", "stockage.py"), 6), (("POINTS: 4, 5", "POINTS: "), 6)):
    p, s = E.verifier(E.lire_plan(PLAN.replace(*change)), combien, NOMS)
    print("  ", change[1], "->", [(t["fichiers"], t["points"]) for t in p], s)
print("  ", E.lire_plan("UN SEUL MORCEAU"), E.verifier(E.lire_plan(PLAN), 6, NOMS, lambda f: f == "taches.py")[1])
print("  ", E.lire_controle("BON"), E.lire_controle("PROBLEME: 2 | charger est dans stockage.py | corrige\nautre"))

print("\n=== 4) ce qui existe vraiment, lu dans le code")
K = lambda t: E.lire_contrat(t)
for k, code in (("a.py | charger(chemin) | x", "class T:\n    def charger(self, c): pass"), ("a.py | T.charger(chemin) | x", "class T:\n    def charger(self, c): pass"), ("a.py | prix(a, b, abonne=False) | x", "def prix(a, b): pass"),
                ("a.py | prix(a, b, abonne=False) | x", "def prix(d, e, abonne=False): pass"), ("a.py | prix(a) | x", "def prix(a, b): pass"), ("a.py | T(nom) | x", "class T:\n    def __init__(self, nom): pass"),
                ("a.js | montrer(x) | x", "function montrer(x) {}"), ("a.js | cacher() | x", "function montrer(x) {}"), ("a.py | prix(a) | x", None)):
    print("  ", k.split(" | ")[1], "->", E.contrat_rate(K(k), code) or "tenu")
print("  ", E.imports_casses({"a.py": "from b import x, y\nfrom json import z", "b.py": "x = 1"}))

print("  ", E.redresser("import os\nfrom a import x, y as z, w\ndef f():\n    from a import y", {"a.py": "x = 1", "b.py": "def y(): pass"}).split("\n"))
DEUX = {"taches.py": "class Taches: pass", "stockage.py": "def charger(c): pass"}
SUPPOSE = "import taches as m\ndef f():\n    é = m.charger(1), m.Taches(), m.rien()"
for demande in ("il manque charger", "ajoute charger dans taches.py"):
    print("  ", E.redresser(SUPPOSE, DEUX, demande).split("\n")[2:], E.redresser("from taches import charger", DEUX, demande))
FICHIERS = {"taches.py": "class Taches: pass\n", "stockage.py": '"""Le stockage."""\nimport os\n\ndef charger(c): return Taches(json.load(c), datetime.now(), os)\n', "boucle.py": "import stockage\ndef tourner(): pass\n"}
for n in ("Taches", "json", "datetime", "tourner", "inconnu"):
    print("  ", n, "->", E.import_manquant("stockage.py", n, FICHIERS))
print("  ", E.avec_import(FICHIERS["stockage.py"], "import json").split("\n")[:4], E.avec_import("x = 1", "import json").split("\n"))
TESTS = "import unittest\nclass T(unittest.TestCase):\n    def test_04_prix(self):\n        \"\"\"Point 2 : le prix.\"\"\"\n        self.assertEqual(1, 1)\n    def test_point3_ticket(self):\n        pass\n    def aide(self): pass\ndef test_9():\n    assert True\n"
lu = M.lire_epreuves(TESTS, "python", 5)
print("  ", lu["noms"], "|", M.source(lu, "point_2_prix").split("\n")[-1].strip(), "|", M.source(lu, lu["noms"][0]).split("\n")[-1].strip())

print("  ", M.lire_epreuves("```python\ndef point_1_a():\n    assert 1\ndef verif_2():\n    assert 2\ndef point_3_tout():\n    \"\"\"Tout.\"\"\"\n    point_1_a()\n    verif_2()\n```", "python", 5)["noms"],
      [M.nom_invente(x, "avoirs_ligne") for x in ("AssertionError : lignes_ligne n'existe pas dans modules.avoirs (x)", "AssertionError : la fonction « avoirs_ligne » n'existe pas", "AssertionError : None != 3 : prix_total est introuvable", "AssertionError : le prix n'existe pas", "ImportError : cannot import name 'abc_d'")])
for erreur in ("AssertionError : '1 234.50 €' != '1 234,50 €' : Format incorrect (x)", "AssertionError : '1 234 €' != '1\\u202f234 €'", "AssertionError : 'ab' != 'ab\\n'", "AssertionError : \"l'eau\" != \"l'air\"", "AssertionError : 'x' != 'y'", "AssertionError : '¥1,234' != '¥1,235'", "AssertionError : 2 != 3", ""):
    print("  ", M.ecart(erreur).strip() or "rien")
import tempfile
copie = tempfile.mkdtemp()
with open(os.path.join(copie, "a.py"), "w", encoding="utf-8") as f:
    f.write("def f(x): return '1 234.50 €'\n")
e = {"genre": "python", "noms": ["point_1_a", "point_2_b", "point_3_c"], "code": "from a import f\ndef point_1_a():\n    assert f(1) == '1 234,50 €', 'Format incorrect'\ndef point_2_b():\n    assert f(2) == 'x'\ndef point_3_c():\n    assert f(2) == '1 234.50 €', 1 / 0\n"}
for r in M.lancer_python(sys.executable, copie, e):
    print("  ", r["nom"], r["ok"], r["erreur"])

print("\n=== 5) un vrai travail en équipe")
print("   éteint d'origine :", "dev_equipe" not in D._core.CONFIG)
D._core.CONFIG["dev_equipe"] = True
APPELS, CODEUR, VU = [], [], []
PLANS, CONTROLES = [], []
EPREUVE, JUGEMENT, JUGES = "", [], []
TETUE = False


def appeler(f, m):
    c = m[0]["content"]
    nom = {P.LISTE: "liste", E.ARCHITECTE: "architecte", E.CONTROLEUR: "controleur", E.REVOIR: "revoir", P.RELECTURE: "relecture"}.get(c, "code" if "ACTION" in c else "autre")
    APPELS.append((f, nom))
    if nom == "liste":
        return "\n".join(f"- Le point {k} de la demande" for k in range(1, 11)) if GROS else "- Le petit point"
    if nom == "architecte":
        return PLANS.pop(0)
    if nom == "controleur":
        return CONTROLES.pop(0) if CONTROLES else "BON"
    if nom == "relecture":
        if TETUE:
            return "1: NON | total ne rend rien"
        return "\n".join(f"{n}: OUI | return" for n in range(1, 12))
    if c == M.JUGE:
        JUGES.append((f, "AVANT LE TRAVAIL" in m[1]["content"]))
        return JUGEMENT.pop(0) if JUGEMENT else "RIEN"
    if c == M.EPREUVES_PY and EPREUVE:
        return EPREUVE
    if nom != "code":
        return "RIEN"
    VU.append(m[-1]["content"])
    return CODEUR.pop(0) if CODEUR else "ACTION: tester"


D.ias = lambda: [{"id": x, "nom": "IA " + x.upper()} for x in "abc"]
D._appeler = appeler
PROJET_FICHIERS = {"calcul.py": "def total(l):\n    return 0\n", "affiche.py": "def montrer(l):\n    return ''\n", "README.md": "# Essai\n"}


GROS = True


def travail(texte, plans, codes, controles=()):
    PLANS[:], CODEUR[:], CONTROLES[:] = plans, codes, controles
    VU.clear(), APPELS.clear()
    c = D.regler("nouveau_projet", f"Essai {len(D._projets())}")["chantier"]
    ident, dossier = c["id"], c["projet"]["chemin"]
    for n in os.listdir(dossier):
        if os.path.isfile(os.path.join(dossier, n)):
            os.remove(os.path.join(dossier, n))
    for n, x in PROJET_FICHIERS.items():
        with open(os.path.join(dossier, n), "w", encoding="utf-8") as f:
            f.write(x)
    D._charger(ident)["tests_permis"] = True
    D.regler("envoyer", {"id": ident, "texte": texte})
    fin = time.time() + 90
    while time.time() < fin and (ident in D._travaux or D._charger(ident)["etat"] not in ("libre", "autorisation")):
        time.sleep(0.05)
    return D._charger(ident)


def change(rel, avant, apres, fin="ACTION: tester"):
    return f"ACTION: remplacer {rel}\n<<<<<<< AVANT\n{avant}\n=======\n{apres}\n>>>>>>> APRES\n{fin}"


def montrer(c):
    print("   appels :", " ".join(f"{n}:{f}" for f, n in APPELS if n != "autre"))
    print("   étapes :", [(e["verbe"], e["texte"][:60]) for m in c["messages"] for e in m.get("etapes") or [] if e["verbe"] in ("decouper", "relire", "remplacer", "reprendre", "relayer")])
    print("  ", c["etat"], "|", c["messages"][-1]["texte"][:120], "|", [p["etat"] for p in c["points"]].count("fait"), "sur", len(c["points"]), "|", sorted(c["changements"]))


BON = """MORCEAU 1: le calcul
FICHIERS: calcul.py
POINTS: 1-5
APRES: -
CONTRAT: calcul.py | total(l, taux=1) | rend la somme
MORCEAU 2: l'affichage
FICHIERS: affiche.py, README.md
POINTS: 6-10
APRES: 1"""
TOTAL = change("calcul.py", "def total(l):\n    return 0", "def total(l, taux=1):\n    return sum(l) * taux")
MONTRE = change("affiche.py", "def montrer(l):\n    return ''", "from calcul import total\n\n\ndef montrer(l):\n    return str(total(l))")
TEXTE = "fais tout ce que je te dis, il y a dix choses à faire dans mon projet : le calcul, l'affichage, la notice, les tests, la taille, le nom, la date, le prix, la page et le titre"
c = travail(TEXTE, [BON], [TOTAL, MONTRE, "ACTION: fini Fait."])
montrer(c)
print("   premier morceau :", "\n".join(l for l in VU[0].split("\n") if "MORCEAU" in l or "calcul.py" in l or "affiche.py" in l or "ÉTAPE" in l))
print("   deuxième :", "\n".join(l for l in VU[1].split("\n") if "MORCEAU" in l or "calcul.py" in l or "ÉTAPE" in l))

print("\n=== 6) le contrôleur trouve un trou, l'architecte corrige ; un plan bancal est abandonné")
c = travail(TEXTE, [BON.replace("total(l, taux=1)", "somme(l)"), BON], [TOTAL, MONTRE, "ACTION: fini Fait."], ["PROBLEME: 1 | la demande parle de total, pas de somme | nomme-la total"])
montrer(c)
c = travail(TEXTE, [BON.replace("6-10", "6-9"), BON.replace("6-10", "6-8")], [TOTAL + "\n" + MONTRE, "ACTION: fini Fait."])
montrer(c)
c = travail(TEXTE, ["UN SEUL MORCEAU"], [TOTAL + "\n" + MONTRE, "ACTION: fini Fait."])
montrer(c)

print("\n=== 7) le fichier d'un autre, un contrat pas tenu")
c = travail(TEXTE, [BON], [MONTRE, change("calcul.py", "return 0", "return sum(l)"), change("calcul.py", "def total(l):\n    return sum(l)", "def total(l, taux=1):\n    return sum(l) * taux"), MONTRE, "ACTION: fini Fait."])
montrer(c)
print("  ", [l for v in VU for l in v.split("\n") if "appartient" in l or "doit pouvoir" in l])

MONTRE_SANS = MONTRE.replace("from calcul import total\\n\\n\\n", "").replace("from calcul import total\n\n\n", "")
c = travail(TEXTE, [BON], [TOTAL, MONTRE_SANS, "ACTION: fini Fait."])
print("   import oublié :", D._lire(c, "affiche.py").split("\n")[0], "|", [l for v in VU for l in v.split("\n") if "moi-même" in l])

print("\n=== 8) petite demande : rien ne change ; et une IA qui répète laisse sa place")
GROS = False
c = travail("corrige le total", [], [change("calcul.py", "return 0", "return 0")] * 2 + [change("calcul.py", "return 0", "return sum(l)"), "ACTION: fini Fait."])
montrer(c)
D._core.CONFIG["dev_equipe"] = False
GROS = True
c = travail(TEXTE, [BON], [TOTAL + "\n" + MONTRE, "ACTION: fini Fait."])
print("   coupé :", any(n == "architecte" for _, n in APPELS))

D._core.CONFIG["dev_equipe"], GROS = True, False
c = travail("corrige le total", [], [change("la fonction `total` pour la somme", "def total(l):\n    return 0", "def total(l):\n    return sum(l)"), "ACTION: fini Fait."])
print("   sans nom de fichier :", sorted(c["changements"]), "|", D._lire(c, "calcul.py").split("\n")[1].strip())

c = travail("corrige le total", [], ["ACTION: creer nouveau_fichier.py\n<<<<<<< CONTENU\nx = 1\n>>>>>>> FIN", "ACTION: fini Fait."])
print("   nom de l'exemple :", sorted(c["changements"]), [l[:90] for v in VU for l in v.split("\n") if "nom de l'exemple" in l])

D._core.CONFIG.pop("dev_equipe")
GROS = True
c = travail(TEXTE, [BON], [TOTAL + "\n" + MONTRE, "ACTION: fini Fait."])
print("   sans réglage :", any(n == "architecte" for _, n in APPELS))

print("\n=== 9) renommer partout d'un coup")
GROS = False
PROJET_FICHIERS["affiche.py"] = "from calcul import total\n\n\ndef montrer(l):\n    return str(total(l)) + ' au total : sous_total'\n"
PROJET_FICHIERS["README.md"] = "# Essai\n`total(l)` donne la somme.\n"
c = travail("total doit s'appeler somme_de partout", [], ["ACTION: renommer total en l\nACTION: renommer total\nACTION: renommer absent en autre", "ACTION: renommer `total()` en `somme_de()` partout\nACTION: tester", "ACTION: fini Fait."])
montrer(c)
print("  ", [l for v in VU for l in v.split("\n") if "renommer" in l or "devient" in l])
print("  ", {n: D._lire(c, n).count("somme_de") for n in sorted(PROJET_FICHIERS)}, D._lire(c, "affiche.py").split("\n")[-2])

for d in ("renomme formater en ecrire_montant partout, et", "Renommer la fonction `total()` en `somme_de()`", "renomme le bouton Envoyer en Partir", "ne renomme pas total en somme", "renomme le fichier en nouveau"):
    print("  ", B.a_renommer(d))
c = travail("renomme la fonction total en somme_de partout, et arrondis", [], [change("calcul.py", "return 0", "return round(sum(l))"), "ACTION: fini Fait."])
montrer(c)
print("  ", [l[:160] for l in VU[0].split("\n") if "a déjà fait" in l], {n: D._lire(c, n).count("somme_de") for n in sorted(PROJET_FICHIERS)})

print("\n=== 10) l'exemple calculé par l'auteur ne s'use pas, même quand le code insiste")
B = D._boucle()
SES = "2 € par heure commencée (31 minutes = 2 €, 61 minutes = 4 €, 24 h et 1 minute = 20 €)"
for code, erreur in (("total(61) == 4", "AssertionError : 2.0 != 4 (verif_happy_dev.py, ligne 2 : x)"), ("def test_24h_1min_20_euros(): ...", "AssertionError : 18.0 != 20"), ("total(90)", "AssertionError : 2 != 4"),
                     ("total(61) == 4", "AssertionError : 'Durée 1' != 'Durée 4'"), ("total(61) == 4", "TypeError : 2 != 4")):
    print("  ", repr(B.son_exemple(code, erreur, SES)))
print("  ", repr(B.son_exemple("x", "AssertionError : '5 €' != '-5,00 €' : Format", "le moins devant : « -$5.00 » et « -5,00 € »")), repr(B.son_exemple("x", "AssertionError : '5 €' != '-6,00 €'", "« -5,00 € »")))
EPREUVE = """```python
import unittest
class T(unittest.TestCase):
    def test_1_prix(self):
        from calcul import total
        self.assertEqual(total(61), 4)
```"""
FAUX = change("calcul.py", "def total(l):\n    return 0", "def total(l):\n    return l // 60 * 2")
c = travail("calcule le prix dans total : " + SES, [], [FAUX] + ["ACTION: tester"] * 6 + [change("calcul.py", "return 0", "return (l + 59) // 60 * 2"), "ACTION: fini Fait."])
montrer(c)
print("  ", sorted({l[:150] for v in VU for l in v.split("\n") if "LUI-MÊME" in l}), "|", [(r["nom"], r["ok"]) for r in (c["verifs"] or {}).get("resultats") or []])

print("\n=== 11) trois vérifications sur quatre passent : le relais repart de là, pas de zéro")
EPREUVE = "```python\nfrom calcul import total\n" + "".join(f"def point_1_cas{k}():\n    assert total({x}) == {y}, 'faux'\n" for k, (x, y) in enumerate(((0, 0), (31, 2), (60, 2), (61, 4)))) + "```"
FAUX = ["0 if l < 1 else 2", "2 if l else 0", "min(l, 2)", "2 * bool(l)", "2 if l > 0 else 0"]
c = travail("calcule le prix dans total", [], [change("calcul.py", "return 0", "return " + FAUX[0])] + [change("calcul.py", "return " + a, "return " + b) for a, b in zip(FAUX, FAUX[1:])]
            + [change("calcul.py", "return " + x, "return (l + 59) // 60 * 2") for x in FAUX[:1]] * 3 + ["ACTION: fini Fait."])
montrer(c)
print("  ", D._lire(c, "calcul.py").split("\n")[1].strip(), "|", [(r["nom"], r["ok"]) for r in (c["verifs"] or {}).get("resultats") or []])

print("\n=== 12) une vérification hors sujet, qui échouait déjà avant : deux IA doivent le dire")
EPREUVE = "```python\nfrom calcul import total\n" + "".join(f"def point_1_cas{k}():\n    assert total({x}) == {y}, 'faux'\n" for k, (x, y) in enumerate(((31, 2), (60, 2), (-5, 7)))) + "```"
for avis in (["point_1_cas2: VERIFICATION | pas demandé"] * 2, ["point_1_cas2: VERIFICATION | pas demandé", "point_1_cas2: CODE | demandé"]):
    JUGEMENT[:], JUGES[:] = avis, []
    c = travail("calcule le prix dans total", [], [change("calcul.py", "return 0", "return 2 if l > 0 else 0"), change("calcul.py", "return 2 if l > 0 else 0", "return 2 if l > 0 else 7")] + ["ACTION: fini Fait."] * 2)
    print("  ", JUGES, "|", D._lire(c, "calcul.py").split("\n")[1].strip(), "|", [(r["nom"], r["ok"]) for r in (c["verifs"] or {}).get("resultats") or []], "| messages au codeur :", len(VU))

print("\n=== 13) la relecture répète un reproche que la vérification lancée contredit")
TETUE = True
for EPREUVE in ("```python\nfrom calcul import total\ndef point_1_somme():\n    assert total([1, 2]) == 3\n```", ""):
    c = travail("corrige total", [], [change("calcul.py", "return 0", "return sum(l)")] + ["ACTION: tester", "ACTION: fini Fait."] * 6)
    print("  ", [n for _, n in APPELS].count("relecture"), "relectures |", len(VU), "messages au codeur |", c["points"][0]["etat"], "|", c["messages"][-1]["texte"][:70])
