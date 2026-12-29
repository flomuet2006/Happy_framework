"""
H.A.P.P.Y. -- Appels à l'IA : modèles, bascule entre services, économie de jetons
================================================================================
Extrait de happy.py (9.6, découpage). Le code lit et modifie l'état de HAPPY par « _core » (le module
happy) : un réglage, un remplacement fait par un autre module ou par un test vaut donc ici aussi.
happy.py réimporte chaque fonction : « happy.nom » et « core.nom » restent valables.
"""
import sys
import json
import math
import os
import re
import threading
import time

import happy_compteur

_core = sys.modules.get("happy") or sys.modules["__main__"]


def _creer_client_ia(cle):
    # Le client HTTP lit au passage les en-têtes de limite de Groq (quota restant, Réglages › Coûts et qualité).
    http = happy_compteur.client_http_groq()
    if http is not None:
        try:
            return _core.Groq(api_key=cle, timeout=_core.DELAI_IA_SECONDES, max_retries=0, http_client=http)
        except TypeError:
            pass
    return _core.Groq(api_key=cle, timeout=_core.DELAI_IA_SECONDES, max_retries=0)


def definir_cle_api(cle: str) -> bool:
    """Enregistre une nouvelle clé API Groq (au coffre) et
    réinitialise immédiatement le client IA — aucun redémarrage de
    l'application n'est nécessaire. Retourne True si l'IA est
    disponible après l'opération."""
    pass
    cle = (cle or "").strip()
    _core.CONFIG["cle_api_groq"] = cle
    _core.sauvegarder_config()
    _core.CLE_API = cle or os.environ.get("GROQ_API_KEY")
    if vars(_core).get("_passerelle") is not None:
        _core._passerelle.oublier_echecs("groq")          # nouvelle clé : on la réessaie tout de suite
    if _core.IA_DISPONIBLE and _core.CLE_API:
        try:
            _core.client_ia = _core._creer_client_ia(_core.CLE_API)
        except Exception:
            _core.logger.exception("Échec d'initialisation du client IA avec la nouvelle clé.")
            _core.client_ia = None
    else:
        _core.client_ia = None
    return _core.client_ia is not None


def lister_modeles_groq() -> list:
    """Interroge Groq et renvoie les modèles de CHAT actifs, du plus
    récent au plus ancien (on écarte audio, modération, embeddings)."""
    if not _core.client_ia:
        raise RuntimeError("Aucune clé API Groq active.")
    modeles = []
    for m in _core.client_ia.models.list().data:
        mid = getattr(m, "id", "")
        if not mid or any(mot in mid.lower() for mot in _core._MOTS_NON_CHAT):
            continue
        if getattr(m, "active", True) is False:
            continue
        modeles.append((getattr(m, "created", 0) or 0, mid))
    modeles.sort(reverse=True)
    liste = [mid for _, mid in modeles]
    _core._REMPLACEMENT["liste"] = (time.time(), liste)
    return liste


def _decomposer_modele(nom: str):
    """'qwen/qwen3.6-27b' -> ('qwen/qwen#-27b', (3, 6, 0)). Le numéro de version est le premier nombre
    collé au nom (qwen3, qwen3.6, llama-3.3, kimi-k2) qui n'est PAS une taille (27b, 120b) ; une date
    finale (-0905, -20251201) compte comme sous-version. Sans numéro, on ne sait pas comparer -> (nom, None)."""
    prefixe, _, court = nom.rpartition("/")
    prefixe = prefixe + "/" if prefixe else ""
    date = 0
    d = re.search(r"-(\d{4}|\d{8})$", court)
    if d:
        date, court = int(d.group(1)), court[:d.start()]
    court += "-@"                              # (même famille, avec ou sans date)
    m = None
    for c in re.finditer(r"(?<=[a-z\-])\d+(?:\.\d+)*(?![\d.]*[bm]\b)(?![\d.]*[bm]-)", court.lower()):
        m = c
        break
    if not m:
        return nom, None
    version = tuple(int(x) for x in m.group().split("."))
    version = version + (0,) * (3 - len(version)) + (date,)
    return prefixe + court[:m.start()] + "#" + court[m.end():], version


def modele_plus_recent(courant: str, disponibles: list):
    """Cherche dans `disponibles` une version plus récente de la MÊME
    famille/taille que `courant` (ex: qwen3.6-27b -> qwen3.7-27b).
    Renvoie son nom, ou None."""
    famille, version = _core._decomposer_modele(courant)
    if version is None:
        return None
    meilleur, meilleure_version = None, version
    for mid in disponibles:
        f, v = _core._decomposer_modele(mid)
        if f == famille and v and v > meilleure_version:
            meilleur, meilleure_version = mid, v
    return meilleur


def tester_modele(nom: str):
    """Appel minimal AVEC outils (Happy en dépend) pour vérifier que le
    modèle répond et gère les fonctions. Relève une exception sinon."""
    outil_test = [{"type": "function", "function": {
        "name": "test", "description": "test",
        "parameters": {"type": "object", "properties": {}}}}]
    _core.client_ia.chat.completions.create(
        model=nom, max_tokens=16, tools=outil_test, tool_choice="auto",
        messages=[{"role": "user", "content": "Dis ok."}],
    )


def retrait_definitif(e) -> bool:
    """Le modèle n'existe plus chez Groq (et pas une panne passagère)."""
    msg = str(e).lower()
    return _core._statut_http(e) == 404 or "decommission" in msg or "model_not_found" in msg or \
        ("model" in msg and ("does not exist" in msg or "no longer supported" in msg))


def classer_remplacants(retire: str, disponibles: list) -> list:
    """Les remplaçants possibles, du meilleur au moins bon : d'abord une version plus récente de la MÊME
    famille (qwen3.6-27b -> qwen3.8-27b), puis la même famille quelle que soit la taille, puis la liste de
    préférences, puis les autres (du plus récent au plus ancien)."""
    dispo = [m for m in disponibles if m != retire and not any(x in m.lower() for x in _core._MOTS_PAS_CONVERSATION)]
    ordre = []
    plus_recent = _core.modele_plus_recent(retire, dispo)
    if plus_recent:
        ordre.append(plus_recent)
    famille = re.match(r"^([^/]+/[a-z\-]*?)(?=\d)", retire.lower())
    if famille:
        meme = sorted((m for m in dispo if m.lower().startswith(famille.group(1))),
                      key=lambda m: _core._decomposer_modele(m)[1] or (), reverse=True)
        ordre += [m for m in meme if m not in ordre]
    for motif in _core.PREFERENCES_MODELES:
        ordre += [m for m in dispo if re.search(motif, m.lower()) and m not in ordre]
    ordre += [m for m in dispo if m not in ordre]
    return ordre


