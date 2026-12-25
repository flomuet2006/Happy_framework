"""H.A.P.P.Y. -- MES PROJETS : la liste des dossiers de projet, commune à Projets et à l'Atelier.

Un projet = un dossier du PC + ce que tu en dis (état, échéance, note), rangé dans projets.json.
HAPPY ne déplace et n'efface jamais un dossier : « Retirer » l'enlève seulement de la liste.
Le projet ouvert reste celui de happy_code (CONFIG["dossier_projet"]).
"""
import datetime
import json
import os
import re
import secrets
import threading
import time
import unicodedata

import happy_chemins

FICHIER = "projets.json"
STATUTS = ("idee", "cours", "pause", "fini")
MAX_PROJETS, MAX_FICHIERS_LUS, CACHE_S = 200, 600, 60

_core = None
_verrou = threading.RLock()
_apercus = {}          # chemin -> (lu à, {modifie, fichiers, langages})
_INTERDITS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
_RESERVES = re.compile(r"^(?:con|prn|aux|nul|com\d|lpt\d)(?:\..*)?$", re.I)


def _code():
    """happy_code importe happy : chargé seulement au moment de s'en servir."""
    import happy_code
    return happy_code


# ---------------------------------------------------------------- fichier
def _chemin() -> str:
    return os.path.join(_core.DOSSIER_DONNEES, FICHIER)


def _lire() -> list:
    try:
        with open(_chemin(), encoding="utf-8") as f:
            return [p for p in json.load(f) if isinstance(p, dict) and p.get("id") and p.get("chemin")]
    except (OSError, ValueError, TypeError):
        return []


def _ecrire(projets: list):
    tmp = _chemin() + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(projets, f, ensure_ascii=False, indent=1)
    os.replace(tmp, _chemin())


def _meme(a: str, b: str) -> bool:
    return os.path.normcase(os.path.abspath(a)) == os.path.normcase(os.path.abspath(b))


def _norm(t: str) -> str:
    t = unicodedata.normalize("NFD", str(t or "").lower())
    return re.sub(r"[^a-z0-9]+", " ", "".join(c for c in t if unicodedata.category(c) != "Mn")).strip()


def _trouver(projets: list, ident: str):
    return next((p for p in projets if p["id"] == str(ident)), None)


def _inscrire(projets: list, chemin: str, nom: str = "") -> dict:
    """Le projet de ce dossier, ajouté à la liste s'il n'y est pas."""
    p = next((p for p in projets if _meme(p["chemin"], chemin)), None)
    if p is None:
        maintenant = time.time()
        p = {"id": "p" + secrets.token_hex(5), "nom": nom or os.path.basename(chemin.rstrip("\\/")) or chemin, "chemin": chemin,
             "statut": "cours", "echeance": "", "note": "", "cree": maintenant, "ouvert": maintenant}
        projets.append(p)
    return p


# ---------------------------------------------------------------- ce qu'on lit dans le dossier
def _apercu(chemin: str) -> dict:
    """Dernière modification, nombre de fichiers et langages. Lecture bornée ; les noms sensibles ne sont pas ouverts."""
    vu = _apercus.get(chemin)
    if vu and time.time() - vu[0] < CACHE_S:
        return vu[1]
    modifie, n, langages, a_voir = 0.0, 0, {}, [chemin]
    while a_voir and n < MAX_FICHIERS_LUS:
        try:
            entrees = list(os.scandir(a_voir.pop(0)))
        except OSError:
            continue
        for e in entrees:
            try:
                if e.is_dir(follow_symlinks=False):
                    if e.name not in _code().DOSSIERS_IGNORES and not e.name.startswith("."):
                        a_voir.append(e.path)
                    continue
                modifie = max(modifie, e.stat().st_mtime)
            except OSError:
                continue
            n += 1
            langage = _code().detecter_langage(e.name)
            if langage not in ("text", "markdown", "json", "yaml"):
                langages[langage] = langages.get(langage, 0) + 1
    r = {"modifie": modifie, "fichiers": n, "beaucoup": n >= MAX_FICHIERS_LUS,
         "langages": sorted(langages, key=lambda k: -langages[k])[:3]}
    _apercus[chemin] = (time.time(), r)
    return r


