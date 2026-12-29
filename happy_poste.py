"""
H.A.P.P.Y. -- LE MODE PC FAÇON ASSISTANT : reprendre, surveiller, remarquer
============================================================================
Trois choses qu'un assistant personnel fait sans qu'on ait à tout lui dire :

1. REPRENDRE LÀ OÙ TU T'ES ARRÊTÉ
   « je m'arrête » (ou toutes les 10 minutes, en silence) : HAPPY note les applis ouvertes, la place de leurs
   fenêtres (agrandie, à gauche…) et les documents ouverts. « on reprend » rouvre ce qui manque et remet chaque
   fenêtre à sa place. Avec deux PC reliés (Plusieurs PC), « on reprend » sur l'autre PC reprend le poste le plus
   récent : les applis y sont rouvertes par leur NOM (les chemins diffèrent d'un PC à l'autre), les documents
   seulement s'ils existent aussi sur ce PC (OneDrive), et les fenêtres gardent leur place par défaut.

2. LES SURVEILLANCES « PRÉVIENS-MOI QUAND… » (une fois, puis elles s'effacent)
   « préviens-moi quand le téléchargement est fini », « quand Premiere se ferme », « quand le PC a fini de
   calculer » (la compilation, l'export, l'installation : HAPPY suit l'appli qui travaille le plus et attend
   qu'elle se calme), « quand le téléphone de Claire arrive » (réseau de la maison, accréditation ouverte).
   Vérifiées toutes les 3 s, notifiées sur le PC ET le téléphone. Les règles « si… » restent à la Vigie.

3. IL REMARQUE TOUT SEUL (désactivable : "poste_remarques": false)
   * une fenêtre d'erreur s'ouvre -> il propose de la lire (« explique l'erreur » : vision de l'écran) ;
   * le PC rame (processeur ou mémoire saturés 30 s) -> il dit QUELLE appli en est la cause ;
   * tu ouvres l'appli qui commence une de tes routines -> il propose la routine (une fois par jour).
   Toujours à travers les alertes de HAPPY : en jeu, en réunion ou en mode silencieux, il se tait et garde ça
   pour plus tard. Il ne fait RIEN à ta place : il propose, tu décides.

Sécurité : on ne relance que des programmes vus ouverts sur CE PC (chemin .exe vérifié) ou, depuis l'autre PC,
par leur nom dans la liste des applis installées. Les documents rouverts sont limités à des types sûrs (bureautique,
PDF, images, texte) : jamais un script ni un exécutable. Les titres de fenêtres ne sont pas gardés.
"""
import os
import re
import socket
import subprocess
import sys
import threading
import time
import unicodedata

import happy_disque

_core = None
_verrou = threading.Lock()
FICHIER = "poste.json"
PAS_AUTO_S = 600                    # instantané silencieux toutes les 10 min
PAS_BOUCLE_S = 3.0
MAX_SURVEILLANCES = 10
DUREE_SURVEILLANCE_S = 12 * 3600
DOCUMENTS_SURS = (".docx", ".doc", ".xlsx", ".xls", ".pptx", ".ppt", ".pdf", ".txt", ".md", ".odt", ".ods", ".odp",
                  ".rtf", ".csv", ".png", ".jpg", ".jpeg", ".gif", ".webp")
IGNORES = {"explorer", "csrss", "winlogon", "wininit", "services", "lsass", "svchost", "system", "dwm", "smss",
           "registry", "fontdrvhost", "sihost", "taskhostw", "searchhost", "startmenuexperiencehost",
           "shellexperiencehost", "textinputhost", "ctfmon", "runtimebroker", "securityhealthservice", "msmpeng",
           "python", "pythonw", "jarvis", "jarvisweb", "happy", "happyweb", "applicationframehost",
           "systemsettings", "lockapp", "searchapp", "widgets", "gamebar", "nvidia share", "idle", "system idle process",
           "memory compression", "secure system", "taskmgr", "conhost", "openconsole", "windowsterminal"}
NOMS_CONNUS = {"chrome": "Google Chrome", "msedge": "Microsoft Edge", "firefox": "Firefox", "brave": "Brave",
               "opera": "Opera", "code": "Visual Studio Code", "cursor": "Cursor", "pycharm64": "PyCharm",
               "idea64": "IntelliJ IDEA", "winword": "Word", "excel": "Excel", "powerpnt": "PowerPoint",
               "onenote": "OneNote", "outlook": "Outlook", "olk": "Outlook", "notepad": "Bloc-notes",
               "notepad++": "Notepad++", "spotify": "Spotify", "discord": "Discord", "teams": "Microsoft Teams",
               "ms-teams": "Microsoft Teams", "slack": "Slack", "obs64": "OBS Studio", "vlc": "VLC",
               "steam": "Steam", "steamwebhelper": "Steam", "acrobat": "Adobe Acrobat", "acrord32": "Adobe Acrobat",
               "photoshop": "Photoshop", "afterfx": "After Effects", "adobe premiere pro": "Premiere Pro",
               "filezilla": "FileZilla", "putty": "PuTTY", "winscp": "WinSCP", "mysqlworkbench": "MySQL Workbench",
               "postman": "Postman", "devenv": "Visual Studio", "wireshark": "Wireshark", "virtualbox": "VirtualBox",
               "vmware": "VMware Workstation", "githubdesktop": "GitHub Desktop", "figma": "Figma",
               "notion": "Notion", "obsidian": "Obsidian", "whatsapp": "WhatsApp", "telegram": "Telegram"}


def _n(t: str) -> str:
    t = unicodedata.normalize("NFD", str(t or "").lower().replace("’", "'"))
    return "".join(c for c in t if unicodedata.category(c) != "Mn")


def _base(processus: str) -> str:
    return re.sub(r"\.exe$", "", str(processus or "").strip().lower())


def nom_appli(processus: str) -> str:
    b = _base(processus)
    return NOMS_CONNUS.get(b) or (b[:1].upper() + b[1:] if b else "")


def ignore(processus: str) -> bool:
    return _base(processus) in IGNORES or not _base(processus)


def _outils_pc():
    return getattr(_core, "_pc", None) or sys.modules.get("happy_pc")


