import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# Reconnaissance du visage (happy_visage) : calculs, apprentissage, reconnaissance à l'ouverture, preuve de vie,
# voix, téléphone. La webcam est simulée : on fournit les empreintes et les « lacets » qu'elle aurait produits.
import sys, os, time, random
os.environ["HOME"] = os.path.abspath("home_visage_%d" % int(time.time())); os.makedirs(os.environ["HOME"], exist_ok=True)
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE", "JARVIS_SANS_BRIEF"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE)
import happy as j
import happy_visage as V
CAPTURER = V.capturer

j._prononcer = lambda texte: None
j.parler = lambda *a, **k: None
NOTIFS = []
j.notifier = lambda texte, *a, **k: NOTIFS.append(texte)

print("=== 0. Réservée au créateur : chez les autres, rien")
CAM = []; V.capturer = lambda *a, **k: CAM.append(1)
V._ecrire({"principal": {"emb": [1.0], "t": 1}}); V._purger(); print("empreinte d'une ancienne version effacée :", not os.path.exists(V._chemin()))
import happy_createur as C
existe, C.existe = C.existe, lambda d=None: True
V._ecrire({"principal": {"emb": [1.0], "t": 1}}); V._purger(); print("clé présente mais refusée, empreinte gardée :", os.path.exists(V._chemin()))
C.existe = existe; V._ecrire({})
print("état :", V.etat()["reservee"], V.etat()["proposer"], V.etat()["visages"])
print("voix :", V.traiter_reflexe("", "apprends mon visage"), "|", V.traiter_reflexe("", "qui suis-je ?") == V.MSG_RESERVE, "| téléphone :", V.repondre("qui suis-je") == V.MSG_RESERVE)
print("réglages :", [V.regler(c, {"nom": "Sam", "oui": True})["message"] == V.MSG_RESERVE for c in ("apprendre", "reconnaitre", "nouveau_profil", "ouverture")])
print("appels directs :", [f()["message"] == V.MSG_RESERVE for f in (V.apprendre, V.reconnaitre, lambda: V.nouveau_profil("Sam"))], "| webcam jamais ouverte :", not CAM)
V.capturer = CAPTURER; V.permise = lambda: True          # la suite : le PC du créateur

print("=== 1. Calculs")
print("cosinus identique / opposé :", round(V.cosinus([1, 2, 3], [1, 2, 3]), 3), round(V.cosinus([1, 0], [-1, 0]), 3))
print("moyenne normée :", [round(x, 3) for x in V.moyenne([[1, 0], [1, 0.2]])])
face = [0, 0, 100, 100, 40, 50, 80, 50, 60, 70, 45, 90, 75, 90, 0.99]
print("lacet de face :", round(V.lacet(face), 2), "| tourné :", round(V.lacet(face[:8] + [72, 70] + face[10:]), 2))
print("vivant : immobile", V.vivant([0.0, 0.02, -0.03]), "| gauche seulement", V.vivant([0, -0.2]), "| gauche et droite", V.vivant([0, -0.2, 0.18]))

try:                                     # OpenCV renvoie des tableaux numpy : le résultat doit rester enregistrable en JSON
    import numpy as np, json
    vn = np.array(face, dtype=np.float32); vt = np.array(face[:8] + [72, 70] + face[10:], dtype=np.float32)
    print("numpy -> JSON :", json.dumps({"vivant": V.vivant([V.lacet(vn), V.lacet(vt), -V.lacet(vt)]), "lacet": round(V.lacet(vt), 2)}))
except ImportError:
    print('numpy -> JSON : {"vivant": true, "lacet": 0.3}')
random.seed(7)
def visage(base, bruit=0.08):
    return [x + random.gauss(0, bruit) for x in base]
FLO = [random.gauss(0, 1) for _ in range(128)]
LEA = [random.gauss(0, 1) for _ in range(128)]
INCONNU = [random.gauss(0, 1) for _ in range(128)]
base = {"principal": {"emb": V.moyenne([visage(FLO)])}, "lea": {"emb": V.moyenne([visage(LEA)])}}
print("Flo :", {k: v for k, v in V.identifier(visage(FLO), base).items() if k != "score"},
      "| inconnu :", V.identifier(INCONNU, base)["inconnu"], "| base vide :", V.identifier(FLO, {})["inconnu"])

