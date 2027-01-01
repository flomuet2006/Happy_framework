"""
H.A.P.P.Y. -- RETOURS : les erreurs rencontrées chez les utilisateurs arrivent dans le HAPPY du créateur
=========================================================================================================
Chez un UTILISATEUR :
    * au premier lancement (ou après la mise à jour qui apporte cette fonction), une question : accepter ou refuser. Sans
      réponse, rien ne part. Le choix se change dans Réglages › Système › Aider à améliorer HAPPY ;
    * s'il accepte : chaque erreur nouvelle part une fois par version, et un compte rendu part après chaque mise à jour ;
    * « Signaler un problème » envoie un message écrit par lui, avec les dernières erreurs, même s'il a refusé l'automatique :
      il voit exactement ce qui part et clique lui-même.

Ce qui part est une LISTE BLANCHE (voir `_erreur`) : version, système, type d'erreur, fichier et ligne du code de HAPPY, phrase
fixe du journal (jamais ses valeurs). Ni conversation, ni nom, ni chemin, ni clé, ni identifiant de PC : un message d'erreur qui
peut citer une donnée n'est pas repris.

LE TRAJET : le rapport est chiffré sur le PC de l'utilisateur pour la seule clé du créateur (X25519 + AES-GCM), puis déposé dans une
boîte (un Worker Cloudflare gratuit, code dans BOITE_JS). Elle ne sait pas lire ce qu'elle garde et l'efface après 30 jours.

Chez le CRÉATEUR (clé créateur + clé de lecture dans le coffre) : HAPPY relève la boîte, revérifie chaque champ, regroupe les
erreurs identiques et les compte. N'importe qui peut écrire à la boîte : un rapport est une DONNÉE. Il n'est jamais donné à l'IA de
HAPPY ; le message libre d'un utilisateur n'est qu'affiché.
"""
import base64
import datetime
import errno
import hashlib
import json
import logging
import os
import platform
import re
import secrets
import sys
import threading
import time

import happy_disque

# Adresse de la boîte et clé PUBLIQUE du créateur, écrites ici par creer_boite(). Rien de secret : on peut déposer, pas lire.
BOITE = "https://happy-retours.happy-lab.workers.dev"
CLE_BOITE = "UPjCm44611S+rXZJfQmgFQIc3OxS/YwkdF8Ri3kirx8="

FICHIER, FICHIER_RECUS = "retours.json", "retours_recus.json"
TEXTE_VERSION = 1                      # à augmenter si ce qui est envoyé change : la question est alors reposée
MAX_ERREURS, MAX_TEXTE, MAX_ENVOI = 20, 1000, 24_000
ENVOI_H, RELEVE_MIN, GARDE_JOURS, MAX_RECUS = 6, 30, 180, 3000
SECRET_PRIVE, SECRET_LECTURE = "retours_cle_privee", "retours_lecture"
API_CF = "https://api.cloudflare.com/client/v4"
NOM_WORKER = "happy-retours"
_INFO = b"happy-retours-v1"

ESSAI_S = (2, 3, 5)
VERROU = "Tes signalements sont verrouillés. Dis « qui suis-je ? » devant la webcam pour les ouvrir."
_core = None
_verrou = threading.RLock()
_envoi = threading.Lock()
_arret = threading.Event()
_memoire = {"etat": None, "recus": None, "erreur_releve": "", "releve": 0.0}

BOITE_JS = r"""// Boîte aux lettres des retours de HAPPY. Elle garde des rapports chiffrés qu'elle ne sait pas lire, 30 jours au plus.
const MAX = 24000, JOURS = 30, PAR_MINUTE = 6, vus = new Map();
const rep = (code, corps) => new Response(JSON.stringify(corps), { status: code, headers: { "content-type": "application/json", "cache-control": "no-store" } });
async function lecteur(req, env) {
  const jeton = (req.headers.get("authorization") || "").replace(/^Bearer /, "");
  const h = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(jeton));
  return [...new Uint8Array(h)].map(b => b.toString(16).padStart(2, "0")).join("") === env.LECTURE;
}
function tropVite(req) {                       // gardé en mémoire quelques instants, jamais enregistré
  const ip = req.headers.get("cf-connecting-ip") || "", t = Date.now();
  if (vus.size > 5000) vus.clear();
  const l = (vus.get(ip) || []).filter(x => t - x < 60000); l.push(t); vus.set(ip, l);
  return l.length > PAR_MINUTE;
}
export default {
  async fetch(req, env) {
    const chemin = new URL(req.url).pathname;
    try {
      if (chemin === "/" && req.method === "GET") return rep(200, { boite: "happy-retours" });
      if (chemin === "/envoi" && req.method === "POST") {
        if (tropVite(req)) return rep(429, { ok: false });
        if (Number(req.headers.get("content-length") || 0) > MAX) return rep(413, { ok: false });
        const corps = await req.text();
        if (corps.length > MAX) return rep(413, { ok: false });
        if (corps.length < 80 || !/^[A-Za-z0-9+/]+={0,2}$/.test(corps)) return rep(400, { ok: false });
        await env.RETOURS.put(Date.now() + "-" + crypto.randomUUID(), corps, { expirationTtl: JOURS * 86400 });
        return rep(200, { ok: true });
      }
      if (chemin === "/retours") {
        if (!(await lecteur(req, env))) return rep(403, { ok: false });
        if (req.method === "GET") {
          const l = await env.RETOURS.list({ limit: 50 });
          const retours = await Promise.all(l.keys.map(async k => ({ id: k.name, corps: await env.RETOURS.get(k.name) })));
          return rep(200, { ok: true, retours: retours.filter(r => r.corps), reste: !l.list_complete });
        }
        if (req.method === "POST") {
          const { lus } = await req.json();
          await Promise.all((Array.isArray(lus) ? lus : []).slice(0, 50).map(id => env.RETOURS.delete(String(id))));
          return rep(200, { ok: true });
        }
      }
      return rep(404, { ok: false });
    } catch (e) { return rep(503, { ok: false }); }
  },
};
"""


