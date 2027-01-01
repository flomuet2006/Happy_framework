"""
H.A.P.P.Y. -- RECONNAISSANCE DU VISAGE (calculée sur le PC)
=============================================================
« Happy, apprends mon visage » : tu regardes la webcam 3 secondes. HAPPY en tire une empreinte du visage
(une liste de 128 nombres, PAS une photo) pour le profil actif (Réglages › Profils).
« Apprends le visage de Léa » : idem pour le profil « Léa ».

À l'ouverture de HAPPY : si au moins un visage est enregistré, un scan de quelques secondes reconnaît la
personne devant le PC et passe sur SON profil (sa mémoire, son prénom). Un visage inconnu garde le profil en
cours, et HAPPY lui propose de créer le sien : rien n'est enregistré sans son « oui ». Sans webcam, ou si personne n'a enregistré de visage, HAPPY s'ouvre normalement.

Sur le PC qui porte la clé créateur, le scan de l'ouverture demande aussi un petit mouvement de tête (une photo posée
devant la caméra ne bouge pas) : s'il reconnaît le créateur, l'analyse du réseau s'ouvre pour la session (happy_reseau,
avec Windows Hello en plus) ; quelqu'un d'autre, et elle reste fermée.

    * moteur : OpenCV (déjà utilisé par le contrôle par gestes) avec deux modèles libres d'OpenCV Zoo,
      téléchargés une fois et vérifiés (empreinte SHA-256) :
        - YuNet (détection du visage, licence MIT, 0,2 Mo),
        - SFace (empreinte du visage, licence Apache 2.0, 37 Mo) ;
    * tout reste sur le PC (~/.happy/visages.json, chiffré par ton compte Windows) ; les images de la webcam sont
      analysées puis oubliées, jamais enregistrées ni envoyées ; « oublie mon visage » efface l'empreinte, et
      supprimer un profil efface la sienne ;
    * décision : ressemblance (cosinus) ≥ 0,42 ET au moins 0,08 d'avance sur la deuxième personne,
      sinon « inconnu » (OpenCV conseille 0,363 ; HAPPY est un peu plus strict).

RÉSERVÉE AU CRÉATEUR : chez les autres (pas de clé créateur valable sur ce PC, voir happy_createur), rien de tout cela
n'existe. Aucun scan, aucune empreinte, aucun réglage affiché ; une empreinte gardée par une ancienne version est effacée.

Limites, honnêtement : une webcam ordinaire n'a pas le capteur infrarouge de Windows Hello. Une bonne vidéo
de la personne sur un téléphone, tournée vers la caméra, peut tromper ce genre de système malgré le mouvement
de tête demandé. C'est un verrou contre l'usage par erreur ou par un proche curieux, pas un coffre-fort.
"""
import base64
import hashlib
import os
import re
import sys
import threading
import time
import unicodedata
import urllib.request

import happy_camera
import happy_coffre
import happy_createur

_core = None
_verrou = threading.RLock()          # lire, changer et réécrire les empreintes se fait d'un seul tenant
SEUIL, AVANCE = 0.38, 0.08          # SFace : 0,363 recommandé par OpenCV ; un peu plus strict ici
ECHANTILLONS_MAX = 24                # empreintes gardées par profil (inscription + reconnaissances sûres)
CHAUFFE_S = 0.7                      # la webcam règle son exposition : premières images ignorées
TOURNE = 0.14                         # « lacet » à atteindre de chaque côté pour prouver un vrai visage qui bouge
MODELES = {
    "yunet": ("face_detection_yunet_2023mar.onnx",
              "https://github.com/opencv/opencv_zoo/raw/main/models/face_detection_yunet/face_detection_yunet_2023mar.onnx",
              "8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4", 232589),
    "sface": ("face_recognition_sface_2021dec.onnx",
              "https://github.com/opencv/opencv_zoo/raw/main/models/face_recognition_sface/face_recognition_sface_2021dec.onnx",
              "0ba9fbfa01b5270c96627c4ef784da859931e02f04419c829e83484087c34e79", 38696353),
}
# état d'un scan, lu par l'interface (GET /api/visage) : image = la DERNIÈRE image réduite, gardée en mémoire
# seulement pendant le scan, puis effacée
_etat = {"en_cours": "", "consigne": "", "progres": 0.0, "image": "", "resultat": None, "message": "",
         "annuler": False, "demande": 0, "reponse": None,
         "dernier": {"profil": "", "score": 0.0, "t": 0.0, "inconnu": False}}