def _donnees() -> str:
    return getattr(_core, "DOSSIER_DONNEES", None) or __import__("happy_chemins").dossier_donnees()


def _lire() -> dict:
    return happy_disque.lire_json(os.path.join(_donnees(), FICHIER), {}, dict)


def _ecrire(d: dict):
    happy_disque.ecrire_json(os.path.join(_donnees(), FICHIER), d, indent=1)


def _alerter(texte: str, urgent: bool = False):
    f = getattr(_core, "_alerter", None)
    if callable(f):
        f(texte, urgent=urgent)
    else:
        _core.notifier(texte, "info")


# ================================================================== accès à Windows (remplaçables dans les tests)
WINDOWS = sys.platform.startswith("win")


def _fenetres() -> list:
    """Fenêtres visibles de l'utilisateur, de l'avant vers l'arrière :
    [{hwnd, pid, processus, rect: [g, h, d, b], etat: normal|max|min}]."""
    pc = _outils_pc()
    if not WINDOWS or pc is None:
        return []
    import ctypes
    from ctypes import wintypes

    class POINT(ctypes.Structure):
        _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]

    class RECT(ctypes.Structure):
        _fields_ = [("l", ctypes.c_long), ("t", ctypes.c_long), ("r", ctypes.c_long), ("b", ctypes.c_long)]

    class WINDOWPLACEMENT(ctypes.Structure):
        _fields_ = [("length", wintypes.UINT), ("flags", wintypes.UINT), ("showCmd", wintypes.UINT),
                    ("min", POINT), ("max", POINT), ("normal", RECT)]

    sortie = []
    for hwnd, _titre, pid, processus in pc._fenetres_utilisateur():
        wp = WINDOWPLACEMENT()
        wp.length = ctypes.sizeof(WINDOWPLACEMENT)
        if not ctypes.windll.user32.GetWindowPlacement(hwnd, ctypes.byref(wp)):
            continue
        etat = {3: "max", 2: "min", 6: "min", 7: "min"}.get(wp.showCmd, "normal")
        r = wp.normal
        sortie.append({"hwnd": hwnd, "pid": pid, "processus": processus, "rect": [r.l, r.t, r.r, r.b], "etat": etat})
    return sortie


def _infos_processus(pid: int) -> dict:
    try:
        import psutil
        p = psutil.Process(pid)
        return {"exe": p.exe() or "", "args": p.cmdline()[1:]}
    except Exception:
        return {"exe": "", "args": []}


def _processus() -> list:
    """[{pid, nom, cpu, mem}] (cpu : % d'UN cœur depuis le dernier appel, comme le Gestionnaire des tâches x cœurs)."""
    try:
        import psutil
        sortie = []
        for p in psutil.process_iter(["pid", "name", "cpu_percent", "memory_percent"]):
            i = p.info
            sortie.append({"pid": i["pid"], "nom": i.get("name") or "", "cpu": float(i.get("cpu_percent") or 0.0),
                           "mem": float(i.get("memory_percent") or 0.0)})
        return sortie
    except Exception:
        return []


def _charge() -> tuple:
    try:
        import psutil
        return psutil.cpu_percent(interval=None), psutil.virtual_memory().percent, psutil.cpu_count() or 1
    except Exception:
        return 0.0, 0.0, 1


def _lancer_exe(exe: str, documents: list):
    subprocess.Popen([exe] + list(documents), close_fds=True,
                     creationflags=getattr(subprocess, "DETACHED_PROCESS", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0))


def _ouvrir_document(chemin: str):
    import happy_os
    happy_os.ouvrir(chemin)                                # appli par défaut du système pour ce type sûr


def _lancer_par_nom(nom: str) -> str:
    pc = _outils_pc()
    return pc.lancer_application(nom) if pc is not None else "Lancement impossible ici."


def _placer(hwnd, rect, etat: str):
    if not WINDOWS:
        return
    import ctypes
    u = ctypes.windll.user32
    u.ShowWindow(hwnd, 9)                                  # restaurer avant de déplacer
    g, h, d, b = rect
    u.MoveWindow(hwnd, int(g), int(h), int(d - g), int(b - h), True)
    if etat == "max":
        u.ShowWindow(hwnd, 3)
    elif etat == "min":
        u.ShowWindow(hwnd, 6)


def _avant() -> dict:
    """La fenêtre au premier plan : {hwnd, titre, classe, processus} ({} hors Windows)."""
    if not WINDOWS:
        return {}
    import ctypes
    u = ctypes.windll.user32
    hwnd = u.GetForegroundWindow()
    if not hwnd:
        return {}
    n = u.GetWindowTextLengthW(hwnd)
    t = ctypes.create_unicode_buffer(n + 1)
    u.GetWindowTextW(hwnd, t, n + 1)
    c = ctypes.create_unicode_buffer(256)
    u.GetClassNameW(hwnd, c, 256)
    pid = ctypes.c_ulong(0)
    u.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    if pid.value == os.getpid():
        return {}
    pc = _outils_pc()
    return {"hwnd": hwnd, "titre": t.value, "classe": c.value, "processus": pc._nom_processus(pid.value) if pc else ""}


# ================================================================== 1. reprendre là où tu t'es arrêté
def documents_surs(args: list) -> list:
    """Les arguments d'un programme qui sont des DOCUMENTS existants d'un type sûr (jamais un script, un .exe)."""
    sortie = []
    for a in args or []:
        a = str(a).strip().strip('"')
        if not a or a.startswith("-") or not a.lower().endswith(DOCUMENTS_SURS):        # « /n » de Word : pas un fichier
            continue
        if os.path.isfile(a) and a not in sortie:
            sortie.append(a)
    return sortie[:10]


