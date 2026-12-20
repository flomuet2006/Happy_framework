"""
H.A.P.P.Y. -- MODE DÉMO VIDÉO (5.8)
=====================================
« Happy, enregistre une démo » … tu lui parles normalement … « arrête la démo » : HAPPY fabrique une
vidéo VERTICALE 1080×1920 (format Reels / TikTok / Shorts) dans Documents › HAPPY › Démos :

    * en haut, le bandeau H.A.P.P.Y. et la durée ;
    * au milieu, ton écran (capturé 12 fois par seconde pendant l'enregistrement) ;
    * dessous, l'orbe qui s'anime sur les voix (bleu : HAPPY, doré : toi) ;
    * en bas, de gros sous-titres : ce que tu dis en doré, ses réponses en bleu.

Le son est PROPRE : rien n'est enregistré en continu au micro. La voix de HAPPY est prise directement
dans sa synthèse vocale (Kokoro ou Piper), et la tienne est la phrase que le micro a captée pour la
comprendre. Pas de bruit de fond, pas d'écho de ses enceintes. (Avec la voix Windows de secours, ses
réponses n'ont que les sous-titres.)

Vie privée : l'écran entier est filmé pendant l'enregistrement ; ferme ce qui ne doit pas apparaître
(mails, notifications). Rien n'est publié : le fichier reste sur ton PC, c'est toi qui le postes.

DÉMO AUTOMATIQUE (« lance la démo automatique », ou Réglages › Système › Mode démo vidéo) : tu coches des
scènes, HAPPY joue tout seul. Les questions sont dites avec la voix Piper (elles ne passent PAS dans les
enceintes : seulement dans la vidéo, pour que le micro ne les prenne pas pour toi), il répond avec sa voix
habituelle (Kokoro si elle est choisie) en exécutant VRAIMENT les commandes (météo, hologramme…), avec une
intro, une conclusion et un titre par scène. Pendant la démo, le mot de réveil est ignoré.

L'encodage utilise ffmpeg (paquet « imageio-ffmpeg », ou un ffmpeg installé sur le PC).
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unicodedata
import wave

_core = None

LARGEUR, HAUTEUR, IPS_VIDEO = 1080, 1920, 30
IPS_CAPTURE = 12
TAUX_AUDIO = 48000
CYAN, DORE, FOND = (90, 216, 255), (255, 194, 71), (1, 4, 9)

_etat = {"actif": False, "debut": 0.0, "message": "", "dernier": "", "progression": 0.0, "fabrication": False,
         "auto": False, "scene": ""}
_abandon = threading.Event()

# Scènes de la démo automatique : (titre, [répliques ; un nombre = pause en secondes]). Rien de privé
# (pas de mails ni d'agenda : ils apparaîtraient dans la vidéo).
# Scène « Épique » (5.11) : une mise en scène écrite, sans passer par l'IA, pour surprendre dès la première seconde.
# Étapes : ("toi", texte) ta réplique (voix Piper, seulement dans la vidéo) · ("jarvis", texte) sa réplique ·
# ("chapitre", titre) · ("holo", "ouvrir"|"vue"|"systeme"|"fermer") · ("aller", ville) vol + verrouillage +
# vraies données (population, heure locale, température) · nombre = pause voulue (jamais coupée).
EPIQUE = [
    ("ui", "vocal"), 1.2,                                   # ouverture sur l'écran vocal : la sphère s'anime sur sa voix
    ("jarvis", "__salut__"),
    ("toi", "Happy, affiche l'hologramme."), ("holo", "ouvrir"), 1.8,
    ("chapitre", "Tokyo"), ("toi", "Happy, emmène-moi à Tokyo."), ("aller", "Tokyo"),
    ("chapitre", "New York"), ("toi", "New York."), ("aller", "New York"),
    ("chapitre", "Système"), ("toi", "Et mon PC ?"), ("holo", "systeme"), 1.0, ("jarvis", "__systeme__"),
    ("chapitre", "Vue d'ensemble"), ("toi", "Vue d'ensemble."), ("holo", "vue"), 2.0,
    ("jarvis", "Je veille sur tout. En permanence."), 1.0,
]
SCENES = {
    "epique": ("Épique", EPIQUE),
    "meteo": ("Météo", ["Happy, quel temps fera-t-il demain à Paris ?"]),
    "hologramme": ("Hologramme", ["Affiche l'hologramme", 5, "Montre-moi Tokyo", 6, "Montre-moi New York", 6,
                                  "Ferme l'hologramme"]),
    "systeme": ("Mon PC", ["Comment va mon PC en ce moment ?"]),
    "question": ("Culture", ["Explique-moi en deux phrases ce qu'est une adresse IP."]),
    "minuteur": ("Minuteurs", ["Mets un minuteur de 10 minutes pour les pâtes.", 1, "Annule le minuteur."]),
    "image": ("Images", ["Dessine-moi un robot futuriste dans un atelier high-tech."]),
    # 6.0 : la vidéo de lancement (à cocher avec « Épique ») : un plan proposé, validé à la voix, exécuté sous tes yeux
    "lancement": ("Lancement 6.0", ["Happy, prépare-moi une fiche de révision sur le modèle OSI et envoie-la sur mon téléphone.", 4,
                                    "Oui, vas-y.", 9, "Fais le bilan de ma semaine.", 2]),
}
SCENES_DEFAUT = ["epique"]
# Plus d'intro ni de conclusion récitées par défaut (ça faisait « robot ») : vides = rien n'est dit.
INTRO_DEFAUT = ""
CONCLUSION_DEFAUT = ""
_verrou = threading.Lock()
_session = None


def _norm(t: str) -> str:
    t = unicodedata.normalize("NFD", str(t or "").lower())
    return "".join(c for c in t if unicodedata.category(c) != "Mn")


_RE_DEBUT = re.compile(r"\b(enregistre|lance|commence|demarre|filme)\w*[\s-]+(moi\s+)?(une|la|ma|un)?\s*"
                       r"(demo|video de demo|video demo)\b|\b(active|lance|demarre)\w*\s+le mode demo\b")
_RE_AUTO = re.compile(r"\b(lance|fais|commence|demarre|enregistre|cree)\w*[\s-]+(moi\s+)?(une|la)\s+demo\s+auto(matique)?\b"
                      r"|\bdemo auto(matique)?\b.*\b(lance|commence|demarre|fais)\w*")
_RE_FIN = re.compile(r"\b(arrete|stoppe?|termine|coupe|fin)\w*\s+(de\s+)?(la|ma|l')?\s*(demo|enregistrement)\b"
                     r"|\bfin de (la )?demo\b")


# ------------------------------------------------------------------ outils
def dossier_demos() -> str:
    d = _core.CONFIG.get("demo_dossier") or os.path.join(__import__("happy_chemins").dossier_documents(), "Démos")
    os.makedirs(d, exist_ok=True)
    return d


def trouver_ffmpeg() -> str:
    try:
        import imageio_ffmpeg
        chemin = imageio_ffmpeg.get_ffmpeg_exe()
        if chemin and os.path.isfile(chemin):
            return chemin
    except Exception:
        pass
    return shutil.which("ffmpeg") or ""


def _police(taille: int, grasse: bool = True):
    from PIL import ImageFont
    noms = (["segoeuib.ttf", "seguisb.ttf", "arialbd.ttf"] if grasse else ["segoeui.ttf", "arial.ttf"])
    noms += ["DejaVuSans-Bold.ttf" if grasse else "DejaVuSans.ttf"]
    dossiers = [os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts"),
                "/usr/share/fonts/truetype/dejavu", "/usr/share/fonts/TTF", ""]
    for nom in noms:
        for d in dossiers:
            try:
                return ImageFont.truetype(os.path.join(d, nom) if d else nom, taille)
            except Exception:
                continue
    try:
        return ImageFont.load_default(taille)
    except Exception:
        return ImageFont.load_default()


def _lire_wav(chemin: str):
    """WAV 16 bits -> (échantillons float mono numpy, taux)."""
    import numpy as np
    with wave.open(chemin, "rb") as w:
        taux, canaux, largeur = w.getframerate(), w.getnchannels(), w.getsampwidth()
        brut = w.readframes(w.getnframes())
    return _pcm_vers_float(brut, largeur, canaux), taux


def _pcm_vers_float(brut: bytes, largeur: int, canaux: int = 1):
    import numpy as np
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


def _reechantillonner(a, taux: int, cible: int = TAUX_AUDIO):
    import numpy as np
    if taux == cible or len(a) == 0:
        return a.astype(np.float32)
    n = int(round(len(a) * cible / taux))
    return np.interp(np.linspace(0, len(a) - 1, n), np.arange(len(a)), a).astype(np.float32)


def _decouper(texte: str, police, largeur_max: int, dessin) -> list:
    """Coupe en lignes qui tiennent dans largeur_max pixels."""
    lignes, ligne = [], ""
    for mot in texte.split():
        essai = (ligne + " " + mot).strip()
        if dessin.textlength(essai, font=police) <= largeur_max or not ligne:
            ligne = essai
        else:
            lignes.append(ligne)
            ligne = mot
    if ligne:
        lignes.append(ligne)
    return lignes


def _texte_affichable(t: str) -> str:
    t = re.sub(r"[*_`#>|~]+", "", str(t or ""))                        # Markdown
    t = re.sub(r"[\U0001F000-\U0001FAFF\u2600-\u27BF\uFE0F\u200D]", "", t)   # emojis (non dessinables)
    t = re.sub(r"\s+", " ", t).strip()
    t = re.sub(r"\bjarvis(?:se)?\b", "JARVIS", t, flags=re.I)
    t = re.sub(r"\bka[iï]ro\b", "KAIRO", t, flags=re.I)
    return re.sub(r"\bhappy\b", "HAPPY", t, flags=re.I)        # « Jarvisse » : l'écriture pour la voix      # le texte prévu pour la voix est en minuscules


# ------------------------------------------------------------------ enregistrement
class Session:
    """Ce qui est recueilli pendant l'enregistrement. Le montage se fait à l'arrêt."""

    def __init__(self, dossier_tmp: str, duree_max: float):
        self.tmp = dossier_tmp
        self.debut = time.time()
        self.fin = 0.0
        self.images = []          # (t, chemin jpeg)      capture de secours (12 images/s)
        self.video = None         # capture par ffmpeg (30 images/s) : {"chemin", "larg", "haut", "debut"}
        self.voix = []            # (t, samples48k, texte)   HAPPY
        self.paroles = []         # (t, samples48k, texte)   toi
        self.taille_ecran = None
        self.erreur = ""
        self.auto = False         # démo automatique : le micro ne compte pas
        self.voix_ouverte = threading.Event()   # démo auto : seules les voix qu'elle déclenche sont gardées
        self.chapitres = []       # (t, titre)
        self.souris = []          # (t, x, y) position de la souris (0..1), sous Windows : le cadrage la suit
        self.garder = []          # (debut, fin) : pauses voulues, jamais coupées (le globe qui tourne…)
        self.fin_voix = 0.0       # instant (absolu) où la dernière phrase de HAPPY se termine
        self._stop = threading.Event()
        self.duree_max = duree_max
        self._fil = threading.Thread(target=self._capturer, daemon=True, name="jarvis-demo-capture")

    def demarrer(self):
        self._fil.start()

    def arreter(self):
        self.fin = self.fin or time.time()
        self._stop.set()
        self._fil.join(timeout=12)           # ffmpeg finit d'écrire sa vidéo

    def _capturer(self):
        if _core.CONFIG.get("demo_capture_ffmpeg", True):
            try:
                if self._capturer_ffmpeg():
                    return
            except Exception:
                _core.logger.exception("Démo : capture ffmpeg impossible, capture de secours.")
        self.video = None
        try:
            from PIL import ImageGrab
        except Exception as e:
            self.erreur = f"capture d'écran indisponible ({e})"
            return
        pas, n, echecs = 1.0 / IPS_CAPTURE, 0, 0
        while not self._stop.is_set():
            t0 = time.time()
            if t0 - self.debut > self.duree_max:
                threading.Thread(target=arreter, kwargs={"raison": "durée maximale"}, daemon=True).start()
                return
            try:
                img = ImageGrab.grab()
                self.taille_ecran = img.size
                self._noter_souris(*img.size)
                if img.width > LARGEUR * 1.6:       # assez de détails pour la vidéo, fichiers légers
                    img = img.resize((int(LARGEUR * 1.6), int(img.height * LARGEUR * 1.6 / img.width)))
                chemin = os.path.join(self.tmp, f"e{n:05d}.jpg")
                img.convert("RGB").save(chemin, quality=82)
                self.images.append((t0 - self.debut, chemin))
                n += 1
                echecs = 0
            except Exception as e:
                echecs += 1
                if echecs >= 20:
                    self.erreur = f"capture d'écran impossible ({e})"
                    return
            self._stop.wait(max(0.0, pas - (time.time() - t0)))

    def _capturer_ffmpeg(self) -> bool:
        """L'écran filmé par ffmpeg lui-même, 30 images/s (gdigrab sous Windows). False si ça ne démarre pas."""
        ff = trouver_ffmpeg()
        if not ff:
            return False
        from PIL import ImageGrab
        w, h = ImageGrab.grab().size          # écran principal, en vrais pixels
        w, h = w - w % 2, h - h % 2
        if sys.platform == "win32":
            entree = ["-f", "gdigrab", "-framerate", str(IPS_VIDEO), "-draw_mouse", "1",
                      "-offset_x", "0", "-offset_y", "0", "-video_size", f"{w}x{h}", "-i", "desktop"]
        elif os.environ.get("DISPLAY"):
            entree = ["-f", "x11grab", "-framerate", str(IPS_VIDEO), "-video_size", f"{w}x{h}", "-i", os.environ["DISPLAY"]]
        else:
            return False
        larg = min(1920, w)                    # assez de détails pour que le cadrage puisse zoomer
        haut = int(round(h * larg / w / 2)) * 2
        chemin = os.path.join(self.tmp, "ecran.mp4")
        options = {}
        if sys.platform == "win32" and hasattr(subprocess, "CREATE_NO_WINDOW"):
            options["creationflags"] = subprocess.CREATE_NO_WINDOW
        proc = subprocess.Popen([ff, "-y", "-loglevel", "error", *entree, "-vf", f"scale={larg}:{haut}", "-c:v", "libx264",
                                 "-preset", "ultrafast", "-crf", "20", "-pix_fmt", "yuv420p", chemin],
                                stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, **options)
        depart = time.time()
        while True:                            # ça tourne vraiment ? (la vidéo commence à grossir)
            if proc.poll() is not None:
                _core.logger.warning("Démo : ffmpeg ne filme pas l'écran : %s",
                                     proc.stderr.read().decode("utf-8", "replace")[-300:])
                return False
            if os.path.isfile(chemin) and os.path.getsize(chemin) > 2000:
                break
            if time.time() - depart > 4:
                proc.kill()
                return False
            time.sleep(0.1)
        self.taille_ecran = (w, h)
        self.video = {"chemin": chemin, "larg": larg, "haut": haut, "debut": 0.0}
        while not self._stop.wait(1 / 15):
            self._noter_souris(w, h)
            if proc.poll() is not None:
                self.erreur = "la capture d'écran s'est arrêtée en cours de route"
                break
            if time.time() - self.debut > self.duree_max:
                threading.Thread(target=arreter, kwargs={"raison": "durée maximale"}, daemon=True).start()
                break
        fin_capture = time.time()
        try:
            proc.stdin.write(b"q")              # arrêt propre : ffmpeg termine le fichier
            proc.stdin.flush()
            proc.wait(timeout=8)
        except Exception:
            proc.kill()
        duree = duree_video(chemin)
        # synchronisation : la vidéo se termine à l'arrêt, elle a donc commencé « durée » secondes avant
        self.video["debut"] = fin_capture - duree - self.debut if duree else 0.0
        return True

    def _noter_souris(self, w: int, h: int):
        if sys.platform != "win32":
            return
        try:
            import ctypes
            from ctypes import wintypes
            p = wintypes.POINT()
            if ctypes.windll.user32.GetPhysicalCursorPos(ctypes.byref(p)):     # en vrais pixels (comme la capture)
                self.souris.append((time.time() - self.debut, min(1.0, max(0.0, p.x / w)), min(1.0, max(0.0, p.y / h))))
        except Exception:
            pass

    # -- crochets du cœur
    def sur_voix(self, chemin: str, texte: str):
        if self.fin or (self.auto and not self.voix_ouverte.is_set()):
            return                                  # (démo auto : une parole qu'elle n'a pas demandée, ex. le briefing)
        t = time.time() - self.debut
        try:
            a, taux = _lire_wav(chemin)       # lu tout de suite : le fichier est réutilisé à la phrase suivante
            a = _reechantillonner(a, taux)
            self.voix.append((t, a, _texte_affichable(texte)))
            self.fin_voix = max(self.fin_voix, time.time() + len(a) / TAUX_AUDIO)
        except Exception:
            _core.logger.exception("Démo : voix illisible.")

    def sur_ecoute(self, audio, texte: str):
        if self.fin or self.auto:
            return
        est_echo = getattr(_core, "est_echo", None)
        if est_echo and time.time() - self.fin_voix < 2.5 and est_echo(texte, 4.0):
            return                                  # sa propre voix revenue par les enceintes
        maintenant = time.time()
        try:
            a = _pcm_vers_float(audio.get_raw_data(), audio.sample_width)
            a = _reechantillonner(a, audio.sample_rate)
        except Exception:
            _core.logger.exception("Démo : ta phrase est illisible.")
            return
        duree = len(a) / TAUX_AUDIO
        # Fin réelle de ta phrase : notée par l'écoute (avant la transcription, qui prend du temps).
        fin_parole = float(_core.LATENCE.get("fin_parole") or 0.0)
        pause = float(_core.CONFIG.get("fin_de_phrase_s", 0.6) or 0.6)
        fin_audio = fin_parole + pause if 0 < maintenant - fin_parole < 30 else maintenant
        t = fin_audio - duree - self.debut
        if t < 0:                                   # la phrase a commencé avant l'enregistrement
            a = a[int(-t * TAUX_AUDIO):]
            t = 0.0
        self.paroles.append((t, a, _texte_affichable(texte)))


