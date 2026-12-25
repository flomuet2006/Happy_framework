"""
H.A.P.P.Y. -- LE RÉACTEUR ARK POSÉ SUR LE BUREAU
=================================================
La petite forme du HUD : un réacteur Ark par-dessus tes fenêtres, à la place du grand panneau.

    * sa couleur dit ce que fait HAPPY : bleu au repos, vert il écoute, or il parle, orange il attend ton « oui » ;
    * un clic ouvre la bulle pour lui écrire, un clic droit le menu, et il se déplace à la souris ;
    * quand HAPPY agit sur ton PC, un trait lumineux relie le réacteur au bouton ou au champ qu'il touche ;
    * les questions s'affichent à côté de lui, avec les boutons Oui et Non. Seul un VRAI clic de souris
      compte : un clic fabriqué par un programme (HAPPY compris) est ignoré.

Dessiné avec Pillow dans des fenêtres Windows translucides, sans page web : rien ne bouge au repos, donc
aucun calcul. Les dessins (dessiner_*) sont séparés de Windows, pour être vérifiables partout.
"""
import ctypes
import math
import os
import queue
import sys
import threading
import time

WINDOWS = sys.platform.startswith("win")
_core = None
TAILLES = {"petit": 64, "moyen": 88, "grand": 124}                # pixels à 100 %
COULEURS = {"veille": (90, 216, 255), "ecoute": (63, 224, 176), "parle": (255, 194, 71), "reflechit": (120, 226, 255),
            "agit": (150, 236, 255), "attente": (255, 150, 60)}
ACTIFS = ("ecoute", "parle", "reflechit", "agit", "attente")
_etat = {"nom": "veille", "niveau": 0.0}
_demandes = queue.Queue()
_calque = {"fil": None, "fenetres": None, "voulu": False, "prete": threading.Event()}
_rappels = {"clic": None, "menu": None, "reponse": None}


# ============================================================
# DESSINS (Pillow seul, sans Windows)
# ============================================================
def _police(taille: int, gras=False):
    from PIL import ImageFont
    dossier = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts")
    langue = getattr(_core, "_langue", None)
    japonais = langue is not None and langue.active() == "ja"     # Segoe UI n'a pas les caractères japonais
    for nom in ("YuGothB.ttc" if gras else "YuGothM.ttc", "meiryo.ttc", "msgothic.ttc") if japonais else ("seguisb.ttf", "segoeuib.ttf") if gras else ("segoeui.ttf",):
        try:
            return ImageFont.truetype(os.path.join(dossier, nom), taille)
        except OSError:
            pass
    return ImageFont.load_default(taille)


def _teinte(c, k):
    return tuple(max(0, min(255, round(v * k))) for v in c)


def _vers_blanc(c, k):
    return tuple(round(v + (255 - v) * k) for v in c)


