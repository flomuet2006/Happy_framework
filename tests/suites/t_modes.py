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

print("\n=== 6. Durée : retour automatique au mode précédent")
M.choisir("travail")
M.choisir("silence", 0.01)            # 0,6 seconde
print("pendant :", M.actuel(), "| fin prévue :", M.etat()["fin"] is not None)
def jusqua(f, s=30):                       # attend un résultat au lieu d'un temps fixe (serveur de tests parfois très lent)
    fin = time.time() + s
    while time.time() < fin and not f():
        time.sleep(0.03)


jusqua(lambda: M.actuel() != "silence")
print("après :", M.actuel())
M.choisir("perso")

print("\n=== 7. À la voix")
for phrase in ["passe en mode nuit", "quel mode ?", "mode concentration pendant 50 minutes", "mets-toi en mode travail pour 2 h",
               "reviens en mode normal", "le mode nuit de mon téléphone ne marche plus", "mode inconnu", "active le mode focus"]:
    rep = M.traiter_reflexe(phrase)
    print(f"{phrase!r} -> {rep!r} | actuel : {M.actuel()} | fin : {'oui' if M.etat()['fin'] else 'non'}")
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
