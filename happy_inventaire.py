"""
H.A.P.P.Y. -- Inventaire des applications du PC (Windows)
========================================================
Le menu Démarrer ne montre pas tout : ici, HAPPY ajoute les raccourcis du Bureau, les jeux Steam et Epic, les
programmes déclarés à Windows et les applications portables posées sur le Bureau. Lecture seule, rien n'est lancé.
Une entrée : (nom, nom normalisé, genre, cible), genre « lnk », « exe » ou « uri ».
"""
import json
import os
import re

_PAS_UNE_APPLI = re.compile(r"\b(?:desinstall\w*|uninstall\w*|unins\d*|unwise\w*|setup|install|installe[ru]\w*|update[rs]?|updater|maj|crash ?\w*|helper|redist\w*|vcredist\w*|"
                            r"dotnet\w*|repair|lisez ?moi|read ?me|manuel|help|aide|website|site web|release notes|licen[cs]e)\b")
_EXE_INSTALLEUR = re.compile(r"setup|instal|update|clicktorun|unins|crash|helper|bootstrap|[-_](?:amd64|x64|x86|win32)$", re.I)   # RobloxPlayerInstaller, OneDriveSetup
_OUTILS_WINDOWS = re.compile(r"redistributable|runtime|sdk\b|driver|pilote|webview2|update health|language pack|module linguistique|hotfix|steamworks|proton|directx", re.I)


def pas_une_appli(nom_norm: str) -> bool:
    """« Désinstaller Discord », « Setup », « Lisez-moi » : jamais ouverts à la place de l'application."""
    return bool(_PAS_UNE_APPLI.search(nom_norm.replace("-", " ").replace("_", " ")))


def _valeurs(ruche, chemin, vue=0):
    """[(sous-clé, {nom: valeur})] d'une clé du registre, [] si elle n'existe pas."""
    import winreg
    sortie = []
    try:
        with winreg.OpenKey(ruche, chemin, 0, winreg.KEY_READ | vue) as k:
            for i in range(winreg.QueryInfoKey(k)[0]):
                sous = winreg.EnumKey(k, i)
                try:
                    with winreg.OpenKey(k, sous) as s:
                        sortie.append((sous, {n.lower(): v for n, v, _ in (winreg.EnumValue(s, j) for j in range(winreg.QueryInfoKey(s)[1]))}))
                except OSError:
                    continue
    except OSError:
        pass
    return sortie


def _dossiers_bureau() -> list:
    """Le Bureau de l'utilisateur (parfois déplacé dans OneDrive) et celui de tous les comptes."""
    import winreg
    dossiers = [os.path.join(os.environ.get("PUBLIC", ""), "Desktop")]
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders") as k:
            dossiers.append(os.path.expandvars(winreg.QueryValueEx(k, "Desktop")[0]))
    except OSError:
        dossiers.append(os.path.join(os.path.expanduser("~"), "Desktop"))
    return [d for d in dossiers if os.path.isdir(d)]


def _exe_du_dossier(dossier: str) -> str:
    """L'exécutable principal d'un dossier : celui qui porte son nom, sinon le seul présent."""
    try:
        exes = [f for f in os.listdir(dossier) if f.lower().endswith(".exe") and not _EXE_INSTALLEUR.search(f[:-4])]
    except OSError:
        return ""
    nu = re.sub(r"[^a-z]", "", os.path.basename(dossier.rstrip("\\/")).lower())
    choix = [f for f in exes if len(nu) > 2 and re.sub(r"[^a-z]", "", f[:-4].lower())[:4] == nu[:4]] or (exes if len(exes) == 1 else [])
    return os.path.join(dossier, min(choix, key=len)) if choix else ""


def raccourcis(base: str, profondeur: int, portables=False):
    """Les raccourcis d'un dossier ; portables : aussi les .exe posés là."""
    base = base.rstrip("\\/")
    for dossier, sous, fichiers in os.walk(base):
        if dossier[len(base):].count(os.sep) >= profondeur:
            sous[:] = []
        for f in fichiers:
            nom, ext = os.path.splitext(f)
            if ext.lower() in (".lnk", ".url", ".appref-ms") or (portables and ext.lower() == ".exe" and not _EXE_INSTALLEUR.search(nom)):
                nom = re.sub(r" - (?:raccourci|shortcut)$", "", nom, flags=re.I)
                yield nom, "exe" if ext.lower() == ".exe" else "lnk", os.path.join(dossier, f)


def jeux_steam(dossier: str):
    """Les jeux installés, dans toutes les bibliothèques Steam."""
    biblios = [dossier]
    try:
        with open(os.path.join(dossier, "steamapps", "libraryfolders.vdf"), encoding="utf-8", errors="replace") as f:
            biblios += [p.replace("\\\\", "\\") for p in re.findall(r'"path"\s+"([^"]+)"', f.read())]
    except OSError:
        pass
    vus = set()
    for b in biblios:
        try:
            fiches = [f for f in os.listdir(os.path.join(b, "steamapps")) if re.fullmatch(r"appmanifest_\d+\.acf", f)]
        except OSError:
            continue
        for fiche in fiches:
            ident = re.search(r"\d+", fiche).group(0)
            if ident in vus:
                continue
            vus.add(ident)
            try:
                with open(os.path.join(b, "steamapps", fiche), encoding="utf-8", errors="replace") as f:
                    m = re.search(r'"name"\s+"([^"]+)"', f.read())
            except OSError:
                continue
            if m and not _OUTILS_WINDOWS.search(m.group(1)):
                yield m.group(1), "uri", f"steam://rungameid/{ident}"