_webcams = [0]           # webcams ouvertes en ce moment par ce module
OUVERTURE_S = 10.0      # par mode d'ouverture : délai max pour ouvrir la webcam ET recevoir une 1re image
SANS_IMAGE_S = 4.0      # la webcam n'envoie plus d'image depuis ce temps : on arrête le scan
MSG_CAMERA = ("La webcam ne répond pas. Vérifie la touche caméra du clavier (souvent F10 sur un ASUS), le cache "
              "de l'objectif, Paramètres Windows › Confidentialité et sécurité › Caméra («\u00a0Autoriser les applications "
              "de bureau à accéder à la caméra\u00a0»), et ferme Teams, Zoom ou l'appli Caméra si elles l'utilisent.")
MSG_ANNULE = "Scan annulé."
MSG_RESERVE = "La reconnaissance du visage n'est pas proposée dans cette version de HAPPY."


# ------------------------------------------------------------------ calculs (sans caméra : testables partout)
def _norm(t: str) -> str:
    t = unicodedata.normalize("NFD", str(t or "").lower())
    return "".join(c for c in t if unicodedata.category(c) != "Mn").replace("’", "'")


def cosinus(a, b) -> float:
    na = sum(x * x for x in a) ** .5
    nb = sum(x * x for x in b) ** .5
    return 0.0 if not na or not nb else sum(x * y for x, y in zip(a, b)) / (na * nb)


def moyenne(empreintes) -> list:
    """Empreinte moyenne, ramenée à la longueur 1."""
    m = [sum(col) / len(empreintes) for col in zip(*empreintes)]
    n = sum(x * x for x in m) ** .5 or 1.0
    return [x / n for x in m]


def identifier(e, base: dict = None) -> dict:
    """{"profil", "score", "avance", "inconnu"} pour une empreinte."""
    base = _lire() if base is None else base
    def score(p):                                   # la meilleure ressemblance : moyenne OU l'un des échantillons
        return max([cosinus(e, p["emb"])] + [cosinus(e, x) for x in (p.get("embs") or [])])
    scores = sorted(((score(p), ident) for ident, p in base.items() if p.get("emb")), reverse=True)
    if not scores:
        return {"profil": "", "score": 0.0, "avance": 0.0, "inconnu": True}
    meilleur, ident = scores[0]
    avance = meilleur - (scores[1][0] if len(scores) > 1 else 0.0)
    connu = meilleur >= SEUIL and avance >= AVANCE
    return {"profil": ident if connu else "", "score": round(meilleur, 3), "avance": round(avance, 3), "inconnu": not connu}


def lacet(visage) -> float:
    """Rotation gauche/droite estimée avec les repères de YuNet : nez par rapport au milieu des yeux,
    divisé par l'écart des yeux. ~0 de face ; ±0,15 à ±0,35 quand on tourne la tête."""
    oeil_d, oeil_g, nez = (visage[4], visage[5]), (visage[6], visage[7]), (visage[8], visage[9])
    ecart = abs(oeil_g[0] - oeil_d[0]) or 1.0
    return float((nez[0] - (oeil_d[0] + oeil_g[0]) / 2) / ecart)     # float Python (pas numpy) : enregistrable en JSON


def vivant(lacets) -> bool:
    """Un vrai visage a tourné à gauche ET à droite pendant le scan."""
    return bool(lacets) and bool(min(lacets) <= -TOURNE) and bool(max(lacets) >= TOURNE)


# ------------------------------------------------------------------ réservée au créateur
def permise() -> bool:
    """Vrai seulement sur le PC et le compte du créateur (createur.cle signée) : des données biométriques, pas chez les autres."""
    return bool(happy_createur.lire(_core.DOSSIER_DONNEES)[0])


def _purger():
    """Chez un utilisateur : efface l'empreinte gardée par une ancienne version. Une clé présente mais refusée (PC changé,
    clé à refaire) ne fait rien perdre au créateur."""
    if not permise() and not happy_createur.existe(_core.DOSSIER_DONNEES) and os.path.exists(_chemin()):
        os.remove(_chemin())


# ------------------------------------------------------------------ stockage
def _chemin() -> str:
    return os.path.join(_core.DOSSIER_DONNEES, "visages.json")


def _lire() -> dict:
    try:
        d = happy_coffre.lire_json(_chemin())
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _ecrire(d: dict):
    with _verrou:
        if d:
            happy_coffre.ecrire_json(_chemin(), d)
        elif os.path.exists(_chemin()):                 # plus aucun visage : plus de fichier
            os.remove(_chemin())


def connus() -> list:
    """Les profils qui ont un visage enregistré."""
    return list(_lire())


def effacer(ident: str) -> bool:
    """Efface l'empreinte de ce profil. Faux s'il n'y en avait pas."""
    with _verrou:
        d = _lire()
        if d.pop(ident or "", None) is None:
            return False
        _ecrire(d)
    if _etat["dernier"].get("profil") == ident:
        _etat["dernier"] = {"profil": "", "score": 0.0, "t": 0.0, "inconnu": False}
    return True


