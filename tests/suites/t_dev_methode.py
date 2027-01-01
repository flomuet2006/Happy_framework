import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# HAPPY-DEV, la méthode : petites étapes, vérifications lancées en vrai, deux IA comparées, leçons gardées. Les IA sont jouées d'avance.
import os, re, shutil, sys, tempfile, time
MAISON = os.environ["HOME"] = os.environ["USERPROFILE"] = tempfile.mkdtemp(prefix="home_dev_methode_")
if os.name == "nt": os.makedirs(os.path.join(os.environ["USERPROFILE"], "AppData", "Local"), exist_ok=True)      # Edge refuse de s'ouvrir sans ce dossier
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE)
import happy as j
import happy_dev as D
_OUVERT, D._ouvert_ici = D._ouvert_ici, lambda: True
import happy_dev_methode as M
import happy_dev_points as P

print("=== 1) petites étapes")
p = lambda n, fait=0: [{"texte": f"point {k}", "etat": "fait" if k <= fait else "a_faire"} for k in range(1, n + 1)]
print(M.etape(p(8)), M.etape(p(14)), M.etape(p(14, 6)), M.etape(p(14, 9)), M.etape(p(14, 14)))

print(D.analyser("Je lis.<|tool_call:start|>name: lire a.py 1-20<|tool_call:end|>"), D.analyser("<|tool_call:start|>name: ACTION: tester"))
print("emballée, avec une autre action derrière :", [(v, x) for v, x, _ in D.analyser("Je corrige.<|tool_call:start|>name: ACTION: remplacer a.py\n<<<<<<< AVANT\na\n=======\nb\n>>>>>>> APRES\nACTION: tester")[1]])
SOURCE = "T = 3\n\n\nclass A:\n    def f(self):\n        return 1\n\n    def g(self):\n        return 1\n"
for nom, avant, apres in (("lignes vides en trop", "T = 3\n\n\n\nclass A:\n    def f(self):", "T = 4\n\n\nclass A:\n    def f(self):"), ("lignes vides oubliées", "        return 1\n    def g(self):", "        return 2\n\n    def g(self):"),
                          ("décalé à gauche", "def g(self):\n    return 1", "def g(self):\n    if self:\n        return 5"), ("décalé à droite", "        def f(self):\n            return 1", "        def f(self):\n            return 7"),
                          ("deux endroits", "return 1", "return 2"), ("décalage inégal", "def g(self):\n      return 1", "x")):
    try: r = D.remplacer(SOURCE, avant, apres); compile(r, nom, "exec"); print(" ", nom, ":", [l for l in r.split("\n") if l not in SOURCE.split("\n")])
    except D.Refus as e: print(" ", nom, ": refusé,", str(e)[:50])
print("\n=== 2) une vérification est enfermée dans la copie")
copie = tempfile.mkdtemp(prefix="copie_"); secret = os.path.join(MAISON, "secret.txt")
with open(secret, "w") as f: f.write("mot de passe")
with open(os.path.join(copie, "a.py"), "w") as f: f.write("def f(x):\n    return x + 1\n")
E = M.lire_epreuves(f'''Voici :
```python
def point_1_bon():
    from a import f
    assert f(1) == 2
def point_1_rate():
    from a import f
    assert f(1) == 3, "f(1) doit donner 3"
def point_2_internet():
    import urllib.request; urllib.request.urlopen("http://192.0.2.1")
def point_2_prise():
    import socket; socket.create_connection(("192.0.2.1", 80), 1)
def point_2_lit_ailleurs():
    print(open({secret!r}).read())
def point_2_efface_ailleurs():
    import os; os.remove({secret!r})
def point_2_programme():
    import subprocess; subprocess.run([__import__("sys").executable, "-c", "0"])
def point_2_temporaire():
    import os, tempfile; c = os.path.join(tempfile.mkdtemp(), "x"); open(c, "w").write("ok"); assert open(c).read() == "ok"
def point_2_bibliotheque():
    import bibliotheque_absente
def point_7_hors_liste(): pass
```''', "python", 2)
M.DUREE_MAX_S = 20
for r in M.lancer_python(sys.executable, copie, E): print(" ", r["nom"], {True: "réussie", False: "ÉCHEC", None: "ne compte pas"}[r["ok"]], r["erreur"][:60] if r["ok"] is False else "")
print("le fichier d'à côté est intact :", open(secret).read() == "mot de passe")
M.DUREE_MAX_S = 3; B = M.lire_epreuves("def point_1_vite():\n    pass\ndef point_1_sans_fin():\n    while True: pass\n", "python", 1)
print("sans fin :", [(r["nom"], r["ok"]) for r in M.lancer_python(sys.executable, copie, B)]); M.DUREE_MAX_S = 20
print("illisible :", M.lire_epreuves("def point_1(:", "python", 1), M.lire_epreuves("RIEN", "python", 1), M.lire_epreuves("RIEN", "page", 1))
shutil.rmtree(copie, ignore_errors=True)