def dessiner_reacteur(taille: int, nom: str = "veille", phase: float = 0.0, niveau: float = 0.0):
    """Le réacteur Ark : couronne de métal, dix bobines, anneau intérieur et cœur. phase : 0 à 1 (rotation)."""
    from PIL import Image, ImageChops, ImageDraw, ImageFilter
    n = taille * 3                                                # dessiné trois fois plus grand, puis réduit : des bords nets
    c, m = COULEURS.get(nom, COULEURS["veille"]), n / 2
    R = m * 0.80                                                   # le reste est pour le halo
    force = 0.72 if nom == "veille" else 0.9 + 0.1 * niveau
    arc = lambda d, r, a, b, coul, ep: d.arc([m - r, m - r, m + r, m + r], a, b, fill=coul, width=max(1, round(ep)))
    rond = lambda d, r, **o: d.ellipse([m - r, m - r, m + r, m + r], **o)

    corps = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    d = ImageDraw.Draw(corps)
    rond(d, R, fill=(9, 16, 25, 255))
    for i in range(6):                                            # métal brossé : du clair vers le sombre
        rond(d, R - i * R * 0.012, outline=_teinte((150, 172, 190), 1 - i * 0.14) + (255,), width=max(1, round(R * 0.014)))
    rond(d, R * 0.90, outline=(28, 44, 58, 255), width=round(R * 0.03))
    for i in range(30):                                           # graduations
        a = math.radians(i * 12)
        d.line([m + R * 0.885 * math.cos(a), m + R * 0.885 * math.sin(a), m + R * 0.925 * math.cos(a), m + R * 0.925 * math.sin(a)],
               fill=(120, 150, 170, 255), width=max(1, round(R * 0.012)))

    lumiere = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    e = ImageDraw.Draw(lumiere)
    for i in range(10):                                           # les dix bobines, plus fortes au passage de l'onde
        a = i * 36 - 90
        onde = 0.5 + 0.5 * math.cos(math.radians(a + 90 - phase * 360))
        eclat = force if nom == "veille" else 0.55 + 0.45 * onde ** 2
        q = lambda r, da: (m + R * r * math.cos(math.radians(a + da)), m + R * r * math.sin(math.radians(a + da)))
        e.polygon([q(0.61, -12.5), q(0.84, -13.5), q(0.855, 0), q(0.84, 13.5), q(0.61, 12.5)], fill=_vers_blanc(_teinte(c, eclat), 0.45 * eclat) + (255,))
        for da in (-6.5, 0, 6.5):                                 # le fil de cuivre
            e.line([q(0.61, da), q(0.845, da)], fill=_teinte(c, 0.35) + (255,), width=max(1, round(R * 0.016)))
    arc(e, R * 0.555, 0, 360, _teinte(c, 0.95) + (255,), R * 0.028)
    if nom != "veille":
        for deb in (0, 120, 240):
            arc(e, R * 0.49, deb - phase * 360, deb - phase * 360 + 62, _vers_blanc(c, 0.55) + (255,), R * 0.03)
    else:
        arc(e, R * 0.49, 0, 360, _teinte(c, 0.4) + (255,), R * 0.018)
    coeur = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    f = ImageDraw.Draw(coeur)
    r0 = R * (0.36 + 0.07 * niveau)
    for i in range(24):                                           # cœur : du bleu profond au blanc
        t = i / 23
        rond(f, r0 * (1 - t * 0.9), fill=_vers_blanc(_teinte(c, 0.45 + 0.55 * t), t ** 1.5 * 0.96) + (255,))
    lumiere.alpha_composite(coeur)
    corps.alpha_composite(lumiere)

    # halo : la lumière floutée, au quart de la taille (même rendu, bien moins de calcul)
    petit = lumiere.resize((n // 4, n // 4), Image.BILINEAR).filter(ImageFilter.GaussianBlur(R * 0.05))
    halo_alpha = ImageChops.multiply(petit.getchannel("A"), Image.new("L", petit.size, round(255 * min(1, 0.75 * force + 0.25 * niveau)))).resize((n, n), Image.BILINEAR)
    halo = Image.new("RGBA", (n, n), c + (0,))
    halo.putalpha(halo_alpha)
    halo.alpha_composite(corps)
    return halo.resize((taille, taille), Image.LANCZOS)


def rayon_corps(taille: int) -> float:
    return taille / 2 * 0.80


def dessiner_trait(depart: tuple, cible: tuple, progres: float = 1.0, couleur=(150, 236, 255), k: float = 1.0):
    """Le trait lumineux du réacteur (x, y) vers la cible (gauche, haut, droite, bas). Renvoie (image, gauche, haut)."""
    from PIL import Image, ImageDraw, ImageFilter
    g, h, d, b = cible
    cx, cy = (g + d) / 2, (h + b) / 2
    # le trait s'arrête au bord du cadre, du côté du réacteur
    dx, dy = depart[0] - cx, depart[1] - cy
    rap = min(1.0, min(((d - g) / 2 + 5 * k) / abs(dx) if dx else 9, ((b - h) / 2 + 5 * k) / abs(dy) if dy else 9))
    fx, fy = cx + dx * rap, cy + dy * rap
    long = math.hypot(fx - depart[0], fy - depart[1]) or 1
    creux = min(60 * k, long * 0.13)                              # une légère courbe, comme un fil tendu
    mx, my = (depart[0] + fx) / 2 - (fy - depart[1]) / long * creux, (depart[1] + fy) / 2 + (fx - depart[0]) / long * creux
    pts = []
    for i in range(41):
        t = i / 40 * min(1.0, progres)
        pts.append(((1 - t) ** 2 * depart[0] + 2 * t * (1 - t) * mx + t * t * fx, (1 - t) ** 2 * depart[1] + 2 * t * (1 - t) * my + t * t * fy))
    cadre = progres >= 1.0
    marge = 22 * k
    xs, ys = [p[0] for p in pts] + ([g, d] if cadre else []), [p[1] for p in pts] + ([h, b] if cadre else [])
    x0, y0 = math.floor(min(xs) - marge), math.floor(min(ys) - marge)
    l, t_ = math.ceil(max(xs) + marge) - x0, math.ceil(max(ys) + marge) - y0

    def masque(ech, epais, taille):
        im = Image.new("L", taille, 0)
        q = ImageDraw.Draw(im)
        q.line([((x - x0) * ech, (y - y0) * ech) for x, y in pts], fill=255, width=max(1, round(epais * ech)), joint="curve")
        if cadre:
            q.rounded_rectangle([(g - 4 * k - x0) * ech, (h - 4 * k - y0) * ech, (d + 4 * k - x0) * ech, (b + 4 * k - y0) * ech],
                                radius=8 * k * ech, outline=255, width=max(1, round(epais * 0.8 * ech)))
        else:
            q.ellipse([(pts[-1][0] - x0 - 4 * k) * ech, (pts[-1][1] - y0 - 4 * k) * ech, (pts[-1][0] - x0 + 4 * k) * ech, (pts[-1][1] - y0 + 4 * k) * ech], fill=255)
        return im
    net = masque(2, 2.6 * k, (l * 2, t_ * 2)).resize((l, t_), Image.BOX)
    flou = masque(0.5, 9 * k, (max(1, l // 2), max(1, t_ // 2))).filter(ImageFilter.GaussianBlur(3.2 * k)).resize((l, t_), Image.BILINEAR)
    sortie = Image.new("RGBA", (l, t_), tuple(couleur) + (0,))
    sortie.putalpha(flou.point(lambda v: round(v * 0.6)))
    blanc = Image.new("RGBA", (l, t_), _vers_blanc(couleur, 0.7) + (0,))
    blanc.putalpha(net)
    sortie.alpha_composite(blanc)
    return sortie, x0, y0


def _lignes(texte: str, police, largeur: int, maxi: int) -> list:
    lignes, courante = [], ""
    for mot in " ".join(str(texte).split()).split(" "):
        while police.getlength(mot) > largeur:                    # un mot plus long que la bulle (adresse, chemin)
            n = max(1, int(len(mot) * largeur / police.getlength(mot)))
            lignes.append((courante + " " + mot[:n]).strip() if not courante else courante)
            courante, mot = ("", mot[n:]) if len(lignes[-1]) <= n + 1 and lignes[-1].endswith(mot[:n]) else ("", mot)
        essai = (courante + " " + mot).strip()
        if police.getlength(essai) <= largeur:
            courante = essai
        else:
            lignes.append(courante)
            courante = mot
    lignes.append(courante)
    if len(lignes) > maxi:
        lignes = lignes[:maxi]
        while lignes[-1] and police.getlength(lignes[-1] + "…") > largeur:
            lignes[-1] = lignes[-1][:-1]
        lignes[-1] += "…"
    return lignes


def dessiner_carte(texte: str, titre: str = "", boutons=(), pied: str = "", k: float = 1.0, survol: str = ""):
    """La bulle à côté du réacteur. Renvoie (image, {bouton: (gauche, haut, droite, bas)})."""
    from PIL import Image, ImageDraw
    px = lambda v: max(1, round(v * k))
    p_titre, p_texte, p_pied = _police(px(11), True), _police(px(15)), _police(px(12))
    lignes = _lignes(texte, p_texte, px(290), 7)
    larg = max([p_texte.getlength(l) for l in lignes] + [p_titre.getlength(titre.upper()), p_pied.getlength(pied), px(190) if boutons else 0])
    L = round(larg) + px(32)
    y_texte = px(14) + (px(19) if titre else 0)
    y_boutons = y_texte + len(lignes) * px(21) + (px(10) if boutons else 0)
    y_pied = y_boutons + (px(36) if boutons else 0) + (px(7) if pied else 0)
    H = y_pied + (px(17) if pied else 0) + px(13)
    im = Image.new("RGBA", (L, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    accent = COULEURS["attente"] if boutons else COULEURS["veille"]
    d.rounded_rectangle([0, 0, L - 1, H - 1], radius=px(12), fill=(7, 21, 34, 244), outline=accent + (200,), width=px(1))
    if titre:
        d.text((px(16), px(12)), titre.upper(), font=p_titre, fill=accent + (255,))
    for i, l in enumerate(lignes):
        d.text((px(16), y_texte + i * px(21)), l, font=p_texte, fill=(226, 247, 255, 255))
    zones, x = {}, px(16)
    for j, nom in enumerate(boutons):
        w = max(px(86), round(p_texte.getlength(nom)) + px(28))
        z = (x, y_boutons, x + w, y_boutons + px(34))
        plein = j == 0
        fond = _vers_blanc(accent, 0.25 if survol == nom else 0) if plein else ((36, 58, 78) if survol == nom else (17, 36, 52))
        d.rounded_rectangle(z, radius=px(9), fill=fond + (255,), outline=accent + (255,) if plein else (90, 130, 155, 255), width=px(1))
        d.text(((z[0] + z[2]) / 2, (z[1] + z[3]) / 2), nom, font=p_texte, fill=(12, 20, 28, 255) if plein else (226, 247, 255, 255), anchor="mm")
        zones[nom] = z
        x += w + px(10)
    if pied:
        d.text((px(16), y_pied), pied, font=p_pied, fill=(160, 188, 206, 255))
    return im, zones


def placer_carte(reacteur: tuple, taille_carte: tuple, zone: tuple, eviter=None, marge: int = 8) -> tuple:
    """(x, y) de la bulle : à côté du réacteur, dans l'écran, sans couvrir la cible (eviter) si c'est possible."""
    g, h, d, b = reacteur
    w, t = taille_carte
    cx, cy = (g + d) // 2, (h + b) // 2
    essais = [(g - w - marge, cy - t // 2), (d + marge, cy - t // 2), (cx - w // 2, b + marge), (cx - w // 2, h - t - marge),
              (g - w - marge, b + marge), (d + marge, b + marge), (g - w - marge, h - t - marge), (d + marge, h - t - marge)]
    borner = lambda x, y: (max(zone[0] + 4, min(x, zone[2] - w - 4)), max(zone[1] + 4, min(y, zone[3] - t - 4)))
    croise = lambda x, y, r: r and x < r[2] + 6 and x + w > r[0] - 6 and y < r[3] + 6 and y + t > r[1] - 6
    possibles = [borner(*e) for e in essais]
    libres = [p for p in possibles if not croise(*p, reacteur)] or possibles
    return next((p for p in libres if not croise(*p, eviter)), libres[0])


# ============================================================
# FENÊTRES TRANSLUCIDES (Windows)
# ============================================================
if WINDOWS:
    import ctypes.wintypes as wt

    _U = ctypes.WinDLL("user32", use_last_error=True)
    _G = ctypes.WinDLL("gdi32", use_last_error=True)
    _K = ctypes.WinDLL("kernel32", use_last_error=True)
    _LRESULT = ctypes.c_ssize_t
    _PROC = ctypes.WINFUNCTYPE(_LRESULT, wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM)

    class _CLASSE(ctypes.Structure):
        _fields_ = [("style", wt.UINT), ("proc", _PROC), ("a", ctypes.c_int), ("b", ctypes.c_int), ("inst", wt.HINSTANCE), ("icone", wt.HANDLE),
                    ("curseur", wt.HANDLE), ("fond", wt.HANDLE), ("menu", wt.LPCWSTR), ("nom", wt.LPCWSTR)]

    class _BMI(ctypes.Structure):
        _fields_ = [("taille", wt.DWORD), ("l", wt.LONG), ("h", wt.LONG), ("plans", wt.WORD), ("bits", wt.WORD), ("comp", wt.DWORD),
                    ("octets", wt.DWORD), ("x", wt.LONG), ("y", wt.LONG), ("c1", wt.DWORD), ("c2", wt.DWORD), ("coul", wt.DWORD * 3)]

    class _MELANGE(ctypes.Structure):
        _fields_ = [("op", ctypes.c_ubyte), ("drap", ctypes.c_ubyte), ("alpha", ctypes.c_ubyte), ("format", ctypes.c_ubyte)]

    class _SOURCE(ctypes.Structure):
        _fields_ = [("appareil", ctypes.c_int), ("origine", ctypes.c_int)]

    _U.DefWindowProcW.argtypes, _U.DefWindowProcW.restype = [wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM], _LRESULT
    _U.CreateWindowExW.argtypes = [wt.DWORD, wt.LPCWSTR, wt.LPCWSTR, wt.DWORD] + [ctypes.c_int] * 4 + [wt.HWND, wt.HMENU, wt.HINSTANCE, ctypes.c_void_p]
    _U.CreateWindowExW.restype = wt.HWND
    _U.UpdateLayeredWindow.argtypes = [wt.HWND, wt.HDC, ctypes.POINTER(wt.POINT), ctypes.POINTER(wt.SIZE), wt.HDC, ctypes.POINTER(wt.POINT),
                                       wt.DWORD, ctypes.POINTER(_MELANGE), wt.DWORD]
    _U.SetWindowPos.argtypes = [wt.HWND, wt.HWND] + [ctypes.c_int] * 4 + [wt.UINT]
    _U.ShowWindow.argtypes = [wt.HWND, ctypes.c_int]
    _U.DestroyWindow.argtypes = _U.SetForegroundWindow.argtypes = [wt.HWND]
    _U.GetDC.argtypes, _U.GetDC.restype = [wt.HWND], wt.HDC
    _U.ReleaseDC.argtypes = [wt.HWND, wt.HDC]
    _U.LoadCursorW.argtypes, _U.LoadCursorW.restype = [wt.HINSTANCE, ctypes.c_void_p], wt.HANDLE
    _U.MonitorFromPoint.argtypes, _U.MonitorFromPoint.restype = [wt.POINT, wt.DWORD], ctypes.c_void_p
    _U.SetWindowDisplayAffinity.argtypes = [wt.HWND, wt.DWORD]
    _U.CreatePopupMenu.restype = wt.HMENU
    _U.AppendMenuW.argtypes = [wt.HMENU, wt.UINT, ctypes.c_size_t, wt.LPCWSTR]
    _U.TrackPopupMenu.argtypes = [wt.HMENU, wt.UINT, ctypes.c_int, ctypes.c_int, ctypes.c_int, wt.HWND, ctypes.c_void_p]
    _U.DestroyMenu.argtypes = [wt.HMENU]
    _G.CreateCompatibleDC.argtypes, _G.CreateCompatibleDC.restype = [wt.HDC], wt.HDC
    _G.CreateDIBSection.argtypes = [wt.HDC, ctypes.POINTER(_BMI), wt.UINT, ctypes.POINTER(ctypes.c_void_p), wt.HANDLE, wt.DWORD]
    _G.CreateDIBSection.restype = wt.HBITMAP
    _G.SelectObject.argtypes, _G.SelectObject.restype = [wt.HDC, wt.HANDLE], wt.HANDLE
    _G.DeleteObject.argtypes = [wt.HANDLE]
    _G.DeleteDC.argtypes = [wt.HDC]
    _K.GetModuleHandleW.argtypes, _K.GetModuleHandleW.restype = [wt.LPCWSTR], wt.HMODULE


def _vrai_clic() -> bool:
    """Le message souris en cours vient-il d'un vrai appareil ? (Un clic fabriqué par un programme ne peut pas dire « oui ».)"""
    try:
        s = _SOURCE()
        return not (_U.GetCurrentInputMessageSource(ctypes.byref(s)) and s.origine == 2)      # 2 : IMO_INJECTED
    except AttributeError:
        return True                                               # Windows 7


class _Fenetres:
    """Le réacteur, le trait et la bulle. Tout se passe dans un seul fil d'exécution (règle de Windows)."""
    NOM = "HappyReacteur"

    def __init__(self):
        import happy_mains
        happy_mains.pixels_reels()
        self.trait = self.reacteur = self.carte = None            # Windows envoie déjà des messages pendant la création
        self.proc = _PROC(self._message)
        inst = _K.GetModuleHandleW(None)
        c = _CLASSE(proc=self.proc, inst=inst, nom=self.NOM, curseur=_U.LoadCursorW(None, 32649))        # la main
        _U.RegisterClassW(ctypes.byref(c))
        base = 0x80000 | 0x80 | 0x8 | 0x08000000                  # translucide, hors barre des tâches, devant, ne prend jamais le clavier
        creer = lambda ex: _U.CreateWindowExW(base | ex, self.NOM, "HAPPY Réacteur", 0x80000000, 0, 0, 1, 1, None, None, inst, None)
        self.trait, self.reacteur, self.carte = creer(0x20), creer(0), creer(0)                          # 0x20 : les clics traversent le trait
        self.k = max(1.0, _U.GetDpiForSystem() / 96)
        self.rect = (0, 0, 1, 1)
        self.visible = False
        self.prise = None
        self.contenu, self.zones, self.survol, self.rect_carte = None, {}, "", None
        self.cible, self.debut_trait = None, 0.0
        self.phase, self.dernier = 0.0, None

    # ---- dessin vers l'écran
    def peindre(self, hwnd, image, x, y, montrer=True):
        l, h = image.size
        ecran, bits = _U.GetDC(None), ctypes.c_void_p()
        mem = _G.CreateCompatibleDC(ecran)
        bmi = _BMI(taille=40, l=l, h=-h, plans=1, bits=32)
        bmp = _G.CreateDIBSection(ecran, ctypes.byref(bmi), 0, ctypes.byref(bits), None, 0)
        donnees = image.convert("RGBa").tobytes("raw", "BGRa")    # couleurs déjà multipliées par l'opacité, comme Windows le demande
        ctypes.memmove(bits, donnees, len(donnees))
        ancien = _G.SelectObject(mem, bmp)
        _U.UpdateLayeredWindow(hwnd, ecran, ctypes.byref(wt.POINT(int(x), int(y))), ctypes.byref(wt.SIZE(l, h)), mem,
                               ctypes.byref(wt.POINT(0, 0)), 0, ctypes.byref(_MELANGE(0, 0, 255, 1)), 2)
        _G.SelectObject(mem, ancien)
        _G.DeleteObject(bmp)
        _G.DeleteDC(mem)
        _U.ReleaseDC(None, ecran)
        if montrer:
            _U.SetWindowPos(hwnd, wt.HWND(-1), 0, 0, 0, 0, 0x0053)                                       # devant, sans prendre le clavier

    def zone(self, x, y) -> tuple:
        import happy_mains
        e = happy_mains._ECRAN(taille=ctypes.sizeof(happy_mains._ECRAN))
        happy_mains._U.GetMonitorInfoW(_U.MonitorFromPoint(wt.POINT(int(x), int(y)), 2), ctypes.byref(e))
        return e.utile.left, e.utile.top, e.utile.right, e.utile.bottom

    def montrer(self):
        t = round(TAILLES.get(_core.CONFIG.get("hud_reacteur_taille"), 88) * self.k)
        x, y = _core.CONFIG.get("hud_reacteur_x"), _core.CONFIG.get("hud_reacteur_y")
        if not isinstance(x, int) or not isinstance(y, int):
            z = self.zone(0, 0)
            x, y = z[2] - t - round(18 * self.k), z[1] + round(18 * self.k)
        z = self.zone(x + t // 2, y + t // 2)                     # écran débranché, définition changée : ramené dans l'écran
        x, y = max(z[0], min(x, z[2] - t)), max(z[1], min(y, z[3] - t))
        self.rect, self.visible, self.dernier = (x, y, x + t, y + t), True, None
        self.dessiner()

    def cacher(self):
        self.visible, self.cible, self.contenu = False, None, None
        for h in (self.trait, self.carte, self.reacteur):
            _U.ShowWindow(h, 0)

    def dessiner(self):
        nom, niveau = _etat["nom"], round(_etat["niveau"], 1)
        cle = (nom, niveau if nom in ("parle", "ecoute") else 0, self.phase if nom in ACTIFS else 0, self.rect)
        if self.visible and cle != self.dernier:                  # rien n'a changé : rien n'est redessiné
            self.dernier = cle
            self.peindre(self.reacteur, dessiner_reacteur(self.rect[2] - self.rect[0], nom, cle[2], cle[1]), self.rect[0], self.rect[1])

    def viser(self, cible):
        self.cible = cible
        if not cible:
            _U.ShowWindow(self.trait, 0)
            return
        centre = ((self.rect[0] + self.rect[2]) / 2, (self.rect[1] + self.rect[3]) / 2)
        cx, cy = (cible[0] + cible[2]) / 2, (cible[1] + cible[3]) / 2
        dist = math.hypot(cx - centre[0], cy - centre[1]) or 1
        r = rayon_corps(self.rect[2] - self.rect[0])
        depart = (centre[0] + (cx - centre[0]) / dist * r, centre[1] + (cy - centre[1]) / dist * r)
        for p in (0.35, 0.75, 1.0):                               # il se tend vers sa cible
            t0 = time.perf_counter()
            im, x, y = dessiner_trait(depart, cible, p, COULEURS["attente" if _etat["nom"] == "attente" else "agit"], self.k)
            self.peindre(self.trait, im, x, y)
            time.sleep(max(0, 0.03 - (time.perf_counter() - t0)))
        if self.contenu:
            self.placer_la_carte()

    def ecrire(self, contenu):
        self.contenu, self.survol = contenu, ""
        if not contenu:
            _U.ShowWindow(self.carte, 0)
            return
        self.placer_la_carte()

    def placer_la_carte(self):
        im, self.zones = dessiner_carte(k=self.k, survol=self.survol, **{c: v for c, v in self.contenu.items() if c != "noms"})
        x, y = placer_carte(self.rect, im.size, self.zone(*self.rect[:2]), self.cible, round(8 * self.k))
        self.rect_carte = (x, y, x + im.size[0], y + im.size[1])
        self.peindre(self.carte, im, x, y)

    # ---- souris
    def _message(self, hwnd, msg, wp, lp):
        try:
            if msg == 0x21:                                       # WM_MOUSEACTIVATE : la fenêtre où tu travailles garde le clavier
                return 3
            if hwnd == self.reacteur and msg in (0x201, 0x200, 0x205):
                self._souris_reacteur(msg)
                return 0
            if hwnd == self.carte and msg in (0x200, 0x201):
                x, y = ctypes.c_short(lp & 0xFFFF).value, ctypes.c_short(lp >> 16 & 0xFFFF).value
                sur = next((n for n, z in self.zones.items() if z[0] <= x < z[2] and z[1] <= y < z[3]), "")
                if msg == 0x201 and sur and _vrai_clic():
                    self._appeler("reponse", (self.contenu or {}).get("noms", {}).get(sur, sur))
                elif msg == 0x200 and sur != self.survol:
                    self.survol = sur
                    self.placer_la_carte()
                return 0
        except Exception:
            _core.logger.exception("Réacteur : message de Windows en échec.")
        return _U.DefWindowProcW(hwnd, msg, wp, lp)

    def _souris_reacteur(self, msg):
        import happy_mains
        x, y = happy_mains.souris()
        if msg == 0x201:
            gauche = 2 if _U.GetSystemMetrics(23) else 1          # boutons de la souris inversés pour un gaucher
            self.prise = (x, y, self.rect, False, gauche)
        elif msg == 0x205:
            self._menu(x, y)

    def suivre_la_main(self):
        """Le réacteur tenu suit la souris. On regarde le bouton plutôt que les messages : Windows ne les envoie pas à une fenêtre
        qui ne prend jamais le clavier, dès que la souris en sort."""
        import happy_mains
        x, y = happy_mains.souris()
        x0, y0, r, bouge, bouton = self.prise
        if _U.GetAsyncKeyState(bouton) & 0x8000:
            if bouge or abs(x - x0) + abs(y - y0) > 6 * self.k:
                self.prise = (x0, y0, r, True, bouton)
                self.rect = (r[0] + x - x0, r[1] + y - y0, r[2] + x - x0, r[3] + y - y0)
                _U.SetWindowPos(self.reacteur, None, self.rect[0], self.rect[1], 0, 0, 0x0015)
                if self.contenu:
                    self.placer_la_carte()
        else:
            self.prise = None
            if not bouge:
                self._appeler("clic", self.rect)
                return
            _core.CONFIG.update(hud_reacteur_x=self.rect[0], hud_reacteur_y=self.rect[1])
            _core.sauvegarder_config()
            self.montrer()

    def _menu(self, x, y):
        choix = _rappels["menu"]() if _rappels["menu"] else []
        if not choix:
            return
        m = _U.CreatePopupMenu()
        for i, (nom, _f) in enumerate(choix, 1):
            _U.AppendMenuW(m, 0, i, nom)
        _U.SetForegroundWindow(self.reacteur)                     # sans cela, Windows ne referme pas le menu
        n = _U.TrackPopupMenu(m, 0x100 | 0x2, x, y, 0, self.reacteur, None)
        _U.DestroyMenu(m)
        if 0 < n <= len(choix):
            threading.Thread(target=choix[n - 1][1], daemon=True).start()

    def _appeler(self, nom, valeur):
        if _rappels[nom]:
            threading.Thread(target=_rappels[nom], args=(valeur,), daemon=True).start()

    def boucle(self):
        msg = wt.MSG()
        while _calque["voulu"]:
            while _U.PeekMessageW(ctypes.byref(msg), None, 0, 0, 1):
                _U.DispatchMessageW(ctypes.byref(msg))
            try:
                while True:
                    f, args, fait = _demandes.get_nowait()
                    try:
                        f(self, *args)
                    finally:
                        fait.set()
            except queue.Empty:
                pass
            anime = self.visible and _etat["nom"] in ACTIFS and not self.prise
            if anime:
                self.phase = (self.phase + 0.025) % 1.0
            if self.prise:
                self.suivre_la_main()
            elif self.visible:
                self.dessiner()
            _U.MsgWaitForMultipleObjects(0, None, False, 12 if self.prise else 66 if anime else 150, 0x04FF)     # 15 images par seconde quand il travaille
        for h in (self.trait, self.carte, self.reacteur):
            _U.DestroyWindow(h)


def _travail():
    try:
        f = _Fenetres()
        _calque["fenetres"] = f
        _calque["prete"].set()
        f.boucle()
    except Exception:
        _core.logger.exception("Réacteur : affichage impossible.")
    finally:
        _calque.update(fil=None, fenetres=None, voulu=False)
        _calque["prete"].set()


def _demander(f, *args, attendre=0.0):
    fait = threading.Event()
    _demandes.put((f, args, fait))
    if attendre:
        fait.wait(attendre)


# ============================================================
# CE QU'UTILISENT LES AUTRES MODULES (sans effet hors de Windows)
# ============================================================
def visible() -> bool:
    f = _calque["fenetres"]
    return bool(f and f.visible)


def afficher(oui: bool = True) -> bool:
    """Montre ou cache le réacteur. Renvoie faux si ce PC ne peut pas l'afficher."""
    if not WINDOWS:
        return False
    if oui and _calque["fil"] is None:
        try:
            from PIL import Image  # noqa: F401
        except ImportError:
            return False
        _calque["voulu"] = True
        _calque["prete"].clear()
        _calque["fil"] = threading.Thread(target=_travail, daemon=True, name="happy-reacteur")
        _calque["fil"].start()
        _calque["prete"].wait(5)
    if _calque["fenetres"] is None:
        return not oui
    _demander(_Fenetres.montrer if oui else _Fenetres.cacher, attendre=2)
    return True


def etat_happy(nom: str, niveau: float = 0.0):
    _etat.update(nom=nom if nom in COULEURS else "veille", niveau=max(0.0, min(1.0, float(niveau or 0))))


def viser(rect=None):
    """Tend le trait vers ce rectangle (pixels réels) ; None l'efface."""
    if visible():
        _demander(_Fenetres.viser, tuple(rect) if rect else None, attendre=1)


def ecrire(texte: str = "", titre: str = "", boutons=(), pied: str = ""):
    """La bulle à côté du réacteur ; texte vide : elle disparaît."""
    if visible():
        dire = getattr(_core, "_dans_ma_langue", None) or str
        noms = {dire(b): b for b in boutons}                      # ce qui est écrit sur le bouton -> son nom dans le code
        _demander(_Fenetres.ecrire, {"texte": dire(texte), "titre": dire(titre), "boutons": tuple(noms), "noms": noms, "pied": dire(pied)}
                  if texte else None, attendre=1)


class hors_image:
    """with hors_image(): le réacteur, le trait et la bulle n'apparaissent pas dans la capture (le reste du temps, tu peux les filmer)."""

    def __enter__(self):
        self.f = _calque["fenetres"] if visible() else None
        if self.f:
            for h in (self.f.reacteur, self.f.trait, self.f.carte):
                _U.SetWindowDisplayAffinity(h, 0x11)
            time.sleep(0.05)                                      # le temps que Windows recompose l'écran

    def __exit__(self, *_):
        if self.f:
            for h in (self.f.reacteur, self.f.trait, self.f.carte):
                _U.SetWindowDisplayAffinity(h, 0)


def rect_carte():
    """Place de la bulle à l'écran, si elle est affichée (HAPPY ne clique jamais à travers elle)."""
    f = _calque["fenetres"]
    return f.rect_carte if f and f.contenu else None


def rect_reacteur():
    f = _calque["fenetres"]
    return f.rect if f and f.visible else None


def definir_rappels(clic=None, menu=None, reponse=None):
    for nom, f in (("clic", clic), ("menu", menu), ("reponse", reponse)):
        if f is not None:
            _rappels[nom] = f


def suivre(type_: str, donnees: dict):
    """Branché sur les événements de l'interface : le réacteur prend la couleur de ce que fait HAPPY."""
    if type_ == "etat" and _etat["nom"] not in ("agit", "attente"):
        nom = donnees.get("etat") or "veille"
        etat_happy("reflechit" if nom in ("reflexion", "traitement") else nom)
    elif type_ == "niveau" and _etat["nom"] in ("parle", "ecoute"):
        _etat["niveau"] = max(0.0, min(1.0, float(donnees.get("v") or 0) * 1.4))


def enregistrer(core):
    global _core
    _core = core
    core.CONFIG.setdefault("hud_reacteur_taille", "moyen")
