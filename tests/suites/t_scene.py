import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# La scène de l'atelier et la présentation : les phrases comprises, le projet créé, le secret respecté, l'ordre des étapes, l'arrêt.
import glob, json, os, shutil, sys, threading, time
os.environ["HOME"] = os.path.abspath("home_scene"); shutil.rmtree(os.environ["HOME"], ignore_errors=True); os.makedirs(os.environ["HOME"])
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE)
import happy as j
import happy_github as G
import happy_hologramme as H
import happy_projets as P
import happy_scene as S

j.CONFIG["prenom_utilisateur"] = "Flo"
EVT, FENETRE = [], []
j.HOOKS_INTERFACE.append(lambda t, d: EVT.append(d) if t == "holo_cmd" else None)


def fenetre(oui):                       # la fausse fenêtre : sa page est prête un instant après l'ouverture
    FENETRE.append(oui)
    if oui:
        H.regler("vivant", {}); threading.Timer(0.2, lambda: H.regler("pret")).start()


def page(t, d):                        # la fausse page répond comme la vraie : prête, puis l'atelier affiché
    if t == "holo_cmd" and d.get("cmd") == "presentation" and (d.get("acte") == "prepare" or d.get("cle") == "mark2"):
        threading.Timer(0.05, lambda: H.regler("presentation_prete" if d["acte"] == "prepare" else "presentation_vue")).start()


j.HOOKS_INTERFACE.append(page)
H.definir_fenetre(fenetre)
dire = lambda t: S.traiter_reflexe(t.lower(), t)


def attendre(cmd, s=3.0):
    fin = time.time() + s
    while time.time() < fin:
        for e in EVT:
            if e.get("cmd") == cmd:
                return e
        time.sleep(0.02)


print("=== 1) « Mark 2 », même mal transcrit")
print([S.modele_du_nom(x) for x in ("Mark 2", "Marc deux", "marque 2", "mark II", "Mark VII", "marc sept", "l'armure mark 2", "Marc de")])
print("rien d'autre :", [S.modele_du_nom(x) for x in ("Mark 20", "Marc", "site de Marc", "remarque 2", "Site du lycée")])

print("\n=== 2) les phrases qui ne concernent pas la scène passent leur chemin")
print([dire(x) for x in ("ouvre Spotify", "est-ce que tu es là demain ?", "ouvre le projet site du lycée", "présente-moi le théorème de Thalès", "oui", "non", "quel temps fait-il ?")], "| ouvert :", FENETRE)

print("\n=== 3) « t'es là ? » : l'atelier s'allume")
print(dire("Happy, t'es là ?")); time.sleep(0.6)
print("fenêtre :", FENETRE, "| la page saura par quoi commencer :", H.etat()["scene"], "| prête :", H.page_prete())
EVT.clear(); print(dire("tu es là Happy ?"), "| déjà ouvert, il se rallume :", bool(attendre("allumage")), "| pas de deuxième fenêtre :", FENETRE)

print("\n=== 4) un nouveau projet, son armure, son secret")
EVT.clear(); print(dire("Happy, ouvre un nouveau projet, appelle-le Marc deux"))
e = attendre("projet"); print({k: e[k] for k in ("nom", "nouveau", "modele", "modele_nom", "secret", "mains")}, "|", e["dossier"])
dossier = os.path.join(P.racine(), "Mark 2"); print("dossier créé :", os.path.isdir(dossier), "| dans la liste :", [p["nom"] for p in P.etat()["projets"]])
open(os.path.join(dossier, "plan.py"), "w").write("print('réacteur')\n")
EVT.clear(); print(dire("oui, sur ce PC uniquement, je ne veux pas qu'il tombe entre de mauvaises mains")); print(attendre("projet_acces"))
print("GitHub Manager :", {c: G._raison_exclusion(c, 20, G._prives(dossier)) for c in ("plan.py", "src/bras.py", "README.md")})
EVT.clear(); print(dire("ouvre le projet mark 2")); e = attendre("projet"); print("rouvert, pas recréé :", e["nouveau"], "| toujours secret :", e["secret"], "| dossiers :", sorted(os.listdir(P.racine())))