def instantane(fenetres: list, infos=None, maintenant: float = None) -> dict:
    """Le poste de travail : une entrée par appli (dans l'ordre d'empilement), ses fenêtres et ses documents."""
    infos = infos or _infos_processus
    applis, vu = [], {}
    for f in fenetres:
        if ignore(f.get("processus")):
            continue
        cle = _base(f["processus"])
        if cle not in vu:
            i = infos(f["pid"])
            vu[cle] = {"processus": cle, "nom": nom_appli(cle), "exe": i.get("exe", ""), "documents": documents_surs(i.get("args")),
                       "fenetres": []}
            applis.append(vu[cle])
        if len(vu[cle]["fenetres"]) < 6:
            vu[cle]["fenetres"].append({"rect": [int(x) for x in f["rect"]], "etat": f.get("etat", "normal")})
    return {"t": maintenant or time.time(), "pc": socket.gethostname()[:40], "applis": applis[:25]}


def memoriser(manuel: bool = False) -> str:
    inst = instantane(_fenetres())
    if not inst["applis"]:
        return "Je ne vois aucune appli ouverte : rien à mémoriser." if manuel else ""
    with _verrou:
        d = _lire()
        d["local"] = inst
        if manuel:
            d["manuel"] = inst["t"]
        _ecrire(d)
    if not manuel:
        return ""
    noms = ", ".join(a["nom"] for a in inst["applis"][:6]) + ("…" if len(inst["applis"]) > 6 else "")
    return (f"C'est noté : {len(inst['applis'])} applis ({noms}), avec la place de leurs fenêtres. "
            "Dis « on reprend » quand tu reviens, ici ou sur ton autre PC.")


def choisir_poste(d: dict) -> tuple:
    """(instantané, vient_d_ailleurs) : le plus récent entre ce PC et les autres PC du groupe."""
    local = d.get("local") if isinstance(d.get("local"), dict) else None
    autres = [x for x in (d.get("autres") or {}).values() if isinstance(x, dict) and x.get("applis")]
    meilleur = max(autres, key=lambda x: x.get("t", 0), default=None)
    if meilleur and (not local or meilleur.get("t", 0) > local.get("t", 0) + 60):
        return meilleur, True
    return local, False


def plan_reprise(inst: dict, ouverts: set, ailleurs: bool, existe=os.path.isfile) -> list:
    """Ce qu'il faut rouvrir : [(nom, exe ou "", documents)] pour chaque appli absente.
    Depuis un autre PC : jamais de chemin .exe (lancement par le nom), et seulement les documents présents ici."""
    plan = []
    for a in inst.get("applis") or []:
        if not isinstance(a, dict) or ignore(a.get("processus")) or _base(a.get("processus")) in ouverts:
            continue
        docs = [x for x in a.get("documents") or [] if isinstance(x, str) and x.lower().endswith(DOCUMENTS_SURS) and existe(x)]
        exe = str(a.get("exe") or "")
        if ailleurs or not (exe.lower().endswith(".exe") and existe(exe) and _base(os.path.basename(exe)) == _base(a.get("processus"))):
            exe = ""
        plan.append((str(a.get("nom") or nom_appli(a.get("processus")))[:60], exe, docs))
    return plan


def reprendre() -> str:
    d = _lire()
    inst, ailleurs = choisir_poste(d)
    if not inst or not inst.get("applis"):
        return "Je n'ai pas encore de poste de travail en mémoire. Dis « je m'arrête » avant de partir, la prochaine fois."
    ouverts = {_base(f["processus"]) for f in _fenetres()}
    plan = plan_reprise(inst, ouverts, ailleurs)
    rouverts, ratés = [], []
    for nom, exe, docs in plan:
        try:
            if exe:
                _lancer_exe(exe, docs)
            else:
                r = _lancer_par_nom(nom)
                if re.search(r"introuvable|impossible|je ne trouve", _n(r)):
                    ratés.append(nom)
                    continue
                for doc in docs:
                    _ouvrir_document(doc)
            rouverts.append(nom)
        except Exception:
            _core.logger.exception("Reprise : %s non rouvert.", nom)
            ratés.append(nom)
    if not ailleurs:
        threading.Thread(target=_remettre_en_place, args=(inst,), daemon=True, name="happy-poste-place").start()
    quand = time.strftime("%H:%M", time.localtime(inst.get("t", 0)))
    debut = (f"Je reprends ton poste de {inst.get('pc', 'ton autre PC')} ({quand}). " if ailleurs
             else f"Je reprends ton poste de {quand}. ")
    if not rouverts and not ratés:
        return debut + "Tout était déjà ouvert : je remets les fenêtres à leur place." if not ailleurs else debut + "Tout est déjà ouvert."
    return (debut + (f"Je rouvre {', '.join(rouverts)}." if rouverts else "")
            + (f" Pas trouvé ici : {', '.join(ratés)}." if ratés else "")
            + ("" if ailleurs else " Les fenêtres reprennent leur place dans quelques secondes."))


def associer_fenetres(inst: dict, fenetres: list) -> list:
    """[(hwnd, rect, état)] : chaque fenêtre mémorisée retrouve une fenêtre ouverte de la même appli, dans l'ordre."""
    libres = {}
    for f in fenetres:
        libres.setdefault(_base(f["processus"]), []).append(f["hwnd"])
    sortie = []
    for a in inst.get("applis") or []:
        h = libres.get(_base(a.get("processus")), [])
        for f, hwnd in zip(a.get("fenetres") or [], h):
            sortie.append((hwnd, f["rect"], f.get("etat", "normal")))
    return sortie


def _remettre_en_place(inst: dict, attente: float = 20.0):
    """Attend que les applis rouvertes aient leur fenêtre (20 s au plus), puis remet chacune à sa place.
    La 1re appli mémorisée (celle qui était devant) repasse devant."""
    fin = time.time() + attente
    voulu = {_base(a.get("processus")) for a in inst.get("applis") or []}
    while time.time() < fin:
        if voulu <= {_base(f["processus"]) for f in _fenetres()}:
            break
        time.sleep(1.0)
    time.sleep(1.5)
    places = associer_fenetres(inst, _fenetres())
    for hwnd, rect, etat in reversed(places):              # de l'arrière vers l'avant
        try:
            _placer(hwnd, rect, etat)
        except Exception:
            pass


