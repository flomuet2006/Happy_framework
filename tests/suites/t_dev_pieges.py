import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# HAPPY-DEV, quand le travail a l'air fini : l'ancienne valeur restée ailleurs, le texte sans traduction, une IA qui cherche un piège, une
# seule fois et sans rien retenir. Et une vérification qui se trompe ne le fait plus tourner en rond. Les IA sont jouées d'avance.
import os, sys, tempfile, time
os.environ["HOME"] = os.environ["USERPROFILE"] = tempfile.mkdtemp(prefix="home_dev_pieges_")
if os.name == "nt": os.makedirs(os.path.join(os.environ["USERPROFILE"], "AppData", "Local"), exist_ok=True)      # Edge refuse de s'ouvrir sans ce dossier
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE)
import happy as j
import happy_dev as D
_OUVERT, D._ouvert_ici = D._ouvert_ici, lambda: True
import happy_dev_methode as M
import happy_dev_pieges as G
import happy_dev_points as P

print("=== 1) lire les remarques")
print(G.lire("Voici :\n- **« stop » coupe aussi la musique** (musique.py : ligne 8)\n2. Les anciennes notes ne s'affichent plus (notes.py)\n- court\n- Les anciennes notes ne s'affichent plus (notes.py)"))
print(G.lire("RIEN"), G.lire("- rien à signaler dans ce projet"), G.lire(""), len(G.lire("\n".join(f"- le problème numéro {k} arrive quand on clique" for k in range(9)))))
print("déjà demandé :", G.lire("- Il faut que le volume puisse monter jusqu'à 150 (index.html : max=100)\n- Le message d'erreur dit encore 100 (serveur.py)", ["Le volume doit pouvoir monter jusqu'à 150"]))
DEM = "quand je dis « stop » ça doit arrêter les minuteurs et répondre « Minuteur arrêté. »"
print("ajouté par l'IA :", P.hors_sujet(["Dire « stop » arrête les minuteurs", "Modifier `musique.py` pour que « mets du jazz » marche", "Modifier nova.py pour relier le tout", "La réponse est claire"], DEM, ["musique.py", "nova.py"]), P.hors_sujet(["Changer nova.py"], DEM, ["nova.py"]))

print("\n=== 2) l'ancienne valeur restée ailleurs")
AVANT = {"serveur.py": 'def volume(v):\n    return 0 <= v <= 100\n', "page.html": '<input id="volume" type="range" min="0" max="100">\n', "prix.py": "PORT = 100\n", "notes.py": 'def noter():\n    return "C\'est noté."\n',
         "rappels.py": 'def rappeler():\n    return "C\'est noté."\n', "couleur.py": 'C = "#100100"\n'}
def ailleurs(change): return G.restes({n: (AVANT[n], t) for n, t in change.items()}, {**AVANT, **change}.items())
print("la même limite :", ailleurs({"serveur.py": AVANT["serveur.py"].replace("100", "150")}))
print("la même phrase :", ailleurs({"notes.py": AVANT["notes.py"].replace("C'est noté.", "Note ajoutée.")}))
print("rien de remplacé :", ailleurs({"serveur.py": AVANT["serveur.py"] + "\n\nX = 1\n"}), "| nouveau fichier :", G.restes({"n.py": ("", "x = 100\n")}, AVANT.items()))

L = {"langues/en.json": '{"C\'est noté.": "Noted.", "Aucune note.": "No notes."}', "notes.py": AVANT["notes.py"]}
def langue(apres): return G.sans_traduction({"notes.py": (L["notes.py"], apres)}, {**L, "notes.py": apres}.items())
print("texte sans traduction :", langue(L["notes.py"].replace("C'est noté.", "Note ajoutée.")), "| déjà traduit :", langue(L["notes.py"].replace("C'est noté.", "Aucune note.")), "| un nom de clé :", langue(L["notes.py"] + "K = 'cle_interne'\n"))

K = 'T = {\n    "prune": {"nom": "Prune", "teinte": "#b05cff"},\n}\n'
print("clé renommée :", G.cles_renommees({"t.py": (K, K.replace("prune", "violet").replace("Prune", "Violet"))}), "| seulement le nom :", G.cles_renommees({"t.py": (K, K.replace("Prune", "Violet"))}), "| une autre ligne :", G.cles_renommees({"t.py": (K, K.replace('"prune": {"nom": "Prune", "teinte": "#b05cff"}', '"x": 12'))}))

