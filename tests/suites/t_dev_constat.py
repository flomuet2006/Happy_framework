import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# HAPPY-DEV, avant de toucher au code : ce que l'auteur dit de son projet est-il vrai ? Et après avoir enlevé quelque chose : reste-t-il des
# traces ? Les IA sont jouées d'avance.
import os, sys, tempfile, time
os.environ["HOME"] = os.environ["USERPROFILE"] = tempfile.mkdtemp(prefix="home_dev_constat_")
if os.name == "nt": os.makedirs(os.path.join(os.environ["USERPROFILE"], "AppData", "Local"), exist_ok=True)      # Edge refuse de s'ouvrir sans ce dossier
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE)
import happy as j
import happy_dev as D
_OUVERT, D._ouvert_ici = D._ouvert_ici, lambda: True
import happy_dev_constat as G
import happy_dev_methode as M
import happy_dev_pieges as R
import happy_dev_points as P

print("=== 1) comparer sans IA")
print("à vérifier :", [G.a_verifier(x) for x in ("le thème Braise est vert, je le veux orange", "ajoute un thème Italie", "")])
VERT = "CHOSE: la couleur du thème Braise\nAUJOURD'HUI: vert\nIL VEUT: orange"
print(G.lire_dit(VERT), G.lire_dit(VERT.replace("\n", " / ")) == G.lire_dit(VERT), G.lire_dit(VERT.replace("vert", "RIEN")), G.lire_dit("je ne sais pas"))
CODE = ['T = {\n    "braise": "#ff6a3a",\n}\nMAX = 200\n']
def lu(ligne, vrai, dit=("la couleur", "vert", "orange")): return G.lire(f"CHEMIN: x\nLIGNE: {ligne}\nAUJOURD'HUI: {vrai}", dit, CODE)
print("déjà comme il veut :", lu('"braise": "#ff6a3a",', "orange"), "| il a raison :", lu('"braise": "#ff6a3a",', "vert"), "| autre chose :", lu('"braise": "#ff6a3a",', "bleu"), "| preuve inventée :", lu('couleur = "#00ff00"', "orange"), "| pas clair :", lu('"braise": "#ff6a3a",', "marche"), G.lire("bla", ("a", "b", "c"), CODE))
print("recopié à peu près :", lu("3| const MAX = 200;", "200 lignes", ("la taille", "50", "200")), "| il en veut plus :", lu("MAX = 200", "200", ("la taille", "200", "1000")))
print("couleurs :", [G.nom_couleur(c) for c in "#ff6a3a #1a0a05 #3aa0ff #b05cff #ff8ad8 #fff #e00 #2ecc71 #8b4513 #888888".split()], repr(G.couleurs("ajoute un bouton", CODE[0])), G.couleurs("il est vert", CODE[0]).split("\n")[-1])

print("\n=== 2) les traces de ce qu'on enlève")
print([G.enleves(x) for x in ("enlève les blagues, je m'en sers jamais", "supprime le bouton imprimer de la page courses", "ajoute les blagues", "vire-moi la météo")])
F = {"aide.py": "A = ['blague', 'note']\n", "blagues.py": "def blague(): pass\n", "main.py": "import blagues\nx = 1\n"}
print(G.traces("enlève les blagues", F.items()), "| un mot courant :", G.traces("enlève les blagues", {"a.py": "blague\n" * 20}.items()))

N = {"nova_aide.py": 'AIDE = {\n    "quel temps ?": "Donne la météo",\n    "stop": "Arrête",\n}\n', "nova_reglages.py": 'D = {\n    "module_meteo": True,\n}\n', "nova.py": 'M = ["nova_meteo", "nova_notes"]\n'}
L = G.traces("retire la météo", N.items()); print("avec ou sans accent :", [(n, k) for n, k, _ in L], "\n" + G.actions_traces(L, N))
print("vérification dépassée :", [G.depassee(e, "retire la météo") for e in ("ValueError : réglage inconnu : module_meteo (nova_reglages.py, ligne 27)", "ModuleNotFoundError : No module named 'nova_meteo'", "AssertionError : la météo répond encore", "KeyError : 'notes'")])
R2 = "la clé module_blagues a été supprimée des réglages, mais elle est encore lue"
print("regretter ce qu'il fait enlever :", G.regrette(R2, "enlève les blagues"), G.regrette(R2, "ajoute un thème"), G.regrette("l'aide parle encore des blagues", "enlève les blagues"))
print("\n=== 3) du début à la fin")
D.ias = lambda: [{"id": "a", "nom": "IA A"}, {"id": "b", "nom": "IA B"}]
CODEUR, VU, DIT = [], [], {}
def appeler(f, m):
    s = m[0]["content"]; genre = {P.LISTE: "liste", P.MANQUE: "manque", P.RELECTURE: "relire", M.EPREUVES_PY: "epreuves", M.EPREUVES_JS: "epreuves", M.JUGE: "juge", M.LECON: "lecon", R.RECHERCHE: "pieges", G.DIT: "dit", G.CONSTAT: "constat"}.get(s, "code")
    VU.append((genre, m[-1]["content"])); r = DIT.get(genre, "RIEN")
    return (CODEUR.pop(0) if CODEUR else "ACTION: fini C'est fini.") if genre == "code" else r.pop(0) if isinstance(r, list) else r
