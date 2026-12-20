import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# Mode PC façon assistant (happy_poste) : reprendre son poste, « préviens-moi quand… », remarques automatiques.
# Windows est simulé : fenêtres, processus, lancements et placements sont remplacés par des fonctions de test.
import sys, os, time, json, socket
os.environ["HOME"] = os.path.abspath("home_poste_%d" % int(time.time())); os.makedirs(os.environ["HOME"], exist_ok=True)
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE", "JARVIS_SANS_BRIEF"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE)
import happy as j
import happy_poste as P

j._prononcer = lambda texte: None
DITS, ALERTES = [], []
j.parler = lambda texte, *a, **k: DITS.append(texte)
j._alerter = lambda texte, **k: ALERTES.append((texte, k.get("urgent", False)))
HOME = os.environ["HOME"]
DOCS = os.path.join(HOME, "Documents"); os.makedirs(DOCS, exist_ok=True)
rapport = os.path.join(DOCS, "rapport stage.docx"); open(rapport, "w").close()
script = os.path.join(DOCS, "outil.py"); open(script, "w").close()
EXE = {n: os.path.join(HOME, n) for n in ("chrome.exe", "Code.exe", "WINWORD.EXE", "Spotify.exe")}
for chemin in EXE.values():
    open(chemin, "w").close()

FEN = {"l": []}
def fen(hwnd, pid, proc, rect, etat="normal"):
    return {"hwnd": hwnd, "pid": pid, "processus": proc, "rect": rect, "etat": etat}
INFOS = {1: {"exe": EXE["chrome.exe"], "args": ["--profile-directory=Default"]},
         2: {"exe": EXE["Code.exe"], "args": []},
         3: {"exe": EXE["WINWORD.EXE"], "args": ["/n", rapport, script]},
         4: {"exe": EXE["Spotify.exe"], "args": []},
         9: {"exe": "C:\\Windows\\explorer.exe", "args": []}}
P._fenetres = lambda: list(FEN["l"])
P._infos_processus = lambda pid: INFOS.get(pid, {"exe": "", "args": []})
LANCES, PLACES, PAR_NOM, DOCS_OUVERTS = [], [], [], []
P._lancer_exe = lambda exe, docs: LANCES.append((os.path.basename(exe), [os.path.basename(d) for d in docs]))
P._lancer_par_nom = lambda nom: (PAR_NOM.append(nom), "Je ne trouve pas d'application « %s »." % nom if nom == "Inconnue" else f"{nom} ouvert.")[1]
P._ouvrir_document = lambda c: DOCS_OUVERTS.append(os.path.basename(c))
P._placer = lambda hwnd, rect, etat: PLACES.append((hwnd, tuple(rect), etat))
P.time.sleep = lambda s: None
REMISE, PLACEMENTS = P._remettre_en_place, []
P._remettre_en_place = lambda inst, attente=20.0: PLACEMENTS.append(len(inst["applis"]))

print("=== 1. « je m'arrête » : ce que HAPPY retient")
FEN["l"] = [fen(11, 3, "WINWORD.EXE", [0, 0, 960, 1040]), fen(12, 1, "chrome.exe", [960, 0, 1920, 1040]),
            fen(13, 2, "Code.exe", [0, 0, 1920, 1040], "max"), fen(14, 1, "chrome.exe", [100, 100, 900, 700], "min"),
            fen(15, 9, "explorer.exe", [0, 0, 800, 600]), fen(16, 7, "HappyWeb.exe", [0, 0, 800, 600])]
print("documents sûrs seulement :", [os.path.basename(x) for x in P.documents_surs(["/n", rapport, script, "C:\\absent.docx", "-x"])])
print(j.traiter_commande("je m'arrête pour ce soir") and DITS[-1])
d = json.load(open(os.path.join(j.DOSSIER_DONNEES, P.FICHIER), encoding="utf-8"))["local"]
print("applis :", [(a["nom"], len(a["fenetres"]), [os.path.basename(x) for x in a["documents"]]) for a in d["applis"]],
      "| titres gardés :", any("titre" in f for a in d["applis"] for f in a["fenetres"]))
print("où j'en étais :", P.repondre("où j'en étais ?")[:70])

