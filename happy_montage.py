"""
H.A.P.P.Y. 10.2 -- OUTILS DE MONTAGE des vidéos explicatives
=============================================================
Ce qui sert à fabriquer une vidéo sur le PC : ffmpeg, lecture et mise à niveau des sons, musique et bruitage générés
(libres de droits). Repris de l'ancien « mode démo vidéo », retiré en 10.2 : la vidéo explicative animée le remplace.
"""
import os
import shutil
import subprocess
import sys
import wave

import numpy as np

TAUX_AUDIO = TA = 48000


def trouver_ffmpeg() -> str:
    try:
        import imageio_ffmpeg
        chemin = imageio_ffmpeg.get_ffmpeg_exe()
        if chemin and os.path.isfile(chemin):
            return chemin
    except Exception:
        pass
    return shutil.which("ffmpeg") or ""


def options_processus():
    return {"creationflags": subprocess.CREATE_NO_WINDOW} if sys.platform == "win32" else {}


def lire_wav(chemin: str):
    """WAV 16 bits -> (échantillons float mono numpy, taux)."""
    with wave.open(chemin, "rb") as w:
        taux, canaux, largeur = w.getframerate(), w.getnchannels(), w.getsampwidth()
        brut = w.readframes(w.getnframes())
    return _pcm_vers_float(brut, largeur, canaux), taux


def _pcm_vers_float(brut: bytes, largeur: int, canaux: int = 1):
    if largeur == 2:
        a = np.frombuffer(brut, dtype="<i2").astype(np.float32) / 32768.0
    elif largeur == 4:
        a = np.frombuffer(brut, dtype="<i4").astype(np.float32) / 2147483648.0
    elif largeur == 1:
        a = (np.frombuffer(brut, dtype=np.uint8).astype(np.float32) - 128.0) / 128.0
    else:
        raise ValueError(f"WAV {largeur * 8} bits non géré")
    if canaux > 1:
        a = a[: len(a) // canaux * canaux].reshape(-1, canaux).mean(axis=1)
    return a


def reechantillonner(a, taux: int, cible: int = TAUX_AUDIO):
    if taux == cible or len(a) == 0:
        return a.astype(np.float32)
    n = int(round(len(a) * cible / taux))
    return np.interp(np.linspace(0, len(a) - 1, n), np.arange(len(a)), a).astype(np.float32)


def _f(midi):
    return 440.0 * 2 ** ((midi - 69) / 12)


def musique(duree: float, graine: int = 7) -> np.ndarray:
    """Ambiance électronique douce, synthétisée (libre de droits) : nappe + basse pulsée + arpège + rythmique
    légère, grille La m – Fa – Do – Sol à 96 BPM. Différente à chaque vidéo (graine)."""
    rng = np.random.default_rng(graine)
    n = int(duree * TA)
    out = np.zeros(n, np.float32)
    temps = 60 / 96
    seg = 8 * temps                                  # 2 mesures par accord
    accords = [(57, 60, 64), (53, 57, 60), (48, 52, 55), (55, 59, 62)]
    tri = lambda ph: (2 * np.abs(2 * (ph % 1.0) - 1) - 1).astype(np.float32)
    decal = int(rng.integers(0, 4))
    for k in range(int(duree / seg) + 1):
        a = int(k * seg * TA)
        if a >= n:
            break
        b = min(n, int((k + 1) * seg * TA) + int(0.6 * TA))       # recouvrement : enchaînement sans clic
        tt = np.arange(b - a) / TA
        ch = accords[(k + decal) % 4]
        env = np.minimum(1, tt / 0.9) * np.clip((seg + 0.6 - tt) / 0.8, 0, 1)
        nappe = sum(tri(_f(m) * (1 + d) * tt) for m in ch for d in (-0.004, 0.004)) / 6
        pulse = 0.45 + 0.55 * (1 - (tt % temps) / temps) ** 2
        basse = np.sin(2 * np.pi * _f(ch[0] - 12) * tt) * pulse
        out[a:b] += (0.5 * nappe * env + 0.35 * basse * env).astype(np.float32)
        doubles = int(seg / (temps / 4))                           # arpège en doubles croches
        for i in range(doubles):
            d0 = a + int(i * temps / 4 * TA)
            if d0 >= n or i % 4 == 3:
                continue
            note = ch[(i * 2 + k) % 3] + 12 + (12 if i % 8 == 6 else 0)
            m = min(int(0.3 * TA), n - d0)
            u = np.arange(m) / TA
            out[d0:d0 + m] += (0.09 * np.sin(2 * np.pi * _f(note) * u) * np.exp(-u * 14)).astype(np.float32)
    # rythmique légère (après 2 mesures) : grosse caisse douce et charleston
    for i in range(int(duree / temps)):
        d0 = int(i * temps * TA)
        if i >= 8 and d0 < n:
            m = min(int(0.25 * TA), n - d0)
            u = np.arange(m) / TA
            out[d0:d0 + m] += (0.35 * np.sin(2 * np.pi * (45 + 70 * np.exp(-u * 30)) * u) * np.exp(-u * 18)).astype(np.float32)
        h0 = int((i + 0.5) * temps * TA)
        if i >= 8 and h0 < n:
            m = min(int(0.06 * TA), n - h0)
            bruit = rng.standard_normal(m + 1)
            out[h0:h0 + m] += (0.05 * np.diff(bruit) * np.exp(-np.arange(m) / TA * 60)).astype(np.float32)
    pic = float(np.max(np.abs(out))) or 1.0
    out /= pic
    fondu = np.ones(n, np.float32)
    fi, fo = min(n, int(1.5 * TA)), min(n, int(2.5 * TA))
    fondu[:fi] = np.linspace(0, 1, fi)
    fondu[n - fo:] = np.linspace(1, 0, fo)
    return out * fondu


def whoosh(duree: float = 0.7, graine: int = 3) -> np.ndarray:
    rng = np.random.default_rng(graine)
    n = int(duree * TA)
    spec = np.fft.rfft(rng.standard_normal(n))
    fr = np.fft.rfftfreq(n, 1 / TA)
    bas = np.fft.irfft(spec * ((fr > 150) & (fr < 1200)), n)
    haut = np.fft.irfft(spec * ((fr > 1500) & (fr < 7000)), n)
    x = np.linspace(0, 1, n)
    env = np.sin(np.pi * np.clip(x / 0.75, 0, 1)) ** 2 * np.where(x > 0.75, np.clip((1 - x) / 0.25, 0, 1), 1)
    s = (bas * (1 - x) + haut * x) * env
    return (s / (np.max(np.abs(s)) or 1) * 0.5).astype(np.float32)
