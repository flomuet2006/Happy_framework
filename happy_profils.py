"""
H.A.P.P.Y. -- profils par personne.

Un profil = un prénom + SA mémoire à long terme (souvenirs) + SA conversation en cours.
Le profil « Principal » utilise les fichiers d'origine (souvenirs.json, memoire.json) : rien à migrer.
Les autres vivent dans ~/.happy/profils/<id>/.

  - Sur le PC : un seul profil actif à la fois (Réglages › Profils, ou à la voix : « passe sur le profil Léa »).
  - Supprimer un profil efface aussi son visage et sa voix (happy_visage, happy_locuteurs).
  - Sur le téléphone : chaque téléphone peut être lié à un profil ; ses demandes utilisent alors la
    mémoire et le prénom de ce profil, quel que soit le profil actif sur le PC.
Partagés entre tous : l'agenda, les tâches, les modes, les réglages.
"""
import contextlib
import contextvars
import copy
import importlib
import json
import os
import re
import shutil
import sys
import threading
import unicodedata
import uuid

import happy_disque

_core = None
_verrou = threading.RLock()
PRINCIPAL = "principal"
MAX_PROFILS = 8
_dernier = {}                            # dernier profils.json lu : il sert pendant que le fichier est refusé
_courant = contextvars.ContextVar("jarvis_profil", default=None)


def lier(core):
    global _core
    _core = core


def _dossier() -> str:
    return _core.DOSSIER_DONNEES


def _fichier() -> str:
    return os.path.join(_dossier(), "profils.json")


def _norm(t) -> str:
    t = unicodedata.normalize("NFD", str(t or "").lower())
    return re.sub(r"[^a-z0-9]+", " ", "".join(c for c in t if unicodedata.category(c) != "Mn")).strip()


def _lire(pour_ecrire: bool = False) -> dict:
    d = happy_disque.lire_json(_fichier(), {}, dict, pour_ecrire=pour_ecrire)
    if happy_disque.a_relire(_fichier()):
        d = copy.deepcopy(_dernier.get(_fichier(), {}))
    else:
        _dernier[_fichier()] = copy.deepcopy(d)
    liste = [p for p in (d.get("liste") or []) if isinstance(p, dict) and p.get("id") and p["id"] != PRINCIPAL]
    d["liste"] = liste
    if not isinstance(d.get("appareils"), dict):
        d["appareils"] = {}
    ids = {p["id"] for p in liste} | {PRINCIPAL}
    if d.get("actif") not in ids:
        d["actif"] = PRINCIPAL
    d["appareils"] = {k: v for k, v in d["appareils"].items() if v in ids}
    return d


def _connu(d: dict) -> dict:
    """`d`, sauf si le profil actif est inconnu (fichier refusé et jamais lu) : ne pas prendre les données d'un autre."""
    if _fichier() not in _dernier:
        happy_disque.verifier(_fichier())
    return d


def _ecrire(d: dict):
    _core._ecrire_json_atomique(_fichier(), d)


def _principal() -> dict:
    return {"id": PRINCIPAL, "nom": "Principal", "prenom": str(_core.CONFIG.get("prenom_utilisateur") or "")}


def tous() -> list:
    return [_principal()] + [dict(p) for p in _lire()["liste"]]


def trouver(ident: str):
    return next((p for p in tous() if p["id"] == ident), None)


def trouver_par_nom(texte: str):
    n = _norm(texte)
    if not n:
        return None
    for p in tous():
        if n in (_norm(p["nom"]), _norm(p.get("prenom"))):
            return p
    return None


def actif_id() -> str:
    """Profil de CE fil d'exécution (téléphone) sinon le profil actif du PC."""
    c = _courant.get()
    if c and trouver(c):
        return c
    return _connu(_lire())["actif"]


@contextlib.contextmanager
def pour(ident):
    """Exécute un bloc au nom d'un profil précis (mémoire + prénom), sans toucher au profil actif du PC."""
    jeton = _courant.set(ident if ident and trouver(ident) else None)
    try:
        yield
    finally:
        _courant.reset(jeton)


def _dossier_profil(ident: str) -> str:
    return _dossier() if ident == PRINCIPAL else os.path.join(_dossier(), "profils", ident)


def chemin_souvenirs(ident=None) -> str:
    return os.path.join(_dossier_profil(ident or actif_id()), "souvenirs.json")


