"""
H.A.P.P.Y. -- notifications sur le téléphone (Web Push), même quand l'appli est fermée.

Le téléphone s'abonne (Réglages de l'appli › Notifications) ; HAPPY envoie ensuite un message chiffré au service
de notification d'Apple / Google (le contenu est illisible pour eux, seule la clé du téléphone le déchiffre).
Rien ne passe par un serveur à nous. Sur iPhone : iOS 16.4 ou plus, et l'appli doit être ajoutée à l'écran d'accueil.

Pousse : minuteur terminé, rappels de l'agenda, rappels « quand j'arrive », batterie critique.
Implémentation : RFC 8030 (Web Push), 8291 (chiffrement aes128gcm) et 8292 (VAPID), avec le seul module `cryptography`.
"""
import base64
import json
import os
import re
import sys
import threading
import time
import urllib.parse

import happy_disque

try:
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.hazmat.primitives.asymmetric.utils import decode_dss_signature
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    from cryptography.hazmat.primitives.kdf.hkdf import HKDF
    DISPO = True
    ERREUR_IMPORT = ""
except Exception as _e:                                 # pragma: no cover
    DISPO = False
    ERREUR_IMPORT = f"{type(_e).__name__}: {str(_e)[:140]}"

import requests

_core = None
derniere_erreur = ""          # dernier refus du service de notification (affiché sur le téléphone lors du test)
_verrou = threading.RLock()
MAX_ABONNEMENTS = 12
TAILLE_MAX_MESSAGE = 3000
# Le service de notification est choisi par le navigateur du téléphone ; on n'envoie qu'aux services connus.
HOTES_AUTORISES = ("push.apple.com", "fcm.googleapis.com", "android.googleapis.com",
                   "push.services.mozilla.com", "notify.windows.com")


def _b64(octets: bytes) -> str:
    return base64.urlsafe_b64encode(octets).rstrip(b"=").decode()


def _deb64(texte: str) -> bytes:
    texte = str(texte or "")
    return base64.urlsafe_b64decode(texte + "=" * (-len(texte) % 4))


def _dossier() -> str:
    return _core.DOSSIER_DONNEES


# ---------------------------------------------------------------- clés VAPID (identité de ce PC)
def _cle_privee():
    chemin = os.path.join(_dossier(), "push_vapid.pem")
    with _verrou:
        try:
            with open(chemin, "rb") as f:
                return serialization.load_pem_private_key(f.read(), password=None)
        except (OSError, ValueError):
            cle = ec.generate_private_key(ec.SECP256R1())
            pem = cle.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                    serialization.NoEncryption())
            tmp = chemin + ".tmp"
            with open(tmp, "wb") as f:
                f.write(pem)
            os.replace(tmp, chemin)
            return cle


def _pub_octets(cle_publique) -> bytes:
    return cle_publique.public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)


def cle_publique() -> str:
    """Clé « applicationServerKey » à donner au navigateur du téléphone (base64url)."""
    return _b64(_pub_octets(_cle_privee().public_key()))


def _jwt(endpoint: str) -> str:
    u = urllib.parse.urlparse(endpoint)
    sujet = (_core.CONFIG.get("mail_adresse") or "").strip()
    sujet = f"mailto:{sujet}" if "@" in sujet else "mailto:jarvis-notifications@example.com"
    en_tete = _b64(json.dumps({"typ": "JWT", "alg": "ES256"}, separators=(",", ":")).encode())
    corps = _b64(json.dumps({"aud": f"{u.scheme}://{u.netloc}", "exp": int(time.time()) + 12 * 3600, "sub": sujet},
                            separators=(",", ":")).encode())
    r, s = decode_dss_signature(_cle_privee().sign(f"{en_tete}.{corps}".encode(), ec.ECDSA(hashes.SHA256())))
    return f"{en_tete}.{corps}." + _b64(r.to_bytes(32, "big") + s.to_bytes(32, "big"))


