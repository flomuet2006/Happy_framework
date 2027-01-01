"""
H.A.P.P.Y. -- Voix : parler, écouter, niveaux audio, lecture en flux
===================================================================
Extrait de happy.py (9.6, découpage). Le code lit et modifie l'état de HAPPY par « _core » (le module
happy) : un réglage, un remplacement fait par un autre module ou par un test vaut donc ici aussi.
happy.py réimporte chaque fonction : « happy.nom » et « core.nom » restent valables.
"""
import sys
import contextlib
import itertools
import os
import queue
import re
import requests
import subprocess
import threading
import time

import happy_os
import happy_pannes

_core = sys.modules.get("happy") or sys.modules["__main__"]


def _sortie(message: str):
    if _core.sortie_callback:
        _core.sortie_callback(message)
    else:
        print(message)


# Ce que la synthèse lirait mal, écrit comme il se dit. Une autre langue apporte les siens (web/langues/xx.json, « voix »).
_ORAL = {"code": "Le code s'affiche à l'écran.", "lien": "un lien", "&": "et", "%": "pour cent", "€": "euros", "°": "degrés",
         "=>": "donc", "->": "vers", "+": "plus", "alerte": "Petite alerte, "}


def _voix_langue() -> dict:
    """{} quand HAPPY parle français ; sinon la voix à prendre et les mots à dire dans la langue affichée."""
    l = vars(_core).get("_langue")
    return l.voix() if l is not None else {}


def _voix_homme(langue: str = ""):
    """La voix naturelle (happy_pocket) quand c'est elle qui parle, sinon None."""
    st = vars(_core).get("_pocket")
    return st if st is not None and st.actif(langue) else None


def _sans_voix() -> bool:
    """Autre langue, sans voix pour elle sur ce PC : HAPPY répond par écrit, il ne lit pas de l'anglais avec un accent français."""
    v = _core._voix_langue()
    if not v:
        return False
    if _voix_homme(v["langue"]):
        return False
    kok = vars(_core).get("_kokoro")
    if v.get("kokoro") and kok is not None and kok.actif():
        return False
    return not _core.voix_piper_presente() and not _core._voix_systeme(v["langue"])


_voix_video = {}                              # voix Piper d'une vidéo dans une autre langue {chemin: voix}
_voix_francaise = {"id": None}                # la voix de Windows choisie avant qu'une autre langue ne la change


def _voix_systeme(langue: str) -> str:
    """Identifiant d'une voix de Windows (ou du système) qui parle cette langue, ou "" : le japonais n'a pas de voix Piper."""
    if not _core.TTS_DISPONIBLE:
        return ""
    noms = {"en": "english", "es": "spanish", "de": "german", "ja": "japanese"}
    try:
        moteur = _core._initialiser_moteur_voix()
        for x in (moteur.getProperty("voices") or []) if moteur is not None else []:
            codes = " ".join(c.decode("ascii", "ignore") if isinstance(c, bytes) else str(c) for c in (getattr(x, "languages", None) or []))
            if re.search(rf"\b{langue}[-_]|{noms.get(langue, langue)}", f"{x.id} {x.name} {codes}", re.I):
                return x.id
    except Exception:
        _core.logger.exception("Voix de Windows : liste illisible.")
    return ""


def _synthese_systeme(texte: str, chemin: str, langue: str) -> bool:
    """La phrase dite par une voix de Windows de cette langue, dans un fichier WAV. False s'il n'y en a pas."""
    voix = _core._voix_systeme(langue)
    if not voix:
        return False
    try:
        with _core.verrou_voix:
            moteur = _core._initialiser_moteur_voix()
            avant = moteur.getProperty("voice")
            try:
                moteur.setProperty("voice", voix)
                moteur.save_to_file(texte, chemin)
                moteur.runAndWait()
            finally:
                if avant:
                    moteur.setProperty("voice", avant)
        return os.path.isfile(chemin) and os.path.getsize(chemin) > 1000
    except Exception:
        _core.logger.exception("Voix de Windows : enregistrement impossible.")
        return False


def _texte_pour_voix(texte: str) -> str:
    """Prépare le texte à PRONONCER (pas celui affiché) : retire emojis,
    markdown et blocs de code, rend la ponctuation plus naturelle à l'oral,
    puis raccourcit à la dernière phrase complète sous `longueur_max_parole`."""
    # Les blocs de code ne se lisent pas à voix haute.
    v = _core._voix_langue()
    oral = dict(_ORAL, **v.get("oral", {}))
    t = re.sub(r"```.*?```", f" {oral['code']} ", texte, flags=re.S)
    t = re.sub(r"`([^`]*)`", r"\1", t)          # code en ligne
    t = re.sub(r"https?://\S+", oral["lien"], t)    # URLs imprononçables
    if not v:
        # Les voix françaises lisent « Happy » à la française, sans le s (« Jarvi ») : on l'écrit comme il se dit.
        t = re.sub(r"\bJ\.A\.R\.V\.I\.S\.?|\bjarvis\b", "Jarvisse", t, flags=re.I)
        t = re.sub(r"\bK\.A\.I\.R\.O\.?|\bkairo\b", "Kaïro", t, flags=re.I)   # 6.1 : « Kairo » lu « Kèro » sinon
    t = re.sub(r"\bH\.A\.P\.P\.Y\.?", "Happy", t)                                  # 6.4 : le sigle se dit comme un mot
    t = _core._RE_EMOJI.sub(" ", t)                    # emojis : jamais lus à voix haute
    t = re.sub(r"^\s*[-*+•]\s+", "", t, flags=re.M)  # puces
    t = re.sub(r"^\s*\d+[.)]\s+", "", t, flags=re.M)  # listes numérotées
    t = re.sub(r"[#>*_~|\\]", "", t)             # symboles markdown
    # Mots-symboles que la synthèse lirait mal ou pas du tout.
    t = (t.replace("&", f" {oral['&']} ").replace("%", f" {oral['%']}")
          .replace("€", f" {oral['€']}").replace("°C", f" {oral['°']}").replace("°", f" {oral['°']}")
          .replace("=>", f" {oral['=>']} ").replace("->", f" {oral['->']} ").replace("/", " ")
          .replace("+", f" {oral['+']} "))
    # Ponctuation orale : chaque ligne devient une phrase (pause naturelle),
    # les deux-points / tirets / points-virgules deviennent de simples virgules.
    lignes = [l.strip() for l in t.splitlines() if l.strip()]
    t = " ".join(l if l[-1] in ".!?…" else l + "." for l in lignes)
    t = re.sub(r"\s*[:;—–]\s*", ", ", t)
    t = re.sub(r"\s+-\s+", ", ", t)
    t = re.sub(r"\(([^)]*)\)", r", \1, ", t)       # parenthèses -> incise
    t = re.sub(r"\.{2,}|…", "...", t)
    t = re.sub(r"\s+([,.!?])", r"\1", t)
    t = re.sub(r",\s*,+", ",", t)
    t = re.sub(r",\s*([.!?])", r"\1", t)
    if _core.CONFIG.get("voix_calmer_exclamations", True):
        t = re.sub(r"!+", ".", t)
        # « Attention, ... » en tête de phrase est dit sur un ton sec et
        # alarmé : à l'oral on l'adoucit (l'affichage et les toasts, eux,
        # gardent « Attention »).
        if oral["alerte"]:
            t = re.sub(r"\bAttention\b\s*[,:]?\s*", oral["alerte"], t)
        # Mots de 3+ lettres tout en majuscules (hors sigles courts) : lus
        # avec insistance par la synthèse, on les met en minuscules.
        t = re.sub(r"\b[A-ZÀ-Ý]{4,}\b", lambda m: m.group(0).lower(), t)
    t = " ".join(t.split())

    limite = _core.CONFIG.get("longueur_max_parole", 0) or 0
    if limite and len(t) > limite:
        tronque = t[:limite]
        # On coupe à la dernière fin de phrase pour ne pas s'arrêter net.
        coupe = max(tronque.rfind(". "), tronque.rfind("! "), tronque.rfind("? "))
        if coupe > limite * 0.4:
            t = tronque[:coupe + 1]
        else:
            t = tronque.rstrip() + "…"
    return t.strip()


def arreter_parole():
    """Coupe immédiatement la parole en cours (Piper et/ou voix Windows).
    Sûr à appeler depuis n'importe quel thread."""
    pass
    _core._GENERATION_PAROLE += 1            # invalide les phrases en attente d'un LecteurPhrases
    with _core._verrou_processus:
        proc = _core._processus_audio
        _core._processus_audio = None
    if proc is not None:
        try:
            if proc.poll() is None:
                proc.terminate()
        except Exception:
            pass
    if _core.WINDOWS:
        try:
            import winsound
            winsound.PlaySound(None, winsound.SND_PURGE)
        except Exception:
            pass
    if _core.moteur_voix and _core._pyttsx3_en_cours.is_set():
        # Seulement si pyttsx3 parle vraiment : stop() à vide laisse le
        # moteur dans un état où le runAndWait suivant se bloque.
        try:
            _core.moteur_voix.stop()
        except Exception:
            pass


def _avertir_une_fois(message: str):
    if message not in _core._avertissements_vus:
        _core._avertissements_vus.add(message)
        _core.logger.warning(message)


def _dans_ma_langue(texte):
    """Une phrase écrite dans le code, dans la langue choisie (inchangée en français)."""
    l = vars(_core).get("_langue")
    return l.t(texte) if l is not None else texte


