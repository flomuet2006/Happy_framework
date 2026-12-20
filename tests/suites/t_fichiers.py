import os as _os, sys as _sys
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
SUITES = _os.path.dirname(_os.path.abspath(__file__))
DONNEES = _os.path.join(SUITES, "..", "donnees")
import sys, os, zipfile, time
H = os.path.abspath("home_fichiers"); os.environ["HOME"] = H
for d in ("Documents/Maison", "Downloads", "Desktop", "Documents/node_modules/x"): os.makedirs(os.path.join(H, d), exist_ok=True)
def docx(chemin, texte):
    with zipfile.ZipFile(chemin, "w") as z:
        z.writestr("[Content_Types].xml", "<Types/>")
        z.writestr("word/document.xml", f'<w:document xmlns:w="w"><w:body><w:p><w:r><w:t>{texte}</w:t></w:r></w:p></w:body></w:document>')
def xlsx(chemin, cellules):
    with zipfile.ZipFile(chemin, "w") as z:
        z.writestr("xl/sharedStrings.xml", "<sst>" + "".join(f"<si><t>{c}</t></si>" for c in cellules) + "</sst>")
        z.writestr("xl/worksheets/sheet1.xml", "<worksheet/>")
def pptx(chemin, texte):
    with zipfile.ZipFile(chemin, "w") as z:
        z.writestr("ppt/slides/slide1.xml", f'<p:sld><a:p><a:r><a:t>{texte}</a:t></a:r></a:p></p:sld>')
docx(f"{H}/Documents/Maison/Bail_appartement_2025.docx", "Contrat de location entre M. Dupont et le locataire. Loyer mensuel : 850 euros charges comprises. Dépôt de garantie : 850 euros.")
xlsx(f"{H}/Downloads/devis_cuisine_v2.xlsx", ["Devis", "Plan de travail quartz", "Total TTC", "12 480 €", "Entreprise Martin Cuisines"])
pptx(f"{H}/Desktop/presentation_projet.pptx", "Projet Happy : feuille de route et missions autonomes")
open(f"{H}/Documents/notes_impots.txt", "w", encoding="utf-8").write("Déclaration de revenus : penser à la case 7DB pour l'emploi à domicile.")
open(f"{H}/Documents/.env", "w").write("CLE_SECRETE=abc")
open(f"{H}/Documents/motdepasse_banque.kdbx", "w").write("x")
open(f"{H}/Documents/node_modules/x/contrat.txt", "w").write("contrat de location ignoré")
sys.path.insert(0, RACINE)
import happy as j
fi = j._fichiers
racine_home = os.path.realpath(H)
assert all(os.path.commonpath([racine_home, os.path.realpath(p)]) == racine_home for p in fi._racines()), \
    f"les racines d'indexation doivent rester dans le HOME de test : {fi._racines()}"

t = time.time(); n = fi.indexer(pause=0); print(f"indexés: {n} en {time.time()-t:.2f}s | FTS5: {fi._etat['fts']}")
C = j.OUTILS_DISPONIBLES["chercher_fichiers"]
for q, kw in [("contrat de location", {}), ("loyer", {}), ("devis cuisine", {}), ("quartz", {}), ("impots", {}), ("impôts", {}), ("feuille de route", {}), ("CLE_SECRETE", {}), ("contrat", {"type": "excel"})]:
    r = C(requete=q, **kw)
    if "\n" in r:
        champs = r.split("\n")[1].split(" — ", 2)
        resume = f"{champs[0]} — {champs[2].split(' — ', 1)[0]}" if len(champs) == 3 else champs[0]
    else:
        resume = r
    print(f"[{q}{' '+str(kw) if kw else ''}] ->", resume[:110])
r = C(requete="loyer"); chemin = r.strip().split("\n")[-1]
print("lire_document:", j.OUTILS_DISPONIBLES["lire_document"](chemin=chemin)[:120])
print("lire hors index:", j.OUTILS_DISPONIBLES["lire_document"](chemin="/etc/passwd"))
print("lire .env:", j.OUTILS_DISPONIBLES["lire_document"](chemin=f"{H}/Documents/.env"))
print("sélection:", "chercher_fichiers" in {t["function"]["name"] for t in j._outils_pour([{"role": "user", "content": "retrouve le PDF du contrat de location"}])})
print("pas depuis le téléphone:", "chercher_fichiers" not in j.OUTILS_DISTANT)
os.remove(f"{H}/Documents/notes_impots.txt"); open(f"{H}/Downloads/devis_cuisine_v2.xlsx", "ab").close()
print("mise à jour incrémentale:", fi.indexer(pause=0), "| impots après suppression:", C(requete="impots")[:60])
