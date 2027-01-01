import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# HAPPY-DEV, connaître le projet : la carte, les fichiers ouverts, le guide, le plan, les questions, le déblocage, les recettes. Les IA sont jouées d'avance.
import glob, os, re, sys, tempfile, time
MAISON = os.environ["HOME"] = os.environ["USERPROFILE"] = tempfile.mkdtemp(prefix="home_dev_savoir_")
if os.name == "nt": os.makedirs(os.path.join(os.environ["USERPROFILE"], "AppData", "Local"), exist_ok=True)      # Edge refuse de s'ouvrir sans ce dossier
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE)
import happy as j
import happy_dev as D
_OUVERT, D._ouvert_ici = D._ouvert_ici, lambda: True
import happy_dev_methode as M
import happy_dev_points as P
import happy_dev_savoir as S

print("=== 1) il se connaît")
lire = lambda n: open(os.path.join(RACINE, *n.split("/")), encoding="utf-8", errors="replace").read()
print(S.role("a.py", '"""\nH.A.P.P.Y. 6.0 -- LES NOTES\n====\nTexte\n"""\n'), "|", S.role("b.js", "// H.A.P.P.Y. — la page.\nconst a = 1;"), "|", S.role("c.html", "<title>Ma page</title>"), "|", repr(S.role("d.py", "x = 1\n")), "|", S.role("e.css", "/* Les couleurs */"))
h = {"changements": {}, "id": "0" * 10, "projet": {"id": "happy", "nom": "HAPPY", "chemin": RACINE, "happy": True}}
r = D._carte_roles(h); modules = [n for n in r if re.fullmatch(r"happy_\w+\.py", n)]
print("presque tous les modules disent leur rôle :", sum(bool(r[n]) for n in modules) > 0.9 * len(modules), "| les réponses de l'examen n'y sont pas :", not any("sujets" in n for n in r), "| elle tient :", len(S.carte(r, 24_000)) <= 24_000)
petite = S.carte({"a.py": "le premier rôle", "b.py": "le second rôle", "c.py": ""}, 34, ["b.py"]); print(petite.split("\n"))

print("\n=== 2) le guide dit vrai")
cites = sorted(set(re.findall(r"\b(?:web/[\w./-]+\.(?:json|js|html)\b|happy\w*\.py|HappyWeb\.spec|build_web\.bat)", " ".join(t for _, t in S.GUIDE_HAPPY))) - {"happy_nom.py"})
print("fichiers cités qui n'existent pas :", [n for n in cites if not os.path.exists(os.path.join(RACINE, *n.split("/")))], len(cites) > 20)
palette, serveur = lire("web/palette.js"), lire("happy_serveur.py")
print("noms cités :", [x for x in ("deriver", "versionClaire", "fondSombre", "NOUVEAUX") if x not in palette], palette.count("...deriver(") == 3, "THEMES_PRETS" in serveur, "INTERCEPTEURS_QUESTION" in lire("happy.py"), "rg-couleurs" in lire("web/index.html"), "rg-pli" in lire("web/index.html"))
print(S.guide("fais moi un thème tricolore")[:60], "|", len(S.guide("bonjour").split("\n")))

print("\n=== 3) les fichiers ouverts, et qui s'en sert")
F = {"themes.py": 'THEMES = {"nuit": 1}\ndef css(cle):\n    return cle\n', "page.py": "import themes\nprint(themes.css('nuit'))\n", "autre.py": "x = 1\n"}
d = S.dossier(["themes.py"], {}, F.get, list(F.items()), 5000); print(d.split("\n")[1], "|", [l for l in d.split("\n") if l.startswith("page.py")], "autre.py" in d)
long = "\n".join(f"ligne {k}" for k in range(1, 900)); m = S.montrer("long.py", long, [500], 1500); print("passages :", "500| ligne 500" in m, "1| ligne 1" in m.split("\n"), len(m) < 1700)
print(S.lire_ouvrir("- un point\nOUVRIR: `themes.py`, page.py, invente.py", F), S.lire_ouvrir("rien", F))

print("\n=== 4) lire ce qu'il écrit")
print(repr(S.lire_plan("Voilà.\nPLAN:\n- Aujourd'hui : themes.py garde tout\n- Je change : themes.py\n")), repr(S.lire_plan("Mon plan est simple.")))
print(S.lire_question("Quelle couleur ? | Rouge | Bleu"), S.lire_question("On garde ?"), S.lire_question("Laquelle ?\n- Rouge\n- Bleu"))
print(S.lire_diagnostic("CAUSE : deux places\nMÉTHODE : en ajouter une\nQUESTION : NON"), S.lire_diagnostic("CAUSE : x\nQUESTION : Tu veux garder les deux ?")[1])

print([len(P.couleurs(t)) for t in ("un thème tricolore rouge-jaune-blanc", "le bouton en rouge", "vert, blanc et rouge", "du bleu et des boutons verts")], P.couleurs("rouge et blanc")[1])
print(M.sans_invention({"genre": "python", "code": "def point_1_a():\n    assert c == '#ff0000'\ndef point_1_b():\n    assert c", "noms": ["point_1_a", "point_1_b"]}, "en rouge")["noms"])

