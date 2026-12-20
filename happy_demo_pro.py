"""
H.A.P.P.Y. -- MONTAGE « PRO » DES DÉMOS VIDÉO (5.10)
======================================================
Appelé par happy_demo.py quand le style de montage est « pro » (par défaut). Même vidéo verticale
1080×1920, mais montée comme une vraie vidéo de réseau social :

    * CADRAGE INTELLIGENT : l'écran occupe toute la largeur (1080×1500) et une caméra virtuelle zoome et
      suit ce qui bouge à l'écran (et la souris, sous Windows), avec des mouvements doux. Une première
      passe rapide analyse la capture en basse définition ; la trajectoire est lissée dans les deux sens
      (aucun à-coup, la caméra « anticipe »).
    * SOUS-TITRES FAÇON TIKTOK : les mots apparaissent au rythme de la voix (calé sur les passages où elle
      parle vraiment), le mot prononcé est en couleur avec un petit « pop », les nombres et les noms
      propres restent colorés. Deux lignes au plus, au-dessus de la zone où les applis mettent leurs boutons.
    * MUSIQUE GÉNÉRÉE : une ambiance électronique synthétisée ici même (donc libre de droits, différente à
      chaque démo), qui baisse toute seule quand quelqu'un parle ; « whoosh » aux changements de scène,
      impact sur l'accroche et sur la fin.
    * ACCROCHE (2,6 s en gros au début), LOGO H.A.P.P.Y. animé, TRANSITIONS de scène (flash, glitch,
      grand titre), CARTE DE FIN avec ton texte.
    * MINIATURE : une image de couverture 1080×1920 (le moment le plus animé + l'accroche), à côté de la
      vidéo, pour la couverture d'un Reel ou d'un TikTok.
"""
import math
import os
import re
import subprocess
import sys

import numpy as np

import happy_demo as D

L, H = D.LARGEUR, D.HAUTEUR
IPS, TA = D.IPS_VIDEO, D.TAUX_AUDIO
ZONE_H = 1500                       # hauteur de l'écran filmé dans la vidéo
ASPECT = L / ZONE_H
CYAN, DORE, BLANC = D.CYAN, D.DORE, (255, 255, 255)
ACCROCHE_S, FIN_S = 2.6, 1.8      # fin courte : elle boucle sur le début (revisionnages), avec ta question
OUVERTURE_S = 2.5                 # « ouverture choc » : le moment le plus spectaculaire, en tout premier
SOUS_TITRES_Y = 1290                # centre du bloc de sous-titres
ACCROCHE_DEFAUT = "J'ai codé mon propre HAPPY"
FIN_DEFAUT = "Tu lui demanderais quoi ?"


def _options():
    return {"creationflags": subprocess.CREATE_NO_WINDOW} if sys.platform == "win32" else {}


def _cv2():
    try:
        import cv2
        return cv2
    except Exception:
        return None


def _lisser(a, tau: float):
    """Lissage exponentiel aller-retour (aucun retard, aucun à-coup)."""
    a = np.asarray(a, np.float64).copy()
    if len(a) < 2:
        return a
    k = 1 - math.exp(-1 / (IPS * max(tau, 1e-3)))
    for i in range(1, len(a)):
        a[i] = a[i - 1] + k * (a[i] - a[i - 1])
    for i in range(len(a) - 2, -1, -1):
        a[i] = a[i + 1] + k * (a[i] - a[i + 1])
    return a


# ======================================================================== cadrage intelligent
def mouvements(s, taille=(192, 108)) -> list:
    """Pour chaque image de la capture : (t, None) si rien ne bouge, sinon (t, (cx, cy, étalement, quantité)),
    coordonnées 0..1 de l'écran. Analyse en niveaux de gris, basse définition (rapide)."""
    w, h = taille
    ys, xs = np.mgrid[0:h, 0:w]
    sortie, avant = [], None

    def analyser(t, g):
        nonlocal avant
        if avant is None:
            avant = g
            sortie.append((t, None))
            return
        d = np.abs(g - avant) > 14
        avant = g
        n = int(d.sum())
        if n < 0.0015 * w * h:
            sortie.append((t, None))
            return
        x, y = xs[d], ys[d]
        sortie.append((t, (float(x.mean()) / w, float(y.mean()) / h,
                           math.sqrt(float(x.var()) / w ** 2 + float(y.var()) / h ** 2), n / (w * h))))

    if s.video:
        proc = subprocess.Popen([D.trouver_ffmpeg(), "-loglevel", "error", "-i", s.video["chemin"], "-vf",
                                 f"scale={w}:{h},format=gray", "-f", "rawvideo", "-pix_fmt", "gray", "-"],
                                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, **_options())
        k = 0
        while True:
            brut = proc.stdout.read(w * h)
            if not brut or len(brut) < w * h:
                break
            analyser(s.video["debut"] + k / IPS, np.frombuffer(brut, np.uint8).reshape(h, w).astype(np.int16))
            k += 1
        proc.wait()
    else:
        from PIL import Image
        for t, chemin in s.images:
            try:
                g = np.asarray(Image.open(chemin).convert("L").resize((w, h)), np.int16)
            except Exception:
                continue
            analyser(t, g)
    return sortie


