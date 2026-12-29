import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# Portfolio BTS SIO (mode Atelier) : faux modèle. On vérifie la demande reconnue, le contenu de secours sans IA,
# le contenu de l'IA relu et contrôlé (rien d'inventé, 6 compétences couvertes), et le site écrit sur le disque.
import sys, os, time, json, re, csv, html
from types import SimpleNamespace as NS
os.environ["HOME"] = os.path.abspath("home_portfolio_%d" % int(time.time())); os.makedirs(os.environ["HOME"], exist_ok=True)
os.environ["USERPROFILE"] = os.environ["HOME"]          # Windows : « ~ » vient de USERPROFILE
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE", "JARVIS_SANS_BILAN"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE)
import happy as j
P = j._portfolio
print("module branché :", P is not None)

print("\n=== 1) les demandes reconnues")
for t in ["tiens fais moi un portofolio pour mon bts sio slam", "Fais-moi un portfolio pour mon BTS SIO SLAM",
          "crée mon site portfolio", "refais mon portfolio", "c'est quoi un portfolio ?", "fais moi un résumé du cours"]:
    print(f"   {t!r:55} -> {P.est_demande(t)}")
print("   infos lues :", P.infos_depuis_demande("je m'appelle Flo, fais mon portfolio BTS SIO SLAM session 2027"))

print("\n=== 2) profil nettoyé (rien de dangereux, liens vérifiés)")
p = P.nettoyer_profil({"prenom": "Flo<script>", "option": "slam", "email": "pas un mail", "github": "flo-dev",
                       "linkedin": "javascript:alert(1)", "session": "session 2027", "couleur": "rose"})
print("  ", {k: p[k] for k in ("prenom", "option", "email", "github", "linkedin", "session", "couleur")})

print("\n=== 3) sans IA : site complet avec des exemples à adapter")
j.ia_disponible = lambda: False
r = P.generer({"prenom": "Flo", "option": "SLAM"}, avec_ia=False)
print("   ok :", r["ok"], "| réalisations :", r["realisations"], "| IA :", r["rapport"]["ia"])
print("   couverture des 6 compétences :", r["rapport"]["couverture"])
fichiers = sorted(os.listdir(r["dossier"]))
print("   pages :", [f for f in fichiers if f.endswith(".html") and not f.startswith("realisation-")])
print("   fiches de réalisation :", sum(1 for f in fichiers if f.startswith("realisation-")))
print("   archive zip :", os.path.isfile(r["archive"]))

print("\n=== 4) avec l'IA : rédaction, jury, révision, contrôles dans le code")
REDACTION = {"accroche": "Développeur en devenir <b>passionné</b>", "presentation": "Je suis en BTS SIO SLAM.",
             "projet_pro": "Une alternance en développement web.",
             "competences_tech": [{"domaine": "Langages", "items": ["PHP", "Python", "SQL"]}],
             "realisations": [
                 {"titre": "Application de gestion des stages en PHP", "cadre": "formation", "technos": ["PHP", "MySQL"], "resume": "Appli web MVC.",
                  "competences": [2, 4, 5], "documents": ["Cahier des charges", "Code source"]},
                 {"titre": "Site de la mairie", "cadre": "stage1", "lieu": "Mairie de Lyon", "periode": "du 02/06/25 au 04/07/25",
                  "technos": ["WordPress"], "resume": "Évolution du site.", "competences": ["3", 9, "x"]},
                 {"titre": "API REST en Python <script>alert(1)</script>", "cadre": "inconnu", "technos": ["Python", "Flask"], "competences": [2, 5]},
                 {"titre": "Application mobile Flutter", "cadre": "perso", "technos": ["Flutter"], "competences": [5]},
             ],
             "veille": {"sujet": "L'IA générative et le code", "outils": ["Feedly"], "articles": [{"titre": "Assistants de code", "resume": "Ce que j'en retiens."}]},
             "certifications": ["Pix"]}
