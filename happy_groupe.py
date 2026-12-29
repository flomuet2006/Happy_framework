r"""
GROUPE DE PC : le téléphone joint HAPPY sur n'importe lequel de tes PC allumés
================================================================================
Deux PC (ou plus) reliés par Tailscale forment un « groupe ». Une fois reliés
(une seule fois, avec une clé de liaison à usage unique), ils partagent :

    * les téléphones appairés : un téléphone connecté à un PC est reconnu par
      tous les autres, sans nouveau code ;
    * la clé des notifications (VAPID) et les abonnements : n'importe quel PC
      allumé peut envoyer une notification au téléphone ;
    * les discussions du téléphone : on reprend la conversation sur l'autre PC.

Souvenirs, profils, tâches, agenda, notes et courses suivent aussi (happy_partage,
par le point d'extension PARTAGES_GROUPE). Réglages, clés et visages restent propres à chaque PC.

Relais OneDrive (quand les PC ne sont pas allumés en même temps) : chaque PC dépose aussi
son état, CHIFFRÉ (AES-256-GCM, clé tirée du secret du groupe), dans OneDrive\HAPPY\liaison\<id>.happy ;
l'autre le récupère au rallumage, même si le premier est éteint depuis. Microsoft ne voit qu'un fichier
illisible. Dossier réglable ("groupe_relais" : chemin, ou "non" pour couper le relais).

Le téléphone garde la liste des PC du groupe : si celui qu'il utilise ne répond
pas, il bascule tout seul sur un autre (voir web/m/m.js).

Sécurité :
    * les PC se parlent uniquement par leur adresse Tailscale en HTTPS (*.ts.net),
      via le serveur « téléphone » déjà publié par `tailscale serve` ;
    * chaque échange est signé (HMAC-SHA256) avec un secret partagé du groupe,
      horodaté (5 minutes de validité) : un appareil du réseau Tailscale qui
      n'a pas le secret ne peut ni lire ni modifier quoi que ce soit ;
    * la clé de liaison vaut 10 minutes, une seule fois, 5 essais au plus ;
    * le secret du groupe est au coffre de chaque PC (happy_coffre), chiffré par ton compte Windows.
"""
import base64
import hashlib
import hmac
import json
import os
import secrets
import socket
import sys
import threading
import time
from urllib.parse import urlparse

import requests

import happy as core
import happy_coffre
import happy_disque
import happy_pannes

CHEMIN = os.path.join(core.DOSSIER_DONNEES, "groupe.json")
DUREE_CLE_S = 600                 # une clé de liaison vaut 10 minutes
ESSAIS_CLE_MAX = 5
FENETRE_SIGNATURE_S = 300         # tolérance d'horloge entre les PC
INTERVALLE_SYNC_S = 60            # échange périodique (rattrape un PC qui vient de s'allumer)
DELAI_REGROUPEMENT_S = 2.0        # plusieurs changements rapprochés -> un seul envoi
MARGE_HORLOGE_S = 600             # les discussions modifiées depuis (dernier échange - marge) sont envoyées
DUREE_SUPPRESSIONS_S = 180 * 86400
TAILLE_MAX = 25_000_000           # octets acceptés pour un échange
DELAI_RESEAU = 12
PREFIXE_CLE = "HAPPY-LIEN-"
ENTETE_RELAIS = b"HAPPY-RELAIS-1\n"
MEMBRES_MAX = 8


def _b64(octets: bytes) -> str:
    return base64.urlsafe_b64encode(octets).rstrip(b"=").decode()


def _deb64(texte: str) -> bytes:
    return base64.urlsafe_b64decode(texte + "=" * (-len(texte) % 4))


def url_valide(url: str) -> bool:
    """Seules les adresses https://<machine>.<tailnet>.ts.net/ sont acceptées pour un PC du groupe."""
    try:
        u = urlparse(url)
    except Exception:
        return False
    return u.scheme == "https" and bool(u.hostname) and u.hostname.endswith(".ts.net") \
        and not u.username and not u.password and u.path in ("", "/")


