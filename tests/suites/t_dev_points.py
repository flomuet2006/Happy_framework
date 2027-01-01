import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# HAPPY-DEV ne laisse rien tomber : la liste de ce qui est demandé, la relecture par une autre IA avec preuve, l'IA qui tourne en
# rond remplacée, la reprise après une fermeture. Les deux IA sont jouées d'avance.
import types, os, shutil, sys, tempfile, time
os.environ["HOME"] = os.environ["USERPROFILE"] = tempfile.mkdtemp(prefix="home_dev_points_")
if os.name == "nt": os.makedirs(os.path.join(os.environ["USERPROFILE"], "AppData", "Local"), exist_ok=True)      # Edge refuse de s'ouvrir sans ce dossier
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE)
import happy as j
import happy_dev as D
_OUVERT, D._ouvert_ici = D._ouvert_ici, lambda: True
import happy_dev_points as P

print("=== 1) la liste")
print(P.lire_liste("Voici :\n- Le bouton est bleu\n* **Ajouter un titre**\n1. le bouton est bleu !\n- [ ] Une page d'aide"))
print(P.lire_liste("AUCUN"), P.lire_liste("- RIEN"), P.lire_liste("Je ne sais pas trop."), P.lire_liste("RETIRER 2, 3\n- Autre chose"))
print(P.lire_verdict("1: OUI | a = 1\n**2 : NON** - il manque le titre\nPoint 3: oui | `b`\n9: OUI | x\nERREUR: la page ne se ferme jamais", 3))
code = ["def f(a):\n    return a + 1\n"]
print("preuves :", [P.prouve(x, code) for x in ("+    return a + 1", "`return  a+1`", "2| return a + 1", "`return a + 1` (où a est le nombre)", "return a + 2", "a", "")])
pts = [{"texte": "x", "etat": "a_faire"}, {"texte": "y", "etat": "a_faire"}]
avis = {1: (True, "return a + 1"), 2: (True, "inventé !")}
print("à redemander :", P.juger(pts, avis, code), [p["etat"] for p in pts], "| toujours sans preuve :", P.juger(pts, avis, code, True), [p["etat"] for p in pts], "| refusé :", P.juger(pts, {1: (True, "return a + 1"), 2: (False, "absent")}, code), pts[1])

print("\n=== 2) la moitié oubliée est rattrapée")
CODE, LISTE, MANQUE, RELUS, VU = [], [], [], [], []
D.ias = lambda: [{"id": "a", "nom": "IA A"}, {"id": "b", "nom": "IA B"}]
import happy_dev_methode as M
def appeler(f, m):
    if m[0]["content"] in (M.EPREUVES_PY, M.EPREUVES_JS, M.LECON, D._savoir().DIAGNOSTIC, D._pieges().RECHERCHE): return "RIEN"
    s = m[0]["content"]; genre, file, sinon = ("liste", LISTE, "AUCUN") if s == P.LISTE else ("manque", MANQUE, "RIEN") if s == P.MANQUE else ("relire", RELUS, "") if s == P.RELECTURE else ("code", CODE, "Plus rien.")
    VU.append((f, genre, m[-1]["content"])); r = file.pop(0) if file else sinon
    return r() if callable(r) else r
D._appeler = appeler
def fini(i):
    fin = time.time() + 120
    while time.time() < fin:
        if i not in D._travaux and D._charger(i)["etat"] == "libre":
            return D._charger(i)
        time.sleep(0.02)
    raise SystemExit("trop long")
def dire(i, texte):
    VU.clear(); r = D.regler("envoyer", {"id": i, "texte": texte}); assert r["ok"], r; return fini(i)
def etats(c): return [(p["etat"], p["texte"]) for p in c["points"]]
def creer(nom, texte): return f"ACTION: creer {nom}\n<<<<<<< CONTENU\n{texte}\n>>>>>>> FIN"
i = D.regler("nouveau_projet", "Jeu")["chantier"]["id"]
LISTE[:] = ["- Un titre\n- Un bouton"]; MANQUE[:] = []
CODE[:] = [creer("index.html", "<h1>Jeu</h1>") + "\nACTION: tester", "ACTION: remplacer index.html\n<<<<<<< AVANT\n<h1>Jeu</h1>\n=======\n<h1>Jeu</h1>\n<button>Jouer</button>\n<footer>Moi</footer>\n>>>>>>> APRES", "ACTION: fini C'est complet."]
RELUS[:] = ["1: OUI | <h1>Jeu</h1>\n2: NON | aucun bouton\nOUBLI: Un pied de page", "1: OUI | <h1>Jeu</h1>\n2: OUI | <button>Jouer</button>\n3: OUI | <footer>Moi</footer>"]
c = dire(i, "Fais une page avec un titre, un bouton et un pied de page"); print(etats(c), "|", c["messages"][-1]["texte"], "| à reprendre :", c["reprendre"])
print("qui fait quoi :", [(f, g) for f, g, _ in VU]); print("l'IA a su ce qui manquait :", "à corriger : aucun bouton" in VU[3][2], "| liste rappelée :", VU[1][2].rstrip().endswith("quand tout est codé."))
print([(e["verbe"], e["texte"], e["ok"]) for e in c["messages"][-1]["etapes"] if e["verbe"] == "relire"])

