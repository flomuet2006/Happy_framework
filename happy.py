import os
import sys
import re
import json
import time
import atexit
import copy
import logging
import logging.handlers
import subprocess                         # gardé : idem (happy.subprocess)
import threading
import collections
import ctypes
import requests                           # gardé : les modules et les tests y accèdent par happy.requests
import itertools
import importlib.util

import happy_disque

# Numéro de version affiché/comparé par le vérificateur de mise à jour.
# IMPORTANT : garder cette valeur synchronisée avec la version de l'installeur dans
# installer.iss à chaque nouvelle release, sinon le vérificateur de mise
# à jour comparera une version obsolète.
VERSION_JARVIS = "10.5.0"
# Le numéro affiché suit la version majeure ; le troisième chiffre suit les correctifs distribués.
VERSION_AFFICHEE = ".".join(VERSION_JARVIS.split(".")[:2])


# Date de cette livraison : affichée en bas du menu, et comparée au lancement pour remplacer un HAPPY plus ancien resté ouvert.
LIVRAISON = "2026-12-25T19:40"


def version_lisible(v: str) -> str:
    """« 7.5 »"""
    p = str(v or "").split(".")
    if len(p) > 2 and p[2] not in ("", "0") and str(v) != VERSION_JARVIS:
        return f"{p[0]}.{p[1]} (correctif {p[2]})"
    return ".".join(p[:2]) or str(v)

# --- Imports optionnels : on ne plante pas si une lib manque ---
try:
    import pyttsx3
    TTS_DISPONIBLE = True
except ImportError:
    TTS_DISPONIBLE = False

# (La voix en ligne Microsoft Edge a été retirée en 4.9 : Microsoft refusait ses connexions
# (erreur 403). Voix : Piper, 100 % locale, puis la voix Windows en secours.)

# Piper : la présence du paquet est détectée sans charger onnxruntime.
# L'API et le moteur lourd ne sont importés qu'au premier besoin de synthèse.
PIPER_DISPONIBLE = False
PIPER_ERREUR = ""
PiperVoice = None
SynthesisConfig = None
try:
    PIPER_DISPONIBLE = importlib.util.find_spec("piper_tts") is not None
except (ImportError, ValueError):
    pass
_piper_charge = False
_verrou_chargement_piper = threading.Lock()


def _charger_module_piper() -> bool:
    global PIPER_DISPONIBLE, PIPER_ERREUR, PiperVoice, SynthesisConfig, wave, _piper_charge
    if _piper_charge:
        return True
    if not PIPER_DISPONIBLE:
        return False
    with _verrou_chargement_piper:
        if _piper_charge:
            return True
        try:
            import wave as _wave
            from piper_tts import PiperVoice as _PiperVoice
            try:
                from piper_tts import SynthesisConfig as _SynthesisConfig
            except ImportError:      # anciennes versions de piper-tts
                _SynthesisConfig = None
            wave, PiperVoice, SynthesisConfig = _wave, _PiperVoice, _SynthesisConfig
            _piper_charge = True
            return True
        except Exception as e:       # y compris DLL onnxruntime manquante
            PIPER_DISPONIBLE = False
            PIPER_ERREUR = repr(e)
            logger = logging.getLogger("jarvis")
            logger.warning("Chargement différé de Piper impossible : %s", e)
            return False

try:
    from playsound import playsound
    LECTURE_AUDIO_DISPONIBLE = True
except ImportError:
    LECTURE_AUDIO_DISPONIBLE = False

try:
    import speech_recognition as sr
    VOIX_DISPONIBLE = True
except ImportError:
    VOIX_DISPONIBLE = False

try:
    from groq import Groq
    IA_DISPONIBLE = True
except ImportError:
    IA_DISPONIBLE = False

try:
    from PIL import ImageGrab
    CAPTURE_DISPONIBLE = True
except ImportError:
    CAPTURE_DISPONIBLE = False

try:
    import psutil
    BATTERIE_DISPONIBLE = True
except ImportError:
    BATTERIE_DISPONIBLE = False

# Certaines commandes (volume, verrouillage) utilisent des API Windows.
WINDOWS = hasattr(ctypes, "windll")


# ============================================================
# LOGGING
# ------------------------------------------------------------
# Avant, beaucoup d'erreurs étaient avalées silencieusement
# (except Exception: pass) pour ne jamais interrompre l'assistant.
# On garde ce principe pour l'UTILISATEUR (jamais de crash visible),
# mais on note maintenant systématiquement l'erreur dans un fichier
# log pour pouvoir déboguer sans avoir à instrumenter le code à chaque
# fois qu'un truc coince.
#
# RotatingFileHandler plutôt que basicConfig(filename=...) : sans ça,
# happy.log grossit indéfiniment (des mois d'utilisation = un fichier
# énorme, long à ouvrir). Ici, dès que happy.log dépasse ~2 Mo, il est
# renommé happy.log.1 et un nouveau fichier vide est démarré ; on garde
# au maximum 3 archives (happy.log.1/.2/.3), soit ~8 Mo de logs max.
# ============================================================
import happy_accord
import happy_chemins                      # 6.5 : ~/.happy -> ~/.happy et Documents/HAPPY -> Documents/HAPPY (au 1er lancement)
import happy_coffre
import happy_secrets                      # 10.1 : les clés sont au coffre, plus dans config.json
DOSSIER_DONNEES = happy_chemins.dossier_donnees()
DOSSIER_DOCUMENTS = happy_chemins.dossier_documents()
os.makedirs(DOSSIER_DONNEES, exist_ok=True)

logger = logging.getLogger("jarvis")
logger.setLevel(logging.INFO)
_gestionnaire_log = logging.handlers.RotatingFileHandler(
    os.path.join(DOSSIER_DONNEES, "happy.log"),
    maxBytes=2_000_000,
    backupCount=3,
    encoding="utf-8",
)
_gestionnaire_log.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s"))
logger.addHandler(_gestionnaire_log)
# Repère dans le journal : permet de savoir de quelle version vient chaque erreur.
logger.info("HAPPY %s démarré.", VERSION_JARVIS)


def _appel_avec_retries(fonction, tentatives: int = 3, delai_initial: float = 1.0,
                         description: str = "", reessayer_si=None):
    """Exécute `fonction` (sans argument, typiquement une lambda) avec
    plusieurs tentatives et un délai croissant (backoff exponentiel)
    avant d'abandonner. Sert pour les appels réseau ponctuellement
    fragiles (météo, IA) : une coupure Wi-Fi d'une seconde ne doit pas
    faire échouer la commande si elle se rétablit juste après.
    `reessayer_si(exception) -> bool` permet de NE PAS réessayer une
    erreur définitive (clé invalide, modèle retiré...) : inutile de
    répéter trois fois un appel qui échouera forcément.
    Relève la dernière exception rencontrée si toutes les tentatives
    échouent."""
    derniere_erreur = None
    delai = delai_initial
    for tentative in range(1, tentatives + 1):
        try:
            return fonction()
        except Exception as e:
            derniere_erreur = e
            if reessayer_si is not None and not reessayer_si(e):
                break
            if tentative < tentatives:
                logger.warning(
                    f"{description or 'Appel réseau'} échoué "
                    f"(tentative {tentative}/{tentatives}) : {e}. "
                    f"Nouvel essai dans {delai:.1f}s."
                )
                time.sleep(delai)
                delai *= 2
    logger.error(
        "%s a échoué : %s", description or "Appel réseau", derniere_erreur
    )
    raise derniere_erreur


# ============================================================
# CONFIGURATION
# ============================================================
NOM_ASSISTANT = "HAPPY"
# IMPORTANT : os.environ.get() prend le NOM de la variable d'environnement,
# pas la clé elle-même. La clé doit être définie une seule fois dans les
# variables d'environnement Windows (nom : GROQ_API_KEY, valeur : ta clé
# gsk_...), jamais écrite en clair dans ce fichier.
# (CLE_API et client_ia sont initialisés plus bas, une fois config.json lu.)
MODELE_IA = "openai/gpt-oss-120b"  # modèle Groq par défaut (remplacé tout seul si Groq le retire : voir controler_modele)

# Applis courantes (Windows). Ajoute les tiennes ici.
APPLICATIONS = {
    "bloc-notes": "notepad.exe",
    "notepad": "notepad.exe",
    "calculatrice": "calc.exe",
    "explorateur": "explorer.exe",
    "cmd": "cmd.exe",
    "terminal": "cmd.exe",
    "paint": "mspaint.exe",
}

# Dossiers courants de l'utilisateur, accessibles via "ouvre [nom]"
DOSSIERS = {
    "bureau": "Desktop",
    "documents": "Documents",
    "téléchargements": "Downloads",
    "telechargements": "Downloads",
    "images": "Pictures",
}


# ============================================================
# CONFIG & MÉMOIRE PERSISTANTES
# ------------------------------------------------------------
# Deux fichiers JSON dans ~/.happy :
#   - config.json  : préférences (ville météo par défaut, mot de réveil...),
#                    SANS les clés : elles sont au coffre (happy_secrets).
#   - memoire.json : historique de conversation, pour que HAPPY se
#                    souvienne d'une session à l'autre (pas seulement
#                    pendant que le programme tourne).
# ============================================================
CHEMIN_CONFIG = os.path.join(DOSSIER_DONNEES, "config.json")
CHEMIN_MEMOIRE = os.path.join(DOSSIER_DONNEES, "memoire.json")

CONFIG_PAR_DEFAUT = {
    "ville_par_defaut": "Paris",
    "mot_reveil": "happy",
    "nom_assistant": "",             # 6.2 : comment TU appelles l'assistant (vide = HAPPY, le nom du logiciel)
    "alertes_actives": True,
    "vitesse_voix": 175,
    "cle_api_groq": "",
    # Routeur IA REBIRTH : l'activation du cerveau Ollama reste explicite.
    "routeur_ia_actif": False,
    # Modèle Groq choisi dans Réglages. Vide = modèle par défaut du code.
    "modele_ia": "",
    # IA principale : "" = Groq. Sinon un service connecté (gemini, mistral, openrouter, ollamacloud, nvidia, cloudflare, cohere, zai, deepseek) qui répond AVANT Groq.
    "ia_principale": "",
    # Fiabilité : HAPPY vérifie sur le web avant d'affirmer un fait, et dit « je ne sais pas » plutôt que d'inventer.
    "fiabilite_active": True,
    # Modèle de transcription (Groq Whisper) pour le mode conversation du téléphone.
    "modele_transcription": "whisper-large-v3-turbo",
    # Modèle de SECOURS : utilisé automatiquement si le modèle principal
    # échoue (limite de débit, modèle retiré, incident serveur). Vide =
    # pas de bascule.
    "modele_secours": "openai/gpt-oss-120b",
    "telephone_actif": False,         # accès depuis le téléphone (désactivé tant que tu ne l'actives pas)
    "telephone_port": 8765,           # port local relayé par Tailscale (tailscale serve)
    # Taille approximative (en jetons) au-delà de laquelle la jauge de
    # contexte passe au rouge et demande confirmation avant l'envoi.
    "budget_contexte_jetons": 12000,
    # Personnalité de majordome numérique : HAPPY appelle
    # l'utilisateur par ce prénom (vide = pas de prénom).
    "prenom_utilisateur": "",
    # Briefing parlé (heure, météo, état des systèmes) au premier
    # démarrage de la journée ; les autres démarrages = salut court.
    "briefing_demarrage": True,
    "dernier_briefing": "",
    # Rappel de pause après N minutes de session continue (0 = jamais).
    "rappel_pause_minutes": 120,
    # Mode Économie (PC modestes) : fond fixe, moins d'animations, caméra et gestes ralentis.
    # « _choisi » garde ton choix fait à la main (None = le Docteur PC décide selon le PC).
    "contraste_fort": False,        # Réglages › Système › Affichage : textes et traits plus marqués (web/palette.js)
    "effets_reduits": False,
    "effets_reduits_choisi": None,
    # URL optionnelle (ex: lien "raw" GitHub vers un fichier JSON
    # {"version": "1.1.0", "url": "...", "notes": "..."}) utilisée par le
    # vérificateur de mise à jour. Vide = fonctionnalité désactivée.
    "url_verification_maj": "https://github.com/flomuet2006/happy_release",
    "raccourci_global_actif": True,
    # "piper" = voix locale .onnx (hors-ligne) ; repli automatique sur la voix Windows.
    # "windows" = voix SAPI5 via pyttsx3.
    "voix_moteur": "homme",                # homme (la voix naturelle, happy_pocket), piper, kokoro ou windows
    "voix_effet": "aucun",                 # la présence de la voix d'homme, sans écho (happy_timbre) : aucun, leger ou marque
    "voix_grave_proposee": False,          # True : la voix d'homme est devenue celle de HAPPY une fois ; ensuite, ton choix reste
    "voix_homme_telechargement_auto": True,
    "presentation_musique": "auto",        # auto (ton fichier « Back in Black », sinon le rock original), originale ou aucune
    # Interrupteur dédié : si True (défaut), Piper passe AVANT tout autre moteur
    # dès que le modèle est trouvé, même si un ancien config.json contient
    # encore un ancien moteur.
    "utiliser_piper": True,
    # Réglages "naturel" de Piper (à ajuster à l'oreille) :
    # Profil « calme » (1.2.1) : débit plus lent, intonation plus plate et
    # régulière, vraies pauses entre les phrases -> moins de voix « agacée ».
    "voix_piper_longueur": 1.20,   # >1 = plus lent/posé (1.0 = rythme d'origine)
    "voix_piper_variation": 0.42,  # noise_scale : plus bas = intonation plus calme (0.3-1.0)
    "voix_piper_rythme": 0.50,     # noise_w : plus bas = débit plus régulier (0.3-1.0)
    "voix_piper_pause": 0.55,      # secondes de silence entre deux phrases
    # Marqueur du profil de voix appliqué (voir migration plus bas).
    "voix_profil": "calme_v1",
    # Les "!" font monter le ton et l'énergie de la voix : sans cela la voix
    # donne l'impression de s'énerver. True = lus comme des points.
    "voix_calmer_exclamations": True,
    # Modèle Piper : le fichier .onnx ET son .onnx.json doivent être dans
    # le même dossier.
    "voix_piper_modele": "",   # vide = recherche automatique (voir _trouver_modele_piper)
    # Coupe la phrase en cours dès qu'une nouvelle réponse arrive, au lieu
    # de les enchaîner. Évite l'effet "elle parle trop longtemps / en retard"
    # quand plusieurs réponses se succèdent rapidement.
    "couper_parole_precedente": True,
    # Longueur maximale (caractères) réellement PRONONCÉE. Le texte complet
    # reste affiché à l'écran ; seule la lecture vocale est raccourcie à la
    # dernière phrase complète sous cette limite. 0 = pas de limite.
    # Réduit fortement la latence (moins d'audio à générer) et les tirades.
    "longueur_max_parole": 320,
    # --- Voix fluide ---
    # La voix démarre dès la 1re phrase de la réponse au lieu d'attendre la fin
    # de la génération. False = ancien comportement (tout d'un coup).
    "voix_streaming": True,
    # --- Micro (Réglages > Audio) ---
    "micro_index": None,        # None = micro par défaut de Windows ; sinon numéro PyAudio
    "micro_sensibilite": 30,    # 0 (peu sensible) .. 100 (très sensible) ; 50 = réglage automatique tel quel ; 30 : ignore mieux les vidéos et la TV
    "maj_verifier_au_demarrage": True,   # cherche une nouvelle version quelques secondes après le lancement
    "voix_vitesse": 1.0,        # multiplicateur de débit (Réglages > Audio) : 1.0 = profil calme d origine
    # Après une réponse, HAPPY reste à l'écoute quelques secondes : plus
    # besoin de redire « Happy » pour enchaîner (modes vocal et veille).
    "conversation_continue": True,
    "conversation_tours_max": 5,     # échanges enchaînés sans redire « Happy » (0 = sans limite)
    "ecoute_voix_connues": True,     # veille et conversation : ignorer les voix inconnues (dès que ta voix est enregistrée)
    "conversation_delai_s": 8,
    # Dire « stop » / « tais-toi » pendant qu'il parle coupe sa voix.
    "interruption_vocale": True,
    # --- Mémoire à long terme (happy_memoire.py) ---
    "memoire_auto": True,            # apprend seul les préférences durables
    "memoire_auto_tous_les": 5,      # ... tous les N échanges
    "memoire_budget_contexte": 900,  # caractères max de souvenirs injectés (borné entre 300 et 3000)
    # --- Vision de l'écran (happy_vision.py) ---
    "vision_ecran_active": True,
    # --- Proactivité (happy_proactif.py) ---
    "proactif_actif": True,
    "proactif_suggestions": True,
    "proactif_bilan": True,
    "proactif_heure_bilan": "18:30",
    "langue": "fr",                      # "fr", "en"... ou "auto" : celle de Windows (happy_langue.py, Réglages › Général)
    "theme_couleur": "stark",            # un des 16 thèmes prêts, ou "perso:<id>" (Réglages › Général)
    "themes_perso": [],                  # [{id, nom, accent, second, fond}] créés dans l'atelier de couleurs
    "sequence_demarrage": True,          # animation de démarrage (clic pour la passer)
    "proactif_discret": True,        # se tait en réunion, reste discret en jeu
    # --- Réveil local « Hey Jarvis » (happy_reveil.py) : hors ligne, instantané ---
    "reveil_local": False,           # Réglages › Audio ; False = détection en ligne (Google) du mot de réveil
    "reveil_local_seuil": 0.5,       # 0.1 (très sensible) .. 0.95 (très strict)
    "reveil_local_modele": "",       # vide = « hey jarvis » ; ou chemin d'un modèle .onnx personnel
    # --- Réveil « Happy » avec Porcupine (happy_porcupine.py) : hors ligne, précis, instantané ---
    "reveil_porcupine": False, "porcupine_cle": "", "porcupine_modele": "", "porcupine_langue_pv": "",
    "porcupine_sensibilite": 0.6,
    # --- Index des fichiers (happy_fichiers.py) ---
    "index_fichiers_actif": True,
}