APPELS = []
def creer(**k):
    contenu = k["messages"][-1]["content"]
    APPELS.append("jury" if "membre d'un jury" in contenu else "révision" if "Corrige ce contenu" in contenu else "rédaction")
    if APPELS[-1] == "jury":
        texte = json.dumps({"verdict": "a_corriger", "points": ["La compétence 1 n'est pas couverte."]})
    else:
        texte = "Voici :\n" + json.dumps(REDACTION, ensure_ascii=False)
    return NS(choices=[NS(message=NS(content=texte, tool_calls=None))], usage=None)
j.client_ia = NS(chat=NS(completions=NS(create=creer)), models=NS(list=lambda: NS(data=[])))
j._REMPLACEMENT["dernier_controle"] = 9e12
j.ia_disponible = lambda: True
r = P.generer({"prenom": "Flo", "nom": "Martin", "option": "SLAM", "session": "2027", "etablissement": "Lycée Exemple",
               "email": "flo@example.org", "github": "flo-dev", "projets": "API REST en Python — Flask, tests"})
print("   appels :", APPELS)
print("   IA :", r["rapport"]["ia"], "| tours du jury :", len(r["rapport"]["tours"]))
c = json.load(open(os.path.join(r["dossier"], "contenu.json"), encoding="utf-8"))["contenu"]
for x in c["realisations"]:
    print(f"   - {x['titre'][:58]:58} | {x['cadre']:9} | C{x['competences']} | lieu={x['lieu']!r} | à compléter={x['a_completer']}")
print("   problèmes relevés par le code :", r["rapport"]["problemes_corriges"])
print("   couverture :", r["rapport"]["couverture"])
print("   reste à compléter :", len(r["rapport"]["reste"]), "points")

print("\n=== 5) le site écrit")
index = open(os.path.join(r["dossier"], "index.html"), encoding="utf-8").read()
tout = "".join(open(os.path.join(r["dossier"], f), encoding="utf-8").read() for f in os.listdir(r["dossier"]) if f.endswith(".html"))
print("   aucune balise venue de l'IA :", "<script>alert" not in tout and "<b>passionné" not in tout)
print("   prénom en titre :", "Flo</span>" in index, "| liens du menu :", len(re.findall(r'<nav class="menu">(.*?)</nav>', index)[0].split("</a>")) - 1)
liens = set(re.findall(r'href="([^"#:]+\.html)"', tout))
print("   liens internes cassés :", sorted(l for l in liens if not os.path.isfile(os.path.join(r["dossier"], l))))
tab = open(os.path.join(r["dossier"], "tableau-synthese.html"), encoding="utf-8").read()
print("   tableau imprimable : 3 parties", tab.count('class="section"') == 3, "| 6 compétences", all(html.escape(x["titre"]) in tab for x in P.COMPETENCES))
lignes = list(csv.reader(open(os.path.join(r["dossier"], "tableau_synthese.csv"), encoding="utf-8-sig"), delimiter=";"))
print("   CSV :", len(lignes) - 1, "réalisations,", len(lignes[0]), "colonnes")
print("   contact : mail", "mailto:flo@example.org" in tout, "| GitHub", "https://github.com/flo-dev" in tout, "| LinkedIn absent", "LinkedIn</a>" not in tout)

print("\n=== 6) une deuxième génération garde l'ancienne version")
r2 = P.generer({"prenom": "Flo", "nom": "Martin", "option": "SLAM"}, avec_ia=False)
print("   même dossier :", r2["dossier"] == r["dossier"], "| ancienne version gardée :",
      any(d.startswith(os.path.basename(r["dossier"]) + "_avant_") for d in os.listdir(os.path.dirname(r["dossier"]))))

print("\n=== 7) commandes")
print("   regler inconnu :", P.regler("xyz"))
print("   réflexe hors sujet :", P.traiter_reflexe("quelle heure est-il", "quelle heure est-il"))
j.ia_disponible = lambda: False
print("   réflexe :", P.traiter_reflexe("fais moi un portfolio", "fais-moi un portfolio pour mon BTS SIO SLAM")[:60], "…")
print("   réponse :", P.traiter_reflexe("non", "non")[:60], "…")
for _ in range(100):
    if not P.etat()["en_cours"]:
        break
    time.sleep(0.1)