print("\n=== 2. « on reprend » sur ce PC : rouvre ce qui manque, remet les fenêtres")
FEN["l"] = [fen(21, 4, "Spotify.exe", [0, 0, 500, 500]), fen(22, 1, "chrome.exe", [0, 0, 10, 10])]
print(P.repondre("on reprend"))
print("lancés :", LANCES, "| par le nom :", PAR_NOM)
FEN["l"] = [fen(31, 3, "WINWORD.EXE", [5, 5, 50, 50]), fen(22, 1, "chrome.exe", [0, 0, 10, 10]), fen(23, 1, "chrome.exe", [0, 0, 10, 10]),
            fen(32, 2, "Code.exe", [5, 5, 50, 50])]
REMISE(P.choisir_poste(P._lire())[0], attente=0)
print("remise en place demandée :", PLACEMENTS, "| fenêtres remises (de l'arrière vers l'avant) :", PLACES)
print("tout déjà ouvert :", P.repondre("remets mon poste"))

print("\n=== 3. D'un PC à l'autre (Plusieurs PC)")
exp = P.exporter_groupe()
print("envoyé à l'autre PC :", sorted(exp), "| chemin .exe envoyé :", any("exe" in a for a in exp["applis"]))
autre = dict(exp, pc="PAVILION", t=time.time() + 3600)
autre["applis"] = exp["applis"] + [{"processus": "inconnue", "nom": "Inconnue", "documents": ["C:\\nulle-part\\x.docx", "C:\\x.exe"]}]
P.fusionner_groupe(autre)
P.fusionner_groupe(dict(autre, t=1.0))                        # plus ancien : ignoré
P.fusionner_groupe(dict(exp, pc=socket.gethostname()[:40]))    # soi-même : ignoré
print("postes des autres PC :", list(P._lire().get("autres", {})))
del LANCES[:], PAR_NOM[:], DOCS_OUVERTS[:]
FEN["l"] = [fen(41, 4, "Spotify.exe", [0, 0, 5, 5])]
print(P.repondre("on reprend"))
print("par le nom :", PAR_NOM, "| par chemin .exe :", LANCES, "| documents :", DOCS_OUVERTS)
plan = P.plan_reprise({"applis": [{"processus": "evil", "nom": "Evil", "exe": EXE["chrome.exe"], "documents": [script, rapport]}]}, set(), False)
print("exe d'un autre programme refusé :", plan)

print("\n=== 4. Phrases qui ne sont PAS pour le mode PC")
for q in ("dis-moi quand est le prochain match du PSG", "reprends la musique", "arrête la musique", "je reprends le cours demain", "on arrête là", "préviens-moi si mon disque passe sous 20 Go"):
    print(f"  {q!r} :", P.repondre(q))

print("\n=== 5. « préviens-moi quand… »")
dl = os.path.join(HOME, "Downloads"); os.makedirs(dl, exist_ok=True)
j.DOSSIER_SURVEILLE = dl
print(P.repondre("préviens-moi quand le téléchargement est fini"))
open(os.path.join(dl, "ubuntu.iso.crdownload"), "w").close()
print(P.repondre("préviens-moi quand le téléchargement est fini"))
print("encore en cours :", P.verifier_surveillances())
os.rename(os.path.join(dl, "ubuntu.iso.crdownload"), os.path.join(dl, "ubuntu.iso"))
print("fini :", P.verifier_surveillances(), "| restantes :", len(P._surveillances))
PROCS = {"l": [{"pid": 50, "nom": "Adobe Premiere Pro.exe", "cpu": 640.0, "mem": 20.0}, {"pid": 51, "nom": "chrome.exe", "cpu": 40.0, "mem": 30.0},
               {"pid": 4, "nom": "System", "cpu": 900.0, "mem": 1.0}]}
P._processus = lambda: [dict(p) for p in PROCS["l"]]
P._charge = lambda: (70.0, 60.0, 8)
print(P.repondre("dis-moi quand le rendu est terminé"))
print(P.repondre("préviens-moi quand Premiere se ferme"))
print(P.repondre("préviens-moi quand photoshop se ferme"))
print("liste :", P.repondre("quelles surveillances en cours ?"))
PROCS["l"][0]["cpu"] = 8.0
print("calme depuis 3 s :", P.verifier_surveillances())
for _ in range(4):
    r = P.verifier_surveillances()
print("calme depuis 15 s :", r)
PROCS["l"] = PROCS["l"][1:]
print("Premiere fermé :", P.verifier_surveillances())
print(P.repondre("préviens-moi quand le PC a fini de calculer"))
class FauxReseau:
    A = [{"mac": "9E:01", "nom": "Téléphone Claire", "present": False}, {"mac": "AA:02", "nom": "PS5-35AA16", "present": True}]
    ok = True
    def accredite(self): return self.ok
    def liste(self): return {"appareils": [dict(a) for a in self.A] + [{"mac": "MOI", "nom": "Ce PC", "moi": True, "present": True}]}