# ---------------------------------------------------------------- fichiers
def _boite() -> tuple:
    """(adresse, clé publique). Pendant les tests, seulement la fausse boîte qu'ils donnent."""
    essai = os.environ.get("JARVIS_RETOURS_BOITE", "")
    if essai or os.environ.get("JARVIS_TEST"):
        adresse, _, cle = essai.partition("|")
        return adresse, cle
    return BOITE, CLE_BOITE


def _lire(nom: str, defaut: dict) -> dict:
    return {**defaut, **happy_disque.lire_json(os.path.join(_core.DOSSIER_DONNEES, nom), {}, dict)}


def _ecrire(nom: str, d: dict):
    happy_disque.ecrire_json(os.path.join(_core.DOSSIER_DONNEES, nom), d, indent=None)


def _mien() -> dict:
    if _memoire["etat"] is None:
        _memoire["etat"] = _lire(FICHIER, {"accord": None, "accord_t": 0, "texte": 0, "version": "", "maj_de": "", "erreurs": {},
                                           "envoyes": [], "dernier": 0, "demarrage_lu": 0})
    return _memoire["etat"]


def _sauver():
    _ecrire(FICHIER, _mien())


def _recus() -> dict:
    if _memoire["recus"] is None:
        _memoire["recus"] = _lire(FICHIER_RECUS, {"rapports": [], "corriges": {}, "vus": [], "lu": 0})
        limite = time.time() - GARDE_JOURS * 86400                 # promis aux utilisateurs, même si la boîte ne répond plus
        _memoire["recus"]["rapports"] = [r for r in _memoire["recus"]["rapports"] if r["t"] > limite]
    return _memoire["recus"]


# ---------------------------------------------------------------- une erreur, sans rien de personnel
_SURS = (AttributeError, TypeError, NameError, IndexError, ZeroDivisionError, RecursionError)   # leurs messages parlent du code


def _precision(e) -> str:
    """Ce qu'on peut dire de l'erreur sans citer une donnée : un code, un nom de module, ou un message qui ne parle que du code."""
    if isinstance(e, ImportError):
        return f"module {e.name}" if e.name else ""
    code = getattr(getattr(e, "response", None), "status_code", None)
    if isinstance(code, int):
        return f"HTTP {code}"
    if isinstance(e, OSError):
        if getattr(e, "winerror", None):
            return f"WinError {e.winerror}"
        return errno.errorcode.get(e.errno, "") if isinstance(e.errno, int) else ""
    if type(e) in _SURS:
        import happy_diagnostic
        return happy_diagnostic.nettoyer(str(e))[:160]
    return ""


def _cadres(cadres) -> list:
    """[(fichier, ligne, fonction)] -> les passages dans le code de HAPPY, puis la bibliothèque où l'erreur est sortie (son nom seul)."""
    sortie = []
    for fichier, ligne, fonction in cadres:
        nom = re.split(r"[\\/]", str(fichier))[-1]
        if re.fullmatch(r"happy\w*\.py", nom):
            sortie.append(f"{nom}:{int(ligne)} {re.sub(r'[^A-Za-z0-9_<>]', '', str(fonction))[:50]}")
    if cadres:
        m = re.search(r"site-packages[\\/]([A-Za-z0-9_]+)", str(cadres[-1][0]))
        if m:
            sortie.append(f"dans {m.group(1)}")
    return sortie[-6:]


def _signature(type_: str, ou: list, quoi: str) -> str:
    """La même erreur a la même signature d'une version à l'autre : le numéro de ligne n'y entre pas."""
    lieu = next((re.sub(r":\d+", "", c) for c in reversed(ou) if c.startswith("happy")), "")
    return hashlib.sha1(f"{type_}|{lieu}|{quoi}".encode()).hexdigest()[:10]


def _garder(type_: str, precision: str, ou: list, quoi: str):
    sig = _signature(type_, ou, quoi)
    with _verrou:
        e = _mien()["erreurs"]
        if sig in e and e[sig]["version"] == _core.VERSION_JARVIS:
            e[sig]["n"] = min(e[sig]["n"] + 1, 9999)
        else:
            e[sig] = {"type": type_[:60], "precision": precision, "ou": ou, "quoi": quoi, "n": 1, "version": _core.VERSION_JARVIS}
        e[sig]["t"] = round(time.time())
        if len(e) > 60:
            del e[min(e, key=lambda s: e[s]["t"])]
        if e[sig]["n"] < 10 or e[sig]["n"] % 50 == 0:              # une erreur en boucle n'use pas le disque
            _sauver()


def _panne_reseau(e) -> bool:
    """Internet coupé ou site trop lent : ce n'est pas une erreur de HAPPY. Un refus du site (HTTP 4xx, 5xx) en reste une."""
    if getattr(getattr(e, "response", None), "status_code", None):
        return False
    return isinstance(e, (ConnectionError, TimeoutError)) \
        or any(c.__module__.split(".")[0] in ("requests", "urllib3") and c.__name__ in ("ConnectionError", "Timeout", "HTTPError", "TimeoutError")
               for c in type(e).__mro__)


class _Ecoute(logging.Handler):
    """Branché sur le journal de HAPPY : chaque ERROR y passe."""

    def emit(self, r):
        try:
            # r.msg est la phrase fixe du code (« Lecture de %s impossible ») ; r.getMessage(), avec les valeurs, n'est jamais lu.
            quoi = r.msg[:140] if isinstance(r.msg, str) else ""
            e = r.exc_info[1] if r.exc_info else None
            if any(isinstance(x, BaseException) and _panne_reseau(x) for x in (e, *(r.args if isinstance(r.args, tuple) else ()))):
                return
            cadres = []
            tb = e.__traceback__ if e is not None else None
            while tb is not None:
                cadres.append((tb.tb_frame.f_code.co_filename, tb.tb_lineno, tb.tb_frame.f_code.co_name))
                tb = tb.tb_next
            _garder(type(e).__name__ if e is not None else "Erreur", _precision(e) if e is not None else "",
                    _cadres(cadres or [(r.pathname, r.lineno, r.funcName)]), quoi)
        except Exception:
            pass                                                   # un retour raté ne doit jamais gêner HAPPY