# ---------------------------------------------------------------- chiffrement RFC 8291 (aes128gcm)
def chiffrer(donnees: bytes, p256dh: str, auth: str) -> bytes:
    ua_pub = _deb64(p256dh)
    secret_auth = _deb64(auth)
    ua_cle = ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), ua_pub)
    ephemere = ec.generate_private_key(ec.SECP256R1())
    as_pub = _pub_octets(ephemere.public_key())
    secret = ephemere.exchange(ec.ECDH(), ua_cle)
    ikm = HKDF(algorithm=hashes.SHA256(), length=32, salt=secret_auth,
               info=b"WebPush: info\x00" + ua_pub + as_pub).derive(secret)
    sel = os.urandom(16)
    cek = HKDF(algorithm=hashes.SHA256(), length=16, salt=sel, info=b"Content-Encoding: aes128gcm\x00").derive(ikm)
    nonce = HKDF(algorithm=hashes.SHA256(), length=12, salt=sel, info=b"Content-Encoding: nonce\x00").derive(ikm)
    chiffre = AESGCM(cek).encrypt(nonce, donnees + b"\x02", None)          # \x02 = dernier enregistrement
    return sel + (4096).to_bytes(4, "big") + bytes([len(as_pub)]) + as_pub + chiffre


# ---------------------------------------------------------------- abonnements
def _fichier() -> str:
    return os.path.join(_dossier(), "push.json")


def _lire() -> dict:
    return happy_disque.lire_json(_fichier(), {}, dict)


def _ecrire(d: dict):
    _core._ecrire_json_atomique(_fichier(), d)


def _endpoint_ok(endpoint: str) -> bool:
    u = urllib.parse.urlparse(str(endpoint or ""))
    if u.scheme != "https" or not u.hostname or len(endpoint) > 1000:
        return False
    return any(u.hostname == h or u.hostname.endswith("." + h) for h in HOTES_AUTORISES)


def _groupe(action: str, *args):
    """Prévient le groupe de PC (happy_mobile / happy_groupe) d'un changement."""
    mobile = sys.modules.get("happy_mobile")
    fonction = getattr(mobile, action, None) if mobile else None
    if fonction:
        try:
            fonction(*args)
        except Exception:
            _core.logger.exception("Push : groupe non prévenu.")


def abonner(appareil: str, sub: dict) -> tuple:
    if not DISPO:
        return False, "Module « cryptography » absent sur le PC (pip install cryptography)."
    try:
        endpoint = str(sub["endpoint"])
        p256dh = str(sub["keys"]["p256dh"])
        auth = str(sub["keys"]["auth"])
        if len(_deb64(p256dh)) != 65 or len(_deb64(auth)) < 16:
            raise ValueError
    except Exception:
        return False, "Abonnement invalide."
    if not _endpoint_ok(endpoint):
        _core.logger.warning("Notifications : service non reconnu (%s).", urllib.parse.urlparse(endpoint).hostname)
        return False, "Service de notification non reconnu."
    with _verrou:
        d = _lire()
        remplaces = [k for k, v in d.items() if v.get("endpoint") == endpoint and k != appareil]
        d = {k: v for k, v in d.items() if k not in remplaces}
        if appareil not in d and len(d) >= MAX_ABONNEMENTS:
            return False, "Trop d'appareils abonnés."
        d[appareil] = {"endpoint": endpoint, "p256dh": p256dh, "auth": auth, "date": time.time()}
        _ecrire(d)
    for k in remplaces:
        _groupe("_suppression", "push", k)
    _groupe("_changement")
    _core.logger.info("Notifications : téléphone abonné (%s).", urllib.parse.urlparse(endpoint).hostname)
    return True, "Notifications activées."


def desabonner(appareil: str) -> bool:
    with _verrou:
        d = _lire()
        trouve = appareil in d
        if trouve:
            del d[appareil]
            _ecrire(d)
    if trouve:
        _groupe("_suppression", "push", appareil)
        _groupe("_changement")
    return trouve


# ---------------------------------------------------------------- partage entre les PC du groupe (happy_groupe)
def exporter() -> dict:
    with _verrou:
        return _lire()


def fusionner(abonnements: dict, suppr: dict):
    """Abonnements faits sur un autre PC : le plus récent l'emporte, suppressions appliquées."""
    with _verrou:
        d = _lire()
        change = False
        for app, sub in abonnements.items():
            if not (isinstance(app, str) and isinstance(sub, dict) and _endpoint_ok(sub.get("endpoint", ""))
                    and isinstance(sub.get("p256dh"), str) and isinstance(sub.get("auth"), str)):
                continue
            date = float(sub.get("date", 0) or 0)
            if float(suppr.get(app, 0)) >= date or date <= float(d.get(app, {}).get("date", 0) or 0):
                continue
            d = {k: v for k, v in d.items() if v.get("endpoint") != sub["endpoint"]}
            d[app] = {"endpoint": sub["endpoint"], "p256dh": sub["p256dh"], "auth": sub["auth"], "date": date}
            change = True
        for app, t in suppr.items():
            if app in d and float(t) >= float(d[app].get("date", 0) or 0):
                del d[app]
                change = True
        if change:
            _ecrire(dict(list(d.items())[-MAX_ABONNEMENTS:]))


