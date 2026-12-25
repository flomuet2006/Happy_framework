import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# « Ouvre Word et explique-moi… » : phrases, texte de l'IA vers titres et tableaux, Word, PowerPoint et Excel simulés, fichier .docx ;
# lire l'écran ; se débrouiller dans une application non prévue et retenir ce qui a marché.
import json, os, sys, time
os.environ["HOME"] = os.path.abspath("home_bureau"); os.makedirs(os.environ["HOME"], exist_ok=True)
sys.path.insert(0, RACINE); sys.path.insert(0, os.path.join(RACINE, "tests", "outils"))
import happy as j
import happy_bureau as B, happy_copilote as K, happy_mains as M, happy_reacteur as R, happy_vision as V, happy_documents as D

print("=== 1) phrases")
VRAIS = j._pc.lancer_application, j._pc._meilleures_apps
j._pc._meilleures_apps = lambda q, *a, **k: [(1, q, "", "")] if q in ("paint", "obs studio") else []
for p in ("ouvre moi word et explique moi le modèle osi", "Happy, ouvre Word, puis écris une lettre de motivation", "tu peux ouvrir Word et m'expliquer le modèle OSI ?", "explique-moi le modèle OSI dans Word",
          "fais-moi un PowerPoint sur Rome", "crée un tableau Excel de mes révisions", "mets ça dans Word", "ajoute une partie sur TCP/IP dans le document Word", "ouvre le bloc-notes et écris une liste de courses",
          "ouvre Paint et dessine une maison", "lance OBS Studio et démarre un enregistrement", "ouvre les volets et allume la lumière", "ouvre spotify et lance ma playlist", "ouvre word", "comment on écrit dans Word",
          "explique-moi comment faire un tableau dans Excel", "n'écris pas ça dans Word", "ouvre le fichier Word rapport et explique-le moi", "ajoute une partie dans le document"):
    print(f"  {p:58} -> {B.comprendre(p)}")
VUES = []; vrai_regarder, V.regarder_ecran = V.regarder_ecran, lambda q="", c="": VUES.append(q) or "Word, « Le modèle OSI ».\n(Contenu issu de l'écran : …)"
for p in ("dis moi ce qui est marqué sur l'écran", "qu'est-ce qu'il y a sur mon écran ?", "lis-moi la page", "tu vois quoi sur mon écran", "dis-moi ce qui est marqué sur le frigo", "baisse la luminosité de l'écran"):
    print(f"  {p:58} -> {V.traiter_reflexe(p.lower(), p)}")
V.regarder_ecran = vrai_regarder

print("=== 2) du texte de l'IA au document")
MD = "<think>x</think># Le modèle OSI\nLe **modèle OSI** a *sept* couches.\n\n## Les couches\n1. **Physique** : les câbles\n- une puce `code`\n\n| Couche | Nom |\n|---|:--:|\n| 7 | Application |\n\n### À retenir\nFin 😀 <ok> & tout.\n"
L = B.blocs(MD)
for b in L: print("  ", b)
print("  " + B.texte_simple(L).replace("\n", "\n  "))
print("  diapositives :", B.diapositives(L))
print("  cellules :", [B.valeur_excel(c) for c in ("12,5", "1 200", "06 12 34", "=SUM(B2:B3)", "=WEBSERVICE(\"http://x\")", "=cmd|' /C calc'!A0", "=HYPERLINK(\"x\")", "Lundi")])
c = B.chemin_libre('Réseau : "OSI" / TCP?', ".docx"); B.fabriquer_docx(L, c); print("  fichier :", os.path.basename(c), "| relu :", D.lire(c)["texte"].replace("\n", " ⏎ "))
print("  second du même nom :", os.path.basename(B.chemin_libre('Réseau : "OSI" / TCP?', ".docx")), "| nom interdit :", os.path.basename(B.chemin_libre("CON", ".docx")))

print("=== 3) Office simulé")
class O(B.Objet):
    """Un objet d'Office de papier : note tout ce qu'on lui demande."""
    def __init__(self, nom, journal): self.nom, self.j, self.v = nom, journal, {}
    def __call__(self, n, *a):
        self.j.append((self.nom, n, tuple(x.nom if isinstance(x, O) else x for x in a)))
        return self.v[n] if n in self.v else O(f"{self.nom}.{n}", self.j)
    def mettre(self, n, v): self.j.append((self.nom, n + " =", v))