_RE_CADRE = re.compile(r'^\s+File "([^"]+)", line (\d+), in (\S+)', re.M)


def _lire_plantages():
    """HAPPY n'a pas pu s'ouvrir la fois d'avant : l'erreur est dans lancement_erreur.log. Seuls son type et ses lignes sont repris."""
    chemin, e = os.path.join(_core.DOSSIER_DONNEES, "lancement_erreur.log"), _mien()
    try:
        taille = os.path.getsize(chemin)
        if taille == e["demarrage_lu"]:
            return
        with open(chemin, "rb") as f:
            f.seek(max(e["demarrage_lu"] if taille > e["demarrage_lu"] else 0, taille - 200_000))
            texte = f.read().decode("utf-8", "replace")
    except OSError:
        return
    for bloc in texte.split("Traceback (most recent call last):")[1:][-5:]:
        cadres = _RE_CADRE.findall(bloc)
        fin = re.search(r"^([A-Za-z_][\w.]*)(?::|\s*$)", bloc[bloc.rfind('  File "'):].split("\n", 1)[-1], re.M)
        if cadres and fin:
            _garder(fin.group(1).split(".")[-1], "", _cadres(cadres), "Plantage pendant le lancement")
    e["demarrage_lu"] = taille
    _sauver()


def _erreur_page(v) -> dict:
    """Une erreur de l'interface (JavaScript) : fichier, ligne et type, jamais le message."""
    v = v if isinstance(v, dict) else {}
    fichier, type_ = str(v.get("fichier", "")), str(v.get("type", ""))
    if not re.fullmatch(r"[\w-]{1,40}\.(?:js|html)", fichier) or not re.fullmatch(r"[A-Za-z]{1,40}", type_):
        return {"ok": False}
    try:
        ligne = int(v.get("ligne") or 0)
    except (TypeError, ValueError):
        ligne = 0
    _garder(type_, "", [f"{fichier}:{ligne} page"], "Erreur dans l'interface")
    return {"ok": True}


# ---------------------------------------------------------------- le rapport
def _systeme() -> str:
    if sys.platform == "darwin":
        return "macOS " + platform.mac_ver()[0]
    if os.name == "nt":
        return f"Windows {platform.release()} ({platform.version()})"
    return "Linux"


def rapport(genre: str, texte: str = "", depuis: float = 0) -> dict:
    """Exactement ce qui part. `genre` : « erreurs », « maj » ou « message »."""
    e = _mien()
    with _verrou:
        choisies = [(s, x) for s, x in e["erreurs"].items() if x["t"] >= depuis
                    and (genre == "message" or f"{s}@{x['version']}" not in e["envoyes"])]
    choisies.sort(key=lambda c: -c[1]["t"])
    r = {"v": 1, "genre": genre, "jour": f"{datetime.date.today():%Y-%m-%d}", "version": _core.VERSION_JARVIS, "systeme": _systeme(),
         "python": platform.python_version(), "forme": "appli" if getattr(sys, "frozen", False) else "code",
         "erreurs": [{"sig": s, **{k: x[k] for k in ("type", "precision", "ou", "quoi", "n", "version")},
                         "deja": f"{s}@{x['version']}" in e["envoyes"]} for s, x in choisies[:MAX_ERREURS]]}
    if genre == "maj":
        r["maj_de"] = e["maj_de"]
    if genre == "message":
        import happy_diagnostic
        r["texte"] = happy_diagnostic.nettoyer(texte.strip()[:MAX_TEXTE])
    return r


def lisible(r: dict) -> str:
    """Le rapport en clair, montré avant l'envoi."""
    l = [f"HAPPY {r['version']} ({r['forme']}) · {r['systeme']} · Python {r['python']} · {r['jour']}"]
    if r.get("texte"):
        l += ["", r["texte"]]
    for e in r["erreurs"]:
        l += ["", f"{e['type']} × {e['n']}" + (f" ({e['precision']})" if e["precision"] else ""), "  " + e["quoi"], *("  " + o for o in e["ou"])]
    return "\n".join(l if r["erreurs"] else [*l, "", "Aucune erreur enregistrée."])


# ---------------------------------------------------------------- chiffrer, déposer
def _cle_commune(secret: bytes, ephemere: bytes, publique: bytes) -> bytes:
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.kdf.hkdf import HKDF
    return HKDF(hashes.SHA256(), 32, salt=None, info=_INFO + ephemere + publique).derive(secret)


def chiffrer(r: dict, publique_b64: str) -> str:
    from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PrivateKey, X25519PublicKey
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    publique, moi = base64.b64decode(publique_b64), X25519PrivateKey.generate()
    ephemere = moi.public_key().public_bytes_raw()
    cle = _cle_commune(moi.exchange(X25519PublicKey.from_public_bytes(publique)), ephemere, publique)
    # la clé ne sert qu'à ce message : un nonce fixe est sûr
    return base64.b64encode(ephemere + AESGCM(cle).encrypt(bytes(12), json.dumps(r, ensure_ascii=False).encode(), _INFO)).decode()


