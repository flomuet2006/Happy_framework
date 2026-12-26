"""
H.A.P.P.Y. 6.0 -- LE BAC À SABLE PYTHON (calculer, analyser, convertir, tracer)
==================================================================================
L'IA peut écrire un petit programme Python et le faire tourner pour : faire un calcul exact, analyser un CSV / Excel
de ton dossier de travail, tracer un graphique, convertir un fichier, vérifier un résultat. Comme moi quand je code.

Isolation (ce n'est PAS une machine virtuelle ; deux couches) :
    * un PROCESSUS SÉPARÉ (HAPPY lui-même relancé avec --jarvis-bac-a-sable), tué au bout de 30 s ;
    * sous Windows, un OBJET JOB appliqué par le noyau : aucun programme ne peut être lancé depuis le bac à sable,
      mémoire limitée à 1,5 Go, arrêt forcé si HAPPY se ferme ;
    * des CROCHETS D'AUDIT Python (sys.addaudithook, impossibles à retirer une fois posés) qui REFUSENT :
      le réseau, le lancement de programmes ou de commandes, le registre Windows, le chargement de bibliothèques
      système (ctypes) ou compilées inconnues, et toute écriture / suppression / renommage HORS du dossier de travail ;
    * SQLite et lxml, qui ouvrent leurs fichiers sans prévenir Python, sont bridés à part (_brider_sqlite, _brider_lxml) ;
    * en lecture : seulement le dossier de travail et les bibliothèques de Python ;
    * sortie limitée (20 000 caractères), fichiers créés listés.
Le dossier de travail : Documents › HAPPY › Travail (tu y déposes tes fichiers, HAPPY y range les siens).
"""
import json
import os
import subprocess
import sys
import tempfile
import time

DELAI_S = 30
SORTIE_MAX = 20000
# Limite aussi la mémoire réellement occupée par stdout/stderr : tronquer seulement
# le résultat final ne protège pas contre un programme qui imprime en boucle.
SORTIE_TRONQUEE = "\n[HAPPY] Sortie tronquée : limite de 20 000 caractères atteinte.\n"
_core = None


class _SortieBornee:
    """Flux texte en mémoire dont la taille est plafonnée pendant l'écriture."""
    def __init__(self, limite: int):
        import io
        self._buffer = io.StringIO()
        self._limite = max(0, int(limite))
        self._taille = 0
        self.tronquee = False

    def write(self, texte):
        texte = str(texte)
        restant = self._limite - self._taille
        if restant > 0:
            morceau = texte[:restant]
            self._buffer.write(morceau)
            self._taille += len(morceau)
        if len(texte) > max(0, restant):
            self.tronquee = True
        return len(texte)

    def getvalue(self):
        valeur = self._buffer.getvalue()
        return valeur + (SORTIE_TRONQUEE if self.tronquee else "")

    def flush(self):
        self._buffer.flush()

    def isatty(self):
        return False



def dossier_travail() -> str:
    d = (_core.CONFIG.get("dossier_travail") if _core else None) or os.path.join(__import__("happy_chemins").dossier_documents(), "Travail")
    os.makedirs(d, exist_ok=True)
    return d


# ---------------------------------------------------------------- le code qui tourne DANS le processus isolé
INTERDITS = ("socket.", "subprocess.", "os.system", "os.exec", "os.posix_spawn", "os.spawn", "os.startfile", "os.fork",
             "os.kill", "os.putenv", "os.unsetenv", "ctypes.", "winreg.", "_winapi.", "msvcrt.", "webbrowser.",
             "urllib.Request", "http.client.", "ftplib.", "smtplib.", "telnetlib.", "imaplib.", "poplib.", "nntplib.",
             "sys.remote_exec", "pty.", "resource.setrlimit", "sqlite3.enable_load_extension", "sqlite3.load_extension")
ECRITURE = ("os.remove", "os.unlink", "os.rmdir", "os.rename", "os.replace", "os.mkdir", "os.chmod", "os.chown",
            "os.link", "os.symlink", "os.truncate", "shutil.rmtree", "shutil.move", "shutil.copyfile", "os.utime",
            "os.setxattr", "os.removexattr", "os.chflags", "os.lchmod", "os.lchflags")