j._reseau = FauxReseau()
print(P.repondre("préviens-moi quand le téléphone de Claire arrive"))
print(P.repondre("préviens-moi quand la PS5-35AA16 se déconnecte"))
print(P.repondre("préviens-moi quand PS5-35AA16 arrive"))
FauxReseau.A[0]["present"] = True
print("Claire arrive :", P.verifier_surveillances())
print("\n--- « un appareil », « un téléphone » (phrases de Flo)")
FauxReseau.A[:] = [{"mac": "9E:01", "nom": "Téléphone Claire", "present": True, "privee": True},
                   {"mac": "AA:02", "nom": "PS5-35AA16", "present": False}, {"mac": "5E:03", "nom": "flo", "present": False, "privee": True}]
for q in ("préviens moi quand un téléphone se connecte au réseau de la maison", "justement previens moi quand un appareil arrive sur le wifi",
          "préviens moi quand une nouvelle connexion est détécté", "dis-moi dès que quelqu'un se connecte"):
    print(f"  {q!r} :", P.repondre(q)[:75])
FauxReseau.A[1]["present"] = True
print("la PS5 s'allume :", P.verifier_surveillances(), "| restantes :", [x["genre"] for x in P._surveillances])
FauxReseau.A[2]["present"] = True
print("flo revient :", P.verifier_surveillances(), "| restantes :", len(P._surveillances))
FauxReseau.A.append({"mac": "DE:AD", "nom": "Téléphone ou tablette (Host-007)", "present": True, "privee": True, "connu": False})
print("inconnu :", P.repondre("préviens-moi quand un appareil se connecte")[:40], P.verifier_surveillances())
FauxReseau.ok = False
print("sans accréditation :", P.repondre("préviens-moi quand Téléphone Claire part"), "|", P.repondre("préviens-moi quand un appareil se connecte")[:50])
print("annuler :", P.repondre("annule les surveillances"), "| restantes :", len(P._surveillances))
P._surveillances.append({"genre": "processus", "noms": ["chrome.exe"], "nom": "Chrome", "t": time.time() - 13 * 3600, "texte": "x"})
print("surveillance de plus de 12 h oubliée :", P.verifier_surveillances(), len(P._surveillances))

print("\n=== 6. Il remarque tout seul")
print("dialogue d'erreur :", P.remarquer_erreur({"hwnd": 7, "titre": "Erreur", "classe": "#32770", "processus": "setup.exe"}, 1000.0))
print("même fenêtre, 2 min après :", P.remarquer_erreur({"hwnd": 7, "titre": "Erreur", "classe": "#32770", "processus": "setup.exe"}, 1120.0))
print("appli figée :", P.remarquer_erreur({"hwnd": 8, "titre": "Word (Ne répond pas)", "classe": "OpusApp", "processus": "WINWORD.EXE"}, 1000.0)[:60])
print("onglet Chrome sur les exceptions :", P.remarquer_erreur({"hwnd": 9, "titre": "Python exception handling - Google Chrome", "classe": "Chrome_WidgetWin_1", "processus": "chrome.exe"}, 1000.0))
print("fichier erreurs.txt dans VS Code :", P.remarquer_erreur({"hwnd": 10, "titre": "erreurs.txt - HAPPY - Visual Studio Code", "classe": "Chrome_WidgetWin_1", "processus": "Code.exe"}, 1000.0))
print("appli qui plante :", P.remarquer_erreur({"hwnd": 11, "titre": "Fatal error", "classe": "Qt5QWindowIcon", "processus": "jeu.exe"}, 1000.0) is not None)
class FauxVision:
    def regarder_ecran(self, question, cible): return f"[vision {cible}] " + question[:60]
j._vision = FauxVision()
print(P.repondre("explique l'erreur"))
procs = [{"pid": 60, "nom": "chrome.exe", "cpu": 520.0, "mem": 35.0}, {"pid": 61, "nom": "Discord.exe", "cpu": 30.0, "mem": 8.0},
         {"pid": 4, "nom": "System", "cpu": 700.0, "mem": 1.0}]
r = None
for k in range(9):
    r = P.remarquer_charge(95.0, 60.0, procs, 8, 5000.0 + 3 * k) or r
