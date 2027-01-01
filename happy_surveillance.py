"""
H.A.P.P.Y. -- Surveillance proactive (alertes spontanées)
========================================================
Extrait de happy.py (9.6, découpage). Le code lit et modifie l'état de HAPPY par « _core » (le module
happy) : un réglage, un remplacement fait par un autre module ou par un test vaut donc ici aussi.
happy.py réimporte chaque fonction : « happy.nom » et « core.nom » restent valables.
"""
import sys
import os
import threading
import time

_core = sys.modules.get("happy") or sys.modules["__main__"]


def _alerter(texte: str, urgent: bool = False, differable: bool = True, pousser: bool = True, genre: str = "alerte"):
    """Alerte spontanée, ADAPTÉE à ce que fait l'utilisateur (happy_proactif) :
      * normal  -> dite à voix haute ;
      * discret (jeu, vidéo plein écran) -> dite seulement si `urgent`,
        sinon mise de côté et résumée au retour ;
      * silence (réunion, présentation, mode silencieux) -> jamais dite :
        affichée en toast et mise de côté.
    Sans le module de proactivité, comportement d'origine (toujours dite).
    Une alerte `urgent` (rappel d'agenda, batterie critique) part aussi sur
    le téléphone : on n'est pas toujours devant le PC.
    `genre` : "alerte", ou "info" pour ce qui peut attendre ; le mode de vie s'en
    sert pour choisir ce qu'il montre (happy_modes.mettre_de_cote)."""
    genre = "urgent" if urgent else genre
    absence = vars(_core).get("_absence")
    if differable and absence is not None:      # « qu'est-ce que j'ai raté ? » : tu n'étais peut-être pas là pour l'entendre
        absence.noter(texte, sys._getframe(1).f_globals.get("__name__", ""), genre)
    if urgent:                          # (pousser=False : le module a déjà envoyé sa notification à boutons au téléphone)
        _core.pousser_alerte(texte, sauf_push=not pousser)
    niveau = "normal"
    if _core._proactif is not None:
        try:
            niveau = _core._proactif.niveau()
        except Exception:
            _core.logger.exception("Niveau de discrétion indisponible.")
    if niveau == "normal" or (niveau == "discret" and urgent):
        _core.parler(texte)
        return
    if niveau == "silence":
        _core.notifier(texte, genre)
    if differable and _core._proactif is not None:
        _core._proactif.differer(texte, urgent)


def _verifier_batterie_faible():
    if not _core.BATTERIE_DISPONIBLE:
        return
    batterie = _core.psutil.sensors_battery()
    if batterie is None:
        return
    faible = (not batterie.power_plugged) and batterie.percent <= _core.SEUIL_BATTERIE_FAIBLE
    if faible and not _core._etat_surveillance["alerte_batterie_envoyee"]:
        _core._alerter(_core.replique("batterie_faible", pct=round(batterie.percent)))
        _core._etat_surveillance["alerte_batterie_envoyee"] = True
    elif not faible:
        _core._etat_surveillance["alerte_batterie_envoyee"] = False
    # 2e palier, critique : on insiste une fois sous 8 %.
    critique = (not batterie.power_plugged) and batterie.percent <= 8
    if critique and not _core._etat_surveillance.get("alerte_batterie_critique"):
        _core._alerter(_core.replique("batterie_critique", pct=round(batterie.percent)), urgent=True)
        _core._etat_surveillance["alerte_batterie_critique"] = True
    elif not critique:
        _core._etat_surveillance["alerte_batterie_critique"] = False
    # Batterie pleine sur secteur : le petit conseil de majordome.
    pleine = batterie.power_plugged and batterie.percent >= 100
    if pleine and not _core._etat_surveillance.get("alerte_batterie_pleine"):
        _core._alerter(_core.replique("batterie_pleine"), differable=False, genre="info")
        _core._etat_surveillance["alerte_batterie_pleine"] = True
    elif not batterie.power_plugged:
        _core._etat_surveillance["alerte_batterie_pleine"] = False