def etat() -> dict:
    with _verrou:
        projets = _lire()
        courant = _code().dossier_projet()
        if courant and os.path.isdir(courant) and not any(_meme(p["chemin"], courant) for p in projets):
            _inscrire(projets, courant)                 # le dossier choisi avant la liste y entre tout seul
            _ecrire(projets)
    lignes = []
    for p in projets:
        present = os.path.isdir(p["chemin"])
        lignes.append({**p, "present": present, "actif": bool(courant) and _meme(p["chemin"], courant),
                       **(_apercu(p["chemin"]) if present else {"modifie": 0, "fichiers": 0, "beaucoup": False, "langages": []})})
    lignes.sort(key=lambda p: -max(p["ouvert"], p["modifie"]))
    return {"projets": lignes, "dossier": courant, "racine": racine(), "vue": str(_core.CONFIG.get("projets_vue") or "cartes")}


def racine() -> str:
    """Là où HAPPY crée les nouveaux projets."""
    return os.path.join(happy_chemins.dossier_documents(), "Projets")


# ---------------------------------------------------------------- actions
def _ouvrir(projets: list, p: dict) -> dict:
    if not os.path.isdir(p["chemin"]):
        return {"ok": False, "message": "Ce dossier n'est plus là. A-t-il été déplacé ou renommé ?"}
    p["ouvert"] = time.time()
    _ecrire(projets)
    if not _meme(p["chemin"], _code().dossier_projet() or os.devnull):
        _code().definir_dossier_projet(p["chemin"])
        _code().reinitialiser_discussion()
    return {"ok": True, "dossier": p["chemin"], "message": f"Projet « {p['nom']} » ouvert."}


def creer(nom: str) -> dict:
    nom = re.sub(r"\s+", " ", str(nom or "")).strip()[:80]
    dossier = _INTERDITS.sub(" ", nom).strip(" .")
    if not dossier or _RESERVES.match(dossier):
        return {"ok": False, "message": "Donne un nom à ton projet."}
    chemin = os.path.join(racine(), dossier)
    with _verrou:
        projets = _lire()
        if len(projets) >= MAX_PROJETS:
            return {"ok": False, "message": "La liste est pleine : retires-en un d'abord."}
        if os.path.exists(chemin):
            return {"ok": False, "message": f"Un dossier « {dossier} » existe déjà : choisis un autre nom, ou ajoute ce dossier."}
        try:
            os.makedirs(chemin)
            with open(os.path.join(chemin, "README.md"), "w", encoding="utf-8") as f:
                f.write(f"# {nom}\n")
        except OSError as e:
            return {"ok": False, "message": f"Je n'ai pas pu créer le dossier ({e.strerror or type(e).__name__})."}
        r = _ouvrir(projets, _inscrire(projets, chemin, nom))
    return {**r, "message": f"Projet « {nom} » créé dans Documents › HAPPY › Projets."}


def ajouter(chemin: str) -> dict:
    chemin = str(chemin or "").strip().strip('"')
    if not chemin or not os.path.isdir(chemin):
        return {"ok": False, "message": "Ce dossier n'existe pas."}
    chemin = os.path.abspath(chemin)
    if _code().est_fichier_sensible(os.path.join(chemin, "x")):
        return {"ok": False, "message": "Ce dossier contient les données de HAPPY : il ne peut pas être un projet."}
    with _verrou:
        projets = _lire()
        return _ouvrir(projets, _inscrire(projets, chemin))


