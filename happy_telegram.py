"""
H.A.P.P.Y. -- TELEGRAM : parler à HAPPY de n'importe où
==========================================================
Ton propre bot Telegram relié à HAPPY : tu lui écris (ou tu lui envoies un
vocal) depuis Telegram, même hors de Tailscale, en 4G, sur n'importe quel
appareil. HAPPY répond avec le même cerveau et la même mémoire que sur le PC.

    * vocal -> transcrit par Whisper sur le PC (ou Groq), puis HAPPY répond ;
    * alertes (minuteur fini, rappel, batterie critique...) envoyées aussi sur Telegram ;
    * sécurité : seuls les comptes appairés avec un code à usage unique sont servis,
      et les outils autorisés sont ceux du téléphone (pas d'applications, pas de
      fichiers, pas d'extinction, pas d'envoi de mail) ;
    * deux PC : un seul répond au bot à la fois (Telegram l'impose) ; si celui-ci
      s'éteint, l'autre prend le relais en moins d'une minute. Le bot et les comptes
      autorisés sont partagés dans le groupe de PC.

Aucune bibliothèque à installer : l'API HTTP de Telegram suffit (long polling,
rien à ouvrir sur la box). Idées reprises d'OpenJarvis (Stanford, Apache 2.0) :
channels/telegram.py (découpage à 4096 caractères, liste de comptes autorisés,
gestion du conflit 409 quand deux instances lisent le même bot).
"""
import os
import queue
import re
import secrets
import threading
import time

import requests

_core = None
API = "https://api.telegram.org"
LONGUEUR_MAX = 4000               # Telegram : 4096 caractères par message
HISTORIQUE_MAX = 12               # messages gardés par discussion (contexte)
DUREE_CODE_S = 600
ESSAIS_CODE_MAX = 5
AUDIO_MAX = 20_000_000
FILE_DEMANDES_MAX = 12             # demandes en attente au plus, en plus de celle en cours

_etat = {"en_marche": False, "message": "", "bot": "", "conflit": False, "derniere": 0.0, "erreur": ""}
_code = {"valeur": "", "jusqua": 0.0, "essais": 0}
_file = queue.Queue(maxsize=FILE_DEMANDES_MAX)
_historiques = {}                 # chat_id -> [{"role", "content"}]
_verrou = threading.RLock()
_arret = threading.Event()       # arrêt de la boucle EN COURS (une nouvelle par démarrage)
_thread = None
_demarre_a = 0.0
_refuses = {}                     # chat_id inconnu -> dernier refus (pour ne pas répondre en boucle)


# ============================================================
# RÉGLAGES (jeton du bot + comptes autorisés, partagés dans le groupe de PC)
# ============================================================
def _jeton() -> str:
    return str(_core.CONFIG.get("telegram_jeton", "") or "").strip()


def _autorises() -> dict:
    """{chat_id: {"nom", "t", "retire"}} ; « retire » garde la trace d'un retrait pour le groupe."""
    d = _core.CONFIG.get("telegram_autorises")
    return d if isinstance(d, dict) else {}


def _actifs() -> dict:
    return {k: v for k, v in _autorises().items() if not v.get("retire")}


def _url(methode: str) -> str:
    return f"{API}/bot{_jeton()}/{methode}"


def _appel(methode: str, delai: float = 20, **donnees):
    r = requests.post(_url(methode), json=donnees, timeout=delai)
    try:
        corps = r.json()
    except ValueError:
        corps = {"ok": False, "description": r.text[:200]}
    if r.status_code == 409:
        raise ConflitTelegram(corps.get("description", "conflit"))
    if not corps.get("ok"):
        raise RuntimeError(f"Telegram {methode} : {corps.get('description', r.status_code)}")
    return corps.get("result")


class ConflitTelegram(RuntimeError):
    """Un autre programme (l'autre PC) lit déjà les messages de ce bot."""