D._appeler = appeler
def fini(i):
    fin = time.time() + 120
    while time.time() < fin:
        if i not in D._travaux and D._charger(i)["etat"] in ("libre", "autorisation"): return D._charger(i)
        time.sleep(0.02)
    raise SystemExit("trop long")
def dire(i, texte): VU.clear(); r = D.regler("envoyer", {"id": i, "texte": texte}); assert r["ok"], r; return fini(i)
def projet(nom, fichiers):
    c = D.regler("nouveau_projet", nom)["chantier"]
    for n, t in fichiers.items():
        with open(os.path.join(c["projet"]["chemin"], n), "w", encoding="utf-8") as f: f.write(t)
    return c["id"]
def genres(): return [g for g, _ in VU]
def change(nom, a, b): return f"ACTION: remplacer {nom}\n<<<<<<< AVANT\n{a}\n=======\n{b}\n>>>>>>> APRES\n"
PAGE = {"index.html": '<p style="color:#ff6a3a">La Braise</p>\n'}
DEMANDE = "le titre Braise est vert, corrige-le pour qu'il soit orange"
DIT.update(liste="- Le titre Braise est orange", dit=VERT, constat='CHEMIN: la page\nLIGNE: <p style="color:#ff6a3a">La Braise</p>\nAUJOURD\'HUI: orange')
i = projet("Faux", PAGE); c = dire(i, DEMANDE); m = c["messages"][-1]
print(m["texte"], m["choix"], c["changements"], genres(), sep="\n")
lecteur = next(x for g, x in VU if g == "constat"); print("elle ne sait pas ce qu'il croit :", "vert" not in lecteur, "| elle sait lire la couleur :", "#ff6a3a = orange" in lecteur)
print("il est d'accord :", (c := dire(i, G.GARDER))["messages"][-1]["texte"], c["points"], genres())
k = projet("Insiste", PAGE); dire(k, DEMANDE); DIT.update(relire='1: OUI | color:#ff8800', liste="AUCUN"); CODEUR[:] = [change("index.html", "#ff6a3a", "#ff8800") + "ACTION: tester\nACTION: fini Plus orange."]
c = dire(k, G.QUAND_MEME); print("il insiste :", D._lire(c, "index.html").strip(), "| plus de question :", "dit" not in genres() and "constat" not in genres())

DIT.update(liste="- Le titre Braise est orange\n- Le titre dit Feu", relire="1: OUI | orange\n2: OUI | Feu</p>"); CODEUR[:] = [change("index.html", "Braise", "Feu") + "ACTION: tester\nACTION: fini Le titre dit Feu ; il était déjà orange."]
n = projet("Deux", PAGE); c = dire(n, DEMANDE + ", et il doit dire Feu"); print("autre chose à faire aussi :", D._lire(c, "index.html").strip(), "| il le sait :", any("L'AUTEUR SE TROMPE" in x for g, x in VU if g == "code"))
DIT.update(liste="- Le titre Braise est orange", constat="CHEMIN: la page\nLIGNE: <p style=\"color:#ff6a3a\">\nAUJOURD'HUI: vert", relire='1: OUI | color:#ff8800'); CODEUR[:] = [change("index.html", "#ff6a3a", "#ff8800") + "ACTION: tester\nACTION: fini Fait."]
v = projet("Vrai", PAGE); c = dire(v, DEMANDE); print("il a raison, le travail se fait :", list(c["changements"]), genres().count("constat"))

print("\n=== 4) une panne qui n'existe pas")
PY = {"courses.py": "def enlever(l, x):\n    return [y for y in l if y.lower() != x.lower()]\n"}
DIT.update(liste="- enlever ignore les majuscules", dit="CHOSE: enlever Lait avec une majuscule\nAUJOURD'HUI: ne marche pas\nIL VEUT: marche",
           epreuves="```python\ndef point_1_a():\n    from courses import enlever\n    assert enlever(['lait'], 'Lait') == []\n\ndef point_1_b():\n    from courses import enlever\n    assert enlever(['LAIT', 'pain'], 'lait') == ['pain']\n```")