def _verifier_espace_disque():
    if not _core.BATTERIE_DISPONIBLE:  # psutil requis pour les deux
        return
    try:
        usage = _core.psutil.disk_usage(os.path.expanduser("~"))
    except Exception:
        _core.logger.exception("Impossible de lire l'espace disque")
        return
    pourcentage_libre = 100 - usage.percent
    faible = pourcentage_libre <= _core.SEUIL_DISQUE_LIBRE_FAIBLE
    if faible and not _core._etat_surveillance["alerte_disque_envoyee"]:
        _core._alerter(_core.replique("disque_faible", pct=round(pourcentage_libre)))
        _core._etat_surveillance["alerte_disque_envoyee"] = True
    elif not faible:
        _core._etat_surveillance["alerte_disque_envoyee"] = False


def _verifier_nouveaux_fichiers():
    if not os.path.isdir(_core.DOSSIER_SURVEILLE):
        return
    try:
        fichiers_actuels = set(os.listdir(_core.DOSSIER_SURVEILLE))
    except Exception:
        _core.logger.exception("Impossible de lister le dossier surveillé")
        return
    if _core._etat_surveillance["fichiers_connus"] is None:
        # Premier passage : on mémorise l'existant sans alerter
        _core._etat_surveillance["fichiers_connus"] = fichiers_actuels
        return
    nouveaux = fichiers_actuels - _core._etat_surveillance["fichiers_connus"]
    _core._etat_surveillance["fichiers_connus"] = fichiers_actuels
    # fichiers temporaires de navigateur en cours de téléchargement : ignorés
    nouveaux = [n for n in nouveaux
                if not n.lower().endswith((".crdownload", ".part", ".tmp", ".download"))]
    if len(nouveaux) > 3:
        _core._alerter(f"Nouveau fichier détecté dans Téléchargements : {len(nouveaux)} fichiers "
                 f"viennent d'arriver{_core.interpellation()}.", differable=False, genre="info")
        return
    for nom in nouveaux:
        _core._alerter(f"Nouveau fichier détecté dans Téléchargements : {nom}.", differable=False, genre="info")


def _verifier_charge_systeme():
    """CPU ou mémoire saturés pendant deux relevés de suite (~2 min) :
    HAPPY le signale une fois, comme une alerte d'armure."""
    if not _core.BATTERIE_DISPONIBLE or getattr(_core, "_poste", None) is not None:
        return                                    # happy_poste prévient déjà, en nommant l'appli responsable
    try:
        cpu = _core.psutil.cpu_percent(interval=None)
        ram = _core.psutil.virtual_memory().percent
    except Exception:
        return
    for cle, valeur, seuil in (("cpu", cpu, 92), ("ram", ram, 92)):
        compteur = _core._etat_surveillance.setdefault(f"surcharge_{cle}", 0)
        if valeur >= seuil:
            _core._etat_surveillance[f"surcharge_{cle}"] = compteur + 1
            if compteur + 1 == 2:
                _core._alerter(_core.replique(f"surcharge_{cle}", pct=round(valeur)), differable=False)
        else:
            _core._etat_surveillance[f"surcharge_{cle}"] = 0


def _verifier_pause():
    minutes = int(_core.CONFIG.get("rappel_pause_minutes") or 0)
    if minutes <= 0:
        return
    ecoule = (time.monotonic() - _core._DEBUT_SESSION) / 60
    deja = _core._etat_surveillance.setdefault("pauses_rappelees", 0)
    if ecoule >= minutes * (deja + 1):
        _core._etat_surveillance["pauses_rappelees"] = deja + 1
        _core._alerter(_core.replique("pause", heures=_core._duree_lisible(ecoule)), differable=False, genre="info")


def cycle_surveillance():
    """Un passage de toutes les vérifications proactives."""
    if not _core.alertes_actives:
        return
    _core._verifier_batterie_faible()
    _core._verifier_espace_disque()
    _core._verifier_nouveaux_fichiers()
    _core._verifier_charge_systeme()
    _core._verifier_pause()


def demarrer_surveillance(arret: threading.Event):
    """Boucle de surveillance en arrière-plan (à lancer dans un thread dédié)."""
    threading.current_thread().name = "jarvis-surveillance"
    if os.environ.get("JARVIS_TEST"):                      # la batterie ou le disque du PC qui teste n'ont rien à dire dans un test ; cycle_surveillance() s'y vérifie à part
        return
    while not arret.is_set():
        try:
            _core.cycle_surveillance()
        except Exception:
            # une vérification en échec ne doit jamais couper la surveillance,
            # mais on la trace maintenant dans le log au lieu de l'avaler.
            _core.logger.exception("Erreur dans le cycle de surveillance")
        arret.wait(_core.INTERVALLE_SURVEILLANCE)