def remplacer_modele_retire(retire: str, raison: str = "") -> str:
    """Trouve, teste et adopte un remplaçant pour `retire`. Renvoie son nom ("" si aucun)."""
    if _core._REMPLACEMENT["en_cours"] or not _core.client_ia:
        return ""
    _core._REMPLACEMENT["en_cours"] = True
    try:
        try:
            disponibles = _core.lister_modeles_groq()
        except Exception:
            _core.logger.exception("Liste des modèles Groq indisponible.")
            return ""
        if retire in disponibles and not raison:
            return ""                                        # (il est toujours là)
        for candidat in _core.classer_remplacants(retire, disponibles)[:6]:
            try:
                _core.tester_modele(candidat)
            except Exception as e:
                _core.logger.info("Remplaçant %s écarté : %s", candidat, str(e)[:160])
                continue
            ancien = _core.MODELE_IA
            if ancien == retire:
                _core.definir_modele_ia(candidat)
            if (_core.CONFIG.get("modele_secours") or "").strip() == retire:
                _core.CONFIG["modele_secours"] = ""
                _core.sauvegarder_config()
            _core._REMPLACEMENT["faits"][retire] = candidat
            texte = (f"Groq a retiré le modèle {retire}. Je suis passé tout seul sur {candidat} "
                     "(testé, outils compris) : tout fonctionne. Tu peux en choisir un autre dans Mes IA.")
            _core.logger.warning(texte)
            _core.notifier(texte, "info")
            try:
                _core.pousser_alerte("🧠 " + texte)
            except Exception:
                pass
            return candidat
        _core.notifier(f"Groq a retiré le modèle {retire} et aucun remplaçant n'a passé le test. "
                 "Choisis un modèle dans Mes IA.", "alerte")
        return ""
    finally:
        _core._REMPLACEMENT["en_cours"] = False


def controler_modele(force: bool = False):
    """Au premier appel puis toutes les 12 h : le modèle choisi existe-t-il toujours chez Groq ?
    (en arrière-plan : il est remplacé AVANT qu'une question tombe sur un modèle mort)."""
    if not _core.client_ia or (not force and time.time() - _core._REMPLACEMENT["dernier_controle"] < _core.CONTROLE_MODELE_S):
        return
    _core._REMPLACEMENT["dernier_controle"] = time.time()
    modele = _core.MODELE_IA
    loc = vars(_core).get("_local")
    if loc is not None and loc.est_local(modele):
        return

    def verifier():
        try:
            disponibles = _core.lister_modeles_groq()
            if modele not in disponibles:
                _core.remplacer_modele_retire(modele, "absent de la liste de Groq")
            else:
                _core.monter_de_version(modele, disponibles)
        except Exception:
            _core.logger.exception("Contrôle du modèle Groq impossible.")
        try:
            if _core.secours_pret():
                _core._secours.maj_modele()                       # le modèle de secours existe-t-il toujours ?
        except Exception:
            _core.logger.exception("Contrôle du modèle de secours impossible.")
    threading.Thread(target=verifier, daemon=True, name="jarvis-controle-modele").start()


# ------------------------------------------------------------
# NOUVELLE VERSION DU MODÈLE CHEZ GROQ : passage automatique (5.12.3)
# ------------------------------------------------------------
# Dès que Groq publie une version plus récente de la MÊME famille et de la MÊME taille (qwen3.8-27b ->
# qwen3.9-27b, kimi-k2-instruct -> kimi-k2-instruct-0905), HAPPY la TESTE (outils compris) et passe
# dessus, avant même que l'ancienne soit retirée. Désactivable (Mes IA). Si tu choisis toi-même
# une version plus ancienne alors qu'une plus récente existe, ton choix est respecté (épinglé).
def maj_auto_active() -> bool:
    return bool(_core.CONFIG.get("modele_maj_auto", True))


def monter_de_version(modele: str = "", disponibles=None) -> str:
    """Passe sur une version plus récente du modèle si elle existe et passe le test. Renvoie son nom ("" sinon)."""
    modele = modele or _core.MODELE_IA
    if not _core.client_ia or not _core.maj_auto_active() or _core._REMPLACEMENT["en_cours"]:
        return ""
    if modele != _core.MODELE_IA or (_core.CONFIG.get("modele_epingle") or "") == modele:
        return ""
    if disponibles is None:
        disponibles = _core.lister_modeles_groq()
    dispo = [m for m in disponibles if m not in _core._REMPLACEMENT.setdefault("refuses", set())]
    nouveau = _core.modele_plus_recent(modele, dispo)
    if not nouveau:
        return ""
    _core._REMPLACEMENT["en_cours"] = True
    try:
        try:
            _core.tester_modele(nouveau)
        except Exception as e:
            _core._REMPLACEMENT["refuses"].add(nouveau)          # (réessayé au prochain démarrage)
            _core.logger.info("Nouvelle version %s pas encore utilisable : %s", nouveau, str(e)[:160])
            return ""
        if _core.MODELE_IA != modele:                             # (changé entre-temps à la main)
            return ""
        _core.definir_modele_ia(nouveau)
        _core.CONFIG["modele_precedent"] = modele
        _core.sauvegarder_config()
        texte = (f"Groq a sorti une nouvelle version de ton modèle : je suis passé de {modele} à {nouveau} "
                 "(testée, outils compris). Pour revenir en arrière : Mes IA.")
        _core.logger.warning(texte)
        _core.notifier(texte, "info")
        try:
            _core.pousser_alerte("🧠 " + texte)
        except Exception:
            pass
        return nouveau
    finally:
        _core._REMPLACEMENT["en_cours"] = False


def choisir_modele_manuel(nom: str):
    """Choix fait par toi dans Réglages : si tu prends une version plus ancienne alors qu'une plus récente
    est proposée, HAPPY ne la remplace pas tout seul (épinglée) ; sinon, la mise à jour auto continue."""
    cache = _core._REMPLACEMENT.get("liste")
    plus_recente = _core.modele_plus_recent(nom, cache[1]) if cache else None
    _core.CONFIG["modele_epingle"] = nom if plus_recente else ""
    _core.definir_modele_ia(nom)