# ------------------------------------------------------------------ caméra et modèles
def bibliotheque() -> bool:
    try:
        import cv2
        return hasattr(cv2, "FaceDetectorYN") and hasattr(cv2, "FaceRecognizerSF")
    except Exception:
        return False


def _modele(cle: str) -> str:
    nom, url, sha, taille = MODELES[cle]
    d = os.path.join(_core.DOSSIER_DONNEES, "modeles")
    os.makedirs(d, exist_ok=True)
    chemin = os.path.join(d, nom)
    if os.path.isfile(chemin) and os.path.getsize(chemin) == taille:
        return chemin
    _etat["consigne"] = f"Téléchargement du modèle de visage ({max(1, taille // 1_000_000)} Mo, une seule fois)…"
    partiel = chemin + ".part"
    h, recu = hashlib.sha256(), 0
    with urllib.request.urlopen(url, timeout=30) as r, open(partiel, "wb") as f:
        while True:
            if _etat.get("annuler"):
                raise RuntimeError("téléchargement annulé")
            bloc = r.read(1 << 16)
            if not bloc:
                break
            h.update(bloc)
            f.write(bloc)
            recu += len(bloc)
            if taille > 2_000_000:
                _etat["consigne"] = (f"Téléchargement du modèle de visage (une seule fois) : "
                                     f"{recu // 1_000_000} / {taille // 1_000_000} Mo…")
    if h.hexdigest() != sha:
        os.remove(partiel)
        raise RuntimeError("modèle de visage corrompu (empreinte SHA-256 différente) : réessaie")
    os.replace(partiel, chemin)
    return chemin


class _Flux:
    """Lit la webcam dans son propre fil : une lecture bloquée (pilote, cache, touche caméra coupée)
    ne bloque plus le scan, qui voit seulement que plus aucune image n'arrive."""

    def __init__(self, camera):
        self.camera, self.image, self.n, self.t, self.fini = camera, None, 0, time.monotonic(), False
        _voyant(1)
        self.fil = threading.Thread(target=self._lire, daemon=True, name="happy-visage-camera")
        self.fil.start()

    def _lire(self):
        while not self.fini:
            try:
                ok, image = self.camera.read()
            except Exception:
                ok, image = False, None
            if ok and image is not None:
                self.image, self.n, self.t = image, self.n + 1, time.monotonic()
            else:
                time.sleep(0.05)
        try:
            self.camera.release()
        except Exception:
            pass
        finally:
            _voyant(-1)                                   # éteint seulement quand la webcam est vraiment rendue

    def fermer(self):
        self.fini = True
        self.fil.join(timeout=2)                          # rendue avant qu'on la redemande ; un pilote bloqué ne retient pas HAPPY


def _essayer_camera(cv2, index, api, delai):
    """Ouvre la webcam avec un mode donné dans un fil à part ; abandonne si elle n'a pas donné d'image à temps."""
    boite, verrou = {}, threading.Lock()

    def ouvrir():
        try:
            c = happy_camera.capture(cv2, index, api)
            if c.isOpened():
                c.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
                c.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
            else:
                c.release()
                c = None
        except Exception:
            c = None
        with verrou:
            if c is not None and boite.get("abandon"):
                c.release()                                # ouverte trop tard : on la rend tout de suite
            else:
                boite["camera"] = c
            boite["fini"] = True

    threading.Thread(target=ouvrir, daemon=True, name="happy-visage-ouverture-camera").start()
    fin = time.monotonic() + delai
    while time.monotonic() < fin and not boite.get("fini") and not _etat.get("annuler"):
        time.sleep(0.05)
    with verrou:
        camera = boite.get("camera")
        if camera is None:
            boite["abandon"] = True
            return None
    flux = _Flux(camera)
    while time.monotonic() < fin and flux.n == 0 and not _etat.get("annuler"):
        time.sleep(0.05)
    if flux.n == 0:
        flux.fermer()
        return None
    return flux


def _voyant(sens: int):
    """Le voyant « Caméra active » de la page. Un compteur : une webcam lente peut être rendue après la suivante."""
    with _verrou:
        _webcams[0] = max(0, _webcams[0] + sens)
        allume = _webcams[0] > 0
    gestes = getattr(_core, "_gestes", None)
    if gestes is not None:
        gestes.signaler_camera("visage", allume)


def _ouvrir_camera(cv2):
    """Renvoie un _Flux qui a déjà donné une image, ou None. Sous Windows, essaie DirectShow puis Media Foundation."""
    index = int(_core.CONFIG.get("visage_camera", _core.CONFIG.get("gestes_camera", 0)) or 0)
    happy_camera.essais.clear()
    for k, (nom, api) in enumerate(happy_camera.modes(cv2)):
        if _etat.get("annuler"):
            return None
        if k:
            _etat["consigne"] = "La caméra tarde à répondre : j'essaie un autre mode…"
        debut = time.monotonic()
        flux = _essayer_camera(cv2, index, api, OUVERTURE_S * (1.5 if k else 1))
        if flux is not None:
            return flux
        happy_camera.essais.append(f"{nom} : aucune image en {time.monotonic() - debut:.1f} s")
    return None


