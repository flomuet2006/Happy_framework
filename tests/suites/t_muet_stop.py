import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# Boutons MICRO (micro coupé, même en veille), MUTE (voix coupée) et STOP (arrête voix, écoute, plan en cours) : sans micro réel.
import sys, os, time, threading
os.environ["HOME"] = os.path.abspath("home_muet_%d" % int(time.time())); os.makedirs(os.environ["HOME"], exist_ok=True)
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE", "JARVIS_SANS_BILAN"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE)
import happy as j
import happy_serveur as SJ
j._prononcer = lambda *a: None
j.VOIX_DISPONIBLE = True
j.SAFE_MODE_ACTIF = False
C = SJ.Controleur()
EV, TOASTS = [], []
C.publier = lambda t, **d: EV.append((t, d))
C._toast = lambda t, g="info": TOASTS.append(t)
C._sortie = lambda m: None

# la « veille » : une boucle factice qui attend d'être arrêtée (libère le micro quand arret_veille est posé)
VEILLES = []
def faux_reveil(arret=None):
    VEILLES.append(arret)
    while not arret.is_set():
        time.sleep(0.01)
    return None
j.attendre_mot_reveil = faux_reveil

def attendre(cond, t=30.0):
    fin = time.time() + t
    while time.time() < fin and not cond():
        time.sleep(0.01)
    return cond()

print("=== 1) état de départ")
print("   micro coupé :", C.micro_coupe, "| micro coupé (cœur) :", j.MICRO_COUPE.is_set(), "| photo.micro_coupe :", C.photo()["micro_coupe"])

print("\n=== 2) micro coupé en pleine veille : le micro est libéré")
print("   veille lancée :", C.basculer_veille(), "| boucle démarrée :", attendre(lambda: len(VEILLES) == 1))
print("   micro coupé ->", C.definir_micro_coupe(True), "| veille :", C.veille_active, "| arrêt demandé à la boucle :", VEILLES[0].is_set())
print("   événements :", [e for e in EV if e[0] in ("muet", "veille")])
print("   photo.micro_coupe :", C.photo()["micro_coupe"], "| cœur :", j.MICRO_COUPE.is_set())

print("\n=== 3) micro coupé : plus rien n'écoute")
print("   ecouter_micro ->", repr(j.ecouter_micro()))
print("   ecouter_suite ->", repr(j.ecouter_suite()))
print("   mot de réveil ignoré :", j._reveil_ignore())
print("   bouton Parler :", C.ecouter(), "| bouton Veille :", C.basculer_veille(), "| mode vocal :", C.definir_mode_vocal(True))
print("   messages :", sorted(set(t[:42] for t in TOASTS)))

print("\n=== 4) micro rendu : la veille reprend toute seule")
print("   micro coupé ->", C.definir_micro_coupe(False), "| cœur :", j.MICRO_COUPE.is_set())
print("   veille relancée :", C.veille_active, "| nouvelle boucle :", attendre(lambda: len(VEILLES) == 2), "| arrêtée :", VEILLES[1].is_set())
C.basculer_veille()
print("   sans veille avant le micro coupé -> après :", (C.definir_micro_coupe(True), C.definir_micro_coupe(False), C.veille_active))

print("\n=== 5) bascule sans valeur (le bouton)")
print("  ", C.definir_micro_coupe(None), C.definir_micro_coupe(None), "| deux fois la même valeur :", C.definir_micro_coupe(False), C.definir_micro_coupe(False))

print("\n=== 6) STOP")
ARRETS = []
j.arreter_parole = lambda: ARRETS.append("voix")
class FauxAgent:
    etat = "en_cours"
    def annuler(self):
        return "J'arrête après l'étape en cours."