def _ecrire_json_atomique(chemin: str, donnees):
    """Écriture en une fois, refusée si le fichier vient d'être illisible (voir happy_disque)."""
    happy_disque.ecrire_json(chemin, donnees)


COPIE_CONFIG = os.path.join(DOSSIER_DONNEES, "config.derniere.json")     # derniers réglages valides, sans aucune clé
_config_au_depart = {}                                                    # réglages du démarrage si config.json n'a pas pu être lu


def _garder_copie_config(donnees: dict):
    """Garde ces réglages comme dernière version valide. Une clé restée en clair n'y est jamais recopiée."""
    try:
        happy_disque.ecrire_json(COPIE_CONFIG, {**donnees, **{k: "" for k in happy_secrets.en_clair(donnees)}}, prive=True)
    except Exception:
        logger.exception("Copie des réglages non gardée.")


def charger_config() -> dict:
    existait = os.path.exists(CHEMIN_CONFIG)
    donnees = happy_disque.lire_json(CHEMIN_CONFIG, None, dict)
    refuse = happy_disque.a_relire(CHEMIN_CONFIG)
    if donnees is not None:
        _garder_copie_config(donnees)
    elif existait or refuse:                    # abîmé (déjà mis de côté) ou refusé : la dernière version valide
        donnees = happy_disque.lire_json(COPIE_CONFIG, None, dict)
        happy_disque.EN_ATTENTE.append(
            "J'ai repris tes derniers réglages valides : vérifie-les dans Réglages." if donnees is not None else
            "Je n'ai pas de copie de tes réglages : j'ai repris ceux du départ. Vérifie-les dans Réglages.")
    # on complète avec les valeurs par défaut si le fichier existant
    # est incomplet (ex: mise à jour de HAPPY avec un nouveau réglage)
    config = happy_secrets.reunir({**CONFIG_PAR_DEFAUT, **(donnees or {})})
    _config_au_depart.clear()
    if refuse:
        _config_au_depart.update(copy.deepcopy(config))
    return config


def _rattraper_config():
    """config.json n'avait pas pu être lu au démarrage : on le relit, et on n'y change que ce que tu as réglé depuis."""
    if not happy_disque.a_relire(CHEMIN_CONFIG):
        return
    donnees = happy_disque.lire_json(CHEMIN_CONFIG, {}, dict, pour_ecrire=True)
    depuis = {k: v for k, v in CONFIG.items() if k not in _config_au_depart or v != _config_au_depart[k]}
    CONFIG.update(happy_secrets.reunir({**CONFIG_PAR_DEFAUT, **donnees}))
    CONFIG.update(depuis)
    _config_au_depart.clear()


def sauvegarder_config():
    try:
        _rattraper_config()
        donnees = happy_secrets.pour_le_disque(CONFIG)
        _ecrire_json_atomique(CHEMIN_CONFIG, donnees)
        _garder_copie_config(donnees)
    except Exception:
        logger.exception("Impossible d'écrire config.json.")


def recharger_config():
    """Après une restauration : relit config.json et le coffre dans CONFIG (les modules gardent le même
    dictionnaire). Une clé connue aujourd'hui et absente de la sauvegarde n'est pas perdue."""
    connues = {k: CONFIG[k] for k in happy_secrets.en_clair(CONFIG)}
    donnees = happy_secrets.reunir(happy_disque.lire_json(CHEMIN_CONFIG, {}, dict, pour_ecrire=True))
    CONFIG.update(donnees)
    CONFIG.update({k: v for k, v in connues.items() if not donnees.get(k)})
    sauvegarder_config()


CONFIG = charger_config()
# 10.1 : clés encore écrites dans config.json (version d'avant, réglage à la main) -> au coffre, tout de suite.
if happy_secrets.restes():
    _nombre = len(happy_secrets.restes())
    sauvegarder_config()
    logger.info("Coffre : %d clé(s) déplacée(s) hors de config.json.", _nombre)
try:
    happy_coffre.rechiffrer()
except OSError:
    logger.warning("Coffre illisible pour l'instant : rechiffrement remis au prochain lancement.")
# Migration du profil de voix : un config.json existant contient déjà les
# anciens réglages (voix plus nerveuse). On applique UNE fois le profil
# « calme » ; ensuite le marqueur évite d'écraser tes réglages manuels.
if CONFIG.get("voix_profil") != CONFIG_PAR_DEFAUT["voix_profil"]:
    for _cle in ("voix_piper_longueur", "voix_piper_variation", "voix_piper_rythme",
                 "voix_piper_pause", "voix_profil"):
        CONFIG[_cle] = CONFIG_PAR_DEFAUT[_cle]
    CONFIG["voix_calmer_exclamations"] = True
# Réglages de l'ancienne voix Edge (retirée en 4.9) : effacés de config.json.
for _cle in [k for k in CONFIG if k.startswith("voix_edge_")]:
    CONFIG.pop(_cle, None)
if CONFIG.get("voix_moteur") == "edge":
    CONFIG["voix_moteur"], CONFIG["utiliser_piper"] = "piper", True
    sauvegarder_config()
# 10.2 : HAPPY parle partout avec la voix grave de ses vidéos. Appliqué UNE fois ; Réglages › Audio permet d'en changer.
if not CONFIG.get("voix_grave_proposee"):
    CONFIG["voix_moteur"], CONFIG["voix_grave_proposee"] = "homme", True
if str(CONFIG.get("voix_moteur")).startswith("homme_"):      # les anciennes voix d'homme sont remplacées par la voix naturelle, sans retouche
    CONFIG["voix_moteur"], CONFIG["voix_effet"] = "homme", "aucun"
# Migration : les installations existantes ont l'ancien lien "raw" (ou un
# champ vide) dans config.json. On les bascule sur le dépôt GitHub : Happy
# lit alors la dernière Release, avec repli automatique sur version.json.
_ANCIENNE_URL_MAJ = ("https://raw.githubusercontent.com/flomuet2006/"
                     "jarvis_updates/main/version.json")
if CONFIG.get("url_verification_maj") in ("", _ANCIENNE_URL_MAJ, "https://github.com/flomuet2006/jarvis_updates",
                                          "https://github.com/flomuet2006/H.A.P.P.Y"):
    CONFIG["url_verification_maj"] = CONFIG_PAR_DEFAUT["url_verification_maj"]
MOT_REVEIL = CONFIG["mot_reveil"]


# 6.2 : le logiciel s'appelle HAPPY, mais chacun peut donner à SON assistant le nom qu'il veut (Réglages › Voix).
NOM_PRODUIT = "HAPPY"


def _nom_assistant_valide(nom) -> str:
    """Le nom nettoyé s'il est acceptable (2 à 20 caractères : lettres, chiffres, espace, point, tiret, apostrophe), sinon ""."""
    nom = re.sub(r"\s+", " ", str(nom or "")).strip()
    if re.fullmatch(r"[A-Za-zÀ-ÖØ-öø-ÿŒœ0-9][A-Za-zÀ-ÖØ-öø-ÿŒœ0-9 .'’-]{1,19}", nom) and re.search(r"[A-Za-zÀ-ÿ]", nom):
        return nom
    return ""


NOM_ASSISTANT = _nom_assistant_valide(CONFIG.get("nom_assistant")) or NOM_PRODUIT


def mot_appel(nom: str = None) -> str:
    """Le nom tel qu'on le prononce, en minuscules et sans points : « M.A.X. » -> « max »."""
    return re.sub(r"\s+", " ", re.sub(r"[.]", "", str(nom or NOM_ASSISTANT))).strip().lower()


def definir_nom_assistant(nom: str, reveil: bool = False) -> tuple:
    """Change le nom de l'assistant (réglage de l'utilisateur, jamais un outil de l'IA). Vide = revenir à HAPPY.
    `reveil` : utiliser aussi ce nom comme mot de réveil. Renvoie (ok, message)."""
    global NOM_ASSISTANT
    brut = str(nom or "").strip()
    propre = _nom_assistant_valide(brut)
    if brut and not propre:
        return False, "Nom invalide : 2 à 20 caractères (lettres, chiffres, espaces, points, tirets)."
    NOM_ASSISTANT = propre or NOM_PRODUIT
    CONFIG["nom_assistant"] = propre
    sauvegarder_config()
    message = f"Je m'appelle maintenant {NOM_ASSISTANT}."
    if reveil:
        if definir_mot_reveil(mot_appel()):
            message += f" Mot de réveil : « {MOT_REVEIL} »."
        else:
            message += " Ce nom ne peut pas servir de mot de réveil (3 à 20 lettres) : le mot de réveil n'a pas changé."
    return True, message


def appel_vers_kairo(texte: str) -> str:
    """« Nova, ouvre Spotify » -> « Happy, ouvre Spotify » quand l'assistant s'appelle Nova : tous les réflexes
    (qui reconnaissent « jarvis », « kairo » et « happy ») comprennent alors aussi le nom choisi."""
    mot = mot_appel()
    if not texte or mot in ("kairo", "jarvis", "happy") or len(mot) < 2:
        return texte
    motif = r"(?:" + r"\.?\s*".join(re.escape(c) for c in mot.replace(" ", "")) + r"\.?)"
    t = re.sub(r"^(\W*(?:hey |dis |ok )?)" + motif + r"(?=[\s,!?.:;]|$)", r"\1kairo", texte, flags=re.I)
    return re.sub(r"([\s,]+)" + motif + r"(\W*)$", r"\1kairo\2", t, flags=re.I)

# La clé API peut venir soit des réglages (saisie dans le panneau
# Réglages de la GUI, cas normal pour une personne qui installe via
# l'installeur, gardée au coffre), soit d'une variable d'environnement
# GROQ_API_KEY (repli pour un usage développeur/en ligne de commande).
# La valeur des réglages est prioritaire si les deux sont définies.
CLE_API = CONFIG.get("cle_api_groq") or os.environ.get("GROQ_API_KEY")
MODELE_IA_DEFAUT = MODELE_IA
MODELE_IA = CONFIG.get("modele_ia") or MODELE_IA_DEFAUT   # choisi dans Réglages
# Timeout explicite : par défaut le SDK attend 60 s ET refait 2 tentatives
# tout seul, puis _appel_avec_retries en refait 3 -> jusqu'à ~9 minutes
# d'écran "figé" sur une connexion qui rame. Ici : 25 s max par essai,
# et c'est _appel_avec_retries qui gère les nouvelles tentatives.
DELAI_IA_SECONDES = 25


import happy_ia as _m_ia                # 9.6 : appels à l'ia : modèles, bascule entre services, économie de jetons, déplacé dans happy_ia.py
_m_ia._core = sys.modules[__name__]
from happy_ia import (
    _creer_client_ia, definir_cle_api, lister_modeles_groq, _decomposer_modele, modele_plus_recent,
    tester_modele, retrait_definitif, classer_remplacants, remplacer_modele_retire, controler_modele,
    maj_auto_active, monter_de_version, choisir_modele_manuel, regler_maj_auto, secours_dynamiques,
    definir_modele_ia, nouvel_id, notifier, _statut_http, classer_erreur_ia, message_erreur_ia,
    _creer_avec_options, _modele_indisponible, _attente_quota, _candidats_modeles, _module_local,
    groq_sature, _signaler_une_fois, _module_secours, services_principaux, ia_principale,
    choix_ia_principale, definir_ia_principale, secours_pret, noter_sante, noter_bascule, ia_disponible,
    modele_arriere_plan, _modele_du_tour, _FluxTrace, creer_completion, _abreger_texte, _schemas_compacts,
    _outils_envoyes, _historique_pour_envoi, _limite_groq, _apprendre_limite_groq, _tenir_dans_le_budget,
    _texte_brut, _outils_pour, _echec_outils, _messages_sans_outils, _noter_modele_reel,
    _noter_performance_ia, _completion_outils,
    )


client_ia = _creer_client_ia(CLE_API) if (IA_DISPONIBLE and CLE_API) else None


# ------------------------------------------------------------
# MODÈLES GROQ : liste en direct, test, changement sans toucher au code
# ------------------------------------------------------------
_MOTS_NON_CHAT = ("whisper", "guard", "tts", "orpheus", "playai", "embed")


# ------------------------------------------------------------
# MODÈLE RETIRÉ PAR GROQ : remplacement automatique (5.12.2)
# ------------------------------------------------------------
# Groq retire régulièrement des modèles. Avant, HAPPY basculait sur un secours le temps d'une réponse,
# mais gardait le modèle mort comme modèle principal, et ses secours étaient écrits en dur (et mouraient
# aussi). Maintenant : il choisit lui-même le meilleur modèle encore proposé, le TESTE avec les outils,
# l'adopte, et te prévient.
PREFERENCES_MODELES = (                 # du plus souhaitable au moins souhaitable (motifs, sans la version)
    r"^openai/gpt-oss-120b$", r"^moonshotai/kimi-k2", r"^qwen/qwen\d", r"^meta-llama/llama-4-maverick",
    r"^llama-3\.3-70b", r"^openai/gpt-oss-20b$", r"^meta-llama/llama-4-scout", r"^deepseek",
)
_MOTS_PAS_CONVERSATION = ("compound", "prompt-guard", "allam", "saba", "-tts", "distil")
_REMPLACEMENT = {"en_cours": False, "dernier_controle": 0.0, "faits": {}}
CONTROLE_MODELE_S = 12 * 3600