def parler(texte: str):
    """Affiche et prononce une réponse de l'assistant. Utilise la voix
    locale Piper, sinon retombe sur la voix Windows (pyttsx3)."""
    # Outil appelé par l'IA : c'est elle qui formulera la réponse avec ce
    # résultat. Sans ce silence, HAPPY disait tout deux fois (« Paris : +12°C »
    # puis « Il fait 12 degrés à Paris ») et l'outil attendait la fin de sa
    # propre phrase avant de rendre la main à l'IA.
    if getattr(_core._local_lecteur, "muet", False):
        return
    if not texte or getattr(_core._local_lecteur, "deja_affiche", None) != texte:
        _core._sortie(f"{_core.NOM_ASSISTANT} > {texte}")      # l'interface traduit elle-même ce qu'elle affiche
    if not texte:
        return
    if getattr(_core._local_lecteur, "capture", None) is None:
        _core.noter_dit(texte)                                 # l'IA saura que c'est dit : on peut rebondir dessus
    texte_ecrit, texte = texte, _core._dans_ma_langue(texte)
    # Demande venue du téléphone : la réponse part vers le téléphone, le PC se tait.
    capture = getattr(_core._local_lecteur, "capture", None)
    if capture is not None:
        capture.append(texte)
        return
    # Une réponse est en train d'être lue en flux par CE thread (les outils
    # appelés pendant la génération parlent aussi) : on s'insère dans sa file
    # au lieu de couper ou de chevaucher sa voix.
    lecteur = getattr(_core._local_lecteur, "lecteur", None)
    if lecteur is not None and lecteur.actif():
        lecteur.ajouter(texte)
        return
    scene, point = vars(_core).get("_scene"), vars(_core).get("_point")
    if scene is not None and scene.en_cours() or point is not None and point.en_cours():      # « présente-toi », « fais-moi un point » : une alerte s'affiche, elle ne les coupe pas
        return
    if point is not None and point.deja_dite(texte_ecrit):          # le point vient d'être dit en entier, avec ses images
        return
    if _core.ARRET_TOUR.is_set() or _core.VOIX_COUPEE.is_set():     # bouton Stop / Mute : le texte reste affiché, mais plus de voix
        return
    # Nouvelle réponse -> on coupe la précédente au lieu de l'enchaîner.
    if _core.CONFIG.get("couper_parole_precedente", True):
        _core.arreter_parole()

    a_dire = _core._texte_pour_voix(texte)
    if not a_dire or _core._sans_voix():
        return
    _core._prononcer(a_dire)


def _mots(texte: str) -> set:
    return set(re.findall(r"[a-zàâäçéèêëîïôöùûüÿœ']{3,}", (texte or "").lower()))


class je_parle:
    """`with je_parle():` autour de tout ce qui sort par les enceintes (voix, lecture en flux)."""
    def __enter__(self):
        with _core._verrou_parole:
            _core.PAROLE["en_cours"] += 1
            if _core.PAROLE["en_cours"] == 1:
                _core.PAROLE["debut"] = time.time()

    def __exit__(self, *_):
        with _core._verrou_parole:
            _core.PAROLE["en_cours"] = max(0, _core.PAROLE["en_cours"] - 1)
            _core.PAROLE["fin"] = time.time()


def parle_pendant(debut: float, fin: float = None) -> bool:
    """Vrai si HAPPY parlait (ou finissait de parler) entre `debut` et `fin` (par défaut : maintenant)."""
    fin = time.time() if fin is None else fin
    with _core._verrou_parole:
        if _core.PAROLE["en_cours"]:
            return True
        return _core.PAROLE["debut"] <= fin and _core.PAROLE["fin"] + _core.MARGE_ECHO_S >= debut and _core.PAROLE["fin"] > 0


def attendre_fin_parole(max_s: float = 60.0):
    """Attend que HAPPY ait fini de parler, plus la marge d'écho."""
    limite = time.time() + max_s
    while time.time() < limite and (_core.PAROLE["en_cours"] or time.time() - _core.PAROLE["fin"] < _core.MARGE_ECHO_S):
        time.sleep(0.05)


def _ma_voix(texte: str, debut: float) -> bool:
    """Ce que le micro vient d'entendre est-il HAPPY lui-même ? Capturé pendant qu'il parlait ET surtout fait de ses
    propres mots (est_echo) -> oui. Ta vraie réponse, même rapide, passe : ses mots ne sont pas ceux de HAPPY."""
    if not _core.parle_pendant(debut):
        return False
    # Le mot de réveil ne compte pas dans la comparaison (HAPPY dit souvent son nom), sauf s'il est seul.
    autres = _core._mots(texte) - _core._mots(_core.MOT_REVEIL)
    return _core.est_echo(" ".join(autres) if autres else texte, 20.0, 0.3)   # 0,3 : l'écho des enceintes est souvent mal transcrit, on ne garde que ce qui ne ressemble presque pas à HAPPY


def _noter_parole(texte: str):
    maintenant = time.time()
    _core._PAROLES_RECENTES.append((maintenant, _core._mots(texte)))
    if _core.LATENCE["fin_parole"]:
        _core.LATENCE["derniere_s"] = round(maintenant - _core.LATENCE["fin_parole"], 2)
        _core.LATENCE["mesures"].append(_core.LATENCE["derniere_s"])
        _core.LATENCE["fin_parole"] = 0.0
        _core.logger.info("Voix : réponse %.1f s après la fin de ta phrase.", _core.LATENCE["derniere_s"])


def est_echo(texte: str, fenetre_s: float = 15.0, seuil: float = 0.5) -> bool:
    """Vrai si ce que le micro a entendu est surtout ce que HAPPY vient de dire (sa voix
    dans les enceintes) : au moins la moitié des mots se retrouvent dans ses dernières phrases."""
    mots = _core._mots(texte)
    if not mots:
        return True
    recents = set()
    for t, m in list(_core._PAROLES_RECENTES):
        if time.time() - t < fenetre_s:
            recents |= m
    return len(mots & recents) / len(mots) >= seuil


def decider_interruption(texte: str) -> str:
    """Pendant que HAPPY parle : « stop », « tais-toi »… -> "stop" ; une vraie phrase qui n'est pas
    l'écho de sa propre voix -> "naturelle" (elle devient ta demande suivante) ; sinon ""."""
    if _core._est_interruption(texte):
        _core.logger.info("Interruption vocale : « %s »", texte)
        return "stop"
    scene = vars(_core).get("_scene")
    if scene is not None and scene.en_cours():      # « présente-toi » : une voix dans la pièce ne la coupe pas, seul « stop » le fait
        return ""
    if _core.CONFIG.get("interruption_naturelle", True) and len((texte or "").split()) >= 2 and not _core.est_echo(texte):
        _core.logger.info("Interruption naturelle : « %s »", texte)
        _core._INTERRUPTION.update(texte=texte, t=time.time())
        return "naturelle"
    return ""


def prendre_interruption(age_max_s: float = 20.0) -> str:
    """Ce que tu as dit en coupant la parole à HAPPY (une seule fois), sinon ""."""
    texte = _core._INTERRUPTION["texte"] if time.time() - _core._INTERRUPTION["t"] < age_max_s else ""
    _core._INTERRUPTION["texte"] = ""
    return texte


def _prononcer(a_dire: str):
    """Prononce un texte DÉJÀ préparé (voir _texte_pour_voix), sans rien
    afficher : voix d'homme ou Kokoro (selon le choix) -> Piper -> voix Windows. Partagé par
    parler() et par la lecture en flux."""
    if _core.VOIX_COUPEE.is_set():
        return
    _core._noter_parole(a_dire)
    with _core.je_parle():
        _core._prononcer_sans_suivi(a_dire)


def _prononcer_sans_suivi(a_dire: str):
    kok = vars(_core).get("_kokoro")
    if (_voix_homme() or (kok is not None and kok.actif())) and _core.LECTURE_AUDIO_DISPONIBLE and _core._parler_piper(a_dire):
        return                                  # voix d'homme ou Kokoro (la synthèse locale les choisit d'elle-même)
    if _core.CONFIG.get("utiliser_piper", True) or _core.CONFIG.get("voix_moteur") == "piper":
        if not _core.PIPER_DISPONIBLE:
            _core._avertir_une_fois("Piper indisponible (import échoué) : "
                              + vars(_core).get("PIPER_ERREUR", "?"))
        elif not _core.LECTURE_AUDIO_DISPONIBLE:
            _core._avertir_une_fois("Piper prêt mais 'playsound' est indisponible.")
        elif _core._parler_piper(a_dire):
            return
    if _core.TTS_DISPONIBLE:
        with _core.verrou_voix:
            moteur = _core._initialiser_moteur_voix()
            if moteur is None:
                return
            _core._pyttsx3_en_cours.set()
            try:
                langue = _core._voix_langue().get("langue")
                if _voix_francaise["id"] is None:
                    _voix_francaise["id"] = moteur.getProperty("voice") or ""
                choisie = _core._voix_systeme(langue) if langue else _voix_francaise["id"]
                if choisie:
                    moteur.setProperty("voice", choisie)
                if vars(_core).get("_modes") is not None:
                    moteur.setProperty("volume", _core._modes.volume())
                moteur.say(a_dire)
                moteur.runAndWait()
            except Exception:
                _core.logger.exception("Erreur de la voix Windows (pyttsx3).")
            finally:
                _core._pyttsx3_en_cours.clear()


def _trouver_modele_piper() -> str:
    """Cherche le modèle .onnx : d'abord le chemin du config, puis les
    dossiers 'voix' (à côté de l'exe / du script, bundle PyInstaller,
    ~/.happy/voix). Dans un dossier, on prend en priorité une voix
    FRANÇAISE (fr_*.onnx), sinon n'importe quel .onnx. Dans une autre
    langue : une voix de cette langue (en_*.onnx), ou rien."""
    import glob
    v = _core._voix_langue()
    prefixe = (v.get("piper") or v["langue"] + "_") if v else ""
    perso = _core.CONFIG.get("voix_piper_modele", "")
    if perso and os.path.isfile(perso) and os.path.isfile(perso + ".json") and os.path.basename(perso).startswith(prefixe):
        return perso
    dossiers = []
    if getattr(sys, "frozen", False):
        dossiers.append(os.path.join(os.path.dirname(sys.executable), "voix"))
        if hasattr(sys, "_MEIPASS"):
            dossiers.append(os.path.join(sys._MEIPASS, "voix"))
    dossiers.append(os.path.join(os.path.dirname(os.path.abspath(_core.__file__)), "voix"))
    dossiers.append(os.path.join(_core.DOSSIER_DONNEES, "voix"))
    for d in dossiers:
        modeles = sorted(glob.glob(os.path.join(d, "*.onnx")))
        modeles = [m for m in modeles if os.path.isfile(m + ".json") and os.path.basename(m).startswith(prefixe)]
        modeles.sort(key=lambda m: not os.path.basename(m).startswith("fr_"))
        if modeles:
            return modeles[0]
    raise FileNotFoundError("Aucun modèle Piper (.onnx + .onnx.json) trouvé. "
                            "Dossiers testés : " + " | ".join(dossiers))