j._agent = FauxAgent()
g0 = C._gen_stop
r = C.stop()
print("   résultat :", r, "| voix coupée :", ARRETS, "| génération +1 :", C._gen_stop == g0 + 1)
print("   ARRET_TOUR sans traitement :", j.ARRET_TOUR.is_set())
C.traitement_en_cours = True
C.stop()
print("   ARRET_TOUR pendant un traitement :", j.ARRET_TOUR.is_set())
DITS = []
j._sortie = lambda m: DITS.append(m)
j.parler("réponse tardive")
PRONONCES = []
j._prononcer = lambda a: PRONONCES.append(a)
j.parler("autre réponse tardive")
print("   texte encore affiché :", any("réponse tardive" in d for d in DITS), "| prononcé :", PRONONCES)
C.traitement_en_cours = False
j._agent = type("A", (), {"annuler": lambda self: "Aucun plan en attente."})()
print("   rien à arrêter ->", C.stop())
print("\n=== 6b) MUTE : la voix de HAPPY")
PRON = []
j._prononcer = lambda a: PRON.append(a)
j._sortie = lambda m: None
ARRETS.clear()
print("   départ :", C.voix_coupee, "| photo.muet :", C.photo()["muet"])
print("   mute ->", C.definir_voix_coupee(True), "| cœur :", j.VOIX_COUPEE.is_set(), "| voix en cours coupée :", ARRETS, "| micro intact :", C.micro_coupe, j.MICRO_COUPE.is_set())
j.parler("bonjour muet")
lecteur = j.LecteurPhrases(); lecteur.ajouter("phrase en flux"); time.sleep(0.1)
print("   parler + lecture en flux -> prononcé :", PRON, "| file du lecteur :", lecteur._nb)
lecteur.terminer(attendre=False)
print("   événement :", [e for e in EV if e[0] == "muet"])
j.ARRET_TOUR.clear()          # (le Stop de la section 6 avait posé ce drapeau)
print("   rétablir ->", C.definir_voix_coupee(None), "| cœur :", j.VOIX_COUPEE.is_set())
j.parler("bonjour voix")
print("   après rétablissement -> prononcé :", PRON)

print("\n=== 7) l'écoute en cours est jetée si on appuie sur Stop")
RECUS = []
ECOUTE, FIN = threading.Event(), threading.Event()
C._traiter = lambda texte, vocal=False: RECUS.append(texte) or True
C._suite_conversation = lambda arret: None
C.definir_etat = lambda e: None
def ecoute_longue(*a, **k):
    ECOUTE.set(); FIN.wait(30)
    return "ouvre la musique"
j.ecouter_micro = ecoute_longue
C._ecoute_en_cours = False
C.ecouter()
ECOUTE.wait(30)
C.stop(); FIN.set()
attendre(lambda: not C._ecoute_en_cours)
print("   phrase captée puis Stop -> traitée :", RECUS)
C._ecoute_en_cours = False
C.ecouter()
attendre(lambda: not C._ecoute_en_cours)
print("   sans Stop -> traitée :", RECUS)

print("\n=== 8) routes")
import inspect
src = inspect.getsource(SJ.Gestionnaire._api_post)
print("   /api/stop, /api/annuler, /api/muet, /api/micro présentes :", all(x in src for x in ('"/api/stop"', '"/api/annuler"', '"/api/muet"', '"/api/micro"')))

print("\n=== 9) le mot de réveil revient à l'ouverture, et survit à une panne du micro")
if C.veille_active: C.basculer_veille()
j.CONFIG["veille_au_demarrage"] = False; C.reprendre_veille(); print("   jamais allumé -> à l'ouverture :", C.veille_active)
C.basculer_veille(); print("   allumé : retenu", j.CONFIG["veille_au_demarrage"], "| et sur le disque", '"veille_au_demarrage": true' in open(os.path.join(j.DOSSIER_DONNEES, "config.json"), encoding="utf-8").read())
C.definir_micro_coupe(True); C.definir_micro_coupe(False); print("   micro coupé puis rendu : toujours retenu", j.CONFIG["veille_au_demarrage"], C.veille_active)
C.arret_veille.set(); C.veille_active = False; C.reprendre_veille(); print("   HAPPY rouvert ->", C.veille_active); C.basculer_veille(); print("   éteint : retenu aussi", j.CONFIG["veille_au_demarrage"])
C.PAUSE_MICRO, ESSAIS = .001, []; TOASTS.clear()
def micro_en_panne(arret=None):
    ESSAIS.append(1)
    return faux_reveil(arret) if len(ESSAIS) > 3 else None
j.attendre_mot_reveil = micro_en_panne; C.basculer_veille(); print("   micro perdu trois fois, l'écoute reprend :", attendre(lambda: len(ESSAIS) == 4), C.veille_active, TOASTS); C.basculer_veille()
j.attendre_mot_reveil = lambda arret=None: None; C.basculer_veille(); print("   micro absent pour de bon, il le dit :", attendre(lambda: not C.veille_active), TOASTS, "| retenu pour la prochaine fois :", j.CONFIG["veille_au_demarrage"])
print("FIN")