n = D.regler("nouveau_projet", "Long")["chantier"]["id"]; LISTE[:] = ["- Un titre"]; MANQUE[:] = ["- Un pied de page"]; CODE[:] = ["Tu préfères quel titre ?"]
c = dire(n, "Fais une page. " + "Voilà le contexte. " * 30); print("longue demande, deuxième lecture au départ :", etats(c), [g for _, g, _ in VU])
print("oublis lus :", P.lire_oublis("1: OUI | x\nOUBLI: Un pied de page\n- **OUBLI :** un titre\nOUBLI: rien", [{"texte": "Un titre"}]))

q = D._charger(i); e = D._projet_entier(q, 40000); print("petit projet donné en entier :", "=== index.html" in e, "<button>Jouer</button>" in e, "| trop grand :", repr(D._projet_entier(q, 20)), "| jamais HAPPY :", repr(D._projet_entier({**q, "projet": {**q["projet"], "happy": True}}, 40000)))

print("\n=== 3) une fausse preuve, une IA qui annonce sans agir")
LISTE[:] = ["- Un son au clic"]; CODE[:] = ["Je vais ajouter le son.", creer("son.js", "new Audio('clic.mp3').play();"), "ACTION: fini Le son marche."]
RELUS[:] = ["1: OUI | <h1>Jeu</h1>\n2: OUI | <button>Jouer</button>\n3: OUI | <footer>Moi</footer>\n4: OUI | jouerSon()", "4: OUI | toujours jouerSon()"]
c = dire(i, "ajoute un son au clic"); print(etats(c)[-1], "| relancée :", "aucune ligne « ACTION: »" in VU[2][2], "| relectures par :", [f for f, g, _ in VU if g == "relire"])

print("\n=== 3 bis) corriger l'un fait revenir l'autre")
b = D.regler("nouveau_projet", "Drapeau")["chantier"]["id"]; LISTE[:] = ["- Un drapeau rouge, jaune et blanc"]
CODE[:] = [creer("a.txt", "rouge jaune") + "\nACTION: tester", "ACTION: remplacer a.txt\n<<<<<<< AVANT\nrouge jaune\n=======\nrouge blanc\n>>>>>>> APRES\nACTION: tester", "ACTION: remplacer a.txt\n<<<<<<< AVANT\nrouge blanc\n=======\nrouge jaune blanc\n>>>>>>> APRES\nACTION: tester", "ACTION: fini Les trois couleurs y sont."]
RELUS[:] = ["1: NON | le blanc manque", "1: NON | le jaune manque", "1: OUI | rouge jaune blanc"]
c = dire(b, "un drapeau de trois couleurs"); code, relu = [t for _, g, t in VU if g == "code"], [t for _, g, t in VU if g == "relire"]
print(etats(c), "| au premier reproche :", "REPROCHES" in code[1], "| au deuxième :", "« le blanc manque » PUIS « le jaune manque »" in code[2], "| la relecture le sait :", ["le blanc manque" in x for x in relu])

print("\n=== 4) une simple question ne crée aucun point")
CODE[:] = ["Oui, c'est une bonne idée."]; c = dire(i, "tu en penses quoi ?"); print(len(c["points"]), c["messages"][-1]["texte"])

print("\n=== 5) elle tourne en rond : l'autre IA prend le relais, puis on te le dit")
k = D.regler("nouveau_projet", "Rond")["chantier"]["id"]; LISTE[:] = ["- Une page"]; CODE[:] = ["ACTION: lister *.html"] * 100
c = dire(k, "fais une page"); print("codeurs :", sorted({f for f, g, _ in VU if g == "code"}), "|", c["messages"][-1]["texte"][:60], "| reste :", c["messages"][-1]["reste"], c["reprendre"], "| réponses :", sum(g == "code" for _, g, _ in VU) < 40)
CODE[:] = [creer("index.html", "<p>Voilà</p>"), "ACTION: fini Voilà."]; RELUS[:] = ["1: OUI | <p>Voilà</p>"]; VU.clear(); D.regler("continuer", {"id": k}); c = fini(k); print("continuer :", etats(c), "| il sait quoi faire :", "Une page" in VU[0][2])

m2 = D.regler("nouveau_projet", "Muette")["chantier"]["id"]; LISTE[:] = ["- Une page"]; RELUS[:] = ["1: OUI | <p>Moi</p>"]
CODE[:] = ["Je lis les fichiers.", "Je m'y mets.", "Je regarde.", "Je vais lire."] + [creer("index.html", "<p>Moi</p>"), "ACTION: fini Voilà."]
c = dire(m2, "fais une page"); print("elle parle sans agir :", [f for f, g, _ in VU if g == "code"], etats(c), c["reprendre"])
print("action emballée :", D.analyser('Je lis.<|tool_call:start|>name="ACTION: lire a.py 1-200"<|tool_arg:end|>\n<|tool_call:end|>'), D.analyser('ACTION: creer a.txt\n<<<<<<< CONTENU\n<|x|>\n>>>>>>> FIN'))

