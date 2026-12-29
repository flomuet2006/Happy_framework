"""Connexions faites par HAPPY dans sa propre fenêtre (pilote de happy_cles_auto) : recherche web (Tavily), GitHub.

L'utilisateur dit oui une fois ; HAPPY crée la clé, la teste et la range. Dès qu'il faut un humain
(connexion, captcha, blocage), la fenêtre est montrée. La clé n'est jamais renvoyée à la page.
"""
import base64
import hashlib
import os
import re
import secrets
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlencode, urlparse

import requests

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


def en_cours() -> bool:
    with _verrou:
        return any(e.get("actif") for e in _etats.values())


def effacer_fenetre() -> dict:
    """Bouton « Effacer » de Mes IA : oublie les comptes ouverts dans la fenêtre de connexion de HAPPY. Les clés restent dans le coffre."""
    if en_cours():
        return {"ok": False, "message": "Une connexion est en cours : termine-la ou annule-la d'abord."}
    if not pilote.effacer_profil():
        return {"ok": False, "message": "La fenêtre de connexion est encore ouverte : ferme-la, puis réessaie."}
    return {"ok": True, "message": "C'est effacé. Tes IA restent connectées ; la prochaine fois, il faudra te reconnecter dans la fenêtre."}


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


def _reserver(service: str) -> bool:
    """Une seule connexion à la fois par service."""
    with _verrou:
        e = _etats.setdefault(service, {"actif": False, "ok": False, "message": ""})
        if e["actif"]:
            return False
        e.update(actif=True, ok=False, annule=False, propose=0, confirme=False, message="Je m'en occupe…")
        return True


def confirmer(service: str):
    """L'utilisateur dit que le texte qu'il vient de copier est bien sa clé."""
    if etat(service).get("propose"):
        _noter(service, confirme=True)


def arreter(service: str):
    """L'utilisateur passe ce service : la fenêtre se ferme, rien n'est gardé."""
    _noter(service, annule=True)


# ------------------------------------------------------------------ la clé que l'utilisateur copie lui-même
def _presse_dispo() -> bool:                             # remplaçables dans les tests
    return os.name == "nt"


def _presse_numero() -> int:
    import happy_selection
    return happy_selection._presse_numero()


def _presse_lire() -> str:
    import happy_selection
    return happy_selection._presse_lire() or ""


def _presse_vider():
    import happy_selection
    happy_selection._presse_ecrire("")


class Copie:
    """Surveille le presse-papiers pendant UNE connexion demandée par l'utilisateur. `extraire(texte)` renvoie la clé du service,
    ou « ». `plausible(texte)` : un jeton qui pourrait être cette clé sans que sa forme le prouve ; il n'est envoyé nulle part tant que
    l'utilisateur n'a pas confirmé. Tout autre texte est oublié aussitôt. Ce qui était copié avant le clic n'est jamais regardé."""

    def __init__(self, extraire, plausible=None):
        self.propose, self._plausible, self._vides = "", plausible, 0
        self._extraire = extraire if extraire and _presse_dispo() else None
        self.active = self._extraire is not None         # sinon rien ne peut être pris dans le presse-papiers
        self._numero = self._lire_numero()

    def _lire_numero(self):
        try:
            return _presse_numero() if self._extraire else 0
        except Exception:
            return 0

    def nouvelle(self) -> str:
        if not self._extraire:
            return ""
        numero = self._lire_numero()
        if numero == self._numero:
            return ""
        try:
            texte = _presse_lire()
            if not texte and self._vides < 5:            # presse-papiers encore tenu par l'autre programme : au prochain tour
                self._vides += 1
                return ""
            cle = self._extraire(texte)
            self.propose = "" if cle or not self._plausible else self._plausible(texte)
        except Exception:
            return ""
        self._numero, self._vides = numero, 0
        return cle or ""

    def vider(self):
        """La clé rangée ne reste pas dans le presse-papiers (sauf si autre chose y a été copié entre-temps)."""
        try:
            if self._lire_numero() == self._numero:
                _presse_vider()
        except Exception:
            pass


