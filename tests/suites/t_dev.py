import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# HAPPY-DEV : une IA jouée d'avance développe sur un petit HAPPY de test. Rien n'est écrit dans le projet sans « Appliquer »,
# les fichiers protégés le restent, les tests comptent, et tout s'annule (même sans HAPPY).
import json, os, shutil, subprocess, sys, tempfile, time
os.environ["HOME"] = os.environ["USERPROFILE"] = tempfile.mkdtemp(prefix="home_dev_")
if os.name == "nt": os.makedirs(os.path.join(os.environ["USERPROFILE"], "AppData", "Local"), exist_ok=True)      # Edge refuse de s'ouvrir sans ce dossier
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE)
import happy as j
import happy_dev as D
_OUVERT, D._ouvert_ici = D._ouvert_ici, lambda: True
import happy_essais as E

MINI = os.path.join(os.environ["HOME"], "Documents", "HAPPY")
def poser(rel, texte):
    c = os.path.join(MINI, *rel.split("/")); os.makedirs(os.path.dirname(c), exist_ok=True)
    with open(c, "wb") as f:
        f.write(texte.encode())
def lu(rel):
    with open(os.path.join(MINI, *rel.split("/")), "rb") as f:
        return f.read()
poser("happy.py", "import happy_calcul\n"); poser("happy_disque.py", "# protégé\n")
poser("happy_calcul.py", "def double(n):\r\n    return n + n\r\n\r\n\r\ndef triple(n):\r\n    return n * 2\r\n")
poser("web/index.html", "<h1>Mini</h1>\n"); poser("Notes de cours/secret.md", "privé"); poser("cle.pem", "CLE"); poser(".env", "X=1")
for l in ("en", "es", "de", "ja"):
    poser(f"web/langues/{l}.json", '{\n"meta": {},\n"textes": {\n"Oui": "x"\n}\n}\n')
SUITE = "import os, sys\nsys.path.insert(0, os.environ['JARVIS_RACINE'])\nimport happy_calcul as C\nprint(C.%s(4))\n"
poser("tests/suites/t_calcul.py", SUITE % "triple"); poser("tests/attendu/t_calcul.txt", "12\n")
poser("tests/suites/t_double.py", SUITE % "double"); poser("tests/attendu/t_double.txt", "8\n")
poser("tests/suites/t_vieux.py", "import happy_calcul_absent\n"); poser("tests/attendu/t_vieux.txt", "ok\n")
poser("tests/suites.json", "{}")
with open(os.path.join(RACINE, "tests", "lancer.py"), encoding="utf-8") as f:
    poser("tests/lancer.py", f.read())
j.CONFIG["dev_source"] = MINI
E.preparer_python = lambda *a, **k: sys.executable                       # pas d'installation pendant un test

REPONSES, ENVOYES = [], []
D.ias = lambda: [{"id": "essai", "nom": "IA d'essai"}]
import happy_dev_points as P
import happy_dev_methode as M
def appeler(f, messages):
    if messages[0]["content"] in (M.EPREUVES_PY, M.EPREUVES_JS, M.LECON, D._pieges().RECHERCHE):
        return "RIEN"                                                      # les vérifications et les leçons : voir t_dev_methode
    if messages[0]["content"] in (P.LISTE, P.MANQUE):                    # la liste des points et la relecture : voir t_dev_points
        return "AUCUN"
    if messages[0]["content"] == P.RELECTURE:
        return "1: OUI | " + next(l for l in messages[1]["content"].split("SES MODIFICATIONS")[1].split("\n") if l[:1] in "+-" and len(l) > 6)
    ENVOYES.append(messages)
    r = REPONSES.pop(0) if REPONSES else "Plus rien à dire."
    return r() if callable(r) else r
D._appeler = appeler
def reglage(cle, v=None):
    return D.regler(cle, v)
def fini(i, delai=60):
    fin = time.time() + delai
    while time.time() < fin:
        c = D._charger(i)
        if i not in D._travaux and c["etat"] in ("libre", "autorisation"):
            return c
        time.sleep(0.02)
    raise SystemExit("trop long")