def exporter_cle() -> str:
    """Clé privée VAPID (PEM) : donnée au PC qui rejoint le groupe, pour signer les mêmes notifications."""
    return _cle_privee().private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                       serialization.NoEncryption()).decode()


def adopter_cle(pem: str):
    """Remplace la clé VAPID de ce PC par celle du groupe. Les abonnements faits avec
    l'ancienne clé ne marcheraient plus : le téléphone se réabonne tout seul (m.js)."""
    cle = serialization.load_pem_private_key(pem.encode(), password=None)
    if not isinstance(cle, ec.EllipticCurvePrivateKey):
        raise ValueError("clé VAPID invalide")
    chemin = os.path.join(_dossier(), "push_vapid.pem")
    with _verrou:
        tmp = chemin + ".tmp"
        with open(tmp, "wb") as f:
            f.write(pem.encode())
        os.replace(tmp, chemin)
        try:
            os.chmod(chemin, 0o600)
        except OSError:
            pass


def abonne(appareil: str) -> bool:
    return appareil in _lire()


# ---------------------------------------------------------------- envoi
def _noter_erreur(texte: str):
    global derniere_erreur
    derniere_erreur = texte


def _envoyer_un(ident: str, sub: dict, message: bytes) -> str:
    """"ok", "mort" (abonnement à supprimer) ou "echec"."""
    try:
        if not _endpoint_ok(sub["endpoint"]):
            return "mort"
        corps = chiffrer(message, sub["p256dh"], sub["auth"])
        r = requests.post(sub["endpoint"], data=corps, timeout=10, headers={
            "Authorization": f"vapid t={_jwt(sub['endpoint'])}, k={cle_publique()}",
            "Content-Encoding": "aes128gcm", "Content-Type": "application/octet-stream",
            "TTL": "86400", "Urgency": "high"})
        if r.status_code in (404, 410):
            return "mort"
        if r.status_code >= 300:
            _core.logger.warning("Notification refusée par le service (%s) : %s", r.status_code, r.text[:120])
            _noter_erreur(f"refusée par le service de notification (code {r.status_code} {r.text[:60].strip()})")
            return "echec"
        return "ok"
    except Exception as e:
        _core.logger.warning("Notification impossible : %s", e)
        _noter_erreur(f"envoi impossible ({type(e).__name__}: {str(e)[:80]})")
        return "echec"


def envoyer(titre: str, corps: str, appareils=None, attendre: bool = False, extra: dict = None) -> int:
    """Envoie à tous les téléphones abonnés (ou à `appareils`). Renvoie le nombre d'envois réussis.
    `extra` (6.0) : boutons d'action, lien à ouvrir, clé d'action (voir pousser_question)."""
    if not DISPO:
        return 0
    contenu = {"titre": str(titre)[:60], "corps": str(corps)[:300], "t": int(time.time())}
    contenu.update(extra or {})
    message = json.dumps(contenu, ensure_ascii=False).encode()
    if len(message) > TAILLE_MAX_MESSAGE:                     # (on raccourcit le texte, jamais la clé ni les boutons)
        contenu["corps"] = contenu["corps"][:max(40, len(contenu["corps"]) - (len(message) - TAILLE_MAX_MESSAGE) - 8)]
        message = json.dumps(contenu, ensure_ascii=False).encode()[:TAILLE_MAX_MESSAGE]
    with _verrou:
        abos = {k: v for k, v in _lire().items() if appareils is None or k in appareils}
    resultats = {}

    def un(ident, sub):
        resultats[ident] = _envoyer_un(ident, sub, message)

    fils = [threading.Thread(target=un, args=(k, v), daemon=True) for k, v in abos.items()]
    for f in fils:
        f.start()
    if attendre:
        for f in fils:
            f.join(15)
    morts = [k for k, v in resultats.items() if v == "mort"]
    for k in morts:
        desabonner(k)
    return sum(1 for v in resultats.values() if v == "ok")


