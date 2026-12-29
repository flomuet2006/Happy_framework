"""Ce que les suites t_audit2_* ont en commun : HAPPY dans un dossier vide, ce qu'il dit, et de faux services d'IA."""
import os
import sys
import tempfile
from types import SimpleNamespace as NS

FAUX = []


def preparer(nom: str, racine: str):
    os.environ["HOME"] = os.environ["USERPROFILE"] = tempfile.mkdtemp(prefix=f"home_audit2_{nom}_")
    for v in ("MCP", "TELEGRAM", "VECTEURS", "EVOLUTION", "MODELE", "BILAN", "BRIEF"):
        os.environ["JARVIS_SANS_" + v] = "1"
    if racine not in sys.path:
        sys.path.insert(0, racine)


def verifie(nom, vrai, detail=""):
    print("  ", "ok  " if vrai else "FAUX", nom + ("" if vrai or detail == "" else f"  -> {str(detail)[:300]}"))
    if not vrai:
        FAUX.append(nom)


def fin():
    print("fini" if not FAUX else f"{len(FAUX)} contrôle(s) en échec")
    sys.stdout.flush()
    os._exit(0)


class Refus(Exception):
    def __init__(self, statut, message):
        super().__init__(message)
        self.status_code, self.response, self.body = statut, None, None


def reponse(texte="ok", outils=None, fin="stop"):
    return NS(usage=None, choices=[NS(message=NS(content=texte, tool_calls=outils, role="assistant"), finish_reason=fin)])


def flux(texte="ok"):
    return iter([NS(choices=[NS(delta=NS(content=m + " ", tool_calls=None), finish_reason=None)], usage=None) for m in texte.split(" ")])


class Groq:
    """Un faux Groq : `repondre(modele, demande)` rend un texte, une réponse, ou lève un Refus."""

    def __init__(self, repondre, modeles=()):
        self.demandes = []

        def creer(**k):
            self.demandes.append(k)
            r = repondre(k["model"], k)
            if isinstance(r, str):
                return flux(r) if k.get("stream") else reponse(r)
            return r
        self.chat = NS(completions=NS(create=creer))
        self.models = NS(list=lambda: NS(data=[NS(id=m, active=True, created=i) for i, m in enumerate(modeles)]))
