import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# Version du Microsoft Store (paquet MSIX) : le Store fait les mises à jour, et Windows lance HAPPY par StartupTask. Windows est simulé.
import os, sys, time, types
os.environ["HOME"] = os.path.abspath("home_store_%d" % int(time.time())); os.makedirs(os.environ["HOME"], exist_ok=True)
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE)
import happy as j, happy_os as O, happy_serveur as S, happy_systeme as Y

print("hors du Store :", O.paquet_store())
O.paquet_store = lambda: True
j.verifier_mise_a_jour = lambda: 1 / 0
S.CTRL.maj_verifier()
e = S.CTRL.maj_etat(); print("mise à jour :", e["etat"], "|", e["message"], "| installer :", S.CTRL.maj_installer()["ok"])

Y.WINDOWS = True
class Etat: DISABLED, DISABLED_BY_USER, ENABLED, DISABLED_BY_POLICY, ENABLED_BY_POLICY = range(5)
class Tache:
    state, refus = Etat.DISABLED, False
    async def request_enable_async(self): self.state = Etat.DISABLED_BY_USER if self.refus else Etat.ENABLED
    def disable(self): self.state = Etat.DISABLED
T = Tache(); NOMS = []
class StartupTask:
    @staticmethod
    async def get_async(nom): NOMS.append(nom); return T
for n in ("winrt", "winrt.windows", "winrt.windows.applicationmodel"): sys.modules[n] = types.ModuleType(n)
sys.modules["winrt.windows.applicationmodel"].__dict__.update(StartupTask=StartupTask, StartupTaskState=Etat)
print("démarrage :", Y.demarrage_actif(), "| activé :", Y.definir_demarrage(True), Y.demarrage_actif(), "| coupé :", Y.definir_demarrage(False), Y.demarrage_actif())
T.refus = True; print("refusé dans Windows :", Y.definir_demarrage(True), Y.demarrage_actif(), "| ancienne clé du registre laissée :", Y.migrer_demarrage(), "| tâche :", set(NOMS))
with open(os.path.join(RACINE, "store", "AppxManifest.xml"), encoding="utf-8") as f: print("même tâche dans le manifeste :", f'TaskId="{Y.TACHE_STORE}"' in f.read())
# Rien ne demande les droits administrateur : réparations, outils de Windows élevés, pilotes, démarrage, réveil du PC. Aucune commande n'est lancée.
import subprocess, happy_docteur as D, happy_scanner as C, happy_allumage as A, happy_mobile as M
LANCES = []
class Faux:
    returncode, stdout, stderr = 0, '{"ok": false, "refus": true}', ""
subprocess.run = lambda *a, **k: (LANCES.append(a[0]), Faux())[1]
subprocess.Popen = lambda *a, **k: LANCES.append(a[0])
os.startfile = lambda x, *a: LANCES.append(x)
def reco(i, admin): return D._reco(i, i, "", "", "aucun", admin)
CATS = {"disque": {"constats": [{"texte": "x", "niveau": "ok"}], "recos": [reco("vider_temp", False), reco("nettoyer_composants", True)]},
        "sante": {"constats": [], "recos": [reco("test_memoire", False), reco("restauration_systeme", False), reco("restaurer_pilote:x", False), reco("ouvrir_securite", False)]},
        "pilotes": {"constats": [], "recos": [reco("pilote_wu:x", True)]}}
print("réparations gardées :", {n: [r["id"] for r in c["recos"]] for n, c in D._sans_admin(CATS).items()})
MESURE = {"t": time.time(), "windows": True, "disques": [{"lettre": "C", "libre": 20 * D.GO, "total": 400 * D.GO}],
          "dossiers": {"temp_utilisateur": 2 * D.GO, "temp_windows": D.GO, "maj_windows": 3 * D.GO}}
def admins(): return sum(r["admin"] for c in D.analyser(MESURE)["categories"].values() for r in c["recos"])
print("réparations admin dans une analyse, Store :", admins(), end=" | "); O.paquet_store = lambda: False; print("version classique :", admins() > 0); O.paquet_store = lambda: True
D.WINDOWS = C.WINDOWS = True
print("script admin :", D._executer_admin([("x", "y")]), "| lancés :", LANCES)
try: C.commande_elevee("x.ps1")
except PermissionError as x: print("fenêtre d'autorisation :", x)
r = C.lire_demarrage(True); print("journal de démarrage avec autorisation :", r["ok"], "| lancés :", LANCES)
r = C.lire_demarrage(); print("journal refusé par Windows, bouton d'autorisation :", r.get("admin", False), "|", r["message"] == O.MSG_SANS_ADMIN)
LANCES.clear(); print("préparer le réveil :", A.preparer()["message"] == O.MSG_SANS_ADMIN, "| lancés :", LANCES)
print("pilotes :", D.regler("pilotes")["message"], "| à la voix :", D.traiter_reflexe("cherche des pilotes") == D.regler("pilotes")["message"], "| ouverts :", set(LANCES))
LANCES.clear(); M._chemin_tailscale = lambda: ""; M.ouvrir_lien = lambda u: print("Tailscale :", u.split("/download")[0]); M.shutil.which = lambda n: n; M.tailscale_installer(); print("lancés :", LANCES, "| interface :", D.etat()["sans_admin"])
# La voix reste sur le PC tant que l'accord n'est pas donné, même si la transcription locale était coupée avant, et même si elle est en panne.
import happy_ecoute as E, happy_conversation as V
ENVOIS = []
class Google:
    def recognize_google(self, *a, **k): ENVOIS.append("Google"); return "bonjour"
