"""H.A.P.P.Y. — « Filme mon écran » : l'écran filmé en vidéo, avec le micro, tant que tu le veux.

    « Filme mon écran », « record-moi ça »          l'écran principal, 30 images par seconde, et ce que le micro entend
    « Filme mon écran sans le son »                 l'image seule
    « Arrête de filmer », « coupez »                le MP4 est prêt dans Téléchargements ; « montre la vidéo » l'ouvre

Tout reste sur ce PC : rien n'est envoyé. Ça ne démarre que si tu le demandes, depuis le PC ; un point rouge reste à l'écran tant que ça
filme (un clic l'arrête), et ça s'arrête tout seul au bout de MAX_S. C'est ffmpeg qui filme, avec la carte graphique quand elle sait encoder :
l'écran ne ralentit pas. L'image est écrite en .mkv (lisible même après une coupure), puis réunie au son, sans la refaire, dans un .mp4."""
import atexit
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

import happy_film

_core = None
IPS, LARGEUR_MAX = 30, 1920
MAX_S = 15 * 60
PLACE_MIN = 1_000_000_000                               # octets libres : sinon la vidéo s'arrêterait en plein milieu
RECENTE_S = 15 * 60                                     # « montre la vidéo » parle de la dernière filmée pendant ce temps
CODEURS = {"h264_nvenc": ["-preset", "p3", "-cq", "23", "-b:v", "0"], "h264_qsv": ["-global_quality", "23"],
           "h264_amf": ["-quality", "speed", "-rc", "cqp", "-qp_i", "22", "-qp_p", "24"], "libx264": ["-preset", "ultrafast", "-crf", "23"]}
_verrou = threading.RLock()
_film = None                                            # le tournage en cours
_derniere = {"chemin": "", "t": 0.0}
_codeur = ""


def _options() -> dict:
    # sous Windows : pas de fenêtre noire, et le reste du PC passe avant
    return {"creationflags": subprocess.CREATE_NO_WINDOW | subprocess.BELOW_NORMAL_PRIORITY_CLASS} if sys.platform == "win32" else {}


def codeur(ff: str) -> str:
    """Le premier encodeur qui marche vraiment ici : la carte graphique (NVIDIA, Intel, AMD), sinon le processeur. Cherché une seule fois."""
    global _codeur
    if not _codeur:
        for nom in list(CODEURS)[:-1]:
            try:
                r = subprocess.run([ff, "-loglevel", "error", "-f", "lavfi", "-i", "color=black:s=1280x720:r=30", "-frames:v", "4", "-c:v", nom, *CODEURS[nom], "-f", "null", "-"],
                                   stdin=subprocess.DEVNULL, capture_output=True, timeout=5, **_options())
                if r.returncode == 0:
                    _codeur = nom
                    break
            except (OSError, subprocess.SubprocessError):
                pass
        _codeur = _codeur or "libx264"
        _core.logger.info("Vidéo de l'écran : encodeur %s.", _codeur)
    return _codeur


def _sources() -> list:
    """Les façons de lire l'écran principal, la plus légère d'abord : [(arguments d'entrée, filtre avant la mise à la taille)]."""
    if sys.platform == "win32":
        taille = []
        try:
            from PIL import ImageGrab
            l, h = ImageGrab.grab().size                 # l'écran principal seul, en vrais pixels
            taille = ["-offset_x", "0", "-offset_y", "0", "-video_size", f"{l}x{h}"]
        except Exception:
            _core.logger.warning("Vidéo de l'écran : taille de l'écran inconnue, tous les écrans seront filmés.", exc_info=True)
        return [(["-f", "lavfi", "-i", f"ddagrab=output_idx=0:framerate={IPS}"], "hwdownload,format=bgra,"),      # la copie de la carte graphique
                (["-f", "gdigrab", "-framerate", str(IPS), "-draw_mouse", "1", *taille, "-i", "desktop"], "")]
    if os.environ.get("DISPLAY"):
        return [(["-f", "x11grab", "-framerate", str(IPS), "-i", os.environ["DISPLAY"]], "")]
    return []