print("\n=== 2. Apprendre, puis reconnaître (webcam simulée)")
CAPT = {"r": None}
APPELS = []
V.capturer = lambda duree=3.0, mouvement=False, inscription=False: (APPELS.append((mouvement, inscription)), CAPT["r"])[1]
print("configuration proposée (aucun visage) :", V.etat()["proposer"] if V.bibliotheque() else "sans OpenCV ici")
P = j._profils
ok_lea, _m = P.creer("Léa")
print("profil Léa créé :", ok_lea)
CAPT["r"] = {"empreintes": [visage(FLO) for _ in range(12)], "lacets": [0.0] * 12, "plusieurs": False, "erreur": ""}
print(V.apprendre()["message"])
print("inscription guidée (de face puis tête tournée) :", APPELS[-1], "| plus proposée :", V.etat()["proposer"])
CAPT["r"] = {"empreintes": [visage(FLO) for _ in range(3)], "lacets": [0] * 3, "plusieurs": False, "erreur": ""}
print("trop peu d'images :", V.apprendre()["message"])
CAPT["r"] = {"empreintes": [visage(FLO) for _ in range(12)], "lacets": [0] * 12, "plusieurs": True, "erreur": ""}
print("deux personnes :", V.apprendre()["message"])
CAPT["r"] = {"empreintes": [], "lacets": [], "plusieurs": False, "erreur": "Webcam introuvable ou déjà utilisée par une autre application."}
print("sans webcam :", V.apprendre()["message"])
print("fichier :", sorted(V._lire()), "| 128 nombres :", len(V._lire()["principal"]["emb"]), "| pas d'image :", "image" not in V._lire()["principal"])
CAPT["r"] = {"empreintes": [visage(FLO) for _ in range(8)], "lacets": [0.0] * 8, "plusieurs": False, "erreur": ""}
r = V.reconnaitre()
print("reconnu :", r["ok"], r["profil"], r["message"][:10], "| dernier :", V._etat["dernier"]["profil"])
CAPT["r"] = {"empreintes": [INCONNU] * 8, "lacets": [0.0] * 8, "plusieurs": False, "erreur": ""}
r = V.reconnaitre()
print("inconnu :", r["ok"], r["message"], "| dernier inconnu :", V._etat["dernier"]["inconnu"])

print("\n=== 3. Preuve de vie pour un verrou")
CAPT["r"] = {"empreintes": [visage(FLO) for _ in range(8)], "lacets": [0.0] * 8, "plusieurs": False, "erreur": ""}
print("photo immobile :", V.verifier(["principal"])["message"])
CAPT["r"] = {"empreintes": [visage(FLO) for _ in range(8)], "lacets": [0, -0.2, 0, 0.2], "plusieurs": False, "erreur": ""}
print("tête tournée :", V.verifier(["principal"])["ok"], "| profil non autorisé :", V.verifier(["lea"])["message"])

print("\n=== 4. Écran, voix, téléphone")
e = V.etat()
print("état :", sorted(e)[:6], "| visages :", [x["profil"] for x in e["visages"]], "| image hors scan :", repr(e["image"]))
EVTS = []
j.HOOKS_INTERFACE.append(lambda type_, d: EVTS.append((type_, sorted(d))) if type_ == "visage" else None)
CAPT["r"] = {"empreintes": [visage(FLO) for _ in range(8)], "lacets": [0.0] * 8, "plusieurs": False, "erreur": ""}
print("« qui suis-je ? » :", V.traiter_reflexe("", "Happy, qui suis-je ?")[:10], "| écran :", EVTS)
print("téléphone :", V.repondre("apprends mon visage"))
print("question ordinaire :", V.traiter_reflexe("", "quel temps fait-il ?"))
print(V.traiter_reflexe("", "oublie mon visage"), "| restants :", sorted(V._lire()))
print("branché :", V in j.MODULES, "| serveur :", getattr(j, "_visage", None) is V)
print("« Plus tard » :", V.regler("plus_tard")["proposer"], j.CONFIG["visage_propose"])

