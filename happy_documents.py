"""
H.A.P.P.Y. -- DOCUMENTS DU CHAT IA (cours, cahiers des charges, sujets...)
============================================================================
Ce que le Chat IA sait faire des documents qu'on lui joint :

    1. LIRE tous les formats courants : PDF (toutes les pages, numérotées), Word (.docx),
       PowerPoint (.pptx, diapos numérotées), Excel (.xlsx), OpenDocument (.odt/.ods/.odp),
       texte, Markdown, HTML, RTF, code. Un PDF scanné (des images de pages, sans texte)
       est détecté et signalé au lieu de donner une réponse inventée.
    2. GARDER les documents dans la discussion : on les joint une fois, puis on peut poser
       autant de questions qu'on veut (« fais l'analyse UML du cahier des charges en
       t'aidant du cours », puis « et le diagramme de séquence ? »...).
    3. CHOISIR ce qui tient : Groq (surtout en gratuit) refuse les demandes trop grosses.
       Les petits documents partent en entier ; pour les gros, HAPPY envoie leur plan et
       les passages les plus utiles pour la question (recherche par mots-clés, type BM25),
       avec leurs numéros de page. Une question générale (« résume le cours ») reçoit des
       extraits répartis dans tout le document.

Tout se passe sur le PC : seuls les extraits choisis partent vers l'IA avec la question.
"""
import hashlib
import html
import math
import tempfile
import os
import re
import unicodedata
import zipfile

CARS_DOCUMENT_MAX = 600_000        # ≈ 300 pages de cours
PAGES_PDF_MAX = 400
TAILLE_PASSAGE = 1100              # caractères par passage
BUDGET_DEFAUT = 12_000             # caractères de documents envoyés par question (≈ 3 000 jetons)
TAILLE_SOURCE_MAX = 64 * 1024 * 1024
ZIP_ENTREES_MAX = 4096
ZIP_PARTIE_MAX = 32 * 1024 * 1024
ZIP_TAILLE_TOTALE_MAX = 128 * 1024 * 1024

EXT_TEXTE = {".txt", ".md", ".markdown", ".csv", ".json", ".xml", ".html", ".htm", ".rtf", ".log",
             ".py", ".js", ".ts", ".java", ".c", ".cpp", ".h", ".cs", ".php", ".sql", ".css", ".yaml", ".yml",
             ".ini", ".toml", ".sh", ".bat", ".ps1", ".kt", ".swift", ".go", ".rs", ".rb", ".vb", ".puml", ".uml"}
EXT_BUREAU = {".docx", ".pptx", ".xlsx", ".odt", ".ods", ".odp"}
EXT_ANCIENS = {".doc": "Word", ".ppt": "PowerPoint", ".xls": "Excel"}
FORMATS_LISIBLES = sorted(EXT_TEXTE | EXT_BUREAU | {".pdf"})


def verifier_archive(z: zipfile.ZipFile):
    """Borne le nombre d'entrées et le volume décompressé d'un document Office."""
    infos = z.infolist()
    if len(infos) > ZIP_ENTREES_MAX:
        raise ValueError("le document contient trop d'éléments internes")
    if sum(info.file_size for info in infos) > ZIP_TAILLE_TOTALE_MAX:
        raise ValueError("le document dépasse la limite de décompression")
    for info in infos:
        nom = info.filename.replace("\\", "/").lower()
        media = "/media/" in f"/{nom}" or "/embeddings/" in f"/{nom}"
        if not info.is_dir() and info.file_size > ZIP_PARTIE_MAX and not media:
            raise ValueError("un élément texte du document dépasse la limite de lecture")


# ============================================================
# 1. LECTURE
# ============================================================
def _xml_texte(xml: str) -> str:
    xml = re.sub(r"</(?:w:p|a:p|text:p|text:h|row|si)>", "\n", xml)
    xml = re.sub(r"<(?:w:tab|text:tab|w:br|a:br|text:line-break)\s*/>", " ", xml)
    xml = re.sub(r"</(?:w:tc|c)>", " | ", xml)
    t = html.unescape(re.sub(r"<[^>]+>", "", xml))
    return re.sub(r"[ \t]+", " ", t)