# ------------------------------------------------------------
# APPEL IA CENTRALISÉ : erreurs lisibles, retries ciblés, modèle de secours
# ------------------------------------------------------------
# Avant : chaque appel pouvait partir jusqu'à 5 fois (3 essais avec
# reasoning_format, puis 2 sans), même pour une clé invalide qui ne
# pouvait QUE échouer. Désormais :
#   * on ne réessaie que les erreurs passagères (réseau, serveur) ;
#   * un paramètre optionnel refusé par un modèle est retenu pour ce
#     modèle et n'est plus jamais renvoyé (zéro appel perdu ensuite) ;
#   * limite de débit / modèle retiré / incident serveur -> bascule
#     automatique sur le modèle de secours (Réglages), signalée par un toast.
# ------------------------------------------------------------
toast_callback = None          # branché par la GUI : toast_callback(message, type)
_PARAMS_REFUSES = {}           # modèle -> {paramètres optionnels refusés}
_BASCULES_SIGNALEES = set()    # évite de répéter le même toast à chaque appel
_INDISPONIBLES = {}            # modèle -> instant où il a été vu « introuvable » (404)
DUREE_INDISPONIBLE_S = 3600    # on ne le retente pas avant ce délai
ATTENTE_QUOTA_MAX_S = 20       # on patiente jusqu'à 20 s si TOUS les modèles sont en limite de débit
# Modèles essayés automatiquement après celui de Réglages (ceux que ton compte
# n'a pas sont ignorés après un premier échec 404, sans réessayer à chaque fois).
MODELES_SECOURS_AUTO = ("openai/gpt-oss-120b", "qwen/qwen3.8-27b", "openai/gpt-oss-20b")

MESSAGES_ERREUR_IA = {
    "cle": "clé API Groq invalide ou révoquée. Vérifie-la dans Réglages.",
    "quota": "quota Groq atteint (limite de débit). Réessaie plus tard "
             "ou choisis un autre modèle dans Réglages.",
    "modele": "modèle IA indisponible ou retiré par Groq. Choisis-en un autre "
              "dans Réglages.",
    "serveur": "les serveurs Groq rencontrent un incident. Réessaie dans un instant.",
    "reseau": "impossible de joindre Groq (connexion lente ou coupée).",
    "contexte": "la demande est trop volumineuse pour le modèle. Retire des "
                "fichiers du contexte ou raccourcis le message.",
}


_ID = {"dernier": 0}
_verrou_id = threading.Lock()


# ------------------------------------------------------------
# Cerveau local (happy_local.py, Ollama) : outils communs
# ------------------------------------------------------------
_GROQ_SATURE_JUSQUA = 0.0
_SIGNALES = {}


# Santé du cerveau (6.0) : dernier état de chaque moteur + les bascules récentes, pour le tableau de santé.
SANTE_IA = {"groq": {"ok": None, "t": 0.0, "erreur": "", "categorie": ""}, "bascules": []}


# ------------------------------------------------------------
# Choix des outils envoyés à l'IA
# ------------------------------------------------------------
# Les 49 outils pèsent ~4 300 jetons par requête : sur un compte Groq gratuit
# (7 000 à 8 000 jetons/minute), deux demandes rapprochées suffisaient à
# déclencher la limite. On n'envoie donc que les outils utiles à la demande
# (socle + groupes détectés dans le message récent). Désactivable avec
# "outils_selection": false dans config.json.
# Socle RÉDUIT (chaque outil envoyé coûte des jetons à CHAQUE demande) : le reste
# n'est proposé que si la demande s'y rapporte (groupes ci-dessous).
_OUTILS_SOCLE = {
    "donner_heure", "donner_date", "obtenir_meteo", "lancer_minuteur",
    "lancer_application", "ouvrir_site", "rechercher_web", "retenir",
}
_GROUPES_OUTILS = (
    (r"minuteur|chrono|compte [àa] rebours|sonne", {"lister_minuteurs", "annuler_minuteur"}),
    (r"ferme|quitte|arr[êe]te (le|la|l.)|tue |kill", {"fermer_programme"}),
    (r"https?://|www\.|\bpage\b|article|\blien\b|site|lis[- ]moi|que dit", {"lire_page"}),
    (r"\d\s*[-+*/x×÷^%]\s*\d|calcul|combien font|racine|pourcentage|moyenne", {"calculer"}),
    (r"volume|\bson\b|plus fort|moins fort|muet|mute|monte|baisse", {"regler_volume"}),
    (r"musique|chanson|morceau|piste|lecture|pause|reprends|suivant|pr[ée]c[ée]dent|joue|spotify|youtube|vid[ée]o", {"controle_media", "regler_volume"}),
    (r"oubli|souvenir|retiens|tu sais|sais sur moi|m[ée]moire|rappelles?-toi|te souviens", {"oublier_souvenir", "lister_souvenirs"}),
    (r"note|t[âa]che|à faire|a faire|liste",
     {"ajouter_note", "lire_notes", "supprimer_note", "ajouter_tache", "lister_taches", "terminer_tache"}),
    (r"s[ée]lectionn|surlign|presse.papier|ce texte|ce passage|ce paragraphe|ce que j.ai copi|ce que j.ai [ée]crit|corrige ce|r[ée]sume ce|traduis ce",
     {"traiter_selection"}),
    (r"quand j.arrive|quand je rentre|quand je pars|quand je quitte|en partant|en rentrant|[àa] mon arriv[ée]e|[àa] mon retour",
     {"rappeler_selon_presence"}),
    (r"agenda|rendez|rappel|[ée]v[ée]nement|calendrier|planning|r[ée]union|demain|semaine|lundi|mardi|mercredi|jeudi|vendredi|samedi|dimanche|programme",
     {"ajouter_evenement", "consulter_agenda", "supprimer_evenement"}),
    (r"mail|courriel|message|envoie|envoyer|brouillon|contact|[ée]cris|r[ée]ponds|oui|confirme",
     {"lire_mails", "rediger_mail", "envoyer_mail_brouillon", "ajouter_contact"}),
    (r"batterie|processeur|cpu|m[ée]moire vive|ram|disque|syst[èe]me|ordinateur|\bpc\b|performance|diagnostic|luminosit|[ée]cran|regarde|vois|webcam|cam[ée]ra|tiens|montre|tenue|coiffure|habill|fen[êe]tre active",
     {"etat_batterie", "diagnostic_systeme", "infos_systeme", "regler_luminosite", "regarder_ecran", "regarder_webcam", "fenetre_active"}),
    (r"fichier|dossier|document|image|photo|vid[ée]o|bureau|t[ée]l[ée]chargement|pdf|ouvre|ouvrir",
     {"ouvrir_fichier", "ouvrir_dossier"}),
    (r"fen[êe]tre|minimis|maximis|premier plan|restaur|agrandi|r[ée]duis|c[ôo]te [àa] c[ôo]te",
     {"gerer_fenetre", "fenetre_active"}),
    (r"[ée]teins|[ée]teindre|extinction|red[ée]marr|veille|hibern|verrouill|d[ée]connect|alimentation|annule",
     {"demander_alimentation", "annuler_alimentation", "verrouiller_pc"}),
    (r"m[ée]t[ée]o|temps|pluie|pleuv|neige|soleil|chaud|froid|temp[ée]rature|week-?end|demain|parapluie|orage|vent",
     {"prevision_meteo"}),
    (r"devise|euro|dollar|livre|yen|franc|yuan|\b(usd|gbp|jpy|chf|cad|cny|aud)\b|change|convert|combien (font|fait|vaut|valent)|\$|€|£",
     {"convertir_devise"}),
    (r"actualit|actu\b|actus|news|journal|infos du jour",
     {"lire_actualites"}),
    (r"briefing|bilan|journ[ée]e|matin|activit[ée]|temps pass",
     {"briefing_du_matin", "bilan_de_journee", "activite_du_jour"}),
    (r"silenc|d[ée]range|concentration|alerte|proactiv|suggestion|discret",
     {"mode_silencieux", "regler_proactivite"}),
    (r"routine|\bmode\b|sc[ée]nario|encha[îi]nement|extinction|[ée]teindre",
     {"creer_routine", "lancer_routine", "lister_routines", "supprimer_routine", "annuler_extinction"}),
)


# Groupes ajoutés par les modules (missions, maison, fichiers...) : (motif, {outils}),
# ou (None, fonction(texte) -> {outils}) pour un choix dynamique (outils MCP).
GROUPES_OUTILS_MODULES = []


# ------------------------------------------------------------
# ÉCONOMIE DE JETONS (toutes les demandes, pas seulement les missions)
# ------------------------------------------------------------
# Groq limite les jetons d'ENTRÉE par minute (souvent 6 000 à 7 000 sur le palier
# gratuit). Une demande ordinaire en envoyait 6 000 à 7 000 à elle seule (30 outils
# décrits en long + historique avec des rapports de mission entiers) : une seconde
# demande dans la minute était refusée (erreur 429).
OUTIL_DESC_MAX = 200           # caractères de description par outil
PARAM_DESC_MAX = 70
HISTO_MESSAGE_MAX = 900        # caractères par ancien message envoyé
HISTO_TOTAL_MAX = 4500         # caractères d'historique envoyés au total
PART_REQUETE_ORDINAIRE = 0.5   # une demande vise au plus la moitié de la limite par minute
PART_REQUETE_MAX = 0.8         # au-delà, même les derniers échanges sont retirés
PART_OUTILS_AUTOUR = 0.2       # les outils que seuls les messages d'avant rappellent
HISTO_GARDE = 6                # messages récents toujours envoyés (trois échanges), pour ne pas perdre le fil...
HISTO_COURT = 220              # ... quitte à les raccourcir à tant de caractères


# ============================================================
# DÉTECTION DE CRASH + MODE SANS ÉCHEC
# ------------------------------------------------------------
# Principe : à chaque démarrage, on écrit "session_ouverte: true" dans
# session.json. Si le programme se ferme proprement (fermeture normale
# de la fenêtre, ou "quitte" en mode texte), on repasse ça à false. Si au
# démarrage suivant on retrouve "session_ouverte: true", ça veut dire que
# la dernière fois, personne n'a remis le drapeau à false -> le
# programme a probablement planté ou a été tué brutalement (fermeture
# forcée, coupure de courant, etc.).
#
# Un crash isolé arrive (bug ponctuel, coupure réseau pendant un appel
# critique...) et ne doit pas gêner l'utilisateur. Mais 3 crashs de
# suite sans qu'aucune session ne se termine proprement est le signe
# qu'un module pose un problème systématique (ex: clé API invalide qui
# fait planter l'appel IA, pilote micro cassé...). Dans ce cas, on
# démarre en "mode sans échec" : IA et reconnaissance vocale désactivées
# pour cette session, le temps de diagnostiquer (voir le Journal dans
# Réglages), avec un bouton pour tout réactiver manuellement une fois le
# souci résolu.
# ============================================================
CHEMIN_ETAT_SESSION = os.path.join(DOSSIER_DONNEES, "session.json")


import happy_demarrage as _m_demarrage                # 9.6 : démarrage sûr et mises à jour, déplacé dans happy_demarrage.py
_m_demarrage._core = sys.modules[__name__]
from happy_demarrage import (
    _lire_etat_session, _ecrire_etat_session, marquer_session_demarree, marquer_session_terminee,
    quitter_mode_sans_echec, _decouper_version, _version_plus_recente, _url_api_github, _lire_release_github,
    verifier_mise_a_jour, maj_installable, empreinte_de_confiance, telecharger_mise_a_jour, lancer_installation, _chemin_historique,
    )


AUTRE_VERSION = ""           # une phrase quand un HAPPY plus ancien se sert des mêmes données
CRASH_PRECEDENT_DETECTE = marquer_session_demarree()
if AUTRE_VERSION:
    logger.warning("%s", AUTRE_VERSION)
    happy_disque.EN_ATTENTE.append(AUTRE_VERSION)        # montré dès que l'interface est prête
SAFE_MODE_ACTIF = _lire_etat_session().get("crashs_consecutifs", 0) >= 3
atexit.register(marquer_session_terminee)

if SAFE_MODE_ACTIF:
    logger.warning(
        "Mode sans échec activé automatiquement après plusieurs plantages "
        "consécutifs : IA et reconnaissance vocale désactivées pour cette session."
    )
    client_ia = None


# ============================================================
# VÉRIFICATEUR DE MISE À JOUR
# ------------------------------------------------------------
# Optionnel : ne fait rien tant qu'aucune URL n'est configurée dans
# Réglages. L'URL doit pointer vers un petit fichier JSON public, par
# exemple hébergé en tant que "raw" GitHub, de la forme :
#   {"version": "1.1.0", "url": "https://.../Happy-Setup.exe",
#    "notes": "Correctifs divers"}
# ============================================================


PREFIXE_INSTALLEUR = ""      # renseigné par happy_serveur (version web)


def charger_memoire() -> list:
    try:
        donnees = happy_disque.lire_json(_chemin_historique(), [], list, en_memoire=True)
    except happy_disque.Illisible:                       # profil actif inconnu : sauvegarder_memoire relira
        return []
    # On écarte les messages vides ou mal formés : un seul message
    # assistant vide dans l'historique fait refuser TOUTES les
    # requêtes suivantes par l'API (erreur 400), donc "il ne répond plus".
    return [m for m in donnees
            if isinstance(m, dict) and m.get("role") in ("user", "assistant")
            and isinstance(m.get("content"), str) and m["content"].strip()]


def sauvegarder_memoire():
    global _historique_lu
    try:
        chemin = _chemin_historique()
        if not _historique_lu or happy_disque.a_relire(chemin):         # pas lue au démarrage : l'ancienne conversation d'abord
            avant = charger_memoire()
            if not happy_disque.a_relire(chemin):
                historique_conversation[:0] = avant
                _historique_lu = True
        _ecrire_json_atomique(chemin, historique_conversation[-HISTORIQUE_MAX:])
    except Exception:
        logger.exception("Impossible d'écrire memoire.json.")


# Moteur de synthèse vocale : l'import reste détecté au démarrage pour la
# compatibilité PyInstaller, mais le pilote Windows est initialisé au premier
# besoin. Les interfaces qui utilisent Piper ou restent silencieuses évitent
# ainsi le coût et les blocages possibles de pyttsx3.init() pendant le boot.
moteur_voix = None
_pyttsx3_init_tentee = False


def _initialiser_moteur_voix():
    global moteur_voix, _pyttsx3_init_tentee
    if moteur_voix is not None or not TTS_DISPONIBLE or _pyttsx3_init_tentee or os.environ.get("JARVIS_TEST"):      # un test ne parle jamais pour de vrai
        return moteur_voix
    _pyttsx3_init_tentee = True
    try:
        moteur_voix = pyttsx3.init()
        moteur_voix.setProperty("rate", CONFIG["vitesse_voix"])
    except Exception:
        logger.exception("Initialisation différée de pyttsx3 impossible : voix Windows désactivée.")
        moteur_voix = None
    return moteur_voix

# pyttsx3 n'est pas thread-safe : on protège son utilisation avec un verrou
# pour éviter les appels concurrents (ex: la GUI qui traite deux commandes
# dans deux threads différents en même temps).
verrou_voix = threading.Lock()
_pyttsx3_en_cours = threading.Event()


# ============================================================
# FONCTIONS DE BASE : parler / écouter
# ============================================================
# Si une interface graphique est branchée, elle redéfinit cette fonction
# pour afficher les messages dans sa propre fenêtre au lieu du terminal.
sortie_callback = None


