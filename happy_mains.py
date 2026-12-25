"""
H.A.P.P.Y. -- LES YEUX ET LES MAINS SUR WINDOWS
================================================
Ce que happy_copilote.py utilise pour voir et manipuler l'écran. Aucune décision ici : ce module
lit et exécute, les règles de sécurité sont dans happy_copilote.py.

    * VOIR : la liste des boutons, champs et textes de la fenêtre (UI Automation, ce que lisent les
      lecteurs d'écran), et une image de la fenêtre quand la liste ne suffit pas ;
    * AGIR : souris, clavier, molette, collage. Le presse-papiers retrouve son texte après un collage ;
    * la valeur d'un champ de mot de passe n'est jamais lue.

Toutes les positions sont en pixels RÉELS, quel que soit l'agrandissement de Windows (125 %, 150 %).
Windows seulement : ailleurs, disponible() répond non.
"""
import ctypes
import os
import re
import sys
import threading
import time

WINDOWS = sys.platform.startswith("win")
_fil = threading.local()                  # un accès UI Automation par fil d'exécution (règle de COM)
_injecte = {"echap": 0.0}                 # Échap envoyé par HAPPY : à ne pas prendre pour le tien
TYPES = {50000: "bouton", 50002: "case", 50003: "liste déroulante", 50004: "champ", 50005: "lien", 50007: "élément",
         50011: "menu", 50013: "choix", 50015: "curseur", 50019: "onglet", 50020: "texte", 50024: "élément",
         50025: "zone", 50029: "élément", 50030: "document", 50031: "bouton", 50035: "colonne", 50006: "image"}
CLIQUABLES = {"bouton", "case", "liste déroulante", "champ", "lien", "élément", "menu", "choix", "curseur", "onglet", "document", "colonne"}
_LENTS = {"chrome", "msedge", "firefox", "brave", "opera", "vivaldi", "discord", "slack", "teams", "ms-teams", "code", "whatsapp", "spotify"}


class Bloque(RuntimeError):
    """Windows refuse l'action (fenêtre lancée en administrateur, session verrouillée...)."""


if WINDOWS:
    import ctypes.wintypes as wt

    _U = ctypes.WinDLL("user32", use_last_error=True)
    _K = ctypes.WinDLL("kernel32", use_last_error=True)

    class _SOURIS(ctypes.Structure):
        _fields_ = [("dx", wt.LONG), ("dy", wt.LONG), ("donnee", wt.DWORD), ("drapeaux", wt.DWORD), ("t", wt.DWORD), ("extra", ctypes.c_size_t)]

    class _CLAVIER(ctypes.Structure):
        _fields_ = [("vk", wt.WORD), ("scan", wt.WORD), ("drapeaux", wt.DWORD), ("t", wt.DWORD), ("extra", ctypes.c_size_t)]

    class _UNION(ctypes.Union):
        _fields_ = [("mi", _SOURIS), ("ki", _CLAVIER)]

    class _ENTREE(ctypes.Structure):
        _fields_ = [("type", wt.DWORD), ("u", _UNION)]

    class _ECRAN(ctypes.Structure):
        _fields_ = [("taille", wt.DWORD), ("tout", wt.RECT), ("utile", wt.RECT), ("drapeaux", wt.DWORD)]

    _U.SendInput.argtypes = [wt.UINT, ctypes.POINTER(_ENTREE), ctypes.c_int]
    _U.WindowFromPoint.argtypes, _U.WindowFromPoint.restype = [wt.POINT], wt.HWND
    _U.GetAncestor.argtypes, _U.GetAncestor.restype = [wt.HWND, wt.UINT], wt.HWND
    _U.GetForegroundWindow.restype = wt.HWND
    _U.GetWindowThreadProcessId.argtypes = [wt.HWND, ctypes.POINTER(wt.DWORD)]
    _U.GetWindowRect.argtypes = [wt.HWND, ctypes.POINTER(wt.RECT)]
    _U.GetClassNameW.argtypes = [wt.HWND, wt.LPWSTR, ctypes.c_int]
    _U.GetWindowTextW.argtypes = [wt.HWND, wt.LPWSTR, ctypes.c_int]
    _U.IsWindow.argtypes = _U.IsIconic.argtypes = _U.IsWindowVisible.argtypes = _U.SetForegroundWindow.argtypes = [wt.HWND]
    _U.ShowWindow.argtypes = [wt.HWND, ctypes.c_int]
    _U.MonitorFromWindow.argtypes, _U.MonitorFromWindow.restype = [wt.HWND, wt.DWORD], ctypes.c_void_p
    _U.GetMonitorInfoW.argtypes = [ctypes.c_void_p, ctypes.POINTER(_ECRAN)]
    _U.GetAsyncKeyState.restype = ctypes.c_short
    _U.OpenClipboard.argtypes = [wt.HWND]
    _U.GetClipboardData.argtypes, _U.GetClipboardData.restype = [wt.UINT], ctypes.c_void_p
    _U.SetClipboardData.argtypes, _U.SetClipboardData.restype = [wt.UINT, ctypes.c_void_p], ctypes.c_void_p
    _K.GlobalAlloc.argtypes, _K.GlobalAlloc.restype = [wt.UINT, ctypes.c_size_t], ctypes.c_void_p
    _K.GlobalLock.argtypes, _K.GlobalLock.restype = [ctypes.c_void_p], ctypes.c_void_p
    _K.GlobalUnlock.argtypes = [ctypes.c_void_p]