class Micro:
    """Le micro écrit dans un .wav. Une deuxième écoute, à côté de celle de HAPPY : il t'entend toujours lui dire d'arrêter."""
    def __init__(self, chemin: str):
        self.chemin, self.debut, self._stop, self.ok = chemin, 0.0, threading.Event(), False
        self._pret = threading.Event()
        self._fil = threading.Thread(target=self._ecrire, daemon=True, name="happy-filmer-micro")
        self._fil.start()
        self._pret.wait(4)

    def _ecrire(self):
        audio = flux = None
        try:
            module = _core.sr.Microphone.get_pyaudio()
            audio = module.PyAudio()
            index = _core.CONFIG.get("micro_index")
            choisi = index if isinstance(index, int) and not isinstance(index, bool) and index >= 0 else None
            for i in ([choisi, None] if choisi is not None else [None]):
                try:
                    infos = audio.get_device_info_by_index(i) if i is not None else audio.get_default_input_device_info()
                    cadence = int(infos.get("defaultSampleRate") or 44100)
                    flux = audio.open(format=module.paInt16, channels=1, rate=cadence, input=True, input_device_index=i, frames_per_buffer=1024)
                    break
                except Exception:
                    _core.logger.warning("Vidéo de l'écran : micro %s impossible.", "par défaut" if i is None else i)
            if flux is None:
                return
            with wave.open(self.chemin, "wb") as w:
                w.setnchannels(1)
                w.setsampwidth(2)
                w.setframerate(cadence)
                while not self._stop.is_set():
                    son = flux.read(1024, exception_on_overflow=False)
                    if not self.debut:
                        self.debut = time.time() - 1024 / cadence
                        self.ok = True
                        self._pret.set()
                    w.writeframesraw(son)
        except Exception:
            _core.logger.warning("Vidéo de l'écran : le micro s'est arrêté.", exc_info=True)
        finally:
            self._pret.set()
            for fermer in (getattr(flux, "close", None), getattr(audio, "terminate", None)):
                try:
                    if fermer:
                        fermer()
                except Exception:
                    pass

    def arreter(self):
        self._stop.set()
        self._fil.join(timeout=3)


def _duree(ff: str, chemin: str) -> float:
    try:
        r = subprocess.run([ff, "-hide_banner", "-i", chemin], stdin=subprocess.DEVNULL, capture_output=True, timeout=20, **_options())
        m = re.search(rb"Duration: (\d+):(\d+):([\d.]+)", r.stderr)
        return int(m[1]) * 3600 + int(m[2]) * 60 + float(m[3]) if m else 0.0
    except (OSError, subprocess.SubprocessError):
        return 0.0


class Film:
    def __init__(self, ff: str, son: bool):
        self.ff, self.tmp, self.proc, self.debut, self.fini = ff, tempfile.mkdtemp(prefix="happy_ecran_"), None, 0.0, threading.Event()
        self.brut = os.path.join(self.tmp, "ecran.mkv")
        self._journal = os.path.join(self.tmp, "ffmpeg.txt")
        self.micro = Micro(os.path.join(self.tmp, "micro.wav")) if son else None      # avant l'image : ce qui dépasse sera coupé au montage
        try:
            if not self._demarrer():
                raise RuntimeError
        except BaseException:
            self._tuer()
            if self.micro:
                self.micro.arreter()
            shutil.rmtree(self.tmp, ignore_errors=True)
            raise
        self.son = bool(self.micro and self.micro.ok)

    def _demarrer(self) -> bool:
        nom = codeur(self.ff)
        essais = [(s, nom) for s in _sources()] + ([(s, "libx264") for s in _sources()[-1:]] if nom != "libx264" else [])
        for (entree, avant), c in essais:
            format_ = "nv12" if c == "h264_qsv" else "yuv420p"
            filtre = f"{avant}scale='trunc(min({LARGEUR_MAX},iw)/2)*2':-2,format={format_}"
            with open(self._journal, "wb") as journal:
                self.proc = subprocess.Popen([self.ff, "-y", "-loglevel", "error", *entree, "-t", str(MAX_S + 10), "-vf", filtre, "-c:v", c, *CODEURS[c], "-g", str(IPS * 2),
                                              "-cluster_time_limit", "400", "-flush_packets", "1", self.brut], stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=journal, **_options())
            depart = time.time()
            while time.time() - depart < 6 and self.proc.poll() is None:      # ça tourne vraiment ? (le fichier grossit)
                if os.path.isfile(self.brut) and os.path.getsize(self.brut) > 2000:
                    self.debut = depart
                    return True
                time.sleep(0.05)
            self._tuer()
            with open(self._journal, "rb") as f:
                _core.logger.warning("Vidéo de l'écran : %s avec %s refusé : %s", entree[1], c, f.read().decode("utf-8", "replace")[-300:])
        return False

    def _tuer(self):
        if self.proc is not None and self.proc.poll() is None:
            self.proc.kill()
            self.proc.wait(timeout=5)

    def couper(self) -> float:
        """Arrête l'image et le son ; rend l'heure de la dernière image."""
        fin = time.time()
        try:
            self.proc.stdin.write(b"q")                 # arrêt propre : ffmpeg termine le fichier
            self.proc.stdin.flush()
            self.proc.wait(timeout=10)
        except (OSError, ValueError, subprocess.SubprocessError):
            self._tuer()
        if self.micro:
            self.micro.arreter()
        return fin

    def monter(self, fin: float, sortie: str):
        """L'image et le son réunis, calés l'un sur l'autre : l'image s'est arrêtée à `fin`, elle a donc commencé « sa durée » plus tôt."""
        duree = _duree(self.ff, self.brut)
        partiel = sortie[:-4] + ".partiel.mp4"
        cmd = [self.ff, "-y", "-loglevel", "error", "-i", self.brut]
        if self.son and duree:
            ecart = self.micro.debut - (fin - duree)     # > 0 : le micro a commencé après l'image
            cmd += (["-itsoffset", f"{ecart:.3f}"] if ecart > 0 else ["-ss", f"{-ecart:.3f}"]) + ["-i", self.micro.chemin, "-map", "0:v", "-map", "1:a", "-c:a", "aac", "-b:a", "160k", "-t", f"{duree:.3f}"]
        r = subprocess.run([*cmd, "-c:v", "copy", "-movflags", "+faststart", partiel], stdin=subprocess.DEVNULL, capture_output=True, timeout=600, **_options())
        if r.returncode or not os.path.isfile(partiel) or os.path.getsize(partiel) < 1000:
            if os.path.exists(partiel):
                os.remove(partiel)
            raise RuntimeError("montage : " + r.stderr.decode("utf-8", "replace").strip()[-200:])
        os.replace(partiel, sortie)
        return duree