INSPECTION = ("gc.get_objects", "gc.get_referrers", "gc.get_referents", "sys._current_frames", "sys.setprofile",
              "sys.settrace", "code.__new__")
# modules internes capables de lancer un programme SANS événement d'audit : rendus inimportables
INTERNES = ("_posixsubprocess", "_winapi", "winreg", "_winreg", "msvcrt", "_pyrepl")
# Bibliothèques compilées permises. Les autres (pywin32, psutil, OpenCV…) agissent sur le PC sans prévenir Python.
COMPILEES = ("numpy", "pandas", "matplotlib", "PIL", "lxml", "kiwisolver", "contourpy", "scipy", "sklearn", "statsmodels",
             "sympy", "gmpy2", "charset_normalizer", "yaml", "ujson", "orjson", "regex", "mpl_toolkits", "fontTools", "bottleneck", "numexpr")
COMPILEES_NON = ("_ctypes", "_gdbm", "_dbm", "readline", "_curses", "_posixshmem", "_testcapi", "_testinternalcapi", "_tkinter")


def _chemins_prives():
    """Une copie de os.path que le programme ne peut pas trafiquer (« os.path.realpath = … », « builtins.any = … »)."""
    import builtins
    import importlib.util
    from types import SimpleNamespace
    nom = os.path.__name__
    espace = {"__name__": "_chemins_happy", "__builtins__": dict(vars(builtins))}
    exec(importlib.util.find_spec(nom).loader.get_code(nom), espace)
    espace["os"] = SimpleNamespace(**vars(os))
    generique = espace.get("genericpath")
    if generique is not None:
        espace["genericpath"] = SimpleNamespace(**vars(generique))
    return espace["realpath"], espace["normcase"]


