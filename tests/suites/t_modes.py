import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# 9.7 : modes de vie (Perso, Travail, Concentration, Silence, Nuit) : réglages appliqués d'un coup,
# réglages Perso remis à l'identique au retour, retour automatique après une durée, commandes à la voix.
import sys, os, time
os.environ["HOME"] = os.path.abspath("home_modes_%d" % int(time.time())); os.makedirs(os.environ["HOME"], exist_ok=True)
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE)
import happy as j
import happy_modes as M
j.notifier = lambda *a, **k: None
PUBLIE = []
j.HOOKS_INTERFACE.append(lambda type_, d: PUBLIE.append((type_, d.get("actuel"))))


class FauxProactif:              # le vrai module d'alertes n'est pas lancé pendant le test
    _silence_jusqua = 0.0

    @classmethod
    def mode_silencieux(cls, minutes=60):
        cls._silence_jusqua = time.time() + minutes * 60 if minutes else 0.0

    @classmethod
    def niveau(cls):
        return "silence" if cls._silence_jusqua > time.time() else "normal"

    @staticmethod
    def differer(texte, urgent=False):
        pass


j._proactif = FauxProactif
VOIX = {"coupee": False}
j.leviers_modes = {"voix": (lambda: not VOIX["coupee"], lambda v: VOIX.update(coupee=not v))}


def leviers():
    return " ".join(f"{k}={'oui' if v else 'non'}" for k, v in M._instantane().items())


print("=== 1. Les cinq modes")
print([m["nom"] for m in M.etat()["modes"]], "| actuel :", M.etat()["nom"])

print("\n=== 2. Tes réglages Perso (proposer des choses : non)")
j.CONFIG["proactif_actif"] = False
j.CONFIG["conversation_continue"] = True
print("perso :", leviers())

print("\n=== 3. Mode Concentration")
r = M.choisir("concentration")
print(r["message"])
print("concentration :", leviers())
print("mémorisé :", sorted(j.CONFIG["mode_vie_avant"].items()))

print("\n=== 4. Concentration -> Travail (part de tes réglages Perso)")
M.choisir("travail")
print("travail :", leviers())
print("consigne au modèle :", "MODE TRAVAIL" in j._consignes.contexte("bonjour"))

print("\n=== 5. Retour en Perso : tout est remis comme avant")
M.choisir("perso")
print("perso :", leviers(), "| mémoire effacée :", "mode_vie_avant" not in j.CONFIG)
print("consigne au modèle :", repr(j._consignes.contexte("bonjour")))

print("\n=== 6. Durée : retour automatique au mode précédent, annoncé comme un minuteur")
ANNONCES = []
j.pousser_alerte = lambda texte, *a, **k: ANNONCES.append("alerte : " + texte)
j.parler = lambda texte, *a, **k: ANNONCES.append("voix : " + texte)
M.choisir("travail")
M.choisir("silence", 0.01)            # 0,6 seconde
print("pendant :", M.actuel(), "| fin prévue :", M.etat()["fin"] is not None)
def jusqua(f, s=30):                       # attend un résultat au lieu d'un temps fixe (serveur de tests parfois très lent)
    fin = time.time() + s
    while time.time() < fin and not f():
        time.sleep(0.03)


jusqua(lambda: len(ANNONCES) == 2)
print("après :", M.actuel(), "|", ANNONCES)
M.choisir("perso")

print("\n=== 7. À la voix")
for phrase in ["passe en mode nuit", "quel mode ?", "mode concentration pendant 50 minutes", "mets-toi en mode travail pour 2 h",
               "reviens en mode normal", "le mode nuit de mon téléphone ne marche plus", "mode inconnu", "active le mode focus"]:
    rep = M.traiter_reflexe(phrase)
    print(f"{phrase!r} -> {rep!r} | actuel : {M.actuel()} | fin : {'oui' if M.etat()['fin'] else 'non'}")
M.choisir("perso")
print("-- dans HAPPY, où le Pomodoro, les routines et le mode silencieux des alertes écoutent aussi")
def dire(phrase):                         # comme happy.py : le premier module qui comprend répond
    for m in j.MODULES:
        rep = m.traiter_reflexe(phrase.lower(), phrase) if hasattr(m, "traiter_reflexe") else None
        if rep:
            break
    print(f"{phrase!r} -> {rep!r} | {M.actuel()}, {M.etat()['duree'] // 60} min | séance : {j._focus.etat()['actif']}")
