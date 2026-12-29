"""
H.A.P.P.Y. -- Démarrage sûr et mises à jour
==========================================
Extrait de happy.py (9.6, découpage). Le code lit et modifie l'état de HAPPY par « _core » (le module
happy) : un réglage, un remplacement fait par un autre module ou par un test vaut donc ici aussi.
happy.py réimporte chaque fonction : « happy.nom » et « core.nom » restent valables.
"""
import sys
import hashlib
import json
import os
import re
import requests
import subprocess
import time
from urllib.parse import urlparse

import happy_disque

_core = sys.modules.get("happy") or sys.modules["__main__"]


def _lire_etat_session() -> dict:
    return happy_disque.lire_json(_core.CHEMIN_ETAT_SESSION, {"session_ouverte": False, "crashs_consecutifs": 0}, dict)


def _ecrire_etat_session(etat: dict):
    # Écriture atomique : un crash pendant l'écriture laissait un
    # session.json vide/illisible, donc un compteur de crashs remis à zéro.
    try:
        _core._ecrire_json_atomique(_core.CHEMIN_ETAT_SESSION, etat)
    except Exception:
        _core.logger.exception("Impossible d'écrire session.json.")


def _naissance(pid) -> float:
    """L'heure de lancement d'un programme encore ouvert, 0 s'il est fermé (Windows redonne les numéros : le numéro seul ne suffit pas)."""
    try:
        import psutil
        return psutil.Process(int(pid)).create_time()
    except Exception:
        return 0.0


def _deja_ouvert(etat: dict) -> bool:
    """La session notée appartient à un autre HAPPY encore ouvert : ce n'est pas un plantage."""
    pid = etat.get("pid")
    if not etat.get("session_ouverte") or not pid or pid == os.getpid():
        return False
    ne = _naissance(pid)
    return bool(ne) and abs(ne - float(etat.get("ne") or 0)) < 2


def _signer(etat: dict):
    """Qui écrit, et quand : pour reconnaître un HAPPY déjà ouvert, ou une version plus ancienne sur les mêmes données."""
    moi = {"version": _core.VERSION_JARVIS, "livraison": _core.LIVRAISON, "dossier": os.path.dirname(os.path.abspath(_core.__file__))}
    if _rang(moi) >= _rang(etat.get("plus_recente")):
        etat["plus_recente"] = moi
    etat.update(pid=os.getpid(), ne=_naissance(os.getpid()), ecrit=time.time())


def _rang(v) -> tuple:
    v = v if isinstance(v, dict) else {}
    return _core._decouper_version(str(v.get("version", ""))), str(v.get("livraison", ""))


def _autre_version(etat: dict) -> str:
    """« Deux HAPPY partagent les mêmes données » : la phrase à montrer, ou ""."""
    autre = etat.get("plus_recente")
    lisible = lambda v: ".".join(str(v).split(".")[:2])
    if autre and _rang(autre) > _rang({"version": _core.VERSION_JARVIS, "livraison": _core.LIVRAISON}):
        return (f"Ce HAPPY ({_core.VERSION_AFFICHEE}) est plus ancien que celui que tu utilisais ({lisible(autre.get('version'))}), et il se sert des mêmes données. "
                f"Ferme-le et ouvre l'autre : {autre.get('dossier') or 'dossier inconnu'}")
    try:                                             # les versions d'avant la 10.4 réécrivent ce fichier sans le signer
        if etat.get("ecrit") and os.path.getmtime(_core.CHEMIN_ETAT_SESSION) - float(etat["ecrit"]) > 60:
            return ("Un HAPPY plus ancien s'est ouvert depuis la dernière fois, et il se sert des mêmes données. "
                    "Désinstalle-le, ou supprime son raccourci, pour ne garder que celui-ci.")
    except OSError:
        pass
    return ""


