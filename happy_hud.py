"""
H.A.P.P.Y. -- HUD HOLOGRAPHIQUE (petit panneau toujours au premier plan)
==========================================================================
Un mini-panneau façon Iron Man dans un coin de l'écran, par-dessus tes autres fenêtres :
heure, météo, état de HAPPY (veille, écoute, réfléchit, parle), ce que tu dis et ce qu'il répond,
minuteurs, mode concentration, prochain rendez-vous.

    * « affiche le HUD », « cache le HUD » (ou Réglages › Système › Affichage) ;
    * il se déplace à la souris, garde sa place, et ne prend pas de place dans la barre des tâches ;
    * deux tailles : complet, ou compact (heure, état et dernier échange) ;
    * ou seulement un petit réacteur Ark posé sur le bureau (happy_reacteur.py) : « HUD réacteur », « remets le grand HUD » ;
    * translucide en option : effacé au repos, il redevient opaque dès que HAPPY écoute, réfléchit ou parle.

La fenêtre est créée par happy_web.py (application) ; ce module garde les réglages, les phrases
et les données affichées (/api/hud).
"""
import re
import threading
import time
import unicodedata

import happy_reacteur as reacteur

_core = None
_fenetre = {"basculer": None, "opacite": None, "bulle": None}      # fonctions fournies par happy_web.py : (afficher: bool) et (pour cent)
_actif = {"oui": False}                 # HAPPY écoute, réfléchit ou parle : le HUD est opaque
TAILLES = {False: (330, 384), True: (330, 150)}      # complet, compact
OPACITE_MIN = 50                        # en dessous, on ne lit plus rien par-dessus une fenêtre claire
_meteo = {"t": 0.0, "texte": ""}
_verrou = threading.Lock()


def _norm(t: str) -> str:
    t = unicodedata.normalize("NFD", str(t or "").lower())
    return "".join(c for c in t if unicodedata.category(c) != "Mn")


def definir_fenetre(fonction, opacite=None):
    """Appelé par happy_web.py : fonction(afficher) ouvre ou ferme la fenêtre du HUD, opacite(pour cent) la rend translucide."""
    _fenetre["basculer"] = fonction
    _fenetre["opacite"] = opacite


def definir_bulle(fonction):
    """Appelé par happy_web.py : fonction(rect du réacteur, ou None pour fermer) ouvre la bulle où l'on écrit à HAPPY."""
    _fenetre["bulle"] = fonction


def ouvrir_bulle(rect=None):
    f = _fenetre["bulle"]
    if f is not None:
        rect = rect or reacteur.rect_reacteur()
        if not rect:                                 # raccourci clavier sans réacteur affiché : là où est la souris
            import happy_mains
            rect = happy_mains.souris() * 2 if happy_mains.WINDOWS else (0, 0, 0, 0)
        f(rect)


def reacteur_choisi() -> bool:
    """Le HUD est affiché, sous la forme du réacteur Ark."""
    return bool(_core.CONFIG.get("hud_actif")) and _core.CONFIG.get("hud_forme") == "reacteur"


def _menu_reacteur() -> list:
    """Clic droit sur le réacteur : [(nom, action)]."""
    dire = _core._dans_ma_langue
    serveur = __import__("sys").modules.get("happy_serveur")
    ctrl = getattr(serveur, "CTRL", None)
    copilote = getattr(_core, "_copilote", None)
    menu = [(dire("Écrire à HAPPY"), ouvrir_bulle)]
    if ctrl is not None:
        menu += [(dire("Parler à HAPPY"), ctrl.ecouter), (dire("Ouvrir HAPPY"), ctrl.montrer)]
    if copilote is not None and copilote.etat()["en_cours"]:
        menu.insert(0, (dire("Arrêter"), copilote.arreter))
    return menu + [(dire("Remettre le grand HUD"), lambda: regler("forme", "panneau")), (dire("Masquer le réacteur"), lambda: afficher(False))]


def taille() -> tuple:
    return TAILLES[bool(_core.CONFIG.get("hud_compact", False))]


def opacite() -> int:
    """Opacité de la fenêtre, en pour cent : celle choisie au repos, pleine dès que HAPPY s'adresse à toi."""
    if not _core.CONFIG.get("hud_transparent", False) or _actif["oui"]:
        return 100
    try:
        return max(OPACITE_MIN, min(100, int(_core.CONFIG.get("hud_opacite", 75))))
    except (TypeError, ValueError):
        return 75


def _appliquer_opacite():
    f = _fenetre["opacite"]
    if f is not None:
        try:
            f(opacite())
        except Exception:
            _core.logger.exception("HUD : opacité impossible.")