def regler_maj_auto(actif: bool):
    _core.CONFIG["modele_maj_auto"] = bool(actif)
    if actif:
        _core.CONFIG["modele_epingle"] = ""
    _core.sauvegarder_config()
    if actif:
        _core.controler_modele(force=True)


def secours_dynamiques(limite: int = 3) -> list:
    """Secours choisis dans la VRAIE liste de Groq (gardée 12 h), au lieu d'une liste écrite en dur."""
    cache = _core._REMPLACEMENT.get("liste")
    if not cache or time.time() - cache[0] > _core.CONTROLE_MODELE_S:
        return []
    return [m for m in _core.classer_remplacants(_core.MODELE_IA, cache[1]) if not _core._modele_indisponible(m)][:limite]


def definir_modele_ia(nom: str):
    """Applique le modèle immédiatement (sans redémarrage) et le
    mémorise dans config.json. À appeler seulement après tester_modele."""
    pass
    _core.MODELE_IA = nom
    _core.CONFIG["modele_ia"] = nom
    _core.sauvegarder_config()
    _core.logger.info("Modèle IA changé : %s", nom)


def nouvel_id() -> str:
    """7.0.1 : identifiant unique (millisecondes en hexadécimal, comme avant). Deux éléments créés dans la même
    milliseconde (deux règles de vigie, deux consignes coup sur coup) recevaient le MÊME identifiant."""
    with _core._verrou_id:
        t = max(int(time.time() * 1000), _core._ID["dernier"] + 1)
        _core._ID["dernier"] = t
        return "%x" % t


def notifier(message: str, type_: str = "alerte"):
    """Affiche un toast dans la GUI si elle est branchée (thread-safe via
    signal Qt côté GUI), sinon se contente du journal."""
    _core.logger.info("Notification : %s", message)
    message = _core._dans_ma_langue(message)
    if _core.toast_callback:
        try:
            _core.toast_callback(message, type_)
        except Exception:
            _core.logger.exception("Notification GUI impossible.")


def _statut_http(e) -> int:
    statut = getattr(e, "status_code", None)
    if statut is None:
        statut = getattr(getattr(e, "response", None), "status_code", None)
    try:
        return int(statut) if statut is not None else 0
    except (TypeError, ValueError):
        return 0


def classer_erreur_ia(e) -> str:
    """Range une exception Groq dans une catégorie compréhensible :
    'cle', 'quota', 'modele', 'serveur', 'reseau', 'contexte', 'requete'
    ou 'autre'."""
    if getattr(e, "categorie", None):            # erreur du moteur local (happy_local.ErreurLocale)
        return e.categorie
    nom = type(e).__name__.lower()
    msg = str(e).lower()
    statut = _core._statut_http(e)
    if statut in (401, 403) or "authentication" in nom or "invalid api key" in msg:
        return "cle"
    if statut == 413 or "context_length" in msg or "maximum context" in msg \
            or "request too large" in msg or "too many tokens" in msg:
        return "contexte"
    if statut == 429 or "ratelimit" in nom or "rate limit" in msg:
        return "quota"
    if statut == 404 or "decommission" in msg or "model_not_found" in msg \
            or ("model" in msg and "does not exist" in msg):
        return "modele"
    if statut >= 500:
        return "serveur"
    if "timeout" in nom or "connection" in nom:
        return "reseau"
    if statut == 400:
        return "requete"
    return "autre"


def _attente_lisible(secondes: float) -> str:
    """« 9 s », « 4 min », « 1 h 12 min » : jamais moins que l'attente donnée, à la minute près."""
    if secondes < 60:
        return f"{max(1, math.ceil(secondes))} s"
    minutes = math.ceil(secondes / 60) if secondes < 3600 else round(secondes / 60)
    heures, minutes = divmod(minutes, 60)
    return " ".join(x for x in (f"{heures} h" if heures else "", f"{minutes} min" if minutes else "") if x)


def message_erreur_ia(e) -> str:
    """Message d'erreur lisible (commence par « Erreur » : la GUI en fait
    un toast rouge automatiquement)."""
    if getattr(e, "message_utilisateur", None):          # 7.1 : phrase déjà prête (« Toutes tes IA sont en pause… »)
        return str(e.message_utilisateur)
    categorie = _core.classer_erreur_ia(e)
    detail = _core.MESSAGES_ERREUR_IA.get(categorie)
    if categorie == "quota":
        attente = getattr(e, "attente_ia", 0) or _core._attente_quota(e)
        if attente:
            detail = f"quota Groq atteint. Réessaie dans {_attente_lisible(attente)} ou choisis un autre modèle dans Réglages."
    if not detail:
        return f"Erreur lors de l'appel à l'IA : {e}"
    # on précise QUEL modèle a échoué : « modèle indisponible » sans nom
    # laissait croire à tort que le modèle choisi était en cause
    modele = getattr(e, "modele_jarvis", "")
    if modele and categorie in ("modele", "quota", "serveur"):
        detail = f"{detail} (modèle : {modele})"
    return f"Erreur IA : {detail}"


_REFLEXION_JETONS = 600       # GPT-OSS réfléchit avant de répondre, et ses pensées comptent dans max_tokens


def _reglages_du_modele(modele, optionnels, params) -> tuple:
    """Les réglages que ce modèle accepte. GPT-OSS ne sait pas ne pas réfléchir (« none » est refusé : low, medium ou high) et
    n'a pas de « reasoning_format » ; une réponse courte reçoit de la place en plus, sinon la réflexion la coupe."""
    if "gpt-oss" not in str(modele).lower():
        return dict(optionnels or {}), params
    options = {k: v for k, v in (optionnels or {}).items() if k != "reasoning_format"}
    if options.get("reasoning_effort") == "none":
        options["reasoning_effort"] = "low"
    if 0 < (params.get("max_tokens") or 0) < 1500:
        params = {**params, "max_tokens": params["max_tokens"] + _REFLEXION_JETONS}
    return options, params