vraie, j._proactif = j._proactif, sys.modules["happy_proactif"]
for phrase in ["mode concentration pendant 50 minutes", "arrête le mode concentration", "mode concentration pour une heure et demie",
               "sors du mode concentration", "mode concentration de 50 minutes sur la révision UML", "arrête le mode concentration",
               "arrête le mode nuit", "mode silence", "désactive le mode silencieux", "mode silencieux pendant 2 heures", "désactive le mode silencieux"]:
    dire(phrase)
print(j._routines.creer_routine("travail", [{"outil": "regler_volume", "arguments": {"action": "regler", "niveau": 30}}]))
for phrase in ["mode travail pendant 2 h", "mode perso", "lance la routine travail"]:
    dire(phrase)
j._proactif = vraie
M.choisir("perso")

print("\n=== 8. Mode inconnu refusé, interface prévenue")
print(M.choisir("vacances")["ok"])
print("publié :", [p for p in PUBLIE if p[0] == "mode"][-3:])

print("\n=== 9. Reprise au démarrage")
j.CONFIG["mode_vie"] = "nuit"
j.CONFIG["mode_vie_avant"] = {"voix": True, "discret": False, "proactif_actif": False, "conversation_continue": True}
VOIX["coupee"] = False
M.reappliquer()
print("nuit reprise :", leviers())
M.choisir("perso")
print("perso :", leviers())

print("\n=== 10. Nuit automatique (heures calmes : 23:00 -> 07:00 par défaut)")
import datetime as dt
D = lambda jour, h, mi=0: dt.datetime(2026, 12, jour, h, mi)
j.CONFIG.pop("nuit_auto_derniere", None)
print("désactivée, 23:30 :", M.verifier_nuit_auto(D(17, 23, 30)), "| actuel :", M.actuel())
j.CONFIG["mode_nuit_auto"] = True
M.choisir("travail")
print("22:59 :", M.verifier_nuit_auto(D(17, 22, 59)), "| actuel :", M.actuel())
print("23:00 :", M.verifier_nuit_auto(D(17, 23, 0)), "| actuel :", M.actuel(), "| retour prévu :", j.CONFIG.get("nuit_auto_en_cours"))
print("03:00 :", M.verifier_nuit_auto(D(18, 3, 0)), "| actuel :", M.actuel())
print("07:00 :", M.verifier_nuit_auto(D(18, 7, 0)), "| actuel :", M.actuel(), "| retour effacé :", "nuit_auto_en_cours" not in j.CONFIG)

print("\n=== 11. Ton choix pendant la nuit est respecté")
print("23:10 :", M.verifier_nuit_auto(D(18, 23, 10)), "| actuel :", M.actuel())
M.choisir("silence")
print("tu choisis Silence, retour annulé :", "nuit_auto_en_cours" not in j.CONFIG)
print("23:30 :", M.verifier_nuit_auto(D(18, 23, 30)), "| 02:00 :", M.verifier_nuit_auto(D(19, 2, 0)), "| actuel :", M.actuel())
print("07:05 :", M.verifier_nuit_auto(D(19, 7, 5)), "| actuel :", M.actuel())
M.choisir("perso")

print("\n=== 12. À la voix et dans l'interface")
# (activer vérifie tout de suite l'heure RÉELLE : on note que cette nuit est déjà passée, pour un test stable à toute heure)
_n = dt.datetime.now(); _debut = M._plage()[0]
j.CONFIG["nuit_auto_derniere"] = (_n.date() - dt.timedelta(days=1 if _n.time() < _debut else 0)).isoformat()
for phrase in ["désactive la nuit automatique", "active la nuit automatique"]:
    print(f"{phrase!r} -> {M.traiter_reflexe(phrase)!r}")
e = M.etat()
print("état :", e["nuit_auto"], e["plage"])
print(M.regler_nuit_auto(False)["message"], "| réglage :", j.CONFIG["mode_nuit_auto"])

print("\n=== 13. Geste 🤟 : mode suivant")
import happy_gestes as G
G._core = G._core or j
j._modes = M
print("geste ILoveYou :", G.ACTIONS["ILoveYou"])
for _ in range(5):
    print(G.executer("mode"), "| actuel :", M.actuel())
M.choisir("perso")

# ------------------------------------------------------------------ 10.2 : réglages propres à chaque mode
print("\n=== 14. Réglages d'origine de chaque mode")
for m in M.etat()["modes"]:
    print(f"{m['nom']:<14}", " ".join(f"{k}={ {True: 'oui', False: 'non'}.get(v, v)}" for k, v in m["reglages"].items()))