def disponible() -> str:
    """"" si HAPPY peut agir sur ce PC, sinon la raison."""
    if not WINDOWS:
        return "Piloter le PC marche seulement sous Windows pour l'instant."
    try:
        import comtypes  # noqa: F401
    except ImportError:
        return "Il manque le module comtypes : relance build_exe.bat."
    return ""


def pixels_reels():
    """Ce fil d'exécution compte en pixels réels (sinon, à 125 %, HAPPY cliquerait à côté)."""
    if WINDOWS and not getattr(_fil, "ppp", False):
        try:
            f = _U.SetThreadDpiAwarenessContext
            f.argtypes, f.restype = [ctypes.c_void_p], ctypes.c_void_p
            f(ctypes.c_void_p(-4))                                # PER_MONITOR_AWARE_V2
        except AttributeError:
            pass                                                  # Windows 7/8
        _fil.ppp = True


# ============================================================
# FENÊTRES
# ============================================================
def fenetre(hwnd) -> dict:
    """{hwnd, titre, proc, pid, classe, rect} ; {} si la fenêtre n'existe plus."""
    pixels_reels()
    if not hwnd or not _U.IsWindow(hwnd):
        return {}
    import happy_pc
    titre, classe, pid, r = ctypes.create_unicode_buffer(300), ctypes.create_unicode_buffer(120), wt.DWORD(0), wt.RECT()
    _U.GetWindowTextW(hwnd, titre, 300)
    _U.GetClassNameW(hwnd, classe, 120)
    _U.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    _U.GetWindowRect(hwnd, ctypes.byref(r))
    return {"hwnd": int(hwnd), "titre": titre.value, "classe": classe.value, "pid": pid.value,
            "proc": os.path.splitext(happy_pc._nom_processus(pid.value))[0].lower(), "rect": (r.left, r.top, r.right, r.bottom)}


def fenetre_active() -> dict:
    return fenetre(_U.GetForegroundWindow())


def fenetres() -> list:
    """Les fenêtres ouvertes (hors HAPPY et hors fenêtres réduites), de l'avant vers l'arrière."""
    import happy_pc
    pixels_reels()
    return [f for f in (fenetre(h) for h, _t, _p, _n in happy_pc._fenetres_utilisateur() if not _U.IsIconic(h)) if f]


def activer(hwnd) -> bool:
    """Passe la fenêtre devant. Faux si Windows ou l'utilisateur en garde une autre devant."""
    if _U.GetForegroundWindow() == hwnd:
        return True
    if _U.IsIconic(hwnd):
        _U.ShowWindow(hwnd, 9)
    for essai in range(3):
        if essai:
            _envoyer([_touche(0x12, False), _touche(0x12, True)])     # Alt : lève l'interdiction de Windows de changer de fenêtre
        _U.SetForegroundWindow(hwnd)
        time.sleep(0.12)
        if _U.GetForegroundWindow() == hwnd:
            return True
    return False


def fenetre_au_point(x: int, y: int) -> dict:
    pixels_reels()
    h = _U.WindowFromPoint(wt.POINT(int(x), int(y)))
    return fenetre(_U.GetAncestor(h, 2)) if h else {}             # 2 : la fenêtre principale