def _creer_avec_options(modele, messages, optionnels, description, **params):
    """Un appel sur UN modèle : retire définitivement les paramètres
    optionnels qu'il refuse, et ne réessaie que les pannes passagères."""
    refuses = _core._PARAMS_REFUSES.setdefault(modele, set())
    options, params = _reglages_du_modele(modele, optionnels, params)
    options = {k: v for k, v in options.items() if k not in refuses}

    def _essai():
        debut = time.time()
        try:
            reponse = _essai_brut()
        except Exception as e:
            happy_compteur.echec("groq", modele, debut, e, description)
            raise
        return happy_compteur.reussite("groq", modele, debut, reponse, messages, params.get("tools"),
                                       description, flux=bool(params.get("stream")))

    def _essai_brut():
        try:
            return _core.client_ia.chat.completions.create(
                model=modele, messages=messages, **options, **params)
        except Exception as e:
            msg = str(e).lower()
            rejetes = [k for k in options if k.lower() in msg
                       or k.split("_")[0].lower() in msg]
            if rejetes and _core.classer_erreur_ia(e) in ("requete", "autre"):
                refuses.update(rejetes)
                for k in rejetes:
                    options.pop(k, None)
                _core.logger.info("Paramètres %s refusés par %s : retirés.", rejetes, modele)
                return _core.client_ia.chat.completions.create(
                    model=modele, messages=messages, **options, **params)
            raise

    return _core._appel_avec_retries(
        _essai, tentatives=2, delai_initial=1.0, description=description,
        reessayer_si=lambda e: _core.classer_erreur_ia(e) in ("reseau", "serveur"),
    )


def _modele_indisponible(modele: str) -> bool:
    t = _core._INDISPONIBLES.get(modele)
    return t is not None and (time.monotonic() - t) < _core.DUREE_INDISPONIBLE_S


def _attente_quota(e) -> float:
    """Délai conseillé par Groq (« try again in 17.3s », « 1m3.2s », « 250ms »),
    en secondes ; 0 si absent."""
    # « 17.3s », « 1m3.2s », « 250ms », et pour la limite JOURNALIÈRE : « 7h12m3.5s », « 2h »
    m = re.search(r"try again in\s*(?:(\d+)h)?\s*(?:(\d+)m(?!s))?\s*(?:([\d.]+)\s*(ms|s))?", str(e))
    if not m or not any(m.groups()):
        return 0.0
    try:
        v = float(m.group(3) or 0) / (1000.0 if m.group(4) == "ms" else 1.0)
        return v + 60.0 * int(m.group(2) or 0) + 3600.0 * int(m.group(1) or 0)
    except ValueError:
        return 0.0


def _candidats_modeles(modele: str, secours: bool) -> list:
    """Modèle choisi, puis le secours de Réglages, puis les secours
    automatiques (3 au plus). Un modèle vu introuvable passe en dernier."""
    liste = [modele]
    if secours:
        for m in [(_core.CONFIG.get("modele_secours") or "").strip(), *_core.secours_dynamiques(), *_core.MODELES_SECOURS_AUTO]:
            if m and m not in liste:
                liste.append(m)
    liste = liste[:4]
    liste.sort(key=_core._modele_indisponible)          # tri stable : disponibles d'abord
    return liste[:3]


def _module_local():
    return vars(_core).get("_local")


def _groq_de_cote() -> bool:
    pg = vars(_core).get("_passerelle")
    return bool(pg is not None and pg._restant("groq"))


def groq_sature() -> bool:
    """Groq vient de renvoyer une limite de débit : le routeur préfère le local un moment."""
    return time.time() < _core._GROQ_SATURE_JUSQUA


def _signaler_une_fois(cle: str, message: str, delai_s: float = 600):
    if time.time() - _core._SIGNALES.get(cle, 0) > delai_s:
        _core._SIGNALES[cle] = time.time()
        _core.notifier(message, "info")


def _module_secours():
    return vars(_core).get("_secours")


def services_principaux() -> list:
    """Services en ligne (autres que Groq) que l'on peut choisir comme IA principale : ceux de la passerelle
    qui sont connectés, plus l'ancien « cerveau de secours » s'il est prêt. [(identifiant, nom)]"""
    sec = _core._module_secours()
    if sec is None:
        return []
    sortie = []
    pg = getattr(sec, "PASSERELLE", None)
    try:
        if pg is not None:
            for f in pg.ordre():
                if f != "9router" and pg.connecte(f) and not pg.a_reconnecter(f):
                    sortie.append((f, sec.FOURNISSEURS[f]["nom"]))
        f = sec.fournisseur()
        if f and sec._pret_ancien() and f not in [x[0] for x in sortie]:
            sortie.append((f, sec.FOURNISSEURS[f]["nom"]))
    except Exception:
        _core.logger.exception("Liste des IA principales impossible.")
    return sortie


def ia_principale() -> str:
    """Identifiant du service choisi comme IA principale (« gemini »...), ou \"\" = Groq (par défaut).
    Si le service choisi n'est plus connecté, on revient sur Groq sans rien casser."""
    choix = str(_core.CONFIG.get("ia_principale") or "")
    return choix if choix and choix in [f for f, _ in _core.services_principaux()] else ""


def choix_ia_principale() -> list:
    """Tous les choix proposés : [identifiant, nom, connecté, lien pour obtenir la clé]. Groq d'abord."""
    sec = _core._module_secours()
    connectes = [f for f, _ in _core.services_principaux()]
    sortie = [["groq", "Groq", True, ""]]
    if sec is not None:
        for f, info in sec.FOURNISSEURS.items():
            if not info.get("passerelle_seulement"):
                sortie.append([f, info["nom"], f in connectes, info.get("cle_url", "")])
    return sortie


def definir_ia_principale(f: str, cle: str = "") -> dict:
    """Choisit l'IA principale (\"groq\" ou \"\" = Groq). Le service est TESTÉ (outils compris) avant d'être adopté."""
    f = "" if f in ("", "groq") else f
    if f and cle.strip() and f not in [x for x, _ in _core.services_principaux()]:
        pg0 = getattr(_core._module_secours(), "PASSERELLE", None)
        if pg0 is None:
            return {"ok": False, "message": "Module de connexion absent de cette version."}
        r0 = pg0.connecter(f, cle)
        if not r0.get("ok"):
            return r0
    if f:
        if f not in [x for x, _ in _core.services_principaux()]:
            return {"ok": False, "message": "Ce service n'est pas connecté : ajoute sa clé dans Mes IA."}
        sec = _core._module_secours()
        pg = getattr(sec, "PASSERELLE", None)
        outil = [{"type": "function", "function": {"name": "test", "description": "test",
                                                    "parameters": {"type": "object", "properties": {}}}}]
        essai = dict(max_tokens=32, tools=outil, tool_choice="auto", delai=60)     # test : on laisse 60 s au service
        try:
            msgs = [{"role": "user", "content": "Dis ok."}]
            if pg is not None and pg.connecte(f):
                pg._un_service(f, msgs, essai)
            else:
                sec.completion_vers(f, str(_core.CONFIG.get("secours_cle") or ""), str(_core.CONFIG.get("secours_modele") or ""),
                                    msgs, **essai)
        except Exception as e:
            return {"ok": False, "message": f"{sec.expliquer(f, e)} Groq reste l'IA principale."}
    _core.CONFIG["ia_principale"] = f
    _core.sauvegarder_config()
    _core.logger.info("IA principale : %s", f or "groq")
    return {"ok": True, "ia_principale": f or "groq"}