w = projet("Panne", PY); D._charger(w)["tests_permis"] = True; c = dire(w, "enlever ça marche pas avec une majuscule"); print(c["messages"][-1]["texte"].split("\n")[1:2], c["changements"], genres())
x = projet("Vraie panne", {"courses.py": PY["courses.py"].replace("y.lower()", "y")}); D._charger(x)["tests_permis"] = True; DIT.update(relire="1: OUI | y.lower() != x.lower()")
CODEUR[:] = [change("courses.py", "if y !=", "if y.lower() !=") + "ACTION: tester\nACTION: fini Fait."]; c = dire(x, "enlever ça marche pas avec une majuscule")
print("une vraie panne se répare :", list(c["changements"]), "| les mêmes vérifications resservent :", genres().count("epreuves"))
y = projet("Sans accord", PY); CODEUR[:] = ["ACTION: question Que vois-tu ?"]; c = dire(y, "enlever ça marche pas avec une majuscule"); print("sans ton accord, rien n'est lancé :", "epreuves" not in genres(), c["messages"][-1]["texte"])

print("\n=== 5) enlever, vraiment")
DIT.update(liste="- Les blagues sont enlevées", relire="1: OUI | A = ['note']", dit="RIEN", epreuves="RIEN")
z = projet("Traces", {"index.html": "<p>note</p>\n<p>blague</p>\n<button>blague</button>\n<i>une blague</i>\n"})
CODEUR[:] = [change("index.html", "<p>blague</p>\n", "") + "ACTION: tester\nACTION: fini Fait.", change("index.html", "<button>blague</button>\n", "") + "ACTION: tester\nACTION: fini Fait.", change("index.html", "<i>une blague</i>\n", "") + "ACTION: tester\nACTION: fini Fait."]
DIT["relire"] = "1: OUI | <p>note</p>"; c = dire(z, "enlève les blagues, je m'en sers jamais"); print(repr(D._lire(c, "index.html")), "| rappelé :", len({x[-300:] for g, x in VU if g == "code" and "ENCORE DES TRACES" in x}))

THEMES = 'T = {\n    "prune": {"nom": "Prune", "teinte": "#b05cff"},\n}\n'
DIT.update(liste="- Prune s'appelle Violet", relire="1: OUI | Violet"); t = projet("Clé", {"themes.py": THEMES}); D._charger(t)["tests_permis"] = True
CODEUR[:] = [change("themes.py", '    "prune": {"nom": "Prune"', '    "violet": {"nom": "Violet"') + "ACTION: tester", "ACTION: fini Fait.", "ACTION: fini Fait."]
c = dire(t, "Prune doit s'appeler Violet"); print("le programme remet la clé :", D._lire(c, "themes.py").split("\n")[1].strip(), "|", c["messages"][-1]["texte"], "|", [e["verbe"] for e in c["messages"][-1]["etapes"]][-3:])
import happy_dev_pieges as PG
A = {"a.py": ('T = {\n    "prune": ["prune", "#b05cff", "clair"],\n}\nP = ("bleu", "prune")\n', 'T = {\n    "violet": ["violet", "#b05cff", "clair"],\n}\nP = ("bleu", "violet")\n')}
print("clé seulement, jamais le texte :", PG.remettre_cles(A), "| rien à remettre :", PG.remettre_cles({"a.py": ("x = 1\n", "x = 2\n")}), "| l'auteur parle du code :", bool(PG.CLE_VOULUE.search("renomme la clé prune")))
# relu et validé, puis l'IA s'égare sur les remarques : on rend le travail validé
t = projet("Égarée", {"themes.py": THEMES}); D._charger(t)["tests_permis"] = True
CODEUR[:] = [change("themes.py", '"nom": "Prune"', '"nom": "Violet"') + "ACTION: tester", "ACTION: fini Fait."] + ["ACTION: lire themes.py"] * 12
c = dire(t, "Prune doit s'appeler Violet"); print("égarée après coup :", D._lire(c, "themes.py").split("\n")[1].strip(), "|", c["messages"][-1]["texte"], "| reste", len(CODEUR) > 0)
print("\n=== 6) le bon changement, écrit de travers")
for t in ("ACTION: remplacer a.py (ligne 7) <<<<<<< AVANT\na\n=======\nb\n>>>>>>> APRES\nACTION: tester", "ACTION: remplacer a.py\n<<<<<<< AVANT\na\n======= APRES\nb\n>>>>>>> FIN\nACTION: tester",
          "ACTION: remplacer a.py\n<<<<<<< AVANT\na\n=======\n(ligne retirée)\n>>>>>>> APRES", "ACTION: remplacer a.py\n<<<<<<< AVANT\na\n=======\nb\nACTION: tester", "ACTION: remplacer a.py\n<<<<<<< AVANT\na\n=======\nb", "ACTION: supprimer a.py"):
    print(D.analyser(t)[1])