def _apercu(cv2, image, visage):
    """Petite image pour l'écran de scan (en mémoire seulement)."""
    try:
        h, w = image.shape[:2]
        k = 320 / max(1, w)
        petite = cv2.resize(cv2.flip(image, 1), (320, int(h * k)))
        ok, jpg = cv2.imencode(".jpg", petite, [cv2.IMWRITE_JPEG_QUALITY, 70])
        _etat["image"] = "data:image/jpeg;base64," + base64.b64encode(jpg.tobytes()).decode() if ok else ""
        if visage is not None:                       # cadre du visage, en coordonnées 0..1 (image en miroir)
            x, y, l, hh = (float(v) for v in visage[:4])
            _etat["cadre"] = [round(1 - (x + l) / w, 3), round(y / h, 3), round(l / w, 3), round(hh / h, 3)]
        else:
            _etat["cadre"] = None
    except Exception:
        _etat["image"] = ""


def capturer(duree: float = 3.0, mouvement: bool = False, inscription: bool = False) -> dict:
    """Filme quelques secondes et renvoie {"empreintes": [...], "lacets": [...], "plusieurs": bool, "erreur": str}.
    `mouvement` : demande de tourner la tête (preuve de vie), le scan dure alors jusqu'à 2 × `duree`."""
    with happy_camera.gestes_en_pause():
        return _capturer(duree, mouvement, inscription)


def _capturer(duree: float, mouvement: bool, inscription: bool) -> dict:
    vide = {"empreintes": [], "lacets": [], "plusieurs": False}
    if not bibliotheque():
        return {**vide, "erreur": "Il faut opencv-python (installé par build_exe.bat) pour reconnaître les visages."}
    import cv2
    _etat["consigne"] = "Préparation de la reconnaissance…"
    try:
        detecteur = cv2.FaceDetectorYN.create(_modele("yunet"), "", (320, 240), 0.8, 0.3, 5)
        reconnaisseur = cv2.FaceRecognizerSF.create(_modele("sface"), "")
    except Exception as e:
        if _etat.get("annuler"):
            return {**vide, "erreur": MSG_ANNULE}
        return {**vide, "erreur": f"Modèle de visage indisponible : {str(e)[:100]}"}
    _etat["consigne"] = "Ouverture de la caméra…"
    flux = _ouvrir_camera(cv2)
    if flux is None:
        return {**vide, "erreur": MSG_ANNULE if _etat.get("annuler") else happy_camera.raison(MSG_CAMERA, "visage")}
    empreintes, lacets, plusieurs = [], [], False
    debut, fin = time.monotonic(), time.monotonic() + (duree * 2 if mouvement else duree)
    vu = 0
    try:
        while time.monotonic() < fin:
            if _etat.get("annuler"):
                return {**vide, "erreur": MSG_ANNULE}
            if flux.n == vu:                              # pas de nouvelle image
                if time.monotonic() - flux.t > SANS_IMAGE_S:
                    return {**vide, "erreur": "La webcam a cessé d'envoyer des images. " + MSG_CAMERA[len("La webcam ne répond pas. "):]}
                time.sleep(0.03)
                continue
            vu, image = flux.n, flux.image
            if time.monotonic() - debut < CHAUFFE_S:         # exposition pas encore réglée : image montrée, pas analysée
                _apercu(cv2, image, None)
                continue
            h, w = image.shape[:2]
            detecteur.setInputSize((w, h))
            _n, visages = detecteur.detect(image)
            visage = None
            if visages is not None and len(visages):
                plusieurs = plusieurs or len(visages) > 1
                visage = max(visages, key=lambda v: v[2] * v[3])
                la = lacet(visage)
                lacets.append(la)
                if abs(la) < 0.12:                       # l'empreinte se prend de face
                    aligne = reconnaisseur.alignCrop(image, visage)
                    empreintes.append([float(x) for x in reconnaisseur.feature(aligne).flatten()])
            _apercu(cv2, image, visage)
            ecoule = time.monotonic() - debut
            if mouvement:
                gauche, droite = any(x <= -TOURNE for x in lacets), any(x >= TOURNE for x in lacets)
                _etat["consigne"] = ("Place ton visage dans le cercle." if visage is None else
                                     "Regarde la caméra, de face." if len(empreintes) < 6 else
                                     ("Tourne lentement la tête vers la gauche…" if inscription else "Tourne légèrement la tête à gauche.") if not gauche else
                                     ("…puis vers la droite." if inscription else "Puis à droite.") if not droite else "C'est bon.")
                _etat["progres"] = min(1.0, (min(len(empreintes), 6) / 6 + gauche + droite) / 3)
                if len(empreintes) >= 6 and gauche and droite:
                    break
            else:
                _etat["consigne"] = "Regarde la caméra." if visage is not None else "Je ne vois pas de visage : mets-toi face à la caméra."
                _etat["progres"] = min(1.0, ecoule / duree)
            time.sleep(0.06)
    finally:
        flux.fermer()
    return {"empreintes": empreintes, "lacets": lacets, "plusieurs": plusieurs, "erreur": ""}