print("\n=== 3) la vérification fait corriger, puis deux IA sont comparées")
D.ias = lambda: [{"id": "a", "nom": "IA A"}, {"id": "b", "nom": "IA B"}]
CODE, VU, DIT = {"a": [], "b": []}, [], {}
def appeler(f, m):
    s = m[0]["content"]; genre = {P.LISTE: "liste", P.MANQUE: "manque", P.RELECTURE: "relire", M.EPREUVES_PY: "epreuves", M.JUGE: "juge", M.LECON: "lecon", D._savoir().DIAGNOSTIC: "diagnostic", D._pieges().RECHERCHE: "pieges"}.get(s, "code")
    VU.append((f, genre, m[-1]["content"], s)); return (CODE[f].pop(0) if CODE[f] else "ACTION: fini C'est fini.") if genre == "code" else DIT.get(genre, "RIEN")
D._appeler = appeler
def fini(i):
    fin = time.time() + 60
    while time.time() < fin:
        if i not in D._travaux and D._charger(i)["etat"] in ("libre", "autorisation"): return D._charger(i)
        time.sleep(0.02)
    raise SystemExit("trop long")
def chantier(nom, demande, fichiers):
    c = D.regler("nouveau_projet", nom)["chantier"]
    for n, t in fichiers.items():
        with open(os.path.join(c["projet"]["chemin"], n), "w", encoding="utf-8") as f: f.write(t)
    VU.clear(); D.regler("envoyer", {"id": c["id"], "texte": demande}); return fini(c["id"])
ecrit = lambda corps, dans="calcul.py": f"ACTION: creer {dans}\n<<<<<<< CONTENU\ndef double(x):\n    return {corps}\n>>>>>>> FIN\nACTION: tester"
change = lambda a, b: f"ACTION: remplacer calcul.py\n<<<<<<< AVANT\n    return {a}\n=======\n    return {b}\n>>>>>>> APRES\nACTION: tester"
verbes = lambda c: [(e["verbe"], e["texte"], e["ok"]) for m in c["messages"] for e in m.get("etapes", []) if e["verbe"] in ("verifier", "relayer", "garder", "relire")]
DIT.update(liste="- double(x) rend le double", relire="1: OUI | def double(x):", epreuves="def point_1_deux():\n    from calcul import double\n    assert double(2) == 4, 'double(2) doit donner 4'\ndef point_1_zero():\n    from calcul import double\n    assert double(0) == 0\ndef point_1_trois():\n    from calcul import double\n    assert double(3) == 6, 'double(3) doit donner 6'\n",
           juge="point_1_trois: CODE | la demande est claire", lecon="- Le calcul du double est dans calcul.py, fonction double\n- Bien tester")
CODE["a"][:] = [ecrit("x + 2"), change("x + 2", "x * x"), change("x * x", "x * 1"), change("x * 1", "x + 3"), change("x + 3", "x + 5")]
CODE["b"][:] = [ecrit("x * 2")]
c = chantier("Calculs", "double(x) doit rendre le double", {"note.md": "rien"})
print(c["etat"], "|", c["messages"][-1]["texte"]); D.regler("autoriser", {"id": c["id"], "oui": True}); c = fini(c["id"])
for v in verbes(c): print(" ", v)
print(c["points"][0]["etat"], "|", D._lire(c, "calcul.py").strip().split("\n")[-1].strip(), "| la vérification est écrite par une autre IA :", next(f for f, g, *_ in VU if g == "epreuves") == "b")
print("l'IA qui code lit l'échec :", any(g == "code" and "double(3) doit donner 6" in x for _, g, x, _ in VU), "| la page ne reçoit pas les vérifications :", "epreuves" not in D._public(c))

