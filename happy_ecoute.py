"""
H.A.P.P.Y. -- TRANSCRIPTION VOCALE LOCALE (Whisper sur le PC)
================================================================
Avant : ce que tu disais à HAPPY partait chez Google (PC) ou chez Groq
(téléphone) pour être transcrit. Maintenant, Whisper (faster-whisper) tourne
sur la carte graphique du PC : plus rapide, privé, sans quota, et ça marche
sans Internet. Avec le réveil local « Hey Jarvis », toute la chaîne vocale
reste chez toi.

    * carte graphique NVIDIA (CUDA) : modèle « small » (bon en français, ~0,5 Go) ;
    * sinon, processeur : modèle « base » (plus léger) ;
    * le modèle est téléchargé une seule fois (Hugging Face) dans ~/.happy/whisper ;
    * en cas de souci (modèle pas téléchargé, carte graphique capricieuse...), HAPPY le dit et
      n'envoie rien en ligne. La reconnaissance en ligne sert seulement sans la bibliothèque,
      ou si tu l'autorises (Réglages : « Transcrire ma voix sur le PC » sur Désactivé).

Installation : pip install faster-whisper
Carte graphique (facultatif) : pip install nvidia-cublas-cu12 "nvidia-cudnn-cu12==9.*"
"""
import glob
import io
import os
import re
import site
import sys
import threading
import time

import happy_os

_core = None
_verrou = threading.Lock()                # une transcription à la fois (le modèle n'est pas réentrant)
_etat = {"obj": None, "cle": None, "appareil": "", "modele": "", "erreur": "", "chargement": False,
         "charge_s": 0.0, "dernier_ms": 0}
FANTOMES = ("sous-titr", "merci d'avoir regardé", "merci d'avoir regarde", "amara.org", "abonnez-vous",
            "à la prochaine", "merci à tous", "merci beaucoup.", "sous-titres réalisés")
# Mots isolés que Whisper « entend » sur un bruit ou un souffle (jamais une vraie demande à HAPPY) :
# ignorés seulement quand ils sont SEULS. « oui », « non », « merci » restent (vraies réponses possibles).
FANTOMES_SEULS = {"yeah", "you", "thank you", "thanks", "bye", "parfait", "y'a", "ya", "hmm", "hum", "euh", "heu",
                  "ah", "oh", "okay", "voila", "voilà", "bon", "alors", "...", ""}


def fantome_seul(texte: str) -> bool:
    return re.sub(r"[\s.,!?…]+", " ", (texte or "").lower()).strip() in FANTOMES_SEULS


def whisper_installe() -> bool:
    try:
        import faster_whisper  # noqa: F401
        return True
    except Exception:
        return False


def parakeet_installe() -> bool:
    try:
        import onnx_asr  # noqa: F401
        return True
    except Exception:
        return False


def installe() -> bool:
    """Un moteur de transcription locale est installé (Parakeet ou Whisper)."""
    return parakeet_installe() or whisper_installe()


def moteur() -> str:
    """Réglage « moteur_voix » : auto (Parakeet s'il est installé, sinon Whisper) | parakeet | whisper.
    Parakeet TDT 0.6B v3 (NVIDIA, CC-BY-4.0) : ≈ 5 % d'erreurs en français (FLEURS), au niveau de Whisper large-v3,
    et plusieurs fois plus rapide sur un processeur sans carte graphique ; pas de phrases inventées sur du silence.
    Whisper reste le moteur de secours (et celui des fichiers audio compressés : webm, ogg, mp4…)."""
    v = str(_core.CONFIG.get("moteur_voix", "auto") if _core else "auto").lower()
    if v == "whisper" or (_PARAKEET["echec"] and v != "parakeet"):
        return "whisper" if whisper_installe() else ("parakeet" if parakeet_installe() else "whisper")
    if parakeet_installe():
        return "parakeet"
    return "whisper"


def audio_en_ligne_permis() -> bool:
    """La voix peut-elle partir chez Google ou Groq ? Dans la version du Microsoft Store, seulement après un accord donné dans Réglages › Audio."""
    return not happy_os.paquet_store() or (_core.CONFIG.get("audio_en_ligne_accord") if _core else False) is True