def chemin_historique(core=None) -> str:
    """Historique de conversation du PC : toujours celui du profil ACTIF du PC."""
    if core is not None and _core is None:
        lier(core)
    i = _connu(_lire())["actif"]
    return os.path.join(_dossier_profil(i), "memoire.json")


def coherent() -> bool:
    """Vrai si la personne qui parle est celle du PC (sa conversation = l'historique du PC)."""
    c = _courant.get()
    return not c or c == _lire()["actif"]


def prenom() -> str:
    p = trouver(actif_id())
    return re.sub(r"\s+", " ", str((p or {}).get("prenom") or "")).strip()[:40]


# ---------------------------------------------------------------- gestion
def creer(nom: str, prenom_: str = "") -> tuple:
    nom = re.sub(r"\s+", " ", str(nom or "")).strip()[:30]
    prenom_ = re.sub(r"\s+", " ", str(prenom_ or "")).strip()[:40] or nom
    if not nom:
        return False, "Donne un nom au profil."
    with _verrou:
        if trouver_par_nom(nom) or trouver_par_nom(prenom_):
            return False, "Un profil porte déjà ce nom."
        d = _lire(pour_ecrire=True)
        if len(d["liste"]) + 1 >= MAX_PROFILS:
            return False, f"Limite de {MAX_PROFILS} profils atteinte."
        ident = uuid.uuid4().hex[:8]
        os.makedirs(_dossier_profil(ident), exist_ok=True)
        d["liste"].append({"id": ident, "nom": nom, "prenom": prenom_})
        _ecrire(d)
    return True, f"Profil « {nom} » créé."


def modifier_prenom(ident: str, prenom_: str) -> bool:
    prenom_ = re.sub(r"\s+", " ", str(prenom_ or "")).strip()[:40]
    if ident == PRINCIPAL:
        _core.CONFIG["prenom_utilisateur"] = prenom_
        _core.sauvegarder_config()
        return True
    with _verrou:
        d = _lire(pour_ecrire=True)
        for p in d["liste"]:
            if p["id"] == ident:
                p["prenom"] = prenom_
                _ecrire(d)
                return True
    return False


def activer(ident: str) -> tuple:
    """Change le profil actif du PC : recharge sa conversation et sa mémoire."""
    p = trouver(ident)
    if not p:
        return False, "Profil inconnu."
    with _verrou:
        d = _lire(pour_ecrire=True)
        if d["actif"] == ident:
            return True, f"Profil « {p['nom']} » déjà actif."
        _core.sauvegarder_memoire()                       # on range la conversation de l'ancien profil
        d["actif"] = ident
        _ecrire(d)
        _core.historique_conversation[:] = _core.charger_memoire()
        getattr(_core, "oublier_fil", lambda: None)()        # ce qui s'est dit à l'autre personne ne la suit pas
        mem = getattr(_core, "_memoire", None)
        if mem is not None:
            mem._compteur_echanges = 0
    return True, f"Profil « {p['nom']} » activé."


def existe_encore(ident: str) -> bool:
    """Vrai si ce profil existe, ou si on ne peut pas en être sûr : on n'efface une empreinte qu'à coup sûr."""
    if ident == PRINCIPAL:
        return True
    try:
        with open(_fichier(), "r", encoding="utf-8") as f:
            return any(p["id"] == ident for p in json.load(f)["liste"]) or happy_disque.mis_de_cote(_fichier())
    except FileNotFoundError:
        return os.path.isdir(_dossier_profil(ident)) or happy_disque.mis_de_cote(_fichier())
    except (OSError, ValueError, KeyError, TypeError):
        return True


def oublier_disparus(module):
    """Au démarrage de `module` (visage ou voix) : efface les empreintes de profils supprimés. Avant la 10.1, elles
    restaient ; un profil supprimé sur un autre PC du groupe laisse aussi la sienne ici."""
    for ident in [i for i in module.connus() if not existe_encore(i)]:
        if module.effacer(ident):
            _core.logger.info("Empreinte d'un profil supprimé effacée (%s).", module.__name__)