# ------------------------------------------------------------------ montage
def _pistes(s: Session, duree: float, plages=None):
    """Mixe les deux voix dans une piste 48 kHz ; renvoie aussi leurs niveaux image par image.
    `plages` : [(debut, fin, debut_sortie)] du temps d'origine à garder (coupe des blancs)."""
    import numpy as np
    n = int(duree * TAUX_AUDIO) + 1
    pistes = {"jarvis": np.zeros(n, np.float32), "toi": np.zeros(n, np.float32)}
    for nom, segments in (("jarvis", s.voix), ("toi", s.paroles)):
        for t, a, _ in segments:
            i = int(t * TAUX_AUDIO)
            if i >= n:
                continue
            m = min(len(a), n - i)
            pistes[nom][i:i + m] += a[:m]
    # normalise ta voix (micro souvent faible) vers le niveau de celle de HAPPY
    crete_j = float(np.percentile(np.abs(pistes["jarvis"]), 99.9)) if s.voix else 0.5
    crete_t = float(np.percentile(np.abs(pistes["toi"]), 99.9)) if s.paroles else 0.0
    if crete_t > 1e-4:
        pistes["toi"] *= min(8.0, max(0.3, (crete_j or 0.5) / crete_t))
    if plages:
        pistes = {k: np.concatenate([p[int(a * TAUX_AUDIO):int(b * TAUX_AUDIO)] for a, b, _ in plages] or [p[:0]])
                  for k, p in pistes.items()}
    mix = np.clip(pistes["jarvis"] + pistes["toi"], -0.98, 0.98)
    pas = TAUX_AUDIO // IPS_VIDEO
    niveaux = {}
    for nom, p in pistes.items():
        k = len(p) // pas
        rms = np.sqrt(np.mean(p[: k * pas].reshape(k, pas) ** 2, axis=1)) if k else np.zeros(0)
        ref = float(np.percentile(rms, 95)) if k and rms.max() > 0 else 1.0
        niveaux[nom] = np.clip(rms / (ref or 1.0), 0, 1.4)
    return mix, niveaux


