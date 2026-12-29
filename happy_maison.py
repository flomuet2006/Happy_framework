"""
H.A.P.P.Y. -- CONNECTER SA MAISON EN UN CLIC (Home Assistant)
===============================================================
« Connecter ma maison » : HAPPY cherche Home Assistant sur le réseau de la maison, ouvre SA page de connexion dans
le navigateur, et garde l'accès une fois que l'utilisateur s'est connecté. Plus de jeton à créer ni à recopier.

    * Recherche : l'adresse déjà connue, les noms habituels, puis le port 8123 des appareils du réseau (adresses privées
      seulement). Une réponse ne compte que si c'est bien Home Assistant (son /manifest.json).
    * Connexion : la connexion officielle de Home Assistant (/auth/authorize, puis /auth/token). HAPPY ne voit jamais le mot de passe.
    * L'accès durable (« refresh token ») va au coffre de ce PC ; il donne des accès de 30 minutes, gardés en mémoire.
      Home Assistant l'oublie après 90 jours sans usage : un clic suffit alors pour se reconnecter.

Le pilotage des appareils reste dans happy_domotique ; un jeton collé à la main marche toujours.
"""
import base64
import hashlib
import ipaddress
import re
import secrets
import socket
import threading
import time
import urllib.parse
import webbrowser
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, HTTPServer

import requests

_dom = None                                              # happy_domotique, donné par enregistrer()
_etat = {"actif": False, "ok": False, "message": "", "numero": 0}
_verrou = threading.Lock()                               # l'état de la connexion en cours
_verrou_acces = threading.Lock()                         # un seul renouvellement d'accès à la fois
_acces = {"jeton": "", "fin": 0.0}
PORT = 8123
NOMS = ("homeassistant.local", "homeassistant", "hassio.local", "127.0.0.1")
DELAI = 8
ATTENTE_S = 300
RECONNECTER = "Home Assistant a oublié HAPPY : clique sur « Connecter ma maison » dans Réglages › Connexions › Maison connectée."
INTROUVABLE = "Je ne trouve pas Home Assistant sur ton réseau. Vérifie qu'il est allumé, ou écris son adresse ci-dessous."
A_TOI = "À toi : connecte-toi à Home Assistant dans la page qui s'est ouverte. Je fais la suite."
_PAGE = ("<!doctype html><meta charset='utf-8'><title>HAPPY</title><body style='font-family:sans-serif;"
         "background:#0b1220;color:#dbe7ff;display:grid;place-items:center;height:90vh'><div><h2>{titre}</h2>"
         "<p>{texte}</p></div></body>")


# ------------------------------------------------------------------ trouver Home Assistant
def adresse_complete(texte: str) -> str:
    """« 192.168.1.20 » ou « homeassistant.local » -> adresse entière ; "" si ce n'est pas une adresse."""
    t = str(texte or "").strip().rstrip("/")
    if not t:
        return ""
    if "://" not in t:
        hote = t.split("/")[0]
        local = ":" not in hote and (re.fullmatch(r"[\d.]+", hote) or "." not in hote or hote.endswith((".local", ".lan", ".home")))
        t = ("http://" + hote + f":{PORT}" + t[len(hote):]) if local else ("http://" if re.search(r":\d+$", hote) else "https://") + t
    m = re.fullmatch(r"(https?://[A-Za-z0-9.\-\[\]:]+)(/.*)?", t)
    # une adresse copiée depuis le navigateur finit souvent par le nom d'une page (/lovelace/0, /dashboard…)
    return m.group(1) if m else ""


def est_home_assistant(url: str, delai: float = 3.0) -> bool:
    try:
        r = requests.get(url + "/manifest.json", timeout=delai)
        return r.status_code == 200 and "home assistant" in str((r.json() or {}).get("name", "")).lower()
    except Exception:
        return False


