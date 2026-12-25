"""
H.A.P.P.Y. 10.2 -- MISE EN PAGE DES VIDÉOS EXPLICATIVES : format, style, langue et voix

happy_explication dessine et monte la vidéo ; ce module dit dans quel cadre :

    * FORMAT  : vertical 1080×1920 (TikTok, Reels, Shorts) ou paysage 1920×1080 (YouTube, présentation) ;
    * STYLE   : trois palettes (hologramme, clair, tableau noir) ;
    * LANGUE  : français, anglais, espagnol, allemand, japonais (mots fixes à l'écran, coupure des lignes, police) ;
    * VOIX    : celle des réglages, voix naturelle (Pocket TTS), Piper, Kokoro, celle de Windows, ou aucune (sous-titres seuls).

`contexte(options)` pose ces choix le temps d'un aperçu ou d'un rendu, puis remet tout comme avant.
"""
import contextlib
import os
import re
import threading

FORMATS = {
    # carte : zone d'illustration (x, y, l, h) ; texte : colonne du titre (x, y, bord droit, taille, interligne)
    "vertical": {"L": 1080, "H": 1920, "carte": (80, 236, 920, 680), "texte": (100, 960, 1000, 68, 78), "sous_titres": 1430,
                 "barre": (690, 990, 160), "tete": (120, 136), "mention": (80, 184), "pied": 1862},
    "paysage": {"L": 1920, "H": 1080, "carte": (80, 160, 920, 680), "texte": (1090, 250, 1850, 64, 74), "sous_titres": 940,
                "barre": (1540, 1840, 72), "tete": (120, 48), "mention": (80, 100), "pied": 1026},
}

_NUIT = {"fond_haut": (9, 15, 26), "fond_bas": (6, 10, 18), "texte": (236, 241, 248), "texte2": (170, 184, 204), "gris": (128, 144, 166),
         "gris2": (78, 94, 116), "ligne": (52, 74, 100), "carte": (12, 20, 32), "carte2": (17, 27, 42),
         "bleu": (92, 172, 235), "rouge": (236, 72, 84), "vert": (64, 212, 140), "ambre": (255, 182, 72), "cyan": (90, 216, 255)}
STYLES = {
    "hologramme": _NUIT,
    "clair": {"fond_haut": (236, 240, 246), "fond_bas": (222, 228, 238), "texte": (24, 34, 50), "texte2": (66, 80, 102), "gris": (88, 102, 124),
              "gris2": (150, 163, 182), "ligne": (176, 188, 206), "carte": (248, 250, 253), "carte2": (228, 234, 243),
              "bleu": (24, 104, 178), "rouge": (190, 40, 56), "vert": (14, 124, 74), "ambre": (158, 92, 0), "cyan": (0, 116, 142)},
    "tableau": {"fond_haut": (26, 52, 44), "fond_bas": (18, 40, 34), "texte": (240, 240, 228), "texte2": (198, 208, 194), "gris": (160, 178, 164),
                "gris2": (104, 128, 114), "ligne": (92, 122, 108), "carte": (22, 46, 39), "carte2": (34, 62, 53),
                "bleu": (146, 200, 240), "rouge": (246, 138, 130), "vert": (150, 224, 150), "ambre": (250, 212, 118), "cyan": (150, 228, 222)},
}
LANGUES = {"fr": "français", "en": "anglais", "es": "espagnol", "de": "allemand", "ja": "japonais"}
VOIX = ("auto", "homme", "piper", "kokoro", "windows", "muette")
MENTION = "Vidéo générée par IA"

CTX = {"format": "vertical", "style": "hologramme", "langue": "fr", "voix": "auto", "happy": True}
_verrou = threading.RLock()


def options(v: dict = None, langue: str = "fr") -> dict:
    """Choix propres : une valeur inconnue reprend la valeur par défaut."""
    v = v if isinstance(v, dict) else {}
    o = {"format": "vertical", "style": "hologramme", "langue": langue if langue in LANGUES else "fr", "voix": "auto"}
    for cle, permis in (("format", FORMATS), ("style", STYLES), ("langue", LANGUES), ("voix", VOIX)):
        if str(v.get(cle) or "") in permis:
            o[cle] = str(v[cle])
    o["happy"] = bool(v.get("happy", True))
    return o