def envoyer(chat_id, texte: str):
    """Envoie `texte` (découpé si besoin). Ne lève jamais."""
    texte = str(texte or "").strip() or "…"
    morceaux = []
    while texte:
        if len(texte) <= LONGUEUR_MAX:
            morceaux.append(texte)
            break
        coupe = texte.rfind("\n", 0, LONGUEUR_MAX)
        coupe = coupe if coupe > LONGUEUR_MAX // 2 else LONGUEUR_MAX
        morceaux.append(texte[:coupe])
        texte = texte[coupe:].lstrip()
    for morceau in morceaux:
        try:
            _appel("sendMessage", chat_id=chat_id, text=morceau, disable_web_page_preview=True)
        except Exception as e:
            _core.logger.warning("Telegram : envoi impossible (%s).", str(e)[:200])
            return False
    return True


def definir_jeton(jeton: str) -> dict:
    jeton = (jeton or "").strip()
    if jeton and not re.fullmatch(r"\d{5,}:[A-Za-z0-9_-]{30,}", jeton):
        return {"ok": False, "message": "Ce n'est pas un jeton de bot (format 123456789:AA…), copie-le depuis @BotFather."}
    ancien = _jeton()
    _core.CONFIG["telegram_jeton"] = jeton
    _core.CONFIG["telegram_jeton_t"] = time.time()
    if jeton:
        try:
            moi = _appel("getMe")
            _etat["bot"] = moi.get("username", "")
            _core.CONFIG["telegram_bot"] = _etat["bot"]
        except Exception as e:
            _core.CONFIG["telegram_jeton"] = ancien
            return {"ok": False, "message": f"Telegram refuse ce jeton : {str(e)[:120]}"}
    _core.sauvegarder_config()
    _core.signaler_changement_groupe()
    redemarrer()
    return {"ok": True, "message": f"Bot @{_etat['bot']} relié : génère un code pour appairer ton compte." if jeton
            else "Bot Telegram retiré."}


def generer_code() -> dict:
    _code.update(valeur=f"{secrets.randbelow(10**6):06d}", jusqua=time.time() + DUREE_CODE_S, essais=0)
    bot = _etat["bot"] or _core.CONFIG.get("telegram_bot", "")
    return {"ok": True, "code": _code["valeur"], "bot": bot,
            "message": f"Dans Telegram, ouvre @{bot} et envoie : /start {_code['valeur']} (valable 10 minutes)."}


def retirer(chat_id) -> dict:
    with _verrou:
        d = _autorises()
        if str(chat_id) in d:
            d[str(chat_id)].update(retire=True, t=time.time())
            _core.CONFIG["telegram_autorises"] = d
            _core.sauvegarder_config()
    _historiques.pop(str(chat_id), None)
    _core.signaler_changement_groupe()
    return etat()


def _autoriser(chat_id, nom: str):
    with _verrou:
        d = _autorises()
        d[str(chat_id)] = {"nom": nom[:60], "t": time.time(), "retire": False}
        _core.CONFIG["telegram_autorises"] = d
        _core.sauvegarder_config()
    _core.signaler_changement_groupe()


# -- partage dans le groupe de PC -------------------------------------------
def _exporter() -> dict:
    return {"jeton": _jeton(), "jeton_t": float(_core.CONFIG.get("telegram_jeton_t", 0) or 0),
            "bot": _core.CONFIG.get("telegram_bot", ""), "autorises": _autorises()}


def _fusionner(autre: dict):
    change = jeton_change = False
    with _verrou:
        if float(autre.get("jeton_t", 0) or 0) > float(_core.CONFIG.get("telegram_jeton_t", 0) or 0):
            _core.CONFIG.update(telegram_jeton=str(autre.get("jeton", "")), telegram_jeton_t=float(autre["jeton_t"]),
                                telegram_bot=str(autre.get("bot", "")))
            change = jeton_change = True
        d = _autorises()
        for cle, v in (autre.get("autorises") or {}).items():
            if isinstance(v, dict) and float(v.get("t", 0) or 0) > float((d.get(cle) or {}).get("t", 0) or 0):
                d[cle] = {"nom": str(v.get("nom", ""))[:60], "t": float(v["t"]), "retire": bool(v.get("retire"))}
                change = True
        if change:
            _core.CONFIG["telegram_autorises"] = d
            _core.sauvegarder_config()
    if jeton_change:
        redemarrer()