def voix_piper_presente() -> str:
    """Chemin du modèle Piper trouvé, ou "" s'il manque."""
    try:
        return _core._trouver_modele_piper()
    except FileNotFoundError:
        return ""


def telecharger_voix_piper() -> dict:
    """Télécharge la voix Piper de la langue affichée (en arrière-plan). Renvoie l'état tout de suite."""
    if _core._telechargement_piper["en_cours"]:
        return dict(_core._telechargement_piper)
    if _core._voix_langue() and not _core._voix_langue().get("piper_url"):
        _core._telechargement_piper["message"] = ("Cette langue parle avec la voix de Windows : ajoute-la dans Paramètres › Heure et langue › "
                                                  "Voix › Ajouter des voix, puis relance HAPPY.")
        return dict(_core._telechargement_piper)
    url = str(_core._voix_langue().get("piper_url") or _core.CONFIG.get("piper_url_voix", "") or _core.URL_VOIX_PIPER)
    dossier = os.path.join(_core.DOSSIER_DONNEES, "voix")

    def tache():
        _core._telechargement_piper.update(en_cours=True, pourcent=0, message="Téléchargement de la voix Piper (≈ 60 Mo)…")
        try:
            os.makedirs(dossier, exist_ok=True)
            for suffixe, taille_min in ((".json", 20), ("", 1_000_000)):           # petit fichier d'abord
                cible = os.path.join(dossier, os.path.basename(url) + suffixe)
                with requests.get(url + suffixe, stream=True, timeout=(10, 120)) as r:
                    r.raise_for_status()
                    total, recu = int(r.headers.get("Content-Length", 0) or 0), 0
                    with open(cible + ".part", "wb") as f:
                        for bloc in r.iter_content(1 << 16):
                            f.write(bloc)
                            recu += len(bloc)
                            if total and suffixe == "":
                                _core._telechargement_piper["pourcent"] = int(recu * 100 / total)
                if os.path.getsize(cible + ".part") < taille_min:
                    raise RuntimeError("fichier reçu incomplet")
                os.replace(cible + ".part", cible)
            pass
            _core._voix_piper = None                          # rechargée à la prochaine phrase
            _core._telechargement_piper.update(pourcent=100, message="Voix Piper installée : HAPPY parle maintenant avec elle.")
            _core.logger.info("Voix Piper téléchargée dans %s", dossier)
        except Exception as e:
            _core._telechargement_piper["message"] = (f"Téléchargement impossible ({happy_pannes.raison(e)}). Tu peux aussi placer "
                                                f"{os.path.basename(url)} et son .onnx.json dans {dossier}")
            _core.logger.warning("Téléchargement de la voix Piper impossible : %s", e)
            for f in os.listdir(dossier) if os.path.isdir(dossier) else []:
                if f.endswith(".part"):
                    try:
                        os.remove(os.path.join(dossier, f))
                    except OSError:
                        pass
        finally:
            _core._telechargement_piper["en_cours"] = False

    threading.Thread(target=tache, daemon=True, name="jarvis-voix-piper").start()
    return dict(_core._telechargement_piper, en_cours=True)


def _verifier_voix_piper_au_demarrage():
    """Au lancement : la voix choisie manque ? On la télécharge une fois (désactivable). Piper parle en attendant."""
    time.sleep(20)
    st = vars(_core).get("_pocket")
    if (st is not None and _core.CONFIG.get("voix_moteur") in st.VOIX and _core.CONFIG.get("voix_homme_telechargement_auto", True)
            and st.langue_parlee() in st.LANGUES and not st.modele_present()):
        _core.logger.info("Voix naturelle choisie mais absente : téléchargement automatique.")
        st.telecharger()
    if (_core.PIPER_DISPONIBLE and _core.CONFIG.get("piper_telechargement_auto", True)
            and not _core.voix_piper_presente() and _core._charger_module_piper()):
        _core.logger.info("Aucune voix Piper trouvée : téléchargement automatique.")
        _core.telecharger_voix_piper()


def _charger_voix_piper():
    """Charge le modèle .onnx une seule fois (le chargement prend ~1 s)."""
    import happy_langue
    if happy_langue.langue_du_fil():                                   # une vidéo dans une autre langue : sa voix, sans toucher à celle de la conversation
        chemin = _core._trouver_modele_piper()
        if chemin not in _voix_video:
            _voix_video.clear()
            _voix_video[chemin] = _core.PiperVoice.load(chemin)
        return _voix_video[chemin]
    if _core._voix_piper is None:
        if not _core._charger_module_piper():
            raise RuntimeError("Le moteur Piper est indisponible : " + (_core.PIPER_ERREUR or "paquet absent"))
        chemin = _core._trouver_modele_piper()
        _core._voix_piper = _core.PiperVoice.load(chemin)
        _core._chemin_voix_piper_chargee = chemin
        _core.logger.info("Voix Piper chargée : %s", chemin)
    return _core._voix_piper