def _garde(dossier: str, lecture: tuple):
    """Le contrôle posé sur Python. Tout ce dont il se sert est figé dans ses valeurs par défaut : le programme ne peut
    ni le remplacer, ni changer ce qu'il appelle ; ses variables sont effacées avant chaque refus (elles seraient visibles
    dans l'erreur)."""
    try:
        reel, casse = _chemins_prives()
    except Exception:                                              # source de os.path introuvable : le contrôle reste, copie en moins
        reel, casse = os.path.realpath, os.path.normcase
    dossier, lecture = casse(dossier), tuple(casse(p) for p in lecture)

    def dedans(chemin, racines, _reel=reel, _sep=os.sep, _type=type, _str=str, _octets=bytes, _entier=int,
               _decoder=os.fsdecode, _casse=casse, _toutes=Exception):
        if _type(chemin) is _entier:
            return True                                            # descripteur déjà ouvert
        if _type(chemin) is _octets:
            chemin = chemin.decode("utf-8", "surrogateescape")
        if _type(chemin) is not _str:
            return False
        try:
            c = _casse(_reel(chemin))
        except _toutes:
            return False
        for r in racines:
            if c == r or c.startswith(r if r.endswith(_sep) else r + _sep):
                return True
        return False

    def base_attachee(action, a, b, base, declencheur, _dedans=dedans, _racine=(dossier,)):
        # 24 = ATTACH (« VACUUM INTO » passe aussi par là), 31 = fonction, 19 = PRAGMA. 0 = permis, 1 = refusé
        if action == 24:
            return 0 if a == "" or (a and not a.startswith("file:") and _dedans(a, _racine)) else 1
        if action == 31 and b == "load_extension" or action == 19 and a and a.lower().endswith("_store_directory"):
            return 1
        return 0

    def controle(evenement, args, _dedans=dedans, _base=base_attachee, _dossier=(dossier,), _lecture=lecture, _interdits=INTERDITS,
                 _ecriture=ECRITURE, _inspection=INSPECTION, _internes=INTERNES, _compilees=COMPILEES, _standard=frozenset(sys.stdlib_module_names),
                 _non=COMPILEES_NON, _sql=dict(_METHODES_SQL), _sep=os.sep, _est_dossier=_est_dossier_prive(), _fspath=os.fspath,
                 _isinstance=isinstance, _len=len, _str=str, _octets=bytes, _entier=int, _Chemin=os.PathLike, _Refus=PermissionError, _Absente=ImportError,
                 _ecrire=os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_APPEND | os.O_TRUNC, _toutes=Exception):
        motif = ""
        if evenement == "object.__getattr__":
            return
        if evenement == "import":
            nom = args[0] if _isinstance(args[0], _str) else ""
            fichier = args[1] if _len(args) > 1 else None
            tete = nom.split(".")[0]
            if tete in _internes:
                motif = f"Bac à sable : le module « {nom} » est interdit."
            elif fichier is not None:                              # bibliothèque compilée : du code que Python ne surveille pas
                f = _str(fichier)
                feuille = f.replace("/", _sep).rsplit(_sep, 1)[-1].split(".")[0]
                connue = (tete in _compilees and (_sep + tete + _sep) in f) or (tete in _standard and tete not in _non and feuille == tete)
                if not connue or _dedans(f, _dossier) or not _dedans(f, _lecture):
                    motif = f"Bac à sable : la bibliothèque compilée « {nom} » est interdite."
        elif evenement == "open":
            chemin = args[0] if args else None
            mode = args[1] if _len(args) > 1 else None
            drapeaux = args[2] if _len(args) > 2 else 0
            ecrit = _isinstance(mode, _str) and ("w" in mode or "a" in mode or "x" in mode or "+" in mode) or ((drapeaux or 0) & _ecrire) != 0
            if not _dedans(chemin, _dossier):
                if ecrit:
                    motif = "Bac à sable : écriture permise seulement dans le dossier de travail."
                elif not _dedans(chemin, _lecture) or (mode is None and _est_dossier(chemin)):
                    motif = "Bac à sable : lecture permise seulement dans le dossier de travail."
        elif evenement in ("os.listdir", "os.scandir", "os.walk", "os.fwalk"):
            if args and args[0] is not None and not _dedans(args[0], _lecture):
                motif = "Bac à sable : liste permise seulement dans le dossier de travail."
        elif evenement == "sqlite3.connect":
            base = args[0]
            if _isinstance(base, _Chemin):
                try:
                    base = _fspath(base)
                except _toutes:
                    base = None
            if base not in (":memory:", "", b":memory:", b"") and ((_isinstance(base, _str) and base.startswith("file:"))
                                                                    or (_isinstance(base, _octets) and base.startswith(b"file:"))
                                                                    or not _dedans(base, _dossier)):
                motif = "Bac à sable : base de données permise seulement dans le dossier de travail."
        elif evenement == "happy.sql":                             # une requête va partir : la base reçoit son contrôle, puis l'appel est rendu
            objet, nom, boite = args
            genre = _sql["Cursor"] if _isinstance(objet, _sql["Cursor"]) else _sql["Connection"]
            _sql["autoriser"](objet.connection if genre is _sql["Cursor"] else objet, _base)
            boite.append(_sql[genre.__name__ + "." + nom].__get__(objet))
        elif evenement == "object.__setattr__":
            if args and (args[0] is _dedans or args[0] is _base):
                motif = "Bac à sable : contrôle protégé."
        elif evenement.startswith(_inspection):
            motif = f"Bac à sable : « {evenement} » est interdit."
        elif evenement.startswith(_interdits):
            motif = f"Bac à sable : « {evenement} » est interdit (pas de réseau, de programme, de système)."
        elif evenement.startswith(_ecriture):
            for a in args:
                if _isinstance(a, (_str, _octets, _Chemin)) and not _dedans(a, _dossier):
                    motif = "Bac à sable : modification permise seulement dans le dossier de travail."
        if motif:
            refus = (_Absente if "compilée" in motif else _Refus)(motif)
            del (_dedans, _base, _sql, _est_dossier, _fspath, _lecture, _dossier, args)
            raise refus
    return controle


def _est_dossier_prive():
    lire, erreurs, dossier, masque = os.stat, (OSError, ValueError, TypeError), 0o040000, 0o170000

    def est_dossier(chemin, _lire=lire, _erreurs=erreurs, _dossier=dossier, _masque=masque):
        try:
            return _lire(chemin).st_mode & _masque == _dossier
        except _erreurs:
            return False
    return est_dossier


