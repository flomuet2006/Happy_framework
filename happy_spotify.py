"""
H.A.P.P.Y. -- Spotify (API officielle, connexion « PKCE » : aucun mot de passe ni secret n'est stocké).

Pourquoi : un simple lien Spotify ouvre la playlist mais ne la LANCE pas. Avec l'API officielle (Spotify Premium
requis), HAPPY peut lancer la lecture d'une playlist sur ce PC, à la voix, depuis un mode, ou depuis le téléphone.

Mise en place (une seule fois, dans Réglages › Spotify) :
  1. developer.spotify.com/dashboard -> Create app, « Redirect URI » = http://127.0.0.1:8888/callback, cocher « Web API ».
  2. Copier le « Client ID » dans HAPPY, cliquer sur Connecter, accepter dans le navigateur.
Le jeton d'accès est renouvelé automatiquement ; il reste au coffre de ce PC (jamais envoyé ailleurs qu'à Spotify).
"""
import base64
import hashlib
import json
import os
import re
import secrets
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer

import happy_coffre

_core = None
PORT_CALLBACK = 8888
REDIRECT = f"http://127.0.0.1:{PORT_CALLBACK}/callback"
AUTH_URL = "https://accounts.spotify.com/authorize"
TOKEN_URL = "https://accounts.spotify.com/api/token"
API = "https://api.spotify.com/v1"
SCOPES = "user-modify-playback-state user-read-playback-state user-read-private"
DUREE_CONNEXION = 300         # secondes pour accepter dans le navigateur
_verrou = threading.RLock()
_conn = {"actif": False, "message": "", "serveur": None}
JETONS = ("access_token", "refresh_token")           # au coffre ; le reste (nom, Client ID, date) dans spotify.json
_RE_CLIENT = re.compile(r"^[A-Za-z0-9]{20,40}$")
_RE_URI = re.compile(r"^spotify:(playlist|album|track|artist|show):([A-Za-z0-9]{22})$")


def _chemin() -> str:
    return os.path.join(getattr(_core, "DOSSIER_DONNEES", __import__("happy_chemins").dossier_donnees()), "spotify.json")


def _lire() -> dict:
    """Les réglages de Spotify, avec les jetons du coffre. Des jetons encore en clair (version d'avant) y sont rangés."""
    try:
        with open(_chemin(), "r", encoding="utf-8") as f:
            d = json.load(f)
        if not isinstance(d, dict):
            d = {}
    except (OSError, ValueError):
        d = {}
    en_clair = [k for k in JETONS if d.get(k)]
    for k in JETONS:
        if not d.get(k):
            d[k] = happy_coffre.lire("spotify." + k)
    if en_clair:
        _ecrire(d)
    return {k: v for k, v in d.items() if v or k not in JETONS}


def _ecrire(d: dict):
    rates = happy_coffre.ranger({"spotify." + k: str(d.get(k) or "") for k in JETONS})
    reste = d if rates else {k: v for k, v in d.items() if k not in JETONS}      # coffre refusé : rien n'est perdu
    os.makedirs(os.path.dirname(_chemin()), exist_ok=True)
    tmp = _chemin() + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(reste, f, ensure_ascii=False, indent=2)
    os.replace(tmp, _chemin())


def _http(methode, url, corps=None, json_=None, headers=None, timeout=15):
    data, h = None, dict(headers or {})
    if json_ is not None:
        data = json.dumps(json_).encode()
        h["Content-Type"] = "application/json"
    elif corps is not None:
        data = urllib.parse.urlencode(corps).encode()
        h["Content-Type"] = "application/x-www-form-urlencoded"
    req = urllib.request.Request(url, data=data, headers=h, method=methode)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            brut, code = r.read(), r.status
    except urllib.error.HTTPError as e:
        brut, code = e.read(), e.code
    try:
        d = json.loads(brut) if brut else {}
    except ValueError:
        d = {}
    return code, d


def _enregistrer_jetons(d: dict):
    with _verrou:
        cfg = _lire()
        cfg["access_token"] = d["access_token"]
        cfg["expires_at"] = time.time() + int(d.get("expires_in", 3600)) - 60
        if d.get("refresh_token"):
            cfg["refresh_token"] = d["refresh_token"]
        _ecrire(cfg)