def _niveau_depuis_pcm16(donnees) -> float:
    """Niveau 0..1 d'un bloc PCM 16 bits (RMS adouci)."""
    import array
    n = len(donnees) // 2
    if n <= 0:
        return 0.0
    echantillons = array.array("h", bytes(donnees[:n * 2]))
    if sys.byteorder == "big":
        echantillons.byteswap()
    pas = max(1, n // 512)                       # sous-échantillonnage : coût négligeable
    vus = echantillons[::pas]
    rms = (sum(x * x for x in vus) / len(vus)) ** 0.5
    return max(0.0, min(1.0, (rms / 4500.0) ** 0.7))


def _mesurer_micro(donnees):
    pass
    nouveau = _core._niveau_depuis_pcm16(donnees)
    _core._niveau_micro_valeur = max(nouveau, _core._niveau_micro_valeur * 0.6)
    _core._niveau_micro_heure = time.time()


def niveau_micro() -> float:
    """Dernier volume mesuré au micro (retombe à 0 si le micro est coupé)."""
    age = time.time() - _core._niveau_micro_heure
    if age > 0.5:
        return 0.0
    return _core._niveau_micro_valeur * max(0.0, 1.0 - age * 2)


class _FluxMesure:
    """Proxy du flux du micro : transmet tout, et mesure le volume au passage."""

    def __init__(self, flux):
        self._flux = flux

    def read(self, *args, **kwargs):
        donnees = self._flux.read(*args, **kwargs)
        try:
            _core._mesurer_micro(donnees)
        except Exception:
            pass
        return donnees

    def __getattr__(self, nom):
        return getattr(self._flux, nom)


def _ouvrir_micro(**options):
    """Micro choisi dans Réglages (micro_index) ; si ce micro a disparu, micro par défaut."""
    index = _core.CONFIG.get("micro_index")
    if isinstance(index, int) and not isinstance(index, bool) and index >= 0:
        try:
            return _core.sr.Microphone(device_index=index, **options)
        except Exception:
            _core.logger.warning("Micro n°%s introuvable : micro par défaut utilisé.", index)
    return _core.sr.Microphone(**options)


def _appliquer_sensibilite(r):
    """À appeler APRÈS adjust_for_ambient_noise : 50 = inchangé, 100 = seuil ÷4, 0 = seuil ×4."""
    try:
        s = max(0, min(100, int(_core.CONFIG.get("micro_sensibilite", 50))))
    except (TypeError, ValueError):
        s = 50
    if s != 50:
        r.energy_threshold = max(50.0, min(8000.0, r.energy_threshold * 2 ** ((50 - s) / 25)))


def _entrees_audio() -> list:
    """Les vrais micros, une fois chacun. PyAudio donne aussi les haut-parleurs, et répète chaque micro pour chaque pilote de
    Windows ; seuls ceux du pilote MME s'ouvrent à coup sûr à 16 kHz. Le nom complet vient des autres pilotes (MME le coupe à 31 lettres)."""
    try:
        audio = _core.sr.Microphone.get_pyaudio().PyAudio()
    except Exception:
        return []
    try:
        appareils = [audio.get_device_info_by_index(i) for i in range(audio.get_device_count())]
        appareils = [a for a in appareils if int(a.get("maxInputChannels") or 0) > 0 and a.get("name")]
        mme = {h["index"] for h in (audio.get_host_api_info_by_index(i) for i in range(audio.get_host_api_count())) if h.get("name") == "MME"}
    except Exception:
        return []
    finally:
        audio.terminate()
    choisi = _core.CONFIG.get("micro_index")                   # celui déjà choisi reste dans la liste, quel que soit son pilote
    gardes = [a for a in appareils if a.get("hostApi") in mme or a["index"] == choisi] if mme else appareils
    noms = [str(a["name"]) for a in appareils]
    return [(int(a["index"]), max([n for n in noms if n.startswith(str(a["name"]))], key=len)) for a in gardes
            if not re.search(r"mappeur|mapper|pilote de capture audio principal|primary sound capture", str(a["name"]), re.I)]


def lister_micros() -> list:
    """[(index, nom)] des entrées audio ; vide si PyAudio est absent."""
    entrees = _entrees_audio()
    if entrees:
        return entrees
    try:
        noms = _core.sr.Microphone.list_microphone_names()
    except Exception:
        return []
    return [(i, n) for i, n in enumerate(noms)
            if n and not re.search(r"mappeur|mapper|pilote de capture audio principal|primary sound capture", n, re.I)]


def definir_mot_reveil(mot: str) -> bool:
    """Change le mot de réveil (lettres, 3 à 20 caractères). Pris en compte tout de suite."""
    pass
    mot = re.sub(r"\s+", " ", (mot or "").strip().lower())
    if not re.fullmatch(r"[a-zàâäçéèêëîïôöùûüÿœ' -]{3,20}", mot):
        return False
    _core.MOT_REVEIL = mot
    _core.CONFIG["mot_reveil"] = mot
    _core.sauvegarder_config()
    return True


def _mesurer_source(source):
    """À appeler juste après `with sr.Microphone() as source:`."""
    try:
        source.stream = _core._FluxMesure(source.stream)
    except Exception:
        _core.logger.debug("Mesure du niveau micro indisponible.", exc_info=True)


def _calculer_enveloppe_wav(chemin: str, pas: float = 0.03):
    """Liste de niveaux 0..1 (un par `pas` secondes) d'un wav PCM 16 bits."""
    import wave
    with wave.open(chemin, "rb") as w:
        if w.getsampwidth() != 2:
            return None
        canaux, cadence = w.getnchannels(), w.getframerate()
        donnees = w.readframes(w.getnframes())
    taille_bloc = int(cadence * pas) * canaux * 2
    if taille_bloc <= 0 or not donnees:
        return None
    niveaux = [_core._niveau_depuis_pcm16(donnees[i:i + taille_bloc])
               for i in range(0, len(donnees), taille_bloc)]
    crete = max(niveaux) or 1.0
    return [min(1.0, n / crete) for n in niveaux]


def niveau_parole():
    """Volume instantané de la voix de HAPPY, ou None si on ne le connaît pas."""
    env = _core._enveloppe_parole
    if env is None:
        return None
    debut, niveaux, pas = env
    i = int((time.time() - debut) / pas)
    if i < 0 or i >= len(niveaux):
        return 0.0
    # petit lissage avec le bloc voisin
    suivant = niveaux[min(i + 1, len(niveaux) - 1)]
    return 0.7 * niveaux[i] + 0.3 * suivant


def _reveil_ignore() -> bool:
    """Le mot de réveil doit être ignoré (sourdine posée ou micro coupé)."""
    return _core.SOURDINE_REVEIL.is_set() or _core.MICRO_COUPE.is_set()


def _prevenir(crochets, *args):
    for crochet in list(crochets):
        try:
            crochet(*args)
        except Exception:
            _core.logger.exception("Crochet audio en échec.")


def _au_volume_du_mode(chemin: str) -> str:
    """Le même fichier, plus doux quand le mode de vie le demande (happy_modes). "" : volume à zéro, rien à jouer.
    L'original ne change pas : l'orbe en suit le niveau."""
    modes = vars(_core).get("_modes")
    volume = modes.volume() if modes is not None else 1.0
    if volume >= 1 or not chemin.lower().endswith(".wav"):
        return chemin
    if volume <= 0:
        return ""
    import wave
    import numpy as np
    with wave.open(chemin, "rb") as w:
        format_, donnees = w.getparams(), w.readframes(w.getnframes())
    if format_.sampwidth != 2:
        return chemin
    doux = chemin[:-4] + "_mode.wav"
    with wave.open(doux, "wb") as w:
        w.setparams(format_)
        w.writeframes((np.frombuffer(donnees, dtype="<i2") * volume).astype("<i2").tobytes())
    return doux


def _jouer_fichier_audio(chemin: str) -> bool:
    """Joue un fichier audio.

    - .wav sous Windows : `winsound` (intégré, aucune dépendance, coupable
      instantanément via arreter_parole()).
    - exe PyInstaller : lecture dans le processus courant. NE JAMAIS lancer
      `sys.executable -c ...` ici : dans l'exe, sys.executable est Happy.exe
      lui-même -> une nouvelle fenêtre Happy s'ouvrirait à chaque phrase.
    - script Python : sous-processus interruptible (comportement d'origine).
    """
    pass
    if _core.CROCHETS_VOIX and chemin.lower().endswith(".wav"):
        _core._prevenir(_core.CROCHETS_VOIX, chemin, _core._TEXTE_WAV.get(chemin, ""))
    try:
        chemin = _core._au_volume_du_mode(chemin)
    except Exception:
        _core.logger.exception("Volume du mode : lecture au volume habituel.")
    if not chemin:
        return True
    if _core.WINDOWS and chemin.lower().endswith(".wav"):
        pass
        try:
            import winsound
            try:
                env = _core._calculer_enveloppe_wav(chemin)
                _core._enveloppe_parole = (time.time(), env, 0.03) if env else None
            except Exception:
                _core._enveloppe_parole = None
            if not os.environ.get("JARVIS_TEST"):                # un test ne parle jamais pour de vrai
                winsound.PlaySound(chemin, winsound.SND_FILENAME)
            return True
        except Exception:
            _core.logger.exception("Lecture WAV (winsound) impossible.")
            return False
        finally:
            _core._enveloppe_parole = None
    if not _core.WINDOWS:
        # macOS / Linux : le lecteur du système (afplay, pw-play, paplay, aplay), interruptible
        # par arreter_parole() comme sous Windows. Sans lecteur : playsound, comme avant.
        import happy_os
        lecteur = happy_os.lecteur_audio(chemin)
        if lecteur:
            try:
                if chemin.lower().endswith(".wav"):
                    try:
                        env = _core._calculer_enveloppe_wav(chemin)
                        _core._enveloppe_parole = (time.time(), env, 0.03) if env else None
                    except Exception:
                        _core._enveloppe_parole = None
                proc = subprocess.Popen(lecteur, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                with _core._verrou_processus:
                    _core._processus_audio = proc
                proc.wait()
                with _core._verrou_processus:
                    if _core._processus_audio is proc:
                        _core._processus_audio = None
                return True
            except Exception:
                _core.logger.exception("Lecture audio par le lecteur du système impossible.")
            finally:
                _core._enveloppe_parole = None
    if getattr(sys, "frozen", False):
        try:
            _core.playsound(chemin)
            return True
        except Exception:
            _core.logger.exception("Lecture audio impossible.")
            return False
    try:
        code = "import sys; from playsound import playsound; playsound(sys.argv[1])"
        kwargs = {}
        if _core.WINDOWS and hasattr(subprocess, "CREATE_NO_WINDOW"):
            kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW
        proc = subprocess.Popen([sys.executable, "-c", code, chemin], **kwargs)
        with _core._verrou_processus:
            _core._processus_audio = proc
        proc.wait()
        with _core._verrou_processus:
            if _core._processus_audio is proc:
                _core._processus_audio = None
        return True
    except Exception:
        try:
            _core.playsound(chemin)
            return True
        except Exception:
            _core.logger.exception("Lecture audio impossible.")
            return False


def _synthese_piper_vers(texte: str, chemin: str, silence_avant: float = 0.0, piper_seul: bool = False) -> bool:
    """Synthèse locale via Piper -> fichier WAV `chemin`. Retourne False en
    cas d'échec. `silence_avant` (secondes) ajoute un blanc au début : c'est
    ce qui sépare deux phrases synthétisées dans deux fichiers (lecture en
    flux), comme Piper le fait lui-même à l'intérieur d'un même texte.

    Pour un rendu plus naturel : débit légèrement ralenti, intonation et
    rythme plus variables, et un vrai silence entre les phrases (Piper les
    enchaîne sinon quasi sans respirer).

    Si la voix naturelle (happy_pocket) ou Kokoro (happy_kokoro) est choisie, c'est elle qui synthétise ;
    en cas d'échec, Piper."""
    _core._TEXTE_WAV[chemin] = texte
    homme = None if piper_seul else _voix_homme()
    if homme is not None and homme.parole_vers(texte, chemin, silence_avant):
        return True
    kok = None if piper_seul else vars(_core).get("_kokoro")      # piper_seul : « Piper » choisi pour une vidéo
    if kok is not None and kok.actif() and kok.synthese_vers(texte, chemin, silence_avant):
        return True
    if not _core._charger_module_piper():
        return False
    try:
        with _core.verrou_voix:
            voix = _core._charger_voix_piper()
            cfg = None
            if _core.SynthesisConfig is not None:
                cfg = _core.SynthesisConfig(
                    length_scale=float(_core.CONFIG.get("voix_piper_longueur", 1.08)),
                    noise_scale=float(_core.CONFIG.get("voix_piper_variation", 0.55)),
                    noise_w_scale=float(_core.CONFIG.get("voix_piper_rythme", 0.7)),
                )
            pause = max(0.0, float(_core.CONFIG.get("voix_piper_pause", 0.40)))
            with _core.wave.open(chemin, "wb") as fichier_wav:
                if hasattr(voix, "synthesize") and cfg is not None:
                    fichier_wav.setnchannels(1)
                    fichier_wav.setsampwidth(2)
                    premier = True
                    for morceau in voix.synthesize(texte, syn_config=cfg):
                        if premier:
                            fichier_wav.setframerate(morceau.sample_rate)
                            taux = morceau.sample_rate
                            premier = False
                            if silence_avant > 0:
                                fichier_wav.writeframes(b"\x00\x00" * int(taux * silence_avant))
                        else:   # silence entre deux phrases
                            fichier_wav.writeframes(b"\x00\x00" * int(taux * pause))
                        fichier_wav.writeframes(morceau.audio_int16_bytes)
                    if premier:
                        return False
                elif hasattr(voix, "synthesize_wav"):   # piper-tts 1.3+
                    voix.synthesize_wav(texte, fichier_wav)
                else:                                    # anciennes versions
                    voix.synthesize(texte, fichier_wav)
    except Exception:
        _core.logger.exception("Échec de la synthèse Piper -> repli sur une autre voix.")
        return False
    return True


def _parler_piper(texte: str) -> bool:
    """Synthèse locale via Piper -> WAV -> lecture. Retourne False en cas
    d'échec pour que `parler()` retombe sur la voix Windows."""
    if _voix_homme():
        return _parler_par_phrases(texte)
    if not _core._synthese_piper_vers(texte, _core.CHEMIN_AUDIO_PIPER):
        return False
    return _core._jouer_fichier_audio(_core.CHEMIN_AUDIO_PIPER)


def _parler_par_phrases(texte: str) -> bool:
    """Dit la première phrase dès qu'elle est prête, et calcule la suivante pendant ce temps : une longue réponse
    ne fait pas attendre plus qu'une courte. « Stop » abandonne ce qui reste."""
    gen, prets = _core._GENERATION_PAROLE, queue.Queue(maxsize=1)
    base = _core.CHEMIN_AUDIO_PIPER[:-4]

    def calculer():
        ok = True
        for i, (morceau, silence) in enumerate(_core._pocket.couper_parole(texte)):
            if gen != _core._GENERATION_PAROLE or not ok:
                break
            chemin = f"{base}_{i % 4}.wav"
            try:
                ok = _core._synthese_piper_vers(morceau, chemin, silence)
            except Exception:
                ok = False
                _core.logger.exception("Synthèse par phrases impossible.")
            prets.put(chemin if ok else "")
        prets.put(None)

    threading.Thread(target=calculer, daemon=True, name="jarvis-voix-phrases").start()
    dit = False
    while (chemin := prets.get()) is not None:
        if gen != _core._GENERATION_PAROLE:
            dit = True                                             # interrompu : on vide la file sans rien dire
        elif chemin:
            dit = _core._jouer_fichier_audio(chemin) or dit
    return dit


def _sans_raisonnement_flux(brut: str) -> str:
    """Retire les blocs <think>…</think> d'un texte reçu EN FLUX. Un bloc
    ouvert mais pas encore fermé est caché, et un début de balise coupé en
    fin de texte ("<thi") est retenu : le résultat ne fait que s'allonger
    (jamais de retour en arrière), ce qui permet de n'émettre que le neuf."""
    t = re.sub(r"<\s*(think|thinking|reasoning)\s*>.*?<\s*/\s*\1\s*>", "", brut,
               flags=re.S | re.I)
    t = re.sub(r"<\s*(think|thinking|reasoning)\s*>.*$", "", t, flags=re.S | re.I)
    m = re.search(r"<\s*/?\s*[a-z]*\s*$", t, flags=re.I)
    if m:
        nom = re.sub(r"[<\s/]", "", m.group(0)).lower()
        if any(mot.startswith(nom) for mot in _core._MOTS_RAISONNEMENT):
            t = t[:m.start()]
    return t


class DecoupeurPhrases:
    """Découpe un texte reçu morceau par morceau en phrases prononçables.
    Les phrases trop courtes ("Oui.") sont fusionnées avec la suivante, rien
    n'est coupé dans un bloc de code, et une phrase interminable est coupée
    à une virgule."""

    MIN_CARACTERES = 24
    MAX_SANS_PONCTUATION = 220
    _RE_COUPE = re.compile(r"[.!?…]+[\"»)\]]*\s+|\n+")

    def __init__(self):
        self._brut = ""
        self._deja_vu = 0           # caractères de texte "propre" déjà passés au tampon
        self._tampon = ""
        self.complet = ""           # tout le texte propre reçu jusqu'ici

    def alimenter(self, morceau: str) -> list:
        self._brut += morceau
        propre = _core._sans_raisonnement_flux(self._brut)
        self._tampon += propre[self._deja_vu:]
        self._deja_vu = len(propre)
        self.complet = propre
        return self._extraire(final=False)

    def vider(self) -> list:
        return self._extraire(final=True)

    def _position_coupe(self, final: bool):
        t = self._tampon
        if t.count("```") % 2 == 1 and not final:
            return None                                  # bloc de code ouvert : on attend
        for m in self._RE_COUPE.finditer(t):
            if len(t[:m.end()].strip()) >= self.MIN_CARACTERES:
                return m.end()
        if len(t) > self.MAX_SANS_PONCTUATION:
            virgule = t.rfind(", ", 0, self.MAX_SANS_PONCTUATION - 20)
            if virgule > self.MIN_CARACTERES:
                return virgule + 2
            espace = t.rfind(" ", self.MIN_CARACTERES, self.MAX_SANS_PONCTUATION)
            if espace > 0:
                return espace + 1                        # pas de virgule : coupe à un espace
        return None

    def _extraire(self, final: bool) -> list:
        phrases = []
        while True:
            coupe = self._position_coupe(final)
            if coupe is None:
                break
            phrase, self._tampon = self._tampon[:coupe].strip(), self._tampon[coupe:]
            if phrase:
                phrases.append(phrase)
        if final and self._tampon.strip():
            phrases.append(self._tampon.strip())
            self._tampon = ""
        return phrases


def _piper_utilisable() -> bool:
    """Mêmes conditions que parler() pour choisir une voix locale (voix d'homme, Kokoro ou Piper)."""
    kok = vars(_core).get("_kokoro")
    if (_voix_homme() or (kok is not None and kok.actif())) and _core.LECTURE_AUDIO_DISPONIBLE:
        return True
    return bool((_core.CONFIG.get("utiliser_piper", True) or _core.CONFIG.get("voix_moteur") == "piper")
                and _core.PIPER_DISPONIBLE and _core.LECTURE_AUDIO_DISPONIBLE)


class LecteurPhrases:
    """Lit des phrases au fur et à mesure qu'on les `ajouter()`. `terminer()`
    attend la fin de la lecture. Une nouvelle `arreter_parole()` (appui sur le
    micro, nouvelle réponse, « stop »...) abandonne ce qui reste à dire."""

    def __init__(self):
        self._gen = _core._GENERATION_PAROLE
        # File bornée : le producteur du flux ralentit si la synthèse prend du
        # retard, au lieu d'accumuler des phrases et de la mémoire sans limite.
        self._textes = queue.Queue(maxsize=8)
        self._audios = queue.Queue(maxsize=1)
        self._chemins = itertools.cycle(_core.CHEMINS_AUDIO_FLUX)
        self._dit = 0                 # caractères déjà envoyés à la lecture
        self._nb = 0
        self._ferme = False
        self._verrou = threading.Lock()
        self._piper = _core._piper_utilisable()
        self._t_synthese = threading.Thread(target=self._boucle_synthese, daemon=True,
                                            name="jarvis-flux-synthese")
        self._t_lecture = threading.Thread(target=self._boucle_lecture, daemon=True,
                                           name="jarvis-flux-lecture")
        self._t_synthese.start()
        self._t_lecture.start()

    def actif(self) -> bool:
        return not self._ferme and self._gen == _core._GENERATION_PAROLE

    def ajouter(self, texte: str):
        """Met une phrase en file (texte brut : le nettoyage vocal est fait ici)."""
        if not self.actif() or not texte or _core.VOIX_COUPEE.is_set():
            return
        a_dire = _core._texte_pour_voix(texte)
        if not a_dire or _core._sans_voix():
            return
        with self._verrou:
            # Même plafond que parler() : au-delà de `longueur_max_parole`
            # caractères au total, le reste reste affiché mais n'est pas dit.
            limite = _core.CONFIG.get("longueur_max_parole", 0) or 0
            if limite and self._dit and self._dit + len(a_dire) > limite:
                return
            self._dit += len(a_dire)
            self._nb += 1
        self._textes.put(a_dire)

    def terminer(self, attendre: bool = True):
        """Plus rien à ajouter. Attend (par défaut) la fin de la lecture."""
        if self._ferme:
            return
        self._ferme = True
        self._textes.put(None)
        if attendre:
            self._t_synthese.join(timeout=120)
            self._t_lecture.join(timeout=120)

    def _boucle_synthese(self):
        premier = True
        pause = max(0.0, float(_core.CONFIG.get("voix_piper_pause", 0.40)))
        while True:
            texte = self._textes.get()
            if texte is None:
                self._audios.put(None)
                return
            if self._gen != _core._GENERATION_PAROLE:
                continue                      # interrompu : on vide la file sans synthétiser
            try:
                homme = _voix_homme() if premier else None         # sa première phrase, si elle est longue, part dès une virgule
                for morceau, silence in homme.couper_parole(texte) if homme else [(texte, 0.0 if premier else pause)]:
                    item = ("texte", morceau)
                    if self._gen != _core._GENERATION_PAROLE:
                        break
                    if self._piper:
                        chemin = next(self._chemins)
                        if _core._synthese_piper_vers(morceau, chemin, silence):
                            item = ("wav", chemin)
                        else:
                            self._piper = False   # Piper en échec : repli pour la suite
                    premier = False
                    self._audios.put(item)
            except Exception:
                _core.logger.exception("Synthèse en flux impossible.")

    def _boucle_lecture(self):
        while True:
            item = self._audios.get()
            if item is None:
                return
            if self._gen != _core._GENERATION_PAROLE:
                continue
            genre, valeur = item
            try:
                if genre == "wav":
                    _core._noter_parole(_core._TEXTE_WAV.get(valeur, ""))
                    with _core.je_parle():
                        _core._jouer_fichier_audio(valeur)
                else:
                    _core._prononcer(valeur)
            except Exception:
                _core.logger.exception("Lecture en flux impossible.")


def _observer_locuteur(audio):
    """Reconnaissance de la voix (happy_locuteurs) sur la phrase qui vient d'être comprise :
    la MÊME prise de son, rien n'est réenregistré. Ne bloque ni ne lève jamais."""
    loc = vars(_core).get("_locuteurs")
    if loc is None:
        return
    try:
        import numpy as np
        brut = audio.get_raw_data(convert_rate=16000, convert_width=2)
        loc.observer(np.frombuffer(brut, dtype=np.int16).astype(np.float32) / 32768.0, 16000)
    except Exception:
        _core.logger.exception("Reconnaissance de la voix en échec.")


def reconnaitre(r, audio) -> str:
    """Transcrit ce que le micro a capté : Whisper sur le PC (happy_ecoute) s'il est
    prêt, sinon Google comme avant. Lève sr.UnknownValueError si rien n'est compris,
    comme recognize_google, pour que les boucles d'écoute ne changent pas."""
    texte = _core._reconnaitre_texte(r, audio)
    _core._observer_locuteur(audio)
    if _core.CROCHETS_ECOUTE:
        _core._prevenir(_core.CROCHETS_ECOUTE, audio, texte)
    return texte


def transcription_locale_obligatoire() -> bool:
    """Indique si la transcription locale est active sans repli réseau."""
    ec = vars(_core).get("_ecoute")
    if happy_os.paquet_store() and _core.CONFIG.get("audio_en_ligne_accord") is not True:
        return True                                        # version du Store : rien ne part sans accord, même si happy_ecoute manque
    mode = str(_core.CONFIG.get("transcription_locale", "auto")).lower()
    if mode in ("oui", "true", "1", "on", "strict"):
        return True
    return bool(ec is not None and hasattr(ec, "locale_obligatoire") and ec.locale_obligatoire())


def _langue_ecoute(google: bool = False) -> str:
    """La langue que HAPPY écoute : celle de l'interface (« fr », ou « fr-FR » pour la reconnaissance de Google)."""
    l = vars(_core).get("_langue")
    if l is None:
        return "fr-FR" if google else "fr"
    return l.code_google() if google else l.active()


def _reconnaitre_texte(r, audio) -> str:
    ec = vars(_core).get("_ecoute")
    local_obligatoire = _core.transcription_locale_obligatoire()
    if local_obligatoire and (ec is None or not ec.active()):
        raise _core.sr.RequestError("La transcription locale est obligatoire mais indisponible.")
    if ec is not None and ec.active():
        try:
            texte = ec.depuis_audio_sr(audio)
            if not texte:
                raise _core.sr.UnknownValueError()
            return texte
        except _core.sr.UnknownValueError:
            raise
        except Exception as e:
            if local_obligatoire:
                _core.logger.warning("Whisper local indisponible ; audio conservé sur l'appareil (%s).", str(e)[:200])
                raise _core.sr.RequestError("La transcription locale a échoué ; aucun audio n'a été envoyé en ligne.") from e
            _core.logger.warning("Whisper local indisponible (%s) : reconnaissance en ligne.", str(e)[:200])
            _core._signaler_une_fois("whisper_ko", "La transcription locale ne fonctionne pas : je passe par Google.", 3600)
    texte = r.recognize_google(audio, language=_core._langue_ecoute(True))
    if ec is not None and hasattr(ec, "fantome_seul") and ec.fantome_seul(texte):
        raise _core.sr.UnknownValueError()
    return texte


def _est_interruption(texte: str) -> bool:
    """Court (4 mots max) ET contient un mot d'arrêt : une phrase longue qui
    contient « stop » est du contenu, pas un ordre."""
    l = vars(_core).get("_langue")
    t = (l.commande(texte or "") if l is not None else texte or "").lower().strip()
    return 0 < len(t.split()) <= 4 and bool(_core._RE_STOP_VOCAL.search(t))


class _EcouteInterruption(threading.Thread):
    """Écoute le micro par segments de 3 s tant que HAPPY réfléchit ou parle.

    LIMITE CONNUE : il n'y a pas d'annulation d'écho. La voix de HAPPY sort
    des haut-parleurs et rentre dans le micro ; l'interruption est donc
    fiable avec un casque ou un micro directif, moins avec des enceintes à
    fort volume. Désactivable ("interruption_vocale": false)."""

    def __init__(self):
        super().__init__(daemon=True, name="jarvis-interruption")
        self.arret = threading.Event()

    def run(self):
        try:
            r = _core.sr.Recognizer()
            r.operation_timeout = 6
            with _core._ouvrir_micro() as source:
                r.adjust_for_ambient_noise(source, duration=0.3)
                r.energy_threshold = max(r.energy_threshold * 1.5, 400)
                while not self.arret.is_set():
                    try:
                        audio = r.listen(source, timeout=1, phrase_time_limit=3)
                    except _core.sr.WaitTimeoutError:
                        continue
                    if self.arret.is_set():
                        break
                    try:
                        texte = _core.reconnaitre(r, audio)
                    except Exception:
                        continue
                    if _core.decider_interruption(texte):
                        _core.arreter_parole()
                        return
        except Exception:
            _core.logger.warning("Écoute d'interruption indisponible.", exc_info=True)


@contextlib.contextmanager
def surveiller_interruption(actif: bool = True):
    """Pendant le bloc `with`, dire « stop » coupe la voix de HAPPY.
    N'écoute que si la commande vient de la voix (`actif`)."""
    ecoute = None
    if (actif and _core.CONFIG.get("interruption_vocale", True) and _core.VOIX_DISPONIBLE and not _core.SAFE_MODE_ACTIF
            and not _core.MICRO_COUPE.is_set()):
        ecoute = _core._EcouteInterruption()
        ecoute.start()
    try:
        yield
    finally:
        if ecoute is not None:
            ecoute.arret.set()
            ecoute.join(timeout=4)       # libère le micro avant l'écoute suivante


def conversation_continue_active() -> bool:
    return bool(_core.CONFIG.get("conversation_continue", True)) and _core.VOIX_DISPONIBLE and not _core.SAFE_MODE_ACTIF


def est_fin_conversation(texte: str) -> bool:
    return bool(_core._RE_FIN_CONVERSATION.match((texte or "").lower().strip()))


def ecouter_suite() -> str:
    """Écoute la suite d'une conversation SANS mot de réveil, pendant
    `conversation_delai_s` secondes. Silencieux en cas d'échec ; renvoie ""
    s'il n'y a rien (ou seulement un mot isolé, trop souvent du bruit)."""
    if _core.MICRO_COUPE.is_set():
        return ""
    coupe = _core.prendre_interruption()
    if coupe:                            # tu as coupé la parole à HAPPY : ta phrase est la suite
        _core._sortie(f"Toi > {coupe}")
        fin = _core.ecouter_micro(silencieux=True, delai=0.8, limite=10)     # si tu parlais encore
        return (coupe + " " + fin).strip()
    _core.attendre_fin_parole()                # 6.15 : attend la VRAIE fin de sa voix (lecture en flux comprise) + l'écho
    delai = max(2.0, float(_core.CONFIG.get("conversation_delai_s", 8) or 8))
    texte = _core.ecouter_micro(silencieux=True, delai=delai, limite=12, voix_connues=True, sans_pause=True)
    mots = texte.split()
    if len(mots) < 2 and texte.lower().strip(" .!?,") not in _core._MOTS_SEULS_VALIDES:
        return ""
    return texte


DERNIERE_CAPTURE = {"duree": 0.0, "limite": 0.0}     # durée de la dernière prise de son (secondes d'audio)


def _duree_audio(audio) -> float:
    try:
        return len(audio.frame_data) / float(audio.sample_rate * audio.sample_width)
    except Exception:
        return 0.0


def _voix_etrangere() -> bool:
    """La phrase qu'on vient d'entendre vient d'une voix inconnue (happy_locuteurs) : jamais bloquant."""
    loc = vars(_core).get("_locuteurs")
    try:
        return bool(loc is not None and hasattr(loc, "phrase_etrangere") and loc.phrase_etrangere())
    except Exception:
        return False


def _moteur_ecoute() -> str:
    ec = vars(_core).get("_ecoute")
    try:
        return str(ec.etat().get("modele") or "?") if ec is not None and ec.active() else "en ligne"
    except Exception:
        return "?"


def ecouter_micro(silencieux: bool = False, delai: float = 5, limite: float = 8,
                  voix_connues: bool = False, sans_pause: bool = False) -> str:
    """Capture une phrase au micro et la transcrit en texte.
    `silencieux=True` (conversation continue) : aucun message ni réplique en
    cas de silence, de bruit incompris ou de service indisponible.
    Quand personne n'a appuyé sur un bouton (veille, conversation continue), deux filtres évitent que HAPPY
    réponde à ce qui se dit autour de toi (un cours, la télé) :
      * `voix_connues` : une voix inconnue est ignorée, dès que ta voix est enregistrée (« apprends ma voix ») ;
      * `sans_pause` : une prise de son qui a duré jusqu'à la limite (on parlait sans s'arrêter) est ignorée."""
    if _core.SAFE_MODE_ACTIF:
        if not silencieux:
            _core.parler("Mode sans échec actif : la reconnaissance vocale est désactivée. "
                   "Va dans Diagnostic et clique sur « Réactiver ».")
        return ""
    if _core.MICRO_COUPE.is_set():
        if not silencieux:
            _core._sortie("🔇 Micro coupé : réactive-le (bouton Micro) pour me parler à la voix.")
        return ""
    if not _core.VOIX_DISPONIBLE:
        if not silencieux:
            _core.parler("La reconnaissance vocale n'est pas installée.")
        return ""
    r = _core.sr.Recognizer()
    r.operation_timeout = 10   # sans cela, recognize_google peut attendre indéfiniment
    try:
        with _core._ouvrir_micro() as source:
            _core._mesurer_source(source)
            if not silencieux:
                _core._sortie("🎙️  Je t'écoute...")
            fin = max(0.3, min(1.5, float(_core.CONFIG.get("fin_de_phrase_s", 0.6) or 0.6)))
            r.pause_threshold = fin                          # silence qui termine ta phrase (avant : 0,8 s)
            r.non_speaking_duration = min(fin, 0.4)
            if (silencieux or voix_connues) and _core._CALIBRAGE["seuil"] and time.time() - _core._CALIBRAGE["t"] < 60:
                r.energy_threshold = _core._CALIBRAGE["seuil"]     # conversation : pas de recalibrage à chaque tour
            else:
                r.adjust_for_ambient_noise(source, duration=0.2 if silencieux else 0.5)
                _core._appliquer_sensibilite(r)
                _core._CALIBRAGE.update(seuil=r.energy_threshold, t=time.time())
            debut_capture = time.time()
            try:
                audio = r.listen(source, timeout=delai, phrase_time_limit=limite)
            except _core.sr.WaitTimeoutError:
                return ""
            _core.LATENCE["fin_parole"] = time.time() - r.pause_threshold      # vraie fin de ta phrase
    except (OSError, AttributeError, IOError) as e:
        # Aucun micro, micro débranché ou PyAudio absent : avant, l'exception
        # tuait le thread d'écoute sans aucun message.
        _core.logger.exception("Micro indisponible.")
        _core._sortie(f"Erreur : aucun micro utilisable détecté ({e}). "
                "Branche un micro puis réessaie.")
        return ""
    try:
        DERNIERE_CAPTURE.update(duree=_duree_audio(audio), limite=float(limite))
        texte = _core.reconnaitre(r, audio)
        if _core._ma_voix(texte, debut_capture):
            _core.logger.info("Micro : « %s » ignoré (c'est ma propre voix).", texte[:80])
            return ""
        if sans_pause and limite and DERNIERE_CAPTURE["duree"] >= float(limite) - 0.5:
            _core.logger.info("Micro : « %s » ignoré (on a parlé sans pause jusqu'à la limite : sûrement autour de toi).", texte[:80])
            return ""
        if voix_connues and _voix_etrangere():
            _core.logger.info("Micro : « %s » ignoré (voix inconnue).", texte[:80])
            return ""
        _core.logger.info("Micro : %.1f s de voix, écrite %.1f s après la fin (%s).", DERNIERE_CAPTURE["duree"], time.time() - _core.LATENCE["fin_parole"], _moteur_ecoute())
        _core._sortie(f"Toi > {texte}")
        return texte
    except _core.sr.UnknownValueError:
        if not silencieux:
            _core.parler("Je n'ai pas compris, peux-tu répéter ?")
        return ""
    except _core.sr.RequestError:
        _core.logger.exception("Service de reconnaissance vocale indisponible.")
        if not silencieux:
            if _core.transcription_locale_obligatoire():
                _core.parler("La transcription locale a échoué. Ton audio n'a pas été envoyé en ligne.")
            else:
                _core.parler("Le service de reconnaissance vocale est indisponible.")
        return ""


def _detecteur_reveil():
    import happy_reveil
    return happy_reveil.obtenir(_core.DOSSIER_DONNEES, str(_core.CONFIG.get("reveil_local_modele") or ""))


def _seuil_reveil() -> float:
    try:
        return max(0.1, min(0.95, float(_core.CONFIG.get("reveil_local_seuil", 0.5))))
    except (TypeError, ValueError):
        return 0.5


def _attendre_reveil_local(arret):
    try:
        import numpy as np
        detecteur = _core._detecteur_reveil()
    except Exception as e:
        _core.logger.exception("Réveil local indisponible.")
        _core._avertir_une_fois(f"Réveil local indisponible ({e}) : détection en ligne utilisée.")
        _core.notifier("Réveil local « Hey Jarvis » indisponible : je reviens à la détection en ligne.", "info")
        return _core._REVEIL_INDISPONIBLE
    seuil = _core._seuil_reveil()
    try:
        with _core._ouvrir_micro(sample_rate=16000, chunk_size=1280) as source:
            _core._mesurer_source(source)
            detecteur.reinitialiser()
            while not (arret and arret.is_set()):
                bloc = source.stream.read(1280)
                score = detecteur.score(np.frombuffer(bloc, dtype=np.int16))
                if _core.PAROLE["en_cours"] or time.time() - _core.PAROLE["fin"] < _core.MARGE_ECHO_S:
                    continue                      # HAPPY parle : ne pas se réveiller sur sa propre voix
                if score >= seuil and not _core._reveil_ignore():
                    detecteur.reinitialiser()
                    _core.logger.info("Mot de réveil détecté (local).")
                    return ""
    except (OSError, AttributeError, IOError) as e:
        _core.logger.exception("Micro indisponible pendant la veille.")
        _core._sortie(f"Erreur : micro introuvable ou débranché ({e}). Mode veille arrêté.")
    return None


def _attendre_reveil_porcupine(arret):
    """Écoute avec Porcupine (mot « Happy » entraîné sur la console Picovoice). Même contrat que le réveil local."""
    try:
        import numpy as np
        import happy_porcupine
        detecteur = happy_porcupine.creer(_core.CONFIG)
    except Exception as e:
        _core.logger.warning("Réveil Porcupine indisponible : %s", str(e)[:200])
        _core._avertir_une_fois(f"Réveil Porcupine indisponible ({e}) : détection par la voix transcrite utilisée.")
        _core.notifier(f"Réveil Porcupine indisponible : {str(e)[:120]} Je reviens à la détection classique.", "info")
        return _core._REVEIL_INDISPONIBLE
    try:
        n = detecteur.frame_length
        with _core._ouvrir_micro(sample_rate=16000, chunk_size=n) as source:
            _core._mesurer_source(source)
            while not (arret and arret.is_set()):
                bloc = np.frombuffer(source.stream.read(n), dtype=np.int16)
                if len(bloc) < n:
                    continue
                if _core.PAROLE["en_cours"] or time.time() - _core.PAROLE["fin"] < _core.MARGE_ECHO_S:
                    continue                      # HAPPY parle : ne pas se réveiller sur sa propre voix
                if detecteur.detecte(bloc) and not _core._reveil_ignore():
                    _core.logger.info("Mot de réveil détecté (Porcupine).")
                    return ""
    except (OSError, AttributeError, IOError) as e:
        _core.logger.exception("Micro indisponible pendant la veille.")
        _core._sortie(f"Erreur : micro introuvable ou débranché ({e}). Mode veille arrêté.")
    finally:
        detecteur.close()
    return None


def tester_reveil_porcupine(duree: float = 6.0) -> dict:
    """Réglages › Audio › Tester : écoute `duree` secondes ; dis « Happy » pendant ce temps."""
    if not _core.VOIX_DISPONIBLE:
        return {"ok": False, "message": "Reconnaissance vocale indisponible (micro ou PyAudio absent)."}
    try:
        import numpy as np
        import happy_porcupine
        detecteur = happy_porcupine.creer(_core.CONFIG)
    except Exception as e:
        return {"ok": False, "message": str(e)}
    n, entendu = detecteur.frame_length, 0
    try:
        with _core._ouvrir_micro(sample_rate=16000, chunk_size=n) as source:
            fin = time.monotonic() + max(2.0, min(15.0, duree))
            while time.monotonic() < fin:
                bloc = np.frombuffer(source.stream.read(n), dtype=np.int16)
                if len(bloc) == n and detecteur.detecte(bloc):
                    entendu += 1
    except Exception as e:
        return {"ok": False, "message": f"Micro indisponible : {e}"}
    finally:
        detecteur.close()
    return {"ok": entendu > 0, "entendu": entendu, "message": (
        f"« Happy » entendu {entendu} fois : Porcupine te reconnaît." if entendu else
        "Rien entendu. Dis « Happy » assez près du micro, ou augmente la sensibilité (config.json : porcupine_sensibilite, jusqu'à 0.9).")}


def tester_reveil_local(duree: float = 6.0) -> dict:
    """Réglages › Audio › Tester : écoute `duree` secondes et renvoie le meilleur score
    obtenu (dis « Hey Jarvis » pendant le test) pour vérifier ta prononciation."""
    if not _core.VOIX_DISPONIBLE:
        return {"ok": False, "message": "Reconnaissance vocale indisponible (micro ou PyAudio absent)."}
    try:
        import numpy as np
        detecteur = _core._detecteur_reveil()
    except Exception as e:
        return {"ok": False, "message": f"Réveil local indisponible : {e}"}
    meilleur = 0.0
    try:
        with _core._ouvrir_micro(sample_rate=16000, chunk_size=1280) as source:
            detecteur.reinitialiser()
            fin = time.monotonic() + max(2.0, min(15.0, duree))
            while time.monotonic() < fin:
                meilleur = max(meilleur, detecteur.score(np.frombuffer(source.stream.read(1280), dtype=np.int16)))
    except Exception as e:
        return {"ok": False, "message": f"Micro indisponible : {e}"}
    finally:
        detecteur.reinitialiser()
    seuil = _core._seuil_reveil()
    ok = meilleur >= seuil
    return {"ok": ok, "score": round(meilleur, 3), "seuil": seuil, "message": (
        f"Détecté (score {meilleur:.2f}, seuil {seuil:.2f}). Le réveil local te reconnaît." if ok else
        f"Pas détecté (meilleur score {meilleur:.2f}, seuil {seuil:.2f}). Dis « Hey Jarvis » à l'anglaise "
        "(« hé djarviss »), assez près du micro, ou baisse le seuil.")}


def analyser_reveil(scores_mot: list, scores_fond: list, dt: float = 0.08) -> dict:
    """Scores (un toutes les 80 ms) -> nombre de « Hey Jarvis » entendus, leurs scores, le pire faux réveil
    et le seuil conseillé (entre le plus haut score parasite et le plus bas vrai score)."""
    pics, i, n = [], 0, len(scores_mot)
    while i < n:
        if scores_mot[i] >= 0.1:
            j = i
            while j < n and scores_mot[j] >= 0.05:
                j += 1
            pics.append(round(max(scores_mot[i:j]), 3))
            i = j + int(0.6 / dt)                      # un « Hey Jarvis » = un seul pic
        else:
            i += 1
    faux = round(max(scores_fond or [0.0]), 3)
    vrais = sorted(pics)
    if not vrais:
        conseil = None
    else:
        bas = vrais[0] if len(vrais) < 3 else vrais[1]          # on tolère un essai raté sur trois ou plus
        conseil = round(max(0.1, min(0.95, (faux + bas) / 2 if bas > faux else faux + 0.05)), 2)
    return {"entendus": len(pics), "scores": pics, "faux_max": faux, "seuil_conseille": conseil}


def calibrer_reveil(duree_mot: float = 20.0, duree_fond: float = 15.0):
    """En arrière-plan : phase 1 (dis « Hey Jarvis » plusieurs fois), phase 2 (parle normalement)."""
    def tache():
        try:
            import numpy as np
            detecteur = _core._detecteur_reveil()
            series = {}
            with _core._ouvrir_micro(sample_rate=16000, chunk_size=1280) as source:
                for phase, duree, consigne in (("mot", duree_mot, "Dis « Hey Jarvis » 5 fois, en laissant 2 secondes entre chaque."),
                                               ("fond", duree_fond, "Maintenant parle normalement, SANS dire Happy (lis un texte, par exemple).")):
                    _core.CALIBRAGE_REVEIL.update(etape=phase, message=consigne)
                    detecteur.reinitialiser()
                    fin, valeurs = time.monotonic() + duree, []
                    while time.monotonic() < fin:
                        valeurs.append(float(detecteur.score(np.frombuffer(source.stream.read(1280), dtype=np.int16))))
                    series[phase] = valeurs
            r = _core.analyser_reveil(series["mot"], series["fond"])
            seuil = _core._seuil_reveil()
            r["seuil_actuel"] = seuil
            r["detectes_au_seuil_actuel"] = sum(1 for x in r["scores"] if x >= seuil)
            _core.CALIBRAGE_REVEIL.update(etape="fini", resultat=r, message=(
                f"J'ai entendu « Hey Jarvis » {r['entendus']} fois (scores {', '.join(f'{x:.2f}' for x in r['scores']) or 'aucun'}) ; "
                f"{r['detectes_au_seuil_actuel']} auraient déclenché le seuil actuel ({seuil:.2f}). Pire faux réveil en parlant : "
                f"{r['faux_max']:.2f}." + (f" Seuil conseillé : {r['seuil_conseille']:.2f}." if r["seuil_conseille"] else
                                           " Aucun « Hey Jarvis » reconnu : rapproche-toi du micro et prononce « hé djarviss ».")))
        except Exception as e:
            _core.logger.exception("Calibrage du réveil impossible.")
            _core.CALIBRAGE_REVEIL.update(etape="fini", resultat=None, message=f"Calibrage impossible : {str(e)[:120]}")
    if _core.CALIBRAGE_REVEIL["etape"] in ("mot", "fond"):
        return
    _core.CALIBRAGE_REVEIL.update(etape="mot", message="Préparation du micro…", resultat=None)
    threading.Thread(target=tache, daemon=True, name="jarvis-calibrage-reveil").start()


def trouver_mot_reveil(texte: str, mot: str = None) -> tuple:
    """(trouvé, reste de la phrase) : le mot de réveil, écrit comme Whisper l'a compris.
    Souple sur l'orthographe (« Jarvisse », « Djarvis », « j'arvis », « jar vis ») mais pas au point de
    confondre « j'arrive » ou « Travis » (ressemblance >= 85 % sur le mot entier)."""
    import difflib
    texte = re.sub(r"ハッピー?|はっぴー?", " Happy ", texte or "")            # le japonais l'écrit comme il l'entend
    mot = _core._normaliser_reveil(mot or _core.MOT_REVEIL)
    variantes = {mot} | set(_core._VARIANTES_REVEIL.get(mot, ()))
    jetons = [(m.group(0), m.end()) for m in re.finditer(r"[^\s,.!?;:]+", texte or "")]
    propres = [_core._normaliser_reveil(j) for j, _f in jetons]
    # 7.0.12 : le mot de réveil se dit au DÉBUT de la phrase (« Happy, ... », « Hey Happy, ... »). Là, on accepte les
    # transcriptions approximatives que Google/Whisper donnent pour « Happy » dit à la française (« Api », « Rapi »,
    # « Épi »...) ; ailleurs dans la phrase, on reste strict pour ne pas se réveiller sur n'importe quel « api ».
    amorces = {"hey", "he", "hee", "eh", "e", "ok", "okay", "dis", "salut", "hello", "yo", "ho", "oh"}
    debut_phrase = 0
    while debut_phrase < len(propres) - 1 and propres[debut_phrase] in amorces and debut_phrase < 2:
        debut_phrase += 1
    souples = set(_core._VARIANTES_DEBUT.get(mot, ()))
    for i, p in enumerate(propres):
        au_debut = i <= debut_phrase
        candidats = [(p, jetons[i][1])]
        if i + 1 < len(jetons):
            candidats.append((p + propres[i + 1], jetons[i + 1][1]))
        for candidat, fin in candidats:
            if candidat and (candidat in variantes or (au_debut and candidat in souples)):
                return True, (texte or "")[fin:].strip(" ,.!?;:")
        for candidat, fin in candidats:
            if not candidat:
                continue
            seuil = 0.75 if (au_debut and len(mot) >= 5) else 0.85
            if difflib.SequenceMatcher(None, candidat, mot).ratio() >= seuil:
                return True, (texte or "")[fin:].strip(" ,.!?;:")
    return False, ""


def _normaliser_reveil(t: str) -> str:
    import unicodedata
    t = unicodedata.normalize("NFD", str(t or "").lower())
    return re.sub(r"[^a-z]", "", "".join(c for c in t if unicodedata.category(c) != "Mn"))


def _alternatives_google(r, audio) -> list:
    """Autres transcriptions possibles d'une phrase COURTE (<= 3 s) quand la reconnaissance en ligne est utilisée.
    Liste vide si Whisper local est actif, si la phrase est longue, ou en cas d'erreur (jamais bloquant)."""
    try:
        ec = vars(_core).get("_ecoute")
        if (ec is not None and ec.active()) or _core.transcription_locale_obligatoire():
            return []
        if len(audio.frame_data) / float(audio.sample_rate * audio.sample_width) > 3.0:
            return []
        rep = r.recognize_google(audio, language=_core._langue_ecoute(True), show_all=True)
        alts = rep.get("alternative", []) if isinstance(rep, dict) else []
        return [str(a.get("transcript", "")) for a in alts[1:6] if a.get("transcript")]
    except Exception:
        return []


def _reveil_second_avis(audio, texte: str) -> tuple:
    """(trouvé, reste) : « Happy » cherché par le deuxième moteur. La suite de la phrase reste celle du premier, plus juste."""
    ec = vars(_core).get("_ecoute")
    try:
        avis = ec.second_avis(audio) if ec is not None and hasattr(ec, "second_avis") else ""
    except Exception:
        _core.logger.warning("Veille : la deuxième écoute a échoué.", exc_info=True)
        return False, ""
    trouve, reste = _core.trouver_mot_reveil((avis or "").lower())
    if not trouve or not reste:
        return trouve, ""
    morceaux = re.split(r",\s*", texte, maxsplit=1)
    if len(morceaux) == 2 and len(morceaux[0].split()) <= 3:
        return True, morceaux[1].strip(" ,.!?;:")
    return True, (" ".join(texte.split()[1:]) or reste).strip(" ,.!?;:")


def attendre_mot_reveil(arret: "threading.Event" = None) -> str:
    """Écoute en continu jusqu'à percevoir le mot de réveil ('Happy').
    Retourne le reste de la phrase (peut être vide si on a juste dit
    'Happy' seul). Si `arret` est déclenché, la fonction s'arrête et
    retourne None."""
    if _core.SAFE_MODE_ACTIF or not _core.VOIX_DISPONIBLE:
        return None
    if _core.CONFIG.get("reveil_porcupine", False):
        resultat = _core._attendre_reveil_porcupine(arret)
        if resultat is not _core._REVEIL_INDISPONIBLE:
            return resultat
    elif _core.CONFIG.get("reveil_local", False):
        resultat = _core._attendre_reveil_local(arret)
        if resultat is not _core._REVEIL_INDISPONIBLE:
            return resultat
    r = _core.sr.Recognizer()
    r.operation_timeout = 10
    try:
        with _core._ouvrir_micro() as source:
            _core._mesurer_source(source)
            r.adjust_for_ambient_noise(source, duration=0.5)
            _core._appliquer_sensibilite(r)
            fin = max(0.3, min(1.5, float(_core.CONFIG.get("fin_de_phrase_s", 0.6) or 0.6)))
            r.pause_threshold, r.non_speaking_duration = fin, min(fin, 0.4)
            while not (arret and arret.is_set()):
                debut_capture = time.time()
                try:
                    audio = r.listen(source, timeout=3, phrase_time_limit=6)
                except _core.sr.WaitTimeoutError:
                    continue
                fin_capture = time.time() - r.pause_threshold
                if _core.PAROLE["en_cours"]:
                    continue                      # HAPPY parle : c'est sa voix dans les enceintes (sa phrase dit souvent « Happy »)
                try:
                    texte = _core.reconnaitre(r, audio).lower()
                except _core.sr.UnknownValueError:
                    texte = ""
                except _core.sr.RequestError:
                    # service de reconnaissance injoignable : on évite de
                    # boucler à pleine vitesse sur une erreur réseau.
                    time.sleep(2)
                    continue
                trouve, reste = _core.trouver_mot_reveil(texte)
                if not trouve:
                    # phrase courte (« Happy » seul) non reconnue : Google propose d'autres transcriptions, on les essaie
                    for alt in _core._alternatives_google(r, audio):
                        trouve, reste = _core.trouver_mot_reveil(alt.lower())
                        if trouve:
                            texte = alt.lower()
                            break
                if not trouve:
                    trouve, reste = _core._reveil_second_avis(audio, texte)
                    if trouve and not texte:
                        _core._observer_locuteur(audio)
                    texte = texte or ("happy" if trouve else "")
                if not trouve and texte:          # jamais ce qui a été dit : seulement qu'on l'a entendu, pour comprendre un réveil raté
                    _core.logger.info("Veille : phrase entendue sans le mot « %s » (%d mots).", _core.MOT_REVEIL, len(texte.split()))
                if trouve and _core._ma_voix(texte, debut_capture):
                    _core.logger.info("Veille : « %s » ignoré (c'est ma propre voix).", texte[:80])
                    continue
                if trouve and _voix_etrangere():
                    _core.logger.info("Veille : « %s » ignoré (voix inconnue).", texte[:80])
                    continue
                if trouve and not _core._reveil_ignore():
                    _core._CALIBRAGE.update(seuil=r.energy_threshold, t=time.time())       # la commande qui suit s'écoute tout de suite, sans recalibrer sur ta voix
                    _core.LATENCE["fin_parole"] = fin_capture
                    return reste
    except (OSError, AttributeError, IOError) as e:
        _core.logger.exception("Micro indisponible pendant la veille.")
        _core._sortie(f"Erreur : micro introuvable ou débranché ({e}). Mode veille arrêté.")
    return None