print("\n=== 15. Changer un réglage, puis revenir à l'origine")
r = M.action({"action": "regler", "mode": "travail", "cle": "volume", "valeur": 60})
print("travail à 60 % :", r["ok"], M.valeurs("travail")["volume"], "| signalé comme changé :", [m["id"] for m in r["modes"] if m["change"]])
for mode, cle, valeur in [("travail", "volume", 140), ("travail", "volume", "fort"), ("travail", "luminosite", 5), ("travail", "detail", "roman"),
                          ("travail", "couleur", "<script>"), ("travail", "discret", False), ("perso", "voix", False), ("vacances", "volume", 50)]:
    print(f"refusé, {mode} {cle}={valeur!r} :", M.action({"action": "regler", "mode": mode, "cle": cle, "valeur": valeur})["message"])
M.choisir("travail")
M.action({"action": "regler", "mode": "travail", "cle": "voix", "valeur": False})
print("la voix coupée dans Travail agit tout de suite :", not M._lire("voix"))
print(M.action({"action": "origine", "mode": "travail"})["message"], "| voix :", M._lire("voix"), "| gardé :", j.CONFIG["modes_reglages"])
M.choisir("perso")

print("\n=== 16. Longueur des réponses et ton, dits au modèle")
for mode in M.ORDRE:
    M.choisir(mode)
    print(f"{mode} :", M.contexte().strip() or "(rien)")
M.choisir("perso")
M.regler("perso", "detail", "detaille")
print("perso détaillé :", M.contexte().strip())
M.remettre_origine("perso")

print("\n=== 17. Notifications mises de côté")
import happy_serveur as S
C = S.CTRL
VUES = []
C.publier = lambda type_, **d: VUES.append((type_, d.get("genre"), d.get("texte"))) if type_ in ("toast", "notification") else None
j.notifier = lambda texte, genre="alerte": C._notification(texte, genre)
for mode in M.ORDRE:
    M.choisir(mode)
    del VUES[:]
    C._geste = float("-inf")
    for genre in ("info", "alerte", "erreur", "minuteur", "urgent"):
        C._notification(genre, genre)
    print(f"{mode} : affichées", [t for ty, _, t in VUES if ty == "toast"], "| de côté", [t for ty, _, t in VUES if ty == "notification"])
del VUES[:]
M.choisir("perso")
print("en revenant :", VUES)
print("toutes gardées dans la liste :", sum(n["texte"] in ("info", "alerte", "erreur", "minuteur", "urgent") for n in C.notifs) == 25)
M.choisir("nuit")
del VUES[:]
C._geste = time.monotonic()
C._notification("Réponse à ton clic", "info")
print("juste après ton clic, affichée :", [t for ty, _, t in VUES if ty == "toast"])
C._geste = float("-inf")
j._alerter("Batterie critique", urgent=True, pousser=False)
j._alerter("Nouveau fichier détecté dans Téléchargements : x.pdf.", genre="info")
print("la nuit :", [(ty, t) for ty, _, t in VUES[1:]])
M.choisir("perso")

print("\n=== 18. Tâches : ce qui passe devant dans chaque mode")
J = dt.date(2026, 12, 23)
T = [{"id": "a", "texte": "Ranger", "priorite": "basse"}, {"id": "b", "texte": "Exposé", "priorite": "normale", "echeance": "2026-12-24"},
     {"id": "c", "texte": "Facture", "priorite": "normale", "echeance": "2026-12-20"}, {"id": "d", "texte": "Dossier", "priorite": "haute"},
     {"id": "e", "texte": "Oral", "priorite": "haute", "echeance": "2026-12-23"}, {"id": "f", "texte": "Finie", "priorite": "haute", "fait": True}]
for mode in M.ORDRE:
    print(f"{mode} : ordre", " ".join(t["texte"] for t in M.trier_taches(T, mode, J)), "| en avant", [next(t["texte"] for t in T if t["id"] == i) for i in M.en_avant(T, mode, J)["ids"]][:M.en_avant(T, mode, J)["max"]])
print("tâches de fond à la fois (réglage : 3) :", {mode: (j.CONFIG.update(mode_vie=mode), M.taches_fond_max(3))[1] for mode in M.ORDRE})
j.CONFIG["mode_vie"] = "perso"
import happy_outils as O
hier, demain = ((dt.date.today() + dt.timedelta(days=n)).isoformat() for n in (-1, 1))
for texte, echeance, priorite in [("Ranger", None, "basse"), ("Facture", hier, "haute"), ("Exposé", demain, "normale"), ("Dossier", None, "haute")]:
    O.ajouter_tache(texte, echeance, priorite)