def dechiffrer(corps: str, privee_b64: str) -> dict:
    from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PrivateKey, X25519PublicKey
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    brut, moi = base64.b64decode(corps, validate=True), X25519PrivateKey.from_private_bytes(base64.b64decode(privee_b64))
    ephemere = brut[:32]
    cle = _cle_commune(moi.exchange(X25519PublicKey.from_public_bytes(ephemere)), ephemere, moi.public_key().public_bytes_raw())
    return json.loads(AESGCM(cle).decrypt(bytes(12), brut[32:], _INFO))


def _deposer(r: dict) -> str:
    """« » si c'est parti, sinon pourquoi."""
    import requests
    adresse, cle = _boite()
    if not adresse or not cle:
        return "La boîte aux retours n'est pas encore ouverte dans cette version."
    try:
        corps = chiffrer(r, cle)
        while len(corps) > MAX_ENVOI and r["erreurs"]:
            r["erreurs"].pop()
            corps = chiffrer(r, cle)
        code = requests.post(adresse + "/envoi", data=corps.encode(), timeout=15, allow_redirects=False,
                             headers={"Content-Type": "text/plain", "User-Agent": "HAPPY"}).status_code
    except ImportError:
        return "Il manque le module cryptography : rien n'est envoyé sans chiffrement."
    except (requests.RequestException, ValueError):
        return "Pas de connexion à la boîte aux retours. Réessaie plus tard."
    return "" if code == 200 else "Trop d'envois en peu de temps. Réessaie plus tard." if code == 429 \
        else f"La boîte aux retours a refusé l'envoi (code {code})."


def _noter_envoyes(r: dict):
    with _verrou:
        e = _mien()
        e["envoyes"] = (e["envoyes"] + [f"{x['sig']}@{x['version']}" for x in r["erreurs"]])[-300:]
        e["dernier"] = round(time.time())
        _sauver()


def accepte() -> bool:
    e = _mien()
    return e["accord"] is True and e["texte"] == TEXTE_VERSION


def envoyer_auto() -> str:
    """Les erreurs nouvelles, et un compte rendu après une mise à jour. Seulement avec l'accord. Renvoie ce qui est parti."""
    with _envoi:
        if not accepte() or est_createur():
            return ""
        e = _mien()
        genre = "maj" if e["maj_de"] else "erreurs"
        r = rapport(genre, depuis=e["accord_t"])                   # rien de ce qui s'est passé avant l'accord
        if (genre == "erreurs" and not r["erreurs"]) or _deposer(r):
            return ""
        e["maj_de"] = ""
        _noter_envoyes(r)
        return genre


def envoyer_message(texte: str) -> dict:
    texte = str(texte or "").strip()
    if not texte:
        return {"ok": False, "message": "Écris d'abord ce qui ne va pas."}
    with _envoi:
        r = rapport("message", texte)
        souci = _deposer(r)
        if souci:
            return {"ok": False, "message": souci}
        _noter_envoyes(r)
    return {"ok": True, "message": "C'est envoyé. Merci !"}


# ---------------------------------------------------------------- chez le créateur : relever et trier
def est_createur() -> bool:
    import happy_createur
    return bool(happy_createur.lire(_core.DOSSIER_DONNEES)[0])


def accredite() -> bool:
    """Le créateur est devant le PC : clé créateur, visage et Windows Hello, pour cette session (la même que l'analyse du réseau)."""
    r = getattr(_core, "_reseau", None)
    return bool(r) and est_createur() and r.accredite()


def _verifier(r) -> dict:
    """Un rapport peut venir de n'importe qui : chaque champ est revérifié, le reste est jeté. Lève ValueError."""
    def champ(d, cle, motif, defaut=None):
        v = d.get(cle, "")
        if isinstance(v, str) and re.fullmatch(motif, v):
            return v
        if defaut is None:
            raise ValueError(cle)
        return defaut
    if not isinstance(r, dict) or r.get("v") != 1:
        raise ValueError("format")
    propre = {"genre": champ(r, "genre", r"erreurs|maj|message"), "version": champ(r, "version", r"\d{1,3}(?:\.\d{1,3}){1,3}"),
              "jour": champ(r, "jour", r"\d{4}-\d\d-\d\d"), "systeme": champ(r, "systeme", r"[A-Za-z0-9 .()]{1,60}", "?"),
              "python": champ(r, "python", r"[0-9.]{1,12}", "?"), "forme": champ(r, "forme", r"appli|code", "?"),
              "maj_de": champ(r, "maj_de", r"[0-9.]{0,15}", ""), "texte": "", "erreurs": []}
    if propre["genre"] == "message":
        propre["texte"] = "".join(c for c in str(r.get("texte", ""))[:MAX_TEXTE + 200] if c == "\n" or c.isprintable())
    liste = r.get("erreurs")
    for e in (liste if isinstance(liste, list) else [])[:MAX_ERREURS]:
        if not isinstance(e, dict):
            continue
        type_ = champ(e, "type", r"[A-Za-z_]\w{0,59}", "")
        ou = [o for o in (e.get("ou") if isinstance(e.get("ou"), list) else [])[:6]
              if isinstance(o, str) and re.fullmatch(r"[\w-]{1,40}\.(?:py|js|html):\d{1,6} [\w<>]{0,50}|dans \w{1,40}", o)]
        if not type_ or not ou:
            continue
        quoi, precision = (" ".join("".join(c for c in str(e.get(k, "")) if c.isprintable()).split())[:160] for k in ("quoi", "precision"))
        n = e.get("n")
        propre["erreurs"].append({"sig": _signature(type_, ou, quoi), "type": type_, "ou": ou, "quoi": quoi, "precision": precision,
                                  "n": min(max(n, 1), 9999) if isinstance(n, int) else 1,
                                  "version": champ(e, "version", r"\d{1,3}(?:\.\d{1,3}){1,3}", propre["version"]), "deja": e.get("deja") is True})
    return propre


def _num(v: str) -> tuple:
    return tuple(int(x) for x in v.split(".") if x.isdigit())