print(D.analyser("ACTION: remplacer a.py\n\n<<<<<<< AVANT\na\n>>>>>>> APRES\nb\n>>>>>>> FIN\nACTION: tester")[1])
SUP = "supprime les habitudes, j'en veux plus"
print("un point par fichier :", P.hors_sujet([f"Supprimer les habitudes dans {n}.py" for n in "abcdef"], SUP, [n + ".py" for n in "abcdef"]), "| bien trop de points :", P.hors_sujet([f"Le point {n}" for n in "abcdef"], SUP, []), "| normal :", P.hors_sujet(["Les habitudes ont disparu"], SUP, []))
U = M.lire_epreuves("```python\nimport unittest\nclass T(unittest.TestCase):\n    def setUp(self): self.x = 1\n    def test_point_1_a(self): self.assertEqual(self.x, 1)\n    def point_2_b(self): self.assertEqual(self.x, 2)\n```", "python", 2); ns = {"__name__": "v"}; exec(U["code"], ns); ns["point_1_a"]()
try: ns["point_2_b"]()
except AssertionError as e: print("vérifications écrites en « unittest » :", U["noms"], "|", e)
print("gonflé par l'IA :", P.hors_sujet(["Renommer le thème Prune en Violet partout (dans le code, les langues, l'interface)"], "le thème Prune doit s'appeler Violet maintenant, partout", []), P.hors_sujet(["Le thème Prune s'appelle Violet"], "le thème Prune doit s'appeler Violet maintenant, partout", []))
print(D.analyser("ACTION: remplacer a.py\n<<<<<<< AVANT\na\n<<<<<<< APRES\nb\n<<<<<<< FIN\nACTION: tester")[1])
print(P.lire_liste("- Les habitudes sont enlevées\n- RETIRER : les références ailleurs"))
t = projet("Bavard", {"nova.py": "a = 1\nb = 2\n"}); X = D._charger(t)
print("une explication après le nom du fichier :", [D._fichier_vise(X, a) for a in ("nova.py lignes 1-2 pour ajouter `'heure'` au dictionnaire", "nova.py pour voir", "nova.py 1-2", "nova.py (ligne 2)", "")],
      "|", D._agir(X, "remplacer", "nova.py lignes 1-2 pour changer 'a' en 3", [("a = 1", "a = 3")])[1], "|", D._agir(X, "lire", "nova.py ligne 2 pour vérifier", None)[1])
print("action en gras :", D.analyser("**ACTION: lire a.py 1-20**\n**ACTION: remplacer `b.py`**\n<<<<<<< AVANT\na\n=======\nb\n>>>>>>> APRES\nACTION: chercher *.py")[1])
print("verbes inventés :", [(v, a) for v, a, _ in D.analyser("ACTION: retirer la ligne météo dans nova.py\nACTION: modifier nova.py\n<<<<<<< AVANT\na\n=======\nb\n>>>>>>> APRES\nACTION: danser")[1]])
for a in ("la ligne b dans nova.py", "nova.py"):
    try: D._agir(X, "supprimer", a, None)
    except D.Refus as e: print("supprimer", a, "->", str(e).split("\n")[0][:90])
# l'IA prévenue n'enlève pas la trace : une autre essaie, sinon c'est dit
t = projet("Reste", {"nova.py": 'M = ["meteo", "notes"]\n', "meteo.py": "x = 1\n", "aide.py": 'A = {\n    "temps": "Donne la météo",\n}\n'}); D._charger(t)["tests_permis"] = True
DIT.update(liste="- La météo est retirée", relire="1: OUI | M")
CODEUR[:] = [change("nova.py", '"meteo", ', '') + "ACTION: tester"] + ["ACTION: fini Météo retirée."] * 8
c = dire(t, "retire la météo"); print("dit ce qui reste :", c["messages"][-1]["texte"], "|", [e["verbe"] for e in c["messages"][-1]["etapes"]])
H = 'm = re.match(r"(\\d+)h(\\d+)?", p)\n'
print("vérifié à moitié :", PG.bornes_voisines({"r.py": (H, H + "heure = int(m.group(1))\nif heure > 23: refuser()\n")}), "| les deux :", PG.bornes_voisines({"r.py": (H, H + "if heure > 23 or minute > 59: refuser()\n")}),
      "| sans rapport :", PG.bornes_voisines({"r.py": ("", "if len(nom) > 23: couper()\n")}))
V, T = ("le thème Braise", "vert", "orange"), ['"braise": {"accent": "#ff6a3a"}']
print("réponse à côté :", [G.lire(f"LIGNE: \"braise\": {{\"accent\": \"#ff6a3a\"}}\nAUJOURD'HUI: {x}", V, T) for x in ("ne marche pas", "défini", "vert", "orange")])
Q = "« minuteur 1 heure » il me répond « Dis-moi une durée. », ça devrait lancer le minuteur"; V1 = 'assert traiter("minuteur 1 heure") == "Lancé."'
print("le projet plante sur ta phrase, aucune IA ne peut l'écarter :", M.sure(V1, "KeyError : 'heure' (nova_minuteur.py, ligne 13 : …)", Q),
      "| les autres :", [M.sure(a, b, Q) for a, b in (("traiter('minuteur deux')", "KeyError : 'x'"), (V1, "KeyError : 'x' (verif_happy_dev.py, ligne 3 : …)"), (V1, "AssertionError : 'Fait' != 'Lancé.'"))])