def trajectoire(s, plages: list, nb: int):
    """Caméra virtuelle : (cx, cy, zoom, intérêt) pour chaque image de la vidéo."""
    mv = mouvements(s)
    souris = list(getattr(s, "souris", []) or [])
    cx, cy, z, interet = np.full(nb, 0.5), np.full(nb, 0.5), np.full(nb, 1.0), np.zeros(nb)
    j, js, cible, calme = 0, 0, (0.5, 0.5, 1.05), 0
    for f in range(nb):
        t = D._vers_origine(f / IPS, plages)
        while j + 1 < len(mv) and mv[j + 1][0] <= t:
            j += 1
        m = mv[j][1] if mv and abs(mv[j][0] - t) < 0.5 else None
        while js + 1 < len(souris) and souris[js + 1][0] <= t:
            js += 1
        point = None                                    # la souris compte si elle a bougé il y a peu
        if souris and souris[js][0] <= t:
            k0 = js
            while k0 > 0 and t - souris[k0 - 1][0] < 1.2:
                k0 -= 1
            if abs(souris[js][1] - souris[k0][1]) + abs(souris[js][2] - souris[k0][2]) > 0.01:
                point = souris[js][1:3]
        if m:
            tx, ty, etale, q = m
            zt = 1.0 + 0.55 * max(0.0, min(1.0, 1 - etale / 0.26))   # petite zone qui change : on s'approche
            centre = max(0.0, min(1.0, (etale - 0.18) / 0.12))       # tout l'écran bouge (hologramme) : on recentre
            tx, ty = tx + (0.5 - tx) * centre, ty + (0.5 - ty) * centre
            if point:
                tx, ty = 0.5 * tx + 0.5 * point[0], 0.5 * ty + 0.5 * point[1]
            cible, calme, interet[f] = (tx, ty, zt), 0, q
        elif point:
            cible, calme = (point[0], point[1], max(1.25, cible[2])), 0
        else:
            calme += 1
            if calme > 2 * IPS:                         # rien ne bouge depuis 2 s : on recule doucement
                cible = (cible[0] + (0.5 - cible[0]) * 0.01, cible[1] + (0.5 - cible[1]) * 0.01, cible[2] + (1.05 - cible[2]) * 0.01)
        cx[f], cy[f], z[f] = cible
    return _lisser(cx, 0.55), _lisser(cy, 0.55), _lisser(z, 0.9), _lisser(interet, 0.3)


