import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# Le 27/12, HAPPY a remplacé 7 images du README par des photos de 150 x 39 pixels : sa fenêtre était réduite.
import os, sys, tempfile
os.environ["HOME"] = os.environ["USERPROFILE"] = tempfile.mkdtemp(prefix="home_captures_")
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE", "JARVIS_SANS_BILAN"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE)
import faux_trousseau; faux_trousseau.installer()
import happy as j
G = j._github


def verifie(nom, vrai):
    print("  ", "ok  " if vrai else "FAUX", nom)


def essai(cadres):
    """Une fenêtre dont le cadre change à chaque lecture. Rend (cadre ou message, fois rouverte)."""
    suite, rouvertes = list(cadres), []
    try:
        r = G._cadre_utile(lambda: suite.pop(0) if len(suite) > 1 else suite[0], lambda: rouvertes.append(1), lambda s: None)
    except G.ErreurGitHub as ex:
        r = str(ex)
    return r, len(rouvertes)


PETITE, GRANDE = (0, 0, 150, 39), (100, 50, 1380, 850)
print("=== 1) la fenêtre")
verifie("ouverte : photo tout de suite", essai([GRANDE]) == (GRANDE, 0))
verifie("réduite puis rouverte : on attend la bonne taille", essai([PETITE, PETITE, GRANDE]) == (GRANDE, 2))
verifie("toujours réduite : pas de photo", essai([PETITE]) == ("la fenêtre de HAPPY est réduite", 5))

print("=== 2) l'envoi")
pc = tempfile.mkdtemp(prefix="happy_pc_")
os.makedirs(os.path.join(pc, "docs", "captures"))
image = os.path.join(pc, "docs", "captures", G.SCENES_CAPTURES[0][1] + ".jpg")
open(image, "wb").write(b"bonne image")


class Fenetre:
    title = "H.A.P.P.Y"

    def evaluate_js(self, code):
        return "{}" if code == G._JS_OU else "ok"


G.ATTENTE_PAGE_S = 0
G._dossier_happy, G._fenetre_happy = (lambda: pc), (lambda: Fenetre())
G._photographier = lambda f: G._cadre_utile(lambda: PETITE, lambda: None, lambda s: None)
verifie("aucune photo : l'envoi continue sans rien annoncer", G.captures_avant_envoi(pc) == "")
verifie("l'ancienne image est gardée", open(image, "rb").read() == b"bonne image")
