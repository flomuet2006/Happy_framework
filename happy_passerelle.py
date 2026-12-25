"""
H.A.P.P.Y. 7.1 -- LA PASSERELLE IA (bascule automatique entre plusieurs services d'IA gratuits)
================================================================================================
Idée reprise de 9router (github.com/decolua/9router, MIT) : une liste ordonnée de services ; quand l'un atteint sa
limite, on passe au suivant avec LA MÊME demande, sans interrompre la tâche. Réécrite ici en Python, sans Node,
sans serveur à lancer : Happy parle directement au format « compatible OpenAI » (happy_fournisseurs.completion_vers).

    Groq (modèle choisi, puis autres modèles Groq)      <- inchangé, géré par happy.creer_completion
      -> PASSERELLE : Gemini -> Mistral -> OpenRouter -> Ollama Cloud -> NVIDIA -> Cloudflare -> Cohere -> Z.ai -> DeepSeek -> 9router (si déjà lancé sur ce PC)
      -> Ollama (cerveau local, en tout dernier)         <- inchangé (happy_local), CPU limité, déchargé dès que le cloud revient

Règles :
    * limite atteinte (429, quota, crédits épuisés)  -> le service est mis « en pause » (durée de Réglages, ou le délai
      donné par le service), la même demande part chez le suivant ;
    * clé / connexion invalide (401, 403)            -> « à reconnecter », on bascule ;
    * panne réseau ou serveur                        -> un 2e essai, puis on bascule ;
    * deux pannes réseau de suite                    -> « pas de connexion », on n'insiste pas ;
    * tout est en pause                              -> message clair avec le temps estimé ;
    * un service pausé qui redevient disponible est repris AUTOMATIQUEMENT (la liste est relue à chaque demande).
Un service non connecté est ignoré sans bruit. Un seul service connecté suffit.

Sécurité : les clés vont dans un coffre sécurisé (DPAPI Windows ou trousseau système fiable).
Aucun repli vers du Base64 ou un fichier non chiffré. Si aucun coffre sécurisé n'est disponible,
l'enregistrement est refusé. Les anciennes entrées « clair » restent présentes pour migration explicite,
mais ne sont plus déchiffrées ni utilisées.
Le journal des bascules (passerelle.log) ne contient que : heure, service quitté, service suivant, raison.
Aucun port n'est ouvert : rien n'écoute, donc rien n'est exposé au réseau.

Connexion assistée (« Tout connecter pour moi », 7.3) : au lieu de coller dix clés une par une, l'utilisateur AUTORISE
HAPPY, une fois, à l'aider. HAPPY ouvre la page de clés du service, l'utilisateur clique sur « Create key » puis « Copier »,
HAPPY repère la clé dans le presse-papiers, la teste, la range dans le coffre, VIDE le presse-papiers et passe au service
suivant. Rien ne tourne sans cette autorisation ; le presse-papiers n'est lu que pendant l'assistant, et seul un texte qui a
la forme d'une clé du service attendu est utilisé (jamais enregistré, jamais journalisé). Un service ne peut pas être
connecté sans que l'utilisateur ait ouvert son propre compte : HAPPY ne crée pas de compte à sa place.
"""
import logging
import base64
import json
import os
import re
import sys
import threading
import time
import webbrowser

import requests

import happy_coffre
import happy_fournisseurs as _four

_core = None
_verrou = threading.RLock()

# Ordre par défaut : les offres gratuites les plus généreuses d'abord (jugement de l'auteur au moment de l'écriture ;
# les quotas des fournisseurs changent, l'ordre se modifie dans config.json : "passerelle_ordre").
ORDRE_DEFAUT = ["gemini", "mistral", "openrouter", "ollamacloud", "nvidia", "cloudflare", "cohere", "zai", "deepseek", "9router"]
RECOMMANDES = ["gemini", "mistral"]               # proposés dans l'assistant de démarrage (avec Groq)
PAUSE_QUOTA_DEFAUT_S = 3600
PAUSE_PANNE_S = 120
PAUSE_SERVEUR_S = 300
PAUSE_MAX_S = 24 * 3600
JOURNAL_MAX = 300

_pause = {}            # service -> {"jusqua": instant, "raison": "quota"|"reseau"|"serveur"|"modele"}
_etat_vu = {"actif": "", "ok_t": 0.0}
_cache_9r = {"t": 0.0, "ok": False}
_signales = {}


class ToutEnPause(Exception):
    """Aucun service ne peut répondre maintenant. `message_utilisateur` est une phrase prête à afficher."""

    def __init__(self, attente_s: float, message: str, categorie: str = "quota"):
        super().__init__(message)
        self.attente_s, self.message_utilisateur, self.categorie = attente_s, message, categorie
        self.status_code = 429 if categorie == "quota" else 0


# ------------------------------------------------------------------ réglages
def _cfg(cle, defaut=None):
    return _core.CONFIG.get(cle, defaut) if _core else defaut


def _sauver():
    if _core:
        _core.sauvegarder_config()


def _nom(f: str) -> str:
    return _four.FOURNISSEURS[f]["nom"] if f in _four.FOURNISSEURS else f


def ordre() -> list:
    """Services dans l'ordre choisi (les inconnus sont ignorés, les nouveaux sont ajoutés à la fin)."""
    voulu = [f for f in (_cfg("passerelle_ordre", ORDRE_DEFAUT) or []) if f in _four.FOURNISSEURS]
    return voulu + [f for f in ORDRE_DEFAUT if f not in voulu]


# ------------------------------------------------------------------ coffre (clés)
def _fichier_coffre() -> str:
    return os.path.join(__import__("happy_chemins").dossier_donnees(), "coffre.dat")


def _lire_fichier() -> dict:
    try:
        with open(_fichier_coffre(), encoding="utf-8") as fh:
            d = json.load(fh)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _ecrire_fichier(d: dict):
    chemin = _fichier_coffre()
    os.makedirs(os.path.dirname(chemin), exist_ok=True)
    tmp = chemin + ".tmp"
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        json.dump(d, fh)
    os.replace(tmp, chemin)


def _keyring_backend_securise():
    """Retourne le backend keyring uniquement s'il s'agit d'un coffre système fiable."""
    try:
        import keyring
        backend = keyring.get_keyring()
        priorite = getattr(backend, "priority", 0)
        if callable(priorite):
            priorite = priorite()
        module = type(backend).__module__.lower()
        nom = type(backend).__name__.lower()
        if not priorite or "keyrings.alt" in module or "fail" in module or "plaintext" in nom:
            return None
        return keyring, backend
    except Exception:
        return None


