"""
HAPPY-DEV, douzième morceau : la copie de HAPPY à qui le programme parle.

Sur tes autres applis, HAPPY-DEV dit ta phrase exacte au projet, avant et après son changement (happy_dev_exemple.py). Sur HAPPY lui-même, il s'en remettait
aux tests, qui ne connaissent pas ta demande. Ici, une copie de HAPPY démarre à part : sans réseau, sans micro ni voix, sans IA, et avec un dossier personnel
vide à la place du tien. Elle reçoit la phrase comme si tu l'avais écrite, et on lit ce qu'elle aurait dit.

La copie tourne dans la même enceinte que les autres vérifications (happy_dev_methode._LANCEUR) : elle ne peut ni lancer un programme, ni appuyer sur une
touche, ni écrire en dehors de son dossier. « Éteins le PC » n'éteint donc rien. Si HAPPY ne démarre pas ainsi sur ce PC, on ne conclut rien, et on le note.
"""
import re

MODULE, FICHIER = "jumeau_happy", "jumeau_happy.py"
IA = "(HAPPY n'a pas de réponse à lui : il passe la phrase à l'IA)"
PC = "[au vrai PC] "                # devant une réponse qui aurait demandé une vraie touche, un vrai programme, Internet : la copie ne peut pas en juger
PLACE_MAX = 1_500_000              # octets : les voix et les scènes 3D ne servent pas à répondre
# Des phrases que HAPPY sait traiter seul, de plusieurs modules : elles doivent marcher encore, quoi que tu aies demandé.
CONNUES = ["quelle heure est-il ?", "quel jour on est ?", "note : acheter du pain", "mes notes", "ajoute la tâche appeler le garage", "mes tâches", "bonne nuit",
           "rappelle-moi de sortir le pain à 18h30", "mes rappels", "retiens que mon chat s'appelle Pixel", "que sais-tu de moi ?", "mes habitudes"]