def secours_pret() -> bool:
    sec = _core._module_secours()
    return bool(sec is not None and sec.pret())


def noter_sante(moteur: str, ok: bool, erreur=None):
    d = _core.SANTE_IA.setdefault(moteur, {})
    d.update(ok=ok, t=time.time(), erreur=str(erreur)[:200] if erreur else "",
             categorie=_core.classer_erreur_ia(erreur) if erreur is not None else "")
    if ok and moteur == "groq" and vars(_core).get("_passerelle") is not None:
        _core._passerelle.oublier_echecs("groq")
        _core._passerelle.confirmer_echecs()
    if ok and moteur in ("groq", "secours"):
        loc, pg = _core._module_local(), vars(_core).get("_passerelle")
        if loc is not None and pg is not None and pg.pret():      # 7.1 : un service en ligne répond de nouveau -> on décharge Ollama
            loc.cloud_revenu()


def noter_bascule(de: str, vers: str, raison: str):
    _core.SANTE_IA["bascules"].insert(0, {"t": time.time(), "de": de, "vers": vers, "raison": raison})
    del _core.SANTE_IA["bascules"][20:]


def ia_disponible() -> bool:
    """Indique si un fournisseur d'IA en ligne est configuré et utilisable."""
    if _core.SAFE_MODE_ACTIF:
        return False
    loc = _core._module_local()
    return bool(_core.client_ia) or _core.secours_pret() or bool(loc is not None and loc.disponible())


def modele_arriere_plan() -> str:
    """Choisit le modèle en ligne pour les petites tâches de fond."""
    loc = _core._module_local()
    if loc is not None and loc.disponible():
        return loc.nom()
    return _core.MODELE_IA


def _modele_du_tour() -> str:
    return getattr(_core._local_lecteur, "modele_tour", None) or _core.MODELE_IA


class _FluxTrace:
    """Enveloppe un flux pour noter sa consommation à la fin (journal des traces)."""

    def __init__(self, flux, modele, description, debut, loc):
        self._flux, self._m, self._d, self._t, self._loc = flux, modele, description, debut, loc

    def __iter__(self):
        usage = None
        try:
            for paquet in self._flux:
                usage = getattr(paquet, "usage", None) or getattr(getattr(paquet, "x_groq", None), "usage", None) or usage
                yield paquet
        finally:
            usage = getattr(self._flux, "usage", None) or usage
            self._loc.tracer(self._m, self._d, self._t, usage)

    def close(self):
        fermer = getattr(self._flux, "close", None)
        if callable(fermer):
            fermer()