print("\n=== 4) une vérification qui se trompe est écartée, la meilleure version est gardée")
DIT.update(epreuves="def point_1_bon():\n    from calcul import double\n    assert double(2) == 4\ndef point_1_faux():\n    from calcul import double\n    assert double(2) == 5\n", juge="point_1_faux: VERIFICATION | 2 fois 2 font 4")
CODE["a"][:] = [ecrit("x * 2"), change("x * 2", "2 * x")]; CODE["b"][:] = []
c = chantier("Calculs deux", "double(x) doit rendre le double", {}); D.regler("autoriser", {"id": c["id"], "oui": True}); c = fini(c["id"]); print(verbes(c)[-3:], c["points"][0]["etat"])
version = D._garder(c); D._ecrire(c, "calcul.py", "x = 1\n"); D._ecrire(c, "autre.py", "y = 1\n"); D._revenir(c, version)
print("retour :", sorted(c["changements"]), D._lire(c, "calcul.py").strip().split("\n")[-1].strip(), os.path.exists(D._part(c, "autre.py")))

print("\n=== 5) tu refuses de lancer le programme : il finit quand même, sans l'avoir lancé")
CODE["a"][:] = [ecrit("x * 2")]
c = chantier("Calculs trois", "double(x) doit rendre le double", {}); print(c["etat"]); D.regler("autoriser", {"id": c["id"], "oui": False}); c = fini(c["id"])
print(c["etat"], c["points"][0]["etat"], verbes(c), c["tests_permis"])

print("\n=== 6) dix points : six, puis quatre")
DIT.update(liste="\n".join(f"- la valeur v{k} existe" for k in range(1, 11)), relire="\n".join(f"{k}: OUI | v{k} = {k}" for k in range(1, 11)), epreuves="RIEN")
CODE["a"][:] = [("ACTION: creer v.py\n<<<<<<< CONTENU\n" if not n else f"ACTION: remplacer v.py\n<<<<<<< AVANT\nv{n} = {n}\n=======\nv{n} = {n}\n") + "\n".join(f"v{k} = {k}" for k in range(n + 1, min(10, n + 6) + 1)) + ("\n>>>>>>> FIN" if not n else "\n>>>>>>> APRES") + "\nACTION: tester" for n in (0, 6)]
c = chantier("Valeurs", "il me faut dix valeurs : " + ", ".join(f"v{k}" for k in range(1, 11)), {})
print([re.search(r"ÉTAPE EN COURS[^«]*", x).group(0).strip() for _, g, x, _ in VU if g == "code" and "ÉTAPE EN COURS" in x]); print(verbes(c), [q["etat"] for q in c["points"]].count("a_faire"), "à faire")

print("\n=== 7) ce qu'il a appris")
projet = next(x for x in D._projets() if x["nom"] == "Calculs"); c = next(x for x in D._tous() if x["projet"]["id"] == projet["id"])
print(D._public(c)["lecons"]); CODE["a"][:] = ["D'accord."]; VU.clear(); DIT["liste"] = "AUCUN"; D.regler("envoyer", {"id": c["id"], "texte": "merci"}); fini(c["id"])
print("rappelé la fois d'après :", any("CE QUE TU AS APPRIS" in s and "calcul.py, fonction double" in s for _, g, _, s in VU if g == "code"))
D.regler("lecon_retirer", {"projet": projet["id"], "texte": D._lecons(projet["id"])[0]["texte"]}); print("oublié :", D._lecons(projet["id"]))
L = M.ajouter_lecons([{"texte": "Les couleurs sont dans palette.js", "date": 1}], ["Les couleurs sont toutes dans palette.js", "Le menu se trouve dans coque.js"], 2)
print([x["texte"] for x in L], M.choisir_lecons(L, "change les couleurs")[0]); print(D.etat()["reussite"])
shutil.rmtree(MAISON, ignore_errors=True)
sys.stdout.flush(); os._exit(0)