def cadrer(img, cx: float, cy: float, z: float, taille=(L, ZONE_H)):
    """Découpe (en sous-pixels : aucun tremblement) la zone visée et la met à la taille voulue (numpy RGB)."""
    hs, ws = img.shape[:2]
    asp = taille[0] / taille[1]
    if hs * asp <= ws:
        ch = hs / z
        cw = ch * asp
    else:
        cw = ws / z
        ch = cw / asp
    x0 = min(max(cx * ws - cw / 2, 0), ws - cw)
    y0 = min(max(cy * hs - ch / 2, 0), hs - ch)
    k = taille[0] / cw
    cv2 = _cv2()
    if cv2 is not None:
        m = np.float32([[k, 0, -x0 * k], [0, k, -y0 * k]])
        return cv2.warpAffine(img, m, taille, flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    from PIL import Image
    return np.asarray(Image.fromarray(img).transform(taille, Image.AFFINE, (1 / k, 0, x0, 0, 1 / k, y0), resample=Image.BILINEAR))


class Ecran:
    """Images de l'écran (numpy RGB) dans l'ordre du temps de la session."""

    def __init__(self, s, depuis: float = None):
        self.s, self.cle, self.np = s, None, None
        self.lecteur = D.LecteurCapture(s.video, depuis) if s.video else None
        self.i = 0

    def a(self, t: float):
        from PIL import Image
        if self.lecteur is not None:
            r = self.lecteur.image_a(t)
            if r is None:
                return self.np
            cle, img = r
        else:
            imgs = self.s.images
            if not imgs:
                return None
            while self.i + 1 < len(imgs) and imgs[self.i + 1][0] <= t:
                self.i += 1
            cle = imgs[self.i][1]
            img = None
        if cle != self.cle:
            self.cle = cle
            self.np = np.asarray(img if img is not None else Image.open(cle).convert("RGB"))
        return self.np

    def fermer(self):
        if self.lecteur is not None:
            self.lecteur.fermer()


# ======================================================================== mots (sous-titres TikTok)
_RE_PONCT = re.compile(r"[.!?…;:,]$")


def _important(mot: str, debut_phrase: bool) -> bool:
    nu = mot.strip(".,;:!?…«»\"'()")
    if not nu:
        return False
    if re.search(r"\d", nu) or nu.upper() == "HAPPY":
        return True
    return nu[0].isupper() and not debut_phrase and len(nu) > 1


def placer_mots(mots: list, parle) -> list:
    """(début, fin) de chaque mot, en centièmes de seconde depuis le début de la phrase.
    Chaque ponctuation est « aimantée » sur la pause la plus proche de la voix (≥ 0,2 s) ; entre deux
    ponctuations, les mots se partagent les instants où la voix parle, au prorata de leur longueur."""
    n = len(parle)
    voisees = np.flatnonzero(parle)
    if len(voisees) == 0:
        voisees = np.arange(n)
    cumul = np.cumsum(parle) / max(1, int(parle.sum()))
    pauses, i = [], 0                                   # (début, fin, position dans la parole 0..1)
    while i < n:
        if not parle[i]:
            j = i
            while j < n and not parle[j]:
                j += 1
            if j - i >= 20 and i > voisees[0] and j <= voisees[-1]:
                pauses.append((i, j, float(cumul[i - 1])))
            i = j
        else:
            i += 1
    poids = np.array([len(m) + (3 if _RE_PONCT.search(m) else 0) + 1 for m in mots], float)
    bornes = np.concatenate([[0.0], np.cumsum(poids) / poids.sum()])
    # coupures : après chaque mot ponctué, une pause proche si possible
    coupures, utilisees = [(0, int(voisees[0]), int(voisees[0]))], set()
    for k, m in enumerate(mots[:-1]):
        if not _RE_PONCT.search(m):
            continue
        b = bornes[k + 1]
        proches = [(abs(p[2] - b), idx) for idx, p in enumerate(pauses) if idx not in utilisees and abs(p[2] - b) < 0.2
                   and p[0] >= coupures[-1][2]]
        if proches:
            idx = min(proches)[1]
            utilisees.add(idx)
            coupures.append((k + 1, pauses[idx][0], pauses[idx][1]))
    coupures.append((len(mots), int(voisees[-1]) + 1, int(voisees[-1]) + 1))
    sortie = [None] * len(mots)
    for (m0, _, debut), (m1, fin, _) in zip(coupures, coupures[1:]):
        zone = voisees[(voisees >= debut) & (voisees < fin)]
        if len(zone) == 0:
            zone = np.arange(debut, max(fin, debut + 1))
        p = poids[m0:m1]
        b = np.concatenate([[0.0], np.cumsum(p) / p.sum()])
        for q in range(m1 - m0):
            i0 = int(zone[min(len(zone) - 1, int(b[q] * len(zone)))])
            i1 = int(zone[min(len(zone) - 1, max(int(b[q + 1] * len(zone)) - 1, 0))]) + 1
            sortie[m0 + q] = (i0, max(i1, i0 + 5))
    return sortie


def mots_dates(s, plages: list) -> list:
    """[{debut, fin, mot, qui, imp, seg}] dans le temps de la vidéo : chaque mot est placé sur les passages où
    la voix parle vraiment, au prorata de sa longueur (une ponctuation compte comme une petite pause)."""
    sortie = []
    for seg_id, (qui, (t0, a, texte)) in enumerate([("jarvis", v) for v in s.voix] + [("toi", p) for p in s.paroles]):
        mots = (texte or "").split()
        if not mots or len(a) == 0:
            continue
        pas = TA // 100
        k = max(1, len(a) // pas)
        rms = np.sqrt(np.mean(a[: k * pas].reshape(k, pas) ** 2, axis=1)) if len(a) >= pas else np.ones(1)
        parle = rms > max(0.008, float(rms.max()) * 0.08)
        for i, (d0, d1) in enumerate(placer_mots(mots, parle)):
            sortie.append({"debut": D._vers_sortie(t0 + d0 * 0.01, plages), "fin": D._vers_sortie(t0 + d1 * 0.01, plages),
                           "mot": mots[i], "qui": qui, "imp": _important(mots[i], i == 0 or bool(re.search(r"[.!?…]$", mots[i - 1]))),
                           "seg": seg_id})
    sortie.sort(key=lambda w: w["debut"])
    return sortie


def blocs_de_mots(mots: list, police, largeur_max: int = 940, dessin=None) -> list:
    """Regroupe les mots en blocs de 2 lignes au plus (un bloc = un seul interlocuteur)."""
    from PIL import Image, ImageDraw
    dessin = dessin or ImageDraw.Draw(Image.new("RGB", (8, 8)))
    esp = dessin.textlength(" ", font=police)
    blocs, courant, lignes, ligne_l = [], [], 1, 0.0
    for w in mots:
        lw = dessin.textlength(w["mot"], font=police)
        nouveau = not courant or courant[-1]["seg"] != w["seg"]
        if not nouveau:
            if ligne_l + esp + lw > largeur_max:
                if lignes >= 2:
                    nouveau = True
                else:
                    lignes, ligne_l = lignes + 1, lw
                    w = dict(w, ligne=lignes)
                    courant.append(w)
                    continue
            elif re.search(r"[.!?…]$", courant[-1]["mot"]) and len(courant) >= 3 and lignes == 2:
                nouveau = True
        if nouveau:
            if courant:
                blocs.append(courant)
            courant, lignes, ligne_l = [], 1, lw
            courant.append(dict(w, ligne=1))
        else:
            ligne_l += esp + lw
            courant.append(dict(w, ligne=lignes))
    if courant:
        blocs.append(courant)
    # placement des mots (une fois pour toutes) et période d'affichage de chaque bloc
    for i, b in enumerate(blocs):
        nb_l = max(w["ligne"] for w in b)
        for n in range(1, nb_l + 1):
            ws = [w for w in b if w["ligne"] == n]
            tot = sum(dessin.textlength(w["mot"], font=police) for w in ws) + esp * (len(ws) - 1)
            x = (L - tot) / 2
            y = SOUS_TITRES_Y + (n - 1 - (nb_l - 1) / 2) * 86
            for w in ws:
                lw = dessin.textlength(w["mot"], font=police)
                w["x"], w["y"] = x + lw / 2, y
                x += lw + esp
        suivant = blocs[i + 1][0]["debut"] if i + 1 < len(blocs) else b[-1]["fin"] + 0.7
        b_info = {"debut": b[0]["debut"] - 0.05, "fin": min(suivant, b[-1]["fin"] + 0.7), "qui": b[0]["qui"], "mots": b}
        blocs[i] = b_info
    return blocs


# ======================================================================== son : musique générée, effets, mixage
def _f(midi):
    return 440.0 * 2 ** ((midi - 69) / 12)


def musique(duree: float, graine: int = 7) -> np.ndarray:
    """Ambiance électronique douce, synthétisée (libre de droits) : nappe + basse pulsée + arpège + rythmique
    légère, grille La m – Fa – Do – Sol à 96 BPM. Différente à chaque démo (graine)."""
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


def musique_epique(duree: float, depart: float = 0.0, graine: int = 11) -> np.ndarray:
    """Musique épique, synthétisée (libre de droits) : ré mineur, 100 BPM, grille ré m – si♭ – fa – do.
    Bourdon grave, cordes (nappe), basse qui martèle en croches à partir de `depart` (après l'ouverture),
    timbales toutes les 2 mesures. Ça monte en puissance au fil de la vidéo."""
    rng = np.random.default_rng(graine)
    n = int(duree * TA)
    out = np.zeros(n, np.float32)
    temps = 60 / 100
    seg = 8 * temps
    accords = [(50, 53, 57), (46, 50, 53), (53, 57, 60), (48, 52, 55)]
    tri = lambda ph: (2 * np.abs(2 * (ph % 1.0) - 1) - 1).astype(np.float32)
    t_all = np.arange(n) / TA
    out += (0.22 * np.sin(2 * np.pi * _f(38) * t_all) + 0.12 * np.sin(2 * np.pi * _f(45) * t_all)).astype(np.float32)   # bourdon
    for k in range(int(duree / seg) + 1):
        a = int(k * seg * TA)
        if a >= n:
            break
        b = min(n, int((k + 1) * seg * TA) + int(0.6 * TA))
        tt = np.arange(b - a) / TA
        ch = accords[k % 4]
        env = np.minimum(1, tt / 1.2) * np.clip((seg + 0.6 - tt) / 0.8, 0, 1)
        cordes = sum(tri(_f(m) * (1 + d) * tt) + 0.5 * tri(_f(m + 12) * (1 + d) * tt) for m in ch for d in (-0.005, 0.0, 0.005)) / 13
        out[a:b] += (0.45 * cordes * env).astype(np.float32)
        for i in range(16):                                          # basse martelée en croches
            d0 = a + int(i * temps / 2 * TA)
            if d0 >= n or d0 / TA < depart:
                continue
            m = min(int(0.28 * TA), n - d0)
            u = np.arange(m) / TA
            accent = 1.0 if i % 4 == 0 else 0.65
            note = ch[0] - 12
            out[d0:d0 + m] += (0.42 * accent * (np.sin(2 * np.pi * _f(note) * u) + 0.3 * tri(_f(note + 12) * u)) * np.exp(-u * 7)).astype(np.float32)
        d0 = a                                                       # timbale en début de bloc
        if d0 / TA >= depart:
            m = min(int(0.9 * TA), n - d0)
            u = np.arange(m) / TA
            hit = np.sin(2 * np.pi * np.cumsum(55 + 50 * np.exp(-u * 12)) / TA) * np.exp(-u * 3.5)
            hit += rng.standard_normal(m) * np.exp(-u * 40) * 0.25
            out[d0:d0 + m] += (0.55 * hit).astype(np.float32)
    out *= (0.75 + 0.25 * np.clip(t_all / max(duree, 1e-3), 0, 1)).astype(np.float32)   # monte en puissance
    pic = float(np.max(np.abs(out))) or 1.0
    out /= pic
    fondu = np.ones(n, np.float32)
    fi, fo = min(n, int(0.08 * TA)), min(n, int(1.2 * TA))
    fondu[:fi] = np.linspace(0, 1, fi)
    fondu[n - fo:] = np.linspace(1, 0, fo)
    return out * fondu


def montee(duree: float = 1.3, graine: int = 21) -> np.ndarray:
    """Bruit qui monte (« riser ») juste avant une révélation."""
    rng = np.random.default_rng(graine)
    n = int(duree * TA)
    spec = np.fft.rfft(rng.standard_normal(n))
    fr = np.fft.rfftfreq(n, 1 / TA)
    bas = np.fft.irfft(spec * ((fr > 200) & (fr < 1500)), n)
    haut = np.fft.irfft(spec * ((fr > 2000) & (fr < 9000)), n)
    x = np.linspace(0, 1, n)
    s = (bas * (1 - x) + haut * x) * x ** 2.2
    return (s / (np.max(np.abs(s)) or 1) * 0.5).astype(np.float32)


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


def impact(duree: float = 0.9) -> np.ndarray:
    n = int(duree * TA)
    u = np.arange(n) / TA
    s = np.sin(2 * np.pi * np.cumsum(40 + 110 * np.exp(-u * 9)) / TA) * np.exp(-u * 4.5)
    clic = np.random.default_rng(5).standard_normal(n) * np.exp(-u * 90) * 0.4
    s = s + clic
    return (s / (np.max(np.abs(s)) or 1) * 0.6).astype(np.float32)


def _ajouter(piste, son, t):
    i = int(max(0.0, t) * TA)
    if i >= len(piste):
        return
    m = min(len(son), len(piste) - i)
    piste[i:i + m] += son[:m]


def bande_son(s, plages: list, duree_orig: float, duree_contenu: float, duree_totale: float, chapitres: list, cfg: dict,
              ouverture: float = 0.0):
    """(mixage final 48 kHz, niveaux image par image {jarvis, toi}). `ouverture` : durée de l'ouverture choc au
    début (sans voix) ; `chapitres` et `duree_contenu` sont dans le temps du contenu (après l'ouverture)."""
    n_total = int(duree_totale * TA) + 1
    n = int(duree_orig * TA) + 1
    pistes = {"jarvis": np.zeros(n, np.float32), "toi": np.zeros(n, np.float32)}
    for nom, segments in (("jarvis", s.voix), ("toi", s.paroles)):
        for t, a, _ in segments:
            i = int(t * TA)
            if i < n:
                m = min(len(a), n - i)
                pistes[nom][i:i + m] += a[:m]
    crete_j = float(np.percentile(np.abs(pistes["jarvis"]), 99.9)) if s.voix else 0.5
    crete_t = float(np.percentile(np.abs(pistes["toi"]), 99.9)) if s.paroles else 0.0
    if crete_t > 1e-4:
        pistes["toi"] *= min(8.0, max(0.3, (crete_j or 0.5) / crete_t))
    for k, p in list(pistes.items()):
        coupe = np.concatenate([p[int(a * TA):int(b * TA)] for a, b, _ in plages] or [p[:0]])
        q = np.zeros(n_total, np.float32)
        i0 = int(ouverture * TA)
        m = max(0, min(len(coupe), n_total - i0))
        q[i0:i0 + m] = coupe[:m]
        pistes[k] = q
    voix = pistes["jarvis"] + pistes["toi"]
    if np.max(np.abs(voix)) > 0:
        voix *= 0.85 / max(0.85, float(np.percentile(np.abs(voix), 99.95)))
    mix = voix.copy()
    if cfg.get("musique", True):
        pas = TA // 100
        k = len(voix) // pas
        env = np.sqrt(np.mean(voix[: k * pas].reshape(k, pas) ** 2, axis=1))
        tenue = np.zeros_like(env)                                                          # attaque rapide, relâche lente
        for i in range(len(env)):
            tenue[i] = max(env[i], (tenue[i - 1] * 0.965) if i else 0)
        baisse = 1 - 0.72 * np.clip(tenue / 0.04, 0, 1)
        gain = np.interp(np.arange(len(voix)), np.arange(len(baisse)) * pas, baisse).astype(np.float32)
        vol = 0.16 * max(0.0, min(1.0, float(cfg.get("volume", 50)) / 50))
        if cfg.get("style_musique", "epique") == "epique":
            mus = musique_epique(duree_totale, depart=ouverture, graine=int(duree_totale * 1000) % 997)
        else:
            mus = musique(duree_totale, graine=int(duree_totale * 1000) % 997)
        mus = np.pad(mus, (0, max(0, len(mix) - len(mus))))[:len(mix)]
        mix += mus * gain * vol
    if cfg.get("effets", True):
        _ajouter(mix, impact() * 0.6, 0.02)
        if ouverture:
            _ajouter(mix, montee(1.1) * 0.4, ouverture - 1.1)
            _ajouter(mix, impact() * 0.5, ouverture)
        for tc, _ in chapitres:
            _ajouter(mix, montee() * 0.32, ouverture + tc - 1.3)
            _ajouter(mix, whoosh() * 0.5, ouverture + tc - 0.3)
        _ajouter(mix, whoosh(0.9, 9) * 0.45, ouverture + duree_contenu - 0.45)
        _ajouter(mix, impact() * 0.5, ouverture + duree_contenu + 0.05)
    pic = float(np.max(np.abs(mix))) or 1.0
    if pic > 0.97:
        mix *= 0.97 / pic
    pas = TA // IPS
    niveaux = {}
    for nom, p in pistes.items():
        k = len(p) // pas
        rms = np.sqrt(np.mean(p[: k * pas].reshape(k, pas) ** 2, axis=1)) if k else np.zeros(0)
        ref = float(np.percentile(rms[rms > 0], 95)) if k and (rms > 0).any() else 1.0
        niveaux[nom] = np.clip(rms / (ref or 1.0), 0, 1.4)
    return mix, niveaux


# ======================================================================== image
class MonteurPro:
    def __init__(self, cfg: dict):
        from PIL import Image, ImageDraw
        self.Image, self.ImageDraw = Image, ImageDraw
        self.cfg = cfg
        self.polices = {}
        self.f_logo, self.f_sous = D._police(58), D._police(26, grasse=False)
        self.f_tag, self.f_qui = D._police(30), D._police(28)
        self.f_mot = self.police(70)
        self.panneau = self._panneau()
        y = np.arange(ZONE_H, dtype=np.float32)
        ombre = np.ones(ZONE_H, np.float32)
        ombre[:300] = 0.38 + 0.62 * (y[:300] / 300) ** 1.4                  # bandeau du haut lisible
        bas = y >= 900
        ombre[bas] = 1 - 0.84 * np.minimum(1, (y[bas] - 900) / 380) ** 1.1  # sous-titres lisibles, même sur une page blanche
        self.ombre = (ombre * 256).astype(np.uint16)[:, None, None]

    def police(self, taille: int, grasse: bool = True):
        cle = (taille, grasse)
        if cle not in self.polices:
            self.polices[cle] = D._police(taille, grasse)
        return self.polices[cle]

    def _panneau(self):
        img = self.Image.new("RGB", (L, H - ZONE_H), (2, 7, 14))
        d = self.ImageDraw.Draw(img)
        for yy in range(H - ZONE_H):
            k = yy / (H - ZONE_H)
            d.line([(0, yy), (L, yy)], fill=(int(2 + 4 * (1 - k)), int(8 + 16 * (1 - k)), int(16 + 26 * (1 - k))))
        for x in range(0, L, 54):
            d.line([(x, 0), (x, H - ZONE_H)], fill=(7, 24, 36))
        return np.asarray(img)

    # -- éléments
    def logo(self, d, t):
        """H.A.P.P.Y. qui s'écrit lettre par lettre (0–1,2 s), avec un trait de balayage."""
        texte = "H.A.P.P.Y."
        lt = d.textlength(texte, font=self.f_logo)
        x0, y0 = (L - lt) / 2, 46
        x = x0
        for i, c in enumerate(texte):
            a = max(0.0, min(1.0, (t - 0.05 * i) / 0.25))
            if a > 0:
                col = tuple(int(10 + (v - 10) * a) for v in (CYAN if a >= 1 else BLANC))
                d.text((x, y0), c, font=self.f_logo, fill=col)
            x += d.textlength(c, font=self.f_logo)
        larg = lt * max(0.0, min(1.0, t / 1.0))
        d.line([((L - larg) / 2, y0 + 78), ((L + larg) / 2, y0 + 78)], fill=CYAN, width=3)
        if t > 0.9:
            sous = "ASSISTANT PERSONNEL"
            d.text(((L - d.textlength(sous, font=self.f_sous)) / 2, y0 + 92), sous, font=self.f_sous, fill=(150, 210, 230))

    def sous_titres(self, d, blocs, t):
        for b in blocs:
            if not (b["debut"] <= t < b["fin"]):
                continue
            accent = CYAN if b["qui"] == "jarvis" else DORE
            etiquette = "HAPPY" if b["qui"] == "jarvis" else "MOI"
            y_haut = min(w["y"] for w in b["mots"]) - 70
            lt = d.textlength(etiquette, font=self.f_qui)                 # pastille : lisible même sur un fond clair
            d.rounded_rectangle([L / 2 - lt / 2 - 16, y_haut - 22, L / 2 + lt / 2 + 16, y_haut + 22], radius=10,
                                fill=(2, 10, 18), outline=accent, width=2)
            d.text((L / 2, y_haut), etiquette, font=self.f_qui, fill=accent, anchor="mm")
            visibles = [w for w in b["mots"] if w["debut"] <= t]
            for i, w in enumerate(visibles):
                courant = i == len(visibles) - 1 and t < w["fin"] + 0.05
                pop = 1 + 0.1 * max(0.0, 1 - (t - w["debut"]) / 0.12) if courant else 1.0     # léger : ne touche pas les voisins
                f = self.police(int(round(70 * pop)))
                col = accent if (courant or w["imp"]) else BLANC
                d.text((w["x"], w["y"]), w["mot"], font=f, fill=col, anchor="mm", stroke_width=6, stroke_fill=(0, 0, 0))
            break

    def barres(self, d, t, nj, nt):
        """Barres qui dansent sur la voix (bleu : HAPPY, doré : toi)."""
        niv = max(nj, nt)
        col = CYAN if nj >= nt else DORE
        n, y = 41, ZONE_H + 70
        for i in range(n):
            x = L / 2 + (i - n // 2) * 22
            forme = 0.35 + 0.65 * abs(math.sin(i * 0.9 + t * 7.0)) * math.exp(-abs(i - n // 2) / 11)
            h = 4 + 70 * min(1.2, niv) * forme
            c = tuple(int(v * (0.35 + 0.65 * min(1.0, niv + 0.15))) for v in col)
            d.rectangle([x - 5, y - h / 2, x + 5, y + h / 2], fill=c)
        pied = "H.A.P.P.Y. · ASSISTANT PERSONNEL"
        d.text((L / 2, ZONE_H + 150), pied, font=self.f_sous, fill=(80, 130, 150), anchor="mm")

    def accroche(self, img, t):
        """La phrase d'accroche, en gros, pendant les 2,6 premières secondes (pop puis fondu)."""
        if t >= ACCROCHE_S or not self.cfg.get("accroche"):
            return img
        calque = self.Image.new("RGBA", (L, H), (0, 0, 0, 0))
        d = self.ImageDraw.Draw(calque)
        a = min(1.0, t / 0.12) * min(1.0, (ACCROCHE_S - t) / 0.3)
        d.rectangle([0, 0, L, ZONE_H], fill=(0, 0, 0, int(110 * a)))
        pop = 0.86 + 0.2 * min(1.0, t / 0.16) - 0.06 * max(0.0, min(1.0, (t - 0.16) / 0.14))
        f = self.police(int(96 * pop))
        lignes = D._decouper(self.cfg["accroche"].upper(), f, 960, d)[:4]
        y = 720 - (len(lignes) - 1) * 56
        for i, ligne in enumerate(lignes):
            col = DORE if i == len(lignes) - 1 else BLANC
            d.text((L / 2, y + i * 112), ligne, font=f, fill=col + (int(255 * a),), anchor="mm",
                   stroke_width=7, stroke_fill=(0, 0, 0, int(255 * a)))
        return self.Image.alpha_composite(img.convert("RGBA"), calque).convert("RGB")

    def transition(self, video, t, chapitres):
        """Flash + glitch au début de chaque scène (sur la zone écran, numpy)."""
        for tc, _ in chapitres:
            dt = t - tc
            if -0.08 <= dt < 0.22:
                a = max(0.0, 1 - abs(dt) / 0.22)
                if dt < 0.16:                                # glitch : bandes décalées
                    rng = np.random.default_rng(int(t * 1000))
                    for _ in range(7):
                        y0 = int(rng.integers(0, ZONE_H - 60))
                        h = int(rng.integers(12, 60))
                        video[y0:y0 + h] = np.roll(video[y0:y0 + h], int(rng.integers(-60, 60)), axis=1)
                video[:] = (video * (1 - 0.65 * a) + np.array([200, 245, 255]) * 0.65 * a).astype(np.uint8)
        return video

    def titre_scene(self, img, t, chapitres):
        for k, (tc, titre) in enumerate(chapitres):
            dt = t - tc
            if 0 <= dt < 1.5:
                calque = self.Image.new("RGBA", (L, H), (0, 0, 0, 0))
                d = self.ImageDraw.Draw(calque)
                a = min(1.0, dt / 0.15) * min(1.0, (1.5 - dt) / 0.35)
                pop = 1.12 - 0.12 * min(1.0, dt / 0.2)
                d.text((L / 2, 640), f"{k + 1:02d}", font=self.police(int(46 * pop)), fill=CYAN + (int(255 * a),), anchor="mm",
                       stroke_width=4, stroke_fill=(0, 0, 0, int(200 * a)))
                d.text((L / 2, 720), titre.upper(), font=self.police(int(92 * pop)), fill=BLANC + (int(255 * a),), anchor="mm",
                       stroke_width=7, stroke_fill=(0, 0, 0, int(230 * a)))
                larg = 380 * min(1.0, dt / 0.3)
                d.line([(L / 2 - larg, 790), (L / 2 + larg, 790)], fill=CYAN + (int(255 * a),), width=4)
                return self.Image.alpha_composite(img.convert("RGBA"), calque).convert("RGB")
        return img

    def image(self, video, t, duree, blocs, chapitres, nj, nt, t_global=None, duree_totale=None):
        tg = t if t_global is None else t_global
        video = (video.astype(np.uint16) * self.ombre >> 8).astype(np.uint8)
        video = self.transition(video, t, chapitres)
        toile = np.empty((H, L, 3), np.uint8)
        toile[:ZONE_H] = video
        toile[ZONE_H:] = self.panneau
        img = self.Image.fromarray(toile)
        img = self.titre_scene(img, t, [c for c in chapitres if c[1]])
        img = self.accroche(img, tg)
        d = self.ImageDraw.Draw(img)
        self.logo(d, tg)
        chap = [c for c in chapitres if c[0] <= t and c[1]]
        if chap:
            texte = f"{len(chap):02d} · {chap[-1][1].upper()}"
            lt = d.textlength(texte, font=self.f_tag)
            d.rectangle([L - 40 - lt - 32, 196, L - 40, 240], fill=(6, 28, 42), outline=CYAN, width=2)
            d.text((L - 40 - lt - 16, 218), texte, font=self.f_tag, fill=CYAN, anchor="lm")
        d.rectangle([0, 0, int(L * min(1.0, tg / max(duree_totale or duree, 1e-3))), 5], fill=CYAN)     # barre de progression
        self.sous_titres(d, blocs, t)
        self.barres(d, t, nj, nt)
        return img

    def fin(self, fond, u: float):
        """Carte de fin (u : secondes depuis le début de la carte)."""
        img = fond.copy()
        d = self.ImageDraw.Draw(img)
        a = min(1.0, u / 0.35)
        echelle = 0.7 + 0.3 * (1 - (1 - min(1.0, u / 0.5)) ** 3)
        r = 120 + 520 * min(1.0, u / 0.9)
        d.ellipse([L / 2 - r, 760 - r, L / 2 + r, 760 + r], outline=tuple(int(v * (1 - min(1.0, u / 0.9))) for v in CYAN), width=4)
        d.text((L / 2, 560), "H.A.P.P.Y.", font=self.police(int(64 * echelle)), fill=tuple(int(v * a) for v in CYAN), anchor="mm")
        b = min(1.0, u / 0.25)
        f = self.police(int(88 * (0.9 + 0.1 * min(1.0, u / 0.2))))
        lignes = D._decouper((self.cfg.get("fin") or FIN_DEFAUT).upper(), f, 960, d)[:3]
        for i, ligne in enumerate(lignes):                             # ta question, en grand : on y répond en commentaire
            d.text((L / 2, 800 + i * 104), ligne, font=f, fill=(DORE if i == len(lignes) - 1 else BLANC), anchor="mm",
                   stroke_width=7, stroke_fill=(0, 0, 0))
        d.text((L / 2, 820 + len(lignes) * 104), "↓ en commentaire", font=self.f_sous, fill=tuple(int(v * b) for v in (150, 210, 230)), anchor="mm")
        noir = max(0.0, (u - (FIN_S - 0.45)) / 0.45)
        if noir > 0:
            img = self.Image.blend(img, self.Image.new("RGB", img.size, (0, 0, 0)), min(1.0, noir))
        return img

    def couverture(self, source, cx, cy):
        """Miniature 1080×1920 : l'écran plein cadre, assombri, l'accroche en très gros."""
        video = cadrer(source, cx, cy, 1.1, (L, H)).astype(np.float32)
        y = np.arange(H, dtype=np.float32)[:, None, None]
        video *= 0.32 + 0.33 * np.exp(-((y - 1350) / 500) ** 2)
        img = self.Image.fromarray(np.clip(video, 0, 255).astype(np.uint8))
        d = self.ImageDraw.Draw(img)
        d.text((L / 2, 140), "H.A.P.P.Y.", font=self.police(84), fill=CYAN, anchor="mm", stroke_width=4, stroke_fill=(0, 0, 0))
        f = self.police(118)
        lignes = D._decouper((self.cfg.get("accroche") or ACCROCHE_DEFAUT).upper(), f, 980, d)[:4]
        y0 = 900 - (len(lignes) - 1) * 70
        for i, ligne in enumerate(lignes):
            d.text((L / 2, y0 + i * 140), ligne, font=f, fill=DORE if i == len(lignes) - 1 else BLANC, anchor="mm",
                   stroke_width=9, stroke_fill=(0, 0, 0))
        d.text((L / 2, H - 230), "ASSISTANT PERSONNEL", font=self.police(36), fill=(150, 210, 230), anchor="mm",
               stroke_width=4, stroke_fill=(0, 0, 0))
        return img


# ======================================================================== montage complet
def configuration() -> dict:
    c = D._core.CONFIG
    return {"accroche": str(c.get("demo_accroche", ACCROCHE_DEFAUT) or "").strip()[:120],
            "fin": str(c.get("demo_fin", FIN_DEFAUT) or "").strip()[:120] or FIN_DEFAUT,
            "musique": bool(c.get("demo_musique", True)), "volume": int(c.get("demo_musique_volume", 50) or 0),
            "effets": bool(c.get("demo_effets", True)), "cadrage": bool(c.get("demo_cadrage", True)),
            "miniature": bool(c.get("demo_miniature", True)), "ouverture": bool(c.get("demo_ouverture", True)),
            "style_musique": "ambiance" if c.get("demo_musique_style") == "ambiance" else "epique"}


def meilleur_moment(interet, chapitres: list, duree_contenu: float, eviter_debut: float = 3.0):
    """Instant (temps du contenu) le plus animé, de préférence pendant un vol ou l'hologramme."""
    nb = len(interet)
    poids = np.array(interet, float)
    for k, (tc, titre) in enumerate(chapitres):
        t = titre.lower()
        if any(m in t for m in ("holo", "tokyo", "new york", "vue", "épique", "epique")) or (titre and titre[0].isupper() and " " not in t and len(t) < 12):
            fin_c = chapitres[k + 1][0] if k + 1 < len(chapitres) else duree_contenu
            poids[int(tc * IPS):int(fin_c * IPS)] += 1.0
    a = int(min(eviter_debut, duree_contenu / 4) * IPS)
    b = max(a + 1, nb - 2 * IPS)
    return (a + int(np.argmax(poids[a:b]))) / IPS if b > a and b <= nb else duree_contenu / 2


def coups_de_zoom(plages: list, nb: int) -> np.ndarray:
    """Petit zoom à chaque coupe (une coupe sur deux un peu plus serrée) : l'image change toutes les quelques
    secondes, comme dans un montage TikTok."""
    mult = np.ones(nb)
    for k, (_, _, u0) in enumerate(plages[1:], start=1):
        i0 = int(u0 * IPS)
        i1 = int(plages[k + 1][2] * IPS) if k + 1 < len(plages) else nb
        if k % 2 == 1:
            mult[i0:i1] = 1.12
    return mult


def monter(s, sortie: str, progression=None) -> dict:
    import time
    import wave
    from PIL import ImageFilter
    ffmpeg = D.trouver_ffmpeg()
    if not ffmpeg:
        return {"ok": False, "message": "ffmpeg introuvable : installe le paquet « imageio-ffmpeg » (pip install imageio-ffmpeg)."}
    cfg = configuration()
    duree_orig = max(1.0, (s.fin or time.time()) - s.debut)
    plages = D.plages_gardees(s, duree_orig) if D._core.CONFIG.get("demo_couper_blancs", True) else [(0.0, duree_orig, 0.0)]
    duree_contenu = max(1.0, sum(b - a for a, b, _ in plages))
    chapitres = [(D._vers_sortie(tc, plages), titre) for tc, titre in s.chapitres]
    nb_contenu = int(duree_contenu * IPS)
    prog = progression or (lambda x: None)
    # 1) analyse : trajectoire de la caméra virtuelle
    if cfg["cadrage"] and (s.video or s.images):
        cx, cy, z, interet = trajectoire(s, plages, nb_contenu)
        z = z * coups_de_zoom(plages, nb_contenu)
    else:
        cx, cy, z, interet = np.full(nb_contenu, 0.5), np.full(nb_contenu, 0.5), np.full(nb_contenu, 1.0), np.zeros(nb_contenu)
    prog(0.08)
    # 2) ouverture choc : le moment le plus spectaculaire, en premier (sans les voix), puis le contenu
    meilleur = meilleur_moment(interet, chapitres, duree_contenu)
    ouverture = OUVERTURE_S if cfg["ouverture"] and duree_contenu > 8 and (s.video or s.images) else 0.0
    debut_ouv = max(0.0, min(duree_contenu - OUVERTURE_S, meilleur - 1.0))
    nb_ouv = int(ouverture * IPS)
    duree = ouverture + duree_contenu + FIN_S
    nb = nb_ouv + nb_contenu + int(FIN_S * IPS)
    # 3) son
    mix, niveaux = bande_son(s, plages, duree_orig, duree_contenu, duree, chapitres, cfg, ouverture)
    chemin_audio = os.path.join(s.tmp, "son_pro.wav")
    with wave.open(chemin_audio, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(TA)
        w.writeframes((np.clip(mix, -1, 1) * 32767).astype("<i2").tobytes())
    prog(0.12)
    # 4) image par image
    monteur = MonteurPro(cfg)
    blocs = blocs_de_mots(mots_dates(s, plages), monteur.f_mot)
    f_cov = int(meilleur * IPS) if cfg["miniature"] and nb_contenu > 3 * IPS else None
    cmd = [ffmpeg, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{L}x{H}", "-r", str(IPS), "-i", "-",
           "-i", chemin_audio, "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-pix_fmt", "yuv420p",
           "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", sortie]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE, **_options())
    noir = np.zeros((ZONE_H, L, 3), np.uint8)
    derniere, source_cov, cov_xy = None, None, (0.5, 0.5)
    ecran_ouv = Ecran(s, D._vers_origine(debut_ouv, plages) - 0.1) if nb_ouv else None
    ecran = Ecran(s)
    flash = [(0.0, "")]                                  # flash d'entrée dans le contenu après l'ouverture
    try:
        for f in range(nb):
            tg = f / IPS
            if f < nb_ouv:                                # ---- ouverture choc
                u = debut_ouv + tg
                k = min(nb_contenu - 1, int(u * IPS))
                src = ecran_ouv.a(D._vers_origine(u, plages))
                video = cadrer(src, cx[k], cy[k], min(1.9, z[k] * 1.08)) if src is not None else noir.copy()
                img = monteur.image(video, -10.0, duree_contenu, [], [], 0.0, 0.0, t_global=tg, duree_totale=duree)
            elif f < nb_ouv + nb_contenu:                 # ---- contenu
                c = f - nb_ouv
                t = c / IPS
                src = ecran.a(D._vers_origine(t, plages))
                video = cadrer(src, cx[c], cy[c], z[c]) if src is not None else noir.copy()
                if c == f_cov and src is not None:
                    source_cov, cov_xy = src.copy(), (cx[c], cy[c])
                nj = float(niveaux["jarvis"][f]) if f < len(niveaux["jarvis"]) else 0.0
                nt = float(niveaux["toi"][f]) if f < len(niveaux["toi"]) else 0.0
                img = monteur.image(video, t, duree_contenu, blocs, (flash if nb_ouv else []) + chapitres, nj, nt,
                                    t_global=tg, duree_totale=duree)
                derniere = img
            else:                                         # ---- fin (boucle sur le début)
                if f == nb_ouv + nb_contenu:
                    fond_fin = derniere.filter(ImageFilter.GaussianBlur(18)).point(lambda v: int(v * 0.35))
                img = monteur.fin(fond_fin, tg - ouverture - duree_contenu)
            proc.stdin.write(img.tobytes())
            if f % 15 == 0:
                prog(0.12 + 0.88 * f / max(1, nb))
        proc.stdin.close()
        err = proc.stderr.read().decode("utf-8", "replace")
        code = proc.wait(timeout=120)
    except Exception as e:
        proc.kill()
        return {"ok": False, "message": f"Encodage interrompu : {e}"}
    finally:
        ecran.fermer()
        if ecran_ouv is not None:
            ecran_ouv.fermer()
    if code != 0 or not os.path.isfile(sortie):
        return {"ok": False, "message": f"ffmpeg a échoué : {err.strip()[-300:]}"}
    r = {"ok": True, "chemin": sortie, "duree_s": round(duree, 1), "message": f"Démo de {int(duree)} secondes prête : {sortie}"}
    if source_cov is not None:
        try:
            couv = os.path.splitext(sortie)[0] + "_couverture.png"
            monteur.couverture(source_cov, *cov_xy).save(couv)
            r["couverture"] = couv
        except Exception:
            D._core.logger.exception("Démo : miniature impossible.")
    return r
