import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# L'accès à la caméra (happy_camera) : lire l'autorisation de Windows, poser la question, reprendre tout seul, dire la vraie raison
# d'un échec, et ne jamais se disputer la webcam. Le registre de Windows et OpenCV sont faux : aucune vraie webcam ne s'ouvre.
import sys, os, time, types
os.environ["HOME"] = os.path.abspath("home_camera_%d" % int(time.time())); os.makedirs(os.environ["HOME"], exist_ok=True)
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE", "JARVIS_SANS_BRIEF"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE)
import happy as j
import happy_camera as C, happy_gestes as G, happy_visage as V, happy_vision as VI

j._prononcer = lambda texte: None
j.parler = lambda *a, **k: None
NOTIFS, EVTS = [], []
j.notifier = lambda texte, *a, **k: NOTIFS.append(texte)
j.HOOKS_INTERFACE.append(lambda t, d: EVTS.append(d) if t == "camera_acces" else None)
HKLM, HKCU = "HKEY_LOCAL_MACHINE", "HKEY_CURRENT_USER"
B = C._BASE
REG = {}
def regler(**k):
    REG.clear(); REG.update({(HKLM, B, "Value"): "Allow", (HKCU, B, "Value"): "Allow", (HKCU, B + r"\NonPackaged", "Value"): "Allow"})
    REG.update({{"pc": (HKLM, B, "Value"), "compte": (HKCU, B, "Value"), "bureau": (HKCU, B + r"\NonPackaged", "Value"),
                 "store": (HKCU, B + r"\Happy_abc", "Value"), "organisation": (HKLM, C._STRATEGIE, "LetAppsAccessCamera")}[c]: v for c, v in k.items()})
def attendre(f, s=5):
    fin = time.monotonic() + s
    while time.monotonic() < fin and not f(): time.sleep(0.02)
    return bool(f())

print("=== 1. Lire l'autorisation")
print("pendant les tests, le PC n'est pas lu :", C.refus() == "" and C.occupee_par() == "")
C._lisible = lambda: True
C._registre = lambda r, c, n: REG.get((r, c, n))
C._sous_cles = lambda r, c: sorted({k[1][len(c) + 1:].split("\\")[0] for k in REG if k[0] == r and k[1].startswith(c + "\\")})
C._famille = lambda: ""
regler(); print("tout autorisé :", repr(C.refus()))
REG.clear(); print("Windows ne dit rien : on essaie", repr(C.refus()))
for c in ("pc", "compte", "bureau"):
    regler(**{c: "Deny"}); print(f"{c:12} :", C.refus())
regler(organisation=2); print("organisation :", C.refus())
C._famille = lambda: "Happy_abc"
regler(bureau="Deny"); print("version Store, réglage des applis de bureau coupé :", repr(C.refus()))
regler(store="Prompt"); print("version Store, Windows demandera lui-même :", repr(C.refus()))
regler(store="Deny"); print("version Store refusée :", C.refus())
C._famille = lambda: ""

print("\n=== 2. La question, puis la reprise")
C.PAS_S = 0.05
REPRISES = []
regler(); print("autorisée, aucune question :", repr(C.verifier("gestes")), EVTS)
regler(bureau="Deny"); print(C.verifier("gestes", lambda: REPRISES.append("gestes")))
print("posée :", EVTS[-1]["demande"], "| bouton :", EVTS[-1]["reglable"], "| gardée pour une page ouverte après :", G.etat()["acces"] == EVTS[-1])
time.sleep(0.3); print("rien ne repart sans accord :", REPRISES)
regler(); print("accord donné, tout repart :", attendre(lambda: REPRISES == ["gestes"]), "| question retirée :", EVTS[-1], G.etat()["acces"])
regler(bureau="Deny"); C.verifier("gestes", lambda: REPRISES.append("trop tard")); G.regler("camera_plus_tard", None)
n = len(EVTS); C.verifier("hologramme", rappel=True); print("« Plus tard » : l'hologramme n'insiste pas :", len(EVTS) == n)
attendre(lambda: C._attente["fil"] is None); regler(); time.sleep(0.3); print("et rien ne repart :", REPRISES)
regler(organisation=2); C.verifier("gestes", lambda: REPRISES.append("x")); print("école ou entreprise : pas de bouton :", EVTS[-1]["reglable"], "| personne n'attend :", C._attente["fil"] is None)
OUVERTS = []; C.happy_os = types.SimpleNamespace(windows=lambda: True, ouvrir=OUVERTS.append, paquet_store=lambda: False)
print("le bouton ouvre :", G.regler("camera_reglages", None), OUVERTS)