print("PC qui rame :", r)
print("pas deux fois en 30 min :", P.remarquer_charge(95.0, 60.0, procs, 8, 5100.0))
P._remarques.update(charge=[], charge_t=0.0)
r = None
for k in range(9):
    r = P.remarquer_charge(30.0, 95.0, procs, 8, 9000.0 + 3 * k) or r
print("mémoire pleine :", r)
P._remarques.update(charge=[], charge_t=0.0)
print("pic de 10 s : rien :", [P.remarquer_charge(c, 50.0, procs, 8, 20000.0 + 3 * k) for k, c in enumerate([99, 99, 99, 20, 99, 99, 99, 99, 99])][-1])
routines = {"mode travail": {"nom": "mode travail", "etapes": [{"outil": "lancer_application", "arguments": {"nom": "visual studio code"}}, {"outil": "regler_volume", "arguments": {"niveau": 30}}]}}
print("1er regard :", P.remarquer_routine([{"pid": 1, "nom": "chrome.exe"}], routines, "2026-12-18"))
print("VS Code s'ouvre :", P.remarquer_routine([{"pid": 1, "nom": "chrome.exe"}, {"pid": 2, "nom": "Code.exe"}], routines, "2026-12-18"))
P.remarquer_routine([{"pid": 1, "nom": "chrome.exe"}], routines, "2026-12-18")
print("rouvert le même jour :", P.remarquer_routine([{"pid": 1, "nom": "chrome.exe"}, {"pid": 3, "nom": "Code.exe"}], routines, "2026-12-18"))
P.remarquer_routine([{"pid": 1, "nom": "chrome.exe"}], routines, "2026-12-19")
print("le lendemain :", P.remarquer_routine([{"pid": 1, "nom": "chrome.exe"}, {"pid": 3, "nom": "Code.exe"}], routines, "2026-12-19") is not None)

print("\n=== 7. Un tour de la boucle : alertes adaptées, téléphone prévenu pour les surveillances")
del ALERTES[:]
P._surveillances[:] = [{"genre": "processus", "noms": ["absent.exe"], "nom": "Absent", "t": time.time(), "texte": "x"}]
P._avant = lambda: {"hwnd": 99, "titre": "Erreur de copie", "classe": "#32770", "processus": "explorer.exe"}
P._un_tour(time.time())
print(ALERTES)
j.CONFIG["poste_remarques"] = False
del ALERTES[:]
P._avant = lambda: {"hwnd": 98, "titre": "Erreur", "classe": "#32770", "processus": "x.exe"}
P._un_tour(time.time())
print("remarques coupées :", ALERTES)
print("ancienne alerte de charge (sans nom d'appli) remplacée :", j._poste is not None)


print("\n=== 8. N'importe quelle formulation : l'IA a les outils")
FauxReseau.ok = True
FauxReseau.A[:] = [{"mac": "9E:01", "nom": "Téléphone Claire", "present": False, "privee": True}]
P._surveillances.clear()
for q in ("tu pourrais me faire signe si quelqu'un d'autre rejoint ma box ?", "j'aimerais savoir le moment où mon jeu aura fini de s'installer",
          "bon je file, à demain", "remets tout comme hier", "mon appli vient de planter, c'est quoi ce message ?"):
    print(f"  {q!r} -> réflexe : {P.repondre(q)!r} | outils proposés à l'IA :",
          sorted(n for n in (t["function"]["name"] for t in j._outils_pour([{"role": "user", "content": q}])) if n in P._NOMS_OUTILS))
print("appel de l'IA :", j.OUTILS_DISPONIBLES["prevenir_quand"](genre="nouvel_appareil"))
print("appel de l'IA :", j.OUTILS_DISPONIBLES["prevenir_quand"](genre="appareil_arrive", cible="Téléphone Claire"))
print("appel de l'IA :", j.OUTILS_DISPONIBLES["prevenir_quand"](genre="appli_fermee"), "|", j.OUTILS_DISPONIBLES["prevenir_quand"](genre="meteo"))
print("liste :", j.OUTILS_DISPONIBLES["lister_attentes"]())
print("annuler :", j.OUTILS_DISPONIBLES["annuler_attentes"](), "|", j.OUTILS_DISPONIBLES["annuler_attentes"]())
print("depuis le téléphone :", sorted(n for n in P._NOMS_OUTILS if n in j.OUTILS_DISTANT))
print("phrase non reconnue : le réflexe laisse la main :", P.repondre("préviens-moi quand ma pizza est prête"))