def _scan(nom: str, travail):
    """Un seul scan à la fois ; l'image disparaît à la fin. Le seul passage vers la webcam : rien ne s'ouvre sans permise()."""
    if not permise():
        return {"ok": False, "message": MSG_RESERVE}
    if _etat["en_cours"]:
        return {"ok": False, "message": "Un scan du visage est déjà en cours."}
    refus = happy_camera.verifier("visage", _etat.get("reprise"))
    if refus:
        return {"ok": False, "inconnu": True, "message": refus}
    _etat.update(en_cours=nom, consigne="Préparation…", progres=0.0, image="", cadre=None, resultat=None, annuler=False)
    try:
        r = travail()
    except Exception as e:
        _core.logger.exception("Scan du visage impossible.")
        r = {"ok": False, "message": f"Scan du visage impossible ({str(e)[:100]})."}
    _etat.update(en_cours="", consigne="", image="", cadre=None, resultat=r, message=r.get("message", ""), annuler=False)
    return r


# ------------------------------------------------------------------ ce que HAPPY en fait
def nouveau_profil(nom: str) -> dict:
    """La personne inconnue a donné son nom et dit oui : un nouveau scan guidé, puis seulement alors le profil et
    l'empreinte sont écrits. Un scan raté ou annulé ne laisse rien, ni profil ni visage."""
    profils = getattr(_core, "_profils", None)
    nom = re.sub(r"\s+", " ", str(nom or "")).strip()[:30]
    if profils is None or not nom:
        return {"ok": False, "message": "Donne un nom au profil."}
    if profils.trouver_par_nom(nom):
        return {"ok": False, "message": "Un profil porte déjà ce nom : choisis-en un autre."}

    def creer():
        ok, message = profils.creer(nom)
        return ((profils.trouver_par_nom(nom) or {}).get("id") if ok else None), message
    r = _inscrire(None, nom, creer)
    if r.get("ok"):
        profils.activer(r["profil"])
        r["message"] = f"Bienvenue {nom}. Ton profil est créé, avec sa propre mémoire."
    return r


def _peut_proposer(r: dict) -> bool:
    """Proposer un profil : un seul visage, bien vu, inconnu de tous, et l'option allumée."""
    profils = getattr(_core, "_profils", None)
    return bool(str(r.get("message", "")).startswith("Visage non reconnu") and not r.get("plusieurs") and profils is not None
                and _core.CONFIG.get("visage_nouveaux", True) and len(profils.tous()) < profils.MAX_PROFILS)


def apprendre(profil: str = "") -> dict:
    """« Apprends mon visage » (profil actif) ou « apprends le visage de Léa »."""
    profils = getattr(_core, "_profils", None)
    if profil and profils is not None:
        p = profils.trouver_par_nom(profil)
        if not p:
            return {"ok": False, "message": f"Je ne connais pas de profil « {profil} ». Crée-le d'abord dans Réglages › Profils."}
    else:
        p = profils.trouver(profils.actif_id()) if profils is not None else {"id": "principal", "nom": "toi"}
    return _inscrire(p["id"], p.get("prenom") or p.get("nom") or p["id"])