def position(ecrans: list, x, y) -> tuple:
    """Où ouvrir le HUD : à sa place gardée si elle est encore à l'écran, sinon en haut à droite du premier écran
    (second écran débranché, définition changée). ecrans : [(x, y, largeur, hauteur)]."""
    larg, haut = taille()
    if isinstance(x, int) and isinstance(y, int):
        for ex, ey, el, eh in ecrans or [(0, 0, 100000, 100000)]:
            if ex - larg + 80 <= x <= ex + el - 80 and ey <= y <= ey + eh - 60:
                return x, y
    if not ecrans:
        return 40, 40
    ex, ey, el, _eh = ecrans[0]
    return ex + el - larg - 24, ey + 24


def ramener(fenetre: tuple, zone: tuple) -> tuple:
    """(x, y) pour que la fenêtre (gauche, haut, droite, bas) tienne dans l'écran (même forme), en pixels réels."""
    g, h, d, b = fenetre
    zg, zh, zd, zb = zone
    return max(zg, min(g, zd - (d - g))), max(zh, min(h, zb - (b - h)))


def ferme_a_la_main():
    """La fenêtre a été fermée sans passer par HAPPY (Alt+F4) : le réglage suit, sinon « affiche le HUD » ne ferait rien."""
    _core.CONFIG["hud_actif"] = False
    _core.sauvegarder_config()


def afficher(oui: bool = True) -> str:
    _core.CONFIG["hud_actif"] = bool(oui)
    _core.sauvegarder_config()
    f = _fenetre["basculer"]
    if _core.CONFIG.get("hud_forme") == "reacteur":
        if f is not None:
            f(False)                                 # l'un ou l'autre, jamais les deux
        if reacteur.afficher(bool(oui)):
            return "Réacteur affiché." if oui else "Réacteur masqué."
        _core.CONFIG["hud_forme"] = "panneau"
        _core.sauvegarder_config()
        _core.notifier("Le réacteur ne peut pas s'afficher sur ce PC : je garde le grand HUD.", "info")
    else:
        reacteur.afficher(False)
    if f is None:
        return "Le HUD s'affiche seulement dans l'application HAPPY (pas dans un navigateur)."
    try:
        f(bool(oui))
    except Exception as e:
        _core.logger.exception("HUD : affichage impossible.")
        return f"Le HUD n'a pas pu s'afficher ({str(e)[:80]})."
    return "HUD affiché." if oui else "HUD masqué."


def _meteo_courte() -> str:
    with _verrou:
        if time.time() - _meteo["t"] < 900:
            return _meteo["texte"]
        _meteo["t"] = time.time()            # une seule tentative toutes les 15 minutes, même en cas d'échec
    try:
        ville = _core.CONFIG.get("ville_par_defaut", "")
        texte = _core.meteo_texte(ville) if ville else ""
        m = re.search(r"(-?\d+)\s*(?:°|degr)", texte or "")
        court = f"{ville} · {m.group(1)} °C" if m else ""
    except Exception:
        court = ""
    with _verrou:
        _meteo["texte"] = court
    return court


def donnees() -> dict:
    """Ce que le HUD affiche, hors flux en direct (état, messages, minuteurs arrivent par /events)."""
    d = {"meteo": _meteo_courte(), "ia": bool(getattr(_core, "client_ia", None)),
         "transparence": bool(_core.CONFIG.get("hud_transparent", False)), "prochain": "", "concentration": None}
    extras = getattr(_core, "_extras", None)
    if extras is not None:
        try:
            agenda = extras.consulter_agenda("aujourd'hui")
            lignes = [l.lstrip("- ").strip() for l in agenda.splitlines()[1:] if l.strip()]
            d["prochain"] = lignes[0][:60] if lignes and not agenda.startswith("Rien") else ""
        except Exception:
            pass
    focus = getattr(_core, "_focus", None)
    if focus is not None:
        try:
            e = focus.etat()
            d["concentration"] = e if e.get("actif") else None
        except Exception:
            pass
    return d


def etat() -> dict:
    return {"actif": bool(_core.CONFIG.get("hud_actif", False)), "transparent": bool(_core.CONFIG.get("hud_transparent", False)),
            "opacite": int(_core.CONFIG.get("hud_opacite", 75)), "opacite_min": OPACITE_MIN,
            "compact": bool(_core.CONFIG.get("hud_compact", False)), "forme": _core.CONFIG.get("hud_forme", "panneau"),
            "taille_reacteur": _core.CONFIG.get("hud_reacteur_taille", "moyen"), "application": _fenetre["basculer"] is not None}