BLANC_MAX_S = 0.45


def _etendue(a) -> tuple:
    """Où la voix commence et finit vraiment dans un segment (les synthèses ajoutent du silence autour)."""
    import numpy as np
    if len(a) == 0:
        return 0.0, 0.0
    pas = TAUX_AUDIO // 100
    k = len(a) // pas
    if k == 0:
        return 0.0, len(a) / TAUX_AUDIO
    rms = np.sqrt(np.mean(a[: k * pas].reshape(k, pas) ** 2, axis=1))
    seuil = max(0.008, float(rms.max()) * 0.06)
    actifs = np.nonzero(rms > seuil)[0]
    if len(actifs) == 0:
        return 0.0, len(a) / TAUX_AUDIO
    return actifs[0] * pas / TAUX_AUDIO, (actifs[-1] + 1) * pas / TAUX_AUDIO


def plages_gardees(s: Session, duree: float, blanc_max: float = BLANC_MAX_S) -> list:
    """Coupe des blancs : on garde chaque voix (avec un souffle autour) et les pauses voulues
    (s.garder), et chaque blanc entre deux est ramené à `blanc_max` secondes (sa fin, juste avant
    la phrase suivante). Renvoie [(debut, fin, debut_dans_la_video)]."""
    utiles = []
    for t, a, _ in s.voix + s.paroles:
        d0, d1 = _etendue(a)
        utiles.append((max(0.0, t + d0 - 0.15), min(duree, t + d1 + 0.25)))
    utiles += [(max(0.0, a), min(duree, b)) for a, b in getattr(s, "garder", [])]
    utiles = sorted((a, b) for a, b in utiles if b > a)
    if not utiles:
        return [(0.0, duree, 0.0)]
    fusion = [list(utiles[0])]
    for a, b in utiles[1:]:
        if a <= fusion[-1][1] + blanc_max:
            fusion[-1][1] = max(fusion[-1][1], b)            # blanc court : on le garde tel quel
        else:
            fusion.append([a - blanc_max, b])                # blanc long : seulement sa fin
    fusion[0][0] = max(0.0, fusion[0][0] - 0.3)            # un souffle avant la première phrase (fondu)
    fusion[-1][1] = min(duree, fusion[-1][1] + 0.6)
    plages, u = [], 0.0
    for a, b in fusion:
        plages.append((a, b, u))
        u += b - a
    return plages


def _vers_sortie(t: float, plages: list) -> float:
    """Temps d'origine -> temps dans la vidéo (un instant coupé tombe au début de la plage suivante)."""
    for a, b, u in plages:
        if t < a:
            return u
        if t <= b:
            return u + t - a
    a, b, u = plages[-1]
    return u + b - a


