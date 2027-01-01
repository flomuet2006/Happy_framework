import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# HAPPY-DEV, l'examen : même demandes, note par le programme, comptes par IA, arrêt et reprise. Les IA et les sujets sont joués d'avance.
import os, json, shutil, sys, tempfile, time
MAISON = os.environ["HOME"] = os.environ["USERPROFILE"] = tempfile.mkdtemp(prefix="home_dev_examen_")
if os.name == "nt": os.makedirs(os.path.join(os.environ["USERPROFILE"], "AppData", "Local"), exist_ok=True)      # Edge refuse de s'ouvrir sans ce dossier
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE)
import happy as j
import happy_dev as D
_OUVERT, D._ouvert_ici = D._ouvert_ici, lambda: True
import happy_dev_examen as X
import happy_dev_methode as M
import happy_dev_points as P
import happy_dev_sujets as S

print("=== 1) les vrais sujets")
print(len(S.SUJETS), "sujets,", sum(s["cache"] for s in S.SUJETS.values()), "cachés, rapide :", len(X.sujets("rapide")))
print("corrections lisibles :", all(s["genre"] == "page" or compile(X._epreuves(s)["code"], k, "exec") for k, s in S.SUJETS.items()), "| rien d'une vérification dans la demande :", not any(v in s["demande"] for s in S.SUJETS.values() for v in s["verifs"]))
h = {"changements": {}, "id": "0" * 10, "projet": {"id": "happy", "nom": "HAPPY", "chemin": RACINE, "happy": True}}
print("caché à l'IA :", "happy_dev_sujets.py" not in D._tous_les_noms(h), "| copié pour les tests :", "happy_dev_sujets.py" in D._fichiers(h["projet"]), "| protégé :", D._protege(h, "happy_dev_sujets.py") and D._protege(h, "happy_dev_examen.py"))
for n in ("happy_dev_sujets.py", "HAPPY_DEV_SUJETS.py"):
    try: D._lire(h, n); print("LU !")
    except D.Refus as e: print("refusé :", e)

print("\n=== 2) un examen entier")
simple = lambda nom, cache=False: {"nom": nom, "genre": "python", "cache": cache, "fichiers": {"calcul.py": "def double(x):\n    return x\n"}, "demande": f"{nom} : double(x) doit rendre le double",
                                   "avant": "from calcul import double", "verifs": ["double(2) == 4", "double(3) == 6", "double(-1) == -2", "double(0) == 0"]}
S.SUJETS.clear(); S.SUJETS.update(un=simple("Un"), deux=simple("Deux", True)); S.RAPIDE = ("un", "deux")
D.ias = lambda: [{"id": "a", "nom": "IA A"}, {"id": "b", "nom": "IA B"}]
CODE, VU, BLOQUE = {"a": [], "b": []}, [], []
def appeler(f, m):
    s = m[0]["content"]; genre = {P.LISTE: "liste", P.MANQUE: "manque", P.RELECTURE: "relire", M.EPREUVES_PY: "epreuves", M.JUGE: "juge", M.LECON: "lecon", D._pieges().RECHERCHE: "pieges"}.get(s, "code")
    VU.append((f, genre)); D._modele_vu.nom = "modele-" + f
    while BLOQUE: time.sleep(0.02)
    if genre == "code": return CODE[f].pop(0) if CODE[f] else "ACTION: fini C'est fini."
    return {"liste": "- double(x) rend le double", "relire": "1: OUI | def double(x):"}.get(genre, "RIEN")
D._appeler = appeler
ecrit = lambda corps: f"ACTION: remplacer calcul.py\n<<<<<<< AVANT\n    return x\n=======\n    return {corps}\n>>>>>>> APRES\nACTION: tester"
def attendre(f, combien=60):
    fin = time.time() + combien
    while not f():
        if time.time() > fin: raise SystemExit("trop long")
        time.sleep(0.02)
def passer(ia="auto"):
    r = D.regler("examen_lancer", {"ia": ia, "genre": "rapide"}); attendre(lambda: X._fil is None); return r
vue = lambda x: {k: x[k] for k in ("note", "parfaits", "points", "total", "etat", "ecart", "faits", "sujets", "ia_nom")}
CODE["a"][:] = [ecrit("x + 2"), "ACTION: fini", ecrit("x * 2"), "ACTION: fini"]
print(passer()); p = X.public()["passes"]; print(vue(p[0]), "| version", p[0]["version"] == D.VERSION)
d = D.regler("examen_lire", {"id": p[0]["id"]})["copie"]
print([(x["nom"], x["points"], x["total"], x["fini"]) for x in d["details"]]); print([(a["nom"], a["code"] > 0, a["lecture"] > 0, a["refus"]) for a in d["ias"]])
brut = X._lire(p[0]["id"]); print("ce qui a raté, sauf si la demande est cachée :", [s["rates"] for s in brut["sujets"]])
journal = [json.loads(l) for l in open(X._chemin(p[0]["id"], "un.jsonl"), encoding="utf-8")]
print("journal :", len(journal) == brut["sujets"][0]["appels"], any("return x + 2" in l["reponse"] for l in journal), sorted(journal[0]))