def ou_j_en_etais() -> str:
    inst, ailleurs = choisir_poste(_lire())
    if not inst or not inst.get("applis"):
        return "Je n'ai pas encore de poste de travail en mémoire."
    quand = time.strftime("%d/%m à %H:%M", time.localtime(inst.get("t", 0)))
    return (f"Ton dernier poste ({'sur ' + inst.get('pc', 'ton autre PC') if ailleurs else 'sur ce PC'}, le {quand}) : "
            + ", ".join(a.get("nom", "?") + (f" ({len(a['documents'])} document{'s' if len(a['documents']) > 1 else ''})"
                                                 if a.get("documents") else "") for a in inst["applis"][:10]) + ". Dis « on reprend ».")


# partage entre PC reliés : seulement les NOMS et les documents (le chemin .exe ne sert jamais ailleurs)
def exporter_groupe() -> dict:
    inst = _lire().get("local")
    if not isinstance(inst, dict):
        return {}
    return {"pc": inst.get("pc", ""), "t": inst.get("t", 0),
            "applis": [{"processus": a.get("processus", ""), "nom": a.get("nom", ""), "documents": a.get("documents", [])[:10]}
                       for a in inst.get("applis", [])[:25] if isinstance(a, dict)]}


def fusionner_groupe(donnees: dict):
    if not isinstance(donnees, dict) or not donnees.get("applis") or not donnees.get("pc"):
        return
    if donnees.get("pc") == socket.gethostname()[:40]:
        return
    propre = {"pc": str(donnees["pc"])[:40], "t": float(donnees.get("t") or 0),
              "applis": [{"processus": _base(a.get("processus"))[:60], "nom": str(a.get("nom") or "")[:60],
                          "documents": [str(x)[:400] for x in (a.get("documents") or [])[:10] if isinstance(x, str)],
                          "fenetres": []}
                         for a in donnees["applis"][:25] if isinstance(a, dict)]}
    with _verrou:
        d = _lire()
        autres = d.setdefault("autres", {})
        if propre["t"] > float((autres.get(propre["pc"]) or {}).get("t") or 0):
            autres[propre["pc"]] = propre
            _ecrire(d)


# ================================================================== 2. « préviens-moi quand… »
_surveillances = []
_RE_QUAND = re.compile(r"^(?:[\w' ,]{0,40}?\b)?(previens|avertis|dis|signale|notifie|alerte)[- ]moi (?:quand|des que|des qu'|lorsque|lorsqu'|au moment ou|si jamais|chaque fois que) ?(.+?)[ .!?]*$")
_RE_LIEU = re.compile(r"\s+(?:(?:sur|au|a|dans|du) (?:le |mon |notre )?(?:wifi|wi-fi|reseau|box)(?: de la maison| de chez moi| local)?|a la maison|chez moi)$")
_RE_TOUT = re.compile(r"^(?:un|une|n'importe quel(?:le)?|le premier|la premiere|un nouvel?|une nouvelle|quelqu'un|qqn)\s*(?:nouvel?le?s? )?"
                      r"(appareil|telephone|portable|smartphone|tablette|ordi|ordinateur|pc|inconnu|personne|connexion|machine)?s?"
                      r"(?: inconnue?)? (?:se (?:re)?connecte|arrive|apparait|est (?:detecte|detectee|connecte|connectee|la)|rejoint)")
_FINI = r"(?:est |sont )?(?:fini|finis|finie|finies|termine|terminee|terminees|termines|bouclee?)|(?:a|ont) fini|(?:se termine|se terminent)"
_RE_TELECH = re.compile(rf"^(?:le |les |mon |mes )?telechargements?(?: en cours)? (?:{_FINI})$")
_RE_CALCUL = re.compile(rf"^(?:le pc|l'ordi|l'ordinateur|le calcul|la compilation|le build|le rendu|l'export|l'exportation|"
                        rf"l'installation|la mise a jour|le traitement|l'encodage|la conversion|la copie)(?: a fini de \w+| (?:{_FINI}))$")
_RE_FERME = re.compile(rf"^(.{{2,40}}?) (?:se ferme|est ferme|se termine|a fini|a termine|(?:{_FINI})|s'arrete|plante)$")
_RE_HAPPY_FINI = re.compile(r"^(?:tu|t')\s*(?:as|auras|aura|a)\s+(?:tout\s+)?(?:fini|termine)$")
_RE_PRONOM = re.compile(r"^(?:tu|il|elle|on|ils|elles|nous|vous|je|j'|c'|ca|cela|tout)(?:\s|\b)")
_RE_ARRIVE = re.compile(r"^(.{2,40}?) (?:arrive|se connecte|rentre|est la|revient|est a la maison)$")
_RE_PART = re.compile(r"^(.{2,40}?) (?:part|se deconnecte|s'en va|quitte la maison)$")
_PARTIELS = (".crdownload", ".part", ".partial", ".download", ".opdownload", ".!ut")


def _telechargements_en_cours(dossier: str) -> list:
    try:
        return sorted(n for n in os.listdir(dossier) if n.lower().endswith(_PARTIELS))
    except OSError:
        return []


def _appareils_reseau() -> list:
    r = getattr(_core, "_reseau", None) or sys.modules.get("happy_reseau")
    if r is None or not r.accredite():
        return None
    return [a for a in r.liste().get("appareils", []) if not a.get("moi")]


def _trouver_appareil(nom: str, appareils: list):
    nom = re.sub(r"^(?:le |la |l'|les |mon |ma )", "", _n(nom).strip())
    q = nom.replace("telephone de ", "").replace("tablette de ", "").replace("ordi de ", "").strip()
    for a in appareils:
        n = _n(a.get("nom", ""))
        if n == nom or (q and (q == n or re.search(rf"\b{re.escape(q)}\b", n))):
            return a
    return None