_TYPES_GRAPHIQUE = {"bar": "barres", "bar3D": "barres 3D", "line": "courbes", "line3D": "courbes 3D", "pie": "camembert", "pie3D": "camembert 3D",
                    "doughnut": "anneau", "area": "aires", "area3D": "aires 3D", "scatter": "nuage de points", "radar": "radar",
                    "bubble": "bulles", "stock": "bourse", "ofPie": "camembert composé"}
EXT_IMAGE_LISIBLE = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp"}
IMAGES_DOC_MAX = 12
TAILLE_IMAGE_DOC_MAX = 4_000_000


def _points(bloc: str, max_points: int = 60) -> list:
    return [html.unescape(v) for _, v in re.findall(r'<c:pt idx="(\d+)"[^>]*>\s*<c:v>(.*?)</c:v>', bloc, re.S)][:max_points]


def _graphique(xml: str, numero: int) -> str:
    """Un graphique Word NATIF (barres, courbes, camembert...) devient du texte : titre, type, séries et valeurs.
    Les chiffres sont stockés dans le fichier : aucune IA n'a besoin de « voir » le dessin pour les lire."""
    titre = ""
    t = re.search(r"<c:title>.*?</c:title>", xml, re.S)
    if t:
        titre = " ".join(html.unescape(x) for x in re.findall(r"<a:t>(.*?)</a:t>", t.group(0), re.S)).strip()
    types = []
    for tag in re.findall(r"<c:(\w+?)Chart>", xml):
        nom = _TYPES_GRAPHIQUE.get(tag)
        if nom and nom not in types:
            types.append(nom)
    lignes = [f"[Graphique {numero}" + (f" ({', '.join(types)})" if types else "") + (f" : {titre}" if titre else "") + "]"]
    for ser in re.findall(r"<c:ser>.*?</c:ser>", xml, re.S):
        nom = re.search(r"<c:tx>.*?<c:v>(.*?)</c:v>", ser, re.S)
        cat = re.search(r"<c:(?:cat|xVal)>.*?</c:(?:cat|xVal)>", ser, re.S)
        val = re.search(r"<c:(?:val|yVal)>.*?</c:(?:val|yVal)>", ser, re.S)
        cats, vals = (_points(cat.group(0)) if cat else []), (_points(val.group(0)) if val else [])
        if not vals:
            continue
        morceaux = [f"{cats[i] if i < len(cats) else i + 1} = {v}" for i, v in enumerate(vals)]
        lignes.append(f"Série « {html.unescape(nom.group(1)) if nom else 'sans nom'} » : " + " ; ".join(morceaux))
    if len(lignes) == 1:
        lignes.append("(graphique sans données lisibles dans le fichier : c'est probablement une image collée)")
    return "\n".join(lignes)


def _relations(z: zipfile.ZipFile) -> dict:
    """{identifiant: cible} des liens du document Word (graphiques, images)."""
    chemin = "word/_rels/document.xml.rels"
    if chemin not in z.namelist():
        return {}
    xml = z.read(chemin).decode("utf-8", "ignore")
    cibles = {}
    for balise in re.findall(r"<Relationship\b[^>]*>", xml):
        i, c = re.search(r'Id="([^"]+)"', balise), re.search(r'Target="([^"]+)"', balise)
        if i and c:
            cibles[i.group(1)] = c.group(1).lstrip("/").replace("word/", "", 1)
    return cibles