def _jeton_valide(forcer=False):
    cfg = _lire()
    if not cfg.get("refresh_token") or not cfg.get("client_id"):
        return None
    if not forcer and cfg.get("access_token") and time.time() < cfg.get("expires_at", 0):
        return cfg["access_token"]
    code, d = _http("POST", TOKEN_URL, corps={"grant_type": "refresh_token", "refresh_token": cfg["refresh_token"],
                                              "client_id": cfg["client_id"]})
    if code != 200 or "access_token" not in d:
        return None
    _enregistrer_jetons(d)
    return d["access_token"]


def connecte() -> bool:
    cfg = _lire()
    return bool(cfg.get("refresh_token") and cfg.get("client_id"))


def etat() -> dict:
    cfg = _lire()
    return {"connecte": connecte(), "client_id": bool(cfg.get("client_id")), "nom": cfg.get("nom", ""),
            "premium": cfg.get("premium"), "en_cours": _conn["actif"], "message": _conn["message"], "redirect": REDIRECT}


def deconnecter() -> dict:
    with _verrou:
        _arreter_serveur()
        try:
            os.remove(_chemin())
        except OSError:
            pass
        happy_coffre.ranger({"spotify." + k: "" for k in JETONS})
        _conn["message"] = ""
    return etat()


def _arreter_serveur():
    s = _conn.get("serveur")
    _conn["actif"] = False
    _conn["serveur"] = None
    if s:
        try:
            s.server_close()
        except Exception:
            pass


def connecter(client_id: str, ouvrir=True) -> dict:
    """Lance la connexion : ouvre la page d'autorisation Spotify et attend le retour sur 127.0.0.1:8888."""
    client_id = (client_id or "").strip()
    if not _RE_CLIENT.match(client_id):
        return {"ok": False, "message": "Le Client ID est invalide (32 caractères, lettres et chiffres).", **etat()}
    with _verrou:
        _arreter_serveur()
        verifier = secrets.token_urlsafe(64)[:96]
        defi = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
        state = secrets.token_urlsafe(16)
        resultat = {"fini": False}

        class Retour(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def _page(self, texte, code=200):
                corps = ("<!doctype html><meta charset=utf-8><title>HAPPY</title><body style=\"font-family:system-ui;"
                         "background:#04070d;color:#e8f3fb;text-align:center;padding-top:20vh\"><h2>" + texte +
                         "</h2><p>Tu peux fermer cette page.</p>").encode()
                self.send_response(code)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(corps)))
                self.end_headers()
                self.wfile.write(corps)

            def do_GET(self):
                url = urllib.parse.urlparse(self.path)
                if url.path != "/callback":
                    return self._page("HAPPY", 404)
                q = urllib.parse.parse_qs(url.query)
                if q.get("state", [""])[0] != state:
                    return self._page("Lien non reconnu.", 400)
                if "code" not in q:
                    _conn["message"] = "Autorisation refusée dans Spotify."
                    resultat["fini"] = True
                    return self._page("Autorisation refusée.")
                try:
                    c, d = _http("POST", TOKEN_URL, corps={"grant_type": "authorization_code", "code": q["code"][0],
                                                           "redirect_uri": REDIRECT, "client_id": client_id,
                                                           "code_verifier": verifier})
                    if c != 200 or "access_token" not in d:
                        raise RuntimeError(d.get("error_description") or d.get("error") or f"HTTP {c}")
                    cfg = _lire()
                    cfg["client_id"] = client_id
                    _ecrire(cfg)
                    _enregistrer_jetons(d)
                    c2, me = _http("GET", API + "/me", headers={"Authorization": "Bearer " + d["access_token"]})
                    cfg = _lire()
                    if c2 == 200:
                        cfg["nom"] = me.get("display_name") or me.get("id") or ""
                        cfg["premium"] = (me.get("product") == "premium") if me.get("product") else None
                    _ecrire(cfg)
                    _conn["message"] = "Spotify connecté."
                    self._page("Spotify est connecté à HAPPY.")
                except Exception as e:
                    _conn["message"] = f"Connexion impossible : {e}"
                    self._page("Connexion impossible.", 500)
                resultat["fini"] = True

        try:
            serveur = HTTPServer(("127.0.0.1", PORT_CALLBACK), Retour)
        except OSError:
            return {"ok": False, "message": f"Le port {PORT_CALLBACK} est déjà utilisé sur ce PC.", **etat()}
        serveur.timeout = 1
        _conn.update(serveur=serveur, actif=True, message="En attente de ton accord dans le navigateur…")

        def attendre():
            fin = time.time() + DUREE_CONNEXION
            while time.time() < fin and not resultat["fini"] and _conn.get("serveur") is serveur:
                try:
                    serveur.handle_request()
                except Exception:
                    break
            with _verrou:
                if _conn.get("serveur") is serveur:
                    if not resultat["fini"]:
                        _conn["message"] = "Délai dépassé : recommence la connexion."
                    _arreter_serveur()
        threading.Thread(target=attendre, daemon=True, name="jarvis-spotify-auth").start()
        url = AUTH_URL + "?" + urllib.parse.urlencode({
            "client_id": client_id, "response_type": "code", "redirect_uri": REDIRECT, "scope": SCOPES,
            "code_challenge_method": "S256", "code_challenge": defi, "state": state})
    if ouvrir:
        try:
            webbrowser.open(url)
        except Exception:
            pass
    return {"ok": True, "url": url, "message": _conn["message"], **etat()}