def _mon_reseau() -> list:
    """Les adresses du réseau de la maison (/24), sans rien envoyer : on demande juste à Windows par où il sortirait."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("192.0.2.1", 9))
        ip = ipaddress.ip_address(s.getsockname()[0])
    except OSError:
        return []
    finally:
        s.close()
    if not ip.is_private or ip.is_loopback:
        return []
    return [str(h) for h in ipaddress.ip_network(f"{ip}/24", strict=False).hosts()]


def _ouvert(ip: str) -> bool:
    try:
        with socket.create_connection((ip, PORT), timeout=0.8):
            return True
    except OSError:
        return False


def chercher(connue: str = "") -> str:
    """L'adresse de Home Assistant, ou "" s'il est introuvable."""
    essais = ([connue] if connue else []) + [f"http://{n}:{PORT}" for n in NOMS]
    with ThreadPoolExecutor(64) as fil:
        trouve = next((u for u, ok in zip(essais, fil.map(est_home_assistant, essais)) if ok), "")
        if trouve:
            return trouve
        reseau = _mon_reseau()
        for ip, ok in zip(reseau, fil.map(_ouvert, reseau)):
            if ok and est_home_assistant(f"http://{ip}:{PORT}"):
                return f"http://{ip}:{PORT}"
    return ""


# ------------------------------------------------------------------ l'accès
def _config():
    return _dom._core.CONFIG


def connecte() -> bool:
    return bool(_config().get("ha_connexion_jeton"))


def oublier_acces():
    with _verrou_acces:
        _acces.update(jeton="", fin=0.0)


def _demander_jeton(url: str, **donnees) -> dict:
    r = requests.post(url + "/auth/token", data=donnees, timeout=DELAI, allow_redirects=False)
    try:
        d = r.json()
    except ValueError:
        d = {}
    if r.status_code == 200 and d.get("access_token"):
        return d
    if r.status_code in (400, 403):
        raise RuntimeError(RECONNECTER)
    raise RuntimeError(f"Home Assistant a répondu {r.status_code}.")


def jeton(url: str, frais: bool = False) -> str:
    """Un accès valable, renouvelé quand il expire."""
    with _verrou_acces:
        if frais or time.time() >= _acces["fin"]:
            c = _config()
            d = _demander_jeton(url, grant_type="refresh_token", refresh_token=c.get("ha_connexion_jeton", ""), client_id=c.get("ha_client", ""))
            _acces.update(jeton=d["access_token"], fin=time.time() + int(d.get("expires_in", 1800)) - 60)
        return _acces["jeton"]


def _revoquer(url: str, durable: str):
    """Rend l'accès à Home Assistant ; s'il est éteint, tant pis : l'accès est de toute façon effacé d'ici."""
    if url and durable:
        try:
            requests.post(url + "/auth/revoke", data={"token": durable}, timeout=4, allow_redirects=False)
        except Exception:
            pass


def deconnecter() -> dict:
    annuler()
    c = _config()
    _revoquer(str(c.get("ha_url") or ""), str(c.get("ha_connexion_jeton") or ""))
    c.update(ha_connexion_jeton="", ha_client="", ha_jeton="")
    oublier_acces()
    _dom.vider_cache()
    _dom._core.sauvegarder_config()
    return {"ok": True, "message": "Maison déconnectée."}


# ------------------------------------------------------------------ « Connecter ma maison »
def etat() -> dict:
    with _verrou:
        return {k: _etat[k] for k in ("actif", "ok", "message")}


def _noter(numero: int, **kw) -> bool:
    """Seule la dernière demande peut écrire : une demande annulée ne revient pas parler par-dessus."""
    with _verrou:
        if _etat["numero"] != numero:
            return False
        _etat.update(kw)
        return True


def annuler() -> dict:
    with _verrou:
        _etat.update(actif=False, ok=False, message="", numero=_etat["numero"] + 1)
    return {"ok": True, "message": ""}


def connecter(adresse: str = "") -> dict:
    voulue = adresse_complete(adresse)
    if adresse.strip() and not voulue:
        return {"ok": False, "message": "Adresse invalide (ex : http://homeassistant.local:8123)."}
    with _verrou:
        if _etat["actif"]:
            return {"ok": True, "message": _etat["message"]}
        numero = _etat["numero"] + 1
        _etat.update(actif=True, ok=False, message="Je cherche Home Assistant sur ton réseau…", numero=numero)
    threading.Thread(target=_mener, args=(voulue, numero), daemon=True, name="happy-maison-connexion").start()
    return {"ok": True, "message": "Je cherche Home Assistant sur ton réseau…"}


def _mener(voulue: str, numero: int):
    ok, message = False, "Je n'ai pas réussi. Réessaie, ou utilise un jeton (« Avancé »)."
    try:
        # une adresse écrite par l'utilisateur est la seule essayée : on ne connecte pas une autre maison à sa place
        url = (voulue if est_home_assistant(voulue, 6) else "") if voulue else chercher(_dom._reglages()[0])
        if not url:
            message = "Home Assistant ne répond pas à cette adresse. Vérifie-la, ou efface-la : je cherche tout seul." if voulue else INTROUVABLE
        else:
            ok, message = _se_connecter(url, numero)
    except requests.exceptions.RequestException:
        message = "Home Assistant ne répond plus. Réessaie dans un instant."
    except Exception:
        _dom._core.logger.exception("Connexion à la maison impossible")
    finally:
        _noter(numero, actif=False, ok=ok, message=message)


def _se_connecter(url: str, numero: int):
    verifieur, controle, recu = secrets.token_urlsafe(48), secrets.token_urlsafe(24), {}
    defi = base64.urlsafe_b64encode(hashlib.sha256(verifieur.encode()).digest()).decode().rstrip("=")

    class Retour(BaseHTTPRequestHandler):
        def do_GET(self):
            q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            if not secrets.compare_digest((q.get("state") or [""])[0].encode(), controle.encode()) or not q.get("code"):
                self.send_response(404)
                self.end_headers()
                return
            recu["code"] = q["code"][0]
            page = _PAGE.format(titre="HAPPY est connecté à ta maison ✓", texte="Tu peux fermer cet onglet.").encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(page)))
            self.end_headers()
            self.wfile.write(page)

        def log_message(self, *a):
            pass

    with HTTPServer(("127.0.0.1", 0), Retour) as serveur:
        serveur.timeout = 0.5
        client = f"http://127.0.0.1:{serveur.server_address[1]}/"
        lien = url + "/auth/authorize?" + urllib.parse.urlencode({
            "response_type": "code", "client_id": client, "redirect_uri": client, "state": controle,
            "code_challenge": defi, "code_challenge_method": "S256"})
        if not _noter(numero, message=A_TOI):
            return False, ""
        webbrowser.open(lien)
        fin = time.time() + ATTENTE_S
        while not recu:
            if time.time() > fin:
                return False, "Je n'ai pas eu de réponse. Clique à nouveau sur « Connecter ma maison »."
            if not _noter(numero):                       # annulé
                return False, ""
            serveur.handle_request()
    d = _demander_jeton(url, grant_type="authorization_code", code=recu["code"], client_id=client, code_verifier=verifieur)
    if not _noter(numero):
        _revoquer(url, d.get("refresh_token", ""))
        return False, ""
    c = _config()
    ancien = (str(c.get("ha_url") or ""), str(c.get("ha_connexion_jeton") or ""))
    c.update(ha_url=url, ha_connexion_jeton=d["refresh_token"], ha_client=client, ha_jeton="")
    with _verrou_acces:
        _acces.update(jeton=d["access_token"], fin=time.time() + int(d.get("expires_in", 1800)) - 60)
    _dom.vider_cache()
    _dom._core.sauvegarder_config()
    _revoquer(*ancien)
    r = _dom.tester()
    return r["ok"], r["message"]


def enregistrer(domotique):
    global _dom
    _dom = domotique
    for cle in ("ha_connexion_jeton", "ha_client"):
        domotique._core.CONFIG.setdefault(cle, "")