def _inscrire(ident, qui: str, creer=None) -> dict:
    """Scan guidé, contrôles, puis enregistrement de l'empreinte. `creer` : crée le profil au dernier moment."""
    def travail():
        nonlocal ident
        c = capturer(5.0, mouvement=True, inscription=True)        # comme un téléphone : de face, puis on tourne la tête
        if c["erreur"]:
            return {"ok": False, "message": c["erreur"]}
        if c["plusieurs"]:
            return {"ok": False, "message": "Je vois plusieurs visages : recommence seul devant la caméra."}
        if len(c["empreintes"]) < 6:
            return {"ok": False, "message": "Je n'ai pas bien vu ton visage : recommence, de face, bien éclairé."}
        d = _lire()
        e = moyenne(c["empreintes"])
        autre = identifier(e, {k: v for k, v in d.items() if k != ident})
        if not autre["inconnu"]:
            return {"ok": False, "message": "Ce visage ressemble déjà à un autre profil : je ne l'enregistre pas."}
        pas = max(1, len(c["empreintes"]) // 12)
        echantillons = [[round(x, 5) for x in moyenne([v])] for v in c["empreintes"][::pas][:12]]
        if creer is not None:
            ident, message = creer()
            if not ident:
                return {"ok": False, "message": message}
        d[ident] = {"emb": [round(x, 6) for x in e], "embs": echantillons, "n": len(c["empreintes"]), "t": int(time.time()),
                      "mouvement": vivant(c["lacets"])}
        _ecrire(d)
        _core.CONFIG["visage_propose"] = True
        _core.sauvegarder_config()
        return {"ok": True, "profil": ident, "message": f"Visage de {qui} enregistré. Je te reconnaîtrai à l'ouverture de HAPPY."}
    return _scan("apprendre", travail)


def reconnaitre(mouvement: bool = False, changer_profil: bool = True) -> dict:
    """Scan, puis le profil reconnu (ou inconnu). `mouvement` : preuve de vie (tourner la tête)."""
    def travail():
        if not _lire():
            return {"ok": False, "inconnu": True, "message": "Aucun visage enregistré : dis « apprends mon visage »."}
        c = capturer(4.0, mouvement=mouvement)
        if c["erreur"]:
            return {"ok": False, "inconnu": True, "message": c["erreur"]}
        if len(c["empreintes"]) < 3:
            return {"ok": False, "inconnu": True, "message": "Je n'ai pas vu de visage de face."}
        r = identifier(moyenne(c["empreintes"]))
        r["vivant"] = vivant(c["lacets"])
        r["plusieurs"] = c["plusieurs"]
        _etat["dernier"] = {"profil": r["profil"], "score": r["score"], "t": time.time(), "inconnu": r["inconnu"]}
        profils = getattr(_core, "_profils", None)
        p = (profils.trouver(r["profil"]) if (profils is not None and r["profil"]) else None) or {}
        qui = p.get("prenom") or p.get("nom") or r["profil"]
        if r["inconnu"]:
            if r["score"] >= SEUIL:                     # ressemble à deux profils à la fois
                return {**r, "ok": False, "message": "Visage trop proche de deux profils : je ne choisis pas."}
            return {**r, "ok": False, "message": (f"Visage non reconnu (ressemblance {r['score']:.0%}, il en faut {SEUIL:.0%}). "
                                                  "Si c'est bien toi : mets-toi face à l'écran, bien éclairé, ou refais ton visage "
                                                  "dans Réglages › Profils.")}
        if r["score"] >= SEUIL + 0.12:                  # reconnaissance sûre : HAPPY s'habitue à ton visage (lumière, lunettes…)
            _completer(r["profil"], moyenne(c["empreintes"]))
        if mouvement and not r["vivant"]:
            return {**r, "ok": False, "message": "Visage reconnu, mais il n'a pas bougé : tourne la tête quand je le demande."}
        if changer_profil and profils is not None and profils.actif_id() != r["profil"]:
            profils.activer(r["profil"])
        return {**r, "ok": True, "message": f"Bonjour {qui}."}
    r = _scan("verifier" if mouvement else "reconnaitre", travail)
    reseau = getattr(_core, "_reseau", None)
    if changer_profil and reseau is not None and not r.get("message", "").startswith("Un scan"):
        try:
            reseau.visage_reconnu(r)                        # ouvre (créateur) ou ferme l'analyse du réseau
        except Exception:
            _core.logger.exception("Analyse du réseau : reconnaissance non transmise.")
    return r


def _completer(ident: str, e: list):
    """Ajoute une empreinte sûre au profil (les 12 de l'inscription restent ; les autres tournent)."""
    with _verrou:
        d = _lire()
        p = d.get(ident)
        if not p:
            return
        embs = p.get("embs") or []
        embs.append([round(x, 5) for x in e])
        if len(embs) > ECHANTILLONS_MAX:
            embs = embs[:12] + embs[-(ECHANTILLONS_MAX - 12):]
        p["embs"] = embs
        _ecrire(d)


def verifier(profils_autorises) -> dict:
    """Pour un verrou (analyse du réseau) : visage reconnu, VIVANT, et parmi `profils_autorises`."""
    r = reconnaitre(mouvement=True, changer_profil=False)
    if r.get("ok") and r.get("profil") not in set(profils_autorises):
        return {**r, "ok": False, "message": "Visage reconnu, mais ce profil n'a pas accès à cette fonction."}
    return r


def oublier(profil: str = "") -> str:
    profils = getattr(_core, "_profils", None)
    ident = (profils.trouver_par_nom(profil) or {}).get("id") if (profil and profils) else (profils.actif_id() if profils else "principal")
    return "Empreinte du visage effacée." if effacer(ident) else "Je n'avais pas d'empreinte de visage pour ce profil."


def a_l_ouverture():
    """Au démarrage de HAPPY : si des visages sont enregistrés et l'option active, on reconnaît la personne."""
    if not (permise() and _core.CONFIG.get("visage_ouverture", True) and _lire() and bibliotheque()):
        return
    attendre_ecran()
    reseau = getattr(_core, "_reseau", None)
    createur = bool(reseau is not None and reseau.createur()[0])   # PC du créateur : preuve de vie (tourner la tête)
    r = _avec_ecran(reconnaitre, mouvement=createur, accueil=True)
    if r.get("message", "").startswith("Je n'ai pas vu"):       # personne devant l'écran à l'instant : un 2e essai
        time.sleep(1.5)
        r = _avec_ecran(reconnaitre, mouvement=createur, accueil=True)
    m = r.get("message", "")
    if r.get("ok"):
        _core.notifier(m, "info")
    elif _inconnu(r):
        # quelqu'un qu'HAPPY ne connaît pas : un simple accueil, sans détail (le détail reste pour « qui suis-je ? »)
        _core.notifier("Bienvenue.", "info")
    elif r.get("inconnu") and not m.startswith(("La webcam", "La caméra", "Windows bloque", "Il faut", "Modèle", "Scan", "Un scan")):
        _core.notifier(m + " Je reste sur le profil en cours.", "info")
    elif createur and m and not m.startswith("Un scan"):
        # PC du créateur : un échec (pas bougé, pas vu, webcam…) ne reste jamais silencieux, sinon l'accès « ne marche pas » sans raison
        _core.notifier(m + " Analyse du réseau non ouverte : « Qui suis-je ? » (Ctrl+K) pour réessayer.", "info")


def attendre_ecran(maxi: float = 30.0):
    """Le scan d'ouverture attend que l'écran de HAPPY soit branché : sinon sa consigne (« tourne la tête ») et son
    résultat partent avant que la fenêtre écoute, et l'on ne voit que la lumière de la webcam."""
    debut = time.time()
    while time.time() - debut < maxi:
        pret = getattr(_core, "interface_connectee", None)
        if pret is None and time.time() - debut > 5.0:      # pas d'écran (mode console) : inutile d'attendre plus
            break
        try:
            if pret is not None and pret():
                break
        except Exception:
            break
        time.sleep(0.3)
    time.sleep(2.0)                                    # laisse l'écran se dessiner


def _interface(**d):
    try:
        _core.evenement_interface("visage", **d)
    except Exception:
        pass


# ------------------------------------------------------------------ écran et voix
def etat() -> dict:
    if not permise():
        return {"reservee": True, "bibliotheque": False, "proposer": False, "visages": [], "en_cours": "",
                "demande": _etat["demande"], "reponse": _etat["reponse"]}
    d = _lire()
    profils = getattr(_core, "_profils", None)
    noms = {}
    for ident in d:
        p = (profils.trouver(ident) if profils is not None else None) or {}
        noms[ident] = p.get("prenom") or p.get("nom") or ident
    return {"bibliotheque": bibliotheque(), "ouverture": bool(_core.CONFIG.get("visage_ouverture", True)),
            "nouveaux": bool(_core.CONFIG.get("visage_nouveaux", True)),
            "proposer": bool(bibliotheque() and not d and not _core.CONFIG.get("visage_propose")),
            "visages": [{"profil": k, "nom": noms[k], "t": v.get("t", 0)} for k, v in d.items()],
            "en_cours": _etat["en_cours"], "consigne": _etat["consigne"], "progres": round(_etat["progres"], 2),
            "image": _etat["image"] if _etat["en_cours"] else "", "cadre": _etat.get("cadre") if _etat["en_cours"] else None,
            "resultat": _etat["resultat"], "message": _etat["message"], "dernier": _etat["dernier"],
            "demande": _etat["demande"], "reponse": _etat["reponse"]}


def _inconnu(r: dict) -> bool:
    """Un vrai visage, bien vu, qui n'est aucun des profils (pas une panne de webcam ni « je n'ai vu personne »)."""
    return bool(r.get("inconnu")) and str(r.get("message", "")).startswith(("Visage non reconnu", "Visage trop proche"))


def _avec_ecran(fonction, *args, accueil: bool = False, **kw):
    """Lance un scan en montrant l'écran de scan du PC, puis sa vraie réponse. `accueil` (ouverture de HAPPY) : une
    personne inconnue voit juste « Bienvenue. », sans pourcentage de ressemblance ni conseil technique."""
    _interface(ouvrir=True, apprendre=fonction in (apprendre, nouveau_profil))
    # Windows refuse la caméra : ce même scan repart tout seul une fois l'accès donné (happy_camera)
    _etat["reprise"] = lambda: _avec_ecran(fonction, *args, accueil=accueil, **kw)
    try:
        r = fonction(*args, **kw)
    finally:
        _etat["reprise"] = None
    if accueil and _inconnu(r):
        _interface(fin=True, ok=True, message="Bienvenue.")
    else:
        _interface(fin=True, ok=bool(r.get("ok")), message=r.get("message", ""))
    if fonction is reconnaitre and _peut_proposer(r):
        _interface(nouveau=True)                          # la page demande ; rien n'est gardé de ce scan
    return r


def _lancer(fonction, *args):
    """Lance un scan en arrière-plan. Son numéro (« demande ») est renvoyé tout de suite : l'écran attend
    la réponse qui porte CE numéro, même si le scan est refusé (un autre déjà en cours) ou échoue."""
    with _verrou:
        n = _etat["demande"] = _etat["demande"] + 1

    def fil():
        try:
            r = _avec_ecran(fonction, *args)
        except Exception as e:
            _core.logger.exception("Scan du visage impossible.")
            r = {"ok": False, "message": f"Scan du visage impossible ({str(e)[:100]})."}
        _etat["reponse"] = {"demande": n, "ok": bool(r.get("ok")), "message": r.get("message", "")}

    threading.Thread(target=fil, daemon=True, name="happy-visage").start()
    time.sleep(0.2)


def regler(cle: str, valeur=None) -> dict:
    if not permise():
        return {**etat(), "ok": False, "message": MSG_RESERVE}
    if cle == "apprendre":
        _lancer(apprendre, str(valeur or ""))
    elif cle == "reconnaitre":
        reseau = getattr(_core, "_reseau", None)
        _lancer(reconnaitre, bool(reseau is not None and reseau.createur()[0]))   # PC du créateur : preuve de vie, comme à l'ouverture
    elif cle == "annuler":
        if _etat["en_cours"]:
            _etat["annuler"] = True
    elif cle == "oublier":
        _etat["message"] = oublier(str(valeur or ""))
    elif cle == "plus_tard":                           # « Plus tard » sur la proposition de configuration
        _core.CONFIG["visage_propose"] = True
        _core.sauvegarder_config()
    elif cle == "nouveau_profil":
        v = valeur if isinstance(valeur, dict) else {}
        if v.get("oui") is not True:
            return {**etat(), "ok": False, "message": "Rien n'est enregistré sans ton accord."}
        _lancer(nouveau_profil, str(v.get("nom") or ""))
    elif cle == "nouveaux":
        _core.CONFIG["visage_nouveaux"] = bool(valeur)
        _core.sauvegarder_config()
    elif cle == "ouverture":
        _core.CONFIG["visage_ouverture"] = bool(valeur)
        _core.sauvegarder_config()
    return etat()


_RE_APPRENDS = re.compile(r"^(?:apprends|enregistre|memorise)[- ](?:mon visage|ma tete|le visage (?:de|d') ?(.+))$")
_RE_OUBLIE = re.compile(r"^(?:oublie|efface)[- ](?:mon visage|le visage (?:de|d') ?(.+))$")
_RE_QUI = re.compile(r"^(?:qui suis[- ]je|tu me reconnais|reconnais[- ]moi|scanne mon visage)$")


def traiter_reflexe(t: str, original: str = ""):
    n = re.sub(r"^(?:(?:hey |dis |ok )?happy[ ,]+)", "", _norm(original or t)).strip(" ?!.")
    m = _RE_APPRENDS.match(n)
    if (m or _RE_QUI.match(n)) and not permise():
        return MSG_RESERVE
    if m:
        return _avec_ecran(apprendre, (m.group(1) or "").strip())["message"]
    m = _RE_OUBLIE.match(n)
    if m:
        return oublier((m.group(1) or "").strip())
    if _RE_QUI.match(n):
        return _avec_ecran(reconnaitre)["message"]
    return None


def repondre(texte: str):
    """Téléphone et Telegram : la caméra est celle du PC, on n'y touche pas d'ici."""
    n = _norm(texte).strip(" ?!.")
    if _RE_APPRENDS.match(n) or _RE_QUI.match(n):
        return MSG_RESERVE if not permise() else "La reconnaissance du visage se fait devant la webcam du PC, pas depuis le téléphone."
    return None


def enregistrer(core):
    global _core
    _core = core
    core.MODULES.append(sys.modules[__name__])
    core.INTERCEPTEURS_QUESTION.append(repondre)
    core.CONFIG.setdefault("visage_ouverture", True)
    try:
        _purger()
    except OSError:
        core.logger.exception("Ancienne empreinte du visage : effacement impossible.")
    happy_coffre.proteger(_chemin())                    # empreintes d'avant la 10.1, encore en clair
    if getattr(core, "_profils", None) is not None:
        core._profils.oublier_disparus(sys.modules[__name__])
    if not os.environ.get("JARVIS_TEST"):
        threading.Thread(target=a_l_ouverture, daemon=True, name="happy-visage-ouverture").start()