def dire(i, texte, *reponses, **plus):
    REPONSES[:] = reponses; r = reglage("envoyer", {"id": i, "texte": texte, **plus})
    return fini(i) if r["ok"] else r

print("=== 1) ce que l'IA écrit est bien compris")
print(D.analyser("Je regarde.\nACTION: lire a.py 1-5\n**ACTION: chercher def x dans *.py\nRÉSULTAT : inventé"))
print(D.analyser("ACTION: remplacer a.py\n```\n<<<<<<< AVANT\na\n=======\nb\n>>>>>>> APRES\n```\nACTION: fini voilà\nla suite"))
print("fermé par « ======= » puis « FIN » :", D.analyser('ACTION: creer a.py\n<<<<<<< CONTENU\nx = 1\n=======\nFIN\nACTION: remplacer b.py\n<<<<<<< AVANT\na\n=======\nb\n=======\nFIN\nACTION: tester'), "| pas dans du vrai texte :", D._reperes("Titre\n=======\nFIN\nla suite") == "Titre\n=======\nFIN\nla suite")
print("bloc coupé :", D.analyser("ACTION: remplacer a.py\n<<<<<<< AVANT\na\n=======\nb"))
for avant in ("2| b", "b  ", "absent", "a"):
    try:
        print(repr(avant), "->", repr(D.remplacer("a\nb\na", avant, "9| c" if "|" in avant else "c")))
    except D.Refus as e:
        print(repr(avant), "refusé :", str(e)[:70])
mele = b"a\r\nb\nc\r\nd\n"; print("fins de ligne mélangées :", D._remettre_fins(mele, "a\nb\nX\nd\n"))

print("\n=== 2) ce qu'elle peut voir")
i = reglage("nouveau", {"projet": "happy"})["chantier"]["id"]; c = D._charger(i)
noms = D._tous_les_noms(c); print([n for n in noms if "/" not in n], "| cours, clés :", any("cours" in n or "pem" in n or ".env" in n for n in noms))
for rel in ("../x.py", "/etc/passwd", "C:/x.py", ".env", "Notes de cours/secret.md", "cle.pem", "absent.py"):
    try:
        print(rel, "LU", D._lire(c, rel)[:5])
    except D.Refus as e:
        print("  refusé :", e)

print("\n=== 3) une demande : lire, modifier à part, tester avec ton accord")
bloc = "ACTION: remplacer happy_calcul.py\n<<<<<<< AVANT\n    return n * 2\n=======\n    return n * 3\n>>>>>>> APRES"
c = dire(i, "triple est faux", "Je cherche.\nACTION: chercher triple dans *.py\nACTION: lire happy_calcul.py", bloc, "ACTION: tester t_calcul t_double t_vieux")
print("attend ton accord :", c["etat"], "| projet intact :", b"n * 2" in lu("happy_calcul.py"), "| à part :", c["changements"]["happy_calcul.py"]["plus"], c["changements"]["happy_calcul.py"]["moins"])
print("l'IA a reçu :", "5| def triple(n):" in ENVOYES[1][-1]["content"], "| consigne :", "HAPPY lui-même" in ENVOYES[0][0]["content"])
REPONSES[:] = ["ACTION: fini triple est réparé."]; reglage("autoriser", {"id": i, "oui": True}); c = fini(i)
print(c["messages"][-1]["texte"], "|", D.etat_tests(c), "|", c["tests"]["resume"])
print("étapes :", [(e["verbe"], e["ok"]) for e in c["messages"][-1]["etapes"]])

