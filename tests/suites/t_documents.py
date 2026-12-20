import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
import sys, os, time, zipfile
from types import SimpleNamespace as NS
os.environ["HOME"] = os.path.abspath("home_doc_%d" % int(time.time())); os.makedirs(os.environ["HOME"], exist_ok=True)
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE)
import happy as j
import happy_documents as D
import happy_code as K
j._prononcer = lambda a: None
os.makedirs("f", exist_ok=True)

# ---------------------------------------------------------------- fabrication de documents de test
def pdf(chemin, pages):
    """PDF minimal (texte réel, police standard, accents en WinAnsi) : une chaîne par page."""
    objets = ["<< /Type /Catalog /Pages 2 0 R >>", None, "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>"]
    kids = []
    for t in pages:
        lignes = [l.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)") for l in t.split("\n")]
        flux = "BT /F1 11 Tf 50 780 Td 14 TL " + " ".join(f"({l}) Tj T*" for l in lignes) + " ET"
        flux = flux.encode("cp1252")
        objets.append(None)
        n_page = len(objets)
        objets.append(b"<< /Length %d >>\nstream\n" % len(flux) + flux + b"\nendstream")
        objets[n_page - 1] = f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 3 0 R >> >> /Contents {n_page + 1} 0 R >>"
        kids.append(n_page)
    objets[1] = f"<< /Type /Pages /Kids [{' '.join(f'{k} 0 R' for k in kids)}] /Count {len(kids)} >>"
    sortie, positions = b"%PDF-1.4\n", []
    for i, o in enumerate(objets, 1):
        positions.append(len(sortie))
        corps = o if isinstance(o, bytes) else o.encode("latin-1")
        sortie += f"{i} 0 obj\n".encode() + corps + b"\nendobj\n"
    xref = len(sortie)
    sortie += f"xref\n0 {len(objets) + 1}\n0000000000 65535 f \n".encode() + b"".join(b"%010d 00000 n \n" % p for p in positions)
    sortie += f"trailer\n<< /Size {len(objets) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF".encode()
    open(chemin, "wb").write(sortie)

def zipper(chemin, fichiers):
    with zipfile.ZipFile(chemin, "w") as z:
        for n, c in fichiers.items():
            z.writestr(n, c)

W = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
zipper("f/cahier.docx", {"word/document.xml": f'<w:document {W}><w:body>'
    '<w:p><w:pPr><w:pStyle w:val="Titre1"/></w:pPr><w:r><w:t>Cahier des charges : médiathèque</w:t></w:r></w:p>'
    '<w:p><w:r><w:t>Un adhérent emprunte au plus 5 livres pendant 3 semaines.</w:t></w:r></w:p>'
    '<w:p><w:pPr><w:numPr/></w:pPr><w:r><w:t>Le bibliothécaire enregistre les retours</w:t></w:r></w:p>'
    '<w:p><w:r><w:t>Tableau :</w:t></w:r></w:p><w:tbl><w:tr><w:tc><w:p><w:r><w:t>Rôle</w:t></w:r></w:p></w:tc><w:tc><w:p><w:r><w:t>Droits</w:t></w:r></w:p></w:tc></w:tr></w:tbl>'
    '</w:body></w:document>'})
A = 'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"'
zipper("f/cours.pptx", {"ppt/slides/slide1.xml": f'<p:sld {A}><a:p><a:r><a:t>UML : introduction</a:t></a:r></a:p></p:sld>',
                        "ppt/slides/slide2.xml": f'<p:sld {A}><a:p><a:r><a:t>Diagramme de classes</a:t></a:r></a:p></p:sld>',
                        "ppt/slides/slide10.xml": f'<p:sld {A}><a:p><a:r><a:t>Conclusion</a:t></a:r></a:p></p:sld>',
                        "ppt/notesSlides/notesSlide2.xml": f'<p:notes {A}><a:p><a:r><a:t>Insister sur les multiplicités</a:t></a:r></a:p></p:notes>'})
zipper("f/notes.xlsx", {"xl/sharedStrings.xml": "<sst><si><t>Matière</t></si><si><t>Note</t></si><si><t>UML</t></si></sst>",
                        "xl/worksheets/sheet1.xml": '<worksheet><sheetData><row><c t="s"><v>0</v></c><c t="s"><v>1</v></c></row>'
                                                    '<row><c t="s"><v>2</v></c><c><v>15.5</v></c></row></sheetData></worksheet>'})
zipper("f/sujet.odt", {"content.xml": "<office:document-content><text:h>Sujet</text:h><text:p>Réaliser le MCD de la médiathèque.</text:p></office:document-content>"})
pdf("f/cours_uml.pdf", ["Cours UML\n1. Introduction", "2. Le diagramme de cas d'utilisation\nUn acteur est externe au système.\nRelations include et extend.",
                        "3. Le diagramme de classes\nAttributs, méthodes, multiplicités 0..1 et 1..*."])
pdf("f/scan.pdf", ["", "", ""])
open("f/vieux.doc", "wb").write(b"\xd0\xcf\x11\xe0" + b"\x00" * 100)
open("f/binaire.txt", "wb").write(b"abc\x00\x01\x02")
open("f/casse.docx", "wb").write(b"pas un zip")
open("f/script.py", "w").write("def addition(a, b):\n    return a + b\n")