def _vers_origine(u: float, plages: list) -> float:
    for a, b, u0 in plages:
        if u < u0 + (b - a):
            return a + max(0.0, u - u0)
    a, b, _ = plages[-1]
    return b


def _sous_titres(s: Session, duree: float) -> list:
    """[(debut, fin, qui, texte)] : les longues réponses sont découpées en morceaux de ~2 phrases,
    répartis sur la durée de la voix (au prorata du nombre de lettres)."""
    blocs = []
    for qui, segments in (("jarvis", s.voix), ("toi", s.paroles)):
        for t, a, texte in segments:
            if not texte:
                continue
            d = max(0.8, len(a) / TAUX_AUDIO)
            morceaux, courant = [], ""
            phrases = []
            for phrase in re.split(r"(?<=[.!?…;:])\s+", texte):
                while len(phrase) > 90:                   # phrase trop longue pour 3 lignes : coupée aux virgules ou aux mots
                    coupe = phrase.rfind(", ", 30, 85)
                    coupe = coupe + 1 if coupe > 0 else (phrase.rfind(" ", 30, 75) if phrase.rfind(" ", 30, 75) > 0 else 75)
                    phrases.append(phrase[:coupe].strip())
                    phrase = phrase[coupe:].strip()
                phrases.append(phrase)
            for phrase in phrases:
                if courant and len(courant) + len(phrase) > 95:
                    morceaux.append(courant)
                    courant = phrase
                else:
                    courant = (courant + " " + phrase).strip()
            if courant:
                morceaux.append(courant)
            total = sum(len(m) for m in morceaux) or 1
            debut = t
            for m in morceaux:
                fin = debut + d * len(m) / total
                blocs.append([debut, fin, qui, m])
                debut = fin
    blocs.sort(key=lambda b: b[0])
    for i, b in enumerate(blocs):                     # reste affiché un peu après la voix, sans chevaucher
        suivant = blocs[i + 1][0] if i + 1 < len(blocs) else duree
        b[1] = max(b[1], min(b[1] + 0.7, suivant))
        b[1] = min(b[1], suivant) if suivant > b[0] else b[1]
    return [tuple(b) for b in blocs]


def duree_video(chemin: str) -> float:
    ff = trouver_ffmpeg()
    try:
        r = subprocess.run([ff, "-hide_banner", "-i", chemin], capture_output=True, text=True, timeout=20,
                           **({"creationflags": subprocess.CREATE_NO_WINDOW} if sys.platform == "win32" else {}))
        m = re.search(r"Duration: (\d+):(\d+):(\d+(?:\.\d+)?)", r.stderr)
        return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3)) if m else 0.0
    except Exception:
        return 0.0