print("\n=== 3. Le scan du visage")
OUVERTURES = []
V.permise = lambda: True
V.capturer = lambda *a, **k: (OUVERTURES.append(1), {"empreintes": [], "lacets": [], "plusieurs": False, "erreur": ""})[1]
V._ecrire({"principal": {"emb": [1.0], "t": 1}})
regler(bureau="Deny"); r = V._avec_ecran(V.reconnaitre)
print(r["message"], "| webcam pas touchée :", OUVERTURES == [])
regler(); print("accord donné, le scan repart :", attendre(lambda: OUVERTURES == [1]))
try:
    regler(pc="Deny"); sys.modules["cv2"] = types.SimpleNamespace(); VI.photographier_webcam()
except RuntimeError as e:
    print("regarde-moi :", e)
C.regler("camera_plus_tard"); regler()

print("\n=== 4. Les gestes rendent la webcam le temps d'un scan")
FIL = []
def boucle(arret): FIL.append("ouverte"); arret.wait(); FIL.append("rendue")
G._boucle = boucle
G.activer(True)
with C.gestes_en_pause(): print("pendant le scan :", FIL, "| réglage gardé :", j.CONFIG["gestes_actif"])
attendre(lambda: len(FIL) == 3); print("après :", FIL)
with C.gestes_en_pause(): G.activer(False)
time.sleep(0.1); print("coupés entre-temps, ils le restent :", FIL)

print("\n=== 5. La vraie raison d'un échec")
print("inconnue :", C.raison("message général", "visage"))
REG.update({(HKCU, B + r"\NonPackaged\C:#Program Files#Zoom#bin#Zoom.exe", "LastUsedTimeStart"): 5, (HKCU, B + r"\NonPackaged\C:#Program Files#Zoom#bin#Zoom.exe", "LastUsedTimeStop"): 9})
print("Zoom a fini :", repr(C.occupee_par()))
REG[(HKCU, B + r"\NonPackaged\C:#Program Files#Zoom#bin#Zoom.exe", "LastUsedTimeStop")] = 0
print("Zoom s'en sert :", C.raison("message général", "visage"))
G._cameras.add("hologramme"); print("HAPPY lui-même :", C.raison("message général", "visage")); G._cameras.clear()
regler(); REG.update({(HKCU, B + r"\MSTeams_8wek", "LastUsedTimeStart"): 5, (HKCU, B + r"\MSTeams_8wek", "LastUsedTimeStop"): 0})
print("appli du Store :", C.occupee_par())

print("\n=== 6. Deux façons d'ouvrir sous Windows")
class Cam:
    def __init__(s, ok): s.ok, s.rendue = ok, False
    def isOpened(s): return s.ok
    def release(s): s.rendue = True
CAMS = []
cv = types.SimpleNamespace(CAP_DSHOW=700, CAP_MSMF=1400, VideoCapture=lambda i, api=None: CAMS.append((api, Cam(api == 1400))) or CAMS[-1][1])
vrai_modes, C.modes = C.modes, lambda c: [("DirectShow", 700), ("Media Foundation", 1400)]
print("ouverte au 2e essai :", C.ouvrir(cv, 0).isOpened(), [a for a, _ in CAMS], "| la 1re rendue :", CAMS[0][1].rendue, "| noté :", len(C.essais))
C.modes = vrai_modes

print("\n=== 7. La vraie webcam ne s'ouvre jamais pendant les tests")
import happy_hologramme as HO, happy_securite as SE
VRAI = types.ModuleType("cv2"); OUVERTES = []
VRAI.__dict__.update(CAP_DSHOW=700, CAP_MSMF=1400, VideoCapture=lambda *a: OUVERTES.append(a) or Cam(True))
HO._core = SE._core = j; V._core = j; SE._voyant = lambda a: None; sys.modules["cv2"] = VRAI
print("gestes et hologramme :", HO.ouvrir_webcam(VRAI, 0).isOpened(), "| visage :", V._ouvrir_camera(VRAI), "| photo d'intrus :", repr(SE.photo_webcam()), "| webcam touchée :", OUVERTES)
del os.environ["JARVIS_TEST"]; print("hors des tests, elle s'ouvre :", C.ouvrir(VRAI, 0).isOpened(), len(OUVERTES)); os.environ["JARVIS_TEST"] = "1"