class CoffreIndisponible(RuntimeError):
    """Aucun mécanisme de stockage sécurisé n'est disponible."""


def type_coffre() -> str:
    """Retourne le coffre réellement disponible, ou 'indisponible'."""
    if happy_coffre.chiffre():
        return "windows"
    return "trousseau" if _keyring_backend_securise() else "indisponible"


def coffre_ecrire(f: str, cle: str):
    """Stocke une clé sans jamais la rabattre vers un format non chiffré."""
    if not isinstance(cle, str) or not cle:
        raise ValueError("La clé à enregistrer est vide ou invalide.")
    with _verrou:
        if happy_coffre.chiffre():
            scelle = happy_coffre.sceller(cle.encode("utf-8"))
            d = _lire_fichier()
            d[f] = {"t": "dpapi", "v": base64.b64encode(scelle).decode("ascii")}
            return _ecrire_fichier(d)

        backend = _keyring_backend_securise()
        if not backend:
            raise CoffreIndisponible(
                "Aucun coffre sécurisé n'est disponible. Configure le trousseau système avant d'enregistrer cette clé."
            )
        keyring, _ = backend
        try:
            keyring.set_password("HAPPY-passerelle", f, cle)
            if keyring.get_password("HAPPY-passerelle", f) != cle:
                raise CoffreIndisponible("Le trousseau système n'a pas confirmé l'enregistrement de la clé.")
        except CoffreIndisponible:
            raise
        except Exception as exc:
            raise CoffreIndisponible("Échec de l'enregistrement dans le trousseau système.") from exc

        d = _lire_fichier()
        d[f] = {"t": "keyring"}
        try:
            _ecrire_fichier(d)
        except Exception:
            try:
                keyring.delete_password("HAPPY-passerelle", f)
            except Exception:
                pass
            raise


def coffre_lire(f: str) -> str:
    e = _lire_fichier().get(f)
    if not isinstance(e, dict):
        return ""
    try:
        if e.get("t") == "dpapi":
            return happy_coffre.desceller(base64.b64decode(e["v"], validate=True)).decode("utf-8")
        if e.get("t") == "keyring":
            backend = _keyring_backend_securise()
            if not backend:
                return ""
            return backend[0].get_password("HAPPY-passerelle", f) or ""
        # Les anciennes entrées "clair" (Base64 réversible) restent archivées,
        # mais ne sont plus lues ni utilisées automatiquement.
        return ""
    except Exception:
        return ""


def coffre_effacer(f: str):
    with _verrou:
        d = _lire_fichier()
        e = d.pop(f, None)
        if isinstance(e, dict) and e.get("t") == "keyring":
            backend = _keyring_backend_securise()
            if backend:
                try:
                    backend[0].delete_password("HAPPY-passerelle", f)
                except Exception:
                    pass
        _ecrire_fichier(d)


def coffre_reprendre(contenu: bytes) -> int:
    """Ajoute les clés d'une sauvegarde restaurée. Celles qu'on sait lire ici remplacent les actuelles ; les autres
    (autre PC, autre compte) sont ignorées, et une clé d'aujourd'hui absente de la sauvegarde reste."""
    try:
        anciennes = json.loads(contenu.decode("utf-8"))
    except ValueError:
        return 0
    n = 0
    for f, e in (anciennes.items() if isinstance(anciennes, dict) else ()):
        try:
            brut = base64.b64decode(e["v"], validate=True)
            cle = (happy_coffre.desceller(brut) if e["t"] == "dpapi" else brut if e["t"] == "clair" else b"").decode("utf-8")
            if cle:
                coffre_ecrire(str(f), cle)
                n += 1
        except Exception:
            continue                                   # chiffrée ailleurs, ou aucun coffre sûr ici
    return n


def coffre_migrer_anciennes_entrees() -> int:
    """Migre les anciennes clés Base64 vers le coffre sécurisé, sans les exposer.

    Si aucun coffre fiable n'est disponible, les anciennes entrées sont laissées
    intactes pour éviter toute perte ; elles ne sont toutefois plus utilisées.
    """
    anciennes = _lire_fichier()
    migrees = 0
    for fournisseur, entree in list(anciennes.items()):
        if not isinstance(entree, dict) or entree.get("t") != "clair":
            continue
        try:
            cle = base64.b64decode(entree.get("v", ""), validate=True).decode("utf-8")
            if not cle:
                continue
            coffre_ecrire(fournisseur, cle)
            migrees += 1
        except Exception:
            # Migration non destructive : réessayer lors d'un prochain démarrage.
            continue
    return migrees


def _masquer(texte: str) -> str:
    """Retire toute clé connue d'un texte avant de l'écrire quelque part (journal, logs)."""
    texte = str(texte)
    for f in _four.FOURNISSEURS:
        cle = coffre_lire(f)
        if cle and len(cle) >= 8:
            texte = texte.replace(cle, "***")
    return texte


# ------------------------------------------------------------------ services connectés, pauses
def _cle_facultative(f: str) -> bool:
    return bool(_four.FOURNISSEURS[f].get("cle_facultative"))


def connecte(f: str) -> bool:
    return f in (_cfg("passerelle_connectes", {}) or {}) and (_cle_facultative(f) or bool(coffre_lire(f)))


def a_reconnecter(f: str) -> bool:
    return bool((_cfg("passerelle_reconnecter", {}) or {}).get(f))


def _restant(f: str) -> float:
    p = _pause.get(f)
    if not p:
        return 0.0
    r = p["jusqua"] - time.time()
    if r <= 0:
        _pause.pop(f, None)
        return 0.0
    return r


def utilisables() -> list:
    """Services qui peuvent répondre MAINTENANT, dans l'ordre (connectés, pas en pause, pas à reconnecter)."""
    return [f for f in ordre() if connecte(f) and not a_reconnecter(f) and not _restant(f)]


def pret() -> bool:
    """Au moins un service est connecté (même s'il est en pause : la bascule saura le dire)."""
    return any(connecte(f) and not a_reconnecter(f) for f in ordre())


def nom_actif() -> str:
    f = _etat_vu["actif"]
    return _nom(f) if f in _four.FOURNISSEURS else (_nom(utilisables()[0]) if utilisables() else "IA")


def _mettre_en_pause(f: str, secondes: float, raison: str):
    with _verrou:
        _pause[f] = {"jusqua": time.time() + min(max(secondes, 5.0), PAUSE_MAX_S), "raison": raison}