print("défaut hors liste :", P.hors_liste("1: OUI | x = 1\n2: NON | le dictionnaire n'a pas la clé « heure » : ça plante", 1), P.hors_liste("1: NON | la date ne s'affiche pas du tout", 1))
W = {"disque.py": 'with open(nom, encoding="ascii") as f:\n', "notes.py": "x = 1\n"}
print("ce qu'une autre lecture a vu :", G.indice("CHEMIN: la note est écrite en UTF-8 mais relue en ASCII\nLIGNE: with open(nom, encoding=\"ascii\") as f:\nAUJOURD'HUI: ne marche pas", W.items()).split("\n")[1:], "| ligne inventée :", [G.indice("CHEMIN: la note est écrite en UTF-8 mais relue en ASCII\nLIGNE: rien de tel ici", W.items())])
try: D._agir(X, "remplacer", "nova.py", [("b = 2", "b = 2")])
except D.Refus as e: print("blocs identiques :", str(e)[:60])
print("réponse en code de couleur :", G.lire("LIGNE: \"braise\": {\"accent\": \"#ff6a3a\"}\nAUJOURD'HUI: #ff6a3a", V, T))
A2 = {"t.py": ('T = {\n    "prune": {"nom": "Prune"},\n}\n', 'T = {\n    "prune": {"nom": "Violet"},\n}\n'), "s.py": ('P = ("bleu", "prune")\n', 'P = ("bleu", "violet")\n')}
print("liste de noms permis décalée :", PG.remettre_cles(A2))
S1 = 'if cle == "volume" and valeur > 100:\n    return "volume entre 0 et 100"\nx = "durée de 100 pas"\n'
print("message périmé :", PG.perimes({"s.py": (S1, S1.replace("> 100", "> 150"))}), "| déjà corrigé :", PG.perimes({"s.py": (S1, S1.replace("> 100", "> 150").replace("et 100", "et 150"))}))
L2 = [("t.py", A2["t.py"][1]), ("langues/en.json", '{"Prune": "Plum", "Bleu": "Blue"}'), ("langues/es.json", '{"Prune": "Ciruela"}')]
print("nom d'un mot à traduire :", PG.sans_traduction({"t.py": A2["t.py"]}, L2), "| « la clé reste prune » :", PG.cle_normale("la clé du dictionnaire reste \"prune\" au lieu de \"violet\"", A2, "Prune doit s'appeler Violet"), PG.cle_normale("la clé \"prune\" reste", A2, "change la clé prune"))
print("\n=== 7) ton exemple exact, essayé sans IA")
import happy_dev_exemple as X
for d in (Q, "« stop » doit dire « Minuteur arrêté. », ou « Aucun minuteur. » s'il n'y en a pas", "je veux que « mes notes » affiche « - pain (30/12) »", "quand il dit « C'est noté. » c'est moche", "le volume doit monter à 150"): print(X.lire(d))
MIN = 'import re\ndef duree(texte):\n    m = re.search(r"(\\d+) (minutes|heures)", texte)\n    return int(m.group(1)) * {"minutes": 60, "heures": 3600}[m.group(2)] if m else None\ndef repondre(phrase):\n    if not phrase.startswith("minuteur"):\n        return "Je n\'ai pas compris."\n    return "Minuteur lancé." if duree(phrase) else "Dis-moi une durée."\n'
print("qui reçoit une phrase :", X.fonctions([("min.py", MIN), ("tests/t.py", MIN), ("a.py", "def f(chemin): pass\ndef g(texte, autre): pass\n")]))
DIT.update(liste="- Le minuteur accepte 1 heure", relire="1: OUI | m = re.search", dit="CHOSE: le minuteur\nAUJOURD'HUI: ne se lance pas\nIL VEUT: se lance", juger="point_1_ton_exemple: VERIFICATION | elle se trompe", epreuves="RIEN")
t = projet("Exemple", {"min.py": MIN}); D._charger(t)["tests_permis"] = True
CODEUR[:] = [change("min.py", "minutes|heures)", "minutes?|heures?)") + "ACTION: tester\nACTION: fini Fait.", change("min.py", '"heures": 3600}', '"heures": 3600, "heure": 3600, "minute": 60}') + "ACTION: tester\nACTION: fini Fait."] + ["ACTION: fini Fait."] * 4
c = dire(t, Q); print([(e["verbe"], e["texte"], e.get("detail", "")[:110]) for e in c["messages"][-1]["etapes"] if e["verbe"] in ("verifier", "constater")], "|", c["messages"][-1]["texte"], "|", [p["etat"] for p in c["points"]])
t = projet("Marche", {"min.py": MIN}); D._charger(t)["tests_permis"] = True
c = dire(t, "« minuteur 5 minutes » il me répond « Dis-moi une durée. », corrige"); print("déjà bon :", c["messages"][-1]["texte"].split("\n")[1], "| modifié :", bool(c["changements"]))
R3 = lambda *l: [{"erreur": "AssertionError : " + json.dumps(x) + "@@"} for x in l]
import json
print("première citation déjà une réponse :", X.lire("quand je note un truc il doit dire « Note ajoutée. » au lieu de « C'est noté. »"), "| au lieu de :", X.lire("« aide » doit afficher « Voici. » au lieu de « Rien. »"))
S2 = X.lire("quand je dis « stop » ça doit répondre « Arrêté. »"); print("celle qui répète la phrase n'est pas la bonne :", X.conclure(S2, [("nova", "repondre"), ("langue", "dire")], R3(["Pas compris.", "Pas compris."], ["stop", "zqx"])))
print("points de méthode écartés :", P.hors_sujet(["« stop » arrête les minuteurs", "Vérifier que nova_disque.py garde les minuteurs pour « stop »", "Intégrer « stop » dans le module"], "quand je dis « stop » ça doit arrêter les minuteurs et répondre", ["nova_disque.py"]))
print("\n=== 8) un fichier vidé, une fonction perdue, le même message ailleurs")
t = projet("Vide", {"nova.py": "a = 1\nb = 2\n"}); X9 = D._charger(t)
C1 = "ACTION: remplacer n.py\n<<<<<<< AVANT\na = 1\nb = 2\n>>>>>>> APRES\nACTION: tester\n<<<<<<< CONTENU\na = 1\nb = 3\n>>>>>>> FIN\nACTION: tester\nACTION: fini Fait."
print("nouveau code rangé sous « tester » :", D._lire_reponse(C1)[1])
try: D._agir(X9, "remplacer", "nova.py", [(D._lire(X9, "nova.py").strip("\n"), "")])
except D.Refus as e: print("fichier vidé :", str(e).split("\n")[0])
M1 = "def toutes(): pass\ndef traiter(p): pass\n"
F1 = [("nova.py", 'MODULES = ["n_notes", "n_a", "n_b"]\nfor m in MODULES: importlib.import_module(m).traiter(p)\n'), ("n_a.py", "def traiter(p): pass\n"), ("n_b.py", "def traiter(p): pass\n")]
print("fonction perdue :", PG.disparues({"n_notes.py": (M1, "def toutes(): pass\n")}, F1 + [("n_notes.py", "def toutes(): pass\n")]), "| module retiré aussi :", PG.disparues({"n_notes.py": (M1, "")}, F1[1:] + [("n_notes.py", "")]),
      "| importée :", PG.disparues({"n_notes.py": (M1, "def traiter(p): pass\n")}, [("x.py", "from n_notes import toutes\n")]), "| page :", PG.disparues({"w.js": ("function a() {}\nfunction b() { a() }\n", "function b() { a() }\n")}, [("w.js", "function b() { a() }\n")]))
