"""
H.A.P.P.Y. -- « WELCOME HOME » : la séquence d'accueil (et les claquements de mains)
====================================================================================
Quand tu rentres : « Happy, je suis rentré », DEUX CLAQUEMENTS DE MAINS, ou ton téléphone
qui arrive à la maison (Réglages › Modes › Automatisations) déclenchent :

    1. l'animation de démarrage façon Iron Man, avec des lignes d'accueil à l'écran ;
    2. le mode « accueil » s'il existe (tes applis, ta musique d'entrée, le volume...),
       modifiable comme n'importe quel mode ;
    3. un message d'accueil court, sans IA (instantané) : salutation, heure, météo,
       ce qui reste à l'agenda aujourd'hui, mails non lus.

Claquements : désactivés par défaut (Réglages › Audio) ; le détecteur est dans happy_claquements.py, son réglage
guidé et la jauge en direct sont ici.
"""
import datetime
import math
import re
import threading
import time
import unicodedata

from happy_claquements import RAISONS, DetecteurClaquements

_core = None
_etat = {"dernier": 0.0, "thread": None, "arret": None, "message": "", "detections": 0}
DELAI_REPOS = 30                      # secondes sans nouveau déclenchement après un accueil

_RE_RENTRE = re.compile(r"^(?:(?:hey |dis |ok )?(?:jarvis|kairo|happy)[ ,]+)?(?:je suis (?:rentre|rentree|de retour|a la maison|la)|"
                        r"me (?:revoila|voila)|c'est moi|bonsoir (?:jarvis|kairo|happy) je suis rentre|wake up,? daddy'?s home|"
                        r"(?:lance |demarre )?(?:la )?sequence d'accueil|welcome home)"
                        r"(?:[ ,]+(?:a la maison|chez moi|(?:jarvis|kairo|happy)|monsieur|enfin|ca y est))*$", re.I)

_RE_CLAQUEMENTS = re.compile(r"\b(active|allume|reactive|desactive|coupe|eteins|arrete) (?:la detection des |l'ecoute des |les )claquements(?: de mains?)?$")


def _norm(t: str) -> str:
    t = unicodedata.normalize("NFD", str(t or "").lower())
    return re.sub(r"\s+", " ", "".join(c for c in t if unicodedata.category(c) != "Mn")).strip(" .!?")


# ============================================================
# 1. LE MESSAGE D'ACCUEIL (sans IA)
# ============================================================
def _salut() -> str:
    h = datetime.datetime.now().hour
    nom = ""
    try:
        p = _core.prenom_utilisateur()
        nom = f" {p}" if p else ""
    except Exception:
        pass
    if 5 <= h < 12:
        return f"Bonjour{nom}, bon retour."
    if 12 <= h < 18:
        return f"Bon retour{nom}."
    if 18 <= h < 23:
        return f"Bonsoir{nom}, bon retour à la maison."
    return f"Bon retour{nom}. Il se fait tard."


def lignes_accueil() -> list:
    """[(libellé, valeur, ok)] pour l'animation, et les phrases du message parlé."""
    lignes, phrases = [], [_salut()]
    maintenant = datetime.datetime.now()
    heure = f"{maintenant.hour} h {maintenant.minute:02d}"
    phrases.append(f"Il est {heure}.")
    lignes.append(("HEURE", heure, True))
    try:
        ville = _core.CONFIG.get("ville_par_defaut", "")
        meteo = _core.meteo_texte(ville) if ville else ""
        if meteo:
            phrases.append(meteo if meteo.endswith(".") else meteo + ".")
            temp = re.search(r"(-?\d+)\s*(?:°|degr)", meteo)
            lignes.append((f"MÉTÉO · {ville.upper()}", f"{temp.group(1)} °C" if temp else "OK", True))
    except Exception:
        lignes.append(("MÉTÉO", "INDISPONIBLE", False))
    extras = getattr(_core, "_extras", None)
    if extras is not None:
        try:
            agenda = extras.consulter_agenda("aujourd'hui")
            evts = [l.lstrip("- ").strip() for l in agenda.splitlines()[1:] if l.strip()]
            if agenda.startswith("Rien") or not evts:
                lignes.append(("AGENDA", "LIBRE", True))
                phrases.append("Rien d'autre à l'agenda aujourd'hui.")
            else:
                lignes.append(("AGENDA", f"{len(evts)} ÉVÉNEMENT{'S' if len(evts) > 1 else ''}", True))
                phrases.append(f"À l'agenda : {evts[0]}" + (f", et {len(evts) - 1} autre{'s' if len(evts) > 2 else ''}."
                                                           if len(evts) > 1 else "."))
        except Exception:
            pass
        try:
            if extras.mails_configures():
                texte = extras.lire_mails(3)
                n = re.search(r"(\d+)\s+(?:nouveaux?\s+)?mails?(?:\(s\))?\s+non\s+lus?", texte)
                k = int(n.group(1)) if n else (0 if re.search(r"aucun mail", texte, re.I) else None)
                if k is not None:
                    lignes.append(("MAILS", f"{k} NON LU{'S' if k > 1 else ''}", True))
                    if k:
                        phrases.append(f"{k} mail{'s' if k > 1 else ''} non lu{'s' if k > 1 else ''}.")
        except Exception:
            pass
    try:
        import json
        import os
        with open(os.path.join(_core.DOSSIER_DONNEES, "taches.json"), encoding="utf-8") as f:
            taches = [t for t in json.load(f) if isinstance(t, dict) and not t.get("fait")]
    except Exception:
        taches = []
    if taches:
        lignes.append(("TÂCHES", f"{len(taches)} EN ATTENTE", True))
    return lignes, phrases