def marquer_session_demarree(remplace: bool = False) -> bool:
    """À appeler une seule fois, tout au début du programme. Retourne
    True si la session précédente ne s'est pas terminée proprement
    (crash probable) et incrémente le compteur de crashs consécutifs.
    Un autre HAPPY est déjà ouvert : rien n'est compté ni écrit. `remplace` : celui-ci vient de le fermer et prend sa place."""
    etat = _core._lire_etat_session()
    if not remplace and _deja_ouvert(etat):
        _core.logger.info("HAPPY est déjà ouvert : cette ouverture n'est pas comptée comme un plantage.")
        return False
    _core.AUTRE_VERSION = _autre_version(etat) or _core.AUTRE_VERSION
    crash_precedent = bool(etat.get("session_ouverte")) and not remplace
    if crash_precedent:
        etat["crashs_consecutifs"] = etat.get("crashs_consecutifs", 0) + 1
        _core.logger.warning(
            "Session précédente non terminée proprement (crash probable). "
            f"Crashs consécutifs : {etat['crashs_consecutifs']}."
        )
    else:
        etat["crashs_consecutifs"] = 0
    etat["session_ouverte"] = True
    _signer(etat)
    _core._ecrire_etat_session(etat)
    return crash_precedent


def marquer_session_terminee():
    """À appeler à la fermeture normale du programme (closeEvent de la
    GUI, ou sortie propre du mode texte). Remet le compteur de crashs à
    zéro : une fermeture propre casse la série d'échecs."""
    etat = _core._lire_etat_session()
    if _deja_ouvert(etat):                           # la session d'un autre HAPPY, encore ouvert
        return
    etat["session_ouverte"] = False
    etat["crashs_consecutifs"] = 0
    _signer(etat)
    _core._ecrire_etat_session(etat)


def quitter_mode_sans_echec():
    """Réactive IA et voix manuellement (bouton du Diagnostic) sans
    attendre un prochain redémarrage propre."""
    _core.SAFE_MODE_ACTIF = False
    etat = _core._lire_etat_session()
    etat["crashs_consecutifs"] = 0
    _signer(etat)
    _core._ecrire_etat_session(etat)
    if _core.client_ia is None and _core.IA_DISPONIBLE and _core.CLE_API:        # coupé au démarrage
        try:
            _core.client_ia = _core._creer_client_ia(_core.CLE_API)
        except Exception:
            _core.logger.exception("Groq n'a pas pu être relancé après le mode sans échec.")
    _core.logger.info("Mode sans échec désactivé manuellement.")


def _decouper_version(version: str) -> list:
    return [int(p) for p in re.findall(r"\d+", version)]


def _version_plus_recente(version_distante: str, version_locale: str) -> bool:
    """True si version_distante > version_locale (comparaison numérique
    'x.y.z', pas alphabétique -> évite que '1.10.0' soit vu comme plus
    ancien que '1.9.0')."""
    return _core._decouper_version(version_distante) > _core._decouper_version(version_locale)


def _url_api_github(url: str):
    """Transforme un lien de dépôt GitHub en URL de l'API « dernière
    release ». Accepte :
      https://github.com/USER/REPO            (avec ou sans /releases, .git, /)
      https://api.github.com/repos/USER/REPO/releases/latest
    Renvoie None si ce n'est pas un lien GitHub de dépôt (-> version.json)."""
    p = urlparse(url)
    if p.netloc == "api.github.com":
        return url
    if p.netloc in ("github.com", "www.github.com"):
        morceaux = [m for m in p.path.split("/") if m]
        if len(morceaux) >= 2:
            depot = morceaux[1][:-4] if morceaux[1].endswith(".git") else morceaux[1]
            return f"https://api.github.com/repos/{morceaux[0]}/{depot}/releases/latest"
    return None


def _lire_release_github(donnees: dict) -> dict:
    """Extrait version / lien .exe / notes / SHA-256 d'une Release GitHub.
    On prend l'installeur .exe (de préférence celui dont le nom contient
    'setup'). GitHub fournit l'empreinte dans asset['digest'] ('sha256:...')."""
    version = str(donnees.get("tag_name", "")).strip().lstrip("vV")
    exes = [a for a in donnees.get("assets", [])
            if str(a.get("name", "")).lower().endswith(".exe")]
    # PREFIXE_INSTALLEUR : la version web ("HappyWeb") ne doit pas télécharger l'installeur de l'ancienne
    # version Qt si la Release contient les deux.
    pref = (_core.PREFIXE_INSTALLEUR or "").lower()
    exes.sort(key=lambda a: (bool(pref) and not a.get("name", "").lower().startswith(pref),
                             "setup" not in a.get("name", "").lower()))
    lien, sha, signature = donnees.get("html_url", ""), "", ""
    if not sys.platform.startswith("win"):
        # L'appli Mac ou Linux arrive un peu après l'installeur Windows, dans la même Release : tant que son fichier n'y est
        # pas, on n'annonce rien (depuis le code source, la page des versions suffit).
        import happy_os
        exes = [a for a in donnees.get("assets", []) if a.get("name") == happy_os.fichier_appli()]
        if getattr(sys, "frozen", False) and not exes:
            version = ""
    if exes:
        lien = exes[0].get("browser_download_url", lien)
        digest = str(exes[0].get("digest") or "")
        if digest.lower().startswith("sha256:"):
            sha = digest.split(":", 1)[1]
        signature = next((a.get("browser_download_url", "") for a in donnees.get("assets", [])
                          if a.get("name") == str(exes[0].get("name")) + ".sig"), "")
    return {"version": version, "url": lien,
            "notes": (donnees.get("body") or "").strip()[:300], "sha256": sha, "signature": signature}