def relever(discret: bool = False) -> dict:
    """Vide la boîte : lire, vérifier, ranger ici, et seulement ensuite effacer là-bas. `discret` : l'accueil annonce lui-même."""
    import happy_coffre
    import requests
    adresse, privee, jeton = _boite()[0], happy_coffre.lire(SECRET_PRIVE), happy_coffre.lire(SECRET_LECTURE)
    if not est_createur() or not adresse or not privee or not jeton:
        return {"ok": False, "message": "La boîte aux retours n'est pas ouverte sur ce PC."}
    tetes, nouveaux, messages = {"Authorization": "Bearer " + jeton, "User-Agent": "HAPPY"}, 0, 0
    connues = {g["sig"] for g in groupes()}
    try:
        for _ in range(20):
            rep = requests.get(adresse + "/retours", headers=tetes, timeout=20, allow_redirects=False)
            if rep.status_code != 200:
                raise ValueError(f"code {rep.status_code}")
            lot = [x for x in rep.json().get("retours", []) if isinstance(x, dict) and isinstance(x.get("id"), str)]
            with _verrou:
                d = _recus()
                for x in lot:
                    if x["id"] in d["vus"]:
                        continue
                    d["vus"].append(x["id"])
                    try:
                        d["rapports"].append({"t": round(time.time()), **_verifier(dechiffrer(str(x.get("corps", "")), privee))})
                        nouveaux += 1
                        messages += bool(d["rapports"][-1]["texte"])
                    except Exception:                              # illisible ou mal formé : jeté, sans arrêter le reste
                        continue
                limite = time.time() - GARDE_JOURS * 86400
                d["rapports"] = [r for r in d["rapports"] if r["t"] > limite][-MAX_RECUS:]
                d["vus"] = d["vus"][-2000:]
                _ecrire(FICHIER_RECUS, d)
            if lot:
                requests.post(adresse + "/retours", headers=tetes, json={"lus": [x["id"] for x in lot]}, timeout=20)
            if not lot or not rep.json().get("reste"):
                break
        _memoire.update(erreur_releve="", releve=time.time())
    except (requests.RequestException, ValueError) as ex:
        _memoire["erreur_releve"] = "La boîte aux retours ne répond pas." if isinstance(ex, requests.RequestException) else f"La boîte aux retours a répondu : {ex}."
        return {"ok": False, "message": _memoire["erreur_releve"]}
    inedites = sum(1 for g in groupes() if g["sig"] not in connues)
    if nouveaux and not discret:
        _core.evenement_interface("retours", recus=nouveaux, inedites=inedites, messages=messages)
    if (messages or inedites) and not discret:                                       # sur le téléphone aussi : des nombres, jamais le contenu
        _core.pousser_alerte(f"Retours de tes utilisateurs. Messages : {messages}. Nouvelles erreurs : {inedites}.")
    return {"ok": True, "nouveaux": nouveaux, "message": f"Nouveaux retours : {nouveaux}." if nouveaux else "Rien de nouveau dans la boîte."}


def nouveautes() -> dict:
    """Ce qui est arrivé depuis la dernière fois que le créateur a regardé ses signalements."""
    with _verrou:
        d = _recus()
        lu, jusqu = d["lu"], max((r["t"] for r in d["rapports"]), default=0)
        messages = [r["texte"] for r in reversed(d["rapports"]) if r["texte"] and r["t"] > lu]
    erreurs = [g for g in groupes() if g["t"] > lu and g["etat"] != "corrigee"]
    return {"messages": messages[:3], "n_messages": len(messages), "erreurs": [{"type": g["type"], "ou": _endroit(g), "rapports": g["rapports"]} for g in erreurs[:3]],
            "n_erreurs": len(erreurs), "jusqu": jusqu}


def _endroit(g: dict) -> str:
    return ([o for o in g["ou"] if not o.startswith("dans ")] or g["ou"] or [""])[-1]


def accueillir():
    """Le visage du créateur vient d'être reconnu : HAPPY relève la boîte et annonce ce qui est arrivé. La voix ne dit que
    des nombres ; les textes, écrits par des inconnus, restent à l'écran."""
    def travail():
        try:
            relever(discret=True)
            n = nouveautes()
            if not (n["n_messages"] or n["n_erreurs"]):
                return
            _core.attendre_fin_parole()                            # le briefing du matin d'abord
            if not accredite():
                return
            _core.evenement_interface("retours", accueil=True)
            _core.parler(f"Tu as du nouveau dans tes signalements. Messages : {n['n_messages']}. Erreurs : {n['n_erreurs']}. Je te les affiche.")
        except Exception:
            _core.logger.warning("Annonce des signalements impossible.", exc_info=True)
    threading.Thread(target=travail, daemon=True, name="happy-retours-accueil").start()


def groupes() -> list:
    """Les erreurs identiques réunies, de la plus répandue à la moins répandue. Une erreur part une fois par PC et par version :
    le nombre de rapports dit donc à peu près combien de PC la rencontrent."""
    par = {}
    with _verrou:
        d = _recus()
        for r in d["rapports"]:
            for e in r["erreurs"]:
                g = par.setdefault(e["sig"], {**e, "n": 0, "rapports": 0, "versions": set(), "systemes": set(), "t": 0})
                if not e["deja"]:                                  # rejointe à un message, mais déjà comptée pour ce PC
                    g["n"] += e["n"]; g["rapports"] += 1
                g["versions"].add(e["version"]); g["systemes"].add(re.sub(r" \(.*", "", r["systeme"]))
                if r["t"] >= g["t"]:
                    g.update(t=r["t"], ou=e["ou"], precision=e["precision"])
        corriges = dict(d["corriges"])
    for g in par.values():
        g["versions"], g["systemes"] = sorted(g["versions"], key=_num), sorted(g["systemes"])
        corrige = corriges.get(g["sig"], "")
        g["etat"] = "" if not corrige else "revenue" if _num(g["versions"][-1]) > _num(corrige) else "corrigee"
    return sorted(par.values(), key=lambda g: (g["etat"] == "corrigee", -g["rapports"], -g["t"]))