def zone_ecran(hwnd) -> tuple:
    """(gauche, haut, droite, bas) de l'écran où se trouve la fenêtre."""
    pixels_reels()
    e = _ECRAN(taille=ctypes.sizeof(_ECRAN))
    _U.GetMonitorInfoW(_U.MonitorFromWindow(hwnd, 2), ctypes.byref(e))
    return e.tout.left, e.tout.top, e.tout.right, e.tout.bottom


def zone_utile(rect: tuple) -> tuple:
    """L'écran où se trouve ce rectangle, sans la barre des tâches."""
    pixels_reels()
    e, f = _ECRAN(taille=ctypes.sizeof(_ECRAN)), _U.MonitorFromPoint
    f.argtypes, f.restype = [wt.POINT, wt.DWORD], ctypes.c_void_p
    _U.GetMonitorInfoW(f(wt.POINT((rect[0] + rect[2]) // 2, (rect[1] + rect[3]) // 2), 2), ctypes.byref(e))
    return e.utile.left, e.utile.top, e.utile.right, e.utile.bottom


# ============================================================
# VOIR
# ============================================================
def _uia():
    """(module, automate) UI Automation de ce fil d'exécution."""
    if getattr(_fil, "uia", None) is None:
        import comtypes
        import comtypes.client
        comtypes.CoInitialize()
        mod = comtypes.client.GetModule("UIAutomationCore.dll")
        try:                                                      # Windows 8+ : une application figée ne bloque pas HAPPY
            auto = comtypes.client.CreateObject("{e22ad333-b25f-460c-83d0-0581107395c9}", interface=mod.IUIAutomation2)
            auto.ConnectionTimeout, auto.TransactionTimeout = 2000, 5000
        except Exception:
            auto = comtypes.client.CreateObject("{ff48dba4-60ef-4201-aa87-54103eef594e}", interface=mod.IUIAutomation)
        demande = auto.CreateCacheRequest()
        for p in (30001, 30003, 30005, 30008, 30010, 30011, 30019, 30045):
            demande.AddProperty(p)
        _fil.uia = (mod, auto, demande)
    return _fil.uia


def _decrire(e, cache=True) -> dict:
    lire = (lambda p: e.GetCachedPropertyValue(p)) if cache else (lambda p: e.GetCurrentPropertyValue(p))
    r = e.CachedBoundingRectangle if cache else e.CurrentBoundingRectangle
    secret = bool(lire(30019))
    valeur = "" if secret else lire(30045)
    return {"nom": re.sub(r"\s+", " ", str(lire(30005) or "")).strip()[:300], "type": TYPES.get(lire(30003), "autre"),
            "auto": str(lire(30011) or "")[:60], "actif": bool(lire(30010)), "focus": bool(lire(30008)), "secret": secret,
            "valeur": valeur[:400] if isinstance(valeur, str) else "", "rect": (r.left, r.top, r.right, r.bottom)}


def elements(fen: dict, maxi: int = 400) -> list:
    """Ce que contient la fenêtre, visible à l'écran seulement. [] si l'application ne dit rien d'elle-même."""
    pixels_reels()
    _mod, auto, demande = _uia()
    g, h, d, b = fen["rect"]
    zone = zone_ecran(fen["hwnd"])
    g, h, d, b = max(g, zone[0]), max(h, zone[1]), min(d, zone[2]), min(b, zone[3])
    condition = auto.CreatePropertyCondition(30022, False)       # pas hors écran
    resultat = []
    for essai in (1, 2):
        resultat = []
        trouves = auto.ElementFromHandle(fen["hwnd"]).FindAllBuildCache(4, condition, demande)
        for i in range(min(trouves.Length, 3000)):
            try:
                e = _decrire(trouves.GetElement(i))
            except Exception:
                continue                                          # l'élément a disparu entre-temps
            x1, y1, x2, y2 = e["rect"]
            if e["type"] == "autre" or x2 - x1 < 3 or y2 - y1 < 3 or x2 <= g or x1 >= d or y2 <= h or y1 >= b:
                continue
            resultat.append(e)
            if len(resultat) >= maxi:
                break
        if len(resultat) >= 12 or fen["proc"] not in _LENTS or essai == 2:
            break
        time.sleep(0.8)                                           # navigateurs : la première demande réveille seulement la lecture de la page
    return resultat


def texte(fen: dict, maxi: int = 7000) -> str:
    """Ce qui est écrit dans la fenêtre, lettre pour lettre : le document visible (Word, page web, code…), puis les autres textes affichés."""
    pixels_reels()
    mod, auto, _d = _uia()
    parties, vus = [], set()
    try:
        condition = auto.CreateOrCondition(auto.CreatePropertyCondition(30003, 50030), auto.CreatePropertyCondition(30003, 50004))      # documents et champs
        trouves = auto.ElementFromHandle(fen["hwnd"]).FindAll(4, auto.CreateAndCondition(condition, auto.CreatePropertyCondition(30022, False)))
        for i in range(min(trouves.Length, 12)):
            e = trouves.GetElement(i)
            if e.CurrentIsPassword:
                continue
            try:
                motif = e.GetCurrentPattern(10014).QueryInterface(mod.IUIAutomationTextPattern)
                plages = motif.GetVisibleRanges()
                t = "\n".join(plages.GetElement(k).GetText(maxi) for k in range(min(plages.Length, 200))) or motif.DocumentRange.GetText(maxi)
            except Exception:
                continue                                          # cet élément ne donne pas son texte
            t = re.sub(r"[ \t\xa0\ufffc]+", " ", t.replace("\r", "\n").replace("\x07", " ")).strip()
            if t and not any(t in p for p in parties):
                vus.add(t)
                parties.append(t)
    except Exception:
        pass                                                      # l'application ne se décrit pas : les noms ci-dessous, ou l'image
    connu = "\n".join(parties)
    for e in elements(fen):
        for t in (e["nom"], e["valeur"]):
            if len(t) > 1 and not e["secret"] and t not in vus and t not in connu:
                vus.add(t)
                parties.append(t)
    return re.sub(r"\n{3,}", "\n\n", "\n".join(parties))[:maxi]


def image_fenetre(fen: dict):
    """L'image de la fenêtre même si une autre (celle de HAPPY, par exemple) est posée dessus. None si l'application refuse."""
    from PIL import Image
    pixels_reels()
    g, h, d, b = fen["rect"]
    larg, haut = d - g, b - h
    if larg < 50 or haut < 50 or larg * haut > 40_000_000:
        return None
    G = ctypes.WinDLL("gdi32")
    for f in (G.CreateCompatibleDC, G.CreateCompatibleBitmap, G.SelectObject, _U.GetDC):
        f.restype = ctypes.c_void_p
    ecran = ctypes.c_void_p(_U.GetDC(None))
    dc = ctypes.c_void_p(G.CreateCompatibleDC(ecran))
    bmp = ctypes.c_void_p(G.CreateCompatibleBitmap(ecran, larg, haut))
    avant = ctypes.c_void_p(G.SelectObject(dc, bmp))
    try:
        ok = _U.PrintWindow(wt.HWND(fen["hwnd"]), dc, 2)          # 2 : avec ce que dessine la carte graphique (navigateurs, Office)
        G.SelectObject(dc, avant)
        entete = (ctypes.c_uint32 * 10)(40, larg, (-haut) & 0xFFFFFFFF, 1 | 32 << 16, 0, larg * haut * 4)
        octets = ctypes.create_string_buffer(larg * haut * 4)
        if not ok or not G.GetDIBits(dc, bmp, 0, haut, octets, entete, 0):
            return None
        im = Image.frombuffer("RGB", (larg, haut), octets, "raw", "BGRX", 0, 1).copy()
        return im if any(a != b for a, b in im.resize((64, 64)).getextrema()) else None      # tout noir : l'application a refusé
    finally:
        G.DeleteObject(bmp)
        G.DeleteDC(dc)
        _U.ReleaseDC(None, ecran)


def element_au_point(x: int, y: int) -> dict:
    pixels_reels()
    try:
        return _decrire(_uia()[1].ElementFromPoint(wt.POINT(int(x), int(y))), cache=False)
    except Exception:
        return {}


def element_actif() -> dict:
    """Le champ ou le bouton qui recevrait une touche maintenant ; {} si inconnu."""
    pixels_reels()
    try:
        return _decrire(_uia()[1].GetFocusedElement(), cache=False)
    except Exception:
        return {}


def image(fen: dict):
    """(image PIL, gauche, haut) de la fenêtre."""
    from PIL import ImageGrab
    pixels_reels()
    zone, r = zone_ecran(fen["hwnd"]), fen["rect"]
    g, h, d, b = max(r[0], zone[0]), max(r[1], zone[1]), min(r[2], zone[2]), min(r[3], zone[3])
    if d - g < 50 or b - h < 50:
        g, h, d, b = zone
    return ImageGrab.grab(bbox=(g, h, d, b), all_screens=True).convert("RGB"), g, h


# ============================================================
# SOURIS ET CLAVIER
# ============================================================
_VK = {"ctrl": 0x11, "control": 0x11, "maj": 0x10, "shift": 0x10, "alt": 0x12, "win": 0x5B, "windows": 0x5B,
       "entree": 0x0D, "enter": 0x0D, "return": 0x0D, "tab": 0x09, "tabulation": 0x09, "echap": 0x1B, "esc": 0x1B, "escape": 0x1B,
       "espace": 0x20, "space": 0x20, "retour": 0x08, "backspace": 0x08, "suppr": 0x2E, "delete": 0x2E, "del": 0x2E, "inser": 0x2D,
       "debut": 0x24, "home": 0x24, "fin": 0x23, "end": 0x23, "pageup": 0x21, "pagedown": 0x22, "gauche": 0x25, "left": 0x25,
       "haut": 0x26, "up": 0x26, "droite": 0x27, "right": 0x27, "bas": 0x28, "down": 0x28, **{f"f{i}": 0x6F + i for i in range(1, 13)}}
NOMS = {"control": "ctrl", "shift": "maj", "windows": "win", "enter": "entree", "return": "entree", "tabulation": "tab", "esc": "echap",
        "escape": "echap", "space": "espace", "backspace": "retour", "delete": "suppr", "del": "suppr", "home": "debut", "end": "fin",
        "left": "gauche", "up": "haut", "right": "droite", "down": "bas"}
_ETENDUES = {0x21, 0x22, 0x23, 0x24, 0x25, 0x26, 0x27, 0x28, 0x2D, 0x2E, 0x5B}


def analyser_touches(combo: str) -> list:
    """« Ctrl + Maj + S » -> ["ctrl", "maj", "s"] ; [] si une touche est inconnue."""
    import unicodedata
    t = "".join(c for c in unicodedata.normalize("NFD", str(combo).lower()) if unicodedata.category(c) != "Mn")
    noms = [NOMS.get(n, n) for n in (x.strip().replace("fleche ", "").replace("page ", "page") for x in t.split("+")) if n]
    return noms if noms and all(n in _VK or re.fullmatch(r"[a-z0-9]", n) for n in noms) else []


def _touche(vk: int, relacher: bool):
    e = _ENTREE(type=1)
    e.u.ki = _CLAVIER(vk, _U.MapVirtualKeyW(vk, 0), (2 if relacher else 0) | (1 if vk in _ETENDUES else 0), 0, 0)
    return e


def _envoyer(entrees: list):
    t = (_ENTREE * len(entrees))(*entrees)
    if _U.SendInput(len(entrees), t, ctypes.sizeof(_ENTREE)) != len(entrees):
        raise Bloque("Windows bloque mes actions sur cette fenêtre (elle tourne sans doute en administrateur).")


def _attendre_mains_libres():
    """Ctrl, Maj, Alt ou Windows encore tenus par l'utilisateur transformeraient les lettres en raccourcis."""
    fin = time.time() + 1.5
    while time.time() < fin and any(_U.GetAsyncKeyState(v) & 0x8000 for v in (0x10, 0x11, 0x12, 0x5B, 0x5C)):
        time.sleep(0.03)


def touches(noms: list):
    _attendre_mains_libres()
    codes = [_VK.get(n) or ord(n.upper()) for n in noms]
    if 0x1B in codes:
        _injecte["echap"] = time.time()
    _envoyer([_touche(c, False) for c in codes] + [_touche(c, True) for c in reversed(codes)])


def echap_appuye() -> bool:
    """L'utilisateur appuie sur Échap (pas HAPPY)."""
    return bool(_U.GetAsyncKeyState(0x1B) & 0x8000) and time.time() - _injecte["echap"] > 0.4


def souris() -> tuple:
    pixels_reels()
    p = wt.POINT()
    _U.GetCursorPos(ctypes.byref(p))
    return p.x, p.y


def aller(x: int, y: int):
    """Glisse le curseur jusqu'au point, assez vite pour ne pas attendre, assez lentement pour être suivi des yeux."""
    x0, y0 = souris()
    for i in range(1, 9):
        k = 1 - (1 - i / 8) ** 3
        _U.SetCursorPos(round(x0 + (x - x0) * k), round(y0 + (y - y0) * k))
        time.sleep(0.012)


def cliquer(x: int, y: int, double=False, droit=False):
    _attendre_mains_libres()
    aller(x, y)
    bas, haut = (8, 16) if droit else (2, 4)
    clic = [_ENTREE(type=0), _ENTREE(type=0)]
    clic[0].u.mi = _SOURIS(0, 0, 0, bas, 0, 0)
    clic[1].u.mi = _SOURIS(0, 0, 0, haut, 0, 0)
    _envoyer(clic * (2 if double else 1))


def defiler(x: int, y: int, crans: int):
    aller(x, y)
    e = _ENTREE(type=0)
    e.u.mi = _SOURIS(0, 0, ctypes.c_uint32(-120 * crans).value, 0x0800, 0, 0)
    _envoyer([e])


def taper(texte: str, continuer=lambda: True) -> bool:
    """Tape une ligne de texte, lettre par lettre. S'arrête (faux) dès que continuer() dit non : autre fenêtre devant, Échap."""
    _attendre_mains_libres()
    unites = texte.encode("utf-16-le")
    codes = [int.from_bytes(unites[i:i + 2], "little") for i in range(0, len(unites), 2)]
    for i in range(0, len(codes), 8):
        if not continuer():
            return False
        lot = []
        for c in codes[i:i + 8]:
            for relacher in (0, 2):
                e = _ENTREE(type=1)
                e.u.ki = _CLAVIER(0, c, 4 | relacher, 0, 0)
                lot.append(e)
        _envoyer(lot)
        time.sleep(0.012)
    return True


# ============================================================
# PRESSE-PAPIERS
# ============================================================
def _ouvrir_presse() -> bool:
    for _ in range(20):
        if _U.OpenClipboard(None):
            return True
        time.sleep(0.02)
    return False


def presse_lire():
    """Le texte copié, ou None."""
    if not _ouvrir_presse():
        return None
    try:
        h = _U.GetClipboardData(13)                               # CF_UNICODETEXT
        p = _K.GlobalLock(h) if h else None
        if not p:
            return None
        try:
            return ctypes.wstring_at(p)
        finally:
            _K.GlobalUnlock(h)
    finally:
        _U.CloseClipboard()


def presse_ecrire(texte):
    """Remplace le presse-papiers (None : le vide). Le texte n'entre pas dans l'historique Windows + V."""
    if not _ouvrir_presse():
        raise RuntimeError("Le presse-papiers est occupé par une autre application.")
    try:
        _U.EmptyClipboard()
        if texte is None:
            return
        donnees = texte.encode("utf-16-le") + b"\0\0"
        h = _K.GlobalAlloc(2, len(donnees))
        p = _K.GlobalLock(h)
        ctypes.memmove(p, donnees, len(donnees))
        _K.GlobalUnlock(h)
        _U.SetClipboardData(13, h)
        discret = _U.RegisterClipboardFormatW("ExcludeClipboardContentFromMonitorProcessing")
        if discret:
            _U.SetClipboardData(discret, _K.GlobalAlloc(2, 1))
    finally:
        _U.CloseClipboard()


def coller(texte: str):
    """Colle le texte là où se trouve le curseur, puis remet ce que l'utilisateur avait copié."""
    avant = presse_lire()
    presse_ecrire(texte.replace("\r\n", "\n").replace("\n", "\r\n"))
    try:
        touches(["ctrl", "v"])
        time.sleep(0.35)                                          # l'application lit le presse-papiers un peu après la touche
    finally:
        if avant is not None:
            presse_ecrire(avant)


def lire_tout() -> str:
    """Le texte complet du document où se trouve le curseur (Ctrl+A, Ctrl+C), sans toucher au presse-papiers de l'utilisateur."""
    avant = presse_lire()
    presse_ecrire(None)
    try:
        touches(["ctrl", "a"])
        time.sleep(0.08)
        touches(["ctrl", "c"])
        for _ in range(20):
            time.sleep(0.05)
            texte = presse_lire()
            if texte:
                return texte.replace("\r\n", "\n")
        return ""
    finally:
        if avant is not None:
            presse_ecrire(avant)