def _sauver_image(z: zipfile.ZipFile, cible: str, dossier: str, numero: int):
    """Copie une image du Word dans un dossier temporaire (pour pouvoir la montrer à l'IA de vision). None si inutilisable."""
    ext = os.path.splitext(cible)[1].lower()
    interne = "word/" + cible
    if ext not in EXT_IMAGE_LISIBLE or interne not in z.namelist():
        return None
    info = z.getinfo(interne)
    if info.file_size < 1500 or info.file_size > TAILLE_IMAGE_DOC_MAX:         # icônes minuscules et images énormes : ignorées
        return None
    os.makedirs(dossier, exist_ok=True)
    chemin = os.path.join(dossier, f"image{numero}{ext}")
    with open(chemin, "wb") as f:
        f.write(z.read(interne))
    return chemin


def _docx(z: zipfile.ZipFile, images_sortie: list = None, dossier_images: str = "") -> str:
    """Word : paragraphes dans l'ordre, titres repérés (« # Titre »), graphiques natifs lus comme données,
    images signalées (avec leur texte alternatif) et mises de côté pour la vision."""
    xml = z.read("word/document.xml").decode("utf-8", "ignore")
    rels = _relations(z)
    sortie, n_graph, n_img = [], 0, 0
    for p in re.findall(r"<w:p[ >].*?</w:p>", xml, re.S):
        texte = _xml_texte(p).strip()
        if texte:
            style = re.search(r'<w:pStyle w:val="([^"]+)"', p)
            niveau = re.search(r"(?:Heading|Titre|Title)(\d?)", style.group(1), re.I) if style else None
            if niveau:
                texte = "#" * int(niveau.group(1) or 1) + " " + texte
            elif "<w:numPr>" in p:
                texte = "- " + texte
            sortie.append(texte)
        for rid in re.findall(r'<c:chart\b[^>]*r:id="([^"]+)"', p):             # graphique natif
            cible = rels.get(rid, "")
            if cible and "word/" + cible in z.namelist():
                n_graph += 1
                sortie.append(_graphique(z.read("word/" + cible).decode("utf-8", "ignore"), n_graph))
        descriptions = re.findall(r'<wp:docPr\b[^>]*?descr="([^"]*)"', p)
        for k, rid in enumerate(re.findall(r'<a:blip\b[^>]*r:embed="([^"]+)"', p)):   # image
            cible = rels.get(rid, "")
            if not cible:
                continue
            n_img += 1
            alt = html.unescape(descriptions[k]).strip() if k < len(descriptions) else ""
            ligne = f"[Image {n_img}" + (f" : {alt}" if alt else "") + "]"
            if images_sortie is not None and dossier_images and len(images_sortie) < IMAGES_DOC_MAX:
                chemin = _sauver_image(z, cible, dossier_images, n_img)
                if chemin:
                    images_sortie.append({"nom": f"Image {n_img}", "chemin": chemin})
                    ligne += " (HAPPY peut la regarder : pose une question dessus)"
            sortie.append(ligne)
    return "\n".join(sortie)


def _pptx(z: zipfile.ZipFile) -> str:
    diapos = sorted((n for n in z.namelist() if re.match(r"ppt/slides/slide\d+\.xml$", n)),
                    key=lambda n: int(re.findall(r"\d+", n)[-1]))
    sortie = []
    for i, n in enumerate(diapos, 1):
        texte = _xml_texte(z.read(n).decode("utf-8", "ignore")).strip()
        notes = f"ppt/notesSlides/notesSlide{re.findall(r'[0-9]+', n)[-1]}.xml"
        if notes in z.namelist():
            note = _xml_texte(z.read(notes).decode("utf-8", "ignore")).strip()
            if len(note) > 3:
                texte += "\n(notes) " + note
        sortie.append(f"[Diapo {i}]\n{texte}")
    return "\n\n".join(sortie)