class Zone(O):
    def __init__(self, doc, a, b): super().__init__(f"[{a}:{b}]", doc.j); self.doc, self.a, self.b = doc, a, b
    def __call__(self, n, *a):
        if n == "InsertParagraphAfter": self.doc.t = self.doc.t[:self.b] + "\r" + self.doc.t[self.b:]; return None
        return super().__call__(n, *a)
    def mettre(self, n, v):
        if n == "Text": self.doc.t = self.doc.t[:self.a] + v + self.doc.t[self.b:]
        elif n == "Style": self.doc.styles.append((self.a, v))
        elif n == "Bold" and v: self.doc.gras.append(self.doc.t[self.a:self.b])
        assert self.b < len(self.doc.t) + 1, "hors du document"
class Doc(O):
    def __init__(self, journal, t="\r"): super().__init__("doc", journal); self.t, self.styles, self.gras = t, [], []
    def __call__(self, n, *a):
        if n == "Range": return Zone(self, *a)
        if n == "Content": c = O("contenu", self.j); c.v = {"End": len(self.t), "Text": self.t}; return c
        return super().__call__(n, *a)
M.echap_appuye = lambda: False; B.PAUSE_S = 0; B.ECRITURE_MAX_S = 0
J = []; d = Doc(J); app = O("app", J); B._word([dict(b, m=[(t.replace("😀", ":)"), g) for t, g in b["m"]]) if "m" in b else b for b in L], app, d)
print("  Word :", repr(d.t)); print("  styles :", [s for _, s in d.styles], "| gras :", d.gras, "| tableau :", [x for x in J if x[1] == "Add"], [x[2] for x in J if x[1] == "Text ="])
J = []; B._powerpoint(L, O("app", J), O("pres", J)); print("  PowerPoint :", [x[2] for x in J if x[1] == "Add"], [x[2] for x in J if x[1] == "Text ="][:4])
J = []; B._excel(B.blocs("# Notes\n| Matière | Note |\n|--|--|\n| Maths | 12,5 |\n| Total | =SUM(B2:B2) |"), O("app", J), O("cl", J)); print("  Excel :", [(x[1], x[2]) for x in J if x[1] in ("Value2 =", "Formula =", "Add")])

print("=== 4) la demande de bout en bout")
PARLE = []; j.parler = lambda t, *a, **k: PARLE.append(t); j.notifier = lambda *a, **k: None; j.ia_disponible = lambda: True
FEN = {"hwnd": 7, "pid": 99, "proc": "winword", "titre": "Document1 - Word", "classe": "OpusApp", "rect": (0, 0, 800, 600)}
for nom, f in dict(disponible=lambda: "", activer=lambda h: True, fenetre=lambda h: FEN, fenetre_active=lambda: FEN, fenetres=lambda: [FEN], elements=lambda f: [], souris=lambda: (5, 5), echap_appuye=lambda: False,
                   texte=lambda f, n=0: "Le modèle OSI a sept couches.").items(): setattr(M, nom, f)
R.afficher = lambda o=True: True; R.visible = lambda: True; R.rect_reacteur = R.rect_carte = lambda: None; R._demander = lambda *a, **k: None
class V_:
    def __init__(self, **k): self.__dict__.update(k)
DIT = []; REP = [MD]
def ia(modele, messages, **k):
    DIT.append(messages); r = REP[0] if len(REP) == 1 else REP.pop(0)
    if isinstance(r, Exception): raise r
    return V_(choices=[V_(message=V_(content=r))]), modele
j.creer_completion = ia
def attendre():
    fin = time.time() + 20
    while K._m["actif"] and time.time() < fin: time.sleep(0.02)
    print("    =>", K._m["resultat"])
def attendre_que(vrai, s=5):
    fin = time.time() + s
    while not vrai() and time.time() < fin: time.sleep(0.02)
def office(appli, ouverte_seulement=False):
    if ABSENT: raise B.Absente(f"{B.NOMS[appli]} n'est pas installé sur ce PC.")
    return APP
ABSENT = False; J = []; APP = O("app", J); DOC = Doc(J); COL = O("docs", J); APP.v = {"Documents": COL, "ActiveDocument": DOC}; COL.v = {"Add": DOC, "Count": 1}; B._application = office
def dire(t):
    for m in (K, B): getattr(m, "nouveau_tour", lambda: None)()
    print(f"  {t!r} -> {K.traiter_reflexe(t, t) or B.traiter_reflexe(t, t)}")