def ajouter_surveillance(phrase: str, maintenant: float = None) -> str:
    """Comprend la fin de « préviens-moi quand … » et crée la surveillance (une seule fois)."""
    t = maintenant or time.time()
    q = _n(phrase).strip(" .!?")
    if len(_surveillances) >= MAX_SURVEILLANCES:
        return f"J'ai déjà {MAX_SURVEILLANCES} surveillances en cours : dis « annule les surveillances » pour faire de la place."
    if _RE_TELECH.match(q):
        dossier = getattr(_core, "DOSSIER_SURVEILLE", os.path.join(os.path.expanduser("~"), "Downloads"))
        en_cours = _telechargements_en_cours(dossier)
        if not en_cours:
            return "Je ne vois aucun téléchargement en cours dans Téléchargements."
        _surveillances.append({"genre": "telechargement", "dossier": dossier, "fichiers": en_cours, "t": t,
                               "texte": "la fin du téléchargement"})
        return (f"D'accord, je te préviens quand {'le téléchargement' if len(en_cours) == 1 else f'les {len(en_cours)} téléchargements'} "
                "sera fini" + ("s" if len(en_cours) > 1 else "") + ".")
    if _RE_CALCUL.match(q):
        procs = [p for p in _processus() if not ignore(p["nom"]) and p["pid"] != os.getpid()]
        actif = max(procs, key=lambda p: p["cpu"], default=None)
        _, _, coeurs = _charge()
        if not actif or actif["cpu"] / coeurs < 10:
            return "Le PC ne calcule rien de lourd en ce moment : je n'ai rien à attendre."
        _surveillances.append({"genre": "calcul", "pid": actif["pid"], "nom": nom_appli(actif["nom"]), "calme": 0, "t": t,
                               "texte": f"la fin du travail de {nom_appli(actif['nom'])}"})
        return (f"C'est {nom_appli(actif['nom'])} qui travaille ({round(actif['cpu'] / coeurs)} % du processeur) : "
                "je te préviens quand il a fini.")
    q = _RE_LIEU.sub("", q)
    m = _RE_TOUT.match(q)
    if m:
        appareils = _appareils_reseau()
        if appareils is None:
            return ("L'analyse du réseau est fermée : elle s'ouvre quand HAPPY reconnaît ton visage. "
                    "Ensuite, redemande-moi et je te préviens à la prochaine connexion.")
        tel = (m.group(1) or "") in ("telephone", "portable", "smartphone", "tablette")
        if any(x["genre"] == "nouveau" and x["telephone"] == tel for x in _surveillances):
            return "C'est déjà noté : je te préviens à la prochaine connexion."
        _surveillances.append({"genre": "nouveau", "deja": sorted(a["mac"] for a in appareils if a.get("present")),
                               "telephone": tel, "t": t, "texte": "la prochaine connexion " + ("d'un téléphone" if tel else "d'un appareil") + " au Wi-Fi"})
        return ("D'accord : je te préviens dès qu'" + ("un téléphone" if tel else "un appareil")
                + " se connecte au Wi-Fi (je le vois en quelques secondes). Les appareils inconnus, je te les signale de toute façon.")
    m = _RE_ARRIVE.match(q) or _RE_PART.match(q)
    if m and not re.search(r"telecharg|calcul|compil", m.group(1)):
        if _appareils_reseau() is None:
            return "L'analyse du réseau est fermée : elle s'ouvre quand HAPPY reconnaît ton visage."
        appareils = _appareils_reseau()
        if appareils is not None:
            a = _trouver_appareil(m.group(1), appareils)
            if a:
                arrive = bool(_RE_ARRIVE.match(q))
                if a.get("present") == arrive:
                    return f"{a['nom']} est {'déjà là' if arrive else 'déjà parti'}."
                _surveillances.append({"genre": "appareil", "mac": a["mac"], "nom": a["nom"], "arrive": arrive, "t": t,
                                       "texte": f"{'l’arrivée' if arrive else 'le départ'} de {a['nom']}"})
                return f"D'accord : je te préviens dès que {a['nom']} {'se connecte au Wi-Fi' if arrive else 'se déconnecte du Wi-Fi'}."
    m = _RE_FERME.match(q)
    if m and not _RE_PRONOM.match(q):                   # « quand tu as fini » parle de HAPPY, pas d'une appli
        cible = _n(m.group(1)).strip()
        cible = re.sub(r"^(?:le |la |l'|les |mon |ma |mes )", "", cible)
        procs = [p for p in _processus() if not ignore(p["nom"])]
        noms = {p["nom"] for p in procs if cible and (cible in _n(nom_appli(p["nom"])) or cible in _base(p["nom"]))}
        if not noms:
            return f"Je ne vois pas « {m.group(1)} » ouvert en ce moment."
        lib = nom_appli(sorted(noms)[0])
        _surveillances.append({"genre": "processus", "noms": sorted(noms), "nom": lib, "t": t, "texte": f"la fermeture de {lib}"})
        return f"D'accord, je te préviens quand {lib} se ferme."
    return ("Je n'ai pas compris quoi attendre. Je sais attendre : la fin d'un téléchargement, la fin d'un calcul (« quand le PC a fini de calculer »), "
            "la fermeture d'une appli (« quand Premiere se ferme ») ou l'arrivée d'un appareil sur le Wi-Fi.")