def creer_completion(modele, messages, *, optionnels=None, secours=True,
                     description="Appel à l'IA Groq", **params):
    """Point d'entrée unique des appels de chat Groq (stream ou non).
    Renvoie (reponse, modele_utilise). En cas de limite de débit, de
    modèle retiré/inaccessible ou d'incident serveur, bascule sur le modèle
    de secours de Réglages puis sur d'autres modèles. Si TOUS sont en limite
    de débit pour quelques secondes seulement, patiente puis réessaie une fois."""
    debut = time.time()
    _core.controler_modele()
    if vars(_core).get("_langue") is not None:                 # interface dans une autre langue : l'IA répond dans celle-ci
        messages = _core._langue.pour_ia(messages)
    loc = _core._module_local()
    sec = _core._module_secours()
    if sec is not None and sec.est_secours(modele):
        try:
            reponse = sec.completion(modele, messages, **params)
            _core.noter_sante("secours", True)
            if loc is not None:
                if params.get("stream"):
                    return _core._FluxTrace(reponse, modele, description, debut, loc), modele
                loc.tracer(modele, description, debut, getattr(reponse, "usage", None))
            return reponse, modele
        except Exception as e:
            _core.noter_sante("secours", False, e)
            if loc is not None:
                loc.tracer(modele, description, debut, ok=False, erreur=str(e))
            if not secours:
                raise
            _core.logger.warning("Fournisseur de secours en échec (%s).", str(e)[:200])
            modele = _core.MODELE_IA
    # IA principale choisie dans Réglages (Gemini, Mistral...) : elle répond d'abord pour le modèle principal ;
    # si elle échoue, on continue avec Groq comme avant.
    if secours and sec is not None and modele == _core.MODELE_IA and _core.ia_principale() \
            and not (loc is not None and loc.est_local(modele)):
        try:
            return _core.creer_completion(sec.nom(), messages, optionnels=optionnels, secours=False,
                                    description=description, **params)
        except Exception as e:
            _core.logger.warning("IA principale %s en échec (%s) : bascule sur Groq.", _core.ia_principale(), str(e)[:200])
            _core._signaler_une_fois("principale_ko", f"{sec.libelle()} ne répond pas : je passe par Groq.")
    if loc is not None and loc.est_local(modele):
        try:
            debut_local = time.time()
            try:
                reponse = loc.completion(modele, messages, **params)
            except Exception as e:
                happy_compteur.echec("ollama", modele, debut_local, e, description)
                raise
            reponse = happy_compteur.reussite("ollama", modele, debut_local, reponse, messages, params.get("tools"),
                                              description, flux=bool(params.get("stream")))
            if params.get("stream"):
                return _core._FluxTrace(reponse, modele, description, debut, loc), modele
            loc.tracer(modele, description, debut, getattr(reponse, "usage", None))
            return reponse, modele
        except Exception as e:
            loc.tracer(modele, description, debut, ok=False, erreur=str(e))
            if not (secours and _core.client_ia):
                raise
            _core.logger.warning("Modèle local en échec (%s) : bascule sur Groq.", str(e)[:200])
            _core._signaler_une_fois("local_ko", "Le modèle local ne répond pas : je passe par Groq.")
            modele = _core.MODELE_IA
    if secours and _core.client_ia and _groq_de_cote() and _core.secours_pret():    # Groq échoue à chaque essai : une autre IA d'abord
        try:
            return _core.creer_completion(sec.nom(), messages, optionnels=optionnels, secours=False,
                                          description=description, **params)
        except Exception as e:
            _core.logger.warning("Groq est de côté et le secours échoue (%s) : j'essaie Groq quand même.", str(e)[:200])
    if not _core.client_ia:
        tout_en_pause = None
        if secours and _core.secours_pret() and not sec.est_secours(modele):
            try:
                return _core.creer_completion(sec.nom(), messages, optionnels=optionnels, secours=False,
                                        description=description, **params)
            except Exception as e_pg:
                if getattr(e_pg, "message_utilisateur", None):
                    tout_en_pause = e_pg
        if loc is not None and loc.disponible():
            return _core.creer_completion(loc.nom(), messages, optionnels=optionnels, secours=False,
                                    description=description, **params)
        if tout_en_pause is not None:
            raise tout_en_pause                      # 7.1 : « Toutes tes IA sont en pause, réessaie dans X minutes »
        raise RuntimeError("Aucune clé API Groq active.")
    candidats = _core._candidats_modeles(modele, secours)

    derniere = None
    premiere = None
    for passe in range(2):
        attentes = []
        tous_recuperables = True
        for candidat in candidats:
            try:
                reponse = _core._creer_avec_options(candidat, messages, optionnels,
                                              description, **params)
                _core.noter_sante("groq", True)
                if candidat != modele and (modele, candidat) not in _core._BASCULES_SIGNALEES:
                    _core._BASCULES_SIGNALEES.add((modele, candidat))
                    raison = _core.classer_erreur_ia(premiere) if premiere is not None else "indisponible"
                    _core.notifier(f"Modèle {modele} indisponible ({raison}) : bascule sur {candidat}.")
                    _core.noter_bascule(modele, candidat, raison)
                if loc is not None:
                    if params.get("stream"):
                        return _core._FluxTrace(reponse, candidat, description, debut, loc), candidat
                    loc.tracer(candidat, description, debut, getattr(reponse, "usage", None))
                return reponse, candidat
            except Exception as e:
                derniere = e
                try:
                    e.modele_jarvis = candidat
                except Exception:
                    pass
                if premiere is None:
                    premiere = e
                categorie = _core.classer_erreur_ia(e)
                if categorie in ("quota", "contexte"):
                    _core._apprendre_limite_groq(e)
                if categorie == "modele":
                    _core._INDISPONIBLES[candidat] = time.monotonic()
                    if candidat == _core.MODELE_IA and _core.retrait_definitif(e) and candidat not in _core._REMPLACEMENT["faits"]:
                        # le modèle principal n'existe plus : on le remplace pour de bon (en arrière-plan,
                        # la réponse en cours passe par un secours)
                        threading.Thread(target=_core.remplacer_modele_retire, args=(candidat, "retiré par Groq"),
                                         daemon=True, name="jarvis-remplace-modele").start()
                    # modèle de secours retiré par Groq (« does not exist ») : on l'oublie
                    if candidat == (_core.CONFIG.get("modele_secours") or "").strip() and "does not exist" in str(e):
                        _core.CONFIG["modele_secours"] = ""
                        _core.sauvegarder_config()
                        _core._signaler_une_fois("secours_retire", f"Le modèle de secours {candidat} n'existe plus chez Groq : "
                                           "je l'ai retiré, les secours automatiques prennent le relais.")
                _core.logger.warning("Modèle %s en échec (%s) : %s", candidat, categorie, str(e)[:300])
                if categorie == "quota":
                    attentes.append(_core._attente_quota(e))
                if categorie not in ("quota", "modele", "serveur"):
                    tous_recuperables = False
                    if not _refusee_par_cette_ia(e):
                        break
        # Tous les modèles sont en limite de débit, mais pour quelques secondes :
        # mieux vaut attendre que répondre par une erreur.
        if (passe == 0 and tous_recuperables and attentes and not (secours and _core.secours_pret())
                and all(0 < a <= _core.ATTENTE_QUOTA_MAX_S for a in attentes)):
            pause = min(attentes) + 0.5
            _core.notifier(f"Limite de débit Groq atteinte : je réessaie dans {pause:.0f} s.", "info")
            time.sleep(pause)
            continue
        break
    if loc is not None:
        loc.tracer(modele, description, debut, ok=False, erreur=str(premiere))
    connues = [a for a in attentes if a > 0]
    if connues:
        premiere.attente_ia = min(connues)                 # le premier modèle qui revient suffit
    _core.noter_sante("groq", False, premiere)
    # 6.0 : Groq saturé, en panne, injoignable, modèle retiré ou clé refusée -> le FOURNISSEUR DE SECOURS
    # répond (même qualité qu'un gros modèle en ligne), avant le cerveau local.
    categorie = _core.classer_erreur_ia(premiere)
    tout_en_pause = None
    refusee = _refusee_par_cette_ia(premiere)
    if secours and _core.secours_pret() and (refusee or categorie in ("quota", "serveur", "reseau", "modele", "cle")):
        try:
            resultat = _core.creer_completion(sec.nom(), messages, optionnels=optionnels, secours=False,
                                        description=description, **params)
            if categorie == "quota":
                pass
                _core._GROQ_SATURE_JUSQUA = time.time() + max(30.0, _core._attente_quota(premiere) or 60.0)
            _core.noter_bascule("Groq", sec.libelle(), categorie)
            if categorie in ("serveur", "reseau") and vars(_core).get("_passerelle") is not None:
                _core._passerelle.noter_echec("groq", categorie)
            _core._signaler_une_fois("groq_ko_secours", f"Groq ne répond pas ({categorie}) : je passe par {sec.libelle()}, "
                                                  "tu ne devrais rien remarquer.")
            return resultat
        except Exception as e2:
            _core.logger.warning("Le secours %s échoue aussi : %s", sec.libelle(), str(e2)[:200])
            if getattr(e2, "message_utilisateur", None):
                tout_en_pause = e2
    # Groq saturé, en panne ou injoignable : le modèle local prend le relais
    # (c'est tout l'intérêt d'avoir un cerveau sur le PC).
    if (secours and loc is not None and (refusee or categorie in ("quota", "serveur", "reseau", "modele"))
            and loc.disponible()):
        if _core.classer_erreur_ia(premiere) == "quota":
            _core._GROQ_SATURE_JUSQUA = time.time() + max(30.0, _core._attente_quota(premiere) or 60.0)
        if not refusee:
            _core._signaler_une_fois("groq_ko", "Groq est saturé ou injoignable : je réponds avec le modèle local.")
        _core.noter_bascule("Groq", "cerveau local", _core.classer_erreur_ia(premiere))
        return _core.creer_completion(loc.nom(), messages, optionnels=optionnels, secours=False,
                                description=description, **params)
    if tout_en_pause is not None:
        raise tout_en_pause                          # 7.1 : Groq ET la passerelle sont en pause : message clair
    # Si le modèle de secours échoue lui aussi, c'est l'erreur du modèle
    # PRINCIPAL qui explique le problème.
    if derniere is not premiere and _core.classer_erreur_ia(derniere) == "modele" \
            and _core.classer_erreur_ia(premiere) != "modele":
        _core.notifier(f"Le modèle de secours {getattr(derniere, 'modele_jarvis', '')} "
                 "est indisponible : choisis-en un autre dans Réglages.")
    raise premiere