print("\n=== 5) en deux temps, avec un « non », avec les mains")
j.CONFIG["holo_mains_auto"] = True; EVT.clear()
print(dire("ouvre un nouveau projet")); print(dire("mark 7")); print("mains :", attendre("projet")["mains"])
EVT.clear(); print(dire("non merci")); print(attendre("projet_acces"), "| .happyprive :", os.path.exists(os.path.join(P.racine(), "Mark 7", ".happyprive")))
print(dire("oui"), "| la question est finie")
print(dire("ouvre un nouveau projet, appelle-le Site du lycée")); print(dire("ouvre un nouveau projet")); print(dire("jeu de l'oie"))
S._attente.update(quoi="secret", t=time.time() - 60, projet=P._lire()[0]); print("une minute plus tard, « oui » ne répond plus à la question :", dire("oui"))

print("\n=== 6) « présente-toi »")
liste = S.etapes(); print(len(liste), "étapes :", " ".join(x["cle"] for x in liste)); print("outils annoncés :", liste[-1]["sous"].split()[0] == str(len(j.TOOLS)), "|", liste[0]["dit"].replace("Bonsoir", "Bonjour"))
import happy_musique; vrais_fonds, happy_musique._fonds = happy_musique._fonds, lambda: []      # le vrai Spotify du PC ne s'ouvre pas
S.DUREE_MINI.clear(); S._fabriquer_voix = lambda t: ""; S.etapes = lambda vrai=S.etapes: [dict(x, dit="Oui.") for x in vrai()]
vrai_attendre = S._spectacle["stop"].wait; dodo = []
S._spectacle["stop"].wait = lambda s=None: (dodo.append(round(s, 1)), vrai_attendre(0.01))[1]
EVT.clear(); print(dire("Happy, présente-toi")); actes = [x.get("acte") for x in EVT if x["cmd"] == "presentation"]
print("début :", actes[0], "| étapes :", actes.count("etape"), "| fin :", actes[-1], "| dans l'ordre :", [x["n"] for x in EVT if x.get("acte") == "etape"] == list(range(len(liste))))
S._spectacle["stop"].wait = vrai_attendre
threading.Timer(0.6, lambda: H.regler("presentation_stop")).start(); EVT.clear(); t0 = time.time()
print("Échap :", dire("présente-toi"), "| tout de suite :", time.time() - t0 < 3, "| fin envoyée :", EVT[-1]["acte"], "| libre :", not S.en_cours())
S._spectacle["en_cours"] = True
print("pendant la présentation, une phrase au hasard ne coupe rien :", repr(j.decider_interruption("regarde la télé là-bas")), "| « stop » coupe :", j.decider_interruption("stop"))
S._spectacle["en_cours"] = False

print("\n=== 7) ce qui est annoncé est vrai")
lignes = sum(sum(1 for _ in open(f, encoding="utf-8", errors="replace")) for m in ("*.py", "web/*.js", "web/*.html", "web/*.css") for f in glob.glob(os.path.join(RACINE, m)))
print("lignes de code :", lignes >= S.LIGNES_CODE, "| écart raisonnable :", lignes - S.LIGNES_CODE < 25_000)
page = open(os.path.join(RACINE, "web", "holo-presentation.js"), encoding="utf-8").read()
print("chaque étape a son dessin :", all(f"  {c}: () =>" in page for c, *_ in S.ETAPES if c not in ("intro", "mark2", "fin")), "| vignettes signalées :", '"small", "", "Exemple"' in page)
for l in ("en", "es", "de", "ja"):
    t = json.load(open(os.path.join(RACINE, "web", "langues", l + ".json"), encoding="utf-8"))["textes"]
    print(l, "manque :", [x for c, titre, phrase, d in S.ETAPES for x in (titre, phrase) if x and x != "Mark 2" and x.strip(" ?.").replace("{nom}", "{0}") not in t])
j.CONFIG["langue"] = "en"; EN = [j._dans_ma_langue(d.format(nom="HAPPY", pour=" pour Flo")) for *_, d in S.ETAPES]
print("en anglais, rien ne reste en français :", [x for x in EN if any(m in f" {x} " for m in (" je ", " tu ", " et ", " ton ", "J'", "Je "))], "|", EN[0])
sys.stdout.flush();