import happy_voix as _m_voix                # 9.6 : voix : parler, écouter, niveaux audio, lecture en flux, déplacé dans happy_voix.py
_m_voix._core = sys.modules[__name__]
from happy_voix import (
    _sortie, _voix_langue, _sans_voix, _voix_systeme, _synthese_systeme, _langue_ecoute, _texte_pour_voix, arreter_parole, _avertir_une_fois, _dans_ma_langue, parler, _mots, je_parle, parle_pendant,
    attendre_fin_parole, _ma_voix, _noter_parole, est_echo, decider_interruption, prendre_interruption,
    _prononcer, _prononcer_sans_suivi, _trouver_modele_piper, voix_piper_presente, telecharger_voix_piper,
    _verifier_voix_piper_au_demarrage, _charger_voix_piper, _niveau_depuis_pcm16, _mesurer_micro,
    niveau_micro, _FluxMesure, _ouvrir_micro, _appliquer_sensibilite, lister_micros, definir_mot_reveil,
    _mesurer_source, _calculer_enveloppe_wav, niveau_parole, _reveil_ignore, _prevenir, _au_volume_du_mode,
    _jouer_fichier_audio,
    _synthese_piper_vers, _parler_piper, _sans_raisonnement_flux, DecoupeurPhrases, _piper_utilisable,
    LecteurPhrases, _observer_locuteur, reconnaitre, transcription_locale_obligatoire, _reconnaitre_texte,
    _est_interruption, _EcouteInterruption, surveiller_interruption, conversation_continue_active,
    est_fin_conversation, ecouter_suite, ecouter_micro, _detecteur_reveil, _seuil_reveil,
    _attendre_reveil_local, _attendre_reveil_porcupine, tester_reveil_porcupine, tester_reveil_local,
    analyser_reveil, calibrer_reveil, trouver_mot_reveil, _normaliser_reveil, _alternatives_google, _reveil_second_avis,
    attendre_mot_reveil,
    )


# Processus de lecture audio en cours. On le garde en référence
# pour pouvoir le COUPER instantanément quand une nouvelle réponse arrive.
_processus_audio = None
_verrou_processus = threading.Lock()

# Incrémenté à chaque arreter_parole() : les lecteurs en flux (LecteurPhrases)
# comparent leur génération à celle-ci et abandonnent ce qui leur reste à dire.
_GENERATION_PAROLE = 0
_local_lecteur = threading.local()     # lecteur en flux actif pour CE thread


_RE_EMOJI = re.compile(
    "["
    "\U0001F000-\U0001FAFF"   # emojis, pictogrammes, drapeaux, symboles
    "\u2190-\u21FF"           # flèches
    "\u2300-\u23FF"           # symboles techniques (⏰ ⌚ ...)
    "\u25A0-\u25FF"           # formes géométriques (▚ ▶ ...)
    "\u2600-\u27BF"           # divers symboles + dingbats (✅ ⚠ ✨ ...)
    "\u2900-\u297F\u2B00-\u2BFF"
    "\uFE00-\uFE0F\u200D\u20E3"  # sélecteurs de variante, ZWJ, keycap
    "\u2022\u00B7"            # puces
    "]+"
)


_avertissements_vus = set()


# ------------------------------------------------------------
# Conversation en temps réel (5.6) : ce que HAPPY vient de dire (filtre anti-écho), interruption
# naturelle (couper la parole), latence entre la fin de ta phrase et le premier son de HAPPY.
# ------------------------------------------------------------
_PAROLES_RECENTES = collections.deque(maxlen=12)        # (instant, mots) des dernières phrases prononcées
_INTERRUPTION = {"texte": "", "t": 0.0}                  # ce que tu as dit en coupant la parole à HAPPY
LATENCE = {"fin_parole": 0.0, "derniere_s": None, "mesures": collections.deque(maxlen=20)}
_CALIBRAGE = {"seuil": None, "t": 0.0}                   # niveau du bruit de fond, réutilisé 60 s


# 6.15 : HAPPY sait quand il parle, pour ne pas prendre sa propre voix (dans les enceintes) pour la tienne.
PAROLE = {"en_cours": 0, "debut": 0.0, "fin": 0.0}
_verrou_parole = threading.Lock()
MARGE_ECHO_S = 1.5                  # la pièce résonne encore un peu après la dernière syllabe


CHEMIN_AUDIO_PIPER = os.path.join(DOSSIER_DONNEES, "reponse_piper.wav")
_voix_piper = None
_chemin_voix_piper_chargee = None


# ------------------------------------------------------------
# Voix Piper absente ? HAPPY la télécharge lui-même (une seule fois, ~60 Mo),
# dans ~/.happy/voix. Source : les voix officielles de Piper (Hugging Face).
# ------------------------------------------------------------
URL_VOIX_PIPER = "https://huggingface.co/rhasspy/piper-voices/resolve/main/fr/fr_FR/tom/medium/fr_FR-tom-medium.onnx"
_telechargement_piper = {"en_cours": False, "pourcent": 0, "message": ""}


if not os.environ.get("JARVIS_TEST"):
    threading.Thread(target=_verifier_voix_piper_au_demarrage, daemon=True, name="jarvis-voix-piper-auto").start()


# ============================================================
# NIVEAUX AUDIO RÉELS (pour animer la sphère de l'interface)
# ------------------------------------------------------------
# Micro : on enveloppe le flux de speech_recognition pour mesurer le
# volume de chaque bloc lu, sans ouvrir un second flux sur le micro.
# Voix de HAPPY : pour un fichier .wav (Piper), on calcule à l'avance
# l'enveloppe de volume, que l'interface relit au rythme de la lecture.
# Pour la voix Windows (pyttsx3), niveau_parole() renvoie None et
# l'interface retombe sur son animation de remplacement.
# ============================================================
_niveau_micro_valeur = 0.0
_niveau_micro_heure = 0.0
_enveloppe_parole = None          # (heure_debut, [niveaux], pas_en_secondes)


# Fonctions f(chemin_wav, texte) prévenues juste AVANT que HAPPY ne prononce un WAV, et
# f(audio, texte) quand ta phrase vient d'être comprise.
CROCHETS_VOIX = []
CROCHETS_ECOUTE = []
# Posé pendant que HAPPY pourrait s'entendre dire « Happy » : le mot de réveil est ignoré.
SOURDINE_REVEIL = threading.Event()
# Bouton MUTE : micro coupé. Tant qu'il est posé, HAPPY n'écoute plus rien (ni mot de réveil, ni conversation,
# ni « stop » à la voix) ; il continue de répondre aux messages écrits. Posé/levé par happy_serveur.
MICRO_COUPE = threading.Event()
# Bouton STOP en plein traitement : la réponse en cours reste affichée mais n'est plus prononcée.
ARRET_TOUR = threading.Event()
# Bouton MUTE : voix de HAPPY coupée. Il répond toujours (texte affiché), mais ne prononce plus rien.
VOIX_COUPEE = threading.Event()


_TEXTE_WAV = {}          # chemin WAV -> texte qu'il contient (renseigné par la synthèse)


# ============================================================
# VOIX EN FLUX : la réponse est lue phrase par phrase PENDANT qu'elle se
# génère (au lieu d'attendre la fin de la réponse complète).
# ------------------------------------------------------------
#   IA (stream) -> DecoupeurPhrases -> LecteurPhrases
#                                      |- thread 1 : synthèse (Piper) de la phrase n+1
#                                      '- thread 2 : lecture de la phrase n
# Les deux threads se recouvrent : la phrase suivante est prête quand la
# précédente se termine, donc pas de blanc entre elles. Toute la cascade de
# repli existante (Piper -> voix Windows) est conservée.
# ============================================================
_MOTS_RAISONNEMENT = ("think", "thinking", "reasoning")


CHEMINS_AUDIO_FLUX = [os.path.join(DOSSIER_DONNEES, f"reponse_flux_{i}.wav") for i in range(4)]


# ------------------------------------------------------------
# Écoute pendant que HAPPY parle : « stop », « tais-toi »...
# ------------------------------------------------------------
_RE_STOP_VOCAL = re.compile(
    r"\b(?:stop|stoppe|tais[- ]toi|silence|chut|[çc]a suffit|arr[êe]te[- ]toi|arr[êe]te)\b")


# ------------------------------------------------------------
# Conversation continue : pas besoin de redire « Happy » à chaque tour
# ------------------------------------------------------------
_MOTS_SEULS_VALIDES = {"oui", "non", "merci", "stop", "ok", "continue", "répète", "repete",
                       "pourquoi", "comment", "quoi", "encore", "suite", "exactement", "parfait"}
_RE_FIN_CONVERSATION = re.compile(
    r"^\W*(?:(?:jarvis|kairo|happy)\W+)?(?:merci(?: beaucoup)?(?: (?:jarvis|kairo|happy))?|c'est tout|ce sera tout|ça sera tout|"
    r"non merci|rien d'autre|rien de plus|c'est bon|[àa] plus tard|[àa] tout [àa] l'heure|"
    r"stop|bonne nuit|termin[ée])\W*$")


# ------------------------------------------------------------
# Réveil LOCAL « Hey Jarvis » (happy_reveil.py) : rien ne part sur Internet
# tant que tu n'as pas appelé HAPPY, et la détection est instantanée.
# ------------------------------------------------------------
_REVEIL_INDISPONIBLE = object()


# ------------------------------------------------------------
# Calibrage du réveil local (5.7) : « dis Hey Jarvis 5 fois », puis « parle sans le dire »
# ------------------------------------------------------------
CALIBRAGE_REVEIL = {"etape": "", "message": "", "resultat": None}


# 6.1 : orthographes que Whisper donne souvent pour le mot de réveil (« Happy » s'écrit aussi « Cairo », « Kaïro »…).
_VARIANTES_REVEIL = {"kairo": ("kairo", "cairo", "kayro", "cayro", "kairos", "cairos", "kaero", "kahiro"),
                     # 6.4 : « Happy » prononcé à la française (« apy ») ; jamais « api » (mot courant en informatique)
                     "happy": ("happy", "happi", "hapi", "hapy", "appy", "appi", "heppy", "happie", "happey")}


# Transcriptions approximatives de « Happy » acceptées SEULEMENT en début de phrase.
_VARIANTES_DEBUT = {"happy": ("api", "apy", "apie", "epi", "epy", "abi", "rapi", "rappi", "rapy", "ahpi", "ahpy", "hepi",
                              "hapie", "happie", "appie", "eppy", "eppi", "heppi", "hapey", "happé", "happe", "apee",
                              "happys", "happis", "hapis", "appy", "apiz", "apis", "capy", "tapy", "tapi", "harpi", "harpy", "arpi", "lapi", "lapy", "rapis", "hapid")}


# ============================================================
# COMMANDES SYSTÈME
# ------------------------------------------------------------
# Ces fonctions sont utilisées de deux façons :
#   1. directement, par le routeur local rapide (traiter_commande) ;
#   2. comme "outils" que l'IA peut appeler elle-même (voir plus bas,
#      section TOOL CALLING) quand la commande est trop ambiguë pour
#      un simple matching de mots-clés.
# Chacune retourne maintenant une chaîne de résultat (en plus de parler),
# nécessaire pour renvoyer un résultat lisible à l'IA après exécution.
# ============================================================
import happy_commandes as _m_commandes                # 9.6 : commandes du pc, météo, devises, minuteurs, déplacé dans happy_commandes.py
_m_commandes._core = sys.modules[__name__]
from happy_commandes import (
    ouvrir_application, rechercher_web, fermer_application, ouvrir_dossier, _appuyer_touche_volume,
    monter_volume, baisser_volume, couper_son, verrouiller_session, capture_ecran, _cache_externe,
    meteo_texte, obtenir_meteo, _valeur_wttr, _index_jour, previsions_brutes, prevision_meteo, _nombre_fr, _code_devise,
    convertir_devise, duree_lisible_s, _nombres_en_chiffres, analyser_duree, _fin_minuteur, lancer_minuteur,
    minuteurs_actifs, lister_minuteurs, annuler_minuteur, annuler_minuteur_id, etat_batterie, donner_heure,
    donner_date,
    )


# explorer.exe est aussi le bureau et la barre des tâches de Windows :
# le tuer de force fait disparaître tout l'environnement graphique.
_PROCESSUS_PROTEGES = {"explorer.exe"}


# --- Volume : simulation des touches multimédia du clavier ---
_VK_VOLUME_MUTE = 0xAD
_VK_VOLUME_DOWN = 0xAE
_VK_VOLUME_UP = 0xAF
_KEYEVENTF_KEYUP = 0x0002


_CACHE_METEO = {}
_VERROU_CACHE_METEO = threading.Lock()
_CACHE_PREVISIONS = {}
_VERROU_CACHE_PREVISIONS = threading.Lock()


# ------------------------------------------------------------
# PRÉVISIONS MÉTÉO (wttr.in, format JSON, sans clé) : aujourd'hui + 2 jours
# ------------------------------------------------------------
_JOURS_SEMAINE = ("lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche")


# ------------------------------------------------------------
# CONVERSION DE DEVISES (taux de référence de la BCE via Frankfurter, sans clé)
# ------------------------------------------------------------
_DEVISES = {
    "euro": "EUR", "euros": "EUR", "€": "EUR", "dollar": "USD", "dollars": "USD", "$": "USD",
    "dollar américain": "USD", "dollars américains": "USD", "dollar canadien": "CAD",
    "dollars canadiens": "CAD", "dollar australien": "AUD", "livre": "GBP", "livres": "GBP",
    "livre sterling": "GBP", "£": "GBP", "yen": "JPY", "yens": "JPY", "franc suisse": "CHF",
    "francs suisses": "CHF", "yuan": "CNY", "yuans": "CNY", "roupie": "INR", "roupies": "INR",
    "won": "KRW", "real": "BRL", "reais": "BRL", "zloty": "PLN", "couronne suédoise": "SEK",
    "couronne norvégienne": "NOK", "couronne danoise": "DKK", "livre turque": "TRY",
    "peso mexicain": "MXN", "rand": "ZAR", "dollar de hong kong": "HKD", "dollar de singapour": "SGD",
}


# ------------------------------------------------------------
# MINUTEURS : plusieurs en parallèle, listables et annulables
# ------------------------------------------------------------
# Avant : un threading.Timer « lancé puis oublié » : impossible de savoir
# combien de temps il restait ou d'annuler un minuteur lancé par erreur.
_MINUTEURS = {}                     # numéro -> {"timer", "fin" (time.time), "libelle", "duree_s"}
_verrou_minuteurs = threading.Lock()
_compteur_minuteurs = itertools.count(1)
DUREE_MINUTEUR_MAX_S = 24 * 3600


_UNITES_FR = {"deux": 2, "trois": 3, "quatre": 4, "cinq": 5, "six": 6, "sept": 7, "huit": 8, "neuf": 9, "dix": 10,
              "onze": 11, "douze": 12, "treize": 13, "quatorze": 14, "quinze": 15, "seize": 16, "vingt": 20,
              "trente": 30, "quarante": 40, "cinquante": 50, "soixante": 60}


# ============================================================
# IA DE SECOURS (Groq) + MÉMOIRE DE CONVERSATION + TOOL CALLING
# ------------------------------------------------------------
# Avant : l'IA n'était qu'un fallback texte pour la conversation
# générale, et toutes les actions système passaient par un routeur
# regex séparé (fragile : une reformulation légère de la commande et
# plus rien ne matchait).
#
# Maintenant : quand une clé API est configurée, on donne à l'IA la
# liste des actions possibles ("outils") sous forme de schéma JSON.
# Le modèle décide lui-même s'il doit juste répondre, ou appeler une
# ou plusieurs fonctions (ex: "mets le volume à fond et lance un
# minuteur de 10 minutes" -> deux appels d'outils dans le même tour).
# C'est le modèle Groq qui interprète l'intention, plus une regex.
# ============================================================
HISTORIQUE_MAX = 12  # nombre de messages (user+assistant) conservés
historique_conversation = charger_memoire()
try:
    _historique_lu = not happy_disque.a_relire(_chemin_historique())