def forme_copiee(forme: str):
    """Pour les clés au début reconnaissable : trouve celle du texte copié, s'il n'y en a qu'une."""
    def extraire(texte):
        trouvees = set(re.findall(r"(?<![A-Za-z0-9_\-])" + forme + r"(?![A-Za-z0-9_\-])", str(texte or "")[:4000]))
        return trouvees.pop() if len(trouvees) == 1 else ""
    return extraire


def _resultat(reponse, refus: str):
    """(réussi, message) d'après la réponse de `enregistrer` : True, un message de réussite, ou {ok, message}."""
    if isinstance(reponse, dict):
        return bool(reponse.get("ok")), "C'est connecté." if reponse.get("ok") else str(reponse.get("message") or refus)
    if isinstance(reponse, str) and reponse:
        return True, reponse
    return (True, "C'est connecté.") if reponse is True else (False, refus)


def _attente(reponse) -> str:
    """« compte » (la clé est bonne, le compte n'est pas prêt), « cle » (refusée, peut-être trop neuve) ou « »."""
    return str(reponse.get("attente") or "") if isinstance(reponse, dict) else ""


A_TOI = "À toi : termine dans la fenêtre qui s'est ouverte (connexion, vérification)."
A_TOI_NAVIGATEUR = "À toi : connecte-toi dans la fenêtre du navigateur qui s'est ouverte, avec Google si tu veux. Je fais la suite, et tu resteras connecté pour la prochaine fois."
REFUSEE = "Google ne veut pas de cette fenêtre. J'ai ouvert la page dans ton navigateur habituel : connecte-toi, crée ta clé et copie-la. Je la prends aussitôt."
RETOUR_S = 6         # connecté, mais pas sur la page des clés : HAPPY y retourne au bout de ce temps
ESSAI = "J'ai ta clé, je l'essaie…"
MUET_S = 15          # une page qui ne répond pas au pilote est montrée au bout de ce temps


ACTIVATION = "La clé est créée. Le service ne l'accepte pas encore : je réessaie…"
ACTIVATION_S, REESSAI_S = 40, 4      # une clé toute neuve n'est pas toujours acceptée dans la seconde
COMPTE_S = 10                        # le compte n'est pas prêt (GitHub, téléphone, offre gratuite) : nouvel essai à ce rythme


class Essai:
    """Une clé trouvée que le service refuse pour l'instant. `compte` : la clé est bonne, c'est à l'utilisateur de finir son compte ;
    on réessaie jusqu'à la fin de la connexion. Sinon on réessaie un court moment, puis on la considère refusée."""

    def __init__(self, cle: str, compte: bool, de_la_page: bool):
        self.cle, self.compte, self.de_la_page = cle, compte, de_la_page
        self.fin = time.time() + ACTIVATION_S
        self.reporter()

    def reporter(self):
        self.prochain = time.time() + (COMPTE_S if self.compte else REESSAI_S)