print("\n=== 3) du début à la fin")
D.ias = lambda: [{"id": "a", "nom": "IA A"}, {"id": "b", "nom": "IA B"}]
CODE, VU, DIT = [], [], {}
def appeler(f, m):
    s = m[0]["content"]; genre = {P.LISTE: "liste", P.MANQUE: "manque", P.RELECTURE: "relire", M.EPREUVES_PY: "epreuves", M.EPREUVES_JS: "epreuves", M.JUGE: "juge", M.LECON: "lecon", D._savoir().DIAGNOSTIC: "diagnostic", G.RECHERCHE: "pieges", G.TRADUIRE: "traduire"}.get(s, "code")
    VU.append((f, genre, m[-1]["content"])); r = DIT.get(genre, "RIEN")
    return (CODE.pop(0) if CODE else "ACTION: fini C'est fini.") if genre == "code" else r.pop(0) if isinstance(r, list) else r
D._appeler = appeler
def fini(i):
    fin = time.time() + 120                                     # un vrai blocage se voit encore ; un PC chargé met parfois plus de 15 s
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
def etats(c): return [(p["etat"], p["texte"]) for p in c["points"]]
PAGE = '<input id="volume" max="100">\n<p id="dit">sur 100</p>\n'
def change(a, b): return f"ACTION: remplacer index.html\n<<<<<<< AVANT\n{a}\n=======\n{b}\n>>>>>>> APRES\n"
i = projet("Volume", {"index.html": PAGE})
DIT.update(liste="- Le volume monte à 150", pieges="- Un volume de 151 est accepté (index.html : rien ne le refuse)", relire="1: OUI | <input id=\"volume\" max=\"150\">")
CODE[:] = [change('max="100"', 'max="150"') + "ACTION: tester\nACTION: fini Fait.", change("sur 100", "sur 150") + "ACTION: tester\nACTION: fini Fait."]
c = dire(i, "le volume doit monter à 150"); print(etats(c), "|", c["messages"][-1]["texte"], "|", D._lire(c, "index.html").split("\n")[1])
print("qui fait quoi :", [(f, g) for f, g, _ in VU])
codeurs = [x for _, g, x in VU if g == "code"]
print("avant de coder, aucun piège inventé :", "REMARQUES" not in codeurs[0], "| à la fin, vu sans IA :", "sur 100" in codeurs[1] and "ANCIENNE VALEUR" in codeurs[1], "| vu par une IA :", "151" in codeurs[1], "| une seule fois :", sum("Presque fini" in x for x in codeurs) <= 2, [g for _, g, _ in VU].count("pieges"))
print([(e["verbe"], e["texte"], e.get("detail")) for e in c["messages"][-1]["etapes"] if e["verbe"] == "pieges"])
k = projet("Têtu", {"index.html": PAGE}); CODE[:] = [change('max="100"', 'max="150"') + "ACTION: tester\nACTION: fini Fait.", "ACTION: fini Ces remarques sont fausses, rien à changer."]
c = dire(k, "le volume doit monter à 150"); print("une remarque refusée ne retient rien :", etats(c), c["messages"][-1]["texte"], [g for _, g, _ in VU])

print("\n=== 4) « fini » sans avoir rien modifié")
r = projet("Bavard", {"index.html": PAGE}); DIT.update(pieges="RIEN", relire="1: NON | aucune modification")
CODE[:] = ["ACTION: fini Je vais le faire.", "ACTION: fini C'est en cours.", "ACTION: fini Voilà."] + [change('max="100"', 'max="150"') + "ACTION: tester"]; ALORS = DIT["relire"]
DIT["relire"] = [ALORS] + ["1: OUI | <input id=\"volume\" max=\"150\">"] * 3
c = dire(r, "le volume doit monter à 150"); print(etats(c), "| relectures :", [g for _, g, _ in VU].count("relire"), "| il le sait :", any("tu n'as RIEN modifié" in x for _, g, x in VU if g == "code"))

f = projet("Refus", {"index.html": PAGE}); DIT.update(relire="1: OUI | <input id=\"volume\" max=\"150\">")
CODE[:] = [change('max="100"', 'max="150"') + "ACTION: tester\nACTION: fini Fait.", change("sur 101", "sur 150") + "ACTION: fini Le texte dit 150.", change("sur 100", "sur 150") + "ACTION: fini Le texte dit 150."]
c = dire(f, "le volume doit monter à 150"); print("une correction refusée, puis « fini » :", D._lire(c, "index.html").split("\n")[1], "|", c["messages"][-1]["texte"])