_METHODES_SQL = {}                 # les vraies méthodes de SQLite, gardées par le contrôle et retirées au programme


def _brider_sqlite():
    """SQLite écrit ses fichiers sans passer par Python : chaque base ouverte reçoit un contrôle que le programme ne peut
    pas retirer (les méthodes qui le permettraient lui sont enlevées)."""
    import gc
    try:
        import sqlite3

        def relais(nom):
            def requete(self, *args, **kwargs):
                boite = []
                sys.audit("happy.sql", self, nom, boite)
                return boite[0](*args, **kwargs)
            requete.__name__ = nom
            return requete
        for genre in (sqlite3.Connection, sqlite3.Cursor):
            methodes = gc.get_referents(genre.__dict__)[0]
            _METHODES_SQL[genre.__name__] = genre
            for nom in ("execute", "executemany", "executescript"):
                _METHODES_SQL[f"{genre.__name__}.{nom}"] = methodes[nom]
                methodes[nom] = relais(nom)
        methodes = gc.get_referents(sqlite3.Connection.__dict__)[0]
        _METHODES_SQL["autoriser"] = methodes["set_authorizer"]
        for nom in ("set_authorizer", "enable_load_extension", "load_extension", "setconfig"):
            methodes.pop(nom, None)
        getattr(sys, "_clear_internal_caches", getattr(sys, "_clear_type_cache", lambda: None))()
        if hasattr(sqlite3.Connection, "set_authorizer") or sqlite3.Cursor.execute is _METHODES_SQL["Cursor.execute"]:
            raise RuntimeError
    except Exception:
        _METHODES_SQL.clear()
        sys.modules["sqlite3"] = sys.modules["_sqlite3"] = None


def _brider_lxml():
    """lxml ouvre ses fichiers en C, sans prévenir Python : les fonctions qui prennent un chemin passent par open()."""
    import gc
    import io
    try:
        import lxml.etree as E
    except Exception:
        return
    try:
        vrai_xmlfile, vrai_htmlfile, vrai_parse, vrai_xslt = E.xmlfile, E.htmlfile, E.parse, E.XSLT

        def chemin(x):
            return isinstance(x, (str, bytes, os.PathLike))

        def poser(cible, octets):
            if chemin(cible):
                with open(cible, "wb") as f:
                    f.write(octets)
            else:
                cible.write(octets)

        def write(self, file, *, encoding=None, method="xml", pretty_print=False, xml_declaration=None, with_tail=True, standalone=None,
                  doctype=None, compression=0, **suite):
            if compression:
                suite.pop("docstring", None)
            poser(file, E.tostring(self, encoding=encoding or "ASCII", method=method, pretty_print=pretty_print, xml_declaration=xml_declaration,
                                   with_tail=with_tail, standalone=standalone, doctype=doctype, **suite) if not method.startswith("c14n")
                  else E.tostring(self, method=method, **suite))

        def write_c14n(self, file, *, exclusive=False, with_comments=True, compression=0, inclusive_ns_prefixes=None):
            poser(file, E.tostring(self, method="c14n", exclusive=exclusive, with_comments=with_comments, inclusive_ns_prefixes=inclusive_ns_prefixes))

        def fabrique(vrai):
            def ouvrir(output_file, encoding=None, compression=None, close=False, buffered=True):
                if chemin(output_file):
                    output_file, close = open(output_file, "wb"), True
                return vrai(output_file, encoding, compression, close, buffered)
            return ouvrir

        def parse(source, parser=None, *, base_url=None):
            if chemin(source):
                with open(source, "rb") as f:
                    source = io.BytesIO(f.read())
            return vrai_parse(source, parser, base_url=base_url)

        droits = E.XSLTAccessControl(read_file=False, write_file=False, create_dir=False, read_network=False, write_network=False)

        def XSLT(xslt_input, extensions=None, regexp=True, access_control=None):
            return vrai_xslt(xslt_input, extensions=extensions, regexp=regexp, access_control=droits)

        def xslt(self, _xslt, extensions=None, access_control=None, **kw):
            return XSLT(_xslt, extensions=extensions)(self, **kw)
        methodes = gc.get_referents(E._ElementTree.__dict__)[0]
        methodes.update(write=write, write_c14n=write_c14n, xslt=xslt)
        nouveaux = {id(vrai_xmlfile): fabrique(vrai_xmlfile), id(vrai_htmlfile): fabrique(vrai_htmlfile), id(vrai_parse): parse, id(vrai_xslt): XSLT}
        for m in list(sys.modules.values()):                  # aussi chez ceux qui les ont déjà importées (openpyxl…)
            for nom in ("xmlfile", "htmlfile", "parse", "XSLT"):
                v = vars(m).get(nom) if hasattr(m, "__dict__") else None
                if id(v) in nouveaux:
                    setattr(m, nom, nouveaux[id(v)])
        getattr(sys, "_clear_internal_caches", getattr(sys, "_clear_type_cache", lambda: None))()
        if E._ElementTree.write is not write:
            raise RuntimeError
    except Exception:
        for nom in [n for n in sys.modules if n.split(".")[0] == "lxml"]:
            sys.modules[nom] = None


