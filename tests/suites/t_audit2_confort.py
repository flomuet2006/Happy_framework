import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# Audit n° 2, point 28 : sans IA, un calcul écrit tel quel, le chronomètre, « à mes tâches » et un au revoir plus long.
import re, time
from audit2 import preparer, verifie, fin
preparer("confort", RACINE)
import happy as j
import happy_outils as O

O._demarrer_thread_rappels = lambda: None
j.CONFIG.update(voix_streaming=False, memoire_auto=False)
j._prononcer = lambda t: None
j.client_ia = None
j.ia_disponible = lambda: False
FENETRES, DIT = [], []
for nom in ("ouvrir_application", "ouvrir_dossier", "rechercher_web", "fermer_application"):
    setattr(j, nom, lambda *a, **k: FENETRES.append(a) or "ok")
j._pc.lancer_application = lambda *a, **k: FENETRES.append(a) or "ok"
j.parler = lambda t, *a, **k: DIT.append(str(t))


def dire(phrase):
    DIT.clear()
    continuer = j.traiter_commande(phrase)
    return " | ".join(DIT), continuer


print("=== les calculs")
for p, r in (("12 + 5 * 3", "27"), ("12+5*3", "27"), ("(12 + 5) x 3 = ?", "51"), ("Happy, 144 / 12", "12"), ("7 fois 8", "56"), ("12 plus 5 fois 3 ?", "27"), ("2,5 × 4", "10"), ("100 divisé par 8", "12,5"),
             ("combien font 12 + 5", "17"), ("100/4", "25")):
    d = dire(p)[0]; verifie(f"« {p} » = {r}", re.search(rf"= {re.escape(r)}\b", d), d)
for p in ("12/05", "24/12/2026", "2026-12-27", "06-12-34-56-78", "12", "3 - 1 pour Rennes", "-5", "14-18"):
    d = j._calcul_direct(p); verifie(f"« {p} » n'est pas un calcul", d is None, d)

print("=== le chronomètre")
ici = [1000.0]
j.time.time, vrai = (lambda: ici[0]), time.time
for p in ("démarre le chronomètre", "lance le chrono", "Happy, mets un chronomètre"):
    d = dire(p)[0]; verifie(f"« {p} »", "chronomètre" in d.lower() and "Précise" not in d and not FENETRES, (d, FENETRES))
    ici[0] += 95
    d = dire("où en est le chrono ?")[0]; verifie("  où en est-il ?", "1 minute 35 secondes" in d, d)
    ici[0] += 5
    d = dire("arrête le chronomètre")[0]; verifie("  arrêté", "1 minute 40 secondes" in d, d)
    d = dire("arrête le chronomètre")[0]; verifie("  arrêté deux fois : il le dit", "aucun chronomètre" in d.lower(), d)
d = dire("lance un chrono de 5 minutes")[0]; verifie("avec une durée, c'est un minuteur", "Minuteur de 5 minutes" in d and len(j._MINUTEURS) == 1, d)
j.annuler_minuteur(); j.time.time = vrai

print("=== les tâches")
for p, t in (("rajoute acheter un cadeau à mes tâches", "Acheter un cadeau"), ("ajoute appeler le garage dans mes tâches", "Appeler le garage"), ("mets payer le loyer dans la liste de tâches", "Payer le loyer")):
    O._ecrire("taches.json", []); d = dire(p)[0]; verifie(f"« {p} »", [x["texte"] for x in O._lire("taches.json", [])] == [t], (d, O._lire("taches.json", [])))
O._ecrire("taches.json", []); dire("j'ai ajouté un cadeau à mes tâches ?"); verifie("une question n'écrit rien", O._lire("taches.json", []) == [])

print("=== au revoir")
for p in ("au revoir happy à demain", "au revoir", "Au revoir Happy, bonne soirée !", "merci, au revoir", "au revoir et merci", "au revoir, à plus tard"):
    r = dire(p); verifie(f"« {p} » ferme HAPPY", r[1] is False, r)
for p in ("à demain", "comment dit-on au revoir en japonais", "au revoir n'est pas un ordre", "dis au revoir à Karim", "bonne nuit"):
    r = dire(p); verifie(f"« {p} » ne ferme rien", r[1] is not False, r)

print("=== n° 29) aucun cours dans le code")
verifie("le dossier « Notes de cours » n'est pas avec le code", not _os.path.isdir(_os.path.join(RACINE, "Notes de cours")))
verifie("et il ne peut pas y revenir", "/Notes de cours/" in open(_os.path.join(RACINE, ".gitignore"), encoding="utf-8").read().splitlines())
fin()