_CODE = '''import builtins, os, tempfile
_maison = os.path.join(tempfile.gettempdir(), "chez_happy")
os.makedirs(_maison, exist_ok=True)
os.environ.update(HOME=_maison, USERPROFILE=_maison, APPDATA=_maison, LOCALAPPDATA=_maison, JARVIS_TEST="1", JARVIS_SANS_RESEAU="1")
for _v in ("MCP", "TELEGRAM", "VECTEURS", "EVOLUTION", "MODELE", "BRIEF", "BILAN", "SERVEUR", "PILOTES", "VENV"):
    os.environ["JARVIS_SANS_" + _v] = "1"
_vrai = getattr(builtins.__import__, "vrai", builtins.__import__)


def _importer(nom, *a, **k):
    """Une bibliothèque qui touche au matériel est refusée par l'enceinte : pour HAPPY, c'est comme si elle n'était pas installée."""
    try:
        return _vrai(nom, *a, **k)
    except PermissionError as e:
        raise ImportError(f"{nom} : {e}") from None


_importer.vrai = _vrai
builtins.__import__ = _importer
import ctypes, sys, threading


class _Fonction:
    """Une fonction de Windows qui ne fait rien : 0, « ça n'a pas marché » pour presque toutes. Celle qu'une phrase appelle est notée comme un refus."""
    def __init__(self, nom):
        self.nom, self.argtypes, self.restype = nom, None, None

    def __call__(self, *a, **k):
        getattr(sys.modules["__main__"], "_refus", []).append((threading.get_ident(), "ctypes." + self.nom))
        return 0


class _Dll:
    """user32, kernel32… : plusieurs modules de HAPPY les ouvrent dès leur chargement. Un refus les ferait tous tomber, et HAPPY avec."""
    _handle = 0

    def __init__(self, nom="", *a, **k):
        self._name = nom

    def __getattr__(self, nom):
        if nom.startswith("__"):
            raise AttributeError(nom)
        self.__dict__[nom] = _Fonction(nom)
        return self.__dict__[nom]

    __getitem__ = __getattr__


class _Dlls:
    def __getattr__(self, nom):
        if nom.startswith("_"):
            raise AttributeError(nom)
        self.__dict__[nom] = _Dll(nom)
        return self.__dict__[nom]

    LoadLibrary = __getitem__ = __getattr__


if hasattr(ctypes, "windll"):
    ctypes.WinDLL = ctypes.OleDLL = _Dll
    ctypes.windll, ctypes.oledll = _Dlls(), _Dlls()
import random
_hasard, _choisir = {"rang": 0, "vues": 0}, random.choice


def _choix(suite):
    if not (isinstance(suite, (list, tuple)) and suite and all(isinstance(x, str) and " " in x for x in suite)):
        return _choisir(suite)
    _hasard["vues"] = max(_hasard["vues"], len(suite))
    return suite[_hasard["rang"] % len(suite)]


random.choice = _choix
import happy as j
_dits = []
j.parler = lambda texte="", *a, **k: _dits.append(str(texte))


class _PlusRien(BaseException):
    """Aucun module n'a répondu : la suite appartient à l'IA."""


def _ia_ou_pas():
    if sys._getframe(1).f_code.co_name == "demander_a_lia":
        raise _PlusRien
    return True


def _pas_d_ia(*a, **k):
    raise _PlusRien


def _suite(texte, *a, **k):
    """Le vrai chemin jusqu'à l'IA : la petite conversation, les calculs, puis les modules branchés sur INTERCEPTEURS_QUESTION. C'est là que HAPPY-DEV
    demande d'ajouter une réponse : une copie qui passait la main plus tôt jugeait fausse une réponse juste."""
    try:
        rendu = str(j.demander_a_lia(texte) or "")
    except _PlusRien:
        rendu = IA
    if rendu and rendu != IA and rendu in _dits:
        raise AssertionError(f"HAPPY dit deux fois « {rendu[:80]} » : ta fonction appelle parler() ET rend le texte. Rends-le seulement, HAPPY le dit lui-même.")
    _dits.append(rendu)
    return ""


j.ia_disponible, j.creer_completion, j._repondre_par_ia = _ia_ou_pas, _pas_d_ia, _suite


def _refus():
    """Ce que l'enceinte vient de refuser à ce fil."""
    import sys, threading
    return [q for fil, q in getattr(sys.modules["__main__"], "_refus", []) if fil == threading.get_ident()]


_erreurs, _deja_la, _noter = [], set(), j.logger.exception


def _erreur_notee(message, *a, **k):
    """HAPPY note l'erreur d'un module et passe à la suite. Ici elle se dit : sinon on lit « pas de réponse », et l'IA cherche la cause partout sauf au bon endroit."""
    import traceback
    genre, e, tb = sys.exc_info()
    if e is not None:
        ou = traceback.extract_tb(tb)[-1]
        _erreurs.append(f"{genre.__name__} : {e} ({ou.filename.replace(chr(92), '/').rsplit('/', 1)[-1]}, ligne {ou.lineno} : {ou.line})")
    _noter(message, *a, **k)


j.logger.exception = _erreur_notee


def _une_fois(phrase):
    _dits.clear()
    _erreurs.clear()
    j.traiter_commande(phrase)
    neuves = [x for x in _erreurs if x not in _deja_la]
    if neuves and _dits == [IA]:
        raise RuntimeError(f"une erreur empêche HAPPY de répondre à « {phrase} ». C'est elle qu'il faut corriger : {neuves[0]}")
    return "\\n".join(_dits)


def repondre(phrase):
    """Ce que HAPPY dirait. S'il choisit au hasard entre plusieurs répliques, toutes : ta plainte porte peut-être sur l'une d'elles."""
    _hasard.update(rang=0, vues=0)
    deja = len(_refus())
    dites = [_une_fois(phrase)]
    for _hasard["rang"] in range(1, min(8, _hasard["vues"])):
        dites.append(_une_fois(phrase))
    return (PC if set(_refus()[deja:]) - _toujours else "") + "\\n".join(dict.fromkeys(dites))


_toujours = set()
_n = len(_refus())
_une_fois("zqx blip vlom")
_deja_la = set(_erreurs)
_toujours = set(_refus()[_n:])                                           # ce qu'il tente à chaque phrase ne dit rien sur la tienne
'''


def code() -> str:
    return _CODE.replace("rendu = IA\n", f"rendu = {IA!r}\n").replace("rendu != IA", f"rendu != {IA!r}").replace("_dits == [IA]", f"_dits == [{IA!r}]").replace("(PC if", f"({PC!r} if")


def fichiers(projet: dict, taille) -> dict:
    """Ce qu'il faut de HAPPY pour qu'il réponde : ni ses tests, ni sa documentation, ni ses gros fichiers. `taille`(source) en octets."""
    return {**{n: s for n, s in projet.items() if not n.startswith(("tests/", "docs/", "documentation/")) and taille(s) <= PLACE_MAX}, FICHIER: code().encode("utf-8")}


def phrases(changes: list, dites, casse: bool = False) -> list:
    """Celles que citent les fichiers modifiés, et quelques-unes d'ailleurs. `dites`(fichiers, "", casse) : happy_dev_exemple.phrases."""
    siennes = [p for p in dites(changes, "", casse) if re.match(r"[^\W\d_]", p)]
    return list(dict.fromkeys(siennes + ([] if casse else CONNUES)))


def sur(vu: dict, voulu: list) -> dict:
    """Ce que la copie permet de conclure. Elle n'a ni tes données, ni ton matériel : « ça marche » n'est cru que si ce que tu veux sort vraiment."""
    sort = vu.get("sort") or ""
    if PC in sort or sort.startswith("!Permission") or vu.get("etat") == "marche" and not any(v.rstrip(".! ") in sort for v in voulu):
        return {}
    return vu


def sans_avis(resultats: list) -> list:
    """Un échec qui vient de l'enceinte n'est pas un échec du code."""
    return [{**r, "ok": None} if r["ok"] is False and (PC in r["erreur"] or "interdit pendant une vérification" in r["erreur"] or "fichier hors du projet" in r["erreur"]) else r for r in resultats]