def _boucle(service, cfg, enregistrer, nav, echec, refus, delai_s, copie):
    memoire, montree, demande, dit, fin = {}, False, False, "", time.time() + delai_s
    calme = time.time()
    vivant, seul = time.time(), nav is None              # seul : pas (ou plus) de fenêtre à HAPPY, il ne reste que la clé copiée
    essais = 4 if cfg.get("faible") else 1               # forme peu reconnaissable : le service dit lui-même quel texte est la clé
    ok, message, essai = False, echec, None
    try:
        while time.time() < fin:
            time.sleep(PAS_S)
            if etat(service).get("annule"):
                message = "Passé."
                break
            avant = copie.propose
            cle = copie.nouvelle()
            if not cle and copie.propose and etat(service).get("confirme"):
                cle, copie.propose = copie.propose, ""
            if copie.propose != avant:
                _noter(service, propose=len(copie.propose), confirme=False)
            if cle:
                _noter(service, message=ESSAI)
                reponse = enregistrer(cle)
                ok, message = _resultat(reponse, refus)
                if ok:
                    copie.vider()
                    break
                attente = _attente(reponse)
                essai = Essai(cle, attente == "compte", False) if attente else None
                _noter(service, message=message)         # l'utilisateur peut en copier une autre : la fenêtre reste ouverte
                continue
            if essai:                                    # une clé attend : on ne touche plus à la page, pour ne pas en créer une deuxième
                if time.time() < essai.prochain:
                    continue
                reponse = enregistrer(essai.cle)
                ok, message = _resultat(reponse, refus)
                if ok:
                    break
                attente = _attente(reponse)
                if attente == "compte" and not essai.compte:
                    essai.compte = True
                    _noter(service, message=message)
                    if nav is not None and not seul:
                        nav.montrer()
                if essai.compte or (attente and time.time() < essai.fin):
                    essai.reporter()
                    continue
                _noter(service, message=message)
                finie, essai = essai, None
                if finie.de_la_page:
                    essais -= 1
                    if essais <= 0:
                        break
                    cfg["refuses"] = cfg.get("refuses", []) + [finie.cle]
                continue
            if seul:
                continue
            if getattr(nav, "fermee", False):
                seul = True
                _noter(service, message="Fenêtre fermée. Copie ta clé depuis ton navigateur, ou annule et réessaie.")
                continue
            if copie.active and getattr(nav, "refusee", lambda: False)():      # Google n'accepte pas la connexion dans cette fenêtre : le vrai navigateur, lui, marche
                try:
                    _ouvrir_navigateur(cfg.get("ailleurs") or cfg["url"])
                    nav.fermer()
                    seul = True
                    _noter(service, message=cfg.get("a_toi_ailleurs") or REFUSEE)
                    continue
                except Exception:
                    copie.active = False
            r = pilote.pas(nav, cfg, memoire)
            memoire = r["etat"]
            if not r.get("muet"):
                vivant = time.time()
            elif time.time() - vivant > MUET_S:
                r["phase"] = "humain"
            if r["phase"] == "cle":
                _noter(service, message=ESSAI)
                reponse = enregistrer(r["cle"])
                ok, message = _resultat(reponse, refus)
                attente = "" if ok else _attente(reponse)
                if attente:
                    essai = Essai(r["cle"], attente == "compte", True)
                    _noter(service, message=message if essai.compte else ACTIVATION)
                    if essai.compte:
                        nav.montrer()
                    continue
                if not ok:
                    essais -= 1
                    if essais > 0:
                        cfg["refuses"] = cfg.get("refuses", []) + [r["cle"]]
                        continue
                break
            if r["phase"] != "attente" or r.get("muet") or memoire.get("clics"):
                calme = time.time()
            elif time.time() - calme > RETOUR_S and hasattr(nav, "revenir"):
                calme = time.time()
                try:
                    nav.revenir()
                except Exception:
                    pass                                 # page qui charge mal : le pilote continue
            if r["phase"] == "humain":
                if not montree:
                    nav.montrer()
                    montree = True
                    _noter(service, message=cfg.get("a_toi") or (A_TOI_NAVIGATEUR if hasattr(nav, "revenir") else A_TOI))
                precis = (cfg.get("dire") or {}).get(r.get("raison"))
                if precis and precis != dit:
                    dit = precis
                    nav.montrer()
                    _noter(service, message=precis)
                if r.get("raison") == "copier" and not demande:
                    demande = True
                    _noter(service, message="La clé est créée : clique sur « Copier » dans la fenêtre, je la prends.")
    finally:
        try:
            if nav is not None:
                nav.fermer()
        except Exception:
            pass
        _noter(service, actif=False, ok=ok, message=message, propose=0, confirme=False)