def verifier_mise_a_jour() -> dict:
    """Retourne un dict {'disponible', 'version', 'url', 'notes', 'sha256', 'erreur'}.
    L'URL configurée peut être :
      - un lien de dépôt GitHub (lit la dernière Release) ;
      - un lien vers un fichier version.json (ancien système).
    'disponible' est False (avec un message dans 'erreur') si aucune URL
    n'est configurée ou si la vérification échoue."""
    url = (_core.CONFIG.get("url_verification_maj") or "").strip()
    if not url:
        return {"disponible": False, "erreur": "Aucun lien de mise à jour configuré."}
    api_github = _core._url_api_github(url)
    try:
        reponse = _core._appel_avec_retries(
            lambda: requests.get(api_github or url, timeout=6,
                                 headers={"Accept": "application/vnd.github+json"}
                                 if api_github else None),
            tentatives=2, delai_initial=1.0, description="Vérification de mise à jour",
        )
        mode_release = bool(api_github)
        if reponse.status_code == 404 and api_github:
            # Pas (encore) de Release : repli sur version.json à la racine
            # de la branche main du même dépôt.
            m = re.search(r"/repos/([^/]+)/([^/]+)/", api_github)
            if not m:
                return {"disponible": False, "erreur": "Aucune Release trouvée."}
            reponse = _core._appel_avec_retries(
                lambda: requests.get(
                    f"https://raw.githubusercontent.com/{m.group(1)}/{m.group(2)}/main/version.json",
                    timeout=6),
                tentatives=2, delai_initial=1.0, description="Vérification (version.json)",
            )
            mode_release = False
        reponse.raise_for_status()
        donnees = reponse.json()
        info = _core._lire_release_github(donnees) if mode_release else {
            "version": str(donnees.get("version", "")).strip(),
            "url": donnees.get("url", ""),
            "notes": donnees.get("notes", ""),
            "sha256": str(donnees.get("sha256", "")).strip(),
            "signature": str(donnees.get("signature", "")).strip(),
        }
        return {
            "disponible": _core._version_plus_recente(info["version"], _core.VERSION_JARVIS),
            "erreur": None,
            **info,
        }
    except Exception as e:
        _core.logger.exception("Échec de la vérification de mise à jour.")
        return {"disponible": False, "erreur": str(e)}


# ------------------------------------------------------------
# MISE À JOUR EN UN CLIC
# ------------------------------------------------------------
# Le fichier version.json peut contenir en plus (optionnel) :
#   "sha256": "..."   -> l'installeur est vérifié avant d'être lancé.
# L'URL "url" doit pointer DIRECTEMENT vers l'installeur .exe (Inno Setup),
# pas vers une page web. Sinon on retombe sur l'ouverture du navigateur.
# ------------------------------------------------------------
def maj_installable(url: str) -> bool:
    """True si on sait installer automatiquement depuis cette URL
    (Windows + lien https direct vers un .exe)."""
    if not url or not sys.platform.startswith("win"):
        return False
    p = urlparse(url)
    return p.scheme == "https" and p.path.lower().endswith(".exe")