# ============================================================
# RÉCEPTION (long polling)
# ============================================================
def _boucle(arret: threading.Event):
    decalage = None
    attente_erreur = 5
    try:
        _appel("deleteWebhook", drop_pending_updates=False)      # sinon getUpdates répond 409
        _etat["bot"] = (_appel("getMe") or {}).get("username", "") or _etat["bot"]
    except ConflitTelegram:
        pass
    except Exception as e:
        _etat["erreur"] = str(e)[:160]
    while not arret.is_set():
        try:
            mises_a_jour = _appel("getUpdates", delai=40, timeout=25, offset=decalage,
                                  allowed_updates=["message"]) or []
            if arret.is_set():
                break                          # un redémarrage a eu lieu pendant l'attente
            _etat.update(conflit=False, erreur="", derniere=time.time(),
                         message=f"En ligne : @{_etat['bot']} répond depuis ce PC.")
            attente_erreur = 5
            for maj in mises_a_jour:
                decalage = maj["update_id"] + 1
                if maj.get("message"):
                    _accueillir(maj["message"])
        except ConflitTelegram:
            # l'autre PC du groupe répond déjà : on reste en réserve et on réessaie
            # (juste après un redémarrage, c'est l'ancienne boucle de CE PC qui finit son attente)
            if time.time() - _demarre_a > 45:
                _etat.update(conflit=True, message="En réserve : un autre PC répond déjà au bot "
                                                   "(il prendra le relais s'il s'éteint).")
            arret.wait(30)
        except requests.RequestException:
            _etat.update(erreur="Telegram injoignable (Internet ?)", message="Hors ligne : nouvelle tentative bientôt.")
            arret.wait(attente_erreur)
            attente_erreur = min(120, attente_erreur * 2)
        except Exception as e:
            _core.logger.warning("Telegram : %s", str(e)[:300])
            _etat.update(erreur=str(e)[:160])
            if "Unauthorized" in str(e) or "Not Found" in str(e):
                _etat["message"] = "Jeton refusé par Telegram : recrée-le avec @BotFather."
                arret.wait(300)
            else:
                arret.wait(attente_erreur)
                attente_erreur = min(120, attente_erreur * 2)
    if arret is _arret:
        _etat["en_marche"] = False