def verifier_surveillances(maintenant: float = None) -> list:
    """Un tour : renvoie les messages des surveillances déclenchées (et les retire)."""
    t = maintenant or time.time()
    messages, restantes = [], []
    procs = None
    for s in list(_surveillances):
        fini = ""
        if t - s["t"] > DUREE_SURVEILLANCE_S:
            continue
        if s["genre"] == "telechargement":
            en_cours = set(_telechargements_en_cours(s["dossier"]))
            if not en_cours & set(s["fichiers"]):
                noms = [re.sub(r"\.(crdownload|part|partial|download|opdownload|!ut)$", "", f, flags=re.I) for f in s["fichiers"]]
                fini = "Téléchargement terminé : " + ", ".join(noms[:3]) + ("…" if len(noms) > 3 else "") + "."
        elif s["genre"] == "processus":
            procs = procs if procs is not None else _processus()
            if not {p["nom"] for p in procs} & set(s["noms"]):
                fini = f"{s['nom']} est fermé."
        elif s["genre"] == "calcul":
            procs = procs if procs is not None else _processus()
            _, _, coeurs = _charge()
            p = next((x for x in procs if x["pid"] == s["pid"]), None)
            if p is None:
                fini = f"{s['nom']} a fini (il s'est fermé)."
            else:
                s["calme"] = s["calme"] + 1 if p["cpu"] / coeurs < 5 else 0
                if s["calme"] >= 5:                       # calme 15 s de suite
                    fini = f"{s['nom']} a fini de travailler : le processeur est redevenu calme."
        elif s["genre"] == "nouveau":
            appareils = _appareils_reseau()
            if appareils is None:
                restantes.append(s)
                continue
            for a in appareils:
                if not a.get("present") or a["mac"] in s["deja"]:
                    continue
                if s["telephone"] and not (a.get("privee") or re.search(r"apple|android|smartphone|telephone|iphone|ipad",
                                                                       _n(a.get("detail", "") + " " + a.get("nom", "")))):
                    s["deja"].append(a["mac"])
                    continue
                fini = f"{a.get('nom') or 'Un appareil'} vient de se connecter au Wi-Fi" + ("." if a.get("connu", True) else " (appareil inconnu).")
                break
        elif s["genre"] == "appareil":
            appareils = _appareils_reseau()
            if appareils is None:
                restantes.append(s)
                continue
            a = next((x for x in appareils if x.get("mac") == s["mac"]), None)
            if a is not None and bool(a.get("present")) == s["arrive"]:
                fini = f"{s['nom']} {'vient de se connecter au Wi-Fi' if s['arrive'] else 's’est déconnecté du Wi-Fi'}."
        if fini:
            messages.append(fini)
        else:
            restantes.append(s)
    _surveillances[:] = restantes
    return list(dict.fromkeys(messages))                  # deux surveillances, un seul message identique


def liste_surveillances() -> str:
    if not _surveillances:
        return "Aucune surveillance « préviens-moi quand » en cours."
    return "J'attends : " + " ; ".join(s["texte"] for s in _surveillances) + "."


# ================================================================== 3. il remarque tout seul
_RE_ERREUR = re.compile(r"\b(erreur|error|echec|echoue|failed|failure|exception|crash|plante|fatal|impossible|"
                        r"ne repond pas|not responding|unhandled|stopped working|a cesse de fonctionner|bsod)\b")
_remarques = {"vus": {}, "charge": [], "charge_t": 0.0, "routines": {}, "connus": None, "erreur": None}


# un onglet « Python exception handling » ou un fichier « erreurs.txt » n'est pas une fenêtre d'erreur
_LECTEURS = {"chrome", "msedge", "firefox", "brave", "opera", "code", "cursor", "notepad", "notepad++", "winword",
             "devenv", "pycharm64", "idea64", "discord", "obsidian", "notion", "acrobat", "acrord32", "teams", "ms-teams"}


def est_erreur(fenetre: dict) -> bool:
    titre, proc = _n(fenetre.get("titre", "")), _base(fenetre.get("processus"))
    if not titre or (ignore(proc) and proc != "explorer"):
        return False
    if "ne repond pas" in titre or "not responding" in titre:
        return True
    if not _RE_ERREUR.search(titre):
        return False
    if fenetre.get("classe") == "#32770":                   # vraie boîte de dialogue Windows
        return True
    return proc not in _LECTEURS and bool(_RE_ERREUR.match(titre)) and len(titre) < 80   # titre qui COMMENCE par « Erreur »…


def remarquer_erreur(fenetre: dict, maintenant: float = None):
    t = maintenant or time.time()
    if not fenetre or not est_erreur(fenetre):
        return None
    cle = (fenetre.get("hwnd"), _n(fenetre.get("titre")))
    if t - _remarques["vus"].get(cle, 0) < 600:
        return None
    _remarques["vus"][cle] = t
    _remarques["erreur"] = {"t": t, "titre": fenetre.get("titre", "")[:80], "appli": nom_appli(fenetre.get("processus"))}
    nom = nom_appli(fenetre.get("processus")) or "Une appli"
    if re.search(r"ne repond pas|not responding", cle[1]):
        return f"{nom} ne répond plus. Laisse-lui quelques secondes, ou dis « ferme {nom} » si elle reste bloquée."
    return (f"Une fenêtre d'erreur vient de s'ouvrir ({nom_appli(fenetre.get('processus')) or 'Windows'} : "
            f"« {fenetre.get('titre', '')[:60]} »). Dis « explique l'erreur » et je la lis pour toi.")


def remarquer_charge(cpu: float, ram: float, procs: list, coeurs: int, maintenant: float = None):
    """Processeur ou mémoire au-dessus de 90 % pendant 30 s : nomme l'appli responsable (une fois par 30 min)."""
    t = maintenant or time.time()
    _remarques["charge"] = [x for x in _remarques["charge"] if t - x[0] < 30] + [(t, cpu, ram)]
    serie = _remarques["charge"]
    if len(serie) < 8 or t - serie[0][0] < 21 or t - _remarques["charge_t"] < 1800:
        return None
    cpu_haut = all(x[1] >= 90 for x in serie)
    ram_haute = all(x[2] >= 90 for x in serie)
    if not (cpu_haut or ram_haute):
        return None
    candidats = [p for p in procs if not ignore(p["nom"]) and p["pid"] != os.getpid()]
    if not candidats:
        return None
    if cpu_haut:
        p = max(candidats, key=lambda x: x["cpu"])
        part, quoi = round(p["cpu"] / max(1, coeurs)), "du processeur"
    else:
        p = max(candidats, key=lambda x: x["mem"])
        part, quoi = round(p["mem"]), "de la mémoire"
    _remarques["charge_t"] = t
    nom = nom_appli(p["nom"])
    return (f"Ton PC rame : {nom} utilise {part} % {quoi}. Dis « ferme {nom} » si tu n'en as plus besoin.")