N1 = "quand j'ajoute une note, il doit dire « Note ajoutée. » au lieu de « C'est noté. »"
print("même message ailleurs :", [PG.autre_usage(("r.py", 3, "return \"C'est noté.\"", "C'est noté."), d, {"n.py": 1}) for d in (N1, N1 + " partout", "« C'est noté. » devient « Note ajoutée. »")], "| clé de traduction :",
      [PG.traduction(x) for x in (("langues/en.json", 5, "\"C'est noté.\": \"Noted.\",", "C'est noté."), ("aide.py", 5, "\"C'est noté.\": 1", "C'est noté."))])
print("aucune erreur :", [P.lire_verdict("1: OUI | x\nERREUR: " + x, 1)[1] for x in ("Aucune, le code est valide.", "Rien à signaler", "la page plante au départ")])
print("un repère de travers :", D._lire_reponse(C1.replace("ACTION: tester\n<<<", "<<<"))[1][0])
RX = 'm = re.search(r"(\\d+) (secondes|minutes|heures)", t)\n'
print("singulier d'un seul mot :", [PG.singuliers({"m.py": (RX, RX.replace("secondes|minutes|heures", x))}) for x in ("secondes|minutes|heure|heures", "secondes|minutes|heures?", "secondes?|minutes?|heures?", "secondes|minutes|heures|jours")])
N2 = '"""Les notes de Nova."""\n' + M1
print("copie d'un fichier :", [PG.copie_de("neuf.py", x, [("notes.py", N2), ("b.py", "def z(): pass\n")]) for x in (N2 + "import x\n", '"""Autre chose ici."""\n' + M1, '"""Les notes de Nova."""\ndef traiter(p): pass\n')])
print("jamais appelé :", [PG.jamais_appeles({"n_jeu.py": ("", "def traiter(p): pass\n")}, F1 + [("n_jeu.py", "")] + x) for x in ([], [("r.py", 'M = ["n_jeu"]')])], PG.jamais_appeles({"seul.py": ("", "x = 1")}, [("seul.py", "x = 1")]))
print("\n=== 9) ce qui dépend de ce qui est déjà enregistré : la forme de ton exemple")
LISTE = '"""« note : du pain » et « mes notes »."""\nnotes = []\ndef repondre(phrase):\n    if phrase.startswith("note :"):\n        notes.append(phrase[6:].strip())\n        return "Fait."\n    if phrase == "mes notes":\n        return "\\n".join("- " + n for n in notes) or "Rien."\n    return "Pas compris."\n'
DN = "je veux que « mes notes » affiche « - pain (30/12) »"
XN = X.lire(DN); ON = X.fonctions([("n.py", LISTE)]); PN = X.phrases([("n.py", LISTE)], XN["dite"])
print(PN, "| genre :", X.lire("ajoute « mes rappels » pour voir ma liste, genre « - pain à 18:30 »")["voulu"], X.lire("un truc avec un accent, genre « note : café », après « mes notes » dit rien"), "| bouton :", X.lire("le bouton « Tout effacer » doit écrire « Sûr ? »"))
import happy_essais as E, shutil
def joue(texte, ep):
    d = tempfile.mkdtemp(); E.ecrire_copie({"n.py": texte.encode()}, d); r = M.lancer_python(sys.executable, d, ep); shutil.rmtree(d, ignore_errors=True); return r