def _accueillir(msg: dict):
    chat = msg.get("chat") or {}
    chat_id = str(chat.get("id", ""))
    if not chat_id:
        return
    texte = (msg.get("text") or "").strip()
    nom = " ".join(x for x in ((msg.get("from") or {}).get("first_name"), (msg.get("from") or {}).get("username")) if x)
    if chat_id not in _actifs():
        m = re.fullmatch(r"/start(?:@\w+)?\s+(\d{6})", texte)
        if m and chat.get("type") == "private":
            if _code["valeur"] and time.time() < _code["jusqua"] and _code["essais"] < ESSAIS_CODE_MAX:
                if secrets.compare_digest(m.group(1), _code["valeur"]):
                    _code.update(valeur="", jusqua=0)
                    _autoriser(chat_id, nom or chat_id)
                    envoyer(chat_id, "C'est fait : je suis à ton service. Écris-moi ou envoie-moi un vocal. "
                                     "/oublie efface le fil de la discussion.")
                    _core.logger.info("Telegram : compte appairé (%s).", nom or chat_id)
                    return
                _code["essais"] += 1
            envoyer(chat_id, "Code invalide ou expiré. Génère-en un dans HAPPY : Réglages › Téléphone › Telegram.")
            return
        if time.time() - _refuses.get(chat_id, 0) > 3600:      # une réponse par heure au plus aux inconnus
            _refuses[chat_id] = time.time()
            envoyer(chat_id, "Ce bot est privé.")
        _core.logger.warning("Telegram : message d'un compte non autorisé ignoré (%s).", chat_id)
        return
    if texte in ("/oublie", "/reset"):
        _historiques.pop(chat_id, None)
        envoyer(chat_id, "Fil de la discussion effacé.")
        return
    evolution = getattr(_core, "_evolution", None)
    if evolution is not None and texte.startswith(("/propositions", "/valider", "/refuser")):
        reponse = evolution.commande_telegram(texte)
        if reponse:
            envoyer(chat_id, reponse)
            return
    if texte.startswith("/start") or texte in ("/aide", "/help"):
        envoyer(chat_id, "Écris-moi ce que tu veux, ou envoie un vocal. Exemples : « quoi de prévu demain ? », "
                         "« allume le chauffage », « rappelle-moi d'appeler maman à 18h ». /oublie efface le fil. "
                         "/propositions : ce que HAPPY propose d'améliorer (/valider N, /refuser N).")
        return
    try:
        _file.put_nowait((chat_id, msg))
    except queue.Full:
        _core.logger.warning("Telegram : file pleine, demande refusée (chat %s).", chat_id)
        envoyer(chat_id, "J'ai plusieurs demandes en cours. Réessaie dans un instant.")


def _travailleur():
    """Une demande à la fois (protège le quota de l'IA)."""
    while True:
        chat_id, msg = _file.get()
        try:
            _traiter(chat_id, msg)
        except Exception:
            _core.logger.exception("Telegram : demande en échec.")
            envoyer(chat_id, "Désolé, un problème m'a empêché de répondre.")


class _Ecrit:
    """Affiche « HAPPY écrit… » dans Telegram pendant la réflexion."""
    def __init__(self, chat_id, action="typing"):
        self.chat_id, self.action, self.fin = chat_id, action, threading.Event()

    def __enter__(self):
        def boucle():
            while not self.fin.is_set():
                try:
                    _appel("sendChatAction", delai=10, chat_id=self.chat_id, action=self.action)
                except Exception:
                    pass
                self.fin.wait(4.5)
        threading.Thread(target=boucle, daemon=True).start()
        return self

    def __exit__(self, *a):
        self.fin.set()


def _telecharger(file_id: str) -> bytes:
    info = _appel("getFile", file_id=file_id)
    if int(info.get("file_size", 0) or 0) > AUDIO_MAX:
        raise ValueError("fichier trop gros")
    r = requests.get(f"{API}/file/bot{_jeton()}/{info['file_path']}", timeout=60)
    r.raise_for_status()
    return r.content


def _traiter(chat_id: str, msg: dict):
    texte = (msg.get("text") or msg.get("caption") or "").strip()
    vocal = msg.get("voice") or msg.get("audio") or msg.get("video_note")
    if vocal:
        with _Ecrit(chat_id):
            try:
                octets = _telecharger(vocal["file_id"])
                mime = vocal.get("mime_type") or ("video/mp4" if msg.get("video_note") else "audio/ogg")
                texte = (_core.transcrire_audio(octets, mime) or "").strip()
            except Exception as e:
                _core.logger.warning("Telegram : vocal illisible (%s).", str(e)[:200])
                envoyer(chat_id, "Je n'ai pas pu écouter ce vocal.")
                return
        if not texte:
            envoyer(chat_id, "Je n'ai rien entendu dans ce vocal.")
            return
        envoyer(chat_id, f"🎙 « {texte} »")
    elif msg.get("photo") or msg.get("document") or msg.get("sticker"):
        if not texte:
            envoyer(chat_id, "Je ne sais pas encore regarder les photos et les fichiers envoyés ici : écris-moi ou envoie un vocal.")
            return
    if not texte:
        return
    historique = _historiques.setdefault(chat_id, [])
    with _Ecrit(chat_id):
        _core._local_lecteur.appareil = f"telegram:{chat_id}"
        reponse = _core.repondre_a_distance(texte, list(historique))
    historique += [{"role": "user", "content": texte}, {"role": "assistant", "content": reponse}]
    del historique[:-HISTORIQUE_MAX]
    envoyer(chat_id, reponse)