def remarquer_routine(procs: list, routines: dict, aujourd_hui: str):
    """Une appli vient de s'ouvrir et c'est celle qui commence une de tes routines : proposée une fois par jour."""
    noms = {_base(p["nom"]) for p in procs if not ignore(p["nom"])}
    if _remarques["connus"] is None:
        _remarques["connus"] = noms
        return None
    nouveaux = noms - _remarques["connus"]
    _remarques["connus"] = noms
    if not nouveaux:
        return None
    for cle, r in (routines or {}).items():
        etapes = [e for e in (r.get("etapes") or []) if isinstance(e, dict)] if isinstance(r, dict) else []
        premier = next((e for e in etapes if e.get("outil") in ("lancer_application", "ouvrir_projet")), None)
        if not premier or _remarques["routines"].get(cle) == aujourd_hui:
            continue
        cible = _n((premier.get("arguments") or {}).get("nom") or ("code" if premier.get("outil") == "ouvrir_projet" else ""))
        if not cible:
            continue
        if any(cible in _n(nom_appli(n)) or cible == n or _n(nom_appli(n)) in cible for n in nouveaux):
            _remarques["routines"][cle] = aujourd_hui
            nom = r.get("nom") or cle
            return f"Tu viens d'ouvrir {nom_appli(next(iter(nouveaux)))} : je lance ta routine « {nom} » ? Dis « lance {nom} »."
    return None


def expliquer_erreur() -> str:
    vision = getattr(_core, "_vision", None)
    if vision is None:
        return "La vision de l'écran n'est pas disponible ici."
    e = _remarques.get("erreur") or {}
    question = ("Une fenêtre d'erreur est affichée" + (f" ({e.get('appli')} : « {e.get('titre')} »)" if e else "")
                + ". Lis le message, explique simplement ce qu'il veut dire et ce que je peux faire pour régler le problème.")
    return vision.regarder_ecran(question, "fenetre")


# ================================================================== commandes
_RE_STOP = re.compile(r"^(?:(?:hey |dis |ok )?happy[ ,]+)?(?:je m'arrete|je m'en vais|on s'arrete|j'ai fini pour (?:aujourd'hui|ce soir)|"
                      r"memorise mon (?:poste|bureau|ecran)|sauvegarde mon (?:poste|bureau|espace de travail)|"
                      r"garde mon (?:poste|bureau) en memoire|souviens[- ]toi de mon (?:poste|bureau))"
                      r"(?: (?:la|ici|pour (?:ce soir|aujourd'hui|l'instant|le moment)|de travailler|pour aujourd'hui))?$")
_RE_REPRISE = re.compile(r"^(?:(?:hey |dis |ok )?happy[ ,]+)?(?:on reprend|on s'y remet|"
                         r"reprends? (?:mon|le) (?:travail|poste|bureau)|remets? (?:mon|le) (?:poste|bureau)(?: en place)?|"
                         r"reprends? (?:la )?ou (?:je|on) (?:m'etais|s'etait|en etais|en etait) (?:arrete)?|on reprend ou on en etait)"
                         r"(?: le travail| comme sur l'autre pc| la)?$")
_RE_OU = re.compile(r"^(?:(?:hey |dis |ok )?happy[ ,]+)?(?:ou (?:j'en|on en) etais|ou j'en suis rest[ee]|c'etait quoi mon poste)")
_RE_LISTE = re.compile(r"(?:quelles? (?:sont les )?surveillances? (?:en cours|actives?)|tu attends quoi pour moi|"
                       r"qu'est[- ]ce que tu attends(?: pour moi)?)")
_RE_ANNULE = re.compile(r"^(?:(?:hey |dis |ok )?happy[ ,]+)?(?:annule|arrete|supprime|oublie) (?:les|la|toutes les) surveillances?(?: en cours)?$")
_RE_EXPLIQUE = re.compile(r"^(?:(?:hey |dis |ok )?happy[ ,]+)?(?:explique(?:[- ]moi)? (?:l'|cette )erreur|c'est quoi (?:cette|l') erreur|"
                          r"lis(?:[- ]moi)? (?:l'|cette )erreur)")


def repondre(texte: str):
    n = _n(texte).strip(" .!?")
    if _RE_STOP.match(n):
        return memoriser(manuel=True)
    if _RE_REPRISE.match(n):
        return reprendre()
    if _RE_OU.match(n):
        return ou_j_en_etais()
    if _RE_ANNULE.match(n):
        k = len(_surveillances)
        _surveillances.clear()
        return f"{k} surveillance{'s' if k > 1 else ''} annulée{'s' if k > 1 else ''}." if k else "Aucune surveillance en cours."
    if _RE_LISTE.search(n):
        return liste_surveillances()
    if _RE_EXPLIQUE.match(n):
        return expliquer_erreur()
    m = _RE_QUAND.match(n)
    if m and _RE_HAPPY_FINI.match(m.group(2)):          # il parle de HAPPY : la fin de ses travaux est annoncée d'elle-même
        travaux = sys.modules.get("happy_orchestrateur")
        if travaux is not None and travaux.instantane()["actives"]:
            return "D'accord, je te préviens dès que j'ai fini."
        return "Je n'ai rien en cours en ce moment."
    if m:
        r = ajouter_surveillance(m.group(2))
        # formulation non reconnue (ou vraie question : « dis-moi quand est le match ») : l'IA prend la main,
        # avec l'outil prevenir_quand si c'est bien une surveillance
        return None if r.startswith("Je n'ai pas compris quoi attendre") else r
    return None


def traiter_reflexe(t: str, original: str = ""):
    return repondre(original or t)


# ================================================================== boucle
def _un_tour(t: float):
    for message in verifier_surveillances(t):
        _alerter(message, urgent=True)                    # aussi sur le téléphone : on n'est pas toujours devant le PC
    if not _core.CONFIG.get("poste_remarques", True):
        return
    try:
        m = remarquer_erreur(_avant(), t)
        if m:
            _alerter(m)
        cpu, ram, coeurs = _charge()
        procs = _processus()
        m = remarquer_charge(cpu, ram, procs, coeurs, t)
        if m:
            _alerter(m)
        r = getattr(_core, "_routines", None)
        m = remarquer_routine(procs, r._lire() if r is not None else {}, time.strftime("%Y-%m-%d", time.localtime(t)))
        if m:
            _alerter(m)
    except Exception:
        _core.logger.exception("Remarques du mode PC en échec.")


def _boucle(arret: threading.Event):
    arret.wait(30)
    dernier = 0.0
    while not arret.is_set():
        t = time.time()
        _un_tour(t)
        if t - dernier >= PAS_AUTO_S:
            dernier = t
            try:
                memoriser()
            except Exception:
                _core.logger.exception("Instantané du poste de travail impossible.")
        arret.wait(PAS_BOUCLE_S)