e = P.etat()
print("   fini :", not e["en_cours"], "|", e["message"][:60], "| profil retenu :", e["profil"]["prenom"], e["profil"]["option"])

print("\n=== 8) sources, avec ton accord seulement (mémoire, PC, GitHub, pages, CV)")
maison = os.environ["HOME"]
projet = os.path.join(maison, "Documents", "GitHub", "gestion-stages")
os.makedirs(os.path.join(projet, ".git", "logs"), exist_ok=True)
os.makedirs(os.path.join(projet, "src"), exist_ok=True)
open(os.path.join(projet, "README.md"), "w", encoding="utf-8").write("# Gestion des stages\nApplication web PHP/MySQL pour suivre les stages du lycée.")
for n in ("index.php", "Stage.php", "app.js"):
    open(os.path.join(projet, "src", n), "w").write("x")
open(os.path.join(projet, ".env"), "w").write("MOT_DE_PASSE=secret123")
open(os.path.join(projet, ".git", "logs", "HEAD"), "w").write(
    "0000 1111 Flo <f@x> 1726000000 +0200\tcommit (initial): debut\n1111 2222 Flo <f@x> 1741000000 +0100\tcommit: fin\n")
os.makedirs(os.path.join(maison, "Documents", "node_modules", "piege"), exist_ok=True)
open(os.path.join(maison, "Documents", "rapport_stage_1A.txt"), "w", encoding="utf-8").write("Stage à la Mairie de Lyon du 02/06/2025 au 04/07/2025 : refonte du site.")
cv = os.path.join(maison, "cv_canva.txt")
open(cv, "w", encoding="utf-8").write("Flo Martin, étudiant BTS SIO SLAM. Certification Pix 2025.")
j._memoire.retenir("Je fais un BTS SIO option SLAM au lycée Exemple", "fait")
P._http_json = lambda url: [{"name": "quiz-flutter", "html_url": "https://github.com/flo-dev/quiz-flutter", "description": "Appli de quiz",
                             "language": "Dart", "created_at": "2025-01-10", "pushed_at": "2025-03-02", "fork": False},
                            {"name": "fork-de-qqn", "fork": True}]
import happy_recherche
happy_recherche.lire_page = lambda url: "Mon ancien site : projets de développement web, contact, CV " * 3
base = {"prenom": "Flo", "option": "SLAM", "github": "flo-dev", "liens": "https://exemple.org/moi", "cv": cv}

s = P.rassembler(P.nettoyer_profil({**base, "src_memoire": "", "src_pc": "", "src_web": ""}))
print("   tout refusé (hors CV donné) :", s["resumes"])
s = P.rassembler(P.nettoyer_profil({**base, "src_memoire": "oui", "src_pc": "oui", "src_web": "oui"}))
for r_ in s["resumes"]:
    print("   -", r_)
print("   projet vu :", [(d["nom"], d["langages"], d["git"]) for d in s["projets_pc"]])
print("   secret du .env jamais lu :", "secret123" not in s["texte"], "| node_modules ignoré :", "piege" not in s["texte"])
print("   rapport de stage lu :", "Mairie de Lyon" in s["texte"], "| GitHub sans les forks :", "fork-de-qqn" not in s["texte"])
print("   accord donné à la voix :", P.infos_depuis_demande("fais mon portfolio en regardant mon PC et mon GitHub"))