def lancer(service: str, titre: str, url: str, forme: str, enregistrer, echec: str, refus: str,
           cocher: str = "", delai_s: int = DELAI_S, faible: bool = False, extraire=None, plausible=None, a_toi: str = "", reglages: dict = None) -> dict:
    """Ouvre la fenêtre de HAPPY sur `url` et laisse le pilote créer la clé. `enregistrer(cle)` la teste et la range :
    il renvoie True (ou un message de réussite, ou {ok, message}). `extraire(texte)` : la clé de ce service dans un texte que
    l'utilisateur vient de copier, ou « ». `faible` : les clés de ce service n'ont pas de début reconnaissable. `cocher` : choix à faire sur la page (bouton radio).
    `reglages` : ce qu'un autre pilote attend en plus (happy_mail) ; « dire » y donne le message à montrer pour chaque raison."""
    if not pilote.dispo():
        return {"ok": False, "message": "La connexion automatique marche seulement dans la fenêtre de l'application HAPPY."}
    if not _reserver(service):
        return {"ok": True, "message": "Connexion déjà en cours."}
    copie = Copie(extraire, plausible)
    try:
        nav = pilote.ouvrir(titre, url)
    except Exception:
        _noter(service, actif=False, message="Impossible d'ouvrir la fenêtre.")
        return {"ok": False, "message": "Impossible d'ouvrir la fenêtre."}
    cfg = pilote.config(url, forme)
    if faible:
        cfg["faible"] = True
    if cocher:
        cfg["cocher"] = cocher
    if a_toi:
        cfg["a_toi"] = a_toi
    cfg.update(reglages or {})
    threading.Thread(target=_boucle, args=(service, cfg, enregistrer, nav, echec, refus, delai_s, copie), daemon=True,
                     name="connexion-" + service).start()
    return {"ok": True, "message": "Je m'en occupe…"}


DANS_NAVIGATEUR = "À toi : dans la page qui s'est ouverte, connecte-toi (Google marche), crée ta clé et copie-la. Je la prends aussitôt."


def par_navigateur(service: str, url: str, enregistrer, extraire, echec: str, refus: str, delai_s: int = 600, plausible=None, a_toi: str = "") -> dict:
    """La page des clés s'ouvre dans le navigateur de l'utilisateur, où ses comptes sont déjà connectés, et HAPPY prend la clé
    copiée. Google refuse souvent la connexion dans une fenêtre d'application, et pywebview envoie les fenêtres
    « Continuer avec Google » dans le navigateur : la fenêtre de HAPPY, elle, n'est alors jamais connectée."""
    if not _reserver(service):
        return {"ok": True, "message": "Connexion déjà en cours."}
    copie = Copie(extraire, plausible)
    try:
        _ouvrir_navigateur(url)
    except Exception:
        _noter(service, actif=False, message="Impossible d'ouvrir ton navigateur.")
        return {"ok": False, "message": "Impossible d'ouvrir ton navigateur."}
    a_toi = a_toi or DANS_NAVIGATEUR
    _noter(service, message=a_toi)
    threading.Thread(target=_boucle, args=(service, {}, enregistrer, None, echec, refus, delai_s, copie), daemon=True,
                     name="connexion-" + service).start()
    return {"ok": True, "message": a_toi}


# ------------------------------------------------------------------ OpenRouter : autorisation officielle (OAuth PKCE)
OPENROUTER_PAGE = "https://openrouter.ai/auth"
OPENROUTER_ECHANGE = "https://openrouter.ai/api/v1/auth/keys"
_PAGE_FIN = """<!doctype html><html lang="fr"><meta charset="utf-8"><title>HAPPY</title>
<body style="background:#050b14;color:#dff6ff;font:18px system-ui;display:grid;place-items:center;height:100vh;margin:0">
<p>%s</p></body></html>"""


def _ouvrir_navigateur(url: str):                        # remplaçable dans les tests
    webbrowser.open(url)


