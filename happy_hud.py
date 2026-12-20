"""
H.A.P.P.Y. -- HUD HOLOGRAPHIQUE (petit panneau toujours au premier plan)
==========================================================================
Un mini-panneau façon Iron Man dans un coin de l'écran, par-dessus tes autres fenêtres :
heure, météo, état de HAPPY (veille, écoute, réfléchit, parle), ce que tu dis et ce qu'il répond,
minuteurs, mode concentration, prochain rendez-vous.

    * « affiche le HUD », « cache le HUD » (ou Réglages › Système › Affichage) ;
    * il se déplace à la souris, garde sa place, et ne prend pas de place dans la barre des tâches ;
    * translucide en option (expérimental : selon la carte graphique, Windows peut mal l'afficher).

La fenêtre est créée par happy_web.py (application) ; ce module garde les réglages, les phrases
et les données affichées (/api/hud).
"""
import re
import threading
import time
import unicodedata

_core = None
_fenetre = {"basculer": None}           # fonction(afficher: bool) fournie par happy_web.py
_meteo = {"t": 0.0, "texte": ""}
_verrou = threading.Lock()


def _norm(t: str) -> str:
    t = unicodedata.normalize("NFD", str(t or "").lower())
    return "".join(c for c in t if unicodedata.category(c) != "Mn")


def definir_fenetre(fonction):
    """Appelé par happy_web.py : fonction(afficher) qui ouvre ou ferme la fenêtre du HUD."""
    _fenetre["basculer"] = fonction


def afficher(oui: bool = True) -> str:
    _core.CONFIG["hud_actif"] = bool(oui)
    _core.sauvegarder_config()
    f = _fenetre["basculer"]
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
            "application": _fenetre["basculer"] is not None}


def regler(cle: str, valeur) -> dict:
    if cle == "actif":
        afficher(bool(valeur))
    elif cle == "transparent":
        _core.CONFIG["hud_transparent"] = bool(valeur)
        _core.sauvegarder_config()
        if _core.CONFIG.get("hud_actif") and _fenetre["basculer"]:
            afficher(False)
            afficher(True)
    return etat()


_RE_HUD = re.compile(r"\b(affiche|montre|ouvre|active|allume|cache|masque|ferme|enleve|retire|desactive|eteins)"
                     r"(?:[- ]moi)?(?: le| ton)? (?:hud|panneau holographique|hologramme|affichage tete haute)\b")


def traiter_reflexe(t: str, original: str = ""):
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
    if isinstance(getattr(core, "MODULES", None), list):
        core.MODULES.append(sys.modules[__name__])