# ------------------------------------------------------------------
# 6.0 : NOTIFICATIONS À BOUTONS (« Valider / Annuler / Plus tard »)
# ------------------------------------------------------------------
# Chaque question porte une CLÉ D'ACTION aléatoire (128 bits), à usage unique, valable 15 minutes. Le bouton de la
# notification la renvoie au PC (/api/notif_action) : pas besoin du jeton du téléphone dans le service worker, et la
# clé ne vaut que pour CETTE question. Le contenu de la notification est chiffré pour le seul téléphone (RFC 8291).
# Sur iPhone, iOS n'affiche pas les boutons des applis web : toucher la notification ouvre l'appli sur la question.
ACTIONS_NOTIF = {}            # genre -> fonction(ref, action) -> message  (enregistrées par les modules)
_questions = {}               # clé -> {genre, ref, actions, texte, lien, exp, plus_tard_min}
CLE_VALIDITE_S = 15 * 60


def pousser_question(texte: str, genre: str, ref: str, actions: list, lien: str = "/", plus_tard_min: int = 10) -> str:
    """Notification avec boutons. `actions` = [(action, libellé)] parmi oui / non / ok / plus_tard. Renvoie la clé."""
    import secrets
    cle = secrets.token_urlsafe(16)
    q = {"genre": genre, "ref": str(ref), "actions": [(str(a), str(l)[:20]) for a, l in actions][:3],
         "texte": re.sub(r"^\W+", "", str(texte or "")).strip(), "lien": lien, "exp": time.time() + CLE_VALIDITE_S,
         "plus_tard_min": plus_tard_min}
    with _verrou:
        for k in [k for k, v in _questions.items() if v["exp"] < time.time()]:
            del _questions[k]
        _questions[cle] = q
    extra = {"actions": [{"action": a, "title": l} for a, l in q["actions"]], "url": lien, "cle": cle, "genre": genre}
    try:
        if _lire():
            threading.Thread(target=envoyer, args=("HAPPY", q["texte"]), kwargs={"extra": extra},
                             daemon=True, name="jarvis-push-question").start()
    except Exception:
        _core.logger.exception("Push : question impossible")
    return cle


def traiter_action(cle: str, action: str) -> dict:
    """Bouton touché sur le téléphone. La clé est consommée (usage unique)."""
    with _verrou:
        q = _questions.pop(str(cle or ""), None)
    if not q or q["exp"] < time.time():
        return {"ok": False, "message": "Cette notification a expiré : ouvre l'appli HAPPY."}
    if action not in {a for a, _ in q["actions"]}:
        return {"ok": False, "message": "Action inconnue."}
    fonction = ACTIONS_NOTIF.get(q["genre"])
    message = ""
    if fonction is not None:
        try:
            message = fonction(q["ref"], action) or ""
        except Exception:
            _core.logger.exception("Action de notification en échec")
            message = "Erreur côté PC."
    if action == "plus_tard":                                  # on repose la même question plus tard
        minutes = max(1, int(q.get("plus_tard_min") or 10))
        t = threading.Timer(minutes * 60, pousser_question,
                            args=(q["texte"], q["genre"], q["ref"], q["actions"], q["lien"], minutes))
        t.daemon = True
        t.start()
        message = message or f"Je te le redemande dans {minutes} minutes."
    _core.logger.info("Notification : « %s » -> %s", q["texte"][:60], action)
    return {"ok": True, "message": message}


def _ecran(texte: str) -> str:
    """L'écran du téléphone que cette alerte concerne : la toucher l'ouvre directement."""
    for motif, page in ((r"Nouvel appareil sur ton réseau", "reseau"), (r"Tâche de fond", "taches_fond"), (r"\b[ÉEée]quipe\b", "equipe"), (r"Minuteur terminé", "minuteur")):
        if re.search(motif, str(texte or "")):
            return "/?action=" + page
    return "/"


def pousser_alerte(texte: str):
    """Branché sur jarvis.pousser_alerte : n'attend jamais, ne lève jamais d'exception."""
    try:
        if _lire():
            threading.Thread(target=envoyer, args=("HAPPY", texte), kwargs={"extra": {"url": _ecran(texte)}},
                             daemon=True, name="jarvis-push").start()
    except Exception:
        _core.logger.exception("Push : erreur")


def enregistrer(core):
    global _core
    _core = core
    core.pousser_question = pousser_question
    core.ACTIONS_NOTIF = ACTIONS_NOTIF
    hooks = getattr(core, "HOOKS_PUSH", None)
    if hooks is not None and pousser_alerte not in hooks:
        hooks.append(pousser_alerte)