def autoriser_openrouter(enregistrer, delai_s: int = DELAI_S, extraire=None) -> dict:
    """OpenRouter sait donner une clé à une application : la page s'ouvre dans le navigateur, l'utilisateur clique sur
    « Authorize », et la clé arrive ici. Le retour se fait sur ce PC seulement (127.0.0.1), à une adresse tirée au hasard ;
    le code reçu ne vaut rien sans le secret gardé en mémoire (PKCE)."""
    service = "ia_openrouter"
    if not _reserver(service):
        return {"ok": True, "message": "Connexion déjà en cours."}
    copie = Copie(extraire)
    secret, chemin, recu = secrets.token_urlsafe(48), "/retour/" + secrets.token_urlsafe(16), {}

    class Retour(BaseHTTPRequestHandler):
        timeout = 5

        def log_message(self, *a):                       # le code ne va dans aucun journal
            pass

        def do_GET(self):
            u = urlparse(self.path)
            bon = secrets.compare_digest(u.path.encode(), chemin.encode())
            if bon:
                recu["code"] = (parse_qs(u.query).get("code") or [""])[0]
            texte = "C'est bon, tu peux fermer cette page et revenir dans HAPPY." if recu.get("code") else "Rien n'a été autorisé. Reviens dans HAPPY pour réessayer."
            corps = (_PAGE_FIN % texte).encode("utf-8")
            self.send_response(200 if bon else 404)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(corps)))
            self.end_headers()
            self.wfile.write(corps)

    try:
        serveur = HTTPServer(("127.0.0.1", 0), Retour)
        serveur.timeout = 0.5
        defi = base64.urlsafe_b64encode(hashlib.sha256(secret.encode()).digest()).rstrip(b"=").decode()
        _ouvrir_navigateur(OPENROUTER_PAGE + "?" + urlencode({
            "callback_url": f"http://localhost:{serveur.server_port}{chemin}", "code_challenge": defi,
            "code_challenge_method": "S256", "key_label": pilote.NOM_CLE}))
    except Exception:
        _noter(service, actif=False, message="Impossible d'ouvrir la page d'OpenRouter.")
        return {"ok": False, "message": "Impossible d'ouvrir la page d'OpenRouter."}
    message = "À toi : clique sur « Authorize » dans la page d'OpenRouter qui vient de s'ouvrir."
    _noter(service, message=message)

    def suivre():
        ok, fin, dit = False, time.time() + delai_s, "Je n'ai pas reçu ton accord. Réessaie, ou colle la clé toi-même."
        try:
            while time.time() < fin and "code" not in recu:
                if etat(service).get("annule"):
                    dit = "Passé."
                    return
                cle = copie.nouvelle()                   # il a préféré créer une clé et la copier
                if cle:
                    _noter(service, message=ESSAI)
                    ok, dit = _resultat(enregistrer(cle), dit)
                    if ok:
                        copie.vider()
                        return
                    _noter(service, message=dit)
                serveur.handle_request()
            if recu.get("code"):
                r = requests.post(OPENROUTER_ECHANGE, timeout=20, json={
                    "code": recu["code"], "code_verifier": secret, "code_challenge_method": "S256"})
                cle = str(r.json().get("key") or "") if r.status_code < 400 else ""
                ok, dit = _resultat(enregistrer(cle) if cle else False, "OpenRouter n'a pas donné de clé qui marche. Réessaie.")
        except Exception:
            dit = "OpenRouter ne répond pas pour l'instant. Réessaie dans une minute."
        finally:
            serveur.server_close()
            _noter(service, actif=False, ok=ok, message=dit)
    threading.Thread(target=suivre, daemon=True, name="autorisation-openrouter").start()
    return {"ok": True, "message": message}


def demarrer(recherche) -> dict:
    enregistrer, extraire = lambda cle: _enregistrer(recherche, cle), forme_copiee(FORME)
    echec = "Je n'ai pas réussi. Réessaie, ou colle la clé dans « Avancé »."
    refus = "La clé trouvée n'a pas marché. Réessaie, ou colle-la dans « Avancé »."
    if _presse_dispo() and not pilote.navigateur_dispo():
        return par_navigateur("recherche", URL, enregistrer, extraire, echec, refus)
    return lancer("recherche", "la recherche web", URL, FORME, enregistrer, echec, refus, extraire=extraire)
