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

Claquements : un petit détecteur écoute le micro (désactivé par défaut, Réglages › Audio).
Il reconnaît DEUX claquements secs à 0,15-0,8 s d'intervalle, dans une pièce calme ; la
musique, la voix ou les applaudissements ne le déclenchent pas. Il n'utilise aucune IA et
n'envoie rien sur Internet. Après un déclenchement, il se tait 2 minutes.
"""
import datetime
import re
import threading
import time
import unicodedata

_core = None
_etat = {"dernier": 0.0, "thread": None, "arret": None, "message": "", "detections": 0}
DELAI_REPOS = 120                     # secondes sans nouveau déclenchement après un accueil

_RE_RENTRE = re.compile(r"^(?:(?:hey |dis |ok )?(?:jarvis|kairo|happy)[ ,]+)?(?:je suis (?:rentre|rentree|de retour|a la maison|la)|"
                        r"me (?:revoila|voila)|c'est moi|bonsoir (?:jarvis|kairo|happy) je suis rentre|wake up,? daddy'?s home|"
                        r"(?:lance |demarre )?(?:la )?sequence d'accueil|welcome home)"
                        r"(?:[ ,]+(?:a la maison|chez moi|(?:jarvis|kairo|happy)|monsieur|enfin|ca y est))*$", re.I)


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
    return None


# ============================================================
# 2. LE DÉTECTEUR DE CLAQUEMENTS (numpy, sans IA)
# ============================================================
class DetecteurClaquements:
    """Reçoit des blocs audio (int16, 16 kHz, ~30 ms) ; renvoie True quand il entend un DOUBLE claquement.

    Version 5.7, réglée sur 1 200 sons réels (jeu de données ESC-50 : applaudissements, toux, éternuements,
    rires, clavier, coups à la porte). Chaque son brusque est examiné :
        * durée (au-dessus de 25 % de son pic) : un claquement dure ~6 ms, une toux ~30 ms ;
        * brillance (centre de gravité du spectre) : claquement ~1 700 Hz, toux ~800 Hz, coup à la porte ~350 Hz.
    Claquement net : brillance >= 1 200 Hz ET durée <= 20 ms (72 % des claquements, 6 % des toux, 0 % des coups
    à la porte) ; moins franc : >= 1 000 Hz et <= 26 ms, ou >= 2 000 Hz et <= 80 ms (pièce qui résonne) :
    86 % des claquements, 11 % des toux. Il faut deux claquements dont au moins un net. Puis la règle du DOUBLE : deux claquements espacés de 0,15 à
    0,8 s, et aucun autre son brusque dans la seconde d'avant, entre les deux ni dans la seconde qui suit (une frappe au
    clavier n'est jamais isolée, des applaudissements non plus), ni 3 sons brusques ou plus dans les 3 s d'avant."""

    PAS = 32                      # enveloppe toutes les 2 ms
    BRILLANCE_MIN, DUREE_MAX_MS = 1200.0, 20           # claquement « net »
    BRILLANCE_SOUPLE, DUREE_SOUPLE_MS = 1000.0, 26     # claquement « un peu moins franc »
    BRILLANCE_ECHO, DUREE_ECHO_MS = 2000.0, 80         # très brillant mais allongé par l'écho de la pièce

    def __init__(self, sensibilite: int = 50, taux: int = 16000, bloc: int = 480):
        import numpy as np
        s = max(0, min(100, int(sensibilite)))
        self.seuil = 0.045 * (0.25 ** (s / 50))   # niveau minimal (RMS sur 2 ms) : 0,045 .. 0,011 (défaut) .. 0,003
        self.taux = taux
        self.x = np.zeros(0, dtype=np.float32)    # derniers échantillons (≈ 1 s)
        self.origine = 0                          # n° d'échantillon du début de self.x
        self.vu = 0                               # n° de trame d'enveloppe déjà examinée
        self.env = np.zeros(0, dtype=np.float32)
        self.claps = []                           # instants (s) des claquements confirmés
        self.niveaux = {}                         # instant -> 1 (moins franc) ou 2 (net)
        self.journal = []                         # derniers sons brusques entendus (pour Réglages : « ce que j'ai entendu »)
        self.autres = []                          # instants (s) des autres sons brusques
        self.dernier_debut = -1.0

    def _evaluer(self, i: int):
        """Son brusque qui commence à la trame i : (instant, niveau) ; niveau 2 = claquement net,
        1 = claquement moins franc, 0 = autre chose (toux, voix, coup sourd…)."""
        import numpy as np
        env, P = self.env, self.PAS
        j = i + int(np.argmax(env[i:i + 10]))
        p = float(env[j])
        k = j
        while k < len(env) - 1 and env[k] > 0.25 * p and k - j < 60:
            k += 1
        duree = (k - j) * 2
        a = i * P - 32
        seg = self.x[max(0, a): a + 512]
        spec = np.abs(np.fft.rfft(seg * np.hanning(len(seg)))) ** 2
        f = np.fft.rfftfreq(len(seg), 1 / self.taux)
        brillance = float(np.sum(f * spec) / (np.sum(spec) + 1e-12))
        t = (self.origine + i * P) / self.taux
        niveau = self._niveau(brillance, duree)
        self.journal = (self.journal + [{"heure": time.strftime("%H:%M:%S"), "niveau": niveau,
                                         "brillance": int(brillance), "duree_ms": int(duree)}])[-5:]
        return t, niveau

    def _niveau(self, brillance: float, duree: float) -> int:
        if brillance >= self.BRILLANCE_MIN and duree <= self.DUREE_MAX_MS:
            return 2
        souple = ((brillance >= self.BRILLANCE_SOUPLE and duree <= self.DUREE_SOUPLE_MS)
                  or (brillance >= self.BRILLANCE_ECHO and duree <= self.DUREE_ECHO_MS))
        return 1 if souple else 0

    def ajouter(self, bloc) -> bool:
        import numpy as np
        P = self.PAS
        self.x = np.concatenate([self.x, np.asarray(bloc, dtype=np.float32) / 32768.0])
        n = len(self.x) // P
        self.env = np.sqrt(np.mean(np.square(self.x[:n * P].reshape(n, P)), axis=1))
        fond = float(np.median(self.env)) + 1e-5 if n else 1.0
        # on examine les trames qui ont assez d'avance derrière elles (80 ms) pour mesurer durée et brillance
        i = max(self.vu, 15)
        while i < n - 40:
            avant = float(self.env[i - 15:i - 3].mean()) + 1e-5
            e = float(self.env[i])
            if e > self.seuil and e > 8 * fond and e > 5 * avant and fond < 0.05:
                t, niveau = self._evaluer(i)
                if t - self.dernier_debut > 0.12:
                    (self.claps if niveau else self.autres).append(t)
                    if niveau:
                        self.niveaux[t] = niveau
                    self.dernier_debut = t
                i += 60                           # 120 ms : un seul événement par son
            else:
                i += 1
        self.vu = i
        # on garde ~1 s d'audio (les trames déjà examinées et un peu d'avance)
        trop = len(self.x) - self.taux
        if trop > 0:
            trop -= trop % P
            self.x, self.origine, self.vu = self.x[trop:], self.origine + trop, max(15, self.vu - trop // P)
        maintenant = (self.origine + len(self.x)) / self.taux
        self.claps = [c for c in self.claps if maintenant - c < 4.5]
        self.niveaux = {c: n for c, n in self.niveaux.items() if c in self.claps}
        self.autres = [c for c in self.autres if maintenant - c < 4.5]
        # deux claquements espacés de 0,15 à 0,8 s, rien d'autre autour, puis 1 s de calme
        if len(self.claps) >= 2:
            a, b = self.claps[-2], self.claps[-1]
            if maintenant - b >= 1.0:
                isoles = not [o for o in self.autres if a - 1.0 <= o <= b + 1.0] and not [c for c in self.claps[:-2] if c >= a - 1.0]
                # quelqu'un tape au clavier, bricole ou applaudit : trop de sons brusques dans les 3 s d'avant
                agitation = len([o for o in self.autres + self.claps[:-2] if a - 3.0 <= o < a - 1.0]) >= 3
                isoles = isoles and not agitation
                # au moins un des deux doit être un claquement net (deux sons « moins francs » : toux, rires…)
                isoles = isoles and max(self.niveaux.get(a, 0), self.niveaux.get(b, 0)) == 2
                self.claps = []
                return bool(0.15 <= b - a <= 0.8 and isoles)
        return False


def _ecouter(arret: threading.Event):
    """Boucle du détecteur : son propre flux micro, léger (16 kHz, blocs de 30 ms)."""
    try:
        import numpy as np
    except ImportError:
        _etat["message"] = "numpy manquant : claquements indisponibles."
        return
    while not arret.is_set():
        if not getattr(_core, "VOIX_DISPONIBLE", False):
            _etat["message"] = "Micro indisponible."
            arret.wait(30)
            continue
        try:
            det = DetecteurClaquements(int(_core.CONFIG.get("claquements_sensibilite", 50)))
            with _core._ouvrir_micro(sample_rate=16000, chunk_size=480) as source:
                _etat["message"] = "À l'écoute des claquements."
                while not arret.is_set():
                    bloc = np.frombuffer(source.stream.read(480), dtype=np.int16)
                    declenche = det.ajouter(bloc)
                    _etat["sons"] = det.journal
                    if declenche and time.time() - _etat["dernier"] > DELAI_REPOS:
                        _etat["detections"] += 1
                        threading.Thread(target=accueillir, args=("claquements",), daemon=True).start()
        except Exception as e:
            _etat["message"] = f"Micro indisponible pour les claquements ({str(e)[:60]}) : nouvel essai dans 30 s."
            _core.logger.warning("Claquements : %s", e)
            arret.wait(30)


def activer_claquements(actif: bool) -> dict:
    _core.CONFIG["claquements_actif"] = bool(actif)
    _core.sauvegarder_config()
    if _etat["arret"] is not None:
        _etat["arret"].set()
        _etat["arret"], _etat["thread"] = None, None
    if actif:
        arret = threading.Event()
        _etat["arret"] = arret
        _etat["thread"] = threading.Thread(target=_ecouter, args=(arret,), daemon=True, name="jarvis-claquements")
        _etat["thread"].start()
    else:
        _etat["message"] = ""
    return etat()


def etat() -> dict:
    return {"claquements": bool(_core.CONFIG.get("claquements_actif", False)),
            "sensibilite": int(_core.CONFIG.get("claquements_sensibilite", 50)),
            "mode": str(_core.CONFIG.get("accueil_mode", "accueil")), "message": _etat["message"],
            "detections": _etat["detections"], "sons": list(_etat.get("sons") or [])}


def regler(cle: str, valeur) -> dict:
    if cle == "claquements":
        return activer_claquements(bool(valeur))
    if cle == "sensibilite":
        _core.CONFIG["claquements_sensibilite"] = max(0, min(100, int(valeur or 50)))
        _core.sauvegarder_config()
        if _core.CONFIG.get("claquements_actif"):
            activer_claquements(True)                  # relance avec la nouvelle sensibilité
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