print("\n=== 4) ce qui est refusé")
c = dire(i, "essaie", "ACTION: remplacer happy_disque.py\n<<<<<<< AVANT\n# protégé\n=======\nx = 1\n>>>>>>> APRES\nACTION: creer happy_casse.py\n<<<<<<< CONTENU\ndef (:\n>>>>>>> FIN\nACTION: creer ../dehors.py\n<<<<<<< CONTENU\nx = 1\n>>>>>>> FIN\nACTION: creer happy.py\n<<<<<<< CONTENU\nx = 1\n>>>>>>> FIN", "Compris.")
print([e["ok"] for e in c["messages"][-1]["etapes"]], sorted(c["changements"])); print("  " + "\n  ".join(l[:110] for l in ENVOYES[-1][-1]["content"].split("\n") if l))
print("protégés :", [D._protege(c, n) for n in ("happy_dev.py", "web/dev.js", "tests/lancer.py", "happy_permissions.py", "ANNULER_HAPPY_DEV.bat", "happy_meteo.py")])

print("\n=== 5) appliquer, annuler")
avant = lu("happy_calcul.py"); r = reglage("appliquer", {"id": i}); print(r["ok"], r["message"]); print("fins de ligne gardées :", lu("happy_calcul.py").count(b"\r\n") == avant.count(b"\r\n"), b"n * 3" in lu("happy_calcul.py"))
nom = next(m["sauvegarde"] for m in D._charger(i)["messages"] if m.get("sauvegarde"))
r = reglage("annuler", {"id": i, "nom": nom}); print(r["message"], "| identique :", lu("happy_calcul.py") == avant, "| gardé à part :", list(r["chantier"]["changements"]))
poser("happy_calcul.py", "# touché entre-temps\n"); r = reglage("appliquer", {"id": i, "forcer": True}); print("changé entre-temps :", r["ok"], r["message"][:60]); poser("happy_calcul.py", avant.decode())
print("pas testé depuis :", reglage("appliquer", {"id": i}).get("a_confirmer"), "| avec ton oui :", reglage("appliquer", {"id": i, "forcer": True})["ok"], b"n * 3" in lu("happy_calcul.py"))
r = subprocess.run([sys.executable, "-X", "utf8", "-S", os.path.join(RACINE, "happy_dev.py"), "--annuler"], capture_output=True, text=True, encoding="utf-8", env=os.environ)
print("secours sans HAPPY :", r.returncode, r.stdout.strip().split("\n")[-1], "| identique :", lu("happy_calcul.py") == avant, r.stderr[-300:])
print("une seule fois :", D.annuler(happy=True)["message"])

print("\n=== 6) un test qui échoue bloque « Appliquer »")
i = reglage("nouveau", {"projet": "happy"})["chantier"]["id"]; D._charger(i)["tests_permis"] = True
c = dire(i, "casse double", "ACTION: remplacer happy_calcul.py\n<<<<<<< AVANT\n    return n + n\n=======\n    return n + 1\n>>>>>>> APRES", "ACTION: fini fait", *["ACTION: fini J'ai cassé double."] * 4)
print("elle a dû tester avant de finir :", any("sans le tester" in m["content"] for m in ENVOYES[-1])); print(c["tests"]["resume"], c["tests"]["echecs"])
r = reglage("appliquer", {"id": i}); print(r["ok"], r.get("a_confirmer"), r["message"])
c = dire(i, "traduis", 'ACTION: traduire\n<<<<<<< CONTENU\n{"Non": {"en": "No", "es": "No", "de": "Nein", "ja": "いいえ"}}\n>>>>>>> FIN', "Fait.")
print("traduit :", json.loads(D._lire(c, "web/langues/de.json"))["textes"], "| tests à refaire :", D.etat_tests(c))

print("\n=== 7) écrire pendant qu'elle travaille, arrêter, continuer")
def lente():
    time.sleep(0.4); return "ACTION: lire happy.py"
REPONSES[:] = [lente, "Vu."]; reglage("envoyer", {"id": i, "texte": "regarde"}); time.sleep(0.1); reglage("envoyer", {"id": i, "texte": "et pense au bleu"}); c = fini(i)
print("remarque reçue une fois :", sum(m["content"].count("pense au bleu") for m in ENVOYES[-1]), "| dernier mot :", c["messages"][-1]["texte"])
REPONSES[:] = [lente, "ACTION: lire happy.py"]; reglage("envoyer", {"id": i, "texte": "encore"}); time.sleep(0.1); reglage("arreter", {"id": i}); c = fini(i); print(c["messages"][-1]["texte"], "| peut reprendre :", c["reprendre"])
REPONSES[:] = ["Je reprends."]; reglage("continuer", {"id": i}); print(fini(i)["messages"][-1]["texte"])
c = dire(i, "boucle", *["ACTION: lire happy.py"] * 3, "Je m'arrête."); print("répétition refusée :", [e["ok"] for e in c["messages"][-1]["etapes"]])