def regler(cle: str, valeur) -> dict:
    if cle == "actif":
        afficher(bool(valeur))
    elif cle == "transparent":
        _core.CONFIG["hud_transparent"] = bool(valeur)
        _core.sauvegarder_config()
        _appliquer_opacite()
    elif cle == "opacite":
        try:
            _core.CONFIG["hud_opacite"] = max(OPACITE_MIN, min(100, int(valeur)))
        except (TypeError, ValueError):
            return etat()
        _core.sauvegarder_config()
        _appliquer_opacite()
    elif cle == "compact":
        _core.CONFIG["hud_compact"] = bool(valeur)
        _core.sauvegarder_config()
        if _core.CONFIG.get("hud_actif") and _fenetre["basculer"]:
            afficher(False)
            afficher(True)
    elif cle == "forme" and valeur in ("panneau", "reacteur"):
        _core.CONFIG["hud_forme"] = valeur
        afficher(True)
    elif cle == "taille_reacteur" and valeur in reacteur.TAILLES:
        _core.CONFIG["hud_reacteur_taille"] = valeur
        _core.sauvegarder_config()
        if reacteur.visible():
            reacteur.afficher(True)
    elif cle == "bulle_fermer":
        if _fenetre["bulle"] is not None:
            _fenetre["bulle"](None)
    elif cle == "attention":                         # la page du HUD : HAPPY écoute, réfléchit ou parle
        if _actif["oui"] != bool(valeur):
            _actif["oui"] = bool(valeur)
            _appliquer_opacite()
    return etat()


_NOM_HUD = r"(?:hud|panneau holographique|affichage tete haute)"
_RE_STYLE = re.compile(rf"\b{_NOM_HUD}\b.*\b(translucide|transparent|opaque|compact|petit|complet|grand)\b")
_RE_GRAND = re.compile(rf"\b(grand|petit)\s+{_NOM_HUD}\b")
_RE_HUD = re.compile(r"\b(affiche|montre|ouvre|active|allume|cache|masque|ferme|enleve|retire|desactive|eteins)"
                     r"(?:[- ]moi)?(?: le| ton)? (?:hud|panneau holographique|hologramme|affichage tete haute)\b")


_RE_REACTEUR = re.compile(r"^\W*(?:happy\W+)?(?:(?P<verbe>affiche|montre|mets?|remets?|passe|active|garde|cache|masque|ferme|enleve|retire|desactive)(?:[- ]moi)?\s+)?"
                          r"(?:(?:le|en|au|un|seulement|juste|que|mon)\s+)*(?:(?:mode|hud)\s+(?:en\s+)?)?reacteur(?:\s+ark)?(?:\s+(?:seulement|seul|a la place du hud|sur le bureau))*\W*$")


def traiter_reflexe(t: str, original: str = ""):
    r = _RE_REACTEUR.match(_norm(original or t))
    if r and r.group("verbe") in (None, "affiche", "montre") and not re.search(r"\b(?:hud|mode|seul|seulement|juste|bureau|ark)\b", _norm(original or t)):
        r = None                                      # « montre le réacteur » : l'objet de l'hologramme
    if r:
        if r.group("verbe") in ("cache", "masque", "ferme", "enleve", "retire", "desactive"):
            return afficher(False) if reacteur_choisi() else None
        return "Réacteur affiché." if regler("forme", "reacteur")["forme"] == "reacteur" else "Le réacteur ne peut pas s'afficher sur ce PC."
    style = _RE_STYLE.search(_norm(original or t)) or _RE_GRAND.search(_norm(original or t))
    if style:
        mot = style.group(1)
        if mot in ("translucide", "transparent", "opaque"):
            regler("transparent", mot != "opaque")
            return "HUD opaque." if mot == "opaque" else "HUD translucide au repos, opaque quand je te parle."
        if mot in ("complet", "grand", "compact", "petit") and _core.CONFIG.get("hud_forme") == "reacteur":
            _core.CONFIG["hud_forme"] = "panneau"
            regler("compact", mot in ("compact", "petit"))
            afficher(True)
            return "HUD compact." if mot in ("compact", "petit") else "HUD complet."
        regler("compact", mot in ("compact", "petit"))
        return "HUD compact." if mot in ("compact", "petit") else "HUD complet."
    m = _RE_HUD.search(_norm(original or t))
    if not m:
        return None
    return afficher(m.group(1) in ("affiche", "montre", "ouvre", "active", "allume"))


def enregistrer(core):
    import sys
    global _core
    _core = core
    core.CONFIG.setdefault("hud_actif", False)
    core.CONFIG.setdefault("hud_transparent", False)
    core.CONFIG.setdefault("hud_opacite", 75)
    core.CONFIG.setdefault("hud_compact", False)
    core.CONFIG.setdefault("hud_forme", "panneau")
    core.CONFIG.setdefault("hud_bulle_raccourci", "Ctrl+Alt+H")
    reacteur.definir_rappels(clic=ouvrir_bulle, menu=_menu_reacteur)
    if isinstance(getattr(core, "MODULES", None), list):
        core.MODULES.append(sys.modules[__name__])