def active() -> bool:
    """Réglage « transcription_locale » : auto (si installé) | oui | non."""
    v = str(_core.CONFIG.get("transcription_locale", "auto") if _core else "auto").lower()
    return installe() and (v not in ("non", "false", "0", "off") or not audio_en_ligne_permis())


def locale_obligatoire() -> bool:
    """En mode actif, ne jamais envoyer l'audio à un service distant en secours."""
    if not audio_en_ligne_permis():
        return True
    v = str(_core.CONFIG.get("transcription_locale", "auto") if _core else "auto").lower()
    return v in ("oui", "true", "1", "on", "strict") or (v == "auto" and installe())


def _bibliotheques_cuda():
    """Windows : les DLL CUDA installées par pip (nvidia-cublas-cu12, nvidia-cudnn-cu12)
    ne sont pas dans le PATH ; on les ajoute pour que CTranslate2 les trouve."""
    if os.name != "nt":
        return
    bases = list(getattr(site, "getsitepackages", lambda: [])()) + [site.getusersitepackages()]
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        bases.append(sys._MEIPASS)
    for base in bases:
        for dossier in glob.glob(os.path.join(base, "nvidia", "*", "bin")):
            try:
                os.add_dll_directory(dossier)
            except (OSError, AttributeError):
                pass
            os.environ["PATH"] = dossier + os.pathsep + os.environ.get("PATH", "")


def _essais():
    """[(appareil, type de calcul, modèle)] du plus rapide au plus sûr."""
    voulu = str(_core.CONFIG.get("whisper_modele", "auto") or "auto")
    appareil = str(_core.CONFIG.get("whisper_appareil", "auto") or "auto")
    gpu = [("cuda", "int8_float16", "small" if voulu == "auto" else voulu)]
    cpu = [("cpu", "int8", "base" if voulu == "auto" else voulu)]
    return gpu if appareil == "cuda" else cpu if appareil == "cpu" else gpu + cpu