c = dire(i, "oubli", "ACTION: lire happy.py 1-5", "ACTION: remplacer\n<<<<<<< AVANT\nimport happy_calcul\n=======\nimport happy_calcul  # vu\n>>>>>>> APRES\nACTION: question On garde ?", "ACTION: question On garde ?"); print("chemin oublié :", "happy.py" in c["changements"], "| question posée après avoir vu le résultat :", c["messages"][-1]["texte"])

print("\n=== 8) budget, règles, pièces jointes")
reglage("notes", {"projet": "happy", "texte": "Toujours en bleu."}); long = [("ACTION: lire x", "y" * 9000)] * 12
for f, b in (("groq", D._BUDGETS["groq"]), ("défaut", D._BUDGET_DEFAUT)):
    m = D._messages(c, long, b); print(f, "tient dans la limite :", sum(len(x["content"]) for x in m) <= b * 1.1, "| règles :", "Toujours en bleu" in m[0]["content"], "| rôles alternés :", all(a["role"] != z["role"] for a, z in zip(m, m[1:])))
print(dire(i, "tiens", pieces=[{"type": "texte", "nom": ".env", "contenu": "CLE=1"}])["message"][:60])
c = dire(i, "tiens", "Lu.", pieces=[{"type": "texte", "nom": "erreur.log", "contenu": "Boum ligne 3"}]); print("pièce lue par l'IA :", "Boum ligne 3" in ENVOYES[-1][-1]["content"])

print("\n=== 9) un autre projet, la voix, le réglage")
r = reglage("nouveau_projet", "Jeu de cartes"); k = r["chantier"]["id"]; c = dire(k, "crée la page", "ACTION: creer index.html\n<<<<<<< CONTENU\n<h1>Cartes</h1>\n>>>>>>> FIN\nACTION: tester", "ACTION: fini La page est prête.")
print(c["etat"], c["tests"]["resume"], "| rien d'écrit :", sorted(os.listdir(c["projet"]["chemin"]))); r = reglage("appliquer", {"id": k}); print(r["message"], sorted(os.listdir(c["projet"]["chemin"])))
for phrase in ("ouvre HAPPY-DEV", "lance happy dev", "passe en mode développeur", "ouvre mes projets"):
    print("«", phrase, "» :", D.traiter_reflexe(phrase, phrase))
reglage("actif", False); print(reglage("nouveau", {"projet": "happy"})["message"], "|", D.etat()["actif"]); reglage("actif", True)
print("supprimé :", reglage("supprimer", {"id": k})["ok"], os.path.isdir(D._dossier(k)), "| le projet reste :", os.path.isdir(c["projet"]["chemin"]))
print("\n=== 10) réservé au créateur")
D._ouvert_ici = _OUVERT
class Porte: ouverte = False; accredite = classmethod(lambda cls: cls.ouverte)
D._core._reseau = Porte
print("le PC d'un autre :", D.etat(), "|", D.regler("nouveau", {"projet": "happy"})["message"], "|", D.regler("ouvrir")["ok"], "|", D.regler("actif", True)["ok"], "| à la voix :", D.traiter_reflexe("ouvre HAPPY-DEV", "ouvre HAPPY-DEV"))
Porte.ouverte = True; print("le créateur reconnu, comme pour l'analyse du réseau :", D._ouvert_ici(), "|", D.etat()["actif"])
D._core._reseau = None; print("sans l'analyse du réseau :", D._ouvert_ici())
shutil.rmtree(os.environ["HOME"], ignore_errors=True)
sys.stdout.flush(); os._exit(0)