print("\n=== 9) sans IA, les projets trouvés deviennent des réalisations ; dates et lieux trouvés sont gardés")
j.ia_disponible = lambda: False
r = P.generer({**base, "nom": "Martin", "src_pc": "oui", "src_web": "oui"}, avec_ia=False)
c = json.load(open(os.path.join(r["dossier"], "contenu.json"), encoding="utf-8"))["contenu"]
print("   réalisations :", [x["titre"] for x in c["realisations"]][:4])
print("   sources du rapport :", len(r["rapport"]["sources"]))
lis = open(os.path.join(r["dossier"], "LISEZMOI.md"), encoding="utf-8").read()
print("   LISEZMOI cite les sources :", "Ce que HAPPY a utilisé" in lis and "GitHub" in lis)
cont, _reste = P.finaliser({"realisations": [{"titre": "Site de la mairie", "cadre": "stage1", "periode": "06/2025 à 07/2025",
                                             "lieu": "Mairie de Lyon", "competences": [3], "a_completer": False},
                                            {"titre": "Inventé", "cadre": "stage2", "periode": "01/2026 à 02/2026",
                                             "lieu": "Société Imaginaire", "competences": [2], "a_completer": False}]},
                           P.nettoyer_profil(base), s["texte"])
print("   trouvé gardé :", cont["realisations"][0]["lieu"], "|", cont["realisations"][0]["periode"])
print("   inventé retiré :", repr(cont["realisations"][1]["lieu"]), repr(cont["realisations"][1]["periode"]), "| à compléter :", cont["realisations"][1]["a_completer"])

print("\n=== 10) internet : seulement des propositions, utilisées une fois validées par toi")
print("   sans nom :", P.chercher_sur_moi(P.nettoyer_profil({"prenom": "Flo"}))["message"])
REQ = []
def faux_web(q, nombre=6):
    REQ.append(q)
    return [{"titre": "Flo Martin - Étudiant BTS SIO - Lycée Exemple | LinkedIn", "url": "https://fr.linkedin.com/in/flo-martin", "extrait": "BTS SIO SLAM"},
            {"titre": "Florence Martinez, boulangère", "url": "https://exemple.org/boulangerie", "extrait": "pains"},
            {"titre": "Projet de Flo Martin", "url": "https://exemple.org/projet#haut", "extrait": "application web"}]
P._chercher_web = faux_web
prof = P.nettoyer_profil({**base, "nom": "Martin", "etablissement": "Lycée Exemple", "src_recherche": "oui"})
r = P.chercher_sur_moi(prof)
print("   requêtes :", REQ)
print("   proposés :", [(x["url"], x["nom_present"]) for x in r["resultats"]])
s = P.rassembler({**prof, "src_memoire": ""})
print("   rien d'utilisé avant validation :", not any(x.startswith("Internet") for x in s["resumes"]))
PAGES = {"https://fr.linkedin.com/in/flo-martin": "S'identifier - Rejoindre LinkedIn",
         "https://exemple.org/projet": "Projet de Flo Martin : application web de gestion des absences en Symfony, 2025. " * 3}
happy_recherche.lire_page = lambda url: PAGES.get(url, "Impossible de joindre cette page.")
s = P.rassembler({**prof, "src_memoire": "", "valides": "https://fr.linkedin.com/in/flo-martin\nhttps://exemple.org/projet"})
print("   après validation :", [x for x in s["resumes"] if x.startswith("Internet")], "| mur LinkedIn ignoré :", "S'identifier" not in s["texte"])

print("\n=== 11) LinkedIn : navigateur de HAPPY, sinon export PDF")
lpdf = os.path.join(maison, "Profile.txt")
open(lpdf, "w", encoding="utf-8").write("Flo Martin. Expérience : stagiaire développeur, Mairie de Lyon, juin 2025.")
if j._navigateur is not None:
    j._navigateur.bibliotheque = lambda: False           # sans navigateur, partout : jamais de vraie fenêtre LinkedIn pendant les tests
s = P.rassembler({**prof, "src_memoire": "", "src_recherche": "", "src_linkedin": "oui", "linkedin_pdf": lpdf})
print("   ", [x for x in s["resumes"] if x.startswith("LinkedIn")])
print("   adresse du profil :", P._url_linkedin({"linkedin": "https://fr.linkedin.com/in/flo-martin?x=1"}), "|", P._url_linkedin({}))
print("   accord à la voix :", P.infos_depuis_demande("refais mon portfolio, cherche-moi sur internet et regarde mon LinkedIn"))