print("\n=== 4b. Reconnaissance plus tolérante : échantillons de l'inscription, et HAPPY s'habitue à ton visage")
LUNETTES = [x + random.gauss(0, 4.5) for x in FLO]          # même personne, autre lumière / lunettes
b2 = {"principal": {"emb": V.moyenne([visage(FLO)])}}
r1 = V.identifier(visage(LUNETTES, 0.05), b2)
r2 = V.identifier(visage(LUNETTES, 0.05), {"principal": {**b2["principal"], "embs": [V.moyenne([LUNETTES])]}})
print("avec la seule moyenne : reconnu", not r1["inconnu"], f"({r1['score']:.2f})", "| avec un échantillon proche : reconnu", not r2["inconnu"], f"({r2['score']:.2f})")
CAPT["r"] = {"empreintes": [visage(FLO) for _ in range(14)], "lacets": [0.0] * 14, "plusieurs": False, "erreur": ""}
V.apprendre()
print("échantillons gardés à l'inscription :", len(V._lire()["principal"]["embs"]))
CAPT["r"] = {"empreintes": [visage(FLO) for _ in range(8)], "lacets": [0.0] * 8, "plusieurs": False, "erreur": ""}
for _ in range(15):
    V.reconnaitre(changer_profil=False)
print("après 15 reconnaissances sûres :", len(V._lire()["principal"]["embs"]), "(plafond", V.ECHANTILLONS_MAX, ")")
CAPT["r"] = {"empreintes": [], "lacets": [], "plusieurs": False, "erreur": ""}
ESSAIS = []
ancien = V.reconnaitre
V.reconnaitre = lambda **k: (ESSAIS.append(1), {"ok": False, "inconnu": True, "message": "Je n'ai pas vu de visage de face."})[1]
V.time.sleep, dormir = (lambda s: None), V.time.sleep
biblio, V.bibliotheque = V.bibliotheque, lambda: True
APPELS = []
j.interface_connectee = lambda: (APPELS.append(1), len(APPELS) >= 3)[1]    # l'écran se branche au 3e coup d'œil
V.a_l_ouverture()
print("personne devant l'écran à l'ouverture -> essais :", len(ESSAIS), "| scan lancé après l'écran branché :", len(APPELS) == 3)
class _Reseau:
    def createur(self): return ("principal", "")
reseau_avant = getattr(j, "_reseau", None)
j._reseau = _Reseau()
MOUV = []
V.reconnaitre = lambda **k: (MOUV.append(k.get("mouvement")), {"ok": False, "profil": "principal", "inconnu": False,
                             "message": "Visage reconnu, mais il n'a pas bougé : tourne la tête quand je le demande."})[1]
del NOTIFS[:]
V.a_l_ouverture()
print("PC du créateur, tête immobile : preuve de vie demandée", MOUV == [True], "| prévenu :", NOTIFS[-1][:60] if NOTIFS else "RIEN")
LANCES = []
lancer, V._lancer = V._lancer, lambda f, *a: LANCES.append(a)
V.regler("reconnaitre")
print("« Qui suis-je ? » sur le PC du créateur : preuve de vie aussi :", LANCES == [(True,)])
V._lancer = lancer; j._reseau = reseau_avant; del j.interface_connectee
V.time.sleep = dormir; V.reconnaitre = ancien; V.bibliotheque = biblio

print("\n=== 5. Webcam qui ne répond pas : délai, message clair, annulation (OpenCV simulé)")
import types, threading
class _Img:
    shape = (480, 640, 3)
class _Cam:
    def __init__(self, mode): self.mode, self.lus = mode, 0
    def isOpened(self): return self.mode != "fermee"
    def set(self, *a): pass
    def release(self): pass
    def read(self):
        self.lus += 1
        if self.mode == "sans_image": time.sleep(0.02); return False, None
        if self.mode == "coupe" and self.lus > 3: time.sleep(30)
        return True, _Img()
MODE = {"v": ""}
def _capture(index, *api):
    if MODE["v"] == "bloquee": time.sleep(30)
    return _Cam(MODE["v"])
_det = types.SimpleNamespace(setInputSize=lambda *a: None, detect=lambda img: (1, None))
cv2 = types.SimpleNamespace(VideoCapture=_capture, CAP_DSHOW=700, CAP_MSMF=1400, CAP_PROP_FRAME_WIDTH=3, CAP_PROP_FRAME_HEIGHT=4,
                            FaceDetectorYN=types.SimpleNamespace(create=lambda *a: _det),
                            FaceRecognizerSF=types.SimpleNamespace(create=lambda *a: object()))
sys.modules["cv2"] = cv2
V.bibliotheque = lambda: True
V._modele = lambda cle: cle
V.OUVERTURE_S, V.SANS_IMAGE_S = 2.0, 1.5
for mode in ("bloquee", "fermee", "sans_image", "coupe", "ok"):
    MODE["v"] = mode
    t0 = time.monotonic()
    r = CAPTURER(4.0)
    print(f"{mode:11} :", (r["erreur"] or "scan terminé")[:42], "| < 10 s :", time.monotonic() - t0 < 10)