class Son: frame_data, sample_rate, sample_width = b"00", 16000, 2
E.installe = lambda: True
def panne(*a, **k): raise RuntimeError("en panne")
E.depuis_audio_sr = E.transcrire = panne
j._ecoute = E
def essais():
    ENVOIS.clear()
    for f in (lambda: j._reconnaitre_texte(Google(), Son()), lambda: V.transcrire_audio(b"x"), lambda: j._alternatives_google(Google(), Son())):
        try: f()
        except Exception: pass
    return sorted(set(ENVOIS))
class Groq:
    class audio:
        class transcriptions:
            @staticmethod
            def create(**k): ENVOIS.append("Groq"); return types.SimpleNamespace(text="bonjour", segments=[])
j.client_ia = Groq
S.CTRL.publier = lambda *a, **k: None
j.lister_micros = lambda: []
j.CONFIG["transcription_locale"] = "non"; print("voix, sans accord : envoyée à", essais(), "| accord à demander :", S.CTRL.audio_etat()["ecoute"]["accord_requis"])
r = S.CTRL.audio_regler({"cle": "transcription_locale", "valeur": False}); print("couper la transcription du PC sans accord :", r["ok"], "|", r["message"])
S.CTRL.audio_regler({"cle": "audio_en_ligne", "valeur": True}); print("après accord : envoyée à", essais())
E.charger = lambda *a, **k: None
S.CTRL.audio_regler({"cle": "transcription_locale", "valeur": True}); print("retour sur le PC : envoyée à", essais(), "| accord retiré :", j.CONFIG["audio_en_ligne_accord"] is None)
j._ecoute = None; print("sans happy_ecoute : envoyée à", essais())
j._ecoute = E; O.paquet_store = lambda: False; j.CONFIG["transcription_locale"] = "non"; print("version classique, inchangée : envoyée à", essais())
# Images : la version du Store n'en crée pas, par aucun chemin ; la version classique envoie la même demande qu'avant.
import happy_images as I, happy_social as SO, requests
DEMANDES = []
requests.get = lambda u, **k: (DEMANDES.append(k["params"].get("safe")), types.SimpleNamespace(status_code=500, headers={}, content=b""))[1]
def outil():
    c = types.SimpleNamespace(CONFIG={}, OUTILS_DISPONIBLES={}, TOOLS=[], GROUPES_OUTILS_MODULES=[]); I.enregistrer(c); return [*c.OUTILS_DISPONIBLES], len(c.TOOLS), len(c.GROUPES_OUTILS_MODULES)
O.paquet_store = lambda: True
print("images, Store :", I.generer("un logo bleu")["message"], "|", I.demande_chat("dessine-moi une image de chat"), "|", I.generer_image("un chat"), "| outil :", outil(), "| envoyées :", DEMANDES)
O.paquet_store = lambda: False; print("images, version classique : outil", outil(), end=" "); I.generer("un logo bleu"); print("| envoyées :", DEMANDES)
# Modèles 3D : ni sang ni nudité dans le Store, l'anatomie reste. La recherche en direct chez Sketchfab est simulée.
import happy_modeles3d as M3
MODELES = ["Bloody corpse", "Zombie", "Nude woman", "Venus de Milo", "Human heart anatomy, blood vessels", "Red blood cell", "Venus flytrap", "Dragon", "Essex car"]
vrais = [{"uid": "%032x" % n, "name": x, "license": {"slug": "by"}} for n, x in enumerate(MODELES)]
M3._licence_sketchfab = lambda l: "CC BY"; M3._sketchfab = lambda chemin, **k: {"results": vrais}
for store in (True, False):
    O.paquet_store = lambda: store; M3._direct_requetes.clear(); print("modèles 3D,", "Store :" if store else "version classique :", [f["nom"] for f in M3._chercher_sketchfab("x")])
os._exit(0)
