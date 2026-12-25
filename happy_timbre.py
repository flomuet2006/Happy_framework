"""H.A.P.P.Y. 10.2 -- LA PRÉSENCE DE LA VOIX
===========================================
Le modèle parle (happy_pocket), puis, si tu le choisis dans Réglages › Audio, la voix se rapproche : un peu plus de corps,
moins de « boîte », plus de clarté, et un volume plus égal. Ni écho, ni voix doublée, ni réverbération : ils rendaient la voix bizarre.

C'est un réglage du son, dans Réglages › Audio. Aucune voix d'acteur n'est utilisée ni imitée.
"""
CHOIX = {"aucun": 0.0, "leger": 0.55, "marque": 1.0}


def _courbe(f, points):
    """Un égaliseur : des décibels donnés à quelques fréquences, reliés en douceur."""
    import numpy as np
    x, y = zip(*points)
    return 10 ** (np.interp(np.log2(np.maximum(f, 20)), np.log2(x), y) / 20)


def _filtrer(son, taux: int, points):
    import numpy as np
    n = 1 << int(np.ceil(np.log2(len(son) + taux // 10)))
    return np.fft.irfft(np.fft.rfft(son, n) * _courbe(np.fft.rfftfreq(n, 1 / taux), points), n)[:len(son)]


def _comprimer(son, taux: int, part: float):
    """Les mots forts et les mots faibles se rapprochent."""
    import numpy as np
    pas = taux // 200                                  # 5 ms
    n = len(son) // pas + 1
    e = np.sqrt((np.pad(son, (0, n * pas - len(son))).reshape(n, pas) ** 2).mean(1))
    suivi, v = np.empty(n), 0.0
    for i, x in enumerate(e):
        v += (x - v) * (0.55 if x > v else 0.045)      # monte en 10 ms, redescend en 110 ms
        suivi[i] = v
    seuil = 0.07
    gain = np.where(suivi > seuil, (np.maximum(suivi, 1e-6) / seuil) ** (-0.45 * part), 1.0)
    return son * np.interp(np.arange(len(son)), np.arange(n) * pas + pas / 2, gain)


def traiter(son, taux: int, choix: str):
    """Le même son, avec la présence choisie. Ni la durée ni le volume ne changent."""
    import numpy as np
    part = CHOIX.get(choix, 0.0)
    if not part or not len(son) or not np.abs(son).max() > 1e-4:
        return son
    sec = np.asarray(son, np.float64)
    points = ((20, -8), (45, -4), (90, 0.5), (150, 2.5), (380, -2.5), (900, 0), (2600, 3.5), (5000, 1.5), (9500, 3), (20000, 0))
    r = _comprimer(_filtrer(sec, taux, [(f, g * part) for f, g in points]), taux, part)
    return (r * np.sqrt((sec ** 2).sum()) / max(1e-9, np.sqrt((r ** 2).sum()))).astype(np.float32)