print("\n=== 12) CV de LinkedIn et coordonnées (proposées, affichées seulement si tu confirmes)")
print("   coordonnées lues :", P.coordonnees("Contact : flo.martin@mail.fr, 06.12.34.56.78 ; noreply@github.com ; +33 7 11 22 33 44"))
print("   téléphone nettoyé :", P._telephone("+33 6 12 34 56 78"), "|", repr(P._telephone("12 34")))
faux_pdf = os.path.join(maison, "Profile_LinkedIn.pdf")
open(faux_pdf, "wb").write(b"%PDF-1.4\n" + b"0" * 2000)
P.lire_linkedin = lambda p, dire=None, attente_connexion=0: {"texte": "Flo Martin - Développeur web - Mairie de Lyon",
                                                             "pdf": faux_pdf, "contact": "E-mail flo.martin@mail.fr Téléphone 06 12 34 56 78"}
j.ia_disponible = lambda: False
r = P.generer({**base, "nom": "Martin", "cv": "", "src_memoire": "", "src_linkedin": "oui"}, avec_ia=False)
d = r["dossier"]
print("   sources :", [x for x in r["rapport"]["sources"] if x.startswith("LinkedIn")])
print("   CV LinkedIn copié :", os.path.isfile(os.path.join(d, "documents", "cv.pdf")),
      "| bouton :", 'href="documents/cv.pdf">Mon CV' in open(os.path.join(d, "index.html"), encoding="utf-8").read())
print("   coordonnées proposées :", P.etat()["contact_trouve"])
print("   pas encore affichées :", "06 12 34 56 78" not in open(os.path.join(d, "contact.html"), encoding="utf-8").read())
print("   rappel en tête du reste à faire :", r["rapport"]["reste"][0][:60])
r2 = P.generer({**base, "nom": "Martin", "cv": "", "src_memoire": "", "src_linkedin": "", "email": "flo.martin@mail.fr", "telephone": "0612345678"}, avec_ia=False)
d2 = r2["dossier"]
contact = open(os.path.join(d2, "contact.html"), encoding="utf-8").read()
print("   après accord : mail", "mailto:flo.martin@mail.fr" in contact, "| téléphone", 'href="tel:0612345678"' in contact)
print("   sans PDF, CV rédigé par HAPPY :", os.path.isfile(os.path.join(d2, "cv.html")),
      'href="cv.html">Mon CV' in open(os.path.join(d2, "index.html"), encoding="utf-8").read(),
      "| coordonnées dans le CV :", "06 12 34 56 78" in open(os.path.join(d2, "cv.html"), encoding="utf-8").read())

print("\n=== 13) « fais-moi un portfolio » suffit : une seule question, puis HAPPY devine ce qui manque")
for _ in range(100):
    if not P.etat()["en_cours"]:
        break
    time.sleep(0.1)
pr = P.lire_profil(); pr["auto"] = ""; P.enregistrer_profil(pr)
print("   1re fois :", P.traiter_reflexe("x", "fais-moi un portfolio")[:70], "…")
print("   question affichée :", bool(P.etat()["question"]))
print("   « oui » :", P.traiter_reflexe("oui", "oui vas-y")[:60], "…")
for _ in range(200):
    if not P.etat()["en_cours"]:
        break
    time.sleep(0.1)
pr = P.lire_profil()
print("   retenu :", pr["auto"], "| sources activées :", [k for k in P.SOURCES_AUTO if pr[k] == "oui"])
print("   2e fois, pas de question :", not P.lancer(None, "refais mon portfolio").get("question"))
for _ in range(200):
    if not P.etat()["en_cours"]:
        break
    time.sleep(0.1)
q, faits = P.completer_profil(P.nettoyer_profil({"prenom": "Flo", "option": "SLAM"}),
                              {"nom": "Martin", "etablissement": "Lycée Inventé", "session": "2027", "github": "flo-dev"},
                              "Flo Martin, BTS SIO SLAM, session 2027, lycée Exemple")