def _threads_cpu() -> int:
    coeurs = max(1, os.cpu_count() or 2)
    defaut = max(1, min(2, coeurs // 2))
    try:
        demande = int(_core.CONFIG.get("whisper_threads", defaut)) if _core else defaut
    except (TypeError, ValueError):
        demande = defaut
    return max(1, min(coeurs, demande))


MODELE_PARAKEET = "nemo-parakeet-tdt-0.6b-v3"
DEPOT_PARAKEET = "istupakov/parakeet-tdt-0.6b-v3-onnx"
FICHIERS_PARAKEET = ("config.json", "vocab.txt", "encoder-model.int8.onnx", "decoder_joint-model.int8.onnx")
_PARAKEET = {"obj": None, "erreur": "", "chargement": False, "charge_s": None, "echec": False, "telechargement": False, "essai": 0.0}
_verrou_parakeet = threading.Lock()


def _dossier_parakeet() -> str:
    return os.path.join(_core.DOSSIER_DONNEES, "parakeet-tdt-0.6b-v3")


def parakeet_present() -> bool:
    """Tous ses fichiers sont là (chacun n'y est posé qu'une fois complet)."""
    return all(os.path.isfile(os.path.join(_dossier_parakeet(), f)) for f in FICHIERS_PARAKEET)


def telecharger_parakeet():
    """Va chercher Parakeet (≈ 660 Mo, une seule fois) en arrière-plan : pendant ce temps, Whisper écoute. onnx_asr ne s'en charge pas
    si le dossier existe déjà : il le croit complet, même vide. Après un échec, prochain essai une heure plus tard ; ce qui est reçu est gardé."""
    with _verrou_parakeet:
        if _PARAKEET["telechargement"] or os.environ.get("JARVIS_SANS_MODELE") or time.time() - _PARAKEET["essai"] < 3600:
            return
        _PARAKEET.update(telechargement=True, essai=time.time())
    def tache():
        try:
            import shutil
            from huggingface_hub import snapshot_download
            dossier = _dossier_parakeet()
            os.makedirs(dossier, exist_ok=True)
            if shutil.disk_usage(dossier).free < 2_000_000_000:
                raise OSError("moins de 2 Go libres sur le disque")
            _core.logger.info("Parakeet : téléchargement en cours (660 Mo).")
            snapshot_download(DEPOT_PARAKEET, local_dir=dossier, allow_patterns=list(FICHIERS_PARAKEET))
            _PARAKEET.update(telechargement=False, echec=False, erreur="")
            if charger_parakeet() is not None:
                _core.notifier("🎙️ Mon oreille la plus précise est installée : je te comprends mieux, et plus vite.")
        except Exception as e:
            _PARAKEET["erreur"] = str(e)[:400]
            _core.logger.warning("Parakeet : téléchargement impossible (%s). Whisper continue, nouvel essai plus tard.", str(e)[:200])
        finally:
            _PARAKEET["telechargement"] = False
    threading.Thread(target=tache, daemon=True, name="happy-parakeet").start()


def charger_parakeet(force: bool = False):
    """Charge Parakeet. Renvoie le modèle, ou None s'il n'est pas utilisable (pas encore téléchargé : ça démarre en arrière-plan)."""
    if _PARAKEET["obj"] is None and parakeet_installe() and not parakeet_present():
        telecharger_parakeet()
        return None
    with _verrou:
        if _PARAKEET["obj"] is not None and not force:
            return _PARAKEET["obj"]
        if not parakeet_installe():
            _PARAKEET["erreur"] = "onnx-asr n'est pas installé (pip install \"onnx-asr[cpu,hub]\")."
            return None
        import numpy as np
        import onnx_asr
        import onnxruntime as rt
        _PARAKEET.update(chargement=True, erreur="")
        debut = time.time()
        try:
            options = rt.SessionOptions()
            options.intra_op_num_threads = max(2, min(4, (os.cpu_count() or 4) // 2))
            m = onnx_asr.load_model(MODELE_PARAKEET, path=_dossier_parakeet(), quantization="int8", sess_options=options)
            m.recognize(np.zeros(16000, dtype=np.float32), sample_rate=16000)          # essai tout de suite
            _PARAKEET.update(obj=m, erreur="", echec=False, charge_s=round(time.time() - debut, 1))
            _core.logger.info("Parakeet prêt (%.1f s).", time.time() - debut)
            return m
        except Exception as e:
            _PARAKEET.update(obj=None, erreur=str(e)[:400], echec=True)
            _core.logger.warning("Parakeet impossible : %s (Whisper prend le relais).", str(e)[:300])
            return None
        finally:
            _PARAKEET["chargement"] = False


def charger(force: bool = False):
    """Charge le moteur choisi (Parakeet ou Whisper). Renvoie le modèle ou None."""
    if force:
        _PARAKEET["echec"] = False
    if moteur() == "parakeet":
        m = charger_parakeet(force)
        if m is not None or not whisper_installe():
            return m
    return charger_whisper(force)


def charger_whisper(force: bool = False):
    """Charge (et télécharge au premier usage) le modèle Whisper. Renvoie le modèle ou None."""
    with _verrou:
        cle = (str(_core.CONFIG.get("whisper_modele", "auto")), str(_core.CONFIG.get("whisper_appareil", "auto")))
        if _etat["obj"] is not None and _etat["cle"] == cle and not force:
            return _etat["obj"]
        if not whisper_installe():
            _etat["erreur"] = "faster-whisper n'est pas installé (pip install faster-whisper)."
            return None
        import numpy as np
        from faster_whisper import WhisperModel
        _bibliotheques_cuda()
        dossier = os.path.join(_core.DOSSIER_DONNEES, "whisper")
        os.makedirs(dossier, exist_ok=True)
        _etat.update(chargement=True, erreur="")
        debut = time.time()
        erreurs = []
        try:
            for appareil, calcul, modele in _essais():
                try:
                    # CTranslate2 peut sinon utiliser tous les cœurs disponibles.
                    options = {}
                    if appareil == "cpu":
                        options.update(cpu_threads=_threads_cpu(), num_workers=1)
                    m = WhisperModel(modele, device=appareil, compute_type=calcul,
                                     download_root=dossier, **options)
                    # les DLL CUDA manquantes ne se révèlent qu'à la première transcription : on essaie tout de suite
                    list(m.transcribe(np.zeros(16000, dtype=np.float32), language="fr", beam_size=1)[0])
                    _etat.update(obj=m, cle=cle, appareil=appareil, modele=modele, erreur="",
                                 charge_s=round(time.time() - debut, 1))
                    _core.logger.info("Whisper local prêt : %s sur %s (%.1f s).", modele, appareil, time.time() - debut)
                    return m
                except Exception as e:
                    erreurs.append(f"{modele}/{appareil} : {str(e)[:140]}")
                    _core.logger.warning("Whisper %s sur %s impossible : %s", modele, appareil, str(e)[:300])
            _etat.update(obj=None, erreur=" ; ".join(erreurs)[:400])
            return None
        finally:
            _etat["chargement"] = False


def _filtrer(segments, info=None) -> str:
    segments = list(segments)
    if segments and all((getattr(s, "no_speech_prob", 0) or 0) > 0.6 and (getattr(s, "avg_logprob", 0) or 0) < -0.8
                        for s in segments):
        return ""                                   # du bruit, pas de la parole
    texte = " ".join((getattr(s, "text", "") or "").strip() for s in segments).strip()
    bas = texte.lower()
    if len(texte) < 70 and any(f in bas for f in FANTOMES):
        return ""                                   # Whisper « invente » parfois ces phrases sur du silence
    if fantome_seul(texte):
        return ""
    return re.sub(r"\s+", " ", texte)


def _wav_en_tableau(octets: bytes):
    """WAV PCM 16 bits (ce qu'envoie le téléphone) -> tableau float32 mono 16 kHz, sans passer par PyAV.
    Renvoie None si ce n'est pas un WAV PCM 16 bits : l'appelant laisse alors faster-whisper décoder."""
    if len(octets) < 44 or octets[:4] != b"RIFF" or octets[8:12] != b"WAVE":
        return None
    import wave
    import numpy as np
    try:
        with wave.open(io.BytesIO(octets)) as w:
            if w.getsampwidth() != 2 or w.getcomptype() != "NONE":
                return None
            canaux, frequence = w.getnchannels(), w.getframerate()
            brut = w.readframes(w.getnframes())
    except (wave.Error, EOFError):
        return None
    son = np.frombuffer(brut, dtype="<i2").astype(np.float32) / 32768.0
    if canaux > 1:
        son = son[: len(son) // canaux * canaux].reshape(-1, canaux).mean(axis=1)
    if frequence != 16000 and len(son):
        n = max(1, int(round(len(son) * 16000 / frequence)))
        son = np.interp(np.linspace(0, len(son) - 1, n), np.arange(len(son)), son).astype(np.float32)
    return son


# Mots propres à HAPPY donnés à Whisper comme amorce : il les écrit correctement au lieu de « l'eau l'eau » pour
# « l'hologramme ». Courte exprès : une amorce longue peut ressortir telle quelle quand on n'entend que du bruit.
VOCABULAIRE = "hologramme, mode Réalité, Docteur PC, scanner, Boost, Spotify, agenda, minuteur"


def amorce(langue: str = "fr") -> str:
    nom = str(getattr(_core, "NOM_ASSISTANT", "Happy") or "Happy").title()
    if langue != "fr":                       # le vocabulaire est français : il ferait écrire Whisper en français
        return f"{nom}."
    mots = str((_core.CONFIG.get("whisper_vocabulaire") if _core else None) or VOCABULAIRE).strip()
    return f"{nom}. {mots}." if mots else f"{nom}."


def recopie_amorce(texte: str, indice: str) -> bool:
    """Sur du bruit, Whisper recopie parfois son amorce (« hologramme, mode Réalité, Docteur PC… ») :
    trois mots ou plus, tous pris dans l'amorce, ce n'est pas l'utilisateur qui parle."""
    mots = re.findall(r"[\w']+", (texte or "").lower())
    connus = set(re.findall(r"[\w']+", (indice or "").lower()))
    return len(mots) >= 3 and all(m in connus for m in mots)


def gain_auto(audio):
    """Voix captée de loin (micro intégré du portable) : on remonte le volume avant la transcription, jusqu'à ×8,
    pour que le pic atteigne 0,5. Un son déjà fort, ou qui n'est que du souffle, reste tel quel."""
    import numpy as np
    if not isinstance(audio, np.ndarray) or audio.size == 0:
        return audio
    pic = float(np.percentile(np.abs(audio), 99.9))
    if pic <= 1e-4 or pic >= 0.25:
        return audio
    return np.clip(audio * min(8.0, 0.5 / pic), -1.0, 1.0).astype(np.float32)


def transcrire(audio, langue: str = None, indice: str = None) -> str:
    """`audio` : tableau numpy float32 (16 kHz mono), octets d'un fichier audio (webm, ogg,
    mp4, wav...) ou chemin. Renvoie le texte ("" si on n'entend que du bruit).
    Lève une exception si le modèle local est indisponible (l'appelant revient alors en ligne).
    `indice` : amorce donnée à Whisper (par défaut le nom de l'assistant) pour qu'il écrive bien « Happy »
    même prononcé à la française."""
    audio = gain_auto(audio)
    langue = langue or getattr(_core, "_langue_ecoute", lambda: "fr")()
    if moteur() == "parakeet" and langue != "ja":            # Parakeet parle 25 langues d'Europe, pas le japonais
        texte = _transcrire_parakeet(audio)
        if texte is not None:
            return texte
    return _transcrire_whisper(audio, langue, indice)


def _transcrire_whisper(audio, langue: str, indice: str = None) -> str:
    try:
        m = charger_whisper()
    except Exception as e:
        _etat["erreur"] = str(e)[:400]
        raise
    if indice is None:
        indice = amorce(langue)
    if m is None:
        raise RuntimeError(_etat["erreur"] or "Whisper local indisponible.")
    # un enregistrement (téléphone, Telegram...) passe par le filtre de silence ; le micro du PC est déjà découpé
    vad = isinstance(audio, (bytes, bytearray))
    if isinstance(audio, (bytes, bytearray)):
        tableau = _wav_en_tableau(bytes(audio))
        audio = tableau if tableau is not None else io.BytesIO(bytes(audio))
    debut = time.time()

    def lancer(filtre: bool) -> str:
        segments, info = m.transcribe(audio, language=langue, beam_size=1, best_of=1, temperature=0.0,
                                      condition_on_previous_text=False, without_timestamps=True,
                                      initial_prompt=indice or None, vad_filter=filtre)
        return _filtrer(segments, info)
    try:
        with _verrou:
            try:
                texte = lancer(vad)
            except Exception as e:
                if not vad:
                    raise
                # le filtre de silence dépend d'onnxruntime : s'il manque ou plante, on transcrit sans lui
                _core.logger.warning("Filtre de silence de Whisper indisponible (%s) : transcription sans.", str(e)[:200])
                if isinstance(audio, io.BytesIO):
                    audio.seek(0)
                texte = lancer(False)
    except Exception as e:
        _etat.update(erreur=str(e)[:400], dernier_ms=int((time.time() - debut) * 1000))
        raise
    _etat["erreur"] = ""
    _etat["dernier_ms"] = int((time.time() - debut) * 1000)
    if recopie_amorce(texte, indice):
        return ""
    return texte


def _transcrire_parakeet(audio):
    """Texte, ou None pour laisser Whisper faire (audio compressé, Parakeet indisponible ou en panne)."""
    import numpy as np
    if isinstance(audio, (bytes, bytearray)):
        audio = _wav_en_tableau(bytes(audio))
        if audio is None:
            return None                      # webm, ogg, mp4… : Whisper sait les décoder
    elif not isinstance(audio, np.ndarray):
        return None                          # chemin de fichier : Whisper
    m = charger_parakeet()
    if m is None:
        if not whisper_installe():
            raise RuntimeError(_PARAKEET["erreur"] or ("Parakeet se télécharge encore." if _PARAKEET["telechargement"] else "Parakeet indisponible."))
        return None
    debut = time.time()
    try:
        with _verrou:
            texte = str(m.recognize(np.ascontiguousarray(audio, dtype=np.float32), sample_rate=16000) or "").strip()
    except Exception as e:
        _PARAKEET.update(erreur=str(e)[:400])
        _core.logger.warning("Parakeet en échec (%s) : Whisper pour cette phrase.", str(e)[:200])
        if not whisper_installe():
            raise
        return None
    _etat["dernier_ms"] = int((time.time() - debut) * 1000)
    _PARAKEET["erreur"] = ""
    if re.search(r"[\u0370-\u052f]", texte) and getattr(_core, "_langue_ecoute", lambda: "fr")() not in ("el", "ru", "uk", "bg"):
        return None                          # un mot isolé (« Happy ») écrit en cyrillique : il s'est trompé de langue, Whisper sait laquelle on parle
    if fantome_seul(texte):
        return ""
    return re.sub(r"\s+", " ", texte)


def second_avis(audio_data) -> str:
    """Le début de la phrase (2,5 s) relu par Whisper, qui connaît le nom « Happy » : Parakeet, meilleur sur les phrases, le rate quand il est
    dit seul. "" si c'est déjà Whisper qui avait écouté."""
    if _PARAKEET["obj"] is None or moteur() != "parakeet" or not whisper_installe():
        return ""
    import numpy as np
    son = np.frombuffer(audio_data.get_raw_data(convert_rate=16000, convert_width=2), dtype=np.int16).astype(np.float32) / 32768.0
    return _transcrire_whisper(gain_auto(son[:40000]), getattr(_core, "_langue_ecoute", lambda: "fr")())


def depuis_audio_sr(audio_data) -> str:
    """Transcrit un `speech_recognition.AudioData` (écoute du micro du PC)."""
    import numpy as np
    brut = audio_data.get_raw_data(convert_rate=16000, convert_width=2)
    return transcrire(np.frombuffer(brut, dtype=np.int16).astype(np.float32) / 32768.0)


def etat() -> dict:
    if moteur() == "parakeet" and (_PARAKEET["obj"] is not None or _etat["obj"] is None or not _PARAKEET["telechargement"]):
        p = _PARAKEET
        base = {"pret": p["obj"] is not None, "chargement": p["chargement"] or p["telechargement"], "appareil": "cpu",
                "modele": "Parakeet TDT 0.6B v3", "erreur": p["erreur"], "charge_s": p["charge_s"]}
    else:
        base = {"pret": _etat["obj"] is not None, "chargement": _etat["chargement"], "appareil": _etat["appareil"],
                "modele": _etat["modele"], "erreur": _etat["erreur"], "charge_s": _etat["charge_s"]}
    return {"installe": installe(), "active": active(), **base,
            "locale_obligatoire": locale_obligatoire(), "dernier_ms": _etat["dernier_ms"],
            "moteur": moteur(), "moteur_reglage": str(_core.CONFIG.get("moteur_voix", "auto")),
            "parakeet_installe": parakeet_installe(), "whisper_installe": whisper_installe(),
            "reglage": str(_core.CONFIG.get("transcription_locale", "auto")),
            "whisper_modele": str(_core.CONFIG.get("whisper_modele", "auto"))}


def prechauffer():
    """Au démarrage : charge le modèle en arrière-plan (le premier chargement peut
    télécharger ~0,5 Go), pour que la première commande vocale soit immédiate.
    Désactivé par défaut : le modèle se charge à la première transcription."""
    if not _core or not _core.CONFIG.get("whisper_precharger", False):
        return
    def tache():
        time.sleep(20)
        if active():
            charger()
    threading.Thread(target=tache, daemon=True, name="jarvis-whisper-prechauffage").start()


def enregistrer(core):
    global _core
    _core = core
    core.CONFIG.setdefault("transcription_locale", "auto")
    core.CONFIG.setdefault("whisper_modele", "auto")
    core.CONFIG.setdefault("moteur_voix", "auto")
    core.CONFIG.setdefault("whisper_appareil", "auto")
    core.CONFIG.setdefault("whisper_threads", max(1, min(2, (os.cpu_count() or 2) // 2)))
    core.CONFIG.setdefault("whisper_precharger", False)
    prechauffer()