except happy_disque.Illisible:
    _historique_lu = False

# Table de dispatch nom_outil -> fonction Python réelle
OUTILS_DISPONIBLES = {
    "ouvrir_application": lambda nom: ouvrir_application(nom),
    "fermer_application": lambda nom: fermer_application(nom),
    "ouvrir_dossier": lambda nom: ouvrir_dossier(nom),
    "rechercher_web": lambda requete: rechercher_web(requete),
    "obtenir_meteo": lambda ville=None: obtenir_meteo(ville),
    "lancer_minuteur": lambda minutes=0, libelle="", secondes=0: lancer_minuteur(minutes, libelle, secondes),
    "lister_minuteurs": lambda: lister_minuteurs(),
    "annuler_minuteur": lambda numero=None, libelle="", tous=False: annuler_minuteur(numero, libelle, tous),
    "prevision_meteo": lambda ville=None, jour="": prevision_meteo(ville, jour),
    "convertir_devise": lambda montant, de, vers="EUR": convertir_devise(montant, de, vers),
    "etat_batterie": lambda: etat_batterie(),
    "donner_heure": lambda: donner_heure(),
    "donner_date": lambda: donner_date(),
    "diagnostic_systeme": lambda: diagnostic_systeme(),
}

# Schémas JSON décrivant chaque outil à l'IA (format function-calling
# compatible OpenAI/Groq).
TOOLS = [
    {"type": "function", "function": {
        "name": "ouvrir_application",
        "description": "Ouvre une application connue sur l'ordinateur (bloc-notes, calculatrice, explorateur, cmd, paint...).",
        "parameters": {"type": "object", "properties": {
            "nom": {"type": "string", "description": "Nom de l'application, ex: 'bloc-notes', 'calculatrice'."}
        }, "required": ["nom"]},
    }},
    {"type": "function", "function": {
        "name": "fermer_application",
        "description": "Ferme une application actuellement ouverte.",
        "parameters": {"type": "object", "properties": {
            "nom": {"type": "string", "description": "Nom de l'application à fermer."}
        }, "required": ["nom"]},
    }},
    {"type": "function", "function": {
        "name": "ouvrir_dossier",
        "description": "Ouvre un dossier utilisateur courant (bureau, documents, téléchargements, images).",
        "parameters": {"type": "object", "properties": {
            "nom": {"type": "string", "description": "Nom du dossier, ex: 'bureau', 'documents'."}
        }, "required": ["nom"]},
    }},
    {"type": "function", "function": {
        "name": "rechercher_web",
        "description": "Ouvre une recherche Google dans le navigateur pour une requête donnée.",
        "parameters": {"type": "object", "properties": {
            "requete": {"type": "string", "description": "Ce qu'il faut rechercher sur le web."}
        }, "required": ["requete"]},
    }},
    {"type": "function", "function": {
        "name": "obtenir_meteo",
        "description": "Donne la météo actuelle d'une ville. Si aucune ville n'est précisée par l'utilisateur, ne pas fournir le paramètre (une ville par défaut sera utilisée).",
        "parameters": {"type": "object", "properties": {
            "ville": {"type": "string", "description": "Nom de la ville, optionnel."}
        }},
    }},
    {"type": "function", "function": {
        "name": "lancer_minuteur",
        "description": "Lance un minuteur qui sonnera après une durée (plusieurs minuteurs peuvent tourner en même temps). Pour 1 h 30, minutes=90 ; pour 45 secondes, secondes=45.",
        "parameters": {"type": "object", "properties": {
            "minutes": {"type": "number", "description": "Durée en minutes (décimales acceptées)."},
            "secondes": {"type": "number", "description": "Secondes, ajoutées aux minutes (optionnel)."},
            "libelle": {"type": "string", "description": "Ce que le minuteur rappelle, ex: 'pâtes', 'pause'."}
        }},
    }},
    {"type": "function", "function": {
        "name": "lister_minuteurs",
        "description": "Liste les minuteurs en cours et le temps restant pour chacun.",
        "parameters": {"type": "object", "properties": {}},
    }},
    {"type": "function", "function": {
        "name": "annuler_minuteur",
        "description": "Annule un minuteur en cours : par son libellé, son rang (1 = celui qui sonne le plus tôt), ou tous. Sans paramètre : annule le seul minuteur en cours.",
        "parameters": {"type": "object", "properties": {
            "libelle": {"type": "string", "description": "Libellé (ou partie) du minuteur à annuler."},
            "numero": {"type": "integer", "description": "Rang dans la liste des minuteurs."},
            "tous": {"type": "boolean", "description": "True pour annuler tous les minuteurs."}
        }},
    }},
    {"type": "function", "function": {
        "name": "prevision_meteo",
        "description": "Prévisions météo pour aujourd'hui, demain, après-demain ou un jour de la semaine proche (3 jours maximum) : températures min/max, ciel, risque de pluie, vent. À utiliser pour « va-t-il pleuvoir demain », « quel temps ce week-end ». Pour la météo de l'instant, utiliser obtenir_meteo.",
        "parameters": {"type": "object", "properties": {
            "ville": {"type": "string", "description": "Ville, optionnelle (ville par défaut sinon)."},
            "jour": {"type": "string", "description": "'aujourd'hui', 'demain', 'après-demain' ou un nom de jour ('samedi'). Vide = les 3 jours."}
        }},
    }},
    {"type": "function", "function": {
        "name": "convertir_devise",
        "description": "Convertit un montant d'une devise à une autre au taux de référence du jour (BCE). Codes ISO ou noms courants (dollar, livre, yen, franc suisse).",
        "parameters": {"type": "object", "properties": {
            "montant": {"type": "number", "description": "Montant à convertir."},
            "de": {"type": "string", "description": "Devise de départ, ex: 'USD' ou 'dollar'."},
            "vers": {"type": "string", "description": "Devise d'arrivée (EUR par défaut)."}
        }, "required": ["montant", "de"]},
    }},
    {"type": "function", "function": {
        "name": "etat_batterie",
        "description": "Donne le niveau de batterie actuel de l'appareil.",
        "parameters": {"type": "object", "properties": {}},
    }},
    {"type": "function", "function": {
        "name": "donner_heure",
        "description": "Donne l'heure actuelle.",
        "parameters": {"type": "object", "properties": {}},
    }},
    {"type": "function", "function": {
        "name": "diagnostic_systeme",
        "description": "Rapport d'état de l'ordinateur : batterie, processeur, mémoire, disque, temps d'allumage, état de HAPPY.",
        "parameters": {"type": "object", "properties": {}},
    }},
    {"type": "function", "function": {
        "name": "donner_date",
        "description": "Donne la date du jour.",
        "parameters": {"type": "object", "properties": {}},
    }},
]

MAX_TOURS_OUTILS = 4  # garde-fou contre une éventuelle boucle d'appels d'outils

# ------------------------------------------------------------
# POINTS D'EXTENSION pour les modules ci-dessous (chacun s'enregistre lui-même) :
#   MODULES               : modules offrant nouveau_tour() / traiter_reflexe(t, texte)
#                           / traiter_local(t) -- appelés par traiter_commande ;
#   CONTEXTES_VOIX        : fonctions f(question) -> texte ajouté au prompt vocal ;
#   HOOKS_APRES_ECHANGE   : fonctions f(question, reponse) appelées après chaque
#                           réponse de l'IA (apprentissage de la mémoire...).
# ------------------------------------------------------------
MODULES = []
CONTEXTES_VOIX = []
HOOKS_APRES_ECHANGE = []
# Fonctions f(nom, arguments, resultat, ok, duree_ms) appelées après chaque outil exécuté
# par l'IA (journal d'évolution : quels outils, réussis ou non -- jamais le contenu des résultats).
HOOKS_OUTIL = []
# Fonctions f(question) -> réponse ou None, appelées AVANT l'IA : « mon modèle » (happy_modele)
# y traite lui-même une commande quand il en est capable ; None = l'IA répond comme d'habitude.
INTERCEPTEURS_QUESTION = []
# Fonctions f(type_, donnees: dict) : événements pour l'interface (ex. l'animation « Welcome home »).
# happy_serveur y branche la diffusion vers la page web.
HOOKS_INTERFACE = []


import happy_conversation as _m_conversation                # 9.6 : conversation avec l'ia, mémoire du fil et appels d'outils, déplacé dans happy_conversation.py
_m_conversation._core = sys.modules[__name__]
from happy_conversation import (
    evenement_interface, signaler_changement_groupe, pousser_alerte, _importer_pc, _importer_memoire,
    _importer_vision, _importer_proactif, _importer_recherche, _importer_selection, _importer_profils,
    _importer_routines, _importer_push, _importer_ecoute, _importer_local, _importer_ai_router,
    _importer_orchestrateur, _importer_missions, _importer_domotique, _importer_fichiers, _importer_google,
    _importer_telegram, _importer_mcp, _importer_evolution, _importer_semantique, _importer_gestes, _importer_langue, _importer_modes,
    _importer_social, _importer_notes, _importer_securite, _importer_veille, _importer_navigateur,
    _importer_pieces, _importer_modeles3d, _importer_hologramme, _importer_locuteurs, _importer_allumage, _importer_consignes, _importer_bilan,
    _importer_explication, _importer_portfolio, _importer_applis, _importer_conseil, _importer_python_isole, _importer_revision,
    _importer_vigie, _importer_archives, _importer_competences, _importer_docteur, _importer_agent,
    _importer_fournisseurs, _importer_passerelle, _importer_quotidien, _importer_reseau, _importer_serveur_mcp, _importer_visage, _importer_partage, _importer_emploi, _importer_poste, _importer_temps_reel, _importer_images,
    _importer_kokoro, _importer_pocket, _importer_hud, _importer_copilote, _importer_bureau, _importer_connaissances, _importer_whatsapp, _importer_focus,
    _importer_accueil, _importer_registre, _importer_confiance, _importer_journal, _importer_retours, _importer_projets, _importer_dev, _importer_scene, _importer_point, _importer_courrier, _importer_absence, _importer_filmer, _importer_modele, _importer_taches_fond, _importer_equipe, _importer_github, _importer_publication, _brancher, contextes_memoire, contexte_memoire,
    _contextes_voix, _apres_echange, noter_dit, oublier_fil, _fil_complet, effacer_memoire, voix_piper_disponible, voix_wav, transcrire_audio,
    repondre_a_distance, _limiter_resultat, _executer_appel_outil, _executer_outils, _cle_appel,
    _reponse_finale_sans_outils, _tour_en_flux, demander_a_lia, _calcul_direct,
    )
# Fonctions f(texte) appelées pour les alertes à pousser sur le téléphone
# (minuteur terminé, rappel d'agenda, rappel de présence, batterie critique).
# Avant : happy_push s'y accrochait, mais la liste n'existait pas -> aucune
# notification ne partait, et l'abonnement depuis le téléphone échouait.
HOOKS_PUSH = []
# Données partagées entre les PC du groupe (happy_groupe) par d'autres modules :
# {nom: (exporter() -> dict, fusionner(dict))}. Ex. : le bot Telegram et ses autorisations.
PARTAGES_GROUPE = {}


# Outils supplémentaires (notes, tâches, agenda/rappels, mails, actualités,
# calcul, système, briefing) : voir happy_outils.py. Si ce module a un
# souci, Happy démarre quand même, simplement sans ces outils.
try:
    import happy_outils as _extras
    _extras.enregistrer(sys.modules[__name__])
except Exception:
    _extras = None
    logger.exception("Chargement de happy_outils impossible : outils supplémentaires désactivés.")


DERNIER_ROUTAGE = {"modele": "", "raison": "", "t": 0.0}


_pc = _brancher("happy_pc", _importer_pc)
_memoire = _brancher("happy_memoire", _importer_memoire)
_vision = _brancher("happy_vision", _importer_vision)
_proactif = _brancher("happy_proactif", _importer_proactif)
_recherche = _brancher("happy_recherche", _importer_recherche)
_routines = _brancher("happy_routines", _importer_routines)
_profils = _brancher("happy_profils", _importer_profils)
_selection = _brancher("happy_selection", _importer_selection)
_push = _brancher("happy_push", _importer_push)
_ai_router = _brancher("happy_ai_router", _importer_ai_router)
_orchestrateur = _brancher("happy_orchestrateur", _importer_orchestrateur)
_local = (_brancher("happy_local", _importer_local)
          if CONFIG.get("routeur_ia_actif") is True else None)