def _marquer_reconnecter(f: str, oui: bool):
    d = dict(_cfg("passerelle_reconnecter", {}) or {})
    if oui:
        d[f] = True
    else:
        d.pop(f, None)
    _core.CONFIG["passerelle_reconnecter"] = d
    _sauver()


# ------------------------------------------------------------------ journal des bascules (aucune donnée sensible)
def _fichier_journal() -> str:
    return os.path.join(__import__("happy_chemins").dossier_donnees(), "passerelle.log")


def journaliser(de: str, vers: str, raison: str):
    ligne = json.dumps({"t": time.strftime("%Y-%m-%d %H:%M:%S"), "de": de, "vers": vers, "raison": raison}, ensure_ascii=False)
    try:
        chemin = _fichier_journal()
        os.makedirs(os.path.dirname(chemin), exist_ok=True)
        with _verrou:
            with open(chemin, "a", encoding="utf-8") as fh:
                fh.write(ligne + "\n")
            if os.path.getsize(chemin) > 120_000:
                with open(chemin, encoding="utf-8") as fh:
                    lignes = fh.readlines()[-JOURNAL_MAX:]
                with open(chemin, "w", encoding="utf-8") as fh:
                    fh.writelines(lignes)
    except OSError:
        pass


def journal(n: int = 20) -> list:
    try:
        with open(_fichier_journal(), encoding="utf-8") as fh:
            lignes = fh.readlines()[-n:]
    except OSError:
        return []
    sortie = []
    for l in reversed(lignes):
        try:
            sortie.append(json.loads(l))
        except ValueError:
            continue
    return sortie


def _notifier_une_fois(cle: str, message: str, delai_s: float = 300):
    if time.time() - _signales.get(cle, 0) > delai_s:
        _signales[cle] = time.time()
        if _core:
            _core.notifier(message, "info")


# ------------------------------------------------------------------ erreurs
def classer(e) -> str:
    """'cle', 'quota', 'contexte', 'modele', 'serveur', 'reseau', 'requete' ou 'autre'."""
    code = int(getattr(e, "status_code", 0) or 0)
    m = str(e).lower()
    if any(x in m for x in ("subscription", "add usage credits", "insufficient balance",
                            "insufficient_balance", "not enough credits", "payment required")):
        return "quota"
    if code in (401, 403):
        return "cle"
    if code in (402, 429):
        return "quota"
    if code == 413:
        return "contexte"
    if code == 404:
        return "modele"
    if code >= 500:
        return "serveur"
    if code == 0:
        return "reseau"
    if any(x in m for x in ("invalid api key", "incorrect api key", "unauthorized", "authentication")):
        return "cle"
    if any(x in m for x in ("rate limit", "quota", "insufficient", "credits", "exhausted", "too many requests")):
        return "quota"
    if any(x in m for x in ("context_length", "maximum context", "too many tokens", "request too large")):
        return "contexte"
    if "model" in m and ("not found" in m or "does not exist" in m or "decommission" in m):
        return "modele"
    if code == 400:
        return "requete"
    return "autre"


def _attente_conseillee(e) -> float:
    """Délai donné par le service (« try again in 17s », « 2h5m »), 0 si absent."""
    try:
        return float(_core._attente_quota(e)) if _core and hasattr(_core, "_attente_quota") else 0.0
    except Exception:
        return 0.0


_RAISONS_COURTES = {"quota": "a atteint sa limite", "cle": "n'est plus connecté", "reseau": "ne répond pas",
                    "serveur": "ne répond pas", "modele": "ne répond pas"}


# ------------------------------------------------------------------ choix du modèle d'un service
def _choisir_modele(f: str, cle: str) -> str:
    """Le meilleur modèle du service qui passe un test AVEC outils (Happy en dépend)."""
    if f == "9router":
        r = requests.get(_four.FOURNISSEURS[f]["url"] + "/models", headers=_four._entetes(f, cle), timeout=5)
        r.raise_for_status()
        ids = [str(m.get("id") or "") for m in (r.json().get("data") or []) if isinstance(m, dict)]
        ids = [i for i in ids if i]
        if not ids:
            raise _four.ErreurSecours("9router ne propose aucun modèle : connecte un service dans son tableau de bord.", 0)
        return ids[0]
    candidats = _four.classer(f, _four.lister_modeles(f, cle))[:5]
    derniere = None
    outil = [{"type": "function", "function": {"name": "test", "description": "test",
                                                "parameters": {"type": "object", "properties": {}}}}]
    for m in candidats:
        try:
            _four.completion_vers(f, cle, m, [{"role": "user", "content": "Dis ok."}], max_tokens=32,
                                  tools=outil, tool_choice="auto")
            return m
        except Exception as e:
            derniere = e
            c = classer(e)
            if c == "quota":
                return m                      # la clé marche, le quota du jour est simplement atteint
            if c == "cle" and not _four.est_abonnement(e):
                break
            if c == "reseau" and not _four.est_delai(e):
                break                         # vraie panne de connexion ; un simple délai dépassé : on essaie le modèle suivant
    raise derniere or _four.ErreurSecours("Aucun modèle disponible.", 0)


def _modele(f: str, cle: str) -> str:
    modeles = dict(_cfg("passerelle_modeles", {}) or {})
    actuel = modeles.get(f, "")
    info = _four.FOURNISSEURS.get(f, {})
    gratuit_invalide = (info.get("gratuits_seulement") and not str(actuel).endswith(":free")) or (
        info.get("seulement") and actuel and not re.search(info["seulement"], str(actuel), re.I))
    if actuel and not gratuit_invalide:
        return actuel
    if gratuit_invalide:
        modeles.pop(f, None)
        _core.CONFIG["passerelle_modeles"] = modeles
        _sauver()
    m = _choisir_modele(f, cle)
    modeles[f] = m
    _core.CONFIG["passerelle_modeles"] = modeles
    _sauver()
    return m


def _oublier_modele(f: str):
    modeles = dict(_cfg("passerelle_modeles", {}) or {})
    if modeles.pop(f, None) is not None:
        _core.CONFIG["passerelle_modeles"] = modeles
        _sauver()


# ------------------------------------------------------------------ L'APPEL AVEC BASCULE
def _un_service(f: str, messages, params):
    """Un appel chez `f`. Panne réseau ou serveur : un 2e essai, puis l'erreur remonte (la bascule s'en occupe)."""
    cle = coffre_lire(f)
    modele = _modele(f, cle)
    try:
        return _four.completion_vers(f, cle, modele, messages, **params)
    except Exception as e:
        if classer(e) not in ("reseau", "serveur") or _four.est_delai(e):
            raise                             # un service qui n'a pas répondu en 30 s : inutile de réessayer, la bascule passe au suivant
    time.sleep(1.0)
    return _four.completion_vers(f, cle, modele, messages, **params)


