"""
H.A.P.P.Y. -- VOIX KOKORO (locale, plus naturelle)
====================================================
Kokoro est un petit modèle de synthèse vocale récent (82 millions de paramètres, licence Apache 2.0)
qui tourne sur le processeur, sans Internet. Sa voix française « ff_siwis » est plus naturelle que
Piper. Réglages › Audio › Moteur de voix : « Kokoro ».

    * le modèle (≈ 90 Mo, version int8) et les voix (≈ 28 Mo) se téléchargent une fois, dans ~/.happy/voix ;
    * il faut la bibliothèque kokoro-onnx (installée par build_exe.bat) ;
    * en cas de souci, HAPPY repasse tout seul sur Piper, puis sur la voix Windows.
Mesuré : environ 3 s de calcul pour 8 s de parole sur un processeur de PC portable ; la lecture en flux
(phrase par phrase) masque ce délai.
"""
import os
import threading
import urllib.request
import wave

import happy_pannes

_core = None
_verrou = threading.RLock()
_moteur = {"k": None, "erreur": ""}
_telechargement = {"en_cours": False, "message": ""}

BASE = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/"
FICHIERS = {"modele": ("kokoro-v1.0.int8.onnx", 80_000_000), "voix": ("voices-v1.0.bin", 20_000_000)}
VOIX_FR = ("ff_siwis",)


def _dossier() -> str:
    d = os.path.join(_core.DOSSIER_DONNEES, "voix")
    os.makedirs(d, exist_ok=True)
    return d


def chemins() -> dict:
    return {cle: os.path.join(_dossier(), nom) for cle, (nom, _taille) in FICHIERS.items()}


def bibliotheque() -> bool:
    try:
        import kokoro_onnx  # noqa: F401  (on vérifie seulement qu'elle est installée)
        return True
    except Exception:
        return False


def modele_present() -> bool:
    return all(os.path.isfile(p) and os.path.getsize(p) >= FICHIERS[c][1] for c, p in chemins().items())


def actif() -> bool:
    """Kokoro choisi dans les réglages ET utilisable."""
    return str(_core.CONFIG.get("voix_moteur", "")) == "kokoro" and bibliotheque() and modele_present()


def _charger():
    with _verrou:
        if _moteur["k"] is None:
            from kokoro_onnx import Kokoro
            c = chemins()
            _moteur["k"] = Kokoro(c["modele"], c["voix"])
        return _moteur["k"]


def synthese_vers(texte: str, chemin: str, silence_avant: float = 0.0) -> bool:
    """Texte -> fichier WAV (16 bits, mono). False en cas d'échec (l'appelant repasse sur Piper)."""
    try:
        import numpy as np
        k = _charger()
        autre = getattr(_core, "_voix_langue", dict)()                                     # {} en français
        voix, langue = autre.get("kokoro") or (str(_core.CONFIG.get("voix_kokoro", "ff_siwis") or "ff_siwis"), "fr-fr")
        vitesse = max(0.6, min(1.6, float(_core.CONFIG.get("voix_vitesse", 1.0) or 1.0)))
        with _verrou:
            echantillons, taux = k.create(texte, voice=voix, speed=vitesse, lang=langue)
        audio = np.clip(np.asarray(echantillons, dtype=np.float32), -1, 1)
        if silence_avant > 0:
            audio = np.concatenate([np.zeros(int(taux * silence_avant), dtype=np.float32), audio])
        with wave.open(chemin, "wb") as f:
            f.setnchannels(1)
            f.setsampwidth(2)
            f.setframerate(int(taux))
            f.writeframes((audio * 32767).astype("<i2").tobytes())
        _moteur["erreur"] = ""
        return len(audio) > 0
    except Exception as e:
        _moteur["erreur"] = str(e)[:160]
        _core.logger.exception("Kokoro : synthèse impossible, repli sur Piper.")
        return False


def telecharger() -> dict:
    """Télécharge le modèle et les voix (une seule fois), en arrière-plan."""
    if _telechargement["en_cours"]:
        return {"ok": False, "message": "Téléchargement déjà en cours."}
    _telechargement.update(en_cours=True, message="Téléchargement de la voix Kokoro (≈ 120 Mo)…")
    threading.Thread(target=_telecharger, daemon=True, name="jarvis-kokoro-dl").start()
    return {"ok": True, "message": _telechargement["message"]}


def _telecharger():
    try:
        for cle, (nom, mini) in FICHIERS.items():
            cible = chemins()[cle]
            if os.path.isfile(cible) and os.path.getsize(cible) >= mini:
                continue
            _telechargement["message"] = f"Téléchargement de {nom}…"
            partiel = cible + ".part"
            req = urllib.request.Request(BASE + nom, headers={"User-Agent": "HAPPY"})
            with urllib.request.urlopen(req, timeout=60) as r, open(partiel, "wb") as f:
                while True:
                    bloc = r.read(1 << 20)
                    if not bloc:
                        break
                    f.write(bloc)
            if os.path.getsize(partiel) < mini:
                os.remove(partiel)
                _telechargement["message"] = f"{nom} incomplet : réessaie plus tard."
                return
            os.replace(partiel, cible)
        _moteur["k"] = None
        _telechargement["message"] = "Voix Kokoro prête." + ("" if bibliotheque() else
                                                            " Il manque encore la bibliothèque kokoro-onnx : relance build_exe.bat.")
    except Exception as e:
        _core.logger.exception("Kokoro : téléchargement impossible.")
        _telechargement["message"] = f"Téléchargement impossible : {happy_pannes.raison(e)}"
    finally:
        _telechargement["en_cours"] = False


def etat() -> dict:
    return {"bibliotheque": bibliotheque(), "modele": modele_present(), "actif": actif(),
            "telechargement": _telechargement["en_cours"], "message": _telechargement["message"] or _moteur["erreur"],
            "voix": str(_core.CONFIG.get("voix_kokoro", "ff_siwis"))}


def enregistrer(core):
    global _core
    _core = core
    core.CONFIG.setdefault("voix_kokoro", "ff_siwis")