def modifier(ident: str, champs: dict) -> dict:
    with _verrou:
        projets = _lire()
        p = _trouver(projets, ident)
        if p is None:
            return {"ok": False, "message": "Projet introuvable."}
        if "nom" in champs:
            nom = re.sub(r"\s+", " ", str(champs["nom"])).strip()[:80]
            if not nom:
                return {"ok": False, "message": "Donne un nom à ton projet."}
            p["nom"] = nom
        if "statut" in champs:
            if champs["statut"] not in STATUTS:
                return {"ok": False, "message": "État inconnu."}
            p["statut"] = champs["statut"]
        if "echeance" in champs:
            jour = str(champs["echeance"] or "")
            try:
                p["echeance"] = datetime.date.fromisoformat(jour).isoformat() if jour else ""
            except ValueError:
                return {"ok": False, "message": "Date invalide."}
        if "note" in champs:
            p["note"] = str(champs["note"] or "").strip()[:300]
        _ecrire(projets)
    return {"ok": True, "message": "Projet modifié."}


def regler(cle: str, valeur=None) -> dict:
    v = valeur if isinstance(valeur, dict) else {}
    if cle == "creer":
        return creer(valeur)
    if cle == "ajouter":
        return ajouter(valeur)
    if cle == "modifier":
        return modifier(v.get("id", ""), v)
    if cle == "vue":
        if valeur in ("tableau", "liste", "cartes", "chronologie"):
            _core.CONFIG["projets_vue"] = valeur
            _core.sauvegarder_config()
        return {"ok": True}
    with _verrou:
        projets = _lire()
        p = _trouver(projets, str(valeur or ""))
        if p is None:
            return {"ok": False, "message": "Projet introuvable."}
        if cle == "ouvrir":
            return _ouvrir(projets, p)
        if cle == "retirer":
            _ecrire([x for x in projets if x is not p])
            if _meme(p["chemin"], _code().dossier_projet() or os.devnull):
                _code().definir_dossier_projet("")
            return {"ok": True, "message": f"« {p['nom']} » est retiré de la liste. Son dossier n'a pas bougé."}
        if cle == "explorateur":
            if not os.path.isdir(p["chemin"]):
                return {"ok": False, "message": "Ce dossier n'est plus là. A-t-il été déplacé ou renommé ?"}
            import happy_os
            happy_os.ouvrir(p["chemin"])
            return {"ok": True, "message": "Dossier ouvert."}
    return {"ok": False, "message": "Réglage inconnu."}


# ---------------------------------------------------------------- voix et chat
_RE_CREER = re.compile(r"^(?:cr[ée]{1,2}(?:r|s)?|fais|nouveau|ajoute)\s+(?:moi\s+)?(?:un\s+)?(?:nouveau\s+)?projet\s+"
                       r"(?:appel[ée]+|nomm[ée]+|qui s['’]appelle)\s+[«\"']?\s*(.+?)\s*[»\"'.!]*$", re.I)
_RE_LISTE = re.compile(r"^(?:ouvre|montre|affiche)(?:[- ]moi)?\s+(?:tous\s+)?mes\s+projets\W*$", re.I)
_RE_OUVRIR = re.compile(r"^(?:ouvre|reprends?|montre)(?:[- ]moi)?\s+(?:le |mon )projet\s+[«\"']?\s*(.+?)\s*[»\"'.!]*$", re.I)


def traiter_reflexe(t: str, original: str = ""):
    phrase = (original or t).strip()
    if _RE_LISTE.match(phrase):
        _core.evenement_interface("projets", vue="liste")
        return "Voici tes projets."
    m = _RE_CREER.match(phrase)
    if m:
        r = creer(m.group(1))
        if r["ok"]:
            _core.evenement_interface("projets", vue="fichiers")
        return r["message"]
    m = _RE_OUVRIR.match(phrase)
    if m:
        voulu = _norm(m.group(1))
        p = next((p for p in _lire() if voulu and _norm(p["nom"]) == voulu), None)
        if p is None:
            return None                      # pas un projet connu : la phrase continue vers les autres modules
        r = regler("ouvrir", p["id"])
        if r["ok"]:
            _core.evenement_interface("projets", vue="fichiers")
        return r["message"]
    return None


def enregistrer(core):
    import sys
    global _core
    _core = core
    if isinstance(getattr(core, "MODULES", None), list):
        core.MODULES.append(sys.modules[__name__])