_RE_PRECISION = re.compile(r"module [\w.]{1,60}|HTTP \d{3}|WinError \d{1,6}|E[A-Z0-9]{2,15}|'\w{1,40}' object (?:has no attribute '\w{1,60}'|is not \w{1,20})"
                           r"|name '\w{1,60}' is not defined|list index out of range|division by zero")


def _phrase_du_code(quoi: str) -> bool:
    """Cette phrase du journal est-elle vraiment écrite dans le code de HAPPY ? Un faux rapport peut contenir n'importe quoi."""
    if not quoi or not _dossier_code():
        return False
    for nom in os.listdir(_dossier_code()):
        if re.fullmatch(r"happy\w*\.py", nom):
            with open(os.path.join(_dossier_code(), nom), encoding="utf-8", errors="replace") as f:
                if quoi in f.read():
                    return True
    return False


def texte_a_corriger(sig: str) -> str:
    """À coller dans un assistant de code. Un rapport pourrait essayer de lui donner des ordres : seuls entrent ici des noms de
    fichiers et de fonctions, des messages de forme connue et des phrases qui sont vraiment dans le code. Jamais un message libre."""
    g = next((g for g in groupes() if g["sig"] == sig), None)
    if g is None:
        return ""
    return "\n".join([f"Erreur rencontrée par des utilisateurs de HAPPY ({g['rapports']} rapports, versions {', '.join(g['versions'])}, "
                      f"{', '.join(g['systemes'])}) :", f"Type : {g['type']}" + (f" ({g['precision']})" if _RE_PRECISION.fullmatch(g["precision"]) else ""),
                      *([f"Journal : {g['quoi']}"] if _phrase_du_code(g["quoi"]) else []), "Passage dans le code :", *("  " + o for o in g["ou"]),
                      "", "Trouve la cause, corrige-la et ajoute un test."])


# ---------------------------------------------------------------- chez le créateur : ouvrir la boîte (une seule fois)
def _dossier_code() -> str:
    return "" if getattr(sys, "frozen", False) else os.path.dirname(os.path.abspath(__file__))


def _integrer(adresse: str, publique: str):
    """Écrit l'adresse et la clé publique dans ce fichier : la prochaine version publiée saura où envoyer."""
    global BOITE, CLE_BOITE
    chemin = os.path.join(_dossier_code(), "happy_retours.py")
    with open(chemin, encoding="utf-8", newline="") as f:
        texte = f.read()
    for nom, valeur in (("BOITE", adresse), ("CLE_BOITE", publique)):
        texte = re.sub(rf'^{nom} = "[^"\r\n]*"', f'{nom} = "{valeur}"', texte, count=1, flags=re.M)
    with open(chemin + ".tmp", "w", encoding="utf-8", newline="") as f:
        f.write(texte)
    os.replace(chemin + ".tmp", chemin)
    BOITE, CLE_BOITE = adresse, publique


def remettre_boite():
    """Un nouveau zip de HAPPY remplace ce fichier et efface l'adresse : sur le PC du créateur, elle est réécrite au lancement."""
    boite = _recus().get("boite")
    if boite and not BOITE and _dossier_code() and est_createur():
        _integrer(*boite)


def _cf(methode: str, chemin: str, jeton: str, **k):
    import requests
    rep = requests.request(methode, API_CF + chemin, headers={"Authorization": "Bearer " + jeton}, timeout=30, **k)
    try:
        d = rep.json()
    except ValueError:
        d = {}
    if not d.get("success"):
        erreurs = d.get("errors") or [{}]
        raise ValueError(f"Cloudflare a refusé ({rep.status_code}) : {str(erreurs[0].get('message') or 'réponse vide')[:160]}")
    return d.get("result")