z = projet("Langue", {"notes.py": AVANT["notes.py"]}); os.makedirs(os.path.join(D._charger(z)["projet"]["chemin"], "langues"))
with open(os.path.join(D._charger(z)["projet"]["chemin"], "langues", "en.json"), "w", encoding="utf-8") as h: h.write('{\n "C\'est noté.": "Noted."\n}\n')
D._charger(z)["tests_permis"] = True; DIT.update(relire="1: OUI | return \"Note ajoutée.\"", epreuves="RIEN", liste="- Il dit « Note ajoutée. »")
CODE[:] = ["ACTION: remplacer notes.py\n<<<<<<< AVANT\n    return \"C'est noté.\"\n=======\n    return \"Note ajoutée.\"\n>>>>>>> APRES\nACTION: tester", "ACTION: fini Fait.", 'ACTION: traduire\n<<<<<<< CONTENU\n{"Note ajoutée.": {"en": "Note added."}}\n>>>>>>> FIN\nACTION: fini Fait.']
c = dire(z, "il doit dire « Note ajoutée. »"); print("une IA l'a refusée, on le dit à celle qui code. Des points de suspension :", G.lire_traductions('{"Note ajoutée.": {"en": "…"}}', ["Note ajoutée."], ["en"]), "| une vraie :", G.lire_traductions('Voici : {"Note ajoutée.": {"en": "Note added."}}', ["Note ajoutée."], ["en"]))
print("traduction dans un autre projet :", repr(D._lire(c, "langues/en.json")), "| l'action toute prête :", any('ACTION: traduire' in x and '{"Note ajoutée.": {"en": "…"}}' in x for _, g, x in VU if g == "code"))

z2 = projet("Langue 2", {"notes.py": AVANT["notes.py"]}); os.makedirs(os.path.join(D._charger(z2)["projet"]["chemin"], "langues"))
with open(os.path.join(D._charger(z2)["projet"]["chemin"], "langues", "en.json"), "w", encoding="utf-8") as h: h.write('{\n "C\'est noté.": "Noted."\n}\n')
D._charger(z2)["tests_permis"] = True; DIT["traduire"] = '{"Note ajoutée.": {"en": "Note added."}}'
CODE[:] = ["ACTION: remplacer notes.py\n<<<<<<< AVANT\n    return \"C'est noté.\"\n=======\n    return \"Note ajoutée.\"\n>>>>>>> APRES\nACTION: tester", "ACTION: fini Fait."]
c = dire(z2, "il doit dire « Note ajoutée. »"); print("traduit tout seul :", repr(D._lire(c, "langues/en.json")), [g for _, g, _ in VU].count("traduire")); DIT["traduire"] = "RIEN"
STOP = {"musique.py": 'if re.match(r"(stop|arrête) la musique$", p): pass\n', "autre.py": 'x = "stop"\n', "minuteur.py": 'if p.lower().startswith("stop"): fin()\n'}
print("mot déjà pris :", G.mots_pris({"minuteur.py": ("", STOP["minuteur.py"])}, STOP.items()), "| la phrase entière :", G.mots_pris({"minuteur.py": ("", 'if p.lower() == "stop": fin()\n')}, STOP.items()))

print("déjà changé :", repr(D.remplacer("def f():\n    return 150, 'cent cinquante'\n", "    return 100, 'cent'", "    return 150, 'cent cinquante'")), end=" | ")
try: D.remplacer("a = 1\n", "b = 2", "b = 3")
except D.Refus as e: print("jamais vu :", str(e)[:60])

print("\n=== 5) une vérification qui se trompe ne retient pas un travail fini")
w = projet("Juge", {"calcul.py": "def double(x):\n    return x\n"}); D._charger(w)["tests_permis"] = True
DIT.update(liste="- double(x) rend le double", pieges="RIEN", epreuves="```python\ndef point_1_faux():\n    from calcul import double\n    assert double(2) == 5, 'double(2) doit donner 5'\n```", juge="point_1_faux: CODE | il faut corriger", relire="1: OUI | return x * 2", diagnostic="RIEN")
CODE[:] = ["ACTION: remplacer calcul.py\n<<<<<<< AVANT\n    return x\n=======\n    return x * 2\n>>>>>>> APRES\nACTION: tester"] + ["C'est déjà bon.\nACTION: tester"] * 3
c = dire(w, "double(x) doit rendre le double"); print(etats(c), "| laissé à vérifier par toi, après", sum(g == "code" for _, g, _ in VU), "réponses :", c["messages"][-1]["texte"])
print("un nom inventé :", M.nom_invente("AttributeError : module 'disque' has no attribute '_fichier_notes' (verif.py)", "def lire(): pass"), "| un vrai nom :", repr(M.nom_invente("AttributeError : module 'a' has no attribute 'double'", "écris la fonction double")), repr(M.nom_invente("AssertionError : raté", "")))
print("le juge :", M.lire_jugement("nom: VERIFICATION | elle invente un nom", {"point_1_x"}), M.lire_jugement("nom: CODE | raison", {"point_1_x"}), M.lire_jugement("nom: VERIFICATION | x", {"point_1_x", "point_2_y"}))
os._exit(0)