_ecoute = _brancher("happy_ecoute", _importer_ecoute)              # transcription vocale locale (Whisper)
_missions = _brancher("happy_missions", _importer_missions)        # missions autonomes en arrière-plan
_domotique = _brancher("happy_domotique", _importer_domotique)     # la maison (Home Assistant)
_fichiers = _brancher("happy_fichiers", _importer_fichiers)        # index et recherche dans les documents
_google = _brancher("happy_google", _importer_google)              # Gmail + Google Agenda
_telegram = _brancher("happy_telegram", _importer_telegram)        # parler à HAPPY depuis Telegram
_mcp = _brancher("happy_mcp", _importer_mcp)                       # outils externes (protocole MCP)
_evolution = _brancher("happy_evolution", _importer_evolution)     # HAPPY se perfectionne (avec ton accord)
_modele = _brancher("happy_modele", _importer_modele)              # MON modèle : créé de zéro, entraîné chaque nuit
_accueil = _brancher("happy_accueil", _importer_accueil)           # « Welcome home » : accueil, claquements de mains
_focus = _brancher("happy_focus", _importer_focus)                 # mode concentration (Pomodoro)
_whatsapp = _brancher("happy_whatsapp", _importer_whatsapp)        # messages WhatsApp préparés (envoyés par toi)
_connaissances = _brancher("happy_connaissances", _importer_connaissances)   # dossier « À retenir »
_hud = _brancher("happy_hud", _importer_hud)                       # HUD holographique (petit panneau au premier plan)
_kokoro = _brancher("happy_kokoro", _importer_kokoro)              # voix Kokoro (locale, plus naturelle)
_pocket = _brancher("happy_pocket", _importer_pocket)      # la voix naturelle de HAPPY et de ses vidéos (locale)
_images = _brancher("happy_images", _importer_images)              # génération d'images (« dessine-moi… »)
_gestes = _brancher("happy_gestes", _importer_gestes)              # contrôle par gestes (webcam)
_langue = _brancher("happy_langue", _importer_langue)              # langue de l'interface et des réponses (français par défaut)
_modes = _brancher("happy_modes", _importer_modes)                 # modes de vie (Perso, Travail, Concentration, Silence, Nuit)
_social = _brancher("happy_social", _importer_social)              # réseaux sociaux (publication après ton « oui »)
_notes = _brancher("happy_notes", _importer_notes)                 # notes de cours, résumés de vidéos YouTube
_securite = _brancher("happy_securite", _importer_securite)        # protocole sécurité (PC surveillé en ton absence)
_veille = _brancher("happy_veille", _importer_veille)              # veille et alertes (prix, pages, sorties)
_navigateur = _brancher("happy_navigateur", _importer_navigateur)  # agent navigateur (s'arrête avant tout paiement)
_pieces = _brancher("happy_pieces", _importer_pieces)     # les pièces des modèles 3D : les nommer, les appeler à la voix
_modeles3d = _brancher("happy_modeles3d", _importer_modeles3d)     # modèles 3D : chercher, installer, créer, collection
_hologramme = _brancher("happy_hologramme", _importer_hologramme)  # hologramme 3D (globe, objets, fenêtres, mains)
_locuteurs = _brancher("happy_locuteurs", _importer_locuteurs)    # reconnaître qui parle (empreinte vocale locale)
_temps_reel = _brancher("happy_temps_reel", _importer_temps_reel)  # réglages de la conversation en temps réel
_consignes = _brancher("happy_consignes", _importer_consignes)     # 6.0 : consignes permanentes + heures calmes
_bilan = _brancher("happy_bilan", _importer_bilan)                 # 6.0 : bilan de la semaine (dimanche soir)
_docteur = _brancher("happy_docteur", _importer_docteur)          # 6.0 : Docteur PC (mesures, réparations vérifiées)
_agent = _brancher("happy_agent", _importer_agent)                 # 6.0 : tâches en plusieurs étapes, plan validé par toi
_competences = _brancher("happy_competences", _importer_competences)
_archives = _brancher("happy_archives", _importer_archives)
_semantique = _brancher("happy_semantique", _importer_semantique)  # recherche sémantique locale partagée
_vigie = _brancher("happy_vigie", _importer_vigie)
_revision = _brancher("happy_revision", _importer_revision)
_python_isole = _brancher("happy_python_isole", _importer_python_isole)
_conseil = _brancher("happy_conseil", _importer_conseil)
_explication = _brancher("happy_explication", _importer_explication)   # 6.6 : vidéos explicatives animées (motion design)
_portfolio = _brancher("happy_portfolio", _importer_portfolio)   # portfolio BTS SIO complet (mode Atelier, voix, chat)
_projets = _brancher("happy_projets", _importer_projets)         # la liste de tes projets (Projets et Atelier)
_dev = _brancher("happy_dev", _importer_dev)                     # HAPPY-DEV : développer en discutant, y compris HAPPY
_scene = _brancher("happy_scene", _importer_scene)               # 10.2 : la scène de l'atelier (« t'es là ? ») et « présente-toi »
_point = _brancher("happy_point", _importer_point)               # 10.2 : « fais-moi un point », mis en scène autour du noyau
_courrier = _brancher("happy_courrier", _importer_courrier)      # les derniers mails, et la réponse à l'écran avant l'envoi
_absence = _brancher("happy_absence", _importer_absence)         # « qu'est-ce que j'ai raté ? »
_filmer = _brancher("happy_filmer", _importer_filmer)            # « filme mon écran » : l'écran et le micro, en vidéo
_journal = _brancher("happy_journal", _importer_journal)         # journal des actions : ce que HAPPY a fait, refusé ou manqué
_retours = _brancher("happy_retours", _importer_retours)         # erreurs des utilisateurs, envoyées au créateur s'ils acceptent
_confiance = _brancher("happy_confiance", _importer_confiance)   # adresses fabriquées, fichiers actifs, infos privées
_registre = _brancher("happy_registre", _importer_registre)      # registre unique : niveau de risque + confirmation par outil
_copilote = _brancher("happy_copilote", _importer_copilote)      # HAPPY voit ton écran et agit avec la souris et le clavier (« oui » avant tout envoi)
_bureau = _brancher("happy_bureau", _importer_bureau)            # « ouvre Word et explique-moi… » : Word, PowerPoint, Excel, Bloc-notes
_taches_fond = _brancher("happy_taches_fond", _importer_taches_fond)   # tâches de fond : HAPPY travaille seul, « oui » avant tout geste irréversible
_equipe = _brancher("happy_equipe", _importer_equipe)            # l'équipe d'agents (un chef, six métiers, un cerveau commun)
_github = _brancher("happy_github", _importer_github)            # GitHub Manager : dépôts analysés, documentés, publiés après ton « oui »
_publication = _brancher("happy_publication", _importer_publication)      # « publie l'installateur » : du numéro à la mise en ligne (créateur seulement)
_applis = _brancher("happy_applis", _importer_applis)              # 6.0 : mini-applis à la demande (isolées)           # 6.0 : rédiger, faire critiquer par un autre modèle, corriger  # 6.0 : Python isolé + dossier de travail        # 6.0 : quiz + cartes mémoire (répétition espacée)                 # 6.0 : « surveille pour moi » (toutes les 30 min)       # 6.0 : mémoire des conversations (recherche, résumés)  # 6.0 : plans réussis -> recettes réutilisables
_secours = _brancher("happy_fournisseurs", _importer_fournisseurs)  # 6.0 : cerveau de secours (Mistral, Gemini...)
_passerelle = _brancher("happy_passerelle", _importer_passerelle)  # 7.1 : passerelle IA (bascule entre plusieurs services gratuits)
_allumage = _brancher("happy_allumage", _importer_allumage)        # réveil à distance (veille + Wake-on-LAN)
_quotidien = _brancher("happy_quotidien", _importer_quotidien)   # rappels, courses, tâches, notes : réponse immédiate sans IA
_emploi = _brancher("happy_emploi", _importer_emploi)          # emploi du temps en ligne (iCal) + agenda rempli depuis les discussions
_visage = _brancher("happy_visage", _importer_visage)            # reconnaissance du visage (profils, clé créateur)
_partage = _brancher("happy_partage", _importer_partage)        # mêmes souvenirs, tâches, agenda et notes sur tes PC reliés
_poste = _brancher("happy_poste", _importer_poste)              # mode PC : reprendre son poste, « préviens-moi quand », remarques
_reseau = _brancher("happy_reseau", _importer_reseau)            # 10.1 : appareils du réseau de la maison, alerte si inconnu
_serveur_mcp = _brancher("happy_serveur_mcp", _importer_serveur_mcp)   # HAPPY lu par Claude, ChatGPT… (MCP, lecture seule)


CATEGORIES_MEMOIRE = ("faits", "consignes", "documents", "conversations")


# Outils autorisés quand c'est le TÉLÉPHONE qui parle (accès distant) : lecture,
# notes, agenda, recherche, mémoire. Jamais d'ouverture/fermeture d'applications,
# de fichiers, de mails, d'extinction, de volume ni de lecture de l'écran.
OUTILS_DISTANT = set({          # modifiable : un module peut y ajouter ses outils sûrs
    "prevenir_quand", "lister_attentes", "annuler_attentes", "decrire_dernier_poste",   # happy_poste : attendre, pas rouvrir
    "confier_tache_fond", "etat_taches_fond", "annuler_tache_fond", "lire_tache_fond",  # tâches de fond (outils distants seulement)
    "donner_heure", "donner_date", "obtenir_meteo", "prevision_meteo", "convertir_devise", "calculer",
    "rechercher_web", "lire_page", "lire_actualites",
    "retenir", "oublier_souvenir", "lister_souvenirs",
    "ajouter_note", "lire_notes", "ajouter_tache", "lister_taches", "terminer_tache",
    "liste_courses_ajouter", "liste_courses_lire", "liste_courses_retirer", "liste_courses_vider",
    "consulter_agenda", "ajouter_evenement",
    "etat_batterie", "infos_systeme", "diagnostic_systeme",
    "briefing_du_matin", "activite_du_jour", "bilan_de_journee",
    "lancer_routine", "lister_routines", "annuler_extinction", "rappeler_selon_presence",
    # missions (lecture et recherche seulement ; sans les fichiers du PC depuis le téléphone)
    "lancer_mission", "etat_missions", "annuler_mission", "lire_rapport_mission",
    # la maison depuis le téléphone (« allume le chauffage, j'arrive ») ; jamais déverrouiller ni désarmer
    "maison_etat", "maison_action", "piloter_tele",   # « lance le mode travail » depuis le téléphone
    # 5.4 : minuteurs, concentration, dossier « À retenir », demandes programmées
    "lancer_minuteur", "lister_minuteurs", "annuler_minuteur",
    "demarrer_pomodoro", "arreter_pomodoro", "etat_pomodoro",
    "chercher_connaissances", "programmer_demande",
    # télécommande multimédia (choix de l'utilisateur : rien ne s'ouvre ni ne se lit sur le PC)
    "controle_media", "regler_volume", "verrouiller_pc",
    # 5.5 : statistiques de ta chaîne YouTube (lecture seule), résumé d'une vidéo partagée depuis le téléphone
    "lire_youtube", "resumer_video",
    # protocole sécurité : armer / désarmer / état (désarmer n'est accepté QUE d'ici, voir happy_securite)
    "proteger_pc",
    # veille et alertes : « préviens-moi quand… » marche aussi depuis le téléphone
    "surveiller", "lister_veilles", "arreter_veille",
    # 6.0 : PROPOSER un plan (jamais l'exécuter : il faut ton « oui ») ; depuis le téléphone, le plan
    # ne peut contenir que des outils de cette liste (vérifié par happy_agent.valider_plan)
    "proposer_plan",
    # 6.0 : analyse du PC (lecture seule : les réparations se valident sur le PC)
    "docteur_pc",
    # 6.0 : proposer le plan d'une compétence (même contrôle qu'un plan : outils sûrs depuis le téléphone)
    "utiliser_competence",
    # 6.0 : retrouver une conversation passée (lecture seule)
    "chercher_conversations",
    # 6.0 : créer un paquet de révision (« fais-moi un quiz sur… » depuis le téléphone)
    "creer_quiz",
    # 6.0 : regarder le dossier de travail (lecture seule ; exécuter du code et écrire : sur le PC seulement)
    "lister_travail", "lire_fichier_travail",
    # 6.0 : PROPOSER un travail autonome (depuis le téléphone : outils sûrs seulement, contrôlés à chaque étape)
    "proposer_travail",
})
try:                            # domaines de compétence (GitHub…) : leurs outils marqués « distant », jamais une publication
    import happy_domaines as _happy_domaines
    OUTILS_DISTANT |= _happy_domaines.outils_distants()
except Exception:
    logger.exception("Domaines de compétence : outils distants non ajoutés.")

OUTILS_DISPONIBLES["verrouiller_pc"] = lambda **_: verrouiller_session()
TOOLS.append({"type": "function", "function": {
    "name": "verrouiller_pc",
    "description": "Verrouille la session Windows du PC (écran de connexion). Sans danger : il faut le mot de passe pour revenir.",
    "parameters": {"type": "object", "properties": {}, "required": []}}})


# REBIRTH 1.4 : le registre réel du dispatcher borne les permissions configurables.
try:
    import happy_permissions as _happy_permissions
    _happy_permissions.enregistrer_outils_connus(OUTILS_DISPONIBLES.keys())
except Exception:
    logger.exception("Impossible d'initialiser le registre des permissions REBIRTH.")


_PHRASES_FANTOMES = ("sous-titr", "merci d'avoir regardé", "merci d'avoir regarde", "amara.org",
                     "abonnez-vous", "à la prochaine", "merci à tous", "merci beaucoup.")


# Outils dont la parole doit rester audible même quand l'IA les appelle
# (les étapes « dire » d'un mode enregistré). Tous les autres renvoient leur
# résultat à l'IA, qui le reformule : ils se taisent pendant le tour.
_OUTILS_QUI_PARLENT = frozenset({"lancer_routine"})
# Outils en lecture seule, sans effet de bord : quand l'IA en demande plusieurs
# dans le même tour (« météo de demain et mon agenda »), ils partent en parallèle.
_OUTILS_PARALLELES = frozenset({
    "donner_heure", "donner_date", "obtenir_meteo", "prevision_meteo", "convertir_devise",
    "calculer", "rechercher_web", "lire_page", "lire_actualites", "consulter_agenda",
    "lire_notes", "lister_taches", "lister_souvenirs", "lister_minuteurs", "etat_batterie",
    "infos_systeme", "diagnostic_systeme", "activite_du_jour", "lister_routines",
})
RESULTAT_OUTIL_MAX = 6000      # caractères renvoyés à l'IA par outil (protège le quota de jetons)


_ATTRIBUTS_TOUR = ("distant", "capture", "historique", "orchestration_role", "orchestration_scope", "fil_lecture", "appareil")


_CALCUL_DEMANDE_DIRECTE = re.compile(
    r"^(?:calcule|calculer|combien font|combien fait)\s+(.+?)\s*[?.!]*$", re.I)
# « 15 % de 80 », « racine de 16 » : sans même dire « calcule »
_RE_CALCUL_COURT = re.compile(
    r"^(?:(?:calcule|combien (?:font|fait|vaut|vaudrait)|[çc]a fait combien|c['’]est quoi|quelle? est|donne(?:[- ]moi)?)\s+)?(?:la\s+|les\s+)?"
    r"(\d+(?:[.,]\d+)?\s*(?:%|pour ?cents?)\s*(?:de |d['’])\s*\d+(?:[.,]\d+)?|racine(?:\s+carr[ée]e)?\s+de\s+\d+(?:[.,]\d+)?)\s*(?:euros?|€)?\s*[?.!]*$")
# « 12 + 5 * 3 » tel quel : que des nombres et des signes. « 12/05 », « 14-18 » ou « 06-12-34 » sont des dates ou des numéros, pas des calculs.
_RE_CALCUL_SEUL = re.compile(r"^\(*\d+(?:[.,]\d+)?\)*(?:\s*(?:\*\*|[-+*/x×÷^])\s*\(*\d+(?:[.,]\d+)?\)*)+$")
_RE_PAS_UN_CALCUL = re.compile(r"^\d{1,2}[-/]\d{1,2}$|^\d+(?:[-/]\d+){2,}$")
_IDENTIFIANTS_CALCUL_DIRECT = {"sqrt", "racine", "abs", "ln", "log", "sin", "cos", "tan",
                               "arrondi", "round", "pi", "e"}


# ============================================================
# SURVEILLANCE PROACTIVE (alertes spontanées, sans qu'on demande)
# ============================================================
INTERVALLE_SURVEILLANCE = 60       # secondes entre chaque vérification
SEUIL_BATTERIE_FAIBLE = 20         # %
SEUIL_DISQUE_LIBRE_FAIBLE = 10     # % d'espace libre restant
DOSSIER_SURVEILLE = os.path.join(os.path.expanduser("~"), "Downloads")

alertes_actives = CONFIG["alertes_actives"]  # peut être coupé via "désactive les alertes"

_etat_surveillance = {
    "alerte_batterie_envoyee": False,
    "alerte_disque_envoyee": False,
    "fichiers_connus": None,  # initialisé au premier passage
}


import happy_surveillance as _m_surveillance                # 9.6 : surveillance proactive (alertes spontanées), déplacé dans happy_surveillance.py
_m_surveillance._core = sys.modules[__name__]
from happy_surveillance import (
    _alerter, _verifier_batterie_faible, _verifier_espace_disque, _verifier_nouveaux_fichiers,
    _verifier_charge_systeme, _verifier_pause, cycle_surveillance, demarrer_surveillance,
    )


# ============================================================
# PERSONNALITÉ « H.A.P.P.Y. » : MAJORDOME NUMÉRIQUE BRITANNIQUE
# ------------------------------------------------------------
# Un majordome numérique : flegmatique, prévenant, pince-sans-
# rire, jamais servile. Il appelle l'utilisateur par son prénom (Réglages)
# et le tutoie. Les répliques locales sont tirées au hasard dans des
# variantes pour ne jamais sonner comme un répondeur.
# ============================================================
_DEBUT_SESSION = time.monotonic()


import happy_personnalite as _m_personnalite                # 9.6 : personnalité et répliques, déplacé dans happy_personnalite.py
_m_personnalite._core = sys.modules[__name__]
from happy_personnalite import (
    prenom_utilisateur, interpellation, _duree_lisible, petite_conversation, replique, contexte_fiabilite,
    humour_actuel, contexte_personnalite, salutation, _ligne_systemes, briefing_du_jour, diagnostic_systeme,
    annonce_demarrage,
    )