def en_cours() -> bool:
    return _film is not None


def _signaler(f, actif: bool = True):
    _core.evenement_interface("filme", actif=actif, depuis=round(time.time() - f.debut, 1), son=f.son)


def _veiller(f):
    """Le point rouge des pages est entretenu (une page rouverte le retrouve), et un tournage oublié s'arrête."""
    while not f.fini.wait(2):
        if f.proc.poll() is not None or time.time() - f.debut > MAX_S or shutil.disk_usage(f.tmp).free < PLACE_MIN / 4:
            message = arreter()
            if message:
                _core.notifier("🎬 Le tournage s'est arrêté tout seul. " + message)
            return
        _signaler(f)


def _parler_duree(s: float) -> str:
    m, s = divmod(int(round(s)), 60)
    return " ".join(x for x in (f"{m} minute{'s' if m > 1 else ''}" if m else "", f"{s} seconde{'s' if s > 1 else ''}" if s or not m else "") if x)


def lancer(son: bool = True) -> str:
    global _film
    with _verrou:
        if _film:
            return "Je filme déjà. Dis « arrête de filmer » quand tu as fini."
        ff = happy_film.montage.trouver_ffmpeg()
        if not ff:
            return "Pour filmer l'écran, il me manque ffmpeg : relance l'installation de HAPPY pour l'ajouter."
        if min(shutil.disk_usage(d).free for d in (tempfile.gettempdir(), happy_film._dossier())) < PLACE_MIN:
            return "Il reste moins d'un gigaoctet sur ton disque : fais un peu de place, puis redemande-moi."
        try:
            _film = f = Film(ff, son)
        except Exception:
            _core.logger.exception("Vidéo de l'écran impossible.")
            return "Je n'arrive pas à filmer l'écran. Le détail est dans le journal de HAPPY."
        _signaler(f)
        threading.Thread(target=_veiller, args=(f,), daemon=True, name="happy-filmer").start()
        return "Ça tourne !" if f.son or not son else "Ça tourne ! Le micro ne répond pas : la vidéo sera sans le son."


def arreter() -> str:
    global _film
    with _verrou:
        f, _film = _film, None
        if not f:
            return ""
        f.fini.set()
        fin = f.couper()
        _signaler(f, False)
        sortie = os.path.join(happy_film._dossier(), time.strftime("HAPPY_ecran_%Y-%m-%d_%Hh%Mm%S.mp4", time.localtime(f.debut)))
        try:
            duree = f.monter(fin, sortie)
        except Exception:
            _core.logger.exception("Vidéo de l'écran : montage impossible.")
            if os.path.isfile(f.brut) and os.path.getsize(f.brut) > 2000:      # l'image, elle, est sauvée
                sortie = sortie[:-4] + ".mkv"
                shutil.move(f.brut, sortie)
                _derniere.update(chemin=sortie, t=time.time())
                shutil.rmtree(f.tmp, ignore_errors=True)
                return f"Coupez ! Le son n'a pas pu être ajouté, mais l'image est dans Téléchargements : {os.path.basename(sortie)}."
            shutil.rmtree(f.tmp, ignore_errors=True)
            return "La vidéo n'a pas pu être enregistrée. Redemande-moi de filmer."
        shutil.rmtree(f.tmp, ignore_errors=True)
        _derniere.update(chemin=sortie, t=time.time())
        return f"Coupez ! La vidéo de {_parler_duree(duree)} est dans Téléchargements. Dis « montre la vidéo » pour la voir."