print(O.lister_taches())
j.CONFIG["mode_vie"] = "travail"
d = C.agenda_donnees()
print("écran d'accueil en Travail :", [next(t["texte"] for t in d["taches"] if t["id"] == i) for i in d["en_avant"]["ids"]], "| montrées :", d["en_avant"]["max"])
print("idées de commandes :", {mode: (j.CONFIG.update(mode_vie=mode), M.etat()["suggestions"])[1] for mode in M.ORDRE})
j.CONFIG["mode_vie"] = "perso"

print("\n=== 19. Volume de la voix : une copie plus douce, l'original intact")
import wave
import numpy as np
wav = os.path.join(os.environ["HOME"], "essai.wav")
with wave.open(wav, "wb") as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(22050)
    w.writeframes((np.sin(np.arange(2205) / 10) * 20000).astype("<i2").tobytes())


def crete(chemin):
    with wave.open(chemin, "rb") as w:
        return int(np.abs(np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").astype(int)).max())


for mode in M.ORDRE:
    j.CONFIG["mode_vie"] = mode
    c = j._au_volume_du_mode(wav)
    print(f"{mode} : {M.volume():.0%}, niveau {round(crete(c) / 200) } sur 100, fichier d'origine : {c == wav}")
print("original intact :", round(crete(wav) / 200))
j.CONFIG["modes_reglages"] = {"nuit": {"volume": 0}}
print("volume à zéro : rien n'est joué :", repr(j._au_volume_du_mode(wav)), j._jouer_fichier_audio(wav))
j.CONFIG.update(mode_vie="perso", modes_reglages={})

print("\n=== 20. Le PC suit aussi (option) : volume et luminosité remis en place")
import happy_pc as P
PC = {"volume": 60, "luminosite": 80}
P.volume_lire = lambda: PC["volume"]
P.luminosite_lire = lambda: PC["luminosite"]
P.regler_volume = lambda action="regler", niveau=None: PC.update(volume=niveau)
P.regler_luminosite = lambda niveau=None, relatif=None: PC.update(luminosite=niveau)
M.choisir("nuit")
print("sans l'option, le PC ne bouge pas :", PC, "| HAPPY s'en charge :", {k: M.effectives()[k] for k in ("volume", "luminosite")})
print(M.action({"action": "pc", "valeur": True})["message"])
print("nuit :", PC, "| HAPPY ne le fait pas deux fois :", {k: M.effectives()[k] for k in ("volume", "luminosite")})
M.choisir("travail"); print("travail :", PC)
PC["volume"] = 25
M.choisir("concentration"); print("tu baisses le son à 25 toi-même, puis concentration :", PC)
PC["luminosite"] = 100
M.choisir("perso"); print("tu montes l'écran à 100, puis perso :", PC, "| rien ne reste en mémoire :", "modes_pc_avant" not in j.CONFIG)
M.choisir("nuit"); print("nuit :", PC)
print(M.action({"action": "pc", "valeur": False})["message"], PC)
P.volume_lire = P.luminosite_lire = lambda: None
M.action({"action": "pc", "valeur": True}); print("PC sans réglage possible : HAPPY s'en charge", {k: M.effectives()[k] for k in ("volume", "luminosite")})
M.action({"action": "pc", "valeur": False}); M.choisir("perso")

print("\n=== 21. Mode limité dans le temps : il continue après un redémarrage")
def redemarrer():
    M._minuterie["arret"] and M._minuterie["arret"].set()
    M._minuterie.update(arret=None, fin=0.0, duree=0, retour="perso")
    M.reappliquer()


M.choisir("travail"); M.choisir("concentration", 50)
redemarrer()
print("après le redémarrage :", M.actuel(), "| temps restant gardé :", 49 < (M.etat()["fin"] - time.time()) / 60 <= 50.1, "| durée totale :", M.etat()["duree"] // 60, "min | retour prévu :", M._minuterie["retour"])
j.CONFIG["mode_vie_fin"]["t"] = time.time() - 5
redemarrer()
print("terminé pendant l'arrêt :", M.actuel(), "| rien ne reste :", "mode_vie_fin" not in j.CONFIG)
M.choisir("perso")