# ================================================================== outils pour l'IA (n'importe quelle formulation)
GENRES = {"telechargement": lambda c: "le telechargement est fini",
          "calcul": lambda c: "le pc a fini de calculer",
          "appli_fermee": lambda c: f"{c} se ferme",
          "appareil_arrive": lambda c: f"{c} arrive",
          "appareil_part": lambda c: f"{c} part",
          "nouvel_appareil": lambda c: "un appareil se connecte",
          "nouveau_telephone": lambda c: "un telephone se connecte"}


def prevenir_quand(genre: str, cible: str = "") -> str:
    f = GENRES.get(str(genre or "").strip())
    if f is None:
        return "Genre inconnu. Genres possibles : " + ", ".join(GENRES) + "."
    cible = re.sub(r"[^\w' .-]", "", str(cible or ""))[:40].strip()
    if genre in ("appli_fermee", "appareil_arrive", "appareil_part") and not cible:
        return "Précise quelle appli ou quel appareil."
    return ajouter_surveillance(f(cible))


def _schema(nom, description, props=None, requis=()):
    return {"type": "function", "function": {"name": nom, "description": description,
            "parameters": {"type": "object", "properties": props or {}, "required": list(requis)}}}


OUTILS = [
    (prevenir_quand, _schema("prevenir_quand",
        "Prévient l'utilisateur UNE fois (PC + téléphone) quand quelque chose arrive sur son PC ou son Wi-Fi : fin d'un "
        "téléchargement, fin d'un calcul / rendu / compilation / installation, fermeture d'une appli, arrivée ou départ "
        "d'un appareil précis, ou de n'importe quel appareil / téléphone sur le réseau de la maison. À utiliser pour toute "
        "demande du genre « préviens-moi / dis-moi / alerte-moi quand… », quelle que soit la formulation.",
        {"genre": {"type": "string", "enum": list(GENRES),
                   "description": "telechargement, calcul, appli_fermee (cible = l'appli), appareil_arrive / appareil_part "
                                  "(cible = nom de l'appareil tel qu'affiché dans le réseau), nouvel_appareil, nouveau_telephone."},
         "cible": {"type": "string", "description": "Nom de l'appli ou de l'appareil, si le genre en demande un."}}, ("genre",))),
    (liste_surveillances, _schema("lister_attentes", "Les surveillances « préviens-moi quand » en cours.")),
    (lambda: (len(_surveillances), _surveillances.clear())[0] and "Surveillances annulées." or "Aucune surveillance en cours.",
     _schema("annuler_attentes", "Annule toutes les surveillances « préviens-moi quand » en cours.")),
    (lambda: memoriser(manuel=True), _schema("memoriser_poste",
        "Mémorise le poste de travail (applis ouvertes, place des fenêtres, documents) quand l'utilisateur s'arrête, part, "
        "fait une pause ou veut retrouver son bureau plus tard, ici ou sur son autre PC.")),
    (reprendre, _schema("reprendre_poste",
        "Rouvre les applis et documents du dernier poste mémorisé (ce PC ou l'autre PC relié) et remet les fenêtres en "
        "place : « on reprend », « remets tout comme hier », « je reprends mon travail »…")),
    (ou_j_en_etais, _schema("decrire_dernier_poste", "Décrit le dernier poste de travail mémorisé (où l'utilisateur en était).")),
    (expliquer_erreur, _schema("expliquer_erreur_ecran",
        "Lit la fenêtre d'erreur affichée à l'écran et explique quoi faire (message d'erreur, appli qui plante).")),
]
_NOMS_OUTILS = ("prevenir_quand", "lister_attentes", "annuler_attentes", "memoriser_poste", "reprendre_poste",
                "decrire_dernier_poste", "expliquer_erreur_ecran")
MOTIF_OUTILS = (r"pr[ée]vien|avertis|alerte|signale|notifie|signe|rejoin|\bbox\b|quelqu'un|dis[- ]moi (quand|d[èe]s|si|lorsqu)|d[èe]s que|quand |lorsqu|"
                r"surveill|reprend|reprise|m'arr[êe]t|j'arr[êe]t|pause|je (pars|m'en vais|file)|[àa] demain|bureau|poste|"
                r"fen[êe]tre|erreur|bug|plant|bloqu|r[ée]pond plus|t[ée]l[ée]charg|calcul|rendu|compil|export|install|"
                r"connect|wi-?fi|r[ée]seau|appareil|t[ée]l[ée]phone|comme (hier|avant|ce matin)|o[ùu] j'en")


def enregistrer(core):
    global _core
    _core = core
    deja = {t["function"]["name"] for t in core.TOOLS}
    for (f, schema), nom in zip(OUTILS, _NOMS_OUTILS):
        assert schema["function"]["name"] == nom
        core.OUTILS_DISPONIBLES[nom] = (lambda _f=f, **kw: _f(**{k: v for k, v in kw.items()
                                                                if k in _f.__code__.co_varnames[:_f.__code__.co_argcount]}))
        if nom not in deja:
            core.TOOLS.append(schema)
    if isinstance(getattr(core, "GROUPES_OUTILS_MODULES", None), list):
        core.GROUPES_OUTILS_MODULES.append((MOTIF_OUTILS, set(_NOMS_OUTILS)))
    if isinstance(getattr(core, "OUTILS_DISTANT", None), set):          # depuis le téléphone : attendre, oui ; rouvrir des applis, non
        core.OUTILS_DISTANT |= {"prevenir_quand", "lister_attentes", "annuler_attentes", "decrire_dernier_poste"}
    core.MODULES.append(sys.modules[__name__])
    core.INTERCEPTEURS_QUESTION.append(repondre)
    core.CONFIG.setdefault("poste_remarques", True)
    partages = getattr(core, "PARTAGES_GROUPE", None)
    if isinstance(partages, dict):
        partages["poste"] = (exporter_groupe, fusionner_groupe)
    if WINDOWS and not os.environ.get("JARVIS_TEST"):
        threading.Thread(target=_boucle, args=(threading.Event(),), daemon=True, name="happy-poste").start()