def _interieur(code: str, dossier: str) -> dict:
    """Pose les crochets d'audit, puis exécute `code`. Appelé dans le processus enfant UNIQUEMENT."""
    import builtins
    import traceback
    dossier = os.path.realpath(dossier)
    lecture = {dossier}
    for p in [sys.prefix, sys.base_prefix, getattr(sys, "_MEIPASS", ""), os.path.dirname(os.__file__)] + list(sys.path):
        if p and os.path.isdir(p):
            lecture.add(os.path.realpath(p))
    lecture = tuple(sorted(lecture))

    os.environ["MPLBACKEND"] = "Agg"
    os.environ["MPLCONFIGDIR"] = os.path.join(dossier, ".matplotlib")
    os.chdir(dossier)
    avant = set(os.listdir(dossier))
    sortie = _SortieBornee(SORTIE_MAX)
    # ce que les bibliothèques écrivent en se chargeant (« Matplotlib is building the font cache… ») n'est pas ton résultat
    sys.stdout = sys.stderr = _SortieBornee(SORTIE_MAX)
    # bibliothèques courantes pré-chargées AVANT les crochets (elles lisent des fichiers à l'import)
    for m in ("json", "csv", "math", "statistics", "datetime", "re", "collections", "itertools", "fractions", "decimal", "random"):
        __import__(m)
    for m in ("numpy", "pandas", "matplotlib", "matplotlib.pyplot", "lxml.etree", "openpyxl", "docx"):
        try:
            __import__(m)
        except Exception:
            pass
    # retire les accès directs aux fonctions de lancement de processus (déjà chargées par d'autres modules)
    _brider_sqlite()
    _brider_lxml()
    for nom in INTERNES:
        sys.modules[nom] = None
    for mod in ("subprocess", "multiprocessing.popen_fork", "multiprocessing.popen_spawn_posix", "multiprocessing.popen_spawn_win32"):
        m = sys.modules.get(mod)
        for attr in ("_posixsubprocess", "_fork_exec", "_winapi", "_USE_POSIX_SPAWN", "_USE_VFORK"):
            if m is not None and hasattr(m, attr):
                try:
                    setattr(m, attr, None)
                except Exception:
                    pass
    sys.stdout = sys.stderr = sortie
    sys.addaudithook(_garde(dossier, lecture))
    _METHODES_SQL.clear()
    erreur = ""
    debut = time.time()
    try:
        exec(compile(code, "<jarvis>", "exec"), {"__name__": "__main__", "__builtins__": builtins})
    except BaseException:
        lignes = traceback.format_exc().strip().splitlines()
        erreur = "\n".join([l for l in lignes if "happy_python_isole" not in l][-6:])
    sys.stdout, sys.stderr = sys.__stdout__, sys.__stderr__
    nouveaux = sorted(set(os.listdir(dossier)) - avant - {".matplotlib"})
    return {"sortie": sortie.getvalue()[:SORTIE_MAX], "erreur": erreur[:3000], "fichiers": nouveaux, "duree": round(time.time() - debut, 2)}