def accueillir(source: str = "phrase", dire: bool = True) -> str:
    """La séquence complète. Renvoie le message d'accueil ; `dire=False` quand l'appelant le dira lui-même
    (un réflexe ou l'IA : sinon il serait prononcé deux fois)."""
    _etat["dernier"] = time.time()
    lignes, phrases = lignes_accueil()
    titre = "BON RETOUR" if 5 <= datetime.datetime.now().hour < 23 else "BONNE NUIT"
    try:
        _core.evenement_interface("accueil", titre=titre, lignes=[[a, b, c] for a, b, c in lignes])
    except Exception:
        pass
    # le mode « accueil » (applis, musique d'entrée, volume...) démarre pendant que HAPPY parle
    routines = getattr(_core, "OUTILS_DISPONIBLES", {})
    nom_mode = str(_core.CONFIG.get("accueil_mode", "accueil") or "accueil")
    lance = False
    if "lancer_routine" in routines and "lister_routines" in routines and nom_mode:
        try:
            if re.search(rf"\b{re.escape(_norm(nom_mode))}\b", _norm(routines["lister_routines"]())):
                threading.Thread(target=_lancer_mode, args=(nom_mode,), daemon=True, name="jarvis-accueil-mode").start()
                lance = True
        except Exception:
            _core.logger.exception("Accueil : mode « %s » introuvable.", nom_mode)
    message = " ".join(phrases)
    _core.logger.info("Séquence d'accueil (%s)%s.", source, f", mode « {nom_mode} »" if lance else "")
    if dire:
        try:
            _core.parler(message)
        except Exception:
            pass
    return message


def _lancer_mode(nom: str):
    try:
        _core.OUTILS_DISPONIBLES["lancer_routine"](nom=nom)
    except Exception:
        _core.logger.exception("Accueil : mode « %s » en échec.", nom)


def traiter_reflexe(t: str, original: str = ""):
    """« Happy, je suis rentré » → séquence d'accueil, sans passer par l'IA."""
    if _RE_RENTRE.match(_norm(original or t)):
        return accueillir("phrase", dire=False)
    m = _RE_CLAQUEMENTS.search(_norm(original or t))
    if m:
        oui = m.group(1) in ("active", "allume", "reactive")
        activer_claquements(oui)
        return ("Détection des claquements activée : claque deux fois des mains pour lancer l'accueil."
                if oui else "Détection des claquements désactivée.")
    return None


# ============================================================
# 2. LES CLAQUEMENTS DE MAINS (le détecteur est dans happy_claquements)
# ============================================================
CLAQUEMENTS_A_MESURER = 6             # réglage guidé : trois doubles claquements
_guide = {}                           # réglage guidé en cours


def _ecran(**donnees):
    """La jauge en direct : seulement pendant que Réglages › Audio est affiché."""
    if time.time() < _etat.get("jauge", 0.0):
        try:
            _core.evenement_interface("claquement", **donnees)
        except Exception:
            pass