# ============================================================
# ALERTES SORTANTES, CYCLE DE VIE, ÉTAT
# ============================================================
def alerte(texte: str):
    """Branchée sur HOOKS_PUSH : les alertes de HAPPY partent aussi sur Telegram."""
    if not _jeton() or not _core.CONFIG.get("telegram_alertes", True):
        return
    for chat_id in list(_actifs()):
        threading.Thread(target=envoyer, args=(chat_id, "🔔 " + texte), daemon=True).start()


def envoyer_photo(chemin: str, legende: str = "") -> int:
    """Envoie une photo à tes comptes Telegram autorisés (protocole sécurité). Renvoie le nombre d'envois réussis."""
    if not _jeton() or not os.path.isfile(chemin):
        return 0
    n = 0
    for chat_id in list(_actifs()):
        try:
            with open(chemin, "rb") as f:
                r = requests.post(_url("sendPhoto"), data={"chat_id": chat_id, "caption": legende[:1000]},
                                  files={"photo": (os.path.basename(chemin), f)}, timeout=30)
            n += 1 if r.ok else 0
        except Exception:
            _core.logger.exception("Telegram : envoi de photo impossible.")
    return n


def demarrer():
    global _thread, _arret, _demarre_a
    if not _jeton() or not _core.CONFIG.get("telegram_actif", True):
        _etat.update(en_marche=False, message="Aucun bot relié." if not _jeton() else "Désactivé.")
        return
    if _thread is not None and _thread.is_alive():
        return
    _arret = threading.Event()
    _demarre_a = time.time()
    _etat.update(en_marche=True, conflit=False, message="Connexion à Telegram…", bot=_core.CONFIG.get("telegram_bot", ""))
    _thread = threading.Thread(target=_boucle, args=(_arret,), daemon=True, name="jarvis-telegram")
    _thread.start()


def redemarrer():
    global _thread
    _arret.set()                  # l'ancienne boucle s'arrête après son getUpdates en cours (25 s au plus)
    _thread = None
    demarrer()


# ============================================================
# CONNEXION AUTOMATIQUE (bots gérés, Bot API 9.6)
# ============================================================
# La personne clique sur un bouton, Telegram affiche la création du bot déjà
# remplie, elle confirme : la clé arrive toute seule via le service
# « relais » (telegram_relais/relais_happy.py, à héberger une seule fois).
AUTO_DUREE_S = 300
_auto = {"etat": "", "message": "", "lien": "", "nonce": ""}


def _relais() -> str:
    return str(_core.CONFIG.get("telegram_relais", "") or "").strip().rstrip("/")


def _gestionnaire() -> str:
    return str(_core.CONFIG.get("telegram_gestionnaire", "") or "").strip().lstrip("@")


def auto_dispo() -> bool:
    return bool(_relais() and _gestionnaire())