def point_entree():
    """Le processus enfant : lit {code, dossier} sur l'entrée standard, écrit le résultat en JSON."""
    # Octets UTF-8 des deux côtés : avec « -I », PYTHONIOENCODING est ignoré et Windows lirait en cp1252.
    donnees = json.loads(sys.stdin.buffer.read().decode("utf-8") or "{}")
    r = _interieur(str(donnees.get("code", "")), str(donnees.get("dossier", "")))
    sys.__stdout__.buffer.write(("\n<<HAPPY>>" + json.dumps(r, ensure_ascii=False)).encode("utf-8"))
    sys.__stdout__.buffer.flush()
    os._exit(0)


# ---------------------------------------------------------------- côté HAPPY
def _commande() -> list:
    if getattr(sys, "frozen", False):
        return [sys.executable, "--jarvis-bac-a-sable"]
    return [_python()[0], "-I", os.path.abspath(__file__), "--jarvis-bac-a-sable"]


def _python() -> tuple:
    """(Python à lancer, environnement en plus). Sous Windows, le python.exe d'un environnement virtuel n'est qu'un lanceur : il
    démarre le vrai Python, ce que la limite d'un seul processus interdit. On lance donc le vrai, comme multiprocessing."""
    vrai = getattr(sys, "_base_executable", "") or sys.executable
    if os.name == "nt" and not getattr(sys, "frozen", False) and os.path.normcase(vrai) != os.path.normcase(sys.executable):
        return vrai, {"__PYVENV_LAUNCHER__": sys.executable}
    return sys.executable, {}


def _job_windows():
    """Crée un Job Object Windows avec limites noyau.

    Renvoie un handle sur Windows. Lève une exception si la protection ne peut pas
    être installée : l'appelant doit alors refuser l'exécution (fail closed).
    Hors Windows, renvoie None ; cette fonction seule ne fournit PAS d'isolation
    système de fichiers/réseau sur les plateformes POSIX.
    """
    if os.name != "nt":
        return None
    import ctypes
    from ctypes import wintypes as W

    class BASIC(ctypes.Structure):
        _fields_ = [("PerProcessUserTimeLimit", ctypes.c_int64), ("PerJobUserTimeLimit", ctypes.c_int64), ("LimitFlags", W.DWORD),
                    ("MinimumWorkingSetSize", ctypes.c_size_t), ("MaximumWorkingSetSize", ctypes.c_size_t),
                    ("ActiveProcessLimit", W.DWORD), ("Affinity", ctypes.c_size_t), ("PriorityClass", W.DWORD), ("SchedulingClass", W.DWORD)]

    class IO(ctypes.Structure):
        _fields_ = [(n, ctypes.c_uint64) for n in ("R", "W", "O", "RT", "WT", "OT")]

    class ETENDU(ctypes.Structure):
        _fields_ = [("Basic", BASIC), ("Io", IO), ("ProcessMemoryLimit", ctypes.c_size_t), ("JobMemoryLimit", ctypes.c_size_t),
                    ("PeakProcessMemoryUsed", ctypes.c_size_t), ("PeakJobMemoryUsed", ctypes.c_size_t)]
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.CreateJobObjectW.restype = W.HANDLE
    job = k32.CreateJobObjectW(None, None)
    if not job:
        raise OSError(ctypes.get_last_error(), "CreateJobObjectW a échoué")
    info = ETENDU()
    info.Basic.LimitFlags = 0x8 | 0x100 | 0x2000 | 0x400      # processus actifs | mémoire | tuer à la fermeture | pas de fenêtre d'erreur
    info.Basic.ActiveProcessLimit = 1
    info.ProcessMemoryLimit = 1536 * 1024 * 1024
    if not k32.SetInformationJobObject(W.HANDLE(job), 9, ctypes.byref(info), ctypes.sizeof(info)):
        k32.CloseHandle(W.HANDLE(job))
        return None
    return job


def _dans_job(job, processus) -> bool:
    import ctypes
    from ctypes import wintypes as W
    return bool(ctypes.WinDLL("kernel32").AssignProcessToJobObject(W.HANDLE(job), W.HANDLE(int(processus._handle))))


