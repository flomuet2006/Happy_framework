import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# 6.3 : hologramme : date des photos Esri à l'endroit regardé + vue « Terre d'hier » (NASA). Faux réseau : aucun appel réel.
import sys, os, time, json, datetime
os.environ["HOME"] = os.path.abspath("home_holoimg_%d" % int(time.time())); os.makedirs(os.environ["HOME"], exist_ok=True)
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE", "JARVIS_SANS_BILAN"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE)
import happy as j
import happy_hologramme as H

DEMANDES = []


class Rep:
    def __init__(self, code=200, contenu=b"", js=None):
        self.status_code, self.content, self._js = code, contenu, js

    def json(self):
        return self._js

    def raise_for_status(self):
        if self.status_code != 200:
            raise RuntimeError(self.status_code)


class FausseSession:
    headers = {}

    def get(self, url, params=None, timeout=None):
        DEMANDES.append((url, dict(params or {})))
        if "gibs.earthdata.nasa.gov" in url:
            return Rep(200, b"JPEG-NASA")
        if url.endswith("World_Imagery_Metadata/MapServer"):
            return Rep(js={"layers": [{"id": 0, "minScale": 0, "maxScale": 1155582}, {"id": 1, "minScale": 1155582, "maxScale": 18056},
                                      {"id": 2, "minScale": 18056, "maxScale": 0}]})
        if "/query" in url:
            couche = int(url.rsplit("/", 2)[-2])
            attrs = {0: {"SRC_DATE": "20190305", "NICE_NAME": "Landsat", "SRC_RES": 15},
                     1: {"SRC_DATE2": 1625097600000, "NICE_NAME": "Maxar", "SRC_RES": "0.5"},
                     2: {"src_date2": 1714521600000, "nice_name": "Maxar", "src_res": 0.3}}[couche]
            return Rep(js={"features": [{"attributes": attrs}]})
        return Rep(200, b"JPEG-ESRI")


H._session_http["s"] = FausseSession()

print("=== 1) « Terre d'hier » : la mosaïque NASA de la veille (UTC), jamais plus précise que le niveau 9")
print("   date pour le 20/11/2026 à 01:00 UTC :", H.date_nasa(datetime.datetime(2026, 11, 20, 1, 0, tzinfo=datetime.timezone.utc)))
print("   tuile 3/2/4 :", H.tuile(3, 2, 4, "nasa"), "| demandée à :", DEMANDES[-1][0].split("/wmts/")[1].replace(H.date_nasa(), "DATE"))
try:
    H.tuile(12, 1, 1, "nasa")
except LookupError as e:
    print("   niveau 12 :", e)
print("   les images Esri restent la source par défaut :", H.tuile(3, 2, 4), "| cache séparé :", ("nasa", H.date_nasa(), 3, 2, 4) in H._tuiles and (3, 2, 4) in H._tuiles)

print("\n=== 2) date des photos Esri selon le zoom (la bonne couche de métadonnées)")
for z in (5, 13, 18):
    DEMANDES.clear()
    print(f"   zoom {z:2} :", H.date_images(48.8584, 2.2945, z), "| couche", DEMANDES[-1][0].rsplit("/", 2)[-2],
          "| point :", DEMANDES[-1][1].get("geometry"))
DEMANDES.clear()
H.date_images(48.8584, 2.2945, 18)
print("   même endroit redemandé : aucune requête (cache) :", DEMANDES == [])

print("\n=== 3) route HTTP")


class FauxHandler:
    def _json(self, d, code=200):
        return code, d

    def _repondre(self, code, donnees, type_, entetes=None):
        return code, type_, donnees


print("  ", H.http_get(FauxHandler(), "/api/holo/date", {"lat": ["48.86"], "lon": ["2.29"], "z": ["18"]}))
print("  ", H.http_get(FauxHandler(), "/api/holo/date", {"s": ["nasa"]})[1]["source"])
print("  ", H.http_get(FauxHandler(), "/api/holo/tuile/3/2/4", {"s": ["nasa"]})[:2])
print("  ", H.http_get(FauxHandler(), "/api/holo/tuile/11/2/4", {"s": ["nasa"]}))