class LecteurCapture:
    """Relit la vidéo de l'écran image par image, dans l'ordre (le montage n'avance jamais en arrière)."""

    def __init__(self, video: dict, depuis: float = None):
        """`depuis` : instant de la session où commencer (lecture à partir de là, pour l'ouverture choc)."""
        from PIL import Image
        self.Image, self.v = Image, video
        self.taille = video["larg"] * video["haut"] * 3
        options = {"creationflags": subprocess.CREATE_NO_WINDOW} if sys.platform == "win32" else {}
        saut = max(0.0, (depuis or 0.0) - video["debut"]) if depuis is not None else 0.0
        avant = ["-ss", f"{saut:.3f}"] if saut > 0 else []
        self.proc = subprocess.Popen([trouver_ffmpeg(), "-loglevel", "error", *avant, "-i", video["chemin"], "-f", "rawvideo",
                                      "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, **options)
        self.n = int(round(saut * IPS_VIDEO)) - 1     # numéro de l'image courante
        self.courante = None
        self.suivante = self._lire()

    def _lire(self):
        brut = self.proc.stdout.read(self.taille)
        return brut if brut and len(brut) == self.taille else None

    def image_a(self, t: float):
        """(clé, image) de l'écran à l'instant t (temps de la session)."""
        voulue = int((t - self.v["debut"]) * IPS_VIDEO)
        while self.n < voulue and self.suivante is not None:
            self.courante, self.n = self.suivante, self.n + 1
            self.suivante = self._lire()
        if self.courante is None:
            return None
        return self.n, self.Image.frombytes("RGB", (self.v["larg"], self.v["haut"]), self.courante)

    def fermer(self):
        try:
            self.proc.kill()
        except Exception:
            pass


class Monteur:
    """Dessine les images 1080×1920."""

    def __init__(self, taille_ecran):
        from PIL import Image, ImageDraw
        self.Image, self.ImageDraw = Image, ImageDraw
        self.f_titre, self.f_sous = _police(92), _police(30, grasse=False)
        self.f_texte, self.f_qui, self.f_rec = _police(60), _police(30), _police(34)
        self.marge = 40
        w, h = taille_ecran or (1920, 1080)
        self.ecran_l = LARGEUR - 2 * self.marge
        self.ecran_h = min(900, int(self.ecran_l * h / w))
        self.ecran_y = 330
        self.fond = self._fond()
        self._cache_ecran = (None, None)
        self._cache_texte = (None, None)

    def _fond(self):
        img = self.Image.new("RGB", (LARGEUR, HAUTEUR), FOND)
        d = self.ImageDraw.Draw(img)
        for y in range(HAUTEUR):                      # dégradé radial approché (bandes verticales)
            k = max(0.0, 1 - abs(y - 1150) / 1100)
            d.line([(0, y), (LARGEUR, y)], fill=(int(1 + 5 * k), int(4 + 20 * k), int(9 + 33 * k)))
        for x in range(0, LARGEUR, 60):               # grille holographique discrète
            d.line([(x, 0), (x, HAUTEUR)], fill=(8, 30, 46))
        for y in range(0, HAUTEUR, 60):
            d.line([(0, y), (LARGEUR, y)], fill=(8, 30, 46))
        titre = "H.A.P.P.Y."
        lt = d.textlength(titre, font=self.f_titre)
        for r in (6, 3):                              # lueur
            d.text(((LARGEUR - lt) / 2, 92), titre, font=self.f_titre, fill=(20, 70, 95), stroke_width=r, stroke_fill=(10, 40, 60))
        d.text(((LARGEUR - lt) / 2, 92), titre, font=self.f_titre, fill=CYAN)
        sous = "ASSISTANT PERSONNEL"
        d.text(((LARGEUR - d.textlength(sous, font=self.f_sous)) / 2, 210), sous, font=self.f_sous, fill=(160, 220, 240))
        y = self.ecran_y
        d.rectangle([self.marge - 6, y - 6, LARGEUR - self.marge + 5, y + self.ecran_h + 5], outline=(30, 90, 120), width=2)
        for (x, yy, dx, dy) in ((self.marge - 14, y - 14, 1, 1), (LARGEUR - self.marge + 13, y - 14, -1, 1),
                                (self.marge - 14, y + self.ecran_h + 13, 1, -1),
                                (LARGEUR - self.marge + 13, y + self.ecran_h + 13, -1, -1)):
            d.line([(x, yy), (x + 46 * dx, yy)], fill=CYAN, width=4)        # coins de cadre façon HUD
            d.line([(x, yy), (x, yy + 46 * dy)], fill=CYAN, width=4)
        version = f"v{getattr(_core, 'VERSION_AFFICHEE', '')}".rstrip("v")
        pied = "Fait avec H.A.P.P.Y." + (f" · {version}" if version else "")
        d.text(((LARGEUR - d.textlength(pied, font=self.f_sous)) / 2, HAUTEUR - 70), pied, font=self.f_sous, fill=(90, 140, 160))
        return img

    def _ecran(self, source):
        """source : chemin d'une image, ou (clé, image) venant de la capture vidéo."""
        cle = source[0] if isinstance(source, tuple) else source
        if self._cache_ecran[0] != cle:
            img = source[1] if isinstance(source, tuple) else self.Image.open(source).convert("RGB")
            # remplit le cadre (recadrage centré si les proportions diffèrent)
            ratio = max(self.ecran_l / img.width, self.ecran_h / img.height)
            img = img.resize((max(1, int(img.width * ratio)), max(1, int(img.height * ratio))), self.Image.LANCZOS)
            x, y = (img.width - self.ecran_l) // 2, (img.height - self.ecran_h) // 2
            self._cache_ecran = (cle, img.crop((x, y, x + self.ecran_l, y + self.ecran_h)))
        return self._cache_ecran[1]

    def image(self, t: float, chemin_ecran, sous_titre, niv_j: float, niv_t: float, duree: float, chapitre=None):
        img = self.fond.copy()
        d = self.ImageDraw.Draw(img)
        if chemin_ecran:
            img.paste(self._ecran(chemin_ecran), (self.marge, self.ecran_y))
        # REC + chrono
        if int(t * 2) % 2 == 0:
            d.ellipse([self.marge, 268, self.marge + 26, 294], fill=(255, 70, 60))
        d.text((self.marge + 40, 262), f"REC  {int(t) // 60:02d}:{int(t) % 60:02d}", font=self.f_rec, fill=(230, 240, 248))
        if chapitre:                                  # titre de la scène (démo automatique)
            num, titre = chapitre
            texte = f"{num:02d} · {titre.upper()}"
            lt = d.textlength(texte, font=self.f_rec)
            x1 = LARGEUR - self.marge
            d.rectangle([x1 - lt - 36, 256, x1, 302], fill=(6, 28, 42), outline=CYAN, width=2)
            d.text((x1 - lt - 18, 262), texte, font=self.f_rec, fill=CYAN)
        # orbe
        cy = self.ecran_y + self.ecran_h + (1500 - self.ecran_y - self.ecran_h) // 2 + 20
        cx = LARGEUR // 2
        couleur = CYAN if niv_j >= niv_t else DORE
        niv = max(niv_j, niv_t)
        respir = 0.5 + 0.5 * ((t * 0.8) % 2 - 1) ** 2
        r0 = 70 + 8 * respir + 38 * min(1.0, niv)
        for i, (dr, ep) in enumerate(((0, 5), (26 + 30 * niv, 3), (56 + 55 * niv, 2))):
            k = 1.0 - i * 0.32
            c = tuple(int(v * (0.45 + 0.55 * min(1.0, niv + 0.2)) * k) for v in couleur)
            r = r0 + dr
            d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=c, width=ep)
        c = tuple(int(v * (0.25 + 0.5 * min(1.0, niv))) for v in couleur)
        d.ellipse([cx - r0 * 0.55, cy - r0 * 0.55, cx + r0 * 0.55, cy + r0 * 0.55], fill=c)
        # sous-titre
        if sous_titre:
            qui, texte = sous_titre
            if self._cache_texte[0] != (qui, texte):
                lignes = _decouper(texte, self.f_texte, LARGEUR - 2 * self.marge - 40, d)[:4]
                self._cache_texte = ((qui, texte), lignes)
            lignes = self._cache_texte[1]
            coul = CYAN if qui == "jarvis" else DORE
            etiquette = "HAPPY" if qui == "jarvis" else "MOI"
            hl = 74
            y0 = 1560 - (len(lignes) - 1) * hl // 2
            d.text(((LARGEUR - d.textlength(etiquette, font=self.f_qui)) / 2, y0 - 56), etiquette, font=self.f_qui, fill=coul)
            for i, ligne in enumerate(lignes):
                x = (LARGEUR - d.textlength(ligne, font=self.f_texte)) / 2
                d.text((x, y0 + i * hl), ligne, font=self.f_texte, fill=(255, 255, 255) if qui == "jarvis" else (255, 236, 190),
                       stroke_width=4, stroke_fill=(0, 0, 0))
            d.line([((LARGEUR - 120) / 2, y0 - 12), ((LARGEUR + 120) / 2, y0 - 12)], fill=coul, width=3)
        # fondu d'entrée et de sortie
        alpha = min(1.0, t / 0.4, max(0.0, (duree - t) / 0.4))
        if alpha < 1.0:
            img = self.Image.blend(self.Image.new("RGB", img.size, (0, 0, 0)), img, alpha)
        return img


def monter(s: Session, sortie: str, progression=None) -> dict:
    """Assemble la vidéo. Renvoie {"ok", "chemin", "duree_s", "message"} (+ "couverture" en style pro)."""
    if _core.CONFIG.get("demo_style", "pro") == "pro":
        import happy_demo_pro                    # cadrage intelligent, sous-titres TikTok, musique, accroche, fin
        return happy_demo_pro.monter(s, sortie, progression)
    import numpy as np
    ffmpeg = trouver_ffmpeg()
    if not ffmpeg:
        return {"ok": False, "message": "ffmpeg introuvable : installe le paquet « imageio-ffmpeg » (pip install imageio-ffmpeg)."}
    duree_orig = max(1.0, (s.fin or time.time()) - s.debut)
    if _core.CONFIG.get("demo_couper_blancs", True):
        plages = plages_gardees(s, duree_orig)
    else:
        plages = [(0.0, duree_orig, 0.0)]
    duree = max(1.0, sum(b - a for a, b, _ in plages))
    mix, niveaux = _pistes(s, duree_orig, plages)
    chemin_audio = os.path.join(s.tmp, "son.wav")
    with wave.open(chemin_audio, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(TAUX_AUDIO)
        w.writeframes((mix * 32767).astype("<i2").tobytes())
    titres = []
    for d0, d1, qui, texte in _sous_titres(s, duree_orig):
        u0, u1 = _vers_sortie(d0, plages), _vers_sortie(d1, plages)
        if u1 - u0 >= 0.3:
            titres.append((u0, u1, qui, texte))
    chapitres = [(_vers_sortie(tc, plages), titre_c) for tc, titre_c in s.chapitres]
    monteur = Monteur(s.taille_ecran)
    nb = int(duree * IPS_VIDEO)
    cmd = [ffmpeg, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{LARGEUR}x{HAUTEUR}",
           "-r", str(IPS_VIDEO), "-i", "-", "-i", chemin_audio, "-c:v", "libx264", "-preset", "veryfast", "-crf", "21",
           "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart", sortie]
    options = {}
    if sys.platform == "win32" and hasattr(subprocess, "CREATE_NO_WINDOW"):
        options["creationflags"] = subprocess.CREATE_NO_WINDOW
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE, **options)
    i_img = 0
    lecteur = LecteurCapture(s.video) if s.video else None
    try:
        for f in range(nb):
            t = f / IPS_VIDEO
            t_orig = _vers_origine(t, plages)
            if lecteur is not None:
                ecran = lecteur.image_a(t_orig)
            else:
                while i_img + 1 < len(s.images) and s.images[i_img + 1][0] <= t_orig:
                    i_img += 1
                ecran = s.images[i_img][1] if s.images else None
            titre = None
            for b in titres:
                if b[0] <= t < b[1]:
                    titre = (b[2], b[3])
            chapitre = None
            for k, (tc, titre_c) in enumerate(chapitres):
                if tc <= t:
                    chapitre = (k + 1, titre_c)
            nj = float(niveaux["jarvis"][f]) if f < len(niveaux["jarvis"]) else 0.0
            nt = float(niveaux["toi"][f]) if f < len(niveaux["toi"]) else 0.0
            proc.stdin.write(monteur.image(t, ecran, titre, nj, nt, duree, chapitre).tobytes())
            if progression and f % 15 == 0:
                progression(f / max(1, nb))
        proc.stdin.close()
        if lecteur is not None:
            lecteur.fermer()
        err = proc.stderr.read().decode("utf-8", "replace")
        code = proc.wait(timeout=120)
    except Exception as e:
        proc.kill()
        if lecteur is not None:
            lecteur.fermer()
        return {"ok": False, "message": f"Encodage interrompu : {e}"}
    if code != 0 or not os.path.isfile(sortie):
        return {"ok": False, "message": f"ffmpeg a échoué : {err.strip()[-300:]}"}
    return {"ok": True, "chemin": sortie, "duree_s": round(duree, 1),
            "message": f"Démo de {int(duree)} secondes prête : {sortie}"}


# ------------------------------------------------------------------ commandes
def demarrer(auto: bool = False) -> str:
    global _session
    with _verrou:
        if _etat["actif"]:
            return "J'enregistre déjà la démo. Dis « arrête la démo » quand tu as fini."
        if _etat["fabrication"]:
            return "Je suis encore en train de monter la démo précédente, un instant."
        try:
            from PIL import ImageGrab  # noqa: F401
            import numpy  # noqa: F401
        except Exception as e:
            return f"Le mode démo a besoin de Pillow et numpy ({e})."
        if not trouver_ffmpeg():
            return "Pour fabriquer la vidéo, il me faut ffmpeg : installe « imageio-ffmpeg » (pip install imageio-ffmpeg)."
        duree_max = float(_core.CONFIG.get("demo_duree_max_s", 90) or 90)
        _session = Session(tempfile.mkdtemp(prefix="jarvis_demo_"), 600.0 if auto else max(10.0, min(600.0, duree_max)))
        _session.auto = auto
        _core.CROCHETS_VOIX.append(_session.sur_voix)
        _core.CROCHETS_ECOUTE.append(_session.sur_ecoute)
        _session.demarrer()
        _cinema(True)
        if hasattr(_core, "DEMO_EN_COURS"):
            _core.DEMO_EN_COURS.set()                # HAPPY ne prend plus la parole de lui-même
        _etat.update(actif=True, debut=_session.debut, message="Enregistrement en cours…", progression=0.0, auto=auto, scene="")
    _signaler()
    return (f"C'est parti, j'enregistre la démo ({int(_session.duree_max)} secondes maximum). "
            "Parle-moi normalement, et dis « arrête la démo » à la fin.")


def arreter(raison: str = "") -> str:
    global _session
    with _verrou:
        s = _session
        if not _etat["actif"] or s is None:
            return "Aucune démo n'est en cours d'enregistrement."
        s.arreter()
        for liste, f in ((_core.CROCHETS_VOIX, s.sur_voix), (_core.CROCHETS_ECOUTE, s.sur_ecoute)):
            if f in liste:
                liste.remove(f)
        _session = None
        _cinema(False)
        if hasattr(_core, "DEMO_EN_COURS"):
            _core.DEMO_EN_COURS.clear()
        _etat.update(actif=False, fabrication=True, message="Montage de la vidéo…", progression=0.0, scene="")
    _signaler()
    threading.Thread(target=_fabriquer, args=(s, raison), daemon=True, name="jarvis-demo-montage").start()
    if raison:
        _core._sortie(f"🎬 Démo arrêtée ({raison}).")
    return "Démo enregistrée. Je monte la vidéo, je te préviens quand elle est prête."


def _replique_piper(texte: str, dossier: str):
    """Ta réplique, dite avec la voix Piper -> échantillons 48 kHz (None si impossible).
    Si HAPPY parle lui aussi avec Piper (Kokoro absent), ta voix est rendue un peu plus aiguë pour
    qu'on distingue les deux."""
    chemin = os.path.join(dossier, "replique.wav")
    try:
        prepare = getattr(_core, "_texte_pour_voix", lambda x: x)(texte) or texte     # « Jarvisse », pas « Jarvi »
        if not _core._synthese_piper_vers(prepare, chemin, piper_seul=True):
            return None
        a, taux = _lire_wav(chemin)
    except Exception:
        _core.logger.exception("Démo automatique : voix Piper impossible.")
        return None
    kok = getattr(_core, "_kokoro", None)
    if not (kok is not None and kok.actif()):
        taux = int(taux * 1.12)                     # même moteur que HAPPY : voix un peu plus haute
    return _reechantillonner(a, taux)


def scenes_choisies() -> list:
    choix = _core.CONFIG.get("demo_scenes")
    choix = [c for c in (choix if isinstance(choix, list) else SCENES_DEFAUT) if c in SCENES]
    scenes = [(SCENES[c][0], SCENES[c][1]) for c in choix]
    perso = [l.strip() for l in str(_core.CONFIG.get("demo_scenes_perso", "") or "").splitlines() if l.strip()]
    if perso:
        scenes.append(("À vous", perso[:6]))
    return scenes


def demarrer_auto(delai_s: float = 0.5):
    """Lance la démo automatique. Renvoie (ok, message). L'enregistrement commence après `delai_s`
    (le temps que HAPPY finisse de confirmer à voix haute : cette phrase-là n'est pas dans la vidéo)."""
    scenes = scenes_choisies()
    if not scenes:
        return False, "Coche au moins une scène pour la démo automatique (Réglages › Système › Mode démo vidéo)."
    if not getattr(_core, "PIPER_DISPONIBLE", False):
        return False, "La démo automatique a besoin de la voix Piper pour dire tes questions."
    if _etat["actif"] or _etat["fabrication"] or _etat["auto"]:
        return False, "Une démo est déjà en cours."
    if not trouver_ffmpeg():
        return False, "Pour fabriquer la vidéo, il me faut ffmpeg : installe « imageio-ffmpeg » (pip install imageio-ffmpeg)."
    _abandon.clear()
    _etat.update(auto=True, scene="préparation", message="Démo automatique : préparation…")
    _core.SOURDINE_REVEIL.set()
    threading.Thread(target=_lancer_auto, args=(scenes, delai_s), daemon=True, name="jarvis-demo-auto").start()
    return True, "Démo automatique : ne touche à rien, je m'occupe de tout."


def _lancer_auto(scenes: list, delai_s: float):
    time.sleep(delai_s)
    _abandon.wait(0)
    r = demarrer(auto=True) if not _abandon.is_set() else ""
    if not _etat["actif"]:
        _core.SOURDINE_REVEIL.clear()
        _etat.update(auto=False, scene="", message=r or "Démo automatique annulée.")
        _signaler()
        return
    _jouer_auto(_session, scenes)


def _attendre_voix(s: Session, max_s: float = 90.0):
    """Attend que HAPPY ait fini de parler (plus aucune phrase nouvelle depuis un moment)."""
    limite = time.time() + max_s
    while time.time() < limite and not _abandon.is_set():
        if time.time() > s.fin_voix + 0.7:
            return
        time.sleep(0.1)


def _nombre_parle(n: float) -> str:
    if n >= 1_000_000:
        return f"{n / 1_000_000:.1f}".replace(".0", "").replace(".", ",") + " millions"
    if n >= 10_000:
        return f"{round(n / 1000)} mille"
    return str(int(n))


def heure_dite(h) -> str:
    """L'heure comme on la dit (« 4 heures 6 du matin », « midi et quart » non : « midi 15 ») : jamais « zéro six »,
    que la synthèse vocale prononçait tel quel."""
    m = f" {h.minute}" if h.minute else ""
    if h.hour == 0:
        return f"minuit{m}"
    if h.hour == 12:
        return f"midi{m}"
    if h.hour < 12:
        return f"{h.hour} heure{'s' if h.hour > 1 else ''}{m} du matin"
    return f"{h.hour} heures{m}"


def _heure_locale(fuseau: str) -> str:
    try:
        from datetime import datetime
        from zoneinfo import ZoneInfo
        return heure_dite(datetime.now(ZoneInfo(fuseau)))
    except Exception:
        return ""


def _temperature(ville: str) -> str:
    try:
        m = re.search(r"([+-]?\d+)\s*°", _core.meteo_texte(ville, "%t") or "")
        return f"{int(m.group(1))} degrés" if m else ""
    except Exception:
        return ""


_TOURNURES = [("Nous y sommes. {nom}, il y est {heure}", ", et il fait {temp}"),
              ("{nom}. Là-bas, il est {heure}", ", pour {temp}"),
              ("Voici {nom}. Il y est {heure}", ", avec {temp}")]
_tournure = [0]


def ligne_lieu(l: dict) -> str:
    """Une vraie phrase, posée, avec les vraies données : « Nous y sommes. Tokyo, il y est 4 heures 6 du matin, et il
    fait 9 degrés. » (la population est déjà sur la fiche à l'écran ; dite seulement s'il n'y a ni heure ni température)."""
    nom = l.get("nom", "")
    heure = _heure_locale(l.get("fuseau") or "") if l.get("fuseau") else ""
    temp = _temperature(nom)
    debut, suite = _TOURNURES[_tournure[0] % len(_TOURNURES)]
    _tournure[0] += 1
    if heure:
        return debut.format(nom=nom, heure=heure) + (suite.format(temp=temp) if temp else "") + "."
    if temp:
        return f"{nom}. Il y fait {temp} en ce moment."
    if l.get("population"):
        return f"{nom}. {_nombre_parle(float(l['population']))} d'habitants."
    return f"{nom}."


def ligne_systeme() -> str:
    try:
        import psutil
        cpu, ram = round(psutil.cpu_percent(interval=0.4)), round(psutil.virtual_memory().percent)
        return f"Processeur à {cpu} pour cent, mémoire à {ram} pour cent. Tout fonctionne parfaitement."
    except Exception:
        return "Tout fonctionne parfaitement."


def _etape(s: Session, r):
    """Une étape de mise en scène (voir EPIQUE)."""
    holo = getattr(_core, "_hologramme", None)
    genre, valeur = r[0], r[1]
    if genre == "chapitre":
        s.chapitres.append((time.time() - s.debut, valeur))
        _etat["scene"] = valeur
        _signaler()
    elif genre == "toi":
        a = _replique_piper(valeur, s.tmp)
        _core._sortie(f"Toi > {valeur}")
        if a is not None:
            s.paroles.append((time.time() - s.debut, a, _texte_affichable(valeur)))
            time.sleep(len(a) / TAUX_AUDIO + 0.25)
    elif genre == "jarvis":
        if valeur == "__salut__":
            valeur = ("Bonsoir" if not 6 <= time.localtime().tm_hour < 18 else "Bonjour") + ". Tous les systèmes sont en ligne. Je t'écoute."
        _core.parler(ligne_systeme() if valeur == "__systeme__" else valeur)
        _attendre_voix(s)
    elif genre == "ui":
        _core.evenement_interface("demo_vocal", actif=(valeur == "vocal"))
    elif genre == "holo" and holo is not None:
        if valeur == "ouvrir":
            holo.ouvrir(True)
        elif valeur == "fermer":
            holo.ouvrir(False)
        elif valeur == "vue":
            holo._evt("holo_cmd", cmd="fermer_objet")
            holo._evt("holo_cmd", cmd="oublier_cible")
            holo._evt("holo_cmd", cmd="dezoomer")
        elif valeur == "systeme":
            holo._evt("holo_cmd", cmd="oublier_cible")
            holo._evt("holo_cmd", cmd="objet", nom="systeme", centre=True)   # au centre : la vidéo est verticale
    elif genre == "aller" and holo is not None:
        try:
            l = holo.lieu(valeur)
        except Exception:
            l = None
        if l is None:
            _core.parler(f"{valeur}.")
            _attendre_voix(s)
            return
        t0 = time.time() - s.debut
        holo._evt("holo_cmd", cmd="aller", **l)
        ligne = ligne_lieu(l)                          # préparée pendant le vol
        reste = 3.2 - (time.time() - s.debut - t0)     # le vol + le verrouillage de la cible
        if reste > 0:
            time.sleep(reste)
        s.garder.append((t0, time.time() - s.debut))  # le vol n'est jamais coupé au montage
        _core.parler(ligne)
        _attendre_voix(s)
        time.sleep(0.4)


def _jouer_auto(s: Session, scenes: list):
    _core.SOURDINE_REVEIL.set()
    longueur_avant = _core.CONFIG.get("longueur_max_parole")
    _core.CONFIG["longueur_max_parole"] = int(_core.CONFIG.get("demo_longueur_reponse", 170) or 170)   # réponses courtes : rythme
    try:
        time.sleep(0.6)
        intro = str(_core.CONFIG.get("demo_intro", INTRO_DEFAUT) or "").strip()
        if intro:
            s.voix_ouverte.set()
            _core.parler(intro)
            _attendre_voix(s)
            s.voix_ouverte.clear()
        for titre, repliques in scenes:
            if _abandon.is_set():
                break
            if not (repliques and isinstance(repliques[0], tuple)):    # (la scène épique pose ses propres chapitres)
                s.chapitres.append((time.time() - s.debut, titre))
                _etat["scene"] = titre
                _signaler()
                time.sleep(0.6)
            for r in repliques:
                if _abandon.is_set():
                    break
                if isinstance(r, tuple):
                    s.voix_ouverte.set()
                    try:
                        _etape(s, r)
                    except Exception:
                        _core.logger.exception("Démo automatique : étape en échec (%s).", r)
                    finally:
                        s.voix_ouverte.clear()
                    continue
                if isinstance(r, (int, float)):
                    t0 = time.time() - s.debut
                    time.sleep(float(r))
                    s.garder.append((t0, time.time() - s.debut))
                    continue
                a = _replique_piper(r, s.tmp)
                _core._sortie(f"Toi > {r}")
                if a is not None:
                    s.paroles.append((time.time() - s.debut, a, _texte_affichable(r)))
                    time.sleep(len(a) / TAUX_AUDIO + 0.35)       # le temps que « tu » parles
                s.voix_ouverte.set()
                try:
                    _core.traiter_commande(r)
                    _attendre_voix(s)
                except Exception:
                    _core.logger.exception("Démo automatique : commande en échec (%s).", r)
                finally:
                    s.voix_ouverte.clear()
                time.sleep(0.5)
        conclusion = str(_core.CONFIG.get("demo_conclusion", CONCLUSION_DEFAUT) or "").strip()
        if conclusion and not _abandon.is_set():
            s.voix_ouverte.set()
            _core.parler(conclusion)
            _attendre_voix(s)
            s.voix_ouverte.clear()
            time.sleep(0.6)
    finally:
        _core.SOURDINE_REVEIL.clear()
        try:
            _core.evenement_interface("demo_vocal", actif=False)    # retour à la page d'avant
        except Exception:
            pass
        if longueur_avant is None:
            _core.CONFIG.pop("longueur_max_parole", None)
        else:
            _core.CONFIG["longueur_max_parole"] = longueur_avant
    if _etat["actif"]:
        arreter()
    _etat["auto"] = False


def _fabriquer(s: Session, raison: str):
    def prog(x):
        _etat["progression"] = round(x, 3)
    try:
        if s.erreur and not s.images and not s.video:
            r = {"ok": False, "message": f"Démo impossible : {s.erreur}."}
        else:
            nom = time.strftime("demo_%Y-%m-%d_%Hh%M")
            sortie, n = os.path.join(dossier_demos(), nom + ".mp4"), 2
            while os.path.exists(sortie):                  # deux démos dans la même minute : jamais d'écrasement
                sortie, n = os.path.join(dossier_demos(), f"{nom}_{n}.mp4"), n + 1
            r = monter(s, sortie, prog)
    except Exception as e:
        _core.logger.exception("Démo : montage impossible.")
        r = {"ok": False, "message": f"Montage impossible : {e}"}
    finally:
        shutil.rmtree(s.tmp, ignore_errors=True)
    _etat.update(fabrication=False, message=r["message"], progression=1.0, dernier=r.get("chemin", _etat["dernier"]))
    _signaler()
    try:
        if r["ok"]:
            _core._sortie(f"🎬 {r['message']}" + (f"\n🖼️ Miniature : {r['couverture']}" if r.get("couverture") else ""))
            _core.parler("Ta démo est prête, elle est dans Documents, HAPPY, Démos.")
        else:
            _core.parler(r["message"])
    except Exception:
        _core.logger.exception("Démo : annonce impossible.")


def _cinema(oui: bool):
    """Pendant une démo, l'hologramme passe en mode cinéma (sans barre de boutons) ; remis comme avant ensuite."""
    holo = getattr(_core, "_hologramme", None)
    if holo is None:
        return
    try:
        if oui:
            _etat["cinema_avant"] = bool(holo.etat().get("cinema"))
            holo.regler("cinema", True)
        else:
            holo.regler("cinema", bool(_etat.pop("cinema_avant", False)))
    except Exception:
        _core.logger.exception("Démo : mode cinéma de l'hologramme.")


def _signaler():
    try:
        _core.evenement_interface("demo", **etat())
    except Exception:
        pass


def ouvrir_dossier() -> dict:
    d = dossier_demos()
    try:
        import happy_os
        happy_os.ouvrir(d)
        return {"ok": True, "message": d}
    except Exception as e:
        return {"ok": False, "message": str(e)}


# ------------------------------------------------------------------ interface du module
def traiter_reflexe(t: str, original: str = ""):
    n = _norm(original or t)
    if _RE_FIN.search(n) and (_etat["actif"] or _etat["auto"] or "demo" in n):
        if _etat["auto"]:
            _abandon.set()
            if not _etat["actif"]:
                return "Démo automatique annulée."
        return arreter()
    if _RE_AUTO.search(n):
        return demarrer_auto(delai_s=4.0)[1]
    if _RE_DEBUT.search(n):
        return demarrer()
    return None


def etat() -> dict:
    return {"actif": _etat["actif"], "fabrication": _etat["fabrication"], "message": _etat["message"],
            "progression": _etat["progression"], "dernier": os.path.basename(_etat["dernier"] or ""),
            "ecoule_s": round(time.time() - _etat["debut"], 1) if _etat["actif"] else 0,
            "duree_max_s": int(_core.CONFIG.get("demo_duree_max_s", 90) or 90),
            "ffmpeg": bool(trouver_ffmpeg()), "auto": _etat["auto"], "scene": _etat["scene"],
            "scenes": [{"id": k, "titre": v[0], "exemple": next((r if isinstance(r, str) else r[1]) for r in v[1] if isinstance(r, str) or (isinstance(r, tuple) and r[0] == "toi"))} for k, v in SCENES.items()],
            "scenes_choisies": [c for c in (_core.CONFIG.get("demo_scenes") if isinstance(_core.CONFIG.get("demo_scenes"), list)
                                            else SCENES_DEFAUT) if c in SCENES],
            "intro": str(_core.CONFIG.get("demo_intro") or INTRO_DEFAUT),
            "conclusion": str(_core.CONFIG.get("demo_conclusion") or CONCLUSION_DEFAUT),
            "scenes_perso": str(_core.CONFIG.get("demo_scenes_perso", "") or ""),
            "couper_blancs": bool(_core.CONFIG.get("demo_couper_blancs", True)),
            "style": _core.CONFIG.get("demo_style", "pro"),
            "accroche": str(_core.CONFIG.get("demo_accroche", "J'ai codé mon propre HAPPY")),
            "fin": str(_core.CONFIG.get("demo_fin", "Tu lui demanderais quoi ?")),
            "musique": bool(_core.CONFIG.get("demo_musique", True)),
            "musique_volume": int(_core.CONFIG.get("demo_musique_volume", 50) or 0),
            "effets": bool(_core.CONFIG.get("demo_effets", True)),
            "cadrage": bool(_core.CONFIG.get("demo_cadrage", True)),
            "miniature": bool(_core.CONFIG.get("demo_miniature", True)),
            "ouverture": bool(_core.CONFIG.get("demo_ouverture", True)),
            "musique_style": "ambiance" if _core.CONFIG.get("demo_musique_style") == "ambiance" else "epique",
            "kokoro": bool(getattr(_core, "_kokoro", None) is not None and _core._kokoro.actif())}


def regler(cle: str, valeur=None) -> dict:
    if cle == "enregistrer":
        if not valeur and _etat["auto"]:
            _abandon.set()
        r = demarrer() if valeur else (arreter() if _etat["actif"] else "Démo automatique annulée.")
        _etat["message"] = r
    elif cle == "auto":
        _etat["message"] = demarrer_auto()[1]
    elif cle == "scenes":
        _core.CONFIG["demo_scenes"] = [c for c in (valeur or []) if c in SCENES]
        _core.sauvegarder_config()
    elif cle == "couper_blancs":
        _core.CONFIG["demo_couper_blancs"] = bool(valeur)
        _core.sauvegarder_config()
    elif cle == "musique_style":
        _core.CONFIG["demo_musique_style"] = "ambiance" if valeur == "ambiance" else "epique"
        _core.sauvegarder_config()
    elif cle in ("musique", "effets", "cadrage", "miniature", "ouverture"):
        _core.CONFIG["demo_" + cle] = bool(valeur)
        _core.sauvegarder_config()
    elif cle == "style":
        _core.CONFIG["demo_style"] = "classique" if valeur == "classique" else "pro"
        _core.sauvegarder_config()
    elif cle == "musique_volume":
        _core.CONFIG["demo_musique_volume"] = int(max(0, min(100, float(valeur or 0))))
        _core.sauvegarder_config()
    elif cle in ("accroche", "fin"):
        _core.CONFIG["demo_" + cle] = str(valeur or "").strip()[:120]
        _core.sauvegarder_config()
    elif cle in ("intro", "conclusion", "scenes_perso"):
        _core.CONFIG["demo_" + cle] = str(valeur or "")[:600]
        _core.sauvegarder_config()
    elif cle == "duree_max_s":
        _core.CONFIG["demo_duree_max_s"] = int(max(10, min(600, float(valeur or 90))))
        _core.sauvegarder_config()
    elif cle == "ouvrir":
        r = ouvrir_dossier()
        return {**etat(), "message": r["message"]}
    return etat()


def enregistrer(core):
    global _core
    _core = core
    core.CONFIG.setdefault("demo_duree_max_s", 90)
    # 5.11 : la démo devient « épique » (une seule fois : les anciens réglages par défaut sont remplacés,
    # tes textes à toi sont gardés)
    if not core.CONFIG.get("demo_v511"):
        core.CONFIG["demo_v511"] = True
        if isinstance(core.CONFIG.get("demo_scenes"), list):
            core.CONFIG["demo_scenes"] = ["epique"]
        anciens = {"demo_intro": "Bonjour, je suis HAPPY, un assistant vocal qui tourne directement sur un ordinateur. "
                                 "Voici un aperçu de ce que je sais faire.",
                   "demo_conclusion": "Voilà pour cette démonstration. Merci de votre attention.",
                   "demo_accroche": "Mon assistant IA fait tout à ma place", "demo_fin": "Abonne-toi pour la suite"}
        for cle, ancien in anciens.items():
            if core.CONFIG.get(cle) == ancien:
                del core.CONFIG[cle]
        try:
            core.sauvegarder_config()
        except Exception:
            pass
    if isinstance(getattr(core, "MODULES", None), list):
        core.MODULES.append(sys.modules[__name__])