def executer(code: str, delai: int = DELAI_S) -> dict:
    code = str(code or "")
    if not code.strip():
        return {"ok": False, "erreur": "Code vide."}
    if len(code) > 20000:
        return {"ok": False, "erreur": "Code trop long (20 000 caractères au plus)."}
    env = {k: v for k, v in os.environ.items() if k.upper() in ("PATH", "SYSTEMROOT", "TEMP", "TMP", "HOME", "USERPROFILE", "LANG", "LOCALAPPDATA")}
    env["PYTHONIOENCODING"] = "utf-8"
    env.update(_python()[1])
    job = None
    p = None
    try:
        # Sur Windows, ne jamais lancer le code utilisateur si les limites noyau
        # promises (processus enfants, mémoire, kill-on-close) ne sont pas actives.
        if os.name == "nt":
            try:
                job = _job_windows()
            except Exception as exc:
                return {"ok": False, "erreur": f"Sandbox indisponible : impossible d'activer les protections Windows ({type(exc).__name__}). Exécution refusée."}
        p = subprocess.Popen(_commande(), stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                             encoding="utf-8", errors="replace", env=env, cwd=tempfile.gettempdir(),
                             creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        if os.name == "nt":
            try:
                if not job or not _dans_job(job, p):
                    p.kill()
                    p.communicate()
                    return {"ok": False, "erreur": "Sandbox indisponible : le processus n'a pas pu être placé dans le Job Object Windows. Exécution refusée."}
            except Exception as exc:
                p.kill()
                p.communicate()
                return {"ok": False, "erreur": f"Sandbox indisponible : affectation au Job Object impossible ({type(exc).__name__}). Exécution refusée."}
        sortie, erreurs = p.communicate(json.dumps({"code": code, "dossier": dossier_travail()}), timeout=max(1, int(delai)))
    except subprocess.TimeoutExpired:
        if p is not None:
            p.kill()
            p.communicate()
        return {"ok": False, "erreur": f"Arrêté au bout de {delai} s (boucle infinie ou calcul trop long)."}
    except Exception as exc:
        if p is not None and p.poll() is None:
            p.kill()
            p.communicate()
        return {"ok": False, "erreur": f"Échec du lancement de la sandbox ({type(exc).__name__})."}
    finally:
        if job is not None:
            import ctypes
            ctypes.WinDLL("kernel32", use_last_error=True).CloseHandle(ctypes.c_void_p(job))
    brut = (sortie or "").rsplit("<<HAPPY>>", 1)
    if len(brut) != 2:
        return {"ok": False, "erreur": "Le bac à sable n'a rien renvoyé. " + (erreurs or "")[-300:]}
    r = json.loads(brut[1])
    r["ok"] = not r.get("erreur")
    return r


def executer_python(code: str) -> str:
    """Outil de l'IA."""
    r = executer(code)
    morceaux = []
    if r.get("sortie"):
        morceaux.append("Sortie :\n" + r["sortie"])
    if r.get("erreur"):
        morceaux.append("Erreur :\n" + r["erreur"])
    if r.get("fichiers"):
        morceaux.append("Fichiers créés dans le dossier de travail : " + ", ".join(r["fichiers"]))
    if not morceaux:
        morceaux.append("Exécuté, sans sortie (utilise print pour afficher un résultat).")
    return "\n".join(morceaux)


# ---------------------------------------------------------------- fichiers du dossier de travail (sans code)
EXT_TEXTE = {".txt", ".md", ".csv", ".json", ".py", ".html", ".css", ".js", ".sql", ".xml", ".yaml", ".yml", ".ini", ".log"}


def _chemin_sur(nom: str) -> str:
    d = os.path.realpath(dossier_travail())
    c = os.path.realpath(os.path.join(d, str(nom or "").strip().lstrip("/\\")))
    if not c.startswith(d + os.sep):
        raise ValueError("Seulement dans le dossier de travail.")
    return c


def lister_travail() -> str:
    d = dossier_travail()
    lignes = []
    for racine, dossiers, fichiers in os.walk(d):
        dossiers[:] = [x for x in dossiers if not x.startswith(".")]
        for f in fichiers:
            p = os.path.join(racine, f)
            lignes.append(f"- {os.path.relpath(p, d)} ({os.path.getsize(p) // 1024 or 1} Ko)")
            if len(lignes) >= 80:
                break
    return ("Dossier de travail (" + d + ") :\n" + "\n".join(lignes)) if lignes else f"Le dossier de travail est vide ({d})."


def lire_fichier_travail(nom: str) -> str:
    try:
        c = _chemin_sur(nom)
    except ValueError as e:
        return str(e)
    if not os.path.isfile(c):
        return "Fichier introuvable dans le dossier de travail."
    ext = os.path.splitext(c)[1].lower()
    if ext in EXT_TEXTE:
        with open(c, encoding="utf-8", errors="replace") as f:
            return f.read(30000)
    try:
        import happy_documents as D
        return (D.lire(c, os.path.basename(c)).get("texte") or "")[:30000] or "Document sans texte lisible."
    except Exception:
        return f"Format {ext} : lis-le avec executer_python (pandas pour .xlsx, par exemple)."


def ecrire_fichier_travail(nom: str, contenu: str) -> str:
    try:
        c = _chemin_sur(nom)
    except ValueError as e:
        return str(e)
    if os.path.splitext(c)[1].lower() not in EXT_TEXTE:
        return "Écriture directe réservée aux fichiers texte (.md, .txt, .csv, .json, .py, .html…) : pour un Word ou un Excel, utilise executer_python."
    os.makedirs(os.path.dirname(c), exist_ok=True)
    existait = os.path.exists(c)
    if existait:                                              # on garde la version précédente
        os.replace(c, c + ".ancien")
    with open(c, "w", encoding="utf-8") as f:
        f.write(str(contenu or ""))
    return f"{'Modifié' if existait else 'Créé'} : {os.path.relpath(c, dossier_travail())} ({len(str(contenu or ''))} caractères)" + \
           (" ; l'ancienne version est gardée en .ancien." if existait else ".")


def enregistrer(core):
    global _core
    _core = core
    def schema(nom, desc, props, requis=()):
        return {"type": "function", "function": {"name": nom, "description": desc,
                "parameters": {"type": "object", "properties": props, "required": list(requis)}}}
    outils = [
        (executer_python, schema("executer_python",
            "Exécute du code Python dans un BAC À SABLE (30 s max, sans réseau ni accès système ; fichiers seulement dans le dossier "
            "de travail ; numpy, pandas, matplotlib disponibles s'ils sont installés). Pour calculer exactement, analyser un CSV / "
            "Excel du dossier de travail, tracer un graphique (plt.savefig('graphique.png')), convertir, VÉRIFIER un résultat. "
            "Affiche les résultats avec print.", {"code": {"type": "string"}}, ["code"])),
        (lister_travail, schema("lister_travail", "Liste les fichiers du dossier de travail de HAPPY (Documents › HAPPY › Travail).", {})),
        (lire_fichier_travail, schema("lire_fichier_travail", "Lit un fichier du dossier de travail (texte, PDF, Word…).",
            {"nom": {"type": "string"}}, ["nom"])),
        (ecrire_fichier_travail, schema("ecrire_fichier_travail", "Crée ou remplace un fichier TEXTE dans le dossier de travail "
            "(l'ancienne version est gardée).", {"nom": {"type": "string"}, "contenu": {"type": "string"}}, ["nom", "contenu"])),
    ]
    deja = {t["function"]["name"] for t in core.TOOLS}
    for f, s in outils:
        core.OUTILS_DISPONIBLES[s["function"]["name"]] = (lambda _f=f, **kw: _f(**{k: v for k, v in kw.items()
                                                                                  if k in _f.__code__.co_varnames[:_f.__code__.co_argcount]}))
        if s["function"]["name"] not in deja:
            core.TOOLS.append(s)
    if isinstance(getattr(core, "GROUPES_OUTILS_MODULES", None), list):
        core.GROUPES_OUTILS_MODULES.append((r"calcul|analys|csv|excel|xlsx|tableau|graphique|courbe|statisti|python|code|script|"
                                            r"convert|dossier de travail|fichier|v[ée]rifie",
                                            {"executer_python", "lister_travail", "lire_fichier_travail", "ecrire_fichier_travail"}))


if __name__ == "__main__" and "--jarvis-bac-a-sable" in sys.argv:
    point_entree()