print("\n=== 3) rien ne se mélange avec tes chantiers")
print(D._tous(), D.etat()["chantiers"], D.etat()["reussite"], [n for n in os.listdir(D._dossier()) if len(n) == 10], [n for n in os.listdir(tempfile.gettempdir()) if n.startswith("happy_examen_") and os.path.exists(os.path.join(tempfile.gettempdir(), n, "calcul.py")) and os.stat(os.path.join(tempfile.gettempdir(), n)).st_mtime > brut["date"]])

print("\n=== 4) mieux que la dernière fois, et une IA précise")
CODE["a"][:] = [ecrit("x * 2"), "ACTION: fini", ecrit("x * 2"), "ACTION: fini"]; passer(); print(vue(X.public()["passes"][0]))
CODE["b"][:] = [ecrit("x * 2"), "ACTION: fini"] * 2; VU.clear(); passer("b"); p = X.public()["passes"][0]; print(vue(p))
print("seule IA B code :", {f for f, g in VU if g == "code"}, "| l'autre relit :", {f for f, g in VU if g == "relire"})
print(D.regler("examen_lancer", {"ia": "zzz"})["message"], "|", D.regler("examen_lire", {"id": "../x"})["message"])

print("\n=== 5) trop de demandes : la copie est ramassée")
X.APPELS_MAX = 3; CODE["a"][:] = ["ACTION: lire calcul.py"] * 20; passer(); p = X.public()["passes"][0]; print(vue(p), max(s["appels"] for s in X._lire(p["id"])["sujets"])); X.APPELS_MAX = 45; CODE["a"].clear()

print("\n=== 6) arrêter, reprendre, et HAPPY fermé en route")
CODE["a"][:] = [ecrit("x * 2"), "ACTION: fini"]; VU.clear(); D.regler("examen_lancer", {}); attendre(lambda: X.public()["en_cours"]["faits"] == 1); BLOQUE.append(1); n = len(VU); attendre(lambda: len(VU) > n or VU)
print(D.regler("examen_lancer", {})["message"]); D.regler("examen_arreter"); time.sleep(0.3); BLOQUE.clear(); attendre(lambda: X._fil is None)
p = X.public()["passes"][0]; print(vue(p)); CODE["a"][:] = [ecrit("x * 2"), "ACTION: fini"]; print(D.regler("examen_continuer", {"id": p["id"]})); attendre(lambda: X._fil is None); print(vue(X.public()["passes"][0]))
x = X._lire(p["id"]); x["etat"] = "en_cours"; x["sujets"][1] = {"id": "deux", "etat": "en_cours"}; X._sauver(x); CODE["a"][:] = [ecrit("x * 2"), "ACTION: fini"]
D.etat(); print("repris tout seul :", X._fil is not None); attendre(lambda: X._fil is None); print(vue(X.public()["passes"][0]))
x = X._lire(p["id"]); x.update(etat="en_cours", code="ancien"); X._sauver(x); D.etat(); print("code changé entre-temps :", X._fil is None, X.public()["passes"][0]["etat"], "|", D.regler("examen_continuer", {"id": p["id"]})["message"])

sauver, FINS = X._sauver, []
def lent(x):
    if x["etat"] != "en_cours": FINS.append(X._fil is not None); time.sleep(0.3)
    sauver(x)
X._sauver = lent; CODE["a"][:] = [ecrit("x * 2"), "ACTION: fini"] * 2; passer(); X._sauver = sauver
print("enregistré avant d'être libéré :", FINS, X.public()["en_cours"], X.public()["passes"][0]["etat"])

x = X._lire(X.public()["passes"][0]["id"]); x["mis"] = 100; X._demarrer(x); print("le compteur reprend où il en était :", 99 <= time.time() - x["lance"] < 110); attendre(lambda: X._fil is None); print("temps gardé :", 100 <= X._lire(x["id"])["mis"] < 110)

print("\n=== 7) aucune IA ne répond : pas de note")
D._interroger_vrai, D._interroger = D._interroger, lambda *a, **k: (_ for _ in ()).throw(D.Refus("Tes IA ne répondent pas."))
passer(); print(vue(X.public()["passes"][0])); D._interroger = D._interroger_vrai
D.ias = lambda: []; print(D.regler("examen_lancer", {})["message"])
shutil.rmtree(MAISON, ignore_errors=True)
sys.stdout.flush(); os._exit(0)