def _xlsx(z: zipfile.ZipFile) -> str:
    partages = []
    if "xl/sharedStrings.xml" in z.namelist():
        xml = z.read("xl/sharedStrings.xml").decode("utf-8", "ignore")
        partages = [html.unescape(re.sub(r"<[^>]+>", "", s)) for s in re.findall(r"<si>(.*?)</si>", xml, re.S)]
    feuilles = sorted((n for n in z.namelist() if re.match(r"xl/worksheets/sheet\d+\.xml$", n)),
                      key=lambda n: int(re.findall(r"\d+", n)[-1]))
    sortie = []
    for i, n in enumerate(feuilles[:20], 1):
        xml = z.read(n).decode("utf-8", "ignore")
        lignes = []
        for ligne in re.findall(r"<row[^>]*>(.*?)</row>", xml, re.S)[:2000]:
            cellules = []
            for attrs, corps in re.findall(r"<c([^>]*)>(.*?)</c>", ligne, re.S):
                v = re.search(r"<v>(.*?)</v>", corps, re.S)
                t = re.search(r"<t[^>]*>(.*?)</t>", corps, re.S)
                if 't="s"' in attrs and v and v.group(1).isdigit() and int(v.group(1)) < len(partages):
                    cellules.append(partages[int(v.group(1))])
                elif t:
                    cellules.append(html.unescape(t.group(1)))
                elif v:
                    cellules.append(v.group(1))
            if any(c.strip() for c in cellules):
                lignes.append(" | ".join(cellules))
        sortie.append(f"[Feuille {i}]\n" + "\n".join(lignes))
    return "\n\n".join(sortie)


def _opendocument(z: zipfile.ZipFile) -> str:
    return _xml_texte(z.read("content.xml").decode("utf-8", "ignore")) if "content.xml" in z.namelist() else ""


def _pdf(chemin: str) -> tuple:
    """(texte avec « [Page N] », nombre de pages, avertissement)."""
    try:
        from pypdf import PdfReader
    except ImportError:
        try:
            from PyPDF2 import PdfReader  # compatibilité avec les anciennes installations
        except ImportError:
            return "", 0, "pour lire les PDF, il faut la bibliothèque pypdf (relance build_exe.bat)"
    import logging
    logging.getLogger("pypdf").setLevel(logging.CRITICAL)
    lecteur = PdfReader(chemin, strict=False)
    if getattr(lecteur, "is_encrypted", False):
        try:
            lecteur.decrypt("")
        except Exception:
            return "", 0, "ce PDF est protégé par un mot de passe"
    pages, total = [], 0
    n = len(lecteur.pages)
    for i, page in enumerate(lecteur.pages[:PAGES_PDF_MAX], 1):
        try:
            t = page.extract_text() or ""
        except Exception:
            t = ""
        t = re.sub(r"[ \t]+", " ", t).strip()
        pages.append(f"[Page {i}]\n{t}")
        total += len(t)
        if total > CARS_DOCUMENT_MAX:
            break
    avert = ""
    if n and total / max(1, len(pages)) < 40:
        pages = []                                         # que des marqueurs de page vides : rien à lire
        avert = ("ce PDF semble scanné (des images de pages, sans texte) : HAPPY ne peut pas le lire. "
                 "Joins plutôt des captures des pages utiles (images), ou une version texte du document")
    elif n > len(pages):
        avert = f"seules les {len(pages)} premières pages sur {n} ont été lues"
    return "\n\n".join(pages), n, avert