def _effacer_empreintes(ident: str) -> list:
    """Efface le visage et la voix de ce profil. Renvoie ce qui a été effacé, pour le dire."""
    effaces = []
    for nom, quoi in (("happy_visage", "son visage"), ("happy_locuteurs", "sa voix")):
        try:
            module = importlib.import_module(nom)
            if module._core is None:
                module._core = _core
            if module.effacer(ident):
                effaces.append(quoi)
        except Exception:
            _core.logger.exception("Profil supprimé : empreinte non effacée (%s).", nom)
    return effaces


def supprimer(ident: str) -> tuple:
    if ident == PRINCIPAL:
        return False, "Le profil principal ne se supprime pas."
    p = trouver(ident)
    if not p:
        return False, "Profil inconnu."
    with _verrou:
        if _lire()["actif"] == ident:
            activer(PRINCIPAL)
        d = _lire(pour_ecrire=True)
        d["liste"] = [x for x in d["liste"] if x["id"] != ident]
        d["appareils"] = {k: v for k, v in d["appareils"].items() if v != ident}
        _ecrire(d)
        shutil.rmtree(_dossier_profil(ident), ignore_errors=True)
        parties = ["sa mémoire", *_effacer_empreintes(ident)]
    return True, f"Profil « {p['nom']} » supprimé avec {', '.join(parties[:-1])}{' et ' if parties[1:] else ''}{parties[-1]}."


def lier_appareil(appareil: str, ident: str) -> bool:
    if ident and not trouver(ident):
        return False
    with _verrou:
        d = _lire(pour_ecrire=True)
        if ident and ident != PRINCIPAL:
            d["appareils"][appareil] = ident
        else:
            d["appareils"].pop(appareil, None)
        _ecrire(d)
    return True


def profil_appareil(appareil: str) -> str:
    return _lire()["appareils"].get(appareil, PRINCIPAL)


def etat() -> dict:
    d = _lire()
    n = {}
    for p in tous():
        n[p["id"]] = len(happy_disque.lire_json(chemin_souvenirs(p["id"]), [], list))
    return {"actif": d["actif"], "appareils": d["appareils"],
            "profils": [{**p, "souvenirs": n.get(p["id"], 0)} for p in tous()]}


# ---------------------------------------------------------------- voix
_RE_PASSE = re.compile(r"^(?:(?:jarvis|kairo|happy)[, ]+)?(?:passe|bascule|change|mets?)\s+(?:sur|au|en|le)\s+(?:le\s+)?(?:profil|compte)\s+(?:de\s+|d')?(.+)$")
_RE_QUI = re.compile(r"^(?:(?:jarvis|kairo|happy)[, ]+)?(?:c est|ici|ici c est|moi c est)\s+(.+?)(?:\s+qui\s+(?:parle|est la|te parle))?$")
_RE_JE = re.compile(r"^(?:(?:jarvis|kairo|happy)[, ]+)?je suis\s+(.+)$")
_RE_QUEL = re.compile(r"\b(?:quel|c est quoi|dis moi)(?: est)?(?: le| mon)? profil\b|\bqui (?:est|suis je)(?: le| la)?(?: \w+)? (?:actif|connectee?)(?: (?:en ce moment|maintenant|la|ici|(?:a|sur) happy))*\W*$|\bprofil actif\b")


def traiter_reflexe(t: str, original: str = ""):
    if getattr(getattr(_core, "_local_lecteur", None), "distant", False):
        return None
    n = _norm(t)
    if _RE_QUEL.search(n):
        p = trouver(actif_id())
        return f"Le profil actif est « {p['nom']} »." if p else None
    for r in (_RE_PASSE, _RE_QUI, _RE_JE):
        m = r.match(n)
        if m:
            cible = trouver_par_nom(m.group(1))
            if cible:
                ok, msg = activer(cible["id"])
                p = cible.get("prenom") or cible["nom"]
                return f"Bonjour {p}. {msg}" if ok and "déjà" not in msg else msg
            # « c'est nul », « ici il fait froid » : une phrase ordinaire, pas un nom. On ne le dit inconnu
            # que si tu te présentes clairement (« moi c'est X », « c'est X qui parle », « passe sur le profil X »).
            if r is _RE_PASSE or (r is _RE_QUI and re.search(r"moi c est|qui (?:parle|est la|te parle)$", n)):
                return "Je ne connais pas ce profil : crée-le dans les réglages."
    return None


def nouveau_tour():
    pass


def enregistrer(core):
    lier(core)
    core.MODULES.append(sys.modules[__name__])