print("=== 1) lecture de tous les formats")
for nom in sorted(os.listdir("f")):
    r = D.lire(os.path.join("f", nom))
    apercu = r["texte"].replace("\n", " ⏎ ")[:110]
    print(f"  {nom:14} pages={r['pages']:<2} {('⚠ ' + r['avertissement']) if r['avertissement'] else apercu}")
print("  .env (fichier sensible) :", K.document_depuis_fichier("f/.env", ".env")["avertissement"])
print("  code joint mis en bloc :", K.document_depuis_fichier("f/script.py", "script.py")["texte"].split("\n")[0])

print("=== 2) passages, plan, pertinence")
cours = D.lire("f/cours_uml.pdf")["texte"]
for p in D.passages(cours):
    print(f"  [{p['page']}] {p['texte'][:60]!r}")
print("  plan :", D.plan(cours).replace("\n", " | "))
print("  mots :", D.mots("Les diagrammes de Classes, avec les multiplicités !"))
gros = "\n\n".join(f"[Page {i}]\n" + ("Le diagramme de séquence montre les messages entre objets, sur une ligne de vie." if i == 23 else
                                      "Les cas d'utilisation décrivent les services rendus aux acteurs." if i == 9 else
                                      " ".join(["Remplissage sans rapport sur l'histoire de l'informatique."] * 14)) for i in range(1, 41))
docs = [{"nom": "cahier.docx", **D.lire("f/cahier.docx")}, {"nom": "gros_cours.pdf", "texte": gros, "pages": 40, "format": "pdf", "avertissement": ""}]
bloc, res = D.contexte(docs, "fais l'analyse UML avec les cas d'utilisation et le diagramme de séquence", 6000)
print("  question précise :", res, "| taille", len(bloc) <= 6000 + 600, "| p.9 :", "[p. 9]" in bloc, "| p.23 :", "[p. 23]" in bloc)
bloc, res = D.contexte(docs, "résume le cours", 6000)
print("  question générale :", res)
bloc, res = D.contexte(docs[:1], "et donc ?", 6000)
print("  petit document :", res, "| contenu présent :", "5 livres" in bloc)
bloc, res = D.contexte([{"nom": "scan.pdf", **D.lire("f/scan.pdf")}], "résume", 6000)
print("  document non lu :", res, "|", bloc[:80])

print("=== 3) la discussion garde ses documents (vrai chemin du Chat IA)")
APPELS = []
def fausse(modele, messages, **kw):
    contenu = messages[-1]["content"]
    APPELS.append(len(contenu))
    if len(APPELS) == 1 and RELANCE[0]:
        raise RuntimeError("Error code: 413 - {'error': {'message': 'Request too large for model `openai/gpt-oss-120b` on tokens per minute (TPM): Limit 8000, Requested 9800'}}")
    texte = "Voici l'analyse.\n```mermaid\nclassDiagram\n  Adherent \"1\" --> \"*\" Emprunt\n```"
    return iter([NS(choices=[NS(delta=NS(content=texte))])]), modele
RELANCE = [False]
j.creer_completion = fausse
j.client_ia = object()
K.reinitialiser_chat()
pieces = [{"nom": "cahier.docx", "chemin": "f/cahier.docx", "type": "texte"},
          {"nom": "cours_uml.pdf", "chemin": "f/cours_uml.pdf", "type": "texte"},
          {"nom": "scan.pdf", "chemin": "f/scan.pdf", "type": "texte"}]
r = K.discuter_chat("Fais-moi l'analyse UML du cahier des charges en t'aidant du cours", pieces)
print("  réponse :", r.replace("\n", " ⏎ "))
print("  documents gardés :", [(d["nom"], d["pages"], bool(d["avertissement"])) for d in K.documents_publics()])
r = K.discuter_chat("Et le diagramme de séquence ?")
print("  2e question sans rejoindre les fichiers -> documents encore envoyés :", APPELS[-1] > 400)
ident = K.discussion_id
K.reinitialiser_chat(); print("  nouvelle discussion -> documents vidés :", K.documents_publics())
K.ouvrir_discussion(ident); print("  discussion rouverte -> documents revenus :", [d["nom"] for d in K.documents_publics()])
K.retirer_document(K.documents_publics()[0]["id"]); print("  un document retiré :", [d["nom"] for d in K.documents_publics()])
K.ouvrir_discussion(ident); print("  retrait enregistré :", [d["nom"] for d in K.documents_publics()])

print("=== 4) demande trop grosse pour Groq : documents réduits, puis nouvel essai")
K.reinitialiser_chat(); APPELS.clear(); RELANCE[0] = True
gros_doc = {"nom": "gros.txt", "chemin": "f/gros.txt", "type": "texte"}
open("f/gros.txt", "w").write(gros)
r = K.discuter_chat("Résume tout le cours", [gros_doc])
print("  appels :", len(APPELS), "| 2e demande plus petite :", APPELS[1] < APPELS[0], "| réponse obtenue :", r.startswith("Voici"))
RELANCE[0] = False