print("   deviné et vérifié :", faits, "| établissement inventé ignoré :", q["etablissement"] == "")
open(os.path.join(projet, ".git", "config"), "w").write('[remote "origin"]\n\turl = https://github.com/flo-dev/gestion-stages.git\n')
print("   pseudo GitHub d'après .git/config :", P._decrire_projet(projet, time.monotonic() + 5)["github"])
s = P.rassembler(P.nettoyer_profil({"prenom": "Flo", "src_pc": "oui"}))
print("   proposé pour le profil :", s["deduit"])
print("   « oui » sans question en attente :", P.reponse_en_attente("oui"))
pr = P.lire_profil(); pr["auto"] = ""; P.enregistrer_profil(pr)
P.lancer(None, "fais-moi un portfolio")
print("   « oui » tapé dans l'Atelier ou le Chat :", P.reponse_en_attente("oui")["message"][:48], "…")
for _ in range(200):
    if not P.etat()["en_cours"]:
        break
    time.sleep(0.1)

print("\n=== 14) tout seul, depuis le CV LinkedIn : rien à compléter sur le site")
CV_TXT = ("Flo Martin - flo.martin@mail.fr - 06 12 34 56 78\nFORMATION\nBTS SIO option SLAM, Lycée Exemple, 2025-2027\n"
          "Baccalauréat STI2D, Lycée Voltaire, 2025\nEXPÉRIENCE\nStagiaire développeur web, Mairie de Lyon, 06/2026 - 07/2026 : "
          "refonte du site en Symfony\nLANGUES Anglais B2\nCERTIFICATIONS Pix 2025")
cv_li = os.path.join(maison, "cv_linkedin.txt")
open(cv_li, "w", encoding="utf-8").write(CV_TXT)
P._lire_document = (lambda orig: (lambda chemin, n: CV_TXT if chemin.endswith("cv_linkedin.pdf") else orig(chemin, n)))(P._lire_document)
pdf_li = os.path.join(maison, "cv_linkedin.pdf")
open(pdf_li, "wb").write(b"%PDF-1.4\n" + b"0" * 2000)
P.lire_linkedin = lambda p, dire=None, attente_connexion=0: {"texte": "Flo Martin", "pdf": pdf_li, "genre": "cv", "contact": ""}
P._chercher_web = lambda q, nombre=6: [
    {"titre": "Flo Martin – BTS SIO SLAM – Lycée Exemple", "url": "https://exemple.org/flo-bts", "extrait": "projets"},
    {"titre": "Flo Martin, plombier à Brest", "url": "https://exemple.org/plombier", "extrait": "dépannage"}]
PAGES["https://exemple.org/flo-bts"] = "Flo Martin, étudiant en BTS SIO SLAM au Lycée Exemple : projet Symfony de gestion des absences. " * 3
REDACTION.update({"formations": [{"diplome": "BTS SIO option SLAM", "etablissement": "Lycée Exemple", "periode": "2025-2027"},
                                 {"diplome": "Baccalauréat STI2D", "etablissement": "Lycée Voltaire", "periode": "2025"},
                                 {"diplome": "Licence pro", "etablissement": "Université Imaginaire", "periode": "2028"}],
                  "experiences": [{"poste": "Stagiaire développeur web", "entreprise": "Mairie de Lyon", "periode": "06/2026 - 07/2026",
                                   "missions": ["Refonte du site en Symfony"]},
                                  {"poste": "Vendeur", "entreprise": "Magasin Inventé", "periode": "2024"}],
                  "langues": ["Anglais : B2"], "profil": {"nom": "Martin", "etablissement": "Lycée Exemple", "session": "2027"}})
j.ia_disponible = lambda: True
pr = P.nettoyer_profil({"prenom": "Flo", "option": "SLAM", "auto": "oui"})
for k in P.SOURCES_AUTO:
    pr[k] = "oui"