# ---------------------------------------------------------------- lecture
def _api(methode, chemin, jeton, query=None, json_=None):
    url = API + chemin + (("?" + urllib.parse.urlencode(query)) if query else "")
    return _http(methode, url, json_=json_, headers={"Authorization": "Bearer " + jeton})


def _trouver_appareil(jeton, delai=15):
    """Appareil Spotify de CE PC : on laisse à l'appli le temps de démarrer si besoin."""
    fin, lance = time.time() + delai, False
    while True:
        code, d = _api("GET", "/me/player/devices", jeton)
        appareils = d.get("devices") or [] if code == 200 else []
        if appareils:
            for choix in (lambda a: a.get("is_active"), lambda a: str(a.get("type", "")).lower() == "computer", lambda a: True):
                for a in appareils:
                    if choix(a) and a.get("id"):
                        return a["id"]
        if time.time() > fin:
            return None
        if not lance:                      # Spotify n'est pas ouvert : on le démarre
            lance = True
            try:
                import happy_os
                happy_os.ouvrir("spotify:")
            except Exception:
                pass
        time.sleep(1.5)


def lancer(uri: str) -> str:
    """Lance la lecture d'une playlist / d'un album / d'un titre (uri : spotify:playlist:ID). Spotify Premium requis."""
    m = _RE_URI.match(uri or "")
    if not m:
        return "Lien Spotify invalide."
    jeton = _jeton_valide()
    if not jeton:
        return "Spotify n'est pas connecté : fais la connexion dans Réglages › Spotify."
    appareil = _trouver_appareil(jeton)
    if not appareil:
        return "Je ne trouve pas Spotify ouvert sur ce PC : ouvre l'application Spotify et réessaie."
    corps = {"uris": [uri]} if m.group(1) == "track" else {"context_uri": uri}
    for essai in range(3):
        code, d = _api("PUT", "/me/player/play", jeton, {"device_id": appareil}, corps)
        if code in (200, 202, 204):
            return "Playlist lancée dans Spotify."
        if code == 401 and essai == 0:
            jeton = _jeton_valide(forcer=True) or jeton
            continue
        if code == 404:                       # appareil pas encore « actif » : on lui transfère la lecture
            _api("PUT", "/me/player", jeton, None, {"device_ids": [appareil], "play": False})
            time.sleep(1.5)
            continue
        if code == 403:
            raison = ((d.get("error") or {}).get("reason") or "").upper() if isinstance(d.get("error"), dict) else ""
            return "Spotify Premium est nécessaire pour lancer la lecture." if "PREMIUM" in raison else "Spotify a refusé la commande (compte ou appareil)."
        break
    msg = (d.get("error") or {}).get("message") if isinstance(d.get("error"), dict) else ""
    return f"Spotify n'a pas lancé la lecture ({code}){' : ' + msg if msg else ''}."


def enregistrer(core):
    global _core
    _core = core