def creer_boite(jeton: str) -> dict:
    """Crée la boîte sur le compte Cloudflare du créateur. Le jeton sert ici une fois et n'est écrit nulle part."""
    import happy_coffre
    import requests
    if not est_createur():
        return {"ok": False, "message": "Seul le créateur de HAPPY peut ouvrir la boîte."}
    if not _dossier_code():
        return {"ok": False, "message": "Je tourne depuis l'appli installée, sans mon code. Ferme-moi, ouvre Lancer_HAPPY_Web.pyw dans mon dossier, puis recommence."}
    jeton = str(jeton or "").strip()
    if not re.fullmatch(r"[\w-]{30,200}", jeton):
        return {"ok": False, "message": "Ce n'est pas un jeton Cloudflare : copie-le en entier."}
    try:
        from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PrivateKey
        privee = happy_coffre.lire(SECRET_PRIVE) or base64.b64encode(X25519PrivateKey.generate().private_bytes_raw()).decode()
        publique = base64.b64encode(X25519PrivateKey.from_private_bytes(base64.b64decode(privee)).public_key().public_bytes_raw()).decode()
        lecture = happy_coffre.lire(SECRET_LECTURE) or secrets.token_urlsafe(32)
        comptes = _cf("GET", "/accounts", jeton)
        if len(comptes or []) != 1:
            return {"ok": False, "message": "Ce jeton doit ouvrir un seul compte Cloudflare. Recrée-le en choisissant ton compte."}
        base = f"/accounts/{comptes[0]['id']}"
        espaces = _cf("GET", base + "/storage/kv/namespaces", jeton, params={"per_page": 100}) or []
        espace = next((x["id"] for x in espaces if x.get("title") == NOM_WORKER), None) \
            or _cf("POST", base + "/storage/kv/namespaces", jeton, json={"title": NOM_WORKER})["id"]
        meta = {"main_module": "boite.js", "compatibility_date": "2026-01-01", "bindings": [
            {"type": "kv_namespace", "name": "RETOURS", "namespace_id": espace},
            {"type": "plain_text", "name": "LECTURE", "text": hashlib.sha256(lecture.encode()).hexdigest()}]}
        _cf("PUT", f"{base}/workers/scripts/{NOM_WORKER}", jeton, files={
            "metadata": (None, json.dumps(meta), "application/json"),
            "boite.js": ("boite.js", BOITE_JS.encode(), "application/javascript+module")})
        try:
            domaine = (_cf("GET", base + "/workers/subdomain", jeton) or {}).get("subdomain")
        except ValueError:                                         # compte neuf : pas encore d'adresse
            domaine = None
        domaine = domaine or _cf("PUT", base + "/workers/subdomain", jeton, json={"subdomain": "happy-" + secrets.token_hex(4)})["subdomain"]
        _cf("POST", f"{base}/workers/scripts/{NOM_WORKER}/subdomain", jeton, json={"enabled": True, "previews_enabled": False})
        if not re.fullmatch(r"[a-z0-9-]{1,63}", str(domaine)):
            raise ValueError("Adresse Cloudflare inattendue.")
        happy_coffre.ecrire_plusieurs({SECRET_PRIVE: privee, SECRET_LECTURE: lecture})
        with _verrou:                                              # gardée à part : voir remettre_boite()
            _recus()["boite"] = [f"https://{NOM_WORKER}.{domaine}.workers.dev", publique]
            _ecrire(FICHIER_RECUS, _recus())
        _integrer(*_recus()["boite"])
    except ImportError:
        return {"ok": False, "message": "Il manque le module cryptography : python -m pip install cryptography"}
    except requests.RequestException:
        return {"ok": False, "message": "Cloudflare ne répond pas. Vérifie ta connexion et recommence."}
    except (ValueError, KeyError, TypeError, OSError) as ex:
        return {"ok": False, "message": str(ex)[:220] or "La boîte n'a pas pu être créée."}
    return {"ok": True, "message": "Ta boîte est ouverte. Publie une nouvelle version de HAPPY : c'est elle qui enverra les retours."}


# ---------------------------------------------------------------- page et voix
def etat() -> dict:
    e, createur, ouverte = _mien(), est_createur(), bool(_boite()[0] and _boite()[1])
    r = {"ouverte": ouverte, "createur": createur, "accord": accepte(), "dernier": e["dernier"],
         "demander": ouverte and not createur and (e["accord"] is None or (e["accord"] is True and e["texte"] != TEXTE_VERSION))}
    if createur:
        r["accredite"] = accredite()
    if r.get("accredite"):                                         # sans accréditation, pas même un nombre
        import happy_coffre
        with _verrou:
            messages = [{k: x[k] for k in ("t", "version", "systeme", "texte")} | {"traite": x.get("traite") is True} for x in reversed(_recus()["rapports"]) if x["texte"]][:50]
            total, majs = len(_recus()["rapports"]), sum(1 for x in _recus()["rapports"] if x["genre"] == "maj")
        r.update(lisible=bool(happy_coffre.lire(SECRET_PRIVE)), erreurs=groupes()[:100], messages=messages, total=total, majs=majs,
                 nouveautes=nouveautes(), lu=_recus()["lu"], dev=_dev_pret(), releve=_memoire["releve"], souci=_memoire["erreur_releve"])
    return r


def _dev_pret() -> bool:
    d = getattr(_core, "_dev", None)
    return bool(d) and bool(_core.CONFIG.get("dev_actif", True)) and bool(d.racine_happy())


def _confier(sig: str) -> dict:
    """« Corriger avec HAPPY-DEV » : un chantier neuf, avec le seul texte sûr de texte_a_corriger(), jamais le message d'un inconnu."""
    texte = texte_a_corriger(sig)
    if not texte or not _dev_pret():
        return {"ok": False, "message": "HAPPY-DEV n'est pas disponible sur ce PC." if texte else "Erreur introuvable."}
    r = _core._dev.regler("nouveau", {"projet": "happy"})
    if r["ok"]:
        r = _core._dev.regler("envoyer", {"id": r["chantier"]["id"], "texte": texte})
    return {"ok": True, "message": "HAPPY-DEV s'en occupe. Il te demandera avant de changer ton code."} if r["ok"] else {"ok": False, "message": r["message"]}


def _essayer() -> dict:
    """Un vrai message, par le même chemin que ceux des utilisateurs : chiffré ici, déposé chez Cloudflare, relevé et déchiffré."""
    texte = f"Essai de ta boîte, envoyé à {datetime.datetime.now():%H:%M:%S}."
    souci = _deposer({**rapport("message", texte), "erreurs": []})
    if souci:
        return {"ok": False, "message": souci}
    for attente in ESSAI_S:                                        # Cloudflare met parfois jusqu'à une minute à montrer un dépôt
        time.sleep(attente)
        r = relever(discret=True)
        if not r["ok"]:
            return r
        if any(x["texte"] == texte for x in _recus()["rapports"]):
            return {"ok": True, "arrive": True, "message": "L'essai est arrivé : ta boîte marche."}
    return {"ok": True, "arrive": False, "message": "L'essai est parti. Il peut mettre une minute à arriver : je relève la boîte tout seul."}