def lire(chemin: str, nom: str = "") -> dict:
    """{"texte", "pages", "avertissement", "format"} pour un document joint."""
    nom = nom or os.path.basename(chemin)
    ext = os.path.splitext(nom)[1].lower()
    r = {"texte": "", "pages": 0, "avertissement": "", "format": ext.lstrip(".")}
    try:
        if os.path.getsize(chemin) > TAILLE_SOURCE_MAX:
            r["avertissement"] = f"ce fichier dépasse la limite de lecture de {TAILLE_SOURCE_MAX // (1024 * 1024)} Mo"
            return r
        if ext == ".pdf":
            r["texte"], r["pages"], r["avertissement"] = _pdf(chemin)
        elif ext in EXT_BUREAU:
            with zipfile.ZipFile(chemin) as z:
                verifier_archive(z)
                if ext == ".docx":
                    r["images"] = []
                    empreinte = hashlib.sha1(f"{os.path.abspath(chemin)}|{os.path.getmtime(chemin)}".encode("utf-8", "ignore")).hexdigest()[:12]
                    r["texte"] = _docx(z, r["images"], os.path.join(tempfile.gettempdir(), "happy_images_docs", empreinte))
                else:
                    lecteur = {".pptx": _pptx, ".xlsx": _xlsx}.get(ext, _opendocument)
                    r["texte"] = lecteur(z)
            if ext == ".pptx":
                r["pages"] = r["texte"].count("[Diapo ")
        elif ext in EXT_ANCIENS:
            r["avertissement"] = (f"l'ancien format {EXT_ANCIENS[ext]} ({ext}) n'est pas lisible : "
                                  f"ouvre-le et enregistre-le en {ext}x ou en PDF")
        else:
            with open(chemin, "rb") as f:
                brut = f.read(CARS_DOCUMENT_MAX * 2)
            if b"\x00" in brut[:4000]:
                r["avertissement"] = "ce fichier n'est pas un document texte lisible"
            else:
                for enc in ("utf-8", "cp1252", "latin-1"):
                    try:
                        r["texte"] = brut.decode(enc).replace("\r\n", "\n")   # fichiers écrits sous Windows
                        break
                    except UnicodeDecodeError:
                        continue
                if ext in (".html", ".htm"):
                    r["texte"] = html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?is)<(script|style).*?</\1>", " ", r["texte"])))
                elif ext == ".rtf":
                    r["texte"] = re.sub(r"\\[a-z]+-?\d* ?|[{}]", " ", r["texte"])
    except zipfile.BadZipFile:
        r["avertissement"] = "fichier abîmé ou mal enregistré : ouvre-le et enregistre-le à nouveau"
    except Exception as e:
        r["avertissement"] = f"lecture impossible ({str(e)[:80]})"
    r["texte"] = re.sub(r"\n{3,}", "\n\n", r["texte"] or "").strip()[:CARS_DOCUMENT_MAX]
    if not re.sub(r"\[(?:Page|Diapo|Feuille) \d+\]|\s", "", r["texte"]):
        r["texte"] = ""                                    # seulement des marqueurs : document vide
    if not r["texte"] and not r["avertissement"]:
        r["avertissement"] = "aucun texte trouvé dans ce document"
    return r


# ============================================================
# 2. PASSAGES, PLAN ET PERTINENCE
# ============================================================
_MOTS_VIDES = set("""a au aux avec ce ces cet cette dans de des du elle en et eux il ils je la le les leur lui ma mais me
meme mes moi mon ne nos notre nous on ou par pas pour qu que qui sa se ses son sur ta te tes toi ton tu un une vos
votre vous c d j l m n s t y est sont etre avoir fait faire plus moins tres tout tous toute toutes comme si donc
alors aussi bien peut peux doit cela ca ici la sans sous entre vers chez apres avant puis quand quel quelle
quels quelles dont fais moi aide aidant analyse explique donne stp svp merci quoi comment combien pourquoi
cest qu est ce mon ma mes ton tes sont ont avons avez dis dit ai as eu faut dois veux voudrais sais""".split())


def couverture(passage: str, requete: str) -> float:
    """Part des mots importants de la requête présents dans le passage (0 à 1)."""
    q = set(mots(requete))
    if not q:
        return 0.0
    return len(q & set(mots(passage))) / len(q)