def jeux_epic(dossier: str):
    try:
        fiches = [f for f in os.listdir(dossier) if f.endswith(".item")]
    except OSError:
        return
    for fiche in fiches:
        try:
            with open(os.path.join(dossier, fiche), encoding="utf-8", errors="replace") as f:
                d = json.load(f)
        except (OSError, ValueError):
            continue
        nom, ident = d.get("DisplayName"), str(d.get("AppName") or "")
        if nom and re.fullmatch(r"[\w.\-]+", ident) and d.get("bIsApplication", True):
            yield nom, "uri", f"com.epicgames.launcher://apps/{ident}?action=launch&silent=true"


def _declares():
    """Programmes déclarés à Windows : la liste « Applications installées » des Paramètres."""
    import winreg
    ruches = [(winreg.HKEY_CURRENT_USER, 0), (winreg.HKEY_LOCAL_MACHINE, winreg.KEY_WOW64_64KEY), (winreg.HKEY_LOCAL_MACHINE, winreg.KEY_WOW64_32KEY)]
    for ruche, vue in ruches:
        for _, v in _valeurs(ruche, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall", vue):
            nom = str(v.get("displayname") or "").strip()
            if not nom or v.get("systemcomponent") == 1 or v.get("parentkeyname") or _OUTILS_WINDOWS.search(nom):
                continue
            icone = os.path.expandvars(str(v.get("displayicon") or "")).split(",")[0].strip(' "')
            exe = icone if icone.lower().endswith(".exe") and not _EXE_INSTALLEUR.search(re.split(r"[\\/]", icone)[-1][:-4]) and "\\installer\\" not in icone.lower() else ""
            if not os.path.isfile(exe):
                exe = _exe_du_dossier(os.path.expandvars(str(v.get("installlocation") or "")).strip(' "'))
            if exe:
                yield re.sub(r"\s+(?:version\s+)?v?\d+(?:\.\d+)+.*$|\s*\((?:x64|x86|64|32)[^)]*\)", "", nom).strip() or nom, "exe", exe


def _steam() -> str:
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam") as k:
            return os.path.normpath(winreg.QueryValueEx(k, "SteamPath")[0])
    except OSError:
        return ""


def autres_applications(norm, vus: set, journal=None) -> list:
    """Ce que le menu Démarrer ne donne pas. vus : noms normalisés déjà connus, complétés ici."""
    demarrer = [os.path.join(os.environ.get(v, ""), "Microsoft", "Windows", "Start Menu", "Programs") for v in ("ProgramData", "APPDATA")]
    sources = [lambda: (x for d in demarrer for x in raccourcis(d, 4)),
               lambda: (x for d in _dossiers_bureau() for x in raccourcis(d, 1, portables=True)),
               lambda: jeux_steam(_steam()) if _steam() else (),
               lambda: jeux_epic(os.path.join(os.environ.get("ProgramData", ""), "Epic", "EpicGamesLauncher", "Data", "Manifests")),
               _declares]
    sortie = []
    for source in sources:
        try:
            for nom, genre, cible in source():
                n = norm(nom)
                if n and n not in vus and not pas_une_appli(n):
                    vus.add(n)
                    sortie.append((nom, n, genre, cible))
        except Exception:                                         # une source illisible n'empêche pas les autres
            if journal:
                journal.exception("Inventaire des applications : une source est illisible.")
    return sortie


CONSIGNE_CHOIX = ("Tu relies une demande orale à une application installée. La transcription déforme parfois les noms, et la demande peut être une description "
                  "(« mon logiciel de montage »). Réponds UNIQUEMENT par des numéros de la liste.\n"
                  "- L'application demandée, ou celle qui correspond à la description, est dans la liste : son numéro seul.\n"
                  "- Une application précise est demandée et n'est pas installée : 0, puis au plus trois numéros d'applications qui rendent le même service. Exemple : 0, 12, 4.\n"
                  "- Rien ne convient : 0.")


def choisir_par_ia(core, demande: str, apps: list) -> tuple:
    """(application ou None, [noms d'équivalents installés]) quand le nom ne suffit pas."""
    if not apps or not core.ia_disponible():
        return None, []
    liste = "\n".join(f"{i}. {a[0][:60]}" for i, a in enumerate(apps[:400], 1))
    rep, _ = core.creer_completion(core.MODELE_IA, [{"role": "system", "content": CONSIGNE_CHOIX},
                                                    {"role": "user", "content": f"DEMANDE : {demande[:120]}\n\nINSTALLÉES :\n{liste}"}],
                                   optionnels={"reasoning_effort": "none"}, description="Choix d'une application", max_tokens=300, temperature=0)
    texte = re.sub(r"<think>.*?</think>", "", rep.choices[0].message.content or "", flags=re.S)
    nums = [int(n) for n in re.findall(r"\d+", texte)][:4]
    if not nums or not re.fullmatch(r"[\d\s,.;]+", texte.strip()):
        return None, []
    if 0 < nums[0] <= len(apps):
        return apps[nums[0] - 1], []
    return None, [apps[n - 1][0] for n in nums[1:] if 0 < n <= len(apps)]