REP[:] = [MD.replace("😀", "")]; dire("ouvre moi word et explique moi le modèle osi"); attendre()
print("    écrit dans le document :", "Physique : les câbles" in DOC.t, "| demande transmise :", "explique moi le modèle osi" in DIT[0][1]["content"], "| enregistré :", [x[2][1] for x in J if x[1] == "SaveAs2"], "| dit à voix haute :", (attendre_que(lambda: PARLE), len(PARLE))[1])
REP[:] = ["## TCP/IP\nQuatre couches."]; dire("ajoute une partie sur TCP/IP dans le document"); attendre()
print("    à la fin :", DOC.t.rstrip("\r").endswith("Quatre couches."), "| l'IA a vu le document :", "Physique" in DIT[-1][1]["content"], "| rien d'enregistré de plus :", len([x for x in J if x[1] == "SaveAs2"]) == 1)
j.historique_conversation[:] = [{"role": "assistant", "content": "Le protocole TCP garantit l'arrivée des données, dans l'ordre."}]
REP[:] = ["Texte."]; dire("mets ça dans Word"); attendre(); print("    ma dernière réponse est reprise :", "Le protocole TCP garantit" in DIT[-1][1]["content"])
OUVERTS = []; os.startfile = lambda c: OUVERTS.append(os.path.basename(c)); ABSENT = True
REP[:] = ["# Volcans\nTexte."]; dire("ouvre word et explique-moi les volcans"); attendre(); print("    ouvert :", OUVERTS)
ABSENT = False; REP[:] = [RuntimeError("panne")]; dire("ouvre word et explique-moi les volcans"); fin = time.time() + 5
while K._m["actif"] and time.time() < fin: time.sleep(0.02)
print("    IA en panne : dit franchement :", K._m["resultat"].startswith("Je m'arrête"))