print("\n=== la musique de la présentation")
import happy_musique as M
print("sans fichier :", (M.preparer(), M.lancer())[1], "|", os.path.isfile(os.path.join(RACINE, "web", *M.ORIGINALE.strip("/").split("/"))))
os.environ["USERPROFILE"] = os.environ["HOME"]            # Windows cherche le dossier personnel ici
dossier = os.path.join(os.environ["HOME"], "Music", "AC DC"); os.makedirs(dossier)
for nom in ("Back In Black (cover piano).mp3", "07 - Back_in_Black.MP3", "Back in Black.txt", "Highway to Hell.mp3"):
    open(os.path.join(dossier, nom), "wb").write(b"x" * 20000)
print("ton fichier :", (M.preparer(), M.lancer())[1], "|", os.path.basename(M._etat["fichier"]))


class Reponse:
    def _repondre(self, code, octets, type_): print("servi :", code, len(octets), type_)
    def _json(self, d, code=200): print("servi :", code, d)


M.servir(Reponse())
print(M.garder("virus.exe", b"x" * 20000), M.garder("vide.mp3", b""))
print(M.garder("n'importe quel nom.m4a", b"y" * 30000), "|", os.path.basename(M.chercher()), "|", M.etat())
j.CONFIG["presentation_musique"] = "aucune"; print("aucune :", repr((M.preparer(), M.lancer())[1])); M.servir(Reponse())

print("\n=== la même, par Spotify")
happy_musique._fonds = vrais_fonds
import happy_spotify as SP
j.CONFIG["presentation_musique"] = "auto"; APPELS, PREMIUM = [], [True]


def faux_api(methode, chemin, jeton, query=None, json_=None):
    if chemin == "/me/player/devices":
        return 200, {"devices": [{"id": "tel", "type": "Smartphone", "is_active": True, "volume_percent": 90}, {"id": "pc", "type": "Computer", "volume_percent": 60}]}
    APPELS.append((chemin.rsplit("/", 1)[-1], (query or {}).get("volume_percent", (json_ or {}).get("uris")), (query or {}).get("device_id")))
    return (204, {}) if PREMIUM[0] else (403, {"error": {"reason": "PREMIUM_REQUIRED"}})


SP._api, SP._jeton_valide = faux_api, lambda forcer=False: "jeton"
SP.etat = lambda: {"connecte": True, "premium": True}
print("dans les réglages :", M.etat()["texte"])
M.preparer(); print("rien ne joue avant le début :", APPELS == [], "|", M.par_spotify())
print("la page ne joue rien :", repr(M.lancer()), "| sur le PC, pas sur le téléphone :", APPELS)
APPELS.clear(); M.parle(True); time.sleep(.2); M.parle(True); time.sleep(.2); M.parle(False); time.sleep(.2); print("il parle, puis se tait :", [a[1] for a in APPELS])
APPELS.clear(); M.arreter(); time.sleep(.4); print("la fin :", [a[:2] for a in APPELS], "| oubliée :", not M.par_spotify())
PREMIUM[0] = False; M.preparer(); print("compte gratuit, HAPPY se débrouille :", M.lancer(), "|", M.etat()["texte"])
PREMIUM[0] = True; EVT.clear(); APPELS.clear(); S.ETAPES[:] = S.ETAPES[:1]; S.OUVERTURE = 0.1; S.DUREE_MINI["intro"] = 0.5
S._fabriquer_voix = lambda t: ""; print("la vraie présentation :", S.presenter()); time.sleep(.4)
print("  ", [e.get("musique") for e in EVT if e.get("acte") == "debut"], [a[0] for a in APPELS if a[0] in ("play", "pause")])

print("\n=== sans rien connecter : l'appli Spotify de Windows")
import happy_os


class Reglage:
    v = 0.8
    def GetMasterVolume(self): return self.v
    def SetMasterVolume(self, v, _): self.v = v; VOLUMES.append(round(v, 2))