def _abreger_texte(texte, n):
    texte = " ".join(str(texte or "").split())
    if len(texte) <= n:
        return texte
    coupe = texte[:n].rsplit(". ", 1)[0]
    return (coupe + ".") if len(coupe) > n * 0.5 else texte[:n - 1] + "…"


def _schemas_compacts(outils) -> list:
    sortie = []
    for t in outils or []:
        f = t["function"]
        params = json.loads(json.dumps(f.get("parameters") or {"type": "object", "properties": {}}))
        for p in (params.get("properties") or {}).values():
            if isinstance(p, dict) and "description" in p:
                p["description"] = _core._abreger_texte(p["description"], _core.PARAM_DESC_MAX)
        sortie.append({"type": "function", "function": {"name": f["name"], "description": _core._abreger_texte(
            f.get("description", ""), _core.OUTIL_DESC_MAX), "parameters": params}})
    return sortie


def _outils_envoyes(messages) -> list:
    return _core._schemas_compacts(_core._outils_pour(messages))


def _historique_pour_envoi(hist) -> list:
    """Derniers échanges, chacun plafonné, et le tout borné : un ancien rapport de mission
    ne doit pas peser 3 000 jetons dans CHAQUE demande. (L'historique complet reste sur le disque.)"""
    choisis, total = [], 0
    hist = _core._fil_complet(hist)                    # avec les annonces et les réponses instantanées, à leur place
    for m in reversed(hist[-2 * _core.HISTORIQUE_MAX:]):
        contenu = m.get("content") if isinstance(m.get("content"), str) else str(m.get("content") or "")
        if len(contenu) > _core.HISTO_MESSAGE_MAX and m is not hist[-1]:
            contenu = contenu[:_core.HISTO_MESSAGE_MAX] + " […]"
        if choisis and total + len(contenu) > _core.HISTO_TOTAL_MAX:
            break
        choisis.append({**m, "content": contenu})
        total += len(contenu)
    choisis.reverse()
    while len(choisis) > 1 and choisis[0].get("role") != "user":
        choisis.pop(0)                                 # l'historique commence par une question
    return choisis


def _limite_groq() -> int:
    try:
        return max(2000, int(_core.CONFIG.get("groq_jetons_minute", 6000) or 6000))
    except (TypeError, ValueError):
        return 6000


def _apprendre_limite_groq(e):
    """Groq donne sa vraie limite dans ses refus (« (ITPM): Limit 7000 ») : on la retient."""
    texte = str(e)
    m = re.search(r"tokens per minute.{0,20}?limit\s*:?\s*(\d{3,7})", texte, re.I | re.S)
    if m and 1000 <= int(m.group(1)) <= 1_000_000 and int(m.group(1)) != _core._limite_groq():
        _core.CONFIG["groq_jetons_minute"] = int(m.group(1))
        _core.sauvegarder_config()
        _core.logger.info("Limite Groq apprise : %s jetons/minute.", m.group(1))
    # Limite JOURNALIÈRE (« tokens per day (TPD): Limit 500000, Used 499120 ») : le routeur
    # s'en sert pour garder du quota pour ce qui compte (voir happy_local.economie_quota).
    m = re.search(r"tokens per day.{0,20}?limit\s*:?\s*(\d{4,9})(?:.{0,20}?used\s*:?\s*(\d+))?", texte, re.I | re.S)
    if m:
        _core.CONFIG["groq_jetons_jour"] = int(m.group(1))
        if m.group(2):
            _core.CONFIG["groq_jour_constate"] = {"utilise": int(m.group(2)), "t": time.time()}
        _core.sauvegarder_config()
        _core.logger.info("Limite Groq journalière apprise : %s jetons/jour.", m.group(1))


def _tenir_dans_le_budget(messages, outils, debut_historique: int):
    """Retire les plus anciens échanges (après le prompt système) tant que la demande
    dépasse sa part de la limite par minute. Le message en cours n'est jamais retiré, et les
    derniers échanges non plus : les outils suffisent souvent à remplir cette part, et HAPPY
    oubliait alors toute la conversation. Ils sont raccourcis, et ne partent que si la demande
    ne tiendrait vraiment plus dans la limite."""
    cible = int(_core._limite_groq() * _core.PART_REQUETE_ORDINAIRE)
    taille_outils = len(json.dumps(outils or [], ensure_ascii=False))
    estimer = lambda: int((len(json.dumps(messages, ensure_ascii=False)) + taille_outils) / 3.2)
    for plafond, garde in ((cible, _core.HISTO_GARDE), (int(_core._limite_groq() * _core.PART_REQUETE_MAX), 0)):
        while estimer() > plafond and len(messages) > debut_historique + 1 + garde:
            del messages[debut_historique]
            while len(messages) > debut_historique + 1 and messages[debut_historique].get("role") != "user":
                del messages[debut_historique]
        if garde and estimer() > plafond:
            for i in range(debut_historique, len(messages) - 1):
                c = messages[i].get("content")
                if isinstance(c, str) and len(c) > _core.HISTO_COURT:
                    messages[i] = {**messages[i], "content": c[:_core.HISTO_COURT] + " […]"}


def _texte_brut(m) -> str:
    c = m.get("content") if isinstance(m, dict) else getattr(m, "content", "")
    return c if isinstance(c, str) else ""