VN = X.conclure(XN, ON, joue(LISTE, X.recherche(XN, ON))); nom, code = X.verification(XN, VN, 1, PN)
for t in (LISTE, LISTE.replace('"- " + n', '"- [ ] " + n + " (05/01)"'), LISTE.replace('"- " + n', '"- " + n + " (05/01)"'), LISTE.replace('"mes notes"', '"mes note"')):
    print([(r["ok"], r["erreur"][:150]) for r in joue(t, {"genre": "python", "code": code, "noms": [nom]})])
t = projet("Salutation", {"nova.py": LISTE, "index.html": "<p id=r></p><script src=r.js></script>", "r.js": "function rep(p) { return 'Pas compris.'; }\n"}); D._charger(t)["tests_permis"] = True
CODEUR[:] = [change("r.js", "'Pas compris.'", "'Salut toi !'") + "ACTION: tester\nACTION: fini Fait.", change("nova.py", 'return "Pas compris."', 'return "Salut toi !" if phrase == "salut" else "Pas compris."') + "ACTION: tester\nACTION: fini Fait."] + ["ACTION: fini Fait."] * 4
DIT.update(liste="- « salut » répond « Salut toi ! »", relire="1: OUI | Salut toi !", dit="RIEN", epreuves="RIEN")
c = dire(t, "quand je lui dis « salut » il doit répondre « Salut toi ! »"); print("seule la page changée :", sorted(c["changements"]), [e.get("detail", "")[:140] for e in c["messages"][-1]["etapes"] if e["verbe"] == "verifier"])
print("\n=== 10) ce que tu as déjà enregistré")
GARDE = LISTE.replace("notes = []\n", "import json, os\ndef lire():\n    return json.load(open('n.json')) if os.path.exists('n.json') else []\n").replace("notes.append(phrase[6:].strip())", "json.dump(lire() + [phrase[6:].strip()], open('n.json', 'w'))").replace("for n in notes", "for n in lire()")
NEUVE = GARDE.replace("[phrase[6:].strip()]", '[{"t": phrase[6:].strip(), "j": "05/01"}]').replace('"- " + n for', '"- " + n["t"] + " (" + n["j"] + ")" for')
LES2 = NEUVE.replace('"- " + n["t"] + " (" + n["j"] + ")" for', '"- " + (n if isinstance(n, str) else n["t"] + " (" + n["j"] + ")") for')
def deja(t):
    d = tempfile.mkdtemp(); E.ecrire_copie({"n.py": t.encode(), "_avant/n.py": (LISTE if t == LISTE else GARDE).encode()}, d); r = M.lancer_python(sys.executable, d, X.deja(ON[0], PN + ['mes notes'])); shutil.rmtree(d, ignore_errors=True); return [(x["ok"], x["erreur"][:130]) for x in r]
for t in (LISTE, GARDE, NEUVE, LES2, GARDE.replace("n.json", "m.json")): print(deja(t))
t = projet("Anciennes", {"n.py": GARDE}); D._charger(t)["tests_permis"] = True
CODEUR[:] = [change("n.py", GARDE.strip("\n"), NEUVE.strip("\n")) + "ACTION: tester\nACTION: fini Fait.", change("n.py", NEUVE.strip("\n"), LES2.strip("\n")) + "ACTION: tester\nACTION: fini Fait."] + ["ACTION: fini Fait."] * 4
DIT.update(liste="- « mes notes » affiche la date", relire="1: OUI | n[\"j\"]", dit="RIEN", epreuves="RIEN")
c = dire(t, "je veux que « mes notes » affiche « - pain (30/12) »"); print("corrigé :", "isinstance" in D._lire(c, "n.py"), [e.get("detail", "")[:110] for e in c["messages"][-1]["etapes"] if e["verbe"] == "verifier"])
print("\n=== 11) ne rien voler aux autres, et ne pas changer un orange pour un orange")
STOP = 'import re\n"""« stop la musique », « mets du jazz », « note : du pain »"""\nm = []\ndef repondre(phrase):\n    """« mets du jazz » et « stop la musique »."""\n    if phrase == "mets du jazz":\n        return "Je mets jazz."\n    if phrase == "stop la musique":\n        return "Musique arrêtée."\n    return "Pas compris."\n'
def autres(t, dite="stop", d="quand je dis « stop » réponds « Rien. »"):
    f = [("n.py", STOP)]; dd = tempfile.mkdtemp(); E.ecrire_copie({"n.py": t.encode(), "_avant/n.py": STOP.encode()}, dd)
    r = M.lancer_python(sys.executable, dd, X.deja(X.fonctions(f)[0], X.phrases(f, ""), X.phrases(f, "", True), dite, d)); shutil.rmtree(dd, ignore_errors=True); return [(x["ok"], x["erreur"][:170]) for x in r]