def auto_demarrer() -> dict:
    if not auto_dispo():
        return {"ok": False, "message": "La connexion en un clic n'est pas encore configurée sur cette version : "
                                        "utilise la connexion manuelle plus bas."}
    nonce = secrets.token_hex(16)
    try:
        requests.post(f"{_relais()}/pair", json={"nonce": nonce}, timeout=10).raise_for_status()
    except Exception as e:
        _core.logger.warning("Telegram auto : relais injoignable (%s).", str(e)[:160])
        return {"ok": False, "message": "Le service de connexion automatique ne répond pas. "
                                        "Réessaie plus tard ou utilise la connexion manuelle."}
    lien = f"https://t.me/newbot/{_gestionnaire()}/happy_{nonce[:12]}_bot?name=HAPPY"
    _auto.update(etat="attente", lien=lien, nonce=nonce,
                 message="Dans Telegram, appuie sur « Créer » pour confirmer. J'attends…")
    threading.Thread(target=_auto_attendre, args=(nonce,), daemon=True, name="jarvis-telegram-auto").start()
    return {"ok": True, "lien": lien, "message": _auto["message"]}


def _auto_attendre(nonce: str):
    fin = time.time() + AUTO_DUREE_S
    while time.time() < fin and _auto["nonce"] == nonce:
        try:
            r = requests.get(f"{_relais()}/pair/{nonce}", timeout=10)
            if r.status_code == 200:
                d = r.json()
                res = definir_jeton(str(d.get("token", "")))
                if not res.get("ok"):
                    _auto.update(etat="erreur", message=res.get("message", "Clé refusée par Telegram."))
                    return
                if d.get("user_id"):
                    _autoriser(d["user_id"], "Moi")      # c'est la personne qui vient de confirmer
                _auto.update(etat="ok", message="Telegram est connecté. Ouvre la discussion avec HAPPY "
                                                "et appuie sur « Démarrer ».")
                return
        except Exception as e:
            _core.logger.debug("Telegram auto : %s", str(e)[:120])
        time.sleep(2)
    if _auto["nonce"] == nonce:
        _auto.update(etat="expire", message="Le temps est écoulé. Clique à nouveau sur « Connecter Telegram ».")


def etat() -> dict:
    bot = _etat["bot"] or _core.CONFIG.get("telegram_bot", "")
    return {"jeton": bool(_jeton()), "bot": bot, "en_marche": _etat["en_marche"], "conflit": _etat["conflit"],
            "message": _etat["message"], "erreur": _etat["erreur"],
            "actif": bool(_core.CONFIG.get("telegram_actif", True)),
            "alertes": bool(_core.CONFIG.get("telegram_alertes", True)),
            "code": _code["valeur"] if time.time() < _code["jusqua"] else "",
            "auto_dispo": auto_dispo(), "auto": {"etat": _auto["etat"], "message": _auto["message"], "lien": _auto["lien"]},
            "comptes": [{"id": k, "nom": v.get("nom", "")} for k, v in _actifs().items()]}


def regler(cle: str, valeur) -> dict:
    if cle in ("actif", "alertes"):
        _core.CONFIG["telegram_" + cle] = bool(valeur)
        _core.sauvegarder_config()
        if cle == "actif":
            redemarrer() if valeur else _arret.set()
            if not valeur:
                _etat.update(en_marche=False, message="Désactivé.")
    return etat()


def enregistrer(core):
    global _core
    _core = core
    core.CONFIG.setdefault("telegram_jeton", "")
    core.CONFIG.setdefault("telegram_actif", True)
    core.CONFIG.setdefault("telegram_alertes", True)
    core.CONFIG.setdefault("telegram_autorises", {})
    core.CONFIG.setdefault("telegram_relais", "")             # adresse du service de connexion automatique
    core.CONFIG.setdefault("telegram_gestionnaire", "")       # nom du bot gestionnaire (sans @)
    hooks = getattr(core, "HOOKS_PUSH", None)
    if hooks is not None:
        hooks.append(alerte)
    partages = getattr(core, "PARTAGES_GROUPE", None)
    if partages is not None:
        partages["telegram"] = (_exporter, _fusionner)
    threading.Thread(target=_travailleur, daemon=True, name="jarvis-telegram-reponses").start()
    if not os.environ.get("JARVIS_SANS_TELEGRAM"):
        minuterie = threading.Timer(8, demarrer)
        minuterie.daemon = True
        minuterie.start()