def montrer() -> str:
    if not os.path.isfile(_derniere["chemin"]):
        return "La vidéo n'est plus dans Téléchargements."
    import happy_os
    happy_os.ouvrir(_derniere["chemin"])
    return "Voici la vidéo."


# ============================================================ à la voix
def _n(t: str) -> str:
    t = "".join(c for c in unicodedata.normalize("NFD", (t or "").lower().replace("’", "'")) if unicodedata.category(c) != "Mn")
    t = re.sub(r"\s+", " ", re.sub(r"[-,.!?…:;]", " ", t)).strip()
    return re.sub(r"^(?:(?:dis|hey|ok|allez|vas y) )*(?:(?:happy|jarvis) )?(?:(?:vas y|allez|est ce que) )?(?:(?:tu peux|peux tu|tu pourrais) )?|(?: s'il te plait| stp| happy| maintenant)+$", "", t)


_FILMER = r"(?:filmer?|enregistrer?|recorde?r?|rec|capturer?)"
_ECRAN = r"(?:(?:mon|l'|ton|cet|tout l'|tout mon) ?ecran|ce qu'il y a a l'ecran|ce qui se passe a l'ecran|ce que je fais)"
_SANS = r"(?P<muet> sans (?:le |mon |du )?(?:son|micro))?"
_RE_LANCER = re.compile(rf"^(?:(?:me |moi )?{_FILMER}(?: moi)? {_ECRAN}(?: en video)?|(?:me )?(?:filmer?|recorde?r?|rec)(?: moi)? (?:ca|cela|tout ca)|(?:me )?filmer?(?: moi)?|recorde?r? moi"
                        rf"|(?:commence|demarre|lance|mets toi) (?:a |de |le |l'|un )?(?:filmer|enregistrer {_ECRAN}|record(?:ing)?|tournage|enregistrement (?:de |d')?(?:{_ECRAN}|video))|fais une video de {_ECRAN})(?: avec (?:le |mon )?(?:son|micro))?{_SANS}$")
_RE_ARRETER = re.compile(r"^(?:(?:arrete|stop(?:pe)?|coupe|termine|finis)(?:r)?(?: moi)? (?:de |d'|le |la |l'|ton |ta )?(?:filmer|film|video|enregistrer|enregistrement(?: (?:video|de l'ecran|de mon ecran))?|recorder|record(?:ing)?|tournage)|coupez|c'est dans la boite|(?:c'est bon )?(?:arrete|stop) (?:la|le) (?:video|record)|ne filme plus)$")
_RE_MONTRER = re.compile(r"^(?:montre|ouvre|affiche|lis|lance|fais voir|joue)(?: moi)? (?:la|ma|cette) (?:derniere )?video(?: que tu as filmee| de (?:mon |l')ecran)?$")


# À la voix, « filme-moi l'écran » s'entend « filmé, moi les grands », « film mode écran », « file mon écran »… Seulement pour un ordre court qui
# commence par le verbe : « j'ai filmé les grands » n'en est pas un.
_ENTENDU = re.compile(r"^(?P<verbe>film(?:e|er|es|ez|ee|ant|ement)?|file[rz]?|fil|finement) (?P<reste>(?:(?:moi|moa|mois|mode|mon|mes|l'|la|le|les|des) ?){1,3}(?:ecrans?|ecramps?|crans?|grands?))(?P<fin>.*)$")


def _oreille(n: str) -> str:
    n = re.sub(r"\b(\w+)(?: \1\b)+", r"\1", n)                 # « filmé, filmé, filmé » : le verbe répété d'une voix qui insiste
    n = re.sub(r"^rec+ou?r[dst]*e? ?moi[sx]?(?= )", "record moi", n)   # « record-moi ça » s'écrit aussi « recours-moi ça »
    m = _ENTENDU.match(n)
    return "filme mon ecran" + m["fin"] if m else n


def traiter_reflexe(t: str, original: str = ""):
    n = _oreille(_n(original or t))
    if _film and _RE_ARRETER.match(n):
        return arreter()
    if n in ("arrete de filmer", "ne filme plus"):
        return "Je ne suis pas en train de filmer."
    m = _RE_LANCER.match(n)
    if m:
        if getattr(_core._local_lecteur, "distant", False):
            return "Filmer l'écran se demande sur le PC, à la voix ou au clavier."
        return lancer(not m["muet"])
    if _derniere["chemin"] and time.time() - _derniere["t"] < RECENTE_S and _RE_MONTRER.match(n):
        return montrer()
    return None


def enregistrer(core):
    global _core
    _core = core
    core.MODULES.append(sys.modules[__name__])
    atexit.register(arreter)                             # HAPPY fermé pendant un tournage : la vidéo est gardée, et rien ne filme plus