def empreinte_de_confiance(info: dict) -> str:
    """L'empreinte SHA-256 à exiger. Si ce HAPPY contient la clé publique de son créateur, elle doit venir d'un fichier
    signé par lui, pour cette version et ce fichier : même quelqu'un qui aurait volé le compte GitHub ne peut pas faire
    installer autre chose. Sans clé dans le programme (HAPPY compilé par quelqu'un d'autre), l'empreinte de GitHub suffit."""
    import happy_createur
    publique = happy_createur.cle_programme()
    if not publique:
        return str(info.get("sha256", ""))
    if not _core._version_plus_recente(info.get("version", ""), _core.VERSION_JARVIS):
        raise ValueError("Cette version n'est pas plus récente que la tienne.")
    lien = str(info.get("signature") or "")
    if urlparse(lien).scheme != "https":
        raise ValueError("Elle n'est pas signée par le créateur de HAPPY. Rien n'a été installé.")
    r = requests.get(lien, timeout=20)
    r.raise_for_status()
    try:
        contenu = json.loads(r.content[:10_000].decode("utf-8"))
    except ValueError:
        contenu = None
    sha = happy_createur.verifier_maj(contenu, str(info.get("version", "")), os.path.basename(urlparse(str(info.get("url", ""))).path), publique)
    if not sha:
        raise ValueError("Sa signature n'est pas celle du créateur de HAPPY. Rien n'a été installé : ne télécharge pas ce fichier à la main.")
    return sha


def telecharger_mise_a_jour(url: str, sha256: str = "", progression=None) -> str:
    """Télécharge l'installeur dans ~/.happy/maj et renvoie son chemin.
    `progression(pourcent)` est appelée pendant le téléchargement.
    Le fichier est écrit en .part puis renommé : un téléchargement
    interrompu ne laisse jamais un .exe tronqué prêt à être lancé."""
    if urlparse(url).scheme != "https":
        raise ValueError("Le lien de mise à jour doit être en https.")
    # L'installeur est lancé ensuite en silencieux : sans empreinte à
    # comparer, rien ne prouve que le fichier téléchargé est le bon.
    # (Désactivable via "maj_exiger_sha256": false dans config.json.)
    if not sha256 and _core.CONFIG.get("maj_exiger_sha256", True):
        raise ValueError("Aucune empreinte SHA-256 fournie pour cette mise à jour : "
                         "installation automatique refusée par sécurité.")
    dossier = os.path.join(_core.DOSSIER_DONNEES, "maj")
    os.makedirs(dossier, exist_ok=True)
    nom = os.path.basename(urlparse(url).path) or "Happy-Setup.exe"
    chemin = os.path.join(dossier, nom)
    partiel = chemin + ".part"

    hash_calcule = hashlib.sha256()
    lu = 0
    dernier_pct = -1
    with requests.get(url, stream=True, timeout=20, allow_redirects=True) as r:
        r.raise_for_status()
        total = int(r.headers.get("content-length") or 0)
        with open(partiel, "wb") as f:
            for bloc in r.iter_content(chunk_size=64 * 1024):
                if not bloc:
                    continue
                f.write(bloc)
                hash_calcule.update(bloc)
                lu += len(bloc)
                if progression and total:
                    pct = int(lu * 100 / total)
                    if pct != dernier_pct:
                        dernier_pct = pct
                        progression(pct)
    if total and lu != total:
        os.remove(partiel)
        raise IOError("Téléchargement incomplet, réessaie.")
    if sha256 and hash_calcule.hexdigest().lower() != sha256.strip().lower():
        os.remove(partiel)
        raise IOError("Empreinte SHA-256 incorrecte : fichier rejeté.")
    os.replace(partiel, chemin)
    return chemin


def lancer_installation(chemin: str):
    """Lance l'installeur Inno Setup en mode automatique, détaché de
    Happy (il doit survivre à la fermeture de l'appli).
    /SILENT            : barre de progression seulement, aucune question
    /CLOSEAPPLICATIONS : ferme Happy s'il tourne encore
    /RESTARTAPPLICATIONS : le relance ensuite"""
    drapeaux = 0x00000008 | 0x00000200  # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP
    subprocess.Popen(
        [chemin, "/SILENT", "/SUPPRESSMSGBOXES", "/NORESTART",
         "/CLOSEAPPLICATIONS", "/RESTARTAPPLICATIONS"],
        creationflags=drapeaux, close_fds=True,
    )
    _core.logger.info("Installeur de mise à jour lancé : %s", chemin)


def _chemin_historique() -> str:
    """Conversation du profil actif (happy_profils.py) ; le profil principal garde memoire.json."""
    try:
        import happy_profils
        return happy_profils.chemin_historique(_core)
    except happy_disque.Illisible:                      # profil actif inconnu : jamais la conversation d'un autre
        raise
    except Exception:
        _core.logger.exception("Profil actif inconnu : conversation du profil principal.")
        return _core.CHEMIN_MEMOIRE