print("\n=== 5) les recettes")
R = S.ajouter_recette([], S.nouvelle_recette("un thème de couleur bleu blanc rouge", ["Thème bleu blanc rouge"], "### themes.py\n+ bbr", 1.0))
print(bool(S.choisir_recette(R, "fais moi un thème vert blanc rouge")), S.choisir_recette(R, "la météo de demain à Paris"), R[0]["fichiers"], len(S.ajouter_recette(R, R[0])))

print("\n=== 6) un chantier sur un grand projet")
CODE, VU, DIAG, RELUS = [], [], ["CAUSE : il manque une place\nMÉTHODE : ajoute-la\nQUESTION : NON"], []
D.ias = lambda: [{"id": "a", "nom": "IA A"}, {"id": "b", "nom": "IA B"}]
def appeler(f, m):
    s = m[0]["content"]; genre = {P.LISTE: "liste", P.MANQUE: "manque", P.RELECTURE: "relire", M.EPREUVES_PY: "epreuves", M.JUGE: "juge", M.LECON: "lecon", S.DIAGNOSTIC: "diagnostic", D._pieges().RECHERCHE: "pieges"}.get(s, "code")
    VU.append((genre, s, m[-1]["content"]))
    if genre == "code": return CODE.pop(0) if CODE else "ACTION: fini Voilà."
    return {"liste": "- Le thème soleil\nOUVRIR: themes.py", "relire": RELUS.pop(0) if RELUS else '1: OUI | "soleil": 2', "diagnostic": DIAG[0]}.get(genre, "RIEN")
D._appeler = appeler
def fini(i):
    fin = time.time() + 120
    while time.time() < fin:
        if i not in D._travaux and D._charger(i)["etat"] in ("libre", "autorisation"): return D._charger(i)
        time.sleep(0.02)
    raise SystemExit("trop long")
def chantier(nom, demande="ajoute le thème soleil"):
    c = D.regler("nouveau_projet", nom)["chantier"]
    for n, t in F.items():
        with open(os.path.join(c["projet"]["chemin"], n), "w", encoding="utf-8") as f: f.write(t)
    D._charger(c["id"]).update(grand=True, sans_epreuves=True); VU.clear(); D.regler("envoyer", {"id": c["id"], "texte": demande}); return fini(c["id"])
change = 'ACTION: remplacer themes.py\n<<<<<<< AVANT\nTHEMES = {"nuit": 1}\n=======\nTHEMES = {"nuit": 1, "soleil": 2}\n>>>>>>> APRES\nACTION: tester'
PLAN = "PLAN:\n- Aujourd'hui : THEMES dans themes.py garde les thèmes, page.py les lit\n- Je change : themes.py\n"
etapes = lambda c: [e["verbe"] for m in c["messages"] for e in m.get("etapes", [])]
CODE[:] = [change, PLAN + change]; c = chantier("Grand"); code = [x for x in VU if x[0] == "code"]
print(etapes(c), "| carte et fichiers donnés :", "FICHIERS OUVERTS" in code[0][1], "=== page.py" in code[0][1], "| plan demandé :", "PLAN:" in code[0][2], "| sans plan, rien n'est modifié :", "PAS ENCORE FAIT" in code[1][2], "| rappelé ensuite :", c["plan"][:12])
D.regler("appliquer", {"id": c["id"], "forcer": True}); r = D._recettes(c["projet"]["id"]); print("recette gardée :", [(x["demande"], x["fichiers"]) for x in r], "| le projet :", open(os.path.join(c["projet"]["chemin"], "themes.py")).read().split("\n")[0])
VU.clear(); CODE[:] = ["Avec un seul mot."]; D.regler("envoyer", {"id": c["id"], "texte": "ajoute le thème lune"}); fini(c["id"]); print("proposée la fois d'après :", any("UN TRAVAIL DÉJÀ RÉUSSI" in x[1] for x in VU if x[0] == "code"))

print("\n=== 7) il bloque : il cherche pourquoi, puis il demande")
CODE[:] = [PLAN + "ACTION: lister *.py"] + ["ACTION: lister *.py"] * 100; c = chantier("Bloqué"); m = c["messages"][-1]
print("cause cherchée :", etapes(c).count("chercher_cause"), "| donnée à celui qui code :", any("il manque une place" in x[2] for x in VU if x[0] == "code"), "|", m["texte"], m["choix"], "|", m["detail"])
CODE[:] = []; D.regler("envoyer", {"id": c["id"], "texte": D.LAISSER}); c = fini(c["id"]); print("point laissé :", c["points"])
CODE[:] = ["ACTION: question Plutôt clair ou sombre ? | Clair | Sombre"]; c = chantier("Question"); m = c["messages"][-1]; print(m["texte"], m["choix"], c["changements"])
CODE[:] = ["ACTION: question On y va ?"]; c = chantier("Couleurs", "le thème soleil en rouge-jaune-blanc"); print("un point par couleur :", len(c["points"]))