P.enregistrer_profil(pr)
r = P.generer(P.lire_profil())
d = r["dossier"]
site = "".join(open(os.path.join(d, f), encoding="utf-8").read() for f in os.listdir(d) if f.endswith(".html"))
parcours = open(os.path.join(d, "parcours.html"), encoding="utf-8").read()
print("   message :", r["message"])
print("   aucun « À compléter » sur le site :", "compléter" not in site.lower())
print("   CV LinkedIn en téléchargement :", os.path.isfile(os.path.join(d, "documents", "cv.pdf")), "| pas de CV inventé :", not os.path.isfile(os.path.join(d, "cv.html")) or 'href="cv.html"' not in site)
print("   parcours du CV :", all(x in parcours for x in ("Lycée Voltaire", "Mairie de Lyon", "Anglais : B2")),
      "| inventés retirés :", "Imaginaire" not in parcours and "Magasin Inventé" not in parcours)
pr = P.lire_profil()
print("   profil complété tout seul :", pr["nom"], "|", pr["etablissement"], "|", pr["session"], "| contact :", pr["email"], pr["telephone"])
print("   internet : seulement le résultat sûr :", [x for x in r["rapport"]["sources"] if x.startswith("Internet")], "| plombier absent :", "plombier" not in site)
print("   aucune question en attente :", P.etat()["a_valider"] == [] and P.etat()["contact_trouve"] == {})

print("\n=== 15) HAPPY se renseigne : ce que sont les organisations du CV, et une vraie veille")
CV_TXT = CV_TXT.replace("Mairie de Lyon", "CAPI (Isère)")
REQUETES, VUS = [], {}
def web_15(q, nombre=6):
    REQUETES.append(q)
    if q.startswith("CAPI"):
        return [{"titre": "CAPI - Communauté d'Agglomération Porte de l'Isère", "url": "https://www.capi-agglo.fr",
                 "extrait": "La CAPI est une communauté d'agglomération de 22 communes autour de Bourgoin-Jallieu."}]
    if "actualité" in q:
        return [{"titre": "L'IA générative change le métier de développeur", "url": "https://journal.exemple/ia-dev", "extrait": "Étude 2026."}]
    return []
P._chercher_web = web_15
def creer_15(**k):
    contenu = k["messages"][-1]["content"]
    if "ORGANISATIONS et les SIGLES" in contenu:
        texte = json.dumps({"organisations": [{"nom": "CAPI", "indice": "Isère"}, {"nom": "Google", "indice": "inventé"}]})
    elif "membre d'un jury" in contenu:
        VUS["jury"] = "organisation décrite à tort" in contenu
        texte = json.dumps({"verdict": "ok", "points": []})
    else:
        if "Tu rédiges" in contenu:
            VUS["redaction"] = contenu
        red = dict(REDACTION, veille={"sujet": "L'intelligence artificielle dans le développement logiciel", "articles": [
            {"titre": "L'IA générative change le métier", "resume": "Ce qu'en dit l'étude.", "url": "https://journal.exemple/ia-dev"},
            {"titre": "Article inventé", "resume": "…", "url": "https://invente.exemple/x"}]},
                   experiences=[{"poste": "Stagiaire développeur web", "entreprise": "CAPI (Isère)", "periode": "06/2026 - 07/2026"}])
        texte = json.dumps(red, ensure_ascii=False)
    return NS(choices=[NS(message=NS(content=texte, tool_calls=None))], usage=None)
j.client_ia = NS(chat=NS(completions=NS(create=creer_15)), models=NS(list=lambda: NS(data=[])))
r = P.generer(P.lire_profil())
d = r["dossier"]
veille = open(os.path.join(d, "veille.html"), encoding="utf-8").read()
print("   recherches :", [re.sub(r"20\d\d", "AAAA", q) for q in REQUETES])
print("   le rédacteur sait ce qu'est la CAPI :", "communauté d'agglomération" in VUS["redaction"],
      "| règle « pour ce qu'elle est vraiment » :", "EST VRAIMENT" in VUS["redaction"], "| Google (absent du CV) pas cherché :", not any("Google" in q for q in REQUETES))
print("   sources :", [x for x in r["rapport"]["sources"] if x.startswith(("Renseigné", "Veille"))])
print("   le jury vérifie les organisations :", VUS.get("jury"))
print("   veille : vrai lien gardé", "https://journal.exemple/ia-dev" in veille, "| lien inventé retiré", "invente.exemple" not in veille)