def _pour_cent(volume: float) -> int:
    """Volume (0..1) en hauteur de jauge : 0 = -60 dB, 100 = micro saturé."""
    return max(0, min(100, round(100 + 100 / 60 * 20 * math.log10(max(volume, 1e-6)))))


def _detecteur():
    guide = bool(_guide)
    det = DetecteurClaquements(75 if guide else int(_core.CONFIG.get("claquements_sensibilite", 50)),
                               profil=None if guide else _core.CONFIG.get("claquements_profil"))
    det.libre = guide
    return det


def _guider(det):
    """Réglage guidé : 2,5 s de silence pour mesurer la pièce, puis trois doubles claquements."""
    maintenant = time.time()
    if _guide["etape"] == "silence":
        if maintenant >= _guide["fin"]:
            _guide.update(etape="claque", fond=float(sorted(det.e)[int(0.95 * len(det.e))]) if len(det.e) else 0.001,
                          fin=maintenant + 25, depuis=det.origine / det.taux + len(det.x) / det.taux)
        return
    for s in det.sons:
        if s["t"] > _guide["depuis"] and s["niveau"]:
            _guide["depuis"] = s["t"]
            _guide["claps"].append({c: s[c] for c in ("volume", "brillance", "duree", "etalement", "bandes")})
        elif s["t"] > _guide["depuis"]:                       # entendu, mais refusé : la conclusion dira pourquoi
            _guide["depuis"] = s["t"]
            _guide["refus"] = max(_guide.get("refus", 0.0), s["volume"])
    _guide["crete"] = max(_guide.get("crete", 0.0), float(det.e[-15:].max()) if len(det.e) else 0.0)
    if len(_guide["claps"]) >= CLAQUEMENTS_A_MESURER or maintenant >= _guide["fin"]:
        _conclure(_guide["claps"], _guide["fond"])