print("\n=== 4) à la voix (pendant l'hologramme)")
EVTS = []
H._evt = lambda nom, **k: EVTS.append(k)
H._etat["vivant"] = time.time()
for phrase in ("Montre-moi la Terre d'hier", "images de la NASA", "Happy, repasse en images détaillées"):
    EVTS.clear()
    try:
        rep = H.traiter_reflexe(phrase.lower(), phrase)
    except Exception as e:
        rep = f"(lieu : {type(e).__name__})"
    print(f"   {phrase!r:40} -> {rep!r} {EVTS[:1] if EVTS and EVTS[0].get('cmd') == 'source' else ''}")

print("\n=== mode Réalité : taille de la webcam et image pour le suivi des mains")
_cfg = dict(j.CONFIG)
for nom, reglages, refuse in [("normal", {}, False), ("Économie", {"effets_reduits": True}, False),
                              ("HD coupée", {"holo_camera_hd": False}, False), ("webcam lente en HD", {}, True)]:
    j.CONFIG.pop("effets_reduits", None); j.CONFIG.pop("holo_camera_hd", None); j.CONFIG.update(reglages)
    H._etat["hd_refuse"] = refuse
    print(f"   {nom:20} -> {H.taille_webcam()}")
H._etat["hd_refuse"] = False
j.CONFIG.clear(); j.CONFIG.update(_cfg)
class _Img:
    def __init__(s, l, h): s.shape = (h, l, 3)
class _Cv2:
    INTER_AREA = 3
    @staticmethod
    def resize(img, taille, interpolation=None): return _Img(*taille)
print("   1280×720 -> mains sur", H.image_pour_mains(_Cv2, _Img(1280, 720)).shape[:2][::-1], "| 640×480 inchangée :", H.image_pour_mains(_Cv2, _Img(640, 480)).shape[:2][::-1])

print("\n=== suivi des mains : points 3D en mètres transmis à la page")
class _P:
    def __init__(s, x, y, z): s.x, s.y, s.z = x, y, z
class _Cat:
    category_name = "Right"
class _Res:
    hand_landmarks = [[_P(0.5, 0.5, 0.0)] * 21]
    handedness = [[_Cat()]]
    hand_world_landmarks = [[_P(0.01, -0.02, 0.003)] * 21]
_m = H.mains_depuis_resultat(_Res())
print("   côté, points, monde :", _m[0]["cote"], len(_m[0]["points"]), _m[0]["monde"][0])
class _ResSansMonde:
    hand_landmarks = [[_P(0.5, 0.5, 0.0)] * 21]
    handedness = []
print("   sans points 3D :", H.mains_depuis_resultat(_ResSansMonde())[0]["monde"])

print("\n=== webcam prise par la page : les gestes la libèrent puis la reprennent")
class _Gestes:
    def __init__(s): s.appels = []
    def activer(s, oui): s.appels.append(oui)
_g = _Gestes(); _avant = getattr(j, "_gestes", None); j._gestes = _g
_cfg_g = j.CONFIG.get("gestes_actif"); j.CONFIG["gestes_actif"] = True
H._etat["webcam_page"] = False
H.webcam_page(True); H.webcam_page(True)
print("   page prend la webcam :", _g.appels, "| réglage gardé :", j.CONFIG["gestes_actif"])
H.webcam_page(False)
print("   page la rend (en test, pas de relance réelle) :", _g.appels, "| état :", H._etat["webcam_page"])
j._gestes = _avant
if _cfg_g is None: j.CONFIG.pop("gestes_actif", None)
else: j.CONFIG["gestes_actif"] = _cfg_g

print("\n=== « lance l'hologramme » mal transcrit par la reconnaissance vocale")
for _t in ["lance moi l hologramme", "y'a dit lance-moi l'eau l'eau", "l'encement du gramme", "lance l olo gramme",
           "lancement de l hologramme", "ferme l eau l eau", "montre moi l eau", "j'ai bu de l'eau", "lance le jeu du gramme", "lance spotify"]:
    _n = H._norm(_t)
    print(f"   {_t!r:34} -> {'ouvrir' if H._RE_OUVRIR.search(_n) else 'fermer' if H._RE_FERMER.search(_n) else '-'}")

print("\n=== amorce de Whisper : vocabulaire de HAPPY, recopie sur du bruit ignorée")
import happy_ecoute as _E
_i = _E.amorce()
print("   amorce :", _i)
for _t in ["Hologramme, mode Réalité, Docteur PC.", "Happy, scanner, Boost", "lance l'hologramme", "Spotify", "active le boost"]:
    print(f"   {_t!r:40} -> {'ignoré' if _E.recopie_amorce(_t, _i) else 'gardé'}")