def completion(messages, premier: str = "", **params):
    """Réponse du premier service disponible. Relève ToutEnPause si aucun ne peut répondre maintenant.
    `premier` : service choisi comme IA principale (Réglages) -> essayé avant les autres, s'il est utilisable."""
    echecs, reseau_de_suite, derniere = [], 0, None
    services = utilisables()
    if premier in services:
        services = [premier] + [f for f in services if f != premier]
    for f in services:
        try:
            rep = _un_service(f, messages, params)
        except Exception as e:
            cat = classer(e)
            derniere = e
            with _verrou:
                if cat == "quota":
                    _mettre_en_pause(f, _attente_conseillee(e) or float(_cfg("passerelle_pause_quota_s", PAUSE_QUOTA_DEFAUT_S) or PAUSE_QUOTA_DEFAUT_S), "quota")
                elif cat == "cle":
                    _marquer_reconnecter(f, True)
                elif cat == "reseau":
                    _mettre_en_pause(f, PAUSE_PANNE_S, "reseau")
                elif cat == "serveur":
                    _mettre_en_pause(f, PAUSE_SERVEUR_S, "serveur")
                elif cat == "modele":
                    _oublier_modele(f)
                    _mettre_en_pause(f, PAUSE_SERVEUR_S, "modele")
            if _core:
                _core.logger.warning("Passerelle : %s en échec (%s).", f, cat)    # catégorie seulement : jamais le détail
            echecs.append((f, cat))
            reseau_de_suite = reseau_de_suite + 1 if cat == "reseau" else 0
            if reseau_de_suite >= 2:
                break                                                  # pas de connexion : inutile d'insister
            continue
        _succes(f, echecs)
        return rep
    raise _tout_en_pause(echecs, derniere)


def completion_service(f: str, messages, **params):
    """Appelle précisément un service connecté, pour les tâches multi-IA sans doublon caché."""
    if f not in utilisables():
        raise RuntimeError(f"{_nom(f)} n'est pas disponible pour cette mission (déconnecté ou en pause).")
    try:
        rep = _un_service(f, messages, params)
    except Exception as e:
        cat = classer(e)
        with _verrou:
            if cat == "quota":
                _mettre_en_pause(f, _attente_conseillee(e) or float(_cfg("passerelle_pause_quota_s", PAUSE_QUOTA_DEFAUT_S) or PAUSE_QUOTA_DEFAUT_S), "quota")
            elif cat == "cle":
                _marquer_reconnecter(f, True)
            elif cat == "reseau":
                _mettre_en_pause(f, PAUSE_PANNE_S, "reseau")
            elif cat == "serveur":
                _mettre_en_pause(f, PAUSE_SERVEUR_S, "serveur")
            elif cat == "modele":
                _oublier_modele(f)
                _mettre_en_pause(f, PAUSE_SERVEUR_S, "modele")
        if _core:
            _core.logger.warning("Mission multi-IA : %s en échec (%s).", f, cat)
        raise
    _succes(f, [])
    return rep


def _succes(f: str, echecs: list):
    precedent = _etat_vu["actif"]
    _etat_vu.update(actif=f, ok_t=time.time())
    if echecs:
        de, cat = echecs[0]
        journaliser(_nom(de), _nom(f), cat)
        if _core and hasattr(_core, "noter_bascule"):
            _core.noter_bascule(_nom(de), _nom(f), cat)
        _notifier_une_fois(f"bascule:{de}:{f}:{cat}",
                           f"{_nom(de)} {_RAISONS_COURTES.get(cat, 'ne répond pas')}, on continue avec {_nom(f)}.")
    elif precedent and precedent != f and precedent in ordre() and ordre().index(f) < ordre().index(precedent):
        journaliser(_nom(precedent), _nom(f), "retour")               # un service plus prioritaire est revenu : on le reprend