def _normaliser_url(url: str) -> str:
    u = urlparse(str(url or "").strip())
    return f"https://{(u.hostname or '').lower()}/"


def dossier_onedrive() -> str:
    """Dossier OneDrive de ce compte Windows (personnel ou école/travail), ou ""."""
    for var in ("OneDrive", "OneDriveConsumer", "OneDriveCommercial"):
        d = os.environ.get(var, "")
        if d and os.path.isdir(d):
            return d
    return ""


def _cle_relais(secret: str) -> bytes:
    """Clé AES-256 propre au relais, dérivée du secret du groupe (jamais le secret lui-même)."""
    return hmac.new(_deb64(secret), b"happy-relais-onedrive-v1", hashlib.sha256).digest()


def chiffrer_relais(secret: str, ident: str, donnees: dict) -> bytes:
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    nonce = secrets.token_bytes(12)
    clair = json.dumps(donnees, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return ENTETE_RELAIS + nonce + AESGCM(_cle_relais(secret)).encrypt(nonce, clair, ident.encode())


def dechiffrer_relais(secret: str, ident: str, octets: bytes) -> dict:
    """Lève une exception si le fichier n'est pas de ce groupe, de ce PC, ou a été modifié."""
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    if not octets.startswith(ENTETE_RELAIS) or len(octets) > TAILLE_MAX:
        raise ValueError("fichier de relais invalide")
    n = len(ENTETE_RELAIS)
    d = json.loads(AESGCM(_cle_relais(secret)).decrypt(octets[n:n + 12], octets[n + 12:], ident.encode()))
    if not isinstance(d, dict):
        raise ValueError("fichier de relais invalide")
    return d


def _fusionner_suppressions(a: dict, b: dict) -> dict:
    out = dict(a or {})
    for k, t in (b or {}).items():
        try:
            t = float(t)
        except (TypeError, ValueError):
            continue
        if t > out.get(k, 0):
            out[k] = t
    limite = time.time() - DUREE_SUPPRESSIONS_S
    return {k: t for k, t in out.items() if t >= limite}


class Groupe:
    def __init__(self, telephone):
        self.tel = telephone
        self._verrou = threading.RLock()
        self._d = self._charger()
        self._cle = None                       # {"code", "expire", "essais"}
        self._echecs = {}                      # ip -> [instants]
        self._minuteur = None
        self._arret = threading.Event()
        self._fil = None
        self._en_ligne = {}                    # id membre -> (en_ligne, instant, message)
        self._relais = {"depose": "", "lus": {}, "message": "", "t": 0}   # empreinte déposée, mtime lus

    # ------------------------------------------------------------------ stockage
    def _charger(self) -> dict:
        d = happy_disque.lire_json(CHEMIN, {}, dict, en_memoire=True)
        self._secret_range = happy_coffre.lire("groupe.secret")       # le secret du groupe est au coffre, pas dans le fichier
        en_clair = bool(d.get("secret"))                             # version d'avant : rangé plus bas
        d["secret"] = str(d.get("secret") or self._secret_range)
        moi = d.get("moi") if isinstance(d.get("moi"), dict) else {}
        moi.setdefault("id", secrets.token_hex(6))
        moi.setdefault("nom", (socket.gethostname() or "PC")[:40])
        moi.setdefault("url", "")
        d["moi"] = moi
        d["membres"] = [m for m in d.get("membres", []) if isinstance(m, dict) and m.get("id") and url_valide(m.get("url", ""))]
        d["suppr"] = d.get("suppr") if isinstance(d.get("suppr"), dict) else {}
        for genre in ("appareils", "chats", "push"):
            d["suppr"].setdefault(genre, {})
        d["echanges"] = d.get("echanges") if isinstance(d.get("echanges"), dict) else {}
        if en_clair:
            self._d = d
            self._sauver()
        return d

    def _sans_secret(self) -> dict:
        """Ce qui s'écrit dans groupe.json : le secret part au coffre (il reste dans le fichier si le coffre refuse)."""
        secret = self._d["secret"]
        if secret != self._secret_range:
            if happy_coffre.ranger({"groupe.secret": secret}):
                return self._d
            self._secret_range = secret
        return {**self._d, "secret": ""}

    def _sauver(self):
        if happy_disque.a_relire(CHEMIN):              # illisible au démarrage : le vrai groupe l'emporte sur l'identité provisoire
            lu = self._charger()
            if not happy_disque.a_relire(CHEMIN):
                self._d = lu
        try:
            core._ecrire_json_atomique(CHEMIN, self._sans_secret())
            try:
                os.chmod(CHEMIN, 0o600)
            except OSError:
                pass
        except Exception:
            core.logger.exception("Groupe : impossible d'enregistrer groupe.json.")

    # ------------------------------------------------------------------ état
    def actif(self) -> bool:
        with self._verrou:
            return bool(self._d["secret"] and self._d["membres"])

    def moi(self) -> dict:
        with self._verrou:
            return dict(self._d["moi"])

    def pcs(self) -> list:
        """Tous les PC du groupe (celui-ci compris) : la liste donnée au téléphone."""
        with self._verrou:
            liste = [self._d["moi"], *self._d["membres"]] if self._d["secret"] else [self._d["moi"]]
            return [{"id": m["id"], "nom": m.get("nom", "PC"), "url": m["url"]} for m in liste if m.get("url")]

    def etat(self) -> dict:
        with self._verrou:
            c = self._cle
            cle = None
            if c and time.time() < c["expire"]:
                cle = {"texte": c["texte"], "expire_dans": int(c["expire"] - time.time())}
            membres = []
            for m in self._d["membres"]:
                en_ligne, vu, message = self._en_ligne.get(m["id"], (None, m.get("vu", 0), ""))
                membres.append({"id": m["id"], "nom": m.get("nom", "PC"), "url": m["url"],
                                "en_ligne": en_ligne, "vu": vu or m.get("vu", 0), "message": message})
            r = self._relais
            relais = {"dossier": self.dossier_relais(), "message": r["message"], "t": r["t"]}
            return {"actif": self.actif(), "moi": dict(self._d["moi"]), "membres": membres, "cle": cle, "relais": relais}

    def _url_locale(self) -> str:
        """Adresse Tailscale publiée de CE PC (https://machine.tailnet.ts.net/), ou ""."""
        mobile = sys.modules.get("happy_mobile")
        try:
            url = mobile.tailscale_etat().get("url", "") if mobile else ""
        except Exception:
            url = ""
        if url and url_valide(url):
            with self._verrou:
                if self._d["moi"].get("url") != _normaliser_url(url):
                    self._d["moi"]["url"] = _normaliser_url(url)
                    self._sauver()
            return _normaliser_url(url)
        with self._verrou:
            return self._d["moi"].get("url", "")

    # ------------------------------------------------------------------ signature
    def _signer(self, chemin: str, corps: bytes) -> dict:
        with self._verrou:
            secret, moi = self._d["secret"], self._d["moi"]["id"]
        ts = str(int(time.time()))
        mac = hmac.new(_deb64(secret), "\n".join([ts, moi, chemin, hashlib.sha256(corps).hexdigest()]).encode(),
                       hashlib.sha256).hexdigest()
        return {"X-Jarvis-Groupe": f"{ts}.{moi}.{mac}", "Content-Type": "application/json"}

    def verifier(self, entete: str, chemin: str, corps: bytes):
        """Identifiant du PC membre qui a signé la requête, ou None."""
        try:
            ts, ident, mac = str(entete or "").split(".", 2)
            if abs(time.time() - int(ts)) > FENETRE_SIGNATURE_S:
                return None
        except (ValueError, TypeError):
            return None
        with self._verrou:
            secret = self._d["secret"]
            connu = any(m["id"] == ident for m in self._d["membres"])
        if not secret or not connu:
            return None
        attendu = hmac.new(_deb64(secret), "\n".join([ts, ident, chemin, hashlib.sha256(corps).hexdigest()]).encode(),
                           hashlib.sha256).hexdigest()
        return ident if hmac.compare_digest(attendu, mac) else None

    def _appeler(self, membre: dict, chemin: str, donnees: dict):
        corps = json.dumps(donnees, ensure_ascii=False).encode("utf-8")
        r = requests.post(membre["url"].rstrip("/") + chemin, data=corps, headers=self._signer(chemin, corps),
                          timeout=DELAI_RESEAU)
        if r.status_code != 200:
            raise RuntimeError(f"code {r.status_code}")
        return r.json()

    # ------------------------------------------------------------------ instantané des données
    def _push(self):
        try:
            import happy_push as pp
            return pp if getattr(pp, "DISPO", False) else None
        except Exception:
            return None

    def exporter(self, depuis: float = 0) -> dict:
        pp = self._push()
        with self._verrou:
            suppr = json.loads(json.dumps(self._d["suppr"]))
        return {
            "appareils": self.tel.appareils.exporter(),
            "chats": self.tel.chats.exporter(depuis),
            "push": pp.exporter() if pp else {},
            "suppr": suppr,
            "modules": self._exporter_modules(),
        }

    @staticmethod
    def _exporter_modules() -> dict:
        """Données que d'autres modules partagent dans le groupe (ex. le bot Telegram) :
        core.PARTAGES_GROUPE = {nom: (exporter() -> dict, fusionner(dict))}."""
        sortie = {}
        for nom, (exporter, _) in dict(getattr(core, "PARTAGES_GROUPE", {}) or {}).items():
            try:
                sortie[nom] = exporter()
            except Exception:
                core.logger.exception("Partage de groupe « %s » : export impossible.", nom)
        return sortie

    def fusionner(self, etat: dict):
        if not isinstance(etat, dict):
            return
        recu = etat.get("suppr") if isinstance(etat.get("suppr"), dict) else {}
        with self._verrou:
            for genre in ("appareils", "chats", "push"):
                autre = recu.get(genre) if isinstance(recu.get(genre), dict) else {}
                self._d["suppr"][genre] = _fusionner_suppressions(self._d["suppr"][genre], autre)
            suppr = json.loads(json.dumps(self._d["suppr"]))
            self._sauver()
        if isinstance(etat.get("appareils"), list):
            self.tel.appareils.fusionner(etat["appareils"], suppr["appareils"])
        if isinstance(etat.get("chats"), dict):
            self.tel.chats.fusionner(etat["chats"], suppr["chats"])
        pp = self._push()
        if pp and isinstance(etat.get("push"), dict):
            pp.fusionner(etat["push"], suppr["push"])
        partages = dict(getattr(core, "PARTAGES_GROUPE", {}) or {})
        for nom, donnees in (etat.get("modules") or {}).items() if isinstance(etat.get("modules"), dict) else ():
            if nom in partages and isinstance(donnees, dict):
                try:
                    partages[nom][1](donnees)
                except Exception:
                    core.logger.exception("Partage de groupe « %s » : fusion impossible.", nom)

    def noter_suppression(self, genre: str, cle: str):
        with self._verrou:
            if not self._d["secret"]:
                return
            self._d["suppr"].setdefault(genre, {})[str(cle)] = time.time()
            self._sauver()

    # ------------------------------------------------------------------ synchronisation
    def signaler_changement(self):
        """À appeler après une modification locale : envoi groupé 2 s plus tard."""
        if not self.actif():
            return
        with self._verrou:
            if self._minuteur is not None:
                return
            self._minuteur = threading.Timer(DELAI_REGROUPEMENT_S, self._envoi_groupe)
            self._minuteur.daemon = True
            self._minuteur.start()

    def _envoi_groupe(self):
        with self._verrou:
            self._minuteur = None
        self.synchroniser()

    def synchroniser(self):
        with self._verrou:
            membres = [dict(m) for m in self._d["membres"]] if self._d["secret"] else []
        fils = [threading.Thread(target=self._echanger, args=(m,), daemon=True, name="jarvis-groupe") for m in membres]
        for f in fils:
            f.start()
        for f in fils:
            f.join(DELAI_RESEAU + 5)
        if membres:
            self.relayer()

    # ------------------------------------------------------------------ relais OneDrive (PC pas allumés ensemble)
    def dossier_relais(self) -> str:
        choix = str(core.CONFIG.get("groupe_relais", "") or "").strip()
        if choix.lower() in ("non", "aucun", "off", "false"):
            return ""
        if choix:
            return choix
        base = dossier_onedrive()
        return os.path.join(base, "HAPPY", "liaison") if base else ""

    def relayer(self):
        """Dépose l'état chiffré de ce PC dans le dossier de relais, puis lit celui des autres PC."""
        dossier = self.dossier_relais()
        with self._verrou:
            secret, moi = self._d["secret"], self._d["moi"]["id"]
            membres = [dict(m) for m in self._d["membres"]]
        if not (dossier and secret and membres):
            self._relais["message"] = "" if dossier else "OneDrive introuvable sur ce PC : relais coupé."
            return
        try:
            import cryptography  # noqa: F401
        except Exception:
            self._relais["message"] = "Relais coupé : le module « cryptography » manque (build_exe.bat l'installe)."
            return
        try:
            os.makedirs(dossier, exist_ok=True)
            recus = 0
            for m in membres:
                chemin_m = os.path.join(dossier, m["id"] + ".happy")
                try:
                    mtime = os.path.getmtime(chemin_m)
                except OSError:
                    continue                              # pas encore déposé (ou pas encore descendu par OneDrive)
                if self._relais["lus"].get(m["id"]) == mtime:
                    continue
                with open(chemin_m, "rb") as f:
                    octets = f.read(TAILLE_MAX + 1)
                try:
                    self.fusionner(dechiffrer_relais(secret, m["id"], octets))
                except Exception:
                    core.logger.info("Relais : fichier de %s illisible (autre groupe, ou en cours d'envoi).", m.get("nom", "?"))
                    continue
                self._relais["lus"][m["id"]] = mtime
                recus += 1
            # puis on dépose l'état de CE PC (avec ce qu'il vient de recevoir), s'il a changé
            etat = self.exporter(0)
            empreinte = hashlib.sha256(json.dumps(etat, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
            chemin = os.path.join(dossier, moi + ".happy")
            if empreinte != self._relais["depose"] or not os.path.exists(chemin):
                tmp = chemin + ".tmp"
                with open(tmp, "wb") as f:
                    f.write(chiffrer_relais(secret, moi, etat))
                os.replace(tmp, chemin)
                self._relais["depose"] = empreinte
            self._relais.update(message="", t=time.time())
            if recus:
                core.logger.info("Relais OneDrive : état de %d PC récupéré.", recus)
        except Exception as e:
            self._relais["message"] = f"Relais OneDrive en échec ({str(e)[:80]})."
            core.logger.info("Groupe : relais OneDrive en échec (%s).", str(e)[:120])

    def _echanger(self, membre: dict):
        debut = time.time()
        with self._verrou:
            dernier = float(self._d["echanges"].get(membre["id"], 0) or 0)
        depuis = max(0.0, dernier - MARGE_HORLOGE_S) if dernier else 0.0
        try:
            r = self._appeler(membre, "/api/groupe/sync", {"depuis": depuis, "etat": self.exporter(depuis),
                                                          "moi": self.moi()})
            self.fusionner(r.get("etat") or {})
            self._maj_membre(membre["id"], r.get("moi"))
            with self._verrou:
                self._d["echanges"][membre["id"]] = debut
                self._en_ligne[membre["id"]] = (True, time.time(), "")
                for m in self._d["membres"]:
                    if m["id"] == membre["id"]:
                        m["vu"] = time.time()
                self._sauver()
        except Exception as e:
            with self._verrou:
                self._en_ligne[membre["id"]] = (False, membre.get("vu", 0), str(e)[:120])
            core.logger.info("Groupe : %s injoignable (%s).", membre.get("nom", "?"), str(e)[:120])

    def _maj_membre(self, ident: str, info):
        """Le PC distant a pu changer de nom ou d'adresse : on suit."""
        if not isinstance(info, dict):
            return
        url = _normaliser_url(info.get("url", ""))
        with self._verrou:
            for m in self._d["membres"]:
                if m["id"] == ident:
                    if info.get("nom"):
                        m["nom"] = str(info["nom"])[:40]
                    if url_valide(url):
                        m["url"] = url

    def demarrer(self):
        if self._fil is not None and self._fil.is_alive():
            return
        self._arret.clear()
        self._fil = threading.Thread(target=self._boucle, daemon=True, name="jarvis-groupe-boucle")
        self._fil.start()

    def arreter(self):
        self._arret.set()

    def _boucle(self):
        if self._arret.wait(8):
            return
        self._url_locale()                              # note l'adresse de ce PC (elle peut avoir changé)
        while not self._arret.is_set():
            try:
                if self.actif():
                    self.synchroniser()
            except Exception:
                core.logger.exception("Groupe : échange périodique en échec.")
            self._arret.wait(INTERVALLE_SYNC_S)

    # ------------------------------------------------------------------ liaison
    def generer_cle(self) -> dict:
        url = self._url_locale()
        if not url:
            return {"ok": False, "message": "Active d'abord l'accès sécurisé (Tailscale) sur ce PC."}
        code = "".join(secrets.choice("ABCDEFGHJKMNPQRSTUVWXYZ23456789") for _ in range(10))
        texte = PREFIXE_CLE + _b64(json.dumps({"u": url, "c": code}, separators=(",", ":")).encode())
        with self._verrou:
            self._cle = {"code": code, "texte": texte, "expire": time.time() + DUREE_CLE_S, "essais": 0}
        return {"ok": True, "message": ""}

    def rejoindre(self, texte: str) -> dict:
        """Sur le NOUVEAU PC : relie ce PC au groupe du PC qui a donné la clé."""
        texte = "".join(str(texte or "").split())
        try:
            if not texte.startswith(PREFIXE_CLE):
                raise ValueError
            info = json.loads(_deb64(texte[len(PREFIXE_CLE):]))
            url, code = _normaliser_url(info["u"]), str(info["c"])
            if not url_valide(url) or not code.isalnum():
                raise ValueError
        except Exception:
            return {"ok": False, "message": "Clé de liaison invalide : copie-la en entier depuis l'autre PC."}
        moi_url = self._url_locale()
        if not moi_url:
            return {"ok": False, "message": "Active d'abord l'accès sécurisé (Tailscale) sur ce PC."}
        if moi_url == url:
            return {"ok": False, "message": "Cette clé vient de ce PC : colle-la sur l'AUTRE PC."}
        try:
            r = requests.post(url + "api/groupe/rejoindre", timeout=DELAI_RESEAU + 10,
                              json={"code": code, "moi": self.moi()})
            reponse = r.json()
        except Exception as e:
            return {"ok": False, "message": f"L'autre PC ne répond pas ({happy_pannes.raison(e, local=True)}). Est-il allumé, avec HAPPY ouvert ?"}
        if r.status_code != 200 or not reponse.get("ok"):
            return {"ok": False, "message": reponse.get("message") or f"Liaison refusée (code {r.status_code})."}
        secret = str(reponse.get("secret", ""))
        membres = [m for m in reponse.get("membres", []) if isinstance(m, dict) and url_valide(m.get("url", ""))]
        if len(_deb64(secret)) < 32 or not membres:
            return {"ok": False, "message": "Réponse invalide de l'autre PC."}
        with self._verrou:
            moi_id = self._d["moi"]["id"]
            self._d["secret"] = secret
            self._d["membres"] = [{"id": str(m["id"]), "nom": str(m.get("nom", "PC"))[:40], "url": _normaliser_url(m["url"]),
                                   "vu": time.time()} for m in membres if m.get("id") != moi_id][:MEMBRES_MAX]
            self._d["echanges"] = {}
            self._sauver()
        pp = self._push()
        if pp and reponse.get("vapid"):
            try:
                pp.adopter_cle(str(reponse["vapid"]))       # même clé de notification sur tous les PC
            except Exception:
                core.logger.exception("Groupe : clé de notification non adoptée.")
        self.fusionner(reponse.get("etat") or {})
        threading.Thread(target=self.synchroniser, daemon=True).start()
        core.logger.info("Groupe : ce PC a rejoint le groupe (%d autre(s) PC).", len(self._d["membres"]))
        noms = ", ".join(m.get("nom", "PC") for m in self._d["membres"])
        return {"ok": True, "message": f"Relié à : {noms}. Le téléphone utilisera le PC allumé."}

    def accueillir(self, corps: dict, ip: str):
        """Sur le PC qui a donné la clé : accepte le nouveau PC. Renvoie (code_http, réponse)."""
        maintenant = time.time()
        with self._verrou:
            echecs = [t for t in self._echecs.get(ip, []) if maintenant - t < 600]
            self._echecs[ip] = echecs
            if len(echecs) >= 8:
                return 429, {"ok": False, "message": "Trop d'essais : réessaie dans 10 minutes."}
            c = self._cle
            code = str(corps.get("code", ""))[:20]
            if (not c or maintenant > c["expire"] or c["essais"] >= ESSAIS_CLE_MAX
                    or not hmac.compare_digest(code.encode(), c["code"].encode())):
                echecs.append(maintenant)
                if c:
                    c["essais"] += 1
                    if c["essais"] >= ESSAIS_CLE_MAX:
                        self._cle = None
                return 403, {"ok": False, "message": "Clé expirée ou déjà utilisée : génères-en une nouvelle sur l'autre PC."}
            nouveau = corps.get("moi") if isinstance(corps.get("moi"), dict) else {}
            url = _normaliser_url(nouveau.get("url", ""))
            ident = str(nouveau.get("id", ""))[:20]
            if not url_valide(url) or not ident.isalnum():
                return 400, {"ok": False, "message": "Adresse Tailscale du nouveau PC invalide."}
            if ident == self._d["moi"]["id"]:
                return 400, {"ok": False, "message": "Ce PC ne peut pas se relier à lui-même."}
            self._cle = None                                    # usage unique
            if not self._d["secret"]:
                self._d["secret"] = _b64(secrets.token_bytes(32))
            self._d["membres"] = [m for m in self._d["membres"] if m["id"] != ident and m["url"] != url]
            if len(self._d["membres"]) >= MEMBRES_MAX:
                return 409, {"ok": False, "message": "Le groupe est complet."}
            self._d["membres"].append({"id": ident, "nom": str(nouveau.get("nom", "PC"))[:40], "url": url, "vu": maintenant})
            self._d["echanges"].pop(ident, None)
            self._sauver()
            membres = [self._d["moi"], *self._d["membres"]]
            autres = [dict(m) for m in self._d["membres"] if m["id"] != ident]
            secret = self._d["secret"]
        pp = self._push()
        vapid = ""
        if pp:
            try:
                vapid = pp.exporter_cle()
            except Exception:
                core.logger.exception("Groupe : clé de notification illisible.")
        # les autres PC du groupe apprennent l'arrivée du nouveau
        for m in autres:
            threading.Thread(target=self._annoncer_membres, args=(m,), daemon=True).start()
        try:
            self.tel.ctrl._toast(f"PC « {str(nouveau.get('nom', 'PC'))[:40]} » relié : le téléphone pourra l'utiliser.", "info")
        except Exception:
            pass
        core.logger.info("Groupe : nouveau PC relié (%s).", str(nouveau.get("nom", "?"))[:40])
        return 200, {"ok": True, "secret": secret, "vapid": vapid, "etat": self.exporter(0),
                     "membres": [{"id": m["id"], "nom": m.get("nom", "PC"), "url": m["url"]} for m in membres if m.get("url")]}

    def _annoncer_membres(self, membre: dict):
        try:
            self._appeler(membre, "/api/groupe/membres", {"membres": self.pcs()})
        except Exception as e:
            core.logger.info("Groupe : %s non prévenu (%s).", membre.get("nom", "?"), str(e)[:80])

    def quitter(self) -> dict:
        """Ce PC quitte le groupe (les autres sont prévenus s'ils sont allumés)."""
        with self._verrou:
            membres = [dict(m) for m in self._d["membres"]]
        for m in membres:
            try:
                self._appeler(m, "/api/groupe/quitter", {})
            except Exception:
                pass
        self._effacer_depot()
        with self._verrou:
            self._d["secret"], self._d["membres"], self._d["echanges"] = "", [], {}
            for genre in self._d["suppr"]:
                self._d["suppr"][genre] = {}
            self._sauver()
        return {"ok": True, "message": "Ce PC ne fait plus partie du groupe."}

    def _effacer_depot(self):
        dossier = self.dossier_relais()
        if dossier:
            happy_disque.effacer(os.path.join(dossier, self.moi()["id"] + ".happy"))
        self._relais.update(depose="", lus={})

    def retirer(self, ident: str) -> dict:
        """Retire un PC du groupe (depuis ce PC). Il est prévenu s'il est allumé."""
        with self._verrou:
            membre = next((dict(m) for m in self._d["membres"] if m["id"] == ident), None)
        if not membre:
            return {"ok": False, "message": "PC inconnu."}
        try:
            self._appeler(membre, "/api/groupe/quitter", {"exclu": True})
        except Exception:
            pass
        with self._verrou:
            self._d["membres"] = [m for m in self._d["membres"] if m["id"] != ident]
            self._d["echanges"].pop(ident, None)
            restants = [dict(m) for m in self._d["membres"]]
            if not restants:
                self._d["secret"] = ""
            self._sauver()
        for m in restants:
            threading.Thread(target=self._annoncer_membres, args=(m,), daemon=True).start()
        return {"ok": True, "message": f"« {membre.get('nom', 'PC')} » retiré du groupe."}

    # ------------------------------------------------------------------ requêtes reçues des autres PC
    def traiter(self, chemin: str, entete: str, corps_brut: bytes, ip: str):
        """Point d'entrée des routes /api/groupe/* du serveur téléphone. Renvoie (code, dict)."""
        try:
            corps = json.loads(corps_brut or b"{}")
            if not isinstance(corps, dict):
                raise ValueError
        except Exception:
            return 400, {"erreur": "requête invalide"}
        if chemin == "/api/groupe/rejoindre":
            return self.accueillir(corps, ip)
        ident = self.verifier(entete, chemin, corps_brut)
        if not ident:
            return 403, {"erreur": "interdit"}
        with self._verrou:
            for m in self._d["membres"]:
                if m["id"] == ident:
                    m["vu"] = time.time()
            self._en_ligne[ident] = (True, time.time(), "")
        if chemin == "/api/groupe/sync":
            self.fusionner(corps.get("etat") or {})
            self._maj_membre(ident, corps.get("moi"))
            try:
                depuis = max(0.0, float(corps.get("depuis") or 0))
            except (TypeError, ValueError):
                depuis = 0.0
            return 200, {"ok": True, "etat": self.exporter(depuis), "moi": self.moi()}
        if chemin == "/api/groupe/membres":
            liste = corps.get("membres") if isinstance(corps.get("membres"), list) else []
            with self._verrou:
                moi_id = self._d["moi"]["id"]
                connus = {m["id"]: m for m in self._d["membres"]}
                nouveaux = []
                for m in liste[:MEMBRES_MAX + 1]:
                    if isinstance(m, dict) and m.get("id") and m.get("id") != moi_id and url_valide(m.get("url", "")):
                        ancien = connus.get(str(m["id"]), {})
                        nouveaux.append({"id": str(m["id"])[:20], "nom": str(m.get("nom", "PC"))[:40],
                                         "url": _normaliser_url(m["url"]), "vu": ancien.get("vu", 0)})
                if nouveaux:
                    self._d["membres"] = nouveaux[:MEMBRES_MAX]
                    self._sauver()
            return 200, {"ok": True}
        if chemin == "/api/groupe/quitter":
            with self._verrou:
                if corps.get("exclu"):                       # c'est CE PC qui est retiré du groupe
                    self._d["secret"], self._d["membres"], self._d["echanges"] = "", [], {}
                else:
                    self._d["membres"] = [m for m in self._d["membres"] if m["id"] != ident]
                    if not self._d["membres"]:
                        self._d["secret"] = ""
                self._sauver()
            return 200, {"ok": True}
        return 404, {"erreur": "inconnu"}