@contextlib.contextmanager
def contexte(o: dict, couleurs: dict, polices: dict):
    """Pose le format, la palette et la langue pour dessiner ; remet ceux d'avant à la sortie. Un seul dessin à la fois."""
    with _verrou:
        avant, palette = dict(CTX), dict(couleurs)
        change = (o or {}).get("langue", "fr") != CTX["langue"]
        CTX.update(options(o))
        couleurs.update(STYLES[CTX["style"]])
        if change:
            polices.clear()                                    # la police du japonais n'est pas celle des autres langues
        try:
            yield mise()
        finally:
            CTX.clear()
            CTX.update(avant)
            couleurs.clear()
            couleurs.update(palette)
            if change:
                polices.clear()


def mise() -> dict:
    return FORMATS[CTX["format"]]


def dit(texte: str) -> str:
    """Un mot fixe de l'écran (« Chapitre », « Avant »…) dans la langue de la vidéo."""
    if CTX["langue"] == "fr":
        return texte
    import happy_langue
    return happy_langue.t(texte, CTX["langue"])


# ---------------------------------------------------------------- mots et lignes (le japonais n'a pas d'espaces)
_JA = re.compile(r"[A-Za-z0-9À-ÿ.,%°'’+/-]+|[一-龥々〆ヶ]+[ぁ-ん]{0,3}|[ァ-ヴー]+[ぁ-ん]{0,2}|[ぁ-ん]{1,5}|\S")
_COLLE = re.compile(r"[、。！？!?…・」』）):：；ー]+")


def mots(texte: str) -> list:
    if CTX["langue"] != "ja":
        r = []
        for m in str(texte).split():                           # « ? » et « ! » restent collés à leur mot, jamais seuls sur une ligne
            if r and m in ("?", "!", ":", ";", "»"):
                r[-1] += "\u00a0" + m
            else:
                r.append(m)
        return r
    r = []
    for m in _JA.findall(str(texte)):
        if r and (_COLLE.fullmatch(m) or r[-1] in "「『（("):
            r[-1] += m
        else:
            r.append(m)
    return r


def espace() -> str:
    return "" if CTX["langue"] == "ja" else " "


def police_japonaise(genre: str) -> list:
    win = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts")
    noms = ("YuGothM.ttc", "meiryo.ttc", "msgothic.ttc") if genre == "corps" else ("YuGothB.ttc", "meiryob.ttc", "msgothic.ttc")
    return [(os.path.join(win, n), None) for n in noms] + [("/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc", None), ("/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc", None)]


# ---------------------------------------------------------------- voix
def voix_possibles(core, langue: str) -> list:
    """Les voix installées sur ce PC pour cette langue, dans l'ordre où « auto » les essaie."""
    import happy_langue
    r = []
    with happy_langue.en_langue(langue):
        kok = vars(core).get("_kokoro")
        a_kokoro = langue == "fr" or core._voix_langue().get("kokoro")
        if kok is not None and a_kokoro and kok.bibliotheque() and kok.modele_present():
            r.append("kokoro")
        if core.voix_piper_presente():
            r.insert(0 if not (r and kok.actif()) else 1, "piper")
        if core._voix_systeme(langue):
            r.append("windows")
    st = vars(core).get("_pocket")
    return (list(st.VOIX) if st is not None and st.parle(langue) else []) + r


def synthese(core, texte: str, chemin: str) -> bool:
    """La réplique dans un fichier WAV, avec la voix choisie pour la vidéo. False : pas de voix (la vidéo garde ses sous-titres)."""
    import happy_langue
    langue, choix = CTX["langue"], CTX["voix"]
    if choix == "muette":
        return False
    st = vars(core).get("_pocket")
    if st is not None and (choix == "auto" or choix in st.VOIX) and st.parle(langue):
        if st.synthese_vers(texte, chemin, langue):
            return True
    if choix == "homme":
        choix = "auto"                                     # modèle retiré ou en panne : la vidéo garde une voix
    with happy_langue.en_langue(langue):
        if choix in ("auto", "piper") and core._synthese_piper_vers(texte, chemin, piper_seul=choix == "piper"):
            return True
        if choix == "kokoro":
            kok = vars(core).get("_kokoro")
            if kok is not None and kok.synthese_vers(texte, chemin):
                return True
        return bool(core._synthese_systeme(texte, chemin, langue))