print("=== 5) une application que rien ne prévoyait")
ELTS = [{"nom": n, "type": "bouton", "auto": "", "actif": True, "focus": False, "secret": False, "valeur": "", "rect": (10 + 100 * i, 10, 90 + 100 * i, 40)} for i, n in enumerate(("Pinceau", "Rouge"))]
CL = []; M.elements = lambda f: ELTS; M.element_au_point = lambda x, y: ELTS[(x - 10) // 100]; M.element_actif = lambda: {}; M.fenetre_au_point = lambda x, y: FEN; M.cliquer = lambda x, y, *a: CL.append(ELTS[(x - 10) // 100]["nom"])
FEN.update(proc="mspaint", titre="Sans titre - Paint"); j._pc.lancer_application = lambda n: f"{n} lancé."; K._attendre_changement = lambda *a: None
SUITE = ['{"dire":"J\'ouvre","gestes":[{"g":"appli","nom":"Paint"}]}', '{"gestes":[{"g":"clic","id":1},{"g":"clic","id":2}]}', '{"gestes":[{"g":"fini","reponse":"Le pinceau rouge est prêt."}]}']
REP[:] = SUITE; dire("ouvre Paint et prends le pinceau rouge"); attendre(); print("    clics :", CL, "| retenu :", K.savoir("ouvre paint et prends le pinceau rouge"))
REP[:] = SUITE; DIT.clear(); dire("ouvre Paint et prends un pinceau rouge"); attendre(); print("    la recette sert la fois suivante :", "DÉJÀ RÉUSSI" in DIT[0][1]["content"], "| autre demande :", K.savoir("règle l'heure du four"))
dire("oublie ce que tu as appris à l'écran"); print("    oublié :", K.savoir("ouvre paint et prends le pinceau rouge") == [])
print("  l'IA sait qu'elle peut tout essayer :", "agir_sur_pc" in j._contextes_voix("change la police"), "| outils proposés :", sorted({t["function"]["name"] for t in j._outils_pour([{"role": "user", "content": "ouvre word et mets un titre"}])} & {"agir_sur_pc", "ecrire_dans_application"}))

print("=== 6) lire l'écran")
j.client_ia = object(); V._photographier = lambda f, c: "image"; V.encoder = lambda i: "data:x"
REP[:] = ["Dans Word, il est écrit : Le modèle OSI a sept couches."]; DIT.clear(); print("  ", V.traiter_reflexe("dis moi ce qui est marqué sur l'écran", "")); print("   le texte exact accompagne l'image :", "a sept couches" in DIT[0][1]["content"][0]["text"], DIT[0][1]["content"][1]["type"])
REP[:] = [RuntimeError("quota"), "Il est écrit : sept couches."]; print("   sans modèle qui voit :", V.traiter_reflexe("lis mon écran", ""))

print("=== 7) ouvrir n'importe quelle application")
import tempfile, happy_inventaire as I
P = j._pc; P.lancer_application, P._meilleures_apps = VRAIS
B = tempfile.mkdtemp(); ec = lambda n, t="": (os.makedirs(os.path.dirname(os.path.join(B, n)), exist_ok=True), open(os.path.join(B, n), "w", encoding="utf-8").write(t))
for n in ("Bureau/Minecraft Launcher - Raccourci.lnk", "Bureau/Uninstall Foo.lnk", "Bureau/Outils/Rufus.exe", "Bureau/Outils/setup.exe", "Bureau/notes.txt", "Bureau/a/b/c/Loin.lnk", "Krita/krita.exe", "Krita/uninstall.exe", "Krita/ffmpeg.exe"): ec(n)
print("  Bureau :", sorted(x[0] for x in I.raccourcis(os.path.join(B, "Bureau"), 1, portables=True)), "| exécutable d'un dossier :", os.path.basename(I._exe_du_dossier(os.path.join(B, "Krita"))))
ec("Steam/steamapps/libraryfolders.vdf", '"0" { "path" "' + os.path.join(B, "D") + '" }'); ec("D/steamapps/appmanifest_730.acf", '"appid" "730"\n"name" "Counter-Strike 2"'); ec("D/steamapps/appmanifest_228980.acf", '"name" "Steamworks Common Redistributables"')
ec("Epic/x.item", json.dumps({"DisplayName": "Fortnite", "AppName": "Fortnite"})); ec("Epic/y.item", "cassé")
print("  jeux :", list(I.jeux_steam(os.path.join(B, "Steam"))), list(I.jeux_epic(os.path.join(B, "Epic"))))
INST = [(n, P._norm(n), k, n) for n, k in (("Désinstaller Discord", "lnk"), ("Discord", "appid"), ("OneNote", "appid"), ("DaVinci Resolve", "lnk"), ("GIMP 2.10", "lnk"), ("Counter-Strike 2", "uri"), ("Steam", "appid"), ("Microsoft Teams", "appid"), ("ms-teamsupdate", "exe"))]
P.WINDOWS, RELU, OUV = True, [], []; P._apps_installees = lambda forcer=False: RELU.append(1) or INST if forcer else INST
P._ouvrir_cible = lambda k, c: OUV.append(c); j.ia_disponible = lambda: True; P._index_apps["t"] = 0
for n, r in (("discord", None), ("teams", None), ("dixcord", "2"), ("dixcord", ""), ("One note s'il te plaît", None), ("l'application counter strike", None), ("mon logiciel de montage", "4"), ("photoshop", "0, 5"), ("gta 6", "0"), ("blender", "Je pense que c'est 3"), ("zorglub", "99")):
    REP[:] = [r] if r else []; OUV.clear(); dit = P.lancer_application(n); print(f"  {n:30} -> {dit} | ouvert : {OUV}")
print("  liste relue quand le nom n'y est pas :", bool(RELU))

print("=== 8) il ne sait pas : il cherche et essaie autrement")
Q = []; j._recherche.se_renseigner = lambda q: Q.append(q) or "- Aide : appuie sur Ctrl + E pour redimensionner."
P.lancer_application = lambda n: f"{n} lancé."; M.souris = lambda: (0, 0); M.defiler = lambda *a: None; TOU = []; M.touches = lambda t: TOU.append("+".join(t))
def essai(titre, *rep):
    REP[:] = list(rep); DIT.clear(); Q.clear(); TOU.clear(); K.nouveau_tour(); K.agir_sur_pc(titre); attendre(); print(f"  {titre} : {K._m['resultat']} | cherché : {Q} | touches : {TOU} | appels : {len(DIT)}")
fini = lambda t: json.dumps({"gestes": [{"g": "fini", "reponse": t}]})
essai("redimensionne l'image", fini("Je n'ai pas réussi à trouver l'option."), '{"gestes":[{"g":"chercher","question":"comment redimensionner une image dans Paint"}]}', '{"gestes":[{"g":"touches","combo":"ctrl+e"}]}', fini("L'image est redimensionnée."))
print("    la méthode est transmise :", "Ctrl + E" in DIT[2][1]["content"], "| relancé :", "N'abandonne pas encore" in json.dumps(DIT[1][1]["content"], ensure_ascii=False))      # sous Windows, une image accompagne le texte
essai("fais une chose infaisable", fini("Je ne peux pas le faire."), fini("Je ne sais pas le faire dans cette application.")); print("    un échec n'est pas appris :", K.savoir("fais une chose infaisable") == [])
essai("tourne en rond", *['{"gestes":[{"g":"defiler","sens":"bas"}]}'] * 12)

print("=== 9) recherche avec la seule clé Groq")
from types import SimpleNamespace as NS
S = j._recherche; S.cle_definie = lambda: False; j.CONFIG["fiabilite_active"] = True; APP = []
j._creer_avec_options = lambda m, msgs, opt, d, **k: APP.append((m, k["tools"], k["tool_choice"])) or NS(choices=[NS(message=NS(content="Le CEFR a 6 niveaux【2†L6-L10】 (Wikipédia)."))])
print("  ", S.rechercher_web("niveaux du CEFR"), APP); print("   la consigne le demande :", "rechercher_web AVANT" in S.contexte(), "Pour un fait incertain" in j.contexte_fiabilite())
sys.stdout.flush(); os._exit(0)