def _conclure(claps: list, fond: float) -> bool:
    """Enregistre quatre nombres (jamais le son) si les claquements mesurés sortent bien du bruit de la pièce."""
    crete = _guide.get("crete", 1.0)
    _guide.clear()
    _etat["refaire"] = True
    if claps:                                                  # une porte ou une voix pendant la mesure ne compte pas
        repere = sorted(x["volume"] for x in claps)[len(claps) // 2]
        claps = [x for x in claps if repere / 4 <= x["volume"] <= repere * 4]
    if len(claps) < 4:
        if crete < 0.0005:
            _etat["message"] = "Ce micro n'envoie presque aucun son, rien n'a changé. Choisis-en un autre dans « Micro », en haut de cette page."
        elif crete < 4 * fond:
            _etat["message"] = ("Le micro entend ta pièce, mais tes claquements n'en sortent pas : un antibruit les efface. Dans Windows, ouvre Paramètres › "
                                "Système › Son, choisis ton micro et coupe « Améliorations audio ». Rien n'a changé ici.")
        else:
            _etat["message"] = (f"J'ai entendu {len(claps)} claquements sur {CLAQUEMENTS_A_MESURER}, rien n'a changé. Relance le réglage et claque un peu plus "
                                "lentement, d'un coup sec.")
        return False
    milieu = {c: float(sorted(x[c] for x in claps)[len(claps) // 2]) for c in ("volume", "brillance", "duree", "etalement", "bandes")}
    if milieu["volume"] < 4 * fond:
        _etat["message"] = "Ta pièce est trop bruyante pour régler maintenant, rien n'a changé. Réessaie au calme."
        return False
    _core.CONFIG["claquements_profil"] = {**{c: round(v, 5) for c, v in milieu.items()}, "fond": round(fond, 5)}
    _core.CONFIG["claquements_sensibilite"] = 50
    _core.sauvegarder_config()
    _etat["message"] = "C'est réglé sur tes claquements. Essaie : claque deux fois des mains."
    _etat["essai"] = time.time() + 60
    return True


def _ecouter(arret: threading.Event):
    """Boucle du détecteur : son propre flux micro, léger (16 kHz, blocs de 30 ms)."""
    try:
        import numpy as np
    except ImportError:
        _etat["message"] = "numpy manquant : claquements indisponibles."
        return
    def attendre(secondes):
        """Avant un nouvel essai, sans faire patienter si tu choisis un autre micro."""
        micro, fin = _core.CONFIG.get("micro_index"), time.time() + secondes
        while not arret.wait(0.3) and time.time() < fin and _core.CONFIG.get("micro_index") == micro:
            pass

    while not arret.is_set():
        if not getattr(_core, "VOIX_DISPONIBLE", False):
            _etat["message"] = "Micro indisponible."
            _guide.clear()
            _ecran(muet=True)
            attendre(30)
            continue
        micro = _core.CONFIG.get("micro_index")
        try:
            with _core._ouvrir_micro(sample_rate=16000, chunk_size=480) as source:
                if getattr(source, "stream", None) is None:
                    raise OSError("ce micro ne s'ouvre pas")
                det, vus, blocs, pic, sature = _detecteur(), None, 0, 0.0, 0
                if not _guide and not _etat.get("essai"):
                    _etat["message"] = "À l'écoute des claquements."
                while not arret.is_set() and _core.CONFIG.get("micro_index") == micro:      # autre micro choisi : on le rouvre
                    if _etat.pop("refaire", False):
                        det, vus = _detecteur(), None
                    declenche = det.ajouter(np.frombuffer(source.stream.read(480), dtype=np.int16))
                    if arret.is_set():
                        return
                    _etat["bloc"] = time.time()
                    if _guide:
                        try:
                            _guider(det)
                        except KeyError:                                   # réglage relancé ou annulé pendant la mesure
                            pass
                        declenche = False
                    if det.journal and det.journal[-1] is not vus:
                        vus = det.journal[-1]
                        _etat["sons"] = det.journal
                        _ecran(son=vus["niveau"], raison=RAISONS.get(vus["raison"], ""))
                    pic, blocs = max(pic, float(det.e[-15:].max()) if len(det.e) else 0.0), blocs + 1
                    if blocs % 3 == 0:                                     # onze fois par seconde
                        _ecran(volume=_pour_cent(pic), seuil=_pour_cent(det.seuil_actuel()), guide=_etat_guide())
                        sature = sature + 1 if pic > 0.5 else 0
                        if sature == 33:                                   # trois secondes à fond : ce n'est pas une pièce
                            _etat["message"] = "Ce micro envoie un son très fort sans arrêt : choisis-en un autre, ou baisse son volume dans Windows."
                        pic = 0.0
                    if declenche:
                        _double_entendu()
                    if not _utile():
                        return
        except Exception as e:
            if arret.is_set():
                return
            _guide.clear()
            _etat["message"] = f"Micro indisponible pour les claquements ({str(e)[:60]}). Choisis-en un autre, ou attends : nouvel essai dans 30 s."
            _core.logger.warning("Claquements : %s", e)
            _ecran(muet=True)
            attendre(30)


def _utile() -> bool:
    """Le micro n'est écouté que si la fonction est activée, ou pendant un réglage ou un essai."""
    if _etat.get("essai", 0) and time.time() > _etat["essai"]:
        _etat["essai"] = 0
        _etat["message"] = ""
    return bool(_core.CONFIG.get("claquements_actif") or _guide or _etat.get("essai"))


def _double_entendu():
    if getattr(_core, "parle_pendant", None) and _core.parle_pendant(time.time() - 1.5):
        return                                                 # c'est peut-être la voix de HAPPY dans les enceintes
    _etat["detections"] += 1
    if _etat.get("essai"):                                     # essai : on le montre, sans lancer l'accueil
        _etat["message"] = "Reconnu : deux claquements. L'accueil n'est pas lancé pendant l'essai."
        _ecran(double="essai")
    elif time.time() - _etat["dernier"] > DELAI_REPOS:
        _ecran(double="accueil")
        threading.Thread(target=accueillir, args=("claquements",), daemon=True).start()
    else:
        _etat["message"] = "Reconnu, mais l'accueil vient d'avoir lieu : attends une demi-minute."
        _ecran(double="repos")


def _demarrer():
    fil = _etat["thread"]
    if fil is not None and fil.is_alive() and _etat["arret"] is not None and not _etat["arret"].is_set():
        _etat["refaire"] = True
        return
    arret = threading.Event()
    _etat["arret"] = arret
    _etat["thread"] = threading.Thread(target=_ecouter, args=(arret,), daemon=True, name="jarvis-claquements")
    _etat["thread"].start()


def activer_claquements(actif: bool) -> dict:
    _core.CONFIG["claquements_actif"] = bool(actif)
    _core.sauvegarder_config()
    _guide.clear()
    _etat["essai"] = 0
    if actif:
        _demarrer()
    else:
        if _etat["arret"] is not None:
            _etat["arret"].set()
        _etat["arret"], _etat["thread"], _etat["message"] = None, None, ""
    return etat()


def _etat_guide() -> dict:
    return {"etape": _guide.get("etape", ""), "entendus": len(_guide.get("claps", [])), "voulus": CLAQUEMENTS_A_MESURER}


def etat() -> dict:
    return {"claquements": bool(_core.CONFIG.get("claquements_actif", False)),
            "sensibilite": int(_core.CONFIG.get("claquements_sensibilite", 50)),
            "personnel": bool(_core.CONFIG.get("claquements_profil")), "guide": _etat_guide(), "essai": bool(_etat.get("essai")),
            "mode": str(_core.CONFIG.get("accueil_mode", "accueil")), "message": _etat["message"], "detections": _etat["detections"],
            "sons": [{**s, "raison": RAISONS.get(s["raison"], "")} for s in (_etat.get("sons") or [])]}


def regler(cle: str, valeur) -> dict:
    if cle == "claquements":
        return activer_claquements(bool(valeur))
    if cle == "sensibilite":
        _core.CONFIG["claquements_sensibilite"] = max(0, min(100, int(50 if valeur is None else valeur)))
        _core.sauvegarder_config()
        _etat["refaire"] = True
    elif cle == "jauge":                                       # la page affiche la jauge : elle le redit toutes les 2 s
        _etat["jauge"] = time.time() + 5
        if _utile() and _etat.get("bloc") and time.time() - _etat["bloc"] > 4 and time.time() - _etat.get("relance", 0) > 10:
            _etat["relance"] = time.time()                     # le micro ne répond plus (débranché, veille) : on repart avec un flux neuf
            _core.logger.warning("Claquements : le micro n'envoie plus rien, je le rouvre.")
            if _etat["arret"] is not None:
                _etat["arret"].set()
            _guide.clear()
            _demarrer()
    elif cle == "calibrer":
        _guide.clear()
        _guide.update(etape="silence", fin=time.time() + 2.5, claps=[])
        _etat["message"] = ""
        _demarrer()
    elif cle == "essayer":
        _etat["essai"] = time.time() + 60 if valeur else 0
        _etat["message"] = "Essai d'une minute : claque deux fois des mains, l'accueil ne se lancera pas." if valeur else ""
        if valeur:
            _demarrer()
    elif cle == "oublier":
        _core.CONFIG["claquements_profil"] = None
        _core.sauvegarder_config()
        _etat.update(refaire=True, message="Réglage d'origine remis.")
    elif cle == "mode":
        _core.CONFIG["accueil_mode"] = re.sub(r"\s+", " ", str(valeur or "accueil")).strip()[:40] or "accueil"
        _core.sauvegarder_config()
    elif cle == "tester":
        accueillir("test")
    return etat()


def _schema():
    return {"type": "function", "function": {
        "name": "sequence_accueil",
        "description": "Lance la séquence d'accueil « Welcome home » (animation, mode accueil, météo, agenda, mails) "
                       "quand l'utilisateur dit qu'il rentre à la maison.",
        "parameters": {"type": "object", "properties": {}, "required": []}}}


def enregistrer(core):
    import os
    import sys
    global _core
    _core = core
    core.CONFIG.setdefault("claquements_actif", False)
    core.CONFIG.setdefault("claquements_sensibilite", 50)
    core.CONFIG.setdefault("claquements_profil", None)          # réglage guidé : volume, brillance, durée, bruit de la pièce
    core.CONFIG.setdefault("accueil_mode", "accueil")
    core.OUTILS_DISPONIBLES["sequence_accueil"] = lambda **_: accueillir("ia", dire=False)
    if "sequence_accueil" not in {t["function"]["name"] for t in core.TOOLS}:
        core.TOOLS.append(_schema())
    if isinstance(getattr(core, "MODULES", None), list):
        core.MODULES.append(sys.modules[__name__])
    if isinstance(getattr(core, "GROUPES_OUTILS_MODULES", None), list):
        core.GROUPES_OUTILS_MODULES.append((r"rentr[ée]|de retour|à la maison|a la maison|accueil|welcome|daddy", {"sequence_accueil"}))
    if core.CONFIG.get("claquements_actif") and not os.environ.get("JARVIS_TEST"):
        activer_claquements(True)