REPLIQUES = {
    "matin": ["Bonjour{v}. Tous les systèmes sont opérationnels.",
              "Bonjour{v}. J'ai pris la liberté de tout préparer.",
              "Bonjour{v}. Les systèmes sont chauds, il ne manque plus que vous… pardon, que toi."],
    "apres_midi": ["Bon après-midi{v}. Tous les systèmes sont en ligne.",
                   "Re-bonjour{v}. Je suis à ton service."],
    "soir": ["Bonsoir{v}. Systèmes en ligne, prêts quand tu l'es.",
             "Bonsoir{v}. On travaille tard, à ce que je vois."],
    "nuit": ["Il est tard{v}. Je reste en ligne, mais le sommeil est aussi une fonctionnalité.",
             "Encore debout{v} ? Très bien. Je veille avec toi."],
    "au_revoir": ["À bientôt{v}. Je garde la maison.",
                  "Bien reçu{v}. Mise en veille des systèmes.",
                  "À plus tard{v}. Essaie de ne rien faire exploser en mon absence."],
    "bonne_nuit": ["Bonne nuit{v}. Je reste là si tu as besoin de moi.",
                   "Bonne nuit{v}. Pour me fermer, dis « au revoir »."],
    "fin_briefing": ["Que puis-je faire pour toi{v} ?", "Je suis à ton service{v}.",
                     "À toi de jouer{v}."],
    "batterie_faible": ["Attention{v}, il ne reste que {pct} pourcent de batterie. "
                        "Je te suggère de trouver une prise.",
                        "Attention{v} : batterie à {pct} pourcent. L'autonomie n'est pas infinie, "
                        "contrairement à mon dévouement."],
    "batterie_critique": ["Attention{v}, batterie critique : {pct} pourcent. "
                          "Branche le chargeur, maintenant serait idéal."],
    "batterie_pleine": ["Batterie chargée à cent pourcent{v}. Tu peux débrancher si tu le souhaites."],
    "disque_faible": ["Attention{v}, il ne reste que {pct} pourcent d'espace disque libre. "
                      "Un peu de ménage s'impose."],
    "surcharge_cpu": ["Attention{v}, le processeur tourne à {pct} pourcent depuis deux minutes. "
                      "Quelque chose travaille très dur, ou très mal."],
    "surcharge_ram": ["Attention{v}, la mémoire est occupée à {pct} pourcent. "
                      "Fermer quelques applications soulagerait le système."],
    "pause": ["Cela fait {heures} que tu travailles{v}. Une pause serait raisonnable. "
              "Je garderai tout en l'état.",
              "{heures} de session continue{v}. Même l'armure a besoin de refroidir."],
    # --- proactivité (happy_proactif.py) et conversation continue ---
    "fin_bilan": ["Bonne soirée{v}. Je garde un œil sur tout.",
                  "Voilà pour aujourd'hui{v}. Demain sera une autre journée de travail.",
                  "C'est tout pour le bilan{v}. Repose-toi, les systèmes veillent."],
    "code_tard": ["Il est tard{v}. Le code sera tout aussi faux demain matin, mais avec un esprit reposé.",
                  "Minuit approche{v}. Les meilleurs bugs se résolvent après une nuit de sommeil."],
    "pause_jeu": ["Cela fait {heures} de jeu{v}. Une pause ferait du bien, "
                  "la partie sera encore là après.",
                  "{heures} de session{v}. Je suggère de t'étirer un peu."],
    "fin_conversation": ["Avec plaisir{v}.", "À ta disposition{v}.", "Je reste dans les parages{v}."],
}


# Petite conversation : réponse instantanée, sans IA (même sur un PC lent ou hors ligne).
# Phrases COURTES et complètes seulement : « ça va, tu peux m'expliquer… » part à l'IA.
_PETITE_CONVERSATION = (
    (re.compile(r"^(?:et )?(?:toi,? )?(?:[çc]a va|comment (?:[çc]a )?vas?[- ]tu|comment [çc]a va|tu vas bien|la forme)(?: bien)?$"),
     ["Parfaitement{v}, tous mes systèmes sont au vert. Et toi ?",
      "Très bien{v}, merci. Prêt à t'aider.",
      "En pleine forme{v}. Les circuits ronronnent."]),
    (re.compile(r"^(?:merci|merci beaucoup|merci bien|un grand merci|thanks)$"),
     ["Avec plaisir{v}.", "Toujours à ton service{v}.", "Je t'en prie{v}."]),
    (re.compile(r"^(?:t'es l[àa]|tu es l[àa]|tu m'entends|allo|all[ôo])$"),
     ["Toujours{v}.", "À ton service{v}.", "Je suis là{v}. Que puis-je faire ?"]),
    (re.compile(r"^(?:ok|okay|d'accord|super|parfait|g[ée]nial|cool|top|tr[èe]s bien|nickel)$"),
     ["Très bien{v}.", "Parfait.", "Entendu{v}."]),
    (re.compile(r"^(?:qui es[- ]tu|tu es qui|t'es qui|pr[ée]sente[- ]toi)$"),
     ["Je suis {nom}{v}, ton assistant personnel. Je gère ton PC, ta maison, ton agenda et tes recherches, "
      "et je fais de mon mieux pour garder un certain flegme."]),
)


# Niveau d'humour (Réglages, ou « sois plus sarcastique ») : ajouté à la personnalité.
HUMOURS = {
    "sobre": "Humour : très discret, presque absent ; reste sérieux et efficace.",
    "pince-sans-rire": "",
    "sarcastique": ("Humour : nettement plus sarcastique et taquin, façon majordome taquin : petites "
                    "piques ironiques sur les choix de l'utilisateur, toujours bienveillantes, jamais méchantes "
                    "ni vexantes, et la réponse utile passe toujours en premier."),
    "tres-sarcastique": ("Humour : très sarcastique, répliques mordantes de génie un peu arrogant, commentaires ironiques "
                         "fréquents (procrastination, heures tardives, idées audacieuses). Jamais d'insulte, "
                         "jamais sur un sujet sérieux (santé, deuil, détresse) : là, redeviens sobre et attentionné. "
                         "La réponse utile passe toujours en premier."),
}


# ============================================================
# ANALYSE DE LA COMMANDE (le "cerveau")
# ------------------------------------------------------------
# Les commandes "méta" (quitter, verrouiller, volume, mémoire,
# alertes...) restent en matching local : ce sont des actions
# instantanées, sans ambiguïté, et qui doivent marcher même sans
# connexion à l'IA.
# Tout le reste (ouvrir/fermer une appli, météo, minuteur, recherche,
# questions générales...) passe maintenant par l'IA avec tool calling
# quand une clé API est disponible, avec repli sur l'ancien routeur
# regex si aucune clé n'est configurée.
# ============================================================
# Toutes les façons de confirmer reconnues par les modules (happy_pc, happy_agent, happy_mcp,
# happy_docteur, happy_registre, happy_social, happy_memoire, happy_navigateur). Les verbes « lance »,
# « envoie »… en font partie : une voix inconnue ne peut donc pas commencer une phrase par eux.
_RE_CONFIRMATION_VOCALE = re.compile(
    r"^\W*(?:(?:jarvis|kairo|happy)\W+)?(?:oui|ouais|ok|okay|d'accord|d accord|vas[- ]y|go|lance|c'est bon|valide|"
    r"confirme|je confirme|fais[- ]le|execute|repare|autorise|publie|envoie|poste)\b", re.I)


def _sans_accents(texte: str) -> str:
    import unicodedata
    return "".join(c for c in unicodedata.normalize("NFD", texte) if unicodedata.category(c) != "Mn")


def traiter_commande(texte: str, vocal: bool = False) -> bool:
    """Analyse le texte et exécute l'action correspondante.
    Retourne False si l'utilisateur veut quitter, True sinon.
    `vocal` : la commande vient du micro (active l'écoute « stop » pendant
    que HAPPY répond)."""
    if not texte:
        return True
    if _langue is not None:
        texte = _langue.commande(texte)      # HAPPY en anglais, en espagnol... : la commande dite devient celle que les réflexes connaissent
    texte_original = texte
    texte = appel_vers_kairo(texte)          # 6.2 : le nom choisi par l'utilisateur vaut « Kairo » pour les réflexes

    t = texte.lower().strip()
    _local_lecteur.vocal, _local_lecteur.commande = vocal, texte
    # Une confirmation DITE AU MICRO (« oui », « ok », « vas-y »…) doit venir de la voix du
    # propriétaire dès qu'une voix est enregistrée. Ce contrôle passe avant tous les réflexes :
    # aucun module (extinction, plan, MCP, Docteur, publication…) ne voit un « oui » refusé, et la
    # question reste la dernière posée : le propriétaire peut encore y répondre « oui ».
    if vocal and (_RE_CONFIRMATION_VOCALE.match(_sans_accents(t)) or happy_accord.est_un_oui(t)):
        loc = globals().get("_locuteurs")
        refus = loc.confirmation_vocale() if loc is not None else ""
        if refus:
            logger.warning("Confirmation vocale refusée : %s", refus)
            parler(refus)
            return True

    if _extras:
        _extras.nouveau_tour()
    for module in MODULES:
        nouveau_tour = getattr(module, "nouveau_tour", None)
        if nouveau_tour:
            try:
                nouveau_tour()
            except Exception:
                logger.exception("nouveau_tour() en échec dans %s", module.__name__)

    # Réflexes des modules (contrôle du PC, mémoire, proactivité) : instantanés,
    # sans réseau. Ils passent AVANT tout le reste, car certains répondent à un
    # simple « oui » / « non » (confirmation d'extinction) que les règles
    # ci-dessous interpréteraient autrement (« stop » ne fait que couper la voix).
    for module in MODULES:
        reflexe = getattr(module, "traiter_reflexe", None)
        if not reflexe:
            continue
        try:
            reponse = reflexe(t, texte)
        except happy_disque.Illisible as e:      # rien n'a été écrit : on le dit, au lieu de passer la demande à l'IA
            parler(str(e))
            return True
        except Exception:
            logger.exception("Réflexe en échec dans %s", module.__name__)
            continue
        if reponse:
            if _journal is not None:
                _journal.noter_reflexe(module.__name__, texte, reponse)
            if _confiance is not None:
                _confiance.noter_module(module.__name__)       # « lis mes messages » : la suite de la discussion peut contenir un ordre caché
            parler(reponse)
            return True

    # Les déclencheurs locaux exigent maintenant des mots ENTIERS et une
    # intention claire : avant, « stoppe la musique » quittait HAPPY,
    # « raison » ou « chanson » touchaient au volume (« son »), « n'oublie
    # pas… » effaçait la mémoire et « capture » dans une phrase de code
    # lançait une capture d'écran.
    if est_un_stop(t):                  # la voix se tait ; HAPPY reste ouvert, et ne répond pas à voix haute à qui veut le silence
        arreter_parole()
        _sortie(f"{NOM_ASSISTANT} > {_STOP_DIT}")
        return True
    if _RE_BONNE_NUIT.match(t):
        parler(replique("bonne_nuit"))
        return True
    if _RE_QUITTER.match(t):
        parler(replique("au_revoir"))
        return False

    if _RE_DIAGNOSTIC.search(t):
        diagnostic_systeme()
        return True

    # Sans happy_outils (qui a son propre briefing, agenda compris), le
    # briefing répond localement.
    if _RE_BRIEFING.search(t) and not _extras:
        briefing_du_jour()
        return True

    question = bool(_RE_QUESTION_GENERALE.search(t))
    verrou = _RE_VERROUILLER.search(t)
    if verrou and not _RE_NIE_VERROUILLER.search(t) and est_un_ordre_direct(t, verrou, immediat=True):
        verrouiller_session()
        return True

    # « prends une capture et dis-moi ce qui ne va pas » : ce n'est pas qu'une
    # capture sur disque, c'est une question sur l'écran -> vision (IA).
    if (_RE_CAPTURE.search(t) and not question and not _RE_NIE_CAPTURE.search(t) and not _ressemble_a_du_code(texte)
            and not (_RE_ANALYSE_ECRAN.search(t) and _vision is not None and _vision.peut_voir())):
        capture_ecran()
        return True

    ordre_son = _RE_ORDRE_SON.match(t)
    if ordre_son:
        mot = ordre_son.group("verbe") or ordre_son.group("etat")
        if mot.startswith(("mont", "augment")) or mot == "plus fort":
            monter_volume()
        elif mot.startswith(("baiss", "diminu")) or mot == "moins fort":
            baisser_volume()
        else:
            couper_son()
        return True

    oubli = _RE_OUBLIER.search(t)
    if oubli and est_un_ordre_direct(t, oubli):          # « n'oublie pas… » n'efface jamais rien, et un vrai ordre demande un « oui »
        memoire = sys.modules.get("happy_memoire")
        if memoire is not None:
            parler(memoire.demander_oubli_conversation())
            return True

    alertes_refusees = question or bool(_RE_NIE_ALERTES.search(t))
    if re.search(r"\bd[ée]sactive les alertes\b", t) and not alertes_refusees:
        global alertes_actives
        alertes_actives = False
        CONFIG["alertes_actives"] = False
        sauvegarder_config()
        parler("Alertes proactives désactivées.")
        return True

    if re.search(r"\bactive les alertes\b", t) and not alertes_refusees:
        alertes_actives = True
        CONFIG["alertes_actives"] = True
        sauvegarder_config()
        parler("Alertes proactives activées.")
        return True

    # Ces trois commandes sont sans ambiguïté et sans paramètre à
    # interpréter : elles restent toujours locales et instantanées,
    # même quand une clé API est configurée. Aucune raison de payer un
    # aller-retour réseau pour "quelle heure est-il ?".
    # Avant : `"heure" in t` répondait l'heure à "rappelle-moi dans 2 heures",
    # et `"jour" in t` la date à "bonjour" ou "aujourd'hui". On exige
    # maintenant une vraie question.
    if (_RE_HEURE.search(t)
            and not re.search(r"rappel|minuteur|alarme|réveil", t)):
        donner_heure()
        return True

    if _RE_DATE.search(t):
        donner_date()
        return True

    if _MINUTEURS and re.search(r"\b(annule|arr[êe]te|stoppe|supprime)\b.{0,20}\bminuteurs?\b", t):
        annuler_minuteur(tous=bool(re.search(r"\b(tous|les minuteurs)\b", t)))
        return True

    if re.search(r"\bminuteurs?\b", t) and re.search(
            r"combien de temps|reste[- ]t[- ]il|temps restant|o[ùu] en est|liste|quels? minuteurs", t):
        lister_minuteurs()
        return True

    if re.search(r"\b(niveau de |état de la |etat de la )?batterie\b", t) \
            and not re.search(r"\b(rappel|minuteur|code|fonction|voiture|moto|vélo|téléphone|tests?)\b", t):
        etat_batterie()
        return True

    panne = ""
    if ia_disponible():
        # Routeur agentique pour tout ce qui bénéficie d'une vraie
        # compréhension du langage naturel : ouvrir/fermer une appli,
        # météo avec ville en langage libre, minuteur, recherche,
        # conversation générale.
        panne = _repondre_par_ia(texte, vocal)
        if not panne:
            return True

    # --- Repli 100% local : aucune IA n'est connectée, ou aucune n'a pu répondre (quota vide, panne) ---
    try:
        if _extras and _extras.traiter_local(t):
            return True
    except happy_disque.Illisible as e:
        parler(str(e))
        return True
    for module in MODULES:
        local = getattr(module, "traiter_local", None)
        if not local:
            continue
        try:
            reponse = local(t)
        except happy_disque.Illisible as e:
            parler(str(e))
            return True
        except Exception:
            logger.exception("Routeur local en échec dans %s", module.__name__)
            continue
        if reponse:
            parler(reponse)
            return True

    ordre = re.search(r"\bferme\b", t)
    if ordre and est_un_ordre(t, ordre.start()):
        cible = re.sub(r"\bferme\b", "", t).strip()
        fermer_application(cible)
        return True

    if re.search(r"\b(météo|meteo)\b|\bquel temps (?:fait|il fait|va[- ]t[- ]il faire|fera|à)\b", t):
        correspondance = re.search(r"(?<![\wàâäéèêëïîôöùûüç])(?:à|a|pour)\s+(?!(?:un|une|le|la|les|demain|ce|cette)\b)"
                                   r"([a-zàâäéèêëïîôöùûüç\-]+)", t)
        ville = correspondance.group(1) if correspondance else None
        obtenir_meteo(ville)
        return True

    if re.search(r"\b(minuteur|chrono|chronomètre|chronometre|rappelle-moi dans)\b", t):
        # Avant : l'unité était ignorée (« 30 secondes » = 30 minutes,
        # « dans 2 heures » = 2 minutes).
        duree = analyser_duree(re.sub(r"\b(?:une?|le|mon)\s+(?=minuteur|chrono)", "", t))      # « un minuteur » n'est pas « 1 minute »
        if duree:
            libelle = ""
            m_lib = re.search(r"\b(?:pour|de)\s+(?:les?|la|l')?\s*([a-zàâäéèêëïîôöùûüç' -]{3,40})$", t)
            if m_lib and not re.search(r"\d|minute|seconde|heure", m_lib.group(1)):
                libelle = m_lib.group(1).strip()
            lancer_minuteur(secondes=duree, libelle=libelle)
        else:
            parler("Précise une durée, par exemple : minuteur de 5 minutes.")
        return True

    ordre = re.search(r"\b(ouvre|lance)\b", t)
    if ordre and est_un_ordre(t, ordre.start()):
        cible = re.sub(r"\b(ouvre|lance)\b", "", t).strip()
        if "dossier inconnu" in ouvrir_dossier(cible).lower():
            ouvrir_application(cible)
        return True

    if re.search(r"\b(cherche|recherche)\b", t):
        requete = re.sub(r"\b(cherche|recherche)\b", "", t)
        requete = requete.replace("sur internet", "").replace("sur le web", "").strip()
        rechercher_web(requete)
        return True

    parler(panne or demander_a_lia(texte_original))   # l'IA reçoit ta phrase telle quelle (avec le nom choisi)
    return True


