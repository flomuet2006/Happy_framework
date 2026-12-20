# Une phrase négative ou une question ne doit déclencher aucune commande directe.
import os, sys
RACINE = os.environ.get("JARVIS_RACINE") or os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, RACINE)
import happy as j

FAIT = []
j.parler = lambda *a, **k: None
j.demander_a_lia = lambda *a, **k: (FAIT.append("IA"), "")[1]
for nom in ("verrouiller_session", "capture_ecran", "sauvegarder_config", "ouvrir_dossier", "ouvrir_application",
            "fermer_application"):
    setattr(j, nom, lambda *a, _n=nom, **k: (FAIT.append(_n), "")[1])
j._pc.lancer_application = lambda *a: (FAIT.append("ouvrir_application"), "ok")[1]
j._pc.fermer_programme = lambda *a: (FAIT.append("fermer_application"), "ok")[1]


def essai(phrase, attendu):
    FAIT.clear()
    j.traiter_commande(phrase)
    obtenu = FAIT[0] if FAIT else "rien"
    print(f"{'ok ' if obtenu == attendu else 'ECHEC'} {phrase} -> {obtenu}")


j.client_ia = object()
for p in ["ne verrouille pas le pc", "Ne verrouille surtout pas mon ordinateur", "verrouille pas le pc",
          "je ne veux pas de capture d'écran", "ne prends pas de capture d'écran", "ne fais pas de screenshot",
          "n'active les alertes que demain", "n'active pas les alertes", "ne désactive pas les alertes",
          "ne désactive les alertes que demain"]:
    essai(p, "IA")
essai("verrouille le pc", "verrouiller_session")
essai("verrouille le pc, je ne reviens pas", "verrouiller_session")
essai("prends une capture d'écran", "capture_ecran")
essai("je ne trouve pas le bouton, fais une capture", "capture_ecran")
essai("active les alertes", "sauvegarder_config")
essai("désactive les alertes", "sauvegarder_config")

j.client_ia = None
for p in ["à quelle heure ouvre la pharmacie", "à quelle heure ferme la boulangerie", "quand ouvre la piscine",
          "le magasin ouvre à 9h, note-le", "n'ouvre pas chrome", "ne ferme pas chrome"]:
    essai(p, "IA")
essai("ouvre chrome", "ouvrir_application")
essai("Happy, tu peux ouvre chrome", "ouvrir_application")
essai("ferme chrome", "fermer_application")
