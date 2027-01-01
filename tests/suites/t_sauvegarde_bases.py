import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# Les sauvegardes et les bases SQLite : les conversations sont toujours copiées, entières, même très grosses et pendant une écriture ; elles
# se remettent pendant que HAPPY les a ouvertes ; un autre fichier trop gros est nommé, jamais oublié en silence.
import logging, os, shutil, sqlite3, sys, tempfile, threading, types, zipfile
sys.path.insert(0, RACINE)
D = tempfile.mkdtemp(prefix="happy_bases_"); logging.disable(logging.CRITICAL)
import happy_archives as A
import happy_sauvegarde as S
coeur = types.SimpleNamespace(DOSSIER_DONNEES=D, logger=logging.getLogger("x"), CONFIG={}); S._core = A._core = coeur
S.TAILLE_MAX_FICHIER = 300_000                         # la même règle, avec de petits fichiers
p = lambda n: os.path.join(D, n); poser = lambda n, t: (os.makedirs(os.path.dirname(p(n)), exist_ok=True), open(p(n), "wb").write(t))
def dans(nom):
    with zipfile.ZipFile(os.path.join(S.dossier(), nom)) as z: return sorted(z.namelist())
def base(nom):
    with zipfile.ZipFile(os.path.join(S.dossier(), nom)) as z: z.extract("conversations.db", p("sauvegardes/lu"))
    c = sqlite3.connect(p("sauvegardes/lu/conversations.db")); r = c.execute("PRAGMA integrity_check").fetchone()[0], c.execute("SELECT count(*) FROM echanges").fetchone()[0], [x[0] for x in c.execute("SELECT question FROM echanges ORDER BY id LIMIT 2")]; c.close(); return r
A._resumer_en_retard_plus_tard = lambda: None; poser("memoire.json", b"{}")
for i in range(120): A.archiver(f"question {i}", "réponse " * 900)
print("=== 1) de grosses conversations"); print("plus grosses que la limite :", os.path.getsize(p("conversations.db")) > S.TAILLE_MAX_FICHIER)
r = S.creer(); print(r["message"], r["oublies"], dans(r["nom"])); print("la copie est saine et complète :", base(r["nom"]))
print("=== 2) pendant une écriture")
c = A._connexion(); c.execute("INSERT INTO echanges (t, jour, source, question, reponse) VALUES (0, '2026-01-01', 'PC', 'pas encore validée', '')")
d = {}; f = threading.Thread(target=lambda: d.update(S.creer())); f.start(); f.join(1); c.commit(); f.join(20)
print("aucune copie à moitié écrite :", base(d["nom"])[0], base(d["nom"])[1] in (120, 121), "| rien ne traîne :", [x for x in os.listdir(S.dossier()) if not x.endswith(".zip") and x != "lu"])
print("=== 3) remettre, avec la base ouverte"); A.tout_effacer(); A.archiver("après", "x"); print("effacées :", c.execute("SELECT count(*) FROM echanges").fetchone()[0])
e = S.restaurer(r["nom"]); print(e["ok"], "| conversations revenues, lues par la connexion déjà ouverte :", c.execute("SELECT count(*) FROM echanges").fetchone()[0], "| la recherche aussi :", len(A.chercher("question 7", 3)) > 0)
A.archiver("encore une", "y"); print("HAPPY écrit toujours :", c.execute("SELECT count(*) FROM echanges").fetchone()[0], "| copie de sécurité d'avant :", any("avant-restauration" in x["nom"] for x in S.lister()))
print("=== 4) ce qui est abîmé")
mauvais = os.path.join(S.dossier(), "jarvis-2026-01-01_0000.zip")
with zipfile.ZipFile(mauvais, "w") as z: z.writestr("conversations.db", b"pas une base" * 500); z.writestr("memoire.json", "{}")
e = S.restaurer(os.path.basename(mauvais)); print("base abîmée dans la sauvegarde :", e["fichiers"], "fichier remis, celle d'aujourd'hui gardée :", c.execute("SELECT count(*) FROM echanges").fetchone()[0])
poser("semantique.db", b"abimee" * 100); r2 = S.creer(); print("base illisible sur le PC : copiée telle quelle :", "semantique.db" in dans(r2["nom"]))
print("=== 5) les autres gros fichiers"); gros = b"x" * 400_000
for n in ("telephone_docs/scan.pdf", "whisper/model.bin", "index_fichiers.db"): poser(n, gros)
r = S.creer(); print(r["message"]); print("nommés :", r["oublies"])
print("bases ouvertes, journaux de SQLite laissés :", [x for x in ("a.db-wal", "a.db-shm", "a.db-journal") if not S._exclu(x)])
c.close(); shutil.rmtree(D, ignore_errors=True)