q = D._charger(m2)
print("mode d'emploi recopié :", D._recopiee(("creer", "x.py", "tout le nouveau fichier")), D._recopiee(("fini", "Le bouton est bleu.", None)), "| fichier visé :", D._fichier_vise(q, "CHEMIN 1-20 de index.html"), "|", D._fichier_vise(q, "CHEMIN"),
      "| mots à trous :", [x for x in ("CHEMIN", "MOTS_DU_CODE", "{exemple}") if x in D._messages(q, [], 20000)[0]["content"]])
print("pistes :", P.pistes("Ajoute un thème de couleur bleu", [("a.py", "x = 1"), ("web/palette.js", "// Thèmes\nconst THEMES = { rouge: 1, bleu: 2 };"), ("b.py", "couleur = 1")]), P.pistes("merci", []))

T1 = 'P = {\n  "cyan": {"nom": "Cyan", "a": 1},\n  "vert": {"nom": "Vert", "a": 2},\n}'; T2 = T1.replace("\n}", '\n  "bbr": {"nom": "BBR", "a": 3},\n}')
print("deuxième liste oubliée :", P.oublis({"p.py": (T1, T2)}, [("p.py", T2), ("r.py", 'OK = ("cyan", "vert")'), ("s.py", 'OK = ("cyan", "vert", "bbr")')]))

print("actions collées :", D.analyser("ACTION: chercher theme dans web/*.jsACTION: lire web/app.js 1-200ACTION: tester")[1], D.analyser("ACTION: chercher thème dans *.py (recherche du mot « thème »)")[1])
class Pg:
    vus, repos = [], []; def_ = None
    def modeles_de(self, f): return {"modeles": ["liquid/lfm-3-1.7b:free", "nvidia/nemotron-3.5-lightning:free", "nvidia/nemotron-3.5-super-vl:free", "qwen/qwen4-coder:free", "nvidia/nemotron-3-nano-30b:free"]}
    def completion_service(self, f, m, **k):
        self.vus.append((k.get("modele", "celui de la conversation"), k["delai"]))
        if REFUS and (REFUS == "tout" or k.get("modele") in REFUS): raise RuntimeError("429")
        return types.SimpleNamespace(choices=[types.SimpleNamespace(message=types.SimpleNamespace(content="ok"))])
    def classer(self, e): return "quota"
    def mettre_au_repos(self, f, e): self.repos.append(f)
pg, vraie = Pg(), j._passerelle; j._passerelle = pg
REFUS = (); D._par_service("openrouter", []); REFUS = ("nvidia/nemotron-3.5-super-vl:free",); D._par_service("openrouter", []); D._par_service("openrouter", []); print("modèle choisi pour coder :", pg.vus); pg.vus.clear()
REFUS = "tout"
try: D._par_service("openrouter", [])
except RuntimeError as e: print("tous refusent :", [m for m, _ in pg.vus], "| au repos :", pg.repos)
REFUS = (); pg.vus.clear(); D._par_service("gemini", []); print("autre service :", pg.vus); j._passerelle = vraie

print("\n=== 6) ta liste : ajouter, retirer, appliquer")
r = D.regler("point_ajouter", {"id": k, "texte": "  En   bleu "}); print(etats(r["chantier"]), r["chantier"]["reprendre"], "|", D.regler("point_ajouter", {"id": k, "texte": " "})["message"])
D.regler("point_ajouter", {"id": k, "texte": "En rouge"}); print(etats(D.regler("point_retirer", {"id": k, "texte": "En rouge"})["chantier"]))
CODE[:] = ["Le bleu, c'est mieux."]; c = dire(k, "bleu ou vert ?"); print("une question pendant qu'il reste un point :", c["messages"][-1]["texte"], sum(g == "code" for _, g, _ in VU), etats(c)[-1])
print(D.regler("appliquer", {"id": k})["message"], "| reste à faire après :", etats(D._charger(k)))

print("\n=== 7) HAPPY fermé en plein travail : il reprend tout seul, trois fois au plus")
for essai in range(4):
    c = D._charger(k); c["etat"] = "travail"; c["relances"] = essai; D._sauver(c); D._chantiers.clear()
    CODE[:] = ["Tu préfères quel bleu ?"]; D.etat(); print(essai, D._charger(k)["etat"] == "travail" or k in D._travaux or D._charger(k)["messages"][-1]["texte"] == "Tu préfères quel bleu ?" and essai < 3); fini(k)
print("erreurs de protection :", D._protege(D._charger(k) | {"projet": {"happy": True, "chemin": "", "id": "happy", "nom": "HAPPY"}}, "happy_dev_points.py"))
shutil.rmtree(os.environ["HOME"], ignore_errors=True)
sys.stdout.flush(); os._exit(0)