class FauxPC:
    """Une fenêtre Spotify : fermee, vide, en lecture… Son titre est celui du morceau quand elle joue."""
    WINDOWS, _U = True, None
    def reduire_fenetre(self, h): self.reduite = True
    def garder_premier_plan(self, oui): self.garde = oui
    def __init__(self, titre=None, lien_joue=1, ecoute=True, bouton=False):
        self.titre, self.morceau, self.lien_joue, self.ecoute, self.bouton, self.liens = titre, "Queen - Bohemian Rhapsody", lien_joue, ecoute, bouton, 0
    def _fenetres(self): return [(3, "Un - autre", 9, "chrome.exe")] + ([(7, self.titre, 8, "Spotify.exe")] if self.titre else [])
    def commande_media(self, h, n): FAITS.append("fenêtre"); self.ecoute and self._bascule()
    def controle_media(self, a): FAITS.append("clavier"); self._bascule()
    def _bascule(self): self.titre = "Spotify Free" if " - " in self.titre else self.morceau
    def volumes_application(self, nom): return [REGLAGE]
    def presser_bouton(self, h, voulu):
        FAITS.append("bouton")
        if self.bouton and voulu("Lire Back In Black") and not voulu("Ajouter Back In Black aux Titres likés") and not voulu("Lire"): self._part()
        return self.bouton
    def _part(self): self.morceau = self.titre = "AC/DC - Back In Black"
    def lien(self, uri):
        self.liens += 1; joue = " - " in (self.titre or ""); FAITS.append("lien"); self.titre = self.titre or "Spotify Free"
        if self.liens >= self.lien_joue and not joue: self._part()


def jusqua(fini, s=15):                               # le fondu dure plus longtemps sur une machine lente : on attend sa fin
    limite = time.time() + s
    while time.time() < limite and not fini():
        time.sleep(.02)


vrai_pc, vrai_ouvrir, vrai_attendre = j._pc, happy_os.ouvrir_reduit, SP.FondAppli._attendre
SP.etat = lambda: {"connecte": False, "premium": None}; SP.FondAppli.possible = staticmethod(lambda: True)
SP.FondAppli._attendre = staticmethod(lambda c, s: vrai_attendre(c, min(s, .3)))
happy_os.ouvrir_reduit = lambda uri: j._pc.lien(uri); os.remove(M.chercher())
for f in glob.glob(os.path.join(os.environ["HOME"], "Music", "*", "*")): os.remove(f)
for quoi, faux in (("fermé", FauxPC()), ("à froid, le premier lien ne joue pas", FauxPC(lien_joue=2)), ("un autre morceau jouait", FauxPC("Queen - Bohemian Rhapsody")),
                   ("la fenêtre n'écoute pas", FauxPC("Spotify Free", ecoute=False)), ("il faut appuyer sur lecture", FauxPC("Spotify Free", lien_joue=99, bouton=True)), ("rien à faire", FauxPC("Spotify Free", lien_joue=99))):
    FAITS, VOLUMES, REGLAGE, j._pc = [], [], Reglage(), faux
    M.preparer(); print(f"{quoi} :", M.par_spotify(), "| en attente :", faux.titre, "|", " ".join(FAITS), "| réduit :", faux.reduite, "| premier plan rendu :", not faux.garde)
    musique = M.lancer(); print("   au début :", faux.titre, "| la page joue :", repr(musique))
    if M.par_spotify():
        time.sleep(.1); M.parle(True); jusqua(lambda: REGLAGE.v < .25); bas = REGLAGE.v; M.parle(False); jusqua(lambda: REGLAGE.v > .785); print("   il parle, il se tait :", round(bas, 2), round(REGLAGE.v, 2), end=" ")
        M.arreter(); jusqua(lambda: faux.titre == "Spotify Free" and REGLAGE.v == .8); print("| fin :", faux.titre, "| volume rendu :", REGLAGE.v, "| fondu :", min(VOLUMES) < .05)
    else:
        print("  ", M.souci(), "|", M.etat()["texte"] == M.souci()); EVT.clear(); print("  ", S.presenter())
j._pc, happy_os.ouvrir_reduit = vrai_pc, vrai_ouvrir
os._exit(0)