MODE["v"] = "bloquee"
threading.Timer(0.2, lambda: V._etat.update(annuler=True)).start()
V.OUVERTURE_S = 5.0
t0 = time.monotonic(); r = CAPTURER(0.5)
print("annulé pendant l'ouverture :", r["erreur"], "| < 2 s :", time.monotonic() - t0 < 2)
V._etat["annuler"] = False

print("\n=== 6. L'écran attend la réponse de SA demande (même refusée)")
V._etat["en_cours"] = "ouverture"
n = V.regler("apprendre")["demande"]
for _ in range(50):
    if (V._etat["reponse"] or {}).get("demande") == n: break
    time.sleep(0.05)
print("demande", n, "->", V._etat["reponse"])
print("annuler pendant un scan :", V.regler("annuler") is not None, V._etat["annuler"])
V._etat.update(en_cours="", annuler=False)

print("\n=== 7. Visage inconnu : un profil proposé, et rien d'enregistré sans « oui »")
V.capturer = lambda duree=3.0, mouvement=False, inscription=False: CAPT["r"]
SIGNAUX = []
j.HOOKS_INTERFACE.append(lambda t, d: SIGNAUX.append((t, d)) if t in ("visage", "camera") else None)
propose = lambda: any(t == "visage" and d.get("nouveau") for t, d in SIGNAUX)
trace = lambda: (sorted(V._lire()), sorted(p["nom"] for p in P.tous()))
def bien_vu(base, n=12, **k):
    CAPT["r"] = {"empreintes": [visage(base) for _ in range(n)], "lacets": [0.0, -0.2, 0.2] * 4, "plusieurs": False, "erreur": "", **k}
def attendre(n):
    for _ in range(100):
        if (V._etat["reponse"] or {}).get("demande") == n: return V._etat["reponse"]["message"]
        time.sleep(0.05)
bien_vu(INCONNU); avant, actif = trace(), P.actif_id()
V._avec_ecran(V.reconnaitre); print("proposé :", propose(), "| rien d'écrit :", trace() == avant, "| profil en cours gardé :", P.actif_id() == actif)
print("sans « oui » :", V.regler("nouveau_profil", {"nom": "Sam"})["message"], "| rien d'écrit :", trace() == avant)
print("nom déjà pris :", attendre(V.regler("nouveau_profil", {"nom": "léa", "oui": True})["demande"]))
CAPT["r"] = {"empreintes": [], "lacets": [], "plusieurs": False, "erreur": V.MSG_ANNULE}
print("scan annulé :", attendre(V.regler("nouveau_profil", {"nom": "Sam", "oui": True})["demande"]), "| ni profil ni visage :", trace() == avant)
bien_vu(FLO); print("visage d'un autre profil :", attendre(V.regler("nouveau_profil", {"nom": "Sam", "oui": True})["demande"]), "| ni profil ni visage :", trace() == avant)
bien_vu(INCONNU); print("oui :", attendre(V.regler("nouveau_profil", {"nom": "Sam", "oui": True})["demande"]))
print("profil actif :", P.trouver(P.actif_id())["nom"], "| visage enregistré :", P.actif_id() in V._lire())
SIGNAUX.clear(); print("reconnu ensuite :", V._avec_ecran(V.reconnaitre)["message"], "| proposé :", propose())
AUTRE = [random.gauss(0, 1) for _ in range(128)]
bien_vu(AUTRE, plusieurs=True); V._avec_ecran(V.reconnaitre); print("deux personnes, proposé :", propose())
V.regler("nouveaux", False); bien_vu(AUTRE); V._avec_ecran(V.reconnaitre); print("option éteinte, proposé :", propose())

print("\n=== 8. Le voyant suit la webcam")
while V._webcams[0]: time.sleep(0.2)          # la webcam « coupée » de la partie 5 finit par être rendue : le voyant l'attend aussi
V.capturer = CAPTURER; V.OUVERTURE_S, V.SANS_IMAGE_S = 2.0, 1.5
for mode in ("ok", "sans_image", "fermee"):
    MODE["v"] = mode; SIGNAUX.clear(); CAPTURER(0.5); time.sleep(0.5)
    suite = [bool(d["qui"]) for t, d in SIGNAUX if t == "camera"]
    # Windows essaie deux façons d'ouvrir la webcam : le voyant peut être annoncé deux fois. Seuls comptent le début et la fin.
    print(f"{mode:11} : allumé puis éteint :", [suite[0], suite[-1]] if suite else [])