def regler(cle: str, valeur=None) -> dict:
    if cle == "accord":
        with _verrou:
            _mien().update(accord=valeur is True, accord_t=round(time.time()), texte=TEXTE_VERSION, maj_de="")
            _sauver()
        return {"ok": True, "message": "Merci ! Les prochaines erreurs partiront toutes seules." if valeur is True
                else "D'accord, rien ne partira tout seul."}
    if cle == "apercu":
        return {"ok": True, "texte": lisible(rapport("message", str(valeur or "")))}
    if cle == "message":
        return envoyer_message(valeur)
    if cle == "erreur_page":
        return _erreur_page(valeur)
    if not est_createur():
        return {"ok": False, "message": "Réservé au créateur de HAPPY."}
    if cle == "deverrouiller":                                     # « Me reconnaître » : rien du réseau ne ressort ici
        r = _core._reseau.deverrouiller() if getattr(_core, "_reseau", None) else {}
        ouvert = accredite()
        return {"ok": ouvert, "message": "Tes signalements sont ouverts." if ouvert else r.get("message") or "Visage non reconnu."}
    if not accredite():
        return {"ok": False, "message": VERROU}
    if cle == "verrouiller":
        _core._reseau.verrouiller()
        return {"ok": True, "message": "Tes signalements sont verrouillés."}
    if cle == "lu":                                                # vu à l'écran : ne sera plus annoncé
        with _verrou:
            d = _recus()
            d["lu"] = max(d["lu"], valeur if isinstance(valeur, int) else 0)
            _ecrire(FICHIER_RECUS, d)
        return {"ok": True}
    if cle == "traite":                                            # message lu et réglé : rangé, ou ressorti
        v, trouve = valeur if isinstance(valeur, dict) else {}, False
        with _verrou:
            for r in _recus()["rapports"]:
                if r["texte"] and r["t"] == v.get("t") and r["texte"] == v.get("texte"):
                    r["traite"], trouve = not r.get("traite"), True
            _ecrire(FICHIER_RECUS, _recus())
        return {"ok": trouve} if trouve else {"ok": False, "message": "Message introuvable."}
    if cle == "essai":
        return _essayer()
    if cle == "dev":
        return _confier(str(valeur))
    if cle == "supprimer":                                         # quelqu'un demande l'effacement de son message
        v = valeur if isinstance(valeur, dict) else {}
        with _verrou:
            d = _recus()
            reste = [r for r in d["rapports"] if not (r["texte"] and r["t"] == v.get("t") and r["texte"] == v.get("texte"))]
            trouve, d["rapports"] = len(reste) < len(d["rapports"]), reste
            _ecrire(FICHIER_RECUS, d)
        return {"ok": trouve, "message": "Message supprimé." if trouve else "Message introuvable."}
    if cle == "boite":
        return creer_boite(valeur)
    if cle == "relever":
        return relever()
    if cle == "corrigee":
        g = next((g for g in groupes() if g["sig"] == valeur), None)
        if g is None:
            return {"ok": False, "message": "Erreur introuvable."}
        with _verrou:
            d = _recus()
            if g["etat"] == "corrigee":
                d["corriges"].pop(g["sig"], None)
            else:
                d["corriges"][g["sig"]] = max(g["versions"][-1], _core.VERSION_JARVIS, key=_num)
            _ecrire(FICHIER_RECUS, d)
        return {"ok": True}
    if cle == "texte":
        return {"ok": True, "texte": texte_a_corriger(str(valeur))}
    return {"ok": False, "message": "Réglage inconnu."}


_RE_SIGNALER = re.compile(r"\b(?:signaler?|remonter?)\b.{0,12}\b(?:probl[èe]me|bug|bogue|erreur)s?\b.{0,25}$", re.I)
_RE_RETOURS = re.compile(r"\b(?:retours?|bugs?|erreurs?|probl[èe]mes?)\b.{0,25}\b(?:utilisateurs?|testeurs?|gens)\b", re.I)


def traiter_reflexe(t: str, original: str = ""):
    if _RE_RETOURS.search(t) and est_createur():
        if not accredite():
            return VERROU
        # Compté par le code, sans IA : la phrase ne reprend que des noms de fichiers vérifiés.
        ouvertes = [g for g in groupes() if g["etat"] != "corrigee"]
        _core.evenement_interface("retours", ouvrir="liste")
        if not ouvertes:
            return "Aucune erreur à corriger dans les retours de tes utilisateurs."
        g = ouvertes[0]
        return (f"Erreurs à corriger chez tes utilisateurs : {len(ouvertes)}. La plus répandue est dans {g['ou'][-1 if g['ou'][-1].startswith('happy') else 0].split(':')[0]}, "
                f"nombre de rapports : {g['rapports']}. La liste est à l'écran.")
    if _RE_SIGNALER.search(t):
        _core.evenement_interface("retours", ouvrir="message")
        return "Écris ce qui ne va pas dans la fenêtre qui s'ouvre. Tu verras tout ce qui part avant d'envoyer."
    return None


def _boucle():
    if _arret.wait(90):
        return
    while not _arret.is_set():
        try:
            if est_createur():
                relever()
            else:
                envoyer_auto()
        except Exception:
            _core.logger.warning("Retours indisponibles.", exc_info=True)
        _arret.wait(RELEVE_MIN * 60 if est_createur() else ENVOI_H * 3600)


def enregistrer(core):
    global _core
    _core = core
    _memoire.update(etat=None, recus=None, erreur_releve="", releve=0.0)
    e = _mien()
    if e["version"] != core.VERSION_JARVIS:                        # mise à jour : un compte rendu partira, si c'est accepté
        e["maj_de"], e["version"] = e["version"], core.VERSION_JARVIS
        e["erreurs"] = {s: x for s, x in e["erreurs"].items() if f"{s}@{x['version']}" not in e["envoyes"]}   # déjà parties : oubliées
        _sauver()
    _lire_plantages()
    for h in [h for h in core.logger.handlers if isinstance(h, _Ecoute)]:
        core.logger.removeHandler(h)
    core.logger.addHandler(_Ecoute(level=logging.ERROR))
    core.MODULES.append(sys.modules[__name__])
    try:
        remettre_boite()
    except (OSError, TypeError, ValueError):
        core.logger.warning("Adresse de la boîte aux retours non réécrite.", exc_info=True)
    if not os.environ.get("JARVIS_TEST"):
        threading.Thread(target=_boucle, daemon=True, name="happy-retours").start()