def _tout_en_pause(echecs: list, derniere) -> ToutEnPause:
    """Phrase claire + temps estimé avant que le premier service ne revienne."""
    connectes = [f for f in ordre() if connecte(f)]
    restants = [(_restant(f), f) for f in connectes if _restant(f)]
    if restants:
        attente = min(r for r, _ in restants)
        minutes = max(1, int(attente // 60) + (1 if attente % 60 else 0))
        hors_ligne = [c for _, c in echecs].count("reseau") >= 2
        if hors_ligne:
            msg, cat = "Pas de connexion internet pour l'instant : je réessaie dès qu'elle revient.", "reseau"
        else:
            msg = f"Toutes tes IA sont en pause, réessaie dans {minutes} minute{'s' if minutes > 1 else ''}."
            cat = "quota"
        e = ToutEnPause(attente, msg, cat)
    elif any(a_reconnecter(f) for f in connectes):
        e = ToutEnPause(0, "Tes IA ont besoin d'être reconnectées : ouvre « Mes IA » et clique sur Reconnecter.", "cle")
    elif derniere is not None:
        e = ToutEnPause(0, "Aucune IA n'a pu répondre à cette demande.", classer(derniere))
        e.status_code = int(getattr(derniere, "status_code", 0) or 0)
    else:
        e = ToutEnPause(0, "Aucune IA en ligne n'est connectée.", "autre")
    _notifier_une_fois("tout_en_pause", e.message_utilisateur, 60)
    return e


# ------------------------------------------------------------------ connexion d'un service (assistant et page « Mes IA »)
def detecter_9router() -> bool:
    if time.time() - _cache_9r["t"] < 30:
        return _cache_9r["ok"]
    try:
        ok = requests.get("http://127.0.0.1:20128/api/health", timeout=0.7).status_code == 200
    except requests.RequestException:
        ok = False
    _cache_9r.update(t=time.time(), ok=ok)
    return ok


def connecter(f: str, cle: str = "") -> dict:
    if f not in _four.FOURNISSEURS:
        return {"ok": False, "message": "Service inconnu."}
    cle = (cle or "").strip()
    if not cle and not _cle_facultative(f):
        return {"ok": False, "message": "Colle ta clé dans la case, puis valide."}
    if cle and _four.verifier_cle(f, cle):
        return {"ok": False, "message": _four.verifier_cle(f, cle)}
    try:
        modele = _choisir_modele(f, cle)
    except Exception as e:
        c = classer(e)
        if _four.est_abonnement(e) or _four.est_delai(e):
            return {"ok": False, "message": _four.expliquer(f, e)}
        if c == "cle":
            return {"ok": False, "message": "Cette clé est refusée : vérifie qu'elle est copiée en entier, sans espace."}
        if c == "reseau":
            return {"ok": False, "message": "Pas de connexion internet : réessaie quand elle est revenue."}
        return {"ok": False, "message": f"{_nom(f)} ne répond pas pour l'instant : réessaie dans une minute."}
    if cle:
        try:
            coffre_ecrire(f, cle)
        except CoffreIndisponible as e:
            return {"ok": False, "message": str(e)}
        except Exception:
            return {"ok": False, "message": "Impossible d'enregistrer la clé dans le coffre sécurisé. Aucune connexion n'a été activée."}
    connectes = dict(_cfg("passerelle_connectes", {}) or {})
    connectes[f] = True
    modeles = dict(_cfg("passerelle_modeles", {}) or {})
    modeles[f] = modele
    _core.CONFIG.update(passerelle_connectes=connectes, passerelle_modeles=modeles)
    _marquer_reconnecter(f, False)
    _pause.pop(f, None)
    _sauver()
    _au_journal("IA connectée", _nom(f))
    return {"ok": True, "message": f"{_nom(f)} est connecté."}


def _au_journal(libelle: str, detail: str, statut: str = "fait"):
    journal = getattr(_core, "_journal", None)
    if journal is not None:
        journal.noter(libelle, detail, statut)


def deconnecter(f: str) -> dict:
    """Déconnexion propre : la clé est effacée de ce PC et le service n'est plus utilisé ; si c'était l'IA principale,
    HAPPY revient au choix automatique. La clé reste valable chez le service : la page dit où la supprimer."""
    if f == "groq":
        _core.definir_cle_api("")
        if _groq_connecte():
            return {"ok": False, "message": "Groq reste connecté par la variable GROQ_API_KEY de ton PC : "
                                            "supprime cette variable, puis relance HAPPY."}
    elif f in _four.FOURNISSEURS:
        try:
            coffre_effacer(f)
        except Exception:
            _core.logger.exception("Mes IA : la clé de %s n'a pas pu être effacée.", f)
            return {"ok": False, "message": f"La clé de {_nom(f)} n'a pas pu être effacée. Réessaie."}
        for cle in ("passerelle_connectes", "passerelle_modeles", "passerelle_reconnecter"):
            d = dict(_cfg(cle, {}) or {})
            d.pop(f, None)
            _core.CONFIG[cle] = d
        _pause.pop(f, None)
    else:
        return {"ok": False, "message": "Service inconnu."}
    if str(_cfg("ia_principale", "") or "") == f:
        _core.CONFIG["ia_principale"] = ""
    _sauver()
    _core.logger.info("Mes IA : %s déconnecté, clé effacée de ce PC.", _nom_assist(f))
    _au_journal("IA déconnectée, clé effacée", _nom_assist(f))
    return {"ok": True, "message": f"{_nom_assist(f)} est déconnecté : sa clé est effacée de ce PC."}


def tester() -> dict:
    """Une vraie demande à travers toute la chaîne (Groq, passerelle, local) : dit qui a répondu."""
    if not _core.ia_disponible():
        return {"ok": False, "message": "Aucune IA n'est connectée pour l'instant : clique sur « Connecter »."}
    try:
        _, modele = _core.creer_completion(_core.MODELE_IA, [{"role": "user", "content": "Réponds juste : ok."}],
                                           max_tokens=16, description="Test de la passerelle")
    except ToutEnPause as e:
        return {"ok": False, "message": e.message_utilisateur}
    except Exception as e:
        return {"ok": False, "message": _core.message_erreur_ia(e).replace("Erreur IA : ", "")}
    if _four.est_secours(str(modele)):
        qui = nom_actif()
    elif str(modele).startswith("local:") or (getattr(_core, "_local", None) and _core._local.est_local(str(modele))):
        qui = "l'IA de ce PC"
    else:
        qui = "Groq"
    return {"ok": True, "message": f"C'est prêt : {qui} répond.", "qui": qui}


# ------------------------------------------------------------------ connexion assistée (« Tout connecter pour moi »)
GROQ_API = "https://api.groq.com/openai/v1"
GROQ_CLE_URL = "https://console.groq.com/keys"
ASSIST_DELAI_S = 300                       # attente maximale par service avant de passer au suivant
ASSIST_PAS_S = 0.7                         # fréquence de lecture du presse-papiers (seulement pendant l'assistant)
ASSIST_EXCLUS = ("9router", "cloudflare")  # 9router : pas de clé ; Cloudflare : demande aussi un Account ID, à saisir à la main
_GENERIQUE = r"[A-Za-z0-9._\-]{24,200}"
# Forme des clés quand le service en a une reconnaissable. Best effort : le test de connexion reste le juge final.
FORMES_CLE = {"groq": r"gsk_[A-Za-z0-9]{20,}", "gemini": r"AIza[0-9A-Za-z_\-]{30,}", "openrouter": r"sk-or-[A-Za-z0-9_\-]{20,}",
              "nvidia": r"nvapi-[A-Za-z0-9_\-]{20,}", "deepseek": r"sk-[0-9a-f]{32}"}
_assist = {"actif": False, "file": [], "courant": "", "debut": 0.0, "jeton": 0, "resultats": {}, "message": ""}


def _presse_dispo() -> bool:               # remplaçable dans les tests
    return os.name == "nt"


def _presse_lire() -> str:                 # remplaçable dans les tests
    try:
        import happy_selection
        return happy_selection._presse_lire() or ""
    except Exception:
        return ""


def _presse_vider():                       # remplaçable dans les tests
    try:
        import happy_selection
        happy_selection._presse_ecrire("")
    except Exception:
        pass


def _ouvrir_page(url: str):                # remplaçable dans les tests
    if url.startswith("https://"):
        webbrowser.open(url)


def _nom_assist(f: str) -> str:
    return "Groq" if f == "groq" else _nom(f)


def _url_assist(f: str) -> str:
    return GROQ_CLE_URL if f == "groq" else _four.FOURNISSEURS[f]["cle_url"]


def _groq_connecte() -> bool:
    return bool(getattr(_core, "client_ia", None))


def _deja_connecte(f: str) -> bool:
    return _groq_connecte() if f == "groq" else connecte(f)


def _services_assistables() -> list:
    return [f for f in ["groq"] + ordre() if f not in ASSIST_EXCLUS and f in (["groq"] + list(_four.FOURNISSEURS))]


def extraire_cle(f: str, texte: str) -> str:
    """La clé de `f` contenue dans le presse-papiers, ou « ». Un texte qui ressemble à la clé d'un AUTRE service,
    ou qui n'a pas la forme d'une clé (phrase, mot de passe court...), est ignoré : on n'envoie rien à personne."""
    t = (texte or "").strip().strip("\"'`")
    if not t or len(t) > 300 or re.search(r"\s", t):
        return ""
    for autre, forme in FORMES_CLE.items():
        if autre != f and re.fullmatch(forme, t):
            return ""
    return t if re.fullmatch(FORMES_CLE.get(f, _GENERIQUE), t) else ""


def _connecter_groq(cle: str) -> dict:
    try:
        r = requests.get(GROQ_API + "/models", headers={"Authorization": "Bearer " + cle}, timeout=10)
    except requests.RequestException:
        return {"ok": False, "message": "Pas de connexion internet : réessaie quand elle est revenue."}
    if r.status_code in (401, 403):
        return {"ok": False, "message": "Cette clé est refusée : vérifie qu'elle est copiée en entier."}
    if r.status_code >= 400:
        return {"ok": False, "message": "Groq ne répond pas pour l'instant : réessaie dans une minute."}
    _core.definir_cle_api(cle)
    _au_journal("IA connectée", "Groq")
    return {"ok": True, "message": "Groq est connecté."}


# ------------------------------------------------------------------ clé créée par HAPPY, dans sa propre fenêtre
def _creation_possible(f: str) -> bool:
    """Seulement un service dont les clés ont une forme reconnaissable : HAPPY ne prend jamais un autre texte de la page."""
    if f not in FORMES_CLE:
        return False
    import happy_cles_auto
    return happy_cles_auto.dispo()


def creation_etat(f: str) -> dict:
    import happy_connexion_auto
    return {"possible": _creation_possible(f), **happy_connexion_auto.etat("ia_" + f)}


def creer_cle(f: str) -> dict:
    """L'utilisateur vient de cliquer sur « HAPPY crée la clé » : la fenêtre s'ouvre sur la page de clés du service."""
    if f not in FORMES_CLE or f not in ["groq"] + list(_four.FOURNISSEURS):
        return {"ok": False, "message": "HAPPY ne sait pas créer la clé de ce service : colle-la toi-même."}
    import happy_connexion_auto
    return happy_connexion_auto.lancer(
        "ia_" + f, _nom_assist(f), _url_assist(f), FORMES_CLE[f],
        lambda cle: bool((_connecter_groq(cle) if f == "groq" else connecter(f, cle)).get("ok")),
        "Je n'ai pas réussi à créer la clé. Crée-la toi-même sur la page du service, puis colle-la ici.",
        "La clé créée a été refusée par le service. Réessaie, ou colle-la toi-même.", delai_s=600)


# ------------------------------------------------------------------ modèle de chaque service
def modeles_de(f: str) -> dict:
    if not _deja_connecte(f):
        return {"ok": False, "modeles": [], "message": "Connecte d'abord ce service."}
    try:
        liste = (_core.lister_modeles_groq() if f == "groq"
                 else _four.classer(f, _four.lister_modeles(f, coffre_lire(f) or "")))
    except Exception as e:
        return {"ok": False, "modeles": [], "message": _four.expliquer(f, e) if f != "groq" else "Groq ne donne pas sa liste pour l'instant."}
    return {"ok": True, "modeles": [str(m) for m in liste][:60]}


def choisir_modele(f: str, modele: str) -> dict:
    """Le modèle est essayé (outils compris) avant d'être gardé : HAPPY ne reste jamais sur un modèle qui ne marche pas."""
    modele = modele.strip()[:120]
    if not modele or not _deja_connecte(f):
        return {"ok": False, "message": "Choisis un modèle d'un service connecté."}
    if f == "groq":
        _core.choisir_modele_manuel(modele)
    else:
        outil = [{"type": "function", "function": {"name": "test", "description": "test",
                                                    "parameters": {"type": "object", "properties": {}}}}]
        try:
            _four.completion_vers(f, coffre_lire(f) or "", modele, [{"role": "user", "content": "Dis ok."}], max_tokens=32,
                                  tools=outil, tool_choice="auto")
        except Exception as e:
            if classer(e) != "quota":
                return {"ok": False, "message": f"Ce modèle ne convient pas à HAPPY, je garde l'ancien. {_four.expliquer(f, e)}"}
        _core.CONFIG["passerelle_modeles"] = {**(_cfg("passerelle_modeles", {}) or {}), f: modele}
        _sauver()
    _au_journal("Modèle d'IA changé", f"{_nom_assist(f)} : {modele}")
    return {"ok": True, "message": f"{_nom_assist(f)} répond maintenant avec {modele}."}


# ------------------------------------------------------------------ ce qui a été utilisé aujourd'hui
_usage_cache = {"t": 0.0, "v": {}}


def _usage_du_jour() -> dict:
    """{service: {appels, echecs, jetons}} depuis minuit, relu au plus toutes les 20 secondes."""
    if time.time() - _usage_cache["t"] > 20:
        import happy_compteur
        v = {}
        for d in happy_compteur._lire(happy_compteur._debut_jour(time.time())):
            u = v.setdefault(d.get("f", "?"), {"appels": 0, "echecs": 0, "jetons": 0})
            u["appels"] += 1
            u["echecs"] += 0 if d.get("ok") else 1
            u["jetons"] += int(d.get("je", 0) or 0) + int(d.get("js", 0) or 0)
        _usage_cache.update(t=time.time(), v=v)
    return _usage_cache["v"]


def _quota_groq() -> dict:
    import happy_compteur
    q = happy_compteur.quota_groq()
    return {"pourcent": q.get("jetons_jour_pourcent"), "restantes": q.get("requetes_restantes"), "limite": q.get("requetes_limite")}


def _avancer():
    """Passe au service suivant de la file (ouvre sa page) ou termine. Appelé verrou pris."""
    _assist["file"] = _assist["file"][1:]
    _assist["debut"] = time.time()
    if _assist["file"]:
        _assist["courant"] = _assist["file"][0]
        try:
            _ouvrir_page(_url_assist(_assist["courant"]))
        except Exception:
            pass
    else:
        _assist.update(actif=False, courant="")


def _boucle_assistant(jeton: int):
    vu = ""
    ouvert = False
    while True:
        with _verrou:
            if jeton != _assist["jeton"] or not _assist["actif"]:
                return
            f = _assist["courant"]
            if not ouvert:                                  # premier service : on ouvre sa page, on note ce qu'il y a déjà dans le presse-papiers
                ouvert = True
                vu = _presse_lire().strip()
                try:
                    _ouvrir_page(_url_assist(f))
                except Exception:
                    pass
            delai = time.time() - _assist["debut"] > ASSIST_DELAI_S
        texte = _presse_lire().strip()
        if texte and texte != vu:
            vu = texte
            cle = extraire_cle(f, texte)
            if cle:
                r = _connecter_groq(cle) if f == "groq" else connecter(f, cle)
                with _verrou:
                    if jeton != _assist["jeton"] or not _assist["actif"] or _assist["courant"] != f:
                        return
                    if r.get("ok"):
                        _presse_vider()                     # la clé ne reste pas dans le presse-papiers
                        vu = ""
                        _assist["resultats"][f] = "ok"
                        _assist["message"] = r.get("message", "")
                        _avancer()
                        if _assist["actif"]:
                            vu = _presse_lire().strip()
                        continue
                    _assist["message"] = r.get("message", "Cette clé n'a pas marché.")
        elif delai:
            with _verrou:
                if jeton == _assist["jeton"] and _assist["actif"] and _assist["courant"] == f:
                    _assist["resultats"][f] = "delai"
                    _assist["message"] = f"{_nom_assist(f)} : je n'ai rien reçu, on passe au suivant."
                    _avancer()
                    vu = _presse_lire().strip()
        time.sleep(ASSIST_PAS_S)


def assistant_demarrer(services=None, autorise: bool = False) -> dict:
    """Lance l'assistant. SANS l'autorisation explicite de l'utilisateur (case validée dans l'interface), rien ne démarre."""
    if autorise is not True:
        return {"ok": False, "message": "J'ai besoin de ton autorisation pour regarder le presse-papiers pendant la connexion."}
    if not _presse_dispo():
        return {"ok": False, "message": "La connexion assistée fonctionne sous Windows. Ici, colle tes clés une par une."}
    possibles = _services_assistables()
    voulus = [f for f in (services if isinstance(services, list) else possibles) if f in possibles]
    file = [f for f in voulus if not _deja_connecte(f)]
    if not file:
        return {"ok": False, "message": "Tout est déjà connecté."}
    with _verrou:
        _assist.update(actif=True, file=file, courant=file[0], debut=time.time(), jeton=_assist["jeton"] + 1,
                       resultats={}, message="")
        jeton = _assist["jeton"]
    threading.Thread(target=_boucle_assistant, args=(jeton,), daemon=True, name="passerelle-assistant").start()
    return {"ok": True, "total": len(file)}


def assistant_passer() -> dict:
    with _verrou:
        if _assist["actif"] and _assist["courant"]:
            _assist["resultats"][_assist["courant"]] = "passe"
            _assist["message"] = ""
            _avancer()
    return {"ok": True}


def assistant_arreter() -> dict:
    with _verrou:
        _assist.update(actif=False, courant="", jeton=_assist["jeton"] + 1)
    return {"ok": True}


def assistant_etat() -> dict:
    with _verrou:
        a = dict(_assist, resultats=dict(_assist["resultats"]), file=list(_assist["file"]))
    f = a["courant"] if a["actif"] else ""
    fait = a["resultats"]
    total = len(fait) + len(a["file"])
    return {"dispo": _presse_dispo(), "actif": bool(a["actif"]), "courant": f, "courant_nom": _nom_assist(f) if f else "",
            "cle_url": _url_assist(f) if f else "", "position": len(fait) + 1 if f else len(fait), "total": total,
            "restant_s": max(0, int(ASSIST_DELAI_S - (time.time() - a["debut"]))) if f else 0, "message": a["message"],
            "resultats": [{"id": k, "nom": _nom_assist(k), "etat": v} for k, v in fait.items()],
            "a_connecter": [_nom_assist(x) for x in _services_assistables() if not _deja_connecte(x)]}


# ------------------------------------------------------------------ état pour l'interface
def _ligne(f: str) -> dict:
    info = _four.FOURNISSEURS[f]
    r = _restant(f)
    if not connecte(f):
        etat = "absent"
    elif a_reconnecter(f):
        etat = "reconnecter"
    elif r:
        etat = "pause"
    else:
        etat = "ok"
    return {"id": f, "nom": info["nom"], "etat": etat, "restant_s": int(r), "recommande": f in RECOMMANDES,
            "avance": f == "9router", "cle_url": info["cle_url"], "aide": info["aide"],
            "cle_facultative": _cle_facultative(f), "modele": (_cfg("passerelle_modeles", {}) or {}).get(f, "")}


def etat() -> dict:
    lignes = [_ligne(f) for f in ordre() if f != "9router" or detecter_9router() or connecte("9router")]
    groq_cle = bool(getattr(_core, "client_ia", None))
    groq_pause = bool(groq_cle and getattr(_core, "groq_sature", lambda: False)())
    groq_restant = max(0, int(float(getattr(_core, "_GROQ_SATURE_JUSQUA", 0) or 0) - time.time())) if groq_pause else 0
    groq = {"id": "groq", "nom": "Groq", "etat": ("pause" if groq_pause else "ok") if groq_cle else "absent",
            "restant_s": groq_restant, "recommande": True, "avance": False,
            "cle_url": "https://console.groq.com/keys", "aide": "Le plus rapide. Compte gratuit, puis « Create API Key ».",
            "modele": str(getattr(_core, "MODELE_IA", "") or "") if groq_cle else ""}
    loc = getattr(_core, "_local", None)
    try:
        local_pret = bool(loc is not None and loc.disponible())
    except Exception:
        local_pret = False
    # Qui répond si on envoie une demande maintenant ? (l'IA principale choisie dans Réglages, sinon Groq, puis la liste, puis le PC)
    try:
        choisie = str(_core.ia_principale() or "") if _core is not None else ""
    except Exception:
        choisie = ""
    # Le choix peut venir de la passerelle OU de l'ancien réglage « cerveau de secours » (Gemini enregistré avant la 7.1) :
    # dans les deux cas c'est bien lui qui répond, donc c'est lui qu'on affiche.
    ancien_pret = bool(choisie and choisie == _four.fournisseur() and _four._pret_ancien())
    if choisie and (choisie in utilisables() or ancien_pret):
        actif = _nom(choisie)                                    # le choix de l'utilisateur passe devant Groq
    elif groq["etat"] == "ok":
        actif = "Groq"
    elif utilisables():
        actif = _nom(utilisables()[0])
    elif local_pret:
        actif = "l'IA de ce PC"
    else:
        actif = ""
    tous = [groq] + lignes
    usage = _usage_du_jour()
    for l in tous:
        l["creation"] = creation_etat(l["id"])
        if l["etat"] != "absent":
            l["aujourdhui"] = usage.get(l["id"], {"appels": 0, "echecs": 0, "jetons": 0})
            l["premier"] = l["id"] == (choisie or "groq")
    if groq_cle:
        groq["quota"] = _quota_groq()
    connectes = [l for l in tous if l["etat"] != "absent"]
    premier = next((l for l in connectes if l.get("id") == choisie), None) if choisie else None
    premier = premier or (connectes[0] if connectes else None)
    if not actif:
        pastille = "rouge"
    elif actif == "l'IA de ce PC" or any(l["etat"] in ("pause", "reconnecter") for l in connectes) \
            or (premier is not None and actif != premier["nom"] and not (ancien_pret and actif == _nom(choisie))):
        pastille = "orange"
    else:
        pastille = "vert"
    return {"fournisseurs": lignes, "groq": groq, "actif": actif, "pastille": pastille,
            "ordre": ordre(), "coffre": type_coffre(), "pret": pret(), "journal": journal(15),
            "local": {"pret": local_pret},
            "pause_quota_s": int(_cfg("passerelle_pause_quota_s", PAUSE_QUOTA_DEFAUT_S) or PAUSE_QUOTA_DEFAUT_S),
            "neuf_routeur": detecter_9router(), "assistant": assistant_etat()}


def regler(cle: str, valeur=None) -> dict:
    if cle == "connecter":
        v = valeur if isinstance(valeur, dict) else {}
        return connecter(str(v.get("fournisseur", "")), str(v.get("cle", "")))
    if cle == "deconnecter":
        return deconnecter(str(valeur or ""))
    if cle == "reprendre":
        _pause.pop(str(valeur or ""), None)
        return {"ok": True}
    if cle == "tester":
        return tester()
    if cle == "creer_cle":
        return creer_cle(str(valeur or ""))
    if cle == "modeles":
        return modeles_de(str(valeur or ""))
    if cle == "modele":
        v = valeur if isinstance(valeur, dict) else {}
        return choisir_modele(str(v.get("fournisseur", "")), str(v.get("modele", "")))
    if cle == "assistant_demarrer":
        v = valeur if isinstance(valeur, dict) else {}
        return assistant_demarrer(v.get("services"), v.get("autorise") is True)
    if cle == "assistant_passer":
        return assistant_passer()
    if cle == "assistant_arreter":
        return assistant_arreter()
    if cle == "ordre" and isinstance(valeur, list):
        _core.CONFIG["passerelle_ordre"] = [f for f in valeur if f in _four.FOURNISSEURS]
        _sauver()
        return {"ok": True}
    if cle == "pause_quota_s":
        try:
            _core.CONFIG["passerelle_pause_quota_s"] = max(60, min(PAUSE_MAX_S, int(valeur)))
        except (TypeError, ValueError):
            return {"ok": False, "message": "Durée invalide."}
        _sauver()
        return {"ok": True}
    return {"ok": False, "message": "Action inconnue."}


def enregistrer(core):
    global _core
    _core = core
    for cle, val in (("passerelle_ordre", list(ORDRE_DEFAUT)), ("passerelle_connectes", {}), ("passerelle_modeles", {}),
                     ("passerelle_reconnecter", {}), ("passerelle_pause_quota_s", PAUSE_QUOTA_DEFAUT_S),
                     ("passerelle_local_en_dernier", True)):
        core.CONFIG.setdefault(cle, val)
    _four.PASSERELLE = sys.modules[__name__]
    try:
        for disparu in ("cerebras", "qwen"):
            _retirer_service_disparu(disparu)
        coffre_migrer_anciennes_entrees()
        _migrer_ancien_secours()
    except Exception:
        logging.getLogger(__name__).exception("Reprise de l'ancien cerveau de secours impossible (sans gravité).")


def _retirer_service_disparu(f: str):
    """Service retiré de HAPPY (Cerebras demande maintenant une carte bancaire) : on efface sa clé et sa trace, sans rien casser."""
    if f in _four.FOURNISSEURS:
        return
    if f in (_cfg("passerelle_connectes", {}) or {}):
        try:
            coffre_effacer(f)
        except Exception:
            pass
        for cle in ("passerelle_connectes", "passerelle_modeles", "passerelle_reconnecter"):
            d = dict(_cfg(cle, {}) or {}); d.pop(f, None); _core.CONFIG[cle] = d
    if str(_cfg("ia_principale", "") or "") == f:
        _core.CONFIG["ia_principale"] = ""
    _core.CONFIG["passerelle_ordre"] = [x for x in (_cfg("passerelle_ordre", []) or []) if x != f]
    _sauver()


def _migrer_ancien_secours():
    """Le réglage « cerveau de secours » n'existe plus : « Mes IA » le remplace. Si quelqu'un l'avait rempli,
    sa clé passe dans « Mes IA » (rien à ressaisir), puis l'ancien réglage est vidé. La clé a déjà été testée."""
    f = str(_cfg("secours_fournisseur", "") or "")
    cle = str(_cfg("secours_cle", "") or "").strip()
    if not f and not cle:
        return
    if f in _four.FOURNISSEURS and cle:
        modele = str(_cfg("secours_modele", "") or "")
        if not connecte(f):
            try:
                coffre_ecrire(f, cle)
            except Exception:
                # Ne pas effacer l'ancien réglage tant que la migration sécurisée a échoué.
                return
            connectes = dict(_cfg("passerelle_connectes", {}) or {}); connectes[f] = True
            modeles = dict(_cfg("passerelle_modeles", {}) or {})
            if modele:
                modeles[f] = modele
            _core.CONFIG.update(passerelle_connectes=connectes, passerelle_modeles=modeles)
        if f == "openrouter" and not str(_cfg("applis_openrouter_cle", "") or "").strip():
            _core.CONFIG["applis_openrouter_cle"] = cle           # « Applis » utilisait déjà cette clé : on la lui garde
    _core.CONFIG.update(secours_fournisseur="", secours_cle="", secours_modele="", secours_actif=True)
    _sauver()
