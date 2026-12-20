"""Connexions faites par HAPPY dans sa propre fenêtre (pilote de happy_cles_auto) : recherche web (Tavily), GitHub.

L'utilisateur dit oui une fois ; HAPPY crée la clé, la teste et la range. Dès qu'il faut un humain
(connexion, captcha, blocage), la fenêtre est montrée. La clé n'est jamais renvoyée à la page.
"""
import threading
import time

import happy_cles_auto as pilote

URL = "https://app.tavily.com/home"
FORME = r"tvly-[A-Za-z0-9_\-]{20,}"
DELAI_S = 300
PAS_S = 1.5

_verrou = threading.Lock()
_etats = {}          # une connexion par service : « recherche », « github »…


def etat(service: str = "recherche") -> dict:
    with _verrou:
        return dict(_etats.get(service) or {"actif": False, "ok": False, "message": ""})


def _noter(service, **kw):
    with _verrou:
        _etats.setdefault(service, {"actif": False, "ok": False, "message": ""}).update(kw)


def _enregistrer(recherche, cle: str) -> bool:
    """Teste la clé chez Tavily ; si elle ne marche pas, l'ancien réglage est remis."""
    ancienne = recherche._fournisseur()[1]
    if not recherche.definir_cle(cle):
        return False
    try:
        recherche.chercher("test", 1)
        return True
    except Exception:
        recherche.definir_cle(ancienne)
        return False


def _boucle(service, cfg, enregistrer, nav, echec, refus, delai_s):
    memoire, montree, fin = {}, False, time.time() + delai_s
    ok, message = False, echec
    try:
        while time.time() < fin:
            time.sleep(PAS_S)
            r = pilote.pas(nav, cfg, memoire)
            memoire = r["etat"]
            if r["phase"] == "cle":
                reponse = enregistrer(r["cle"])
                if reponse is True or (isinstance(reponse, str) and reponse):
                    ok, message = True, reponse if isinstance(reponse, str) else "C'est connecté."
                else:
                    message = refus
                break
            if r["phase"] == "humain":
                if not montree:
                    nav.montrer()
                    montree = True
                _noter(service, message="À toi : termine dans la fenêtre qui s'est ouverte (connexion, vérification).")
    finally:
        try:
            nav.fermer()
        except Exception:
            pass
        _noter(service, actif=False, ok=ok, message=message)


def lancer(service: str, titre: str, url: str, forme: str, enregistrer, echec: str, refus: str,
           cocher: str = "", delai_s: int = DELAI_S) -> dict:
    """Ouvre la fenêtre de HAPPY sur `url` et laisse le pilote créer la clé. `enregistrer(cle)` la teste et la range :
    il renvoie True (ou un message de réussite) si elle marche. `cocher` : choix à faire sur la page (bouton radio)."""
    if not pilote.dispo():
        return {"ok": False, "message": "La connexion automatique marche seulement dans la fenêtre de l'application HAPPY."}
    with _verrou:
        e = _etats.setdefault(service, {"actif": False, "ok": False, "message": ""})
        if e["actif"]:
            return {"ok": True, "message": "Connexion déjà en cours."}
        e.update(actif=True, ok=False, message="Je m'en occupe…")
    try:
        nav = pilote.ouvrir(titre, url)
    except Exception:
        _noter(service, actif=False, message="Impossible d'ouvrir la fenêtre.")
        return {"ok": False, "message": "Impossible d'ouvrir la fenêtre."}
    cfg = pilote.config(url, forme)
    if cocher:
        cfg["cocher"] = cocher
    threading.Thread(target=_boucle, args=(service, cfg, enregistrer, nav, echec, refus, delai_s), daemon=True,
                     name="connexion-" + service).start()
    return {"ok": True, "message": "Je m'en occupe…"}


def demarrer(recherche) -> dict:
    return lancer("recherche", "la recherche web", URL, FORME, lambda cle: _enregistrer(recherche, cle),
                  "Je n'ai pas réussi. Réessaie, ou colle la clé dans « Avancé ».",
                  "La clé trouvée n'a pas marché. Réessaie, ou colle-la dans « Avancé ».")