for t in ('phrase.startswith("stop")', 'phrase == "stop"'): print(autres(STOP.replace('    if phrase == "mets', f'    if {t}:\n        return "Rien."\n    if phrase == "mets')))
print(autres(STOP.replace('"mets du jazz":', '"jazz":')))
TH = ['T = {\n  "braise": {"nom": "Braise", "accent": "#ff6a3a", "fond": "#1a0a05"},\n  "prune": {"nom": "Prune", "accent": "#b05cff"},\n}']
print("déjà orange, sans IA :", [G.couleur_vue(x, TH) for x in (("la couleur du thème Braise", "vert", "orange"), ("la couleur du thème Prune", "violet", "vert"), ("la couleur du thème Lagon", "vert", "orange"))])
A3 = {**A2, "langues/en.json": ('{"Prune": "Plum"}', '{"Prune": "Plum", "Violet": "Purple"}')}
print("la clé reste prune, traduction gardée :", PG.cle_normale('la clé du dictionnaire reste "prune" au lieu de "violet"', {k: (a, b.replace('"violet"', '"prune"')) for k, (a, b) in A3.items()}, "Prune doit s'appeler Violet"))
L4 = [("n_a.py", 'return "Fait !"'), ("n_b.py", 'return "Rien."'), ("langues/en.json", '{"Fait !": "Done!", "Rien.": "Nothing."}'), ("langues/es.json", '{"Fait !": "Hecho", "Rien.": "Nada"}')]
NV = '"""Les saluts du matin."""\ndef traiter(p):\n    """Répond à un salut."""\n    return "Bonjour à toi !"\n'
print("module tout neuf :", PG.sans_traduction({"n_c.py": ("", NV)}, L4 + [("n_c.py", NV)]), PG.sans_traduction({"seul.py": ("", NV)}, L4))
print("\n=== 12) ta phrase ne marche toujours pas : jamais annoncé fini")
t = projet("Jamais", {"n.py": LISTE}); D._charger(t)["tests_permis"] = True
CODEUR[:] = [change("n.py", 'return "Pas compris."', 'x = 1\n    return "Pas compris."') + "ACTION: tester\nACTION: fini Tout marche."] + ["ACTION: tester\nACTION: fini Tout marche."] * 60
DIT.update(liste="- « salut » répond « Salut toi ! »", relire="1: OUI | x = 1", dit="RIEN", epreuves="```python\ndef point_1_a():\n    assert False\n```", juger="point_1_ton_exemple: VERIFICATION | elle se trompe")
c = dire(t, "quand je lui dis « salut » il doit répondre « Salut toi ! »"); m = c["messages"][-1]
print(m["texte"][:90], "|", m.get("choix"), "|", [p["etat"] for p in c["points"]], "| vérifications écrites par une IA :", genres().count("epreuves"), "|", m.get("detail", "")[:150])
MELE = GARDE.replace("lire() or", "lire() or").replace("if os.path.exists('n.json') else []", "[::-1] if os.path.exists('n.json') else []"); print("liste qui se mélange :", MELE != GARDE, deja(MELE), "| rangée à l'affichage :", deja(GARDE.replace("for n in lire()", "for n in lire()[::-1]")))
XH = X.lire("quand je demande « quelle heure » il doit me la donner, genre « Il est 18:30. »"); print("la phrase, chiffres à part :", [[r["ok"] for r in joue(LISTE.replace('return "Pas compris."', f'return "{t}" if phrase == "quelle heure" else "Pas compris."'), dict(zip(("code", "noms", "genre"), (lambda v: (v[1], [v[0]], "python"))(X.verification(XH, X.conclure(XH, ON, joue(LISTE, X.recherche(XH, ON))), 1, PN)))))] for t in ("Il est 7:05.", "18:30")])
print("non sans reproche :", P.lire_verdict("1: NON | Aucune erreur, tout est là", 1), P.hors_liste("1: OUI | x = 1\n2: NON | Aucun point manquant ou faux sur ce point", 1))
os._exit(0)