def _sans_accents(t: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", t) if unicodedata.category(c) != "Mn")


def mots(texte: str) -> list:
    sortie = []
    for m in re.findall(r"[a-z0-9]+", _sans_accents(str(texte or "").lower())):
        if len(m) < 2 or m in _MOTS_VIDES:
            continue
        if len(m) > 4 and m.endswith(("s", "x")):
            m = m[:-1]
        if len(m) > 5 and m.endswith("e"):
            m = m[:-1]
        sortie.append(m)
    return sortie


def passages(texte: str) -> list:
    """[{"texte", "page"}] : morceaux d'environ TAILLE_PASSAGE caractères, sans couper les paragraphes
    quand c'est possible, chacun avec la page (ou la diapo) où il commence."""
    sortie, page = [], ""
    morceau, page_morceau = [], ""
    for bloc in re.split(r"\n\s*\n", texte):
        m = re.match(r"\[(Page|Diapo|Feuille) (\d+)\]", bloc.strip())
        if m:
            page = f"{'p.' if m.group(1) == 'Page' else m.group(1).lower()} {m.group(2)}"
            if morceau:                                    # un passage ne déborde jamais sur la page suivante
                sortie.append({"texte": "\n\n".join(morceau), "page": page_morceau})
                morceau = []
            bloc = bloc.strip()[m.end():].strip()
            if not bloc:
                continue
        while len(bloc) > TAILLE_PASSAGE * 1.5:                # très long paragraphe : coupé
            coupe = bloc.rfind(" ", 0, TAILLE_PASSAGE)
            coupe = coupe if coupe > TAILLE_PASSAGE // 2 else TAILLE_PASSAGE
            if morceau:
                sortie.append({"texte": "\n\n".join(morceau), "page": page_morceau})
                morceau = []
            sortie.append({"texte": bloc[:coupe], "page": page})
            bloc = bloc[coupe:]
        if morceau and sum(len(x) for x in morceau) + len(bloc) > TAILLE_PASSAGE:
            sortie.append({"texte": "\n\n".join(morceau), "page": page_morceau})
            morceau = []
        if not morceau:
            page_morceau = page
        morceau.append(bloc)
    if morceau:
        sortie.append({"texte": "\n\n".join(morceau), "page": page_morceau})
    return [p for p in sortie if p["texte"].strip()]


def plan(texte: str, max_lignes: int = 30) -> str:
    """Les lignes qui ressemblent à des titres (« 1. Introduction », « # Titre », « CHAPITRE 2 »...)."""
    titres = []
    for l in texte.splitlines():
        l = l.strip()
        if not (3 <= len(l) <= 90) or l.startswith("[") or l.endswith((".", ",", ";")):
            continue
        if (l.startswith("#") or re.match(r"^((partie|chapitre|section|annexe)\s+\w+|[IVX]+\s*[.\-)]|\d+(\.\d+)*\s*[.\-)]?\s+\S)", l, re.I)
                or (l.isupper() and len(l.split()) <= 8)):
            titres.append(l.lstrip("# "))
        if len(titres) >= max_lignes:
            break
    return "\n".join(f"- {t}" for t in titres)


def classer(liste: list, requete: str) -> list:
    """Scores BM25 des passages pour la requête (0 = sans rapport)."""
    q = set(mots(requete))
    if not q or not liste:
        return [0.0] * len(liste)
    docs = [mots(p["texte"]) for p in liste]
    N = len(docs)
    moy = sum(len(d) for d in docs) / max(1, N)
    df = {m: sum(1 for d in docs if m in d) for m in q}
    scores = []
    for d in docs:
        s = 0.0
        if d:
            for m in q:
                tf = d.count(m)
                if tf:
                    idf = math.log(1 + (N - df[m] + 0.5) / (df[m] + 0.5))
                    s += idf * tf * 2.2 / (tf + 1.2 * (0.25 + 0.75 * len(d) / max(1, moy)))
        scores.append(s)
    return scores


_GENERAL = re.compile(r"r[ée]sum|synth[èe]se|fiche|r[ée]vision|tout le|l'ensemble|globalement|plan du|de quoi parle|"
                      r"principales? (?:id[ée]e|notion)|essentiel|quiz|qcm|questions? de r[ée]vision", re.I)


# ============================================================
# 3. CE QUI PART VERS L'IA
# ============================================================
def contexte(documents: list, question: str, budget: int = BUDGET_DEFAUT) -> tuple:
    """(bloc de texte pour l'IA, résumé lisible de ce qui a été envoyé).

    `documents` : [{"nom", "texte", "pages", "avertissement"}]. Les petits documents partent en
    entier ; les gros envoient leur plan + les passages les plus utiles (ou répartis dans tout
    le document pour une question générale), sans jamais dépasser `budget` caractères."""
    docs = [d for d in documents if d.get("texte")]
    sortie, resume = [], []
    for d in documents:
        if not d.get("texte"):
            sortie.append(f"### Document « {d['nom']} » : NON LU ({d.get('avertissement') or 'vide'}).")
            resume.append(f"{d['nom']} : non lu")
    if not docs:
        return "\n\n".join(sortie), resume
    total = sum(len(d["texte"]) for d in docs)
    if total <= budget:
        for d in docs:
            sortie.append(f"### Document « {d['nom']} »{_infos(d)} (en entier)\n{d['texte']}")
            resume.append(f"{d['nom']} : en entier")
        return "\n\n".join(sortie), resume

    reste = budget
    entiers, gros = [], []
    for d in sorted(docs, key=lambda d: len(d["texte"])):
        if len(d["texte"]) <= budget * 0.35 and len(d["texte"]) <= reste - budget * 0.3:
            entiers.append(d)
            reste -= len(d["texte"])
        else:
            gros.append(d)
    for d in entiers:
        sortie.append(f"### Document « {d['nom']} »{_infos(d)} (en entier)\n{d['texte']}")
        resume.append(f"{d['nom']} : en entier")
    general = bool(_GENERAL.search(question or ""))
    part = reste // max(1, len(gros))
    for d in gros:
        tete = f"### Document « {d['nom']} »{_infos(d)} : trop long pour être envoyé en entier"
        p_plan = plan(d["texte"])
        if p_plan:
            p_plan = p_plan[: max(300, part // 6)]
            tete += f"\nPlan repéré :\n{p_plan}"
        dispo = part - len(tete)
        liste = passages(d["texte"])
        scores = classer(liste, question)
        if general or max(scores, default=0) < 0.5:
            # question générale (ou sans mot-clé reconnu) : extraits répartis dans tout le document
            pas = max(1, len(liste) // max(1, dispo // TAILLE_PASSAGE))
            choix = list(range(0, len(liste), pas))
            mode = "extraits répartis dans tout le document"
        else:
            choix = sorted(range(len(liste)), key=lambda i: -scores[i])
            mode = "passages les plus utiles pour la question"
        retenus, taille = [], 0
        for i in choix:
            t = len(liste[i]["texte"]) + 20
            if taille + t > dispo:
                if general:
                    break
                continue
            if not general and scores[i] <= 0 and retenus:
                break
            retenus.append(i)
            taille += t
        retenus.sort()
        pages = sorted({liste[i]["page"] for i in retenus if liste[i]["page"]}, key=_ordre_page)
        corps = "\n\n".join((f"[{liste[i]['page']}] " if liste[i]["page"] else "") + liste[i]["texte"] for i in retenus)
        sortie.append(f"{tete}\nVoici les {mode}" + (f" ({', '.join(pages[:25])})" if pages else "") + f" :\n{corps}")
        resume.append(f"{d['nom']} : {len(retenus)} extrait(s) sur {len(liste)}" + (f" ({', '.join(pages[:8])}{'…' if len(pages) > 8 else ''})" if pages else ""))
    return "\n\n".join(sortie), resume


def _infos(d: dict) -> str:
    n = d.get("pages") or 0
    unite = "diapos" if d.get("format") == "pptx" else "pages"
    return f" ({n} {unite})" if n else ""


def _ordre_page(p: str) -> tuple:
    m = re.search(r"(\d+)$", p)
    return (p.split(" ")[0], int(m.group(1)) if m else 0)