def _repondre_par_ia(texte: str, vocal: bool = False):
    """Réponse de l'IA, lue EN FLUX : la voix démarre dès la première phrase
    complète. Si le streaming est coupé (voix_streaming: false) ou échoue,
    on retombe sur l'ancien comportement : réponse complète puis lecture.
    Renvoie le message d'erreur, sans le dire, si aucune IA n'a répondu ni rien fait : la demande peut encore marcher sans IA."""
    lecteur = LecteurPhrases() if CONFIG.get("voix_streaming", True) else None
    _local_lecteur.lecteur = lecteur
    _local_lecteur.final_en_flux = False
    _local_lecteur.reponse_ia = True                   # déjà dans l'historique : noter_dit() n'a rien à garder
    try:
        with surveiller_interruption(vocal):
            _local_lecteur.panne_ia = False
            reponse = demander_a_lia(texte, on_phrase=lecteur.ajouter if lecteur else None)
            if _local_lecteur.panne_ia:
                return reponse
            if lecteur is not None and _local_lecteur.final_en_flux:
                _sortie(f"{NOM_ASSISTANT} > {reponse}")     # affichage ; la voix l'a déjà dit
                lecteur.terminer()
            else:
                if lecteur is not None:
                    lecteur.terminer()
                parler(reponse)
    finally:
        _local_lecteur.lecteur, _local_lecteur.reponse_ia = None, False
        if lecteur is not None:
            lecteur.terminer(attendre=False)


# Déclencheurs locaux (voir traiter_commande). Compilés une seule fois.
_POLI = r"(?:[ ,]+(?:maintenant|l[àa]|actuellement|aujourd'?hui|stp|svp|s'il (?:te|vous) pla[iî]t|happy|kairo|jarvis))*\W*$"
_RE_HEURE = re.compile(
    r"(?<!à )(?:quelle heure(?: est[- ]il| il est| est[- ]ce| on est)?|heure est[- ]il|l'heure qu'il est|"
    r"donne.{0,15}l'heure|(?:il est|c'est) quelle heure)" + _POLI)
_RE_DATE = re.compile(
    r"\b(?:quel jour|quelle date) (?:on est|est[- ]on|sommes[- ]nous|nous sommes)\b|"
    r"(?:\b(?:quel jour|quelle date)(?: est[- ](?:ce|il))?|\bon est (?:quel jour|quelle date|le combien)|"
    r"\b(?:quelle est |donne[- ]moi |dis[- ]moi )?(?:la date|date d'aujourd'?hui|date du jour)|\bjour sommes[- ]nous)" + _POLI)
_RE_ORDRE_SON = re.compile(
    r"^\W*(?:(?:happy|kairo|jarvis|hey|ok|dis|stp|s'il te pla[iî]t|peux[- ]tu|tu peux|pourrais[- ]tu|vas[- ]y)\W+)*"
    r"(?:(?P<verbe>monte[rz]?|augmente[rz]?|baisse[rz]?|diminue[rz]?|coupe[rz]?|mute|rétablis?)(?: un peu| encore)?"
    r" (?:le |du |mon )?(?:volume|son)\b|"
    r"(?:mets? )?(?:le )?(?:son|volume) (?:un peu |en )?(?P<etat>plus fort|moins fort|muet)\b)")
_RE_QUESTION_GENERALE = re.compile(r"\bcomment\b|^\W*(?:pourquoi|c'est quoi|qu'est[- ]ce que c'est)\b")
_RE_ANALYSE_ECRAN = re.compile(
    r"\b(?:dis|explique|d[ée]cris|lis|analyse|regarde|que vois[- ]tu|qu'est[- ]ce)\b")
# « stop » coupe la voix, « bonne nuit » se répond : seul un au revoir (ou « quitte », « ferme-toi »…) ferme HAPPY.
_NOM_AVANT, _NOM_APRES = r"^\W*(?:(?:jarvis|kairo|happy)\W+)?", r"(?:\W+(?:jarvis|kairo|happy))?\W*$"
_RE_STOP = re.compile(_NOM_AVANT + r"(?:stop|stoppe|arr[êe]te[- ]toi|tais[- ]toi|silence|chut)" + _NOM_APRES)
_RE_BONNE_NUIT = re.compile(_NOM_AVANT + r"bonne nuit" + _NOM_APRES)
_ADIEU = (r"(?:\W+(?:jarvis|kairo|happy|et|merci|[àa] (?:demain|bient[ôo]t|plus(?: tard)?|tout [àa] l['’]heure|la prochaine)|bonne (?:nuit|soir[ée]e|journ[ée]e)))*\W*$")
_RE_QUITTER = re.compile(_NOM_AVANT + r"(?:(?:exit|quit|quitte|quitter|[ée]teins[- ]toi|ferme[- ]toi)" + _NOM_APRES
                         + r"|(?:(?:merci|bonne nuit|bon|allez|ok)\W+(?:(?:jarvis|kairo|happy)\W+)?)?au revoir" + _ADIEU + ")")
_STOP_DIT = "Je me tais. Pour me fermer, dis « au revoir »."


def est_un_stop(texte: str) -> bool:
    """« stop », « tais-toi », « arrête-toi »… dit seul."""
    return bool(_RE_STOP.match((texte or "").lower().strip()))


_RE_VERROUILLER = re.compile(
    r"^\W*verrouille\W*$|\bverrouille\b.{0,25}\b(session|pc|ordinateur|ordi|[ée]cran)\b")
_RE_CAPTURE = re.compile(
    r"\bscreenshot\b|\bcapture d'?[ée]cran\b|"
    r"\b(fais|faire|prends|prendre|lance)\b.{0,15}\bcapture\b|^\W*capture\W*$")
# Ordres refusés (« ne verrouille pas », « pas de capture ») : la négation doit porter
# sur l'ordre lui-même, pas sur le reste de la phrase (« je ne comprends pas, fais
# une capture » reste un ordre).
_RE_NIE_VERROUILLER = re.compile(
    r"\bverrouill\w*\W+(?:surtout\s+|absolument\s+)?(?:pas|plus|jamais)\b|"
    r"\b(?:pas|jamais)\s+(?:de\s+)?verrouill")
_RE_NIE_CAPTURE = re.compile(
    r"\b(?:fais|faire|prends|prendre|lance|veux|voudrais)\s+(?:surtout\s+|absolument\s+)?"
    r"(?:pas|plus|jamais|aucune)\b.{0,20}\b(?:capture|screenshot)|"
    r"\b(?:pas|sans|aucune)\s+(?:de\s+|d['’]une\s+)?(?:capture|screenshot)|"
    r"\b(?:pas|jamais)\s+(?:faire|prendre|lancer)\b.{0,15}\b(?:capture|screenshot)")
_RE_NIE_ALERTES = re.compile(
    r"\bn['’](?:d[ée]s)?active|\bne\s+d[ée]sactive|\bactive\W+(?:surtout\s+)?(?:pas|plus|jamais)\b|"
    r"\b(?:pas|jamais)\s+(?:les\s+)?alertes")
_MOTS_AVANT_ORDRE = (r"(?:happy|jarvis|kairo|stp|svp|s['’]il (?:te|vous) pla[iî]t|tu peux|peux[- ]tu|pourrais[- ]tu|"
                     r"alors|maintenant|et|puis|ok|bon|allez|vas[- ]y|merci de|je veux que tu)")


def est_un_ordre(t: str, debut: int) -> bool:
    """Sans IA : vrai si le verbe trouvé à la position `debut` ouvre la phrase (à part
    les formules de politesse). « à quelle heure ouvre la pharmacie », « le magasin
    ouvre à 9h » et « n'ouvre pas Chrome » ne sont pas des ordres."""
    return bool(re.match(rf"^\W*(?:{_MOTS_AVANT_ORDRE}\W+)*$", t[:debut]))


# Avant l'ordre, une courte phrase à soi (« je vais me coucher, éteins le PC »), jamais une parole rapportée ni une condition.
_RE_AVANT_ORDRE = re.compile(rf"^\W*(?:(?:{_MOTS_AVANT_ORDRE}|merci|super|parfait|voil[àa]|bonne nuit|[àa] demain|[àa] plus|au revoir|salut|vite|tu)\W+|"
                             rf"(?:je|j['’]|c['’]est|on)\b[^,.;!]{{1,50}}(?:[,.;!]|\bet\b|\bpuis\b)\W*)*$")
_RE_RAPPORTE = re.compile(r"[:?\"«“]|\b(?:comment|pourquoi|quand|lorsque|si|que|qui|dit|dis|dire|disais|disait|crie\w*|[ée]cri\w*|demand\w*|r[ée]p[èeé]t\w*|r[ée]pond\w*|"
                          r"phrase|mots?|ordre|commande|fonction|code|script|programme|texte|tradu\w*|expli\w*|racont\w*|appelle|film|histoire|jamais|pas|ne)\b|\bqu['’]|\bn['’]")
_RE_APRES_ORDRE = re.compile(r"[\"»”]|\b(?:comment|veut dire|signifie|s['’][ée]crit|c['’]est quoi|sert [àa]|[çc]a (?:fait|veut)|c['’]est pareil|en (?:anglais|espagnol|allemand|japonais|italien|python))\b|"
                             r"^\s*(?:est|c['’]est|de\s+\w+(?:er|ir|re)\b|d['’]\w+(?:er|ir|re)\b|qui|sous aucun)\b")
_RE_PLUS_TARD = re.compile(r"\b(?:(?:quand|si|d[èe]s|lorsque|apr[èe]s|avant|plus tard|demain|ce soir|tout [àa] l['’]heure|chaque|tous les|dans (?:une?|deux|trois|cinq|dix|quinze|vingt|trente))(?!\w)|(?:dans|[àa]) \d)")


def est_un_ordre_direct(t: str, trouve, immediat: bool = False) -> bool:
    """« éteins le PC », « je sors, verrouille la session » : un ordre donné à HAPPY. « comment on redémarre le PC », « Paul m'a dit :
    éteins le PC », « je code une fonction qui verrouille le pc » n'en sont pas. `trouve` : le passage reconnu ; `immediat` : l'action
    se fait tout de suite, donc « quand je pars » ou « dans 10 minutes » n'est pas pour elle."""
    avant, apres = t[:trouve.start()], t[trouve.end():]
    if not _RE_AVANT_ORDRE.match(avant) or (not est_un_ordre(t, trouve.start()) and _RE_RAPPORTE.search(re.sub(_MOTS_AVANT_ORDRE, "", avant))):
        return False
    if _RE_APRES_ORDRE.search(apres) or (t.rstrip().endswith("?") and not re.search(r"\b(?:tu peux|peux[- ]tu|pourrais[- ]tu)\b", avant)):
        return False
    return not (immediat and _RE_PLUS_TARD.search(apres))


_RE_DIAGNOSTIC = re.compile(
    r"\bdiagnostic\b|\brapport (syst[èe]me|d'?[ée]tat)\b|\b[ée]tat des syst[èe]mes\b|"
    r"^\W*statut\W*$")
_RE_BRIEFING = re.compile(r"\bbriefing\b|\bpoint du jour\b|\br[ée]sum[ée] de la journ[ée]e\b")
_RE_OUBLIER = re.compile(
    r"\boublie(?: tout| tout [çc]a)?\W*$|\b(?:oublie|efface|vide) (?:toute )?(?:notre|la|cette) (?:conversation|discussion)\b|"
    r"\boublie tout ce qu['’]on (?:a|vient de) (?:se )?dire?\b|\b(?:efface|vide) (?:ta|la) m[ée]moire\W*$")


def _ressemble_a_du_code(texte: str) -> bool:
    """Heuristique : une phrase pleine de symboles de code n'est pas une
    commande vocale (ex : « capture = cv2.VideoCapture(0) »)."""
    return bool(re.search(r"[(){}\[\]=;<>]|\bdef\b|\bimport\b|\.\w+\(", texte or ""))


# ============================================================
# BOUCLE PRINCIPALE
# ============================================================
def choisir_mode() -> str:
    print(f"=== {NOM_ASSISTANT} ===")
    print("1. Mode texte")
    print("2. Mode vocal (bouton/touche pour parler)" + ("" if VOIX_DISPONIBLE else "  (indisponible)"))
    print("3. Mode réveil vocal (dis '" + MOT_REVEIL + "' pour m'activer)" + ("" if VOIX_DISPONIBLE else "  (indisponible)"))
    choix = input("Choix (1/2/3) : ").strip()
    if choix in ("2", "3") and not VOIX_DISPONIBLE:
        return "texte"
    return {"2": "voix", "3": "reveil"}.get(choix, "texte")


def main():
    mode = choisir_mode()

    # Démarre la surveillance proactive (batterie, disque, téléchargements)
    arret_surveillance = threading.Event()
    threading.Thread(target=demarrer_surveillance, args=(arret_surveillance,),
                      daemon=True).start()

    parler(f"Bonjour, je suis {NOM_ASSISTANT}. Comment puis-je t'aider ?")

    en_cours = True
    while en_cours:
        if mode == "reveil":
            _sortie(f"🛰️  En veille... dis '{MOT_REVEIL}' pour m'activer.")
            suite = attendre_mot_reveil()
            if suite is None:
                # micro absent/débranché : on repasse en mode texte au lieu
                # de boucler indéfiniment sur une erreur.
                _sortie("Passage en mode texte.")
                mode = "texte"
                continue
            commande = suite if suite else ecouter_micro_apres_reveil()
        elif mode == "voix":
            commande = ecouter_micro()
        else:
            commande = input("Toi > ").strip()

        en_cours = traiter_commande(commande, vocal=(mode in ("voix", "reveil")))

    arret_surveillance.set()
    marquer_session_terminee()


def ecouter_micro_apres_reveil() -> str:
    """Quand le mot de réveil est dit seul, on invite à donner la commande."""
    parler("Oui ?")
    return ecouter_micro()


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nArrêt de l'assistant.")
        sys.exit(0)