def _outils_pour(messages) -> list:
    """Sous-ensemble de TOOLS adapté aux derniers messages (et, depuis le
    téléphone, limité aux outils sans danger : voir OUTILS_DISTANT)."""
    distant = getattr(_core._local_lecteur, "distant", False)
    if not _core.CONFIG.get("outils_selection", True):
        return [t for t in _core.TOOLS if t["function"]["name"] in _core.OUTILS_DISTANT] if distant else _core.TOOLS
    noms = set(_core._OUTILS_SOCLE)
    textes, users, assistants, demande = [], 0, 0, ""
    for m in reversed(messages):
        role = m.get("role") if isinstance(m, dict) else getattr(m, "role", "")
        if role == "user" and users < 2:
            demande = demande if users else _core._texte_brut(m)
            textes.append(_core._texte_brut(m)); users += 1
        elif role == "assistant" and assistants < 1:
            textes.append(_core._texte_brut(m)); assistants += 1
        # outils déjà appelés dans ce tour : on les garde disponibles
        for tc in (m.get("tool_calls") if isinstance(m, dict) else None) or []:
            try:
                noms.add(tc["function"]["name"])
            except Exception:
                pass
    def des_groupes(texte):
        r = []
        for motif, outils in (*_core._GROUPES_OUTILS, *_core.GROUPES_OUTILS_MODULES):
            if callable(outils):                # choix dynamique d'un module (outils MCP...)
                try:
                    r.append(set(outils(texte) or ()))
                except Exception:
                    _core.logger.exception("Choix d'outils d'un module en échec.")
            elif re.search(motif, texte):
                r.append(set(outils))
        return r
    # Le message en cours a tous ses outils. Ceux que seuls les messages d'avant rappellent ne sont ajoutés que s'ils tiennent, les petits
    # groupes d'abord : « Publié sur GitHub » suffisait à joindre 60 outils (8 000 jetons) à « logique, je suis en vacances », et la
    # conversation n'avait plus de place. Un « oui » garde tout : il confirme ce qui vient d'être proposé.
    import happy_domaines
    noms = noms.union(*des_groupes(demande.lower()))
    place = 10 ** 9 if happy_domaines.ACCORD.match(demande) else int(_core._limite_groq() * _core.PART_OUTILS_AUTOUR * 3.2)
    for groupe in sorted(des_groupes(" ".join(textes).lower()), key=len):
        for t in sorted((t for t in _core.TOOLS if t["function"]["name"] in groupe - noms), key=lambda t: not t["function"]["name"].endswith("_mission")):
            place -= len(json.dumps(_core._schemas_compacts([t]), ensure_ascii=False))
            if place < 0:
                break
            noms.add(t["function"]["name"])
    if distant:
        noms &= _core.OUTILS_DISTANT
    return [t for t in _core.TOOLS if t["function"]["name"] in noms]


def _echec_outils(e) -> bool:
    """Le modèle a mal formé un appel d'outil (ou ne gère pas les outils) :
    l'appel doit être refait sans outils plutôt que d'échouer."""
    msg = str(e).lower()
    return ("tool_use_failed" in msg or "tool call validation" in msg
            or ("tool" in msg and "not supported" in msg))


_RE_DEMANDE_MAL_FAITE = re.compile(r"\bmessages\b.*\b(?:invalid|must|required|missing)\b|\binvalid (?:json|format)\b", re.I | re.S)


def _refusee_par_cette_ia(e) -> bool:
    """Demande trop longue, ou refusée par cette IA : une autre peut l'accepter. Pas un appel d'outil mal formé (il est refait sans
    outils par _completion_outils), ni une demande que HAPPY a mal construite : toutes les IA la refuseraient."""
    categorie = _core.classer_erreur_ia(e)
    return categorie == "contexte" or (categorie == "requete" and not _core._echec_outils(e) and not _RE_DEMANDE_MAL_FAITE.search(str(e)))


def _messages_sans_outils(messages) -> list:
    """Même conversation, sans les échanges d'outils (texte seulement)."""
    propres = []
    for m in messages:
        if not isinstance(m, dict):
            continue
        if m.get("role") in ("system", "user") or \
                (m.get("role") == "assistant" and not m.get("tool_calls")):
            propres.append(m)
    return propres


def _noter_modele_reel(modele):
    """Retient qui a VRAIMENT répondu (secours ou local compris) : le carnet de « mon modèle » en dépend."""
    _core._local_lecteur.modele_reel = modele
    sec = _core._module_secours()
    _core._local_lecteur.service_reel = sec.libelle() if sec is not None and sec.est_secours(modele) else ""


def _noter_performance_ia(modele, debut, ok=True, usage=None):
    """Mesure locale : modèle, catégorie, durée, jetons et réussite uniquement."""
    routeur = vars(_core).get("_ai_router")
    if routeur is None:
        return
    try:
        entree = int(getattr(usage, "prompt_tokens", 0) or 0) if usage is not None else 0
        sortie = int(getattr(usage, "completion_tokens", 0) or 0) if usage is not None else 0
        total = int(getattr(usage, "total_tokens", 0) or 0) if usage is not None else 0
        if not total:
            total = entree + sortie
        routeur.enregistrer_resultat(
            str(modele or ""), getattr(_core._local_lecteur, "tache_routeur", "generale"),
            int((time.perf_counter() - debut) * 1000), total, ok, entree, sortie)
    except Exception:
        _core.logger.exception("Mesure de performance IA ignorée.")


def _completion_outils(messages):
    """Appel de chat avec outils. `reasoning_effort="none"` est propre à
    certains modèles (Qwen) : s'il est refusé, il est retiré une fois pour
    toutes pour ce modèle (voir creer_completion). Si le modèle forme mal un
    appel d'outil, on refait l'appel SANS outils : il répond avec ce qu'il sait."""
    debut = time.perf_counter()
    utilise = _core._modele_du_tour()
    try:
        try:
            reponse, utilise = _core.creer_completion(
                utilise, messages, optionnels={"reasoning_effort": "none"},
                description="Appel à l'IA Groq (assistant vocal)",
                max_tokens=400, tools=_core._outils_envoyes(messages), tool_choice="auto",
            )
        except Exception as e:
            if not _core._echec_outils(e):
                raise
            _core.logger.warning("Appel d'outil refusé (%s) : nouvel essai sans outils.", str(e)[:200])
            reponse, utilise = _core.creer_completion(
                _core._modele_du_tour(), _core._messages_sans_outils(messages),
                optionnels={"reasoning_effort": "none"},
                description="Appel à l'IA Groq (assistant vocal, sans outils)",
                max_tokens=400,
            )
        _core._noter_modele_reel(utilise)
        _core._noter_performance_ia(utilise, debut, True, getattr(reponse, "usage", None))
        return reponse
    except Exception:
        _core._noter_performance_ia(utilise, debut, False)
        raise
