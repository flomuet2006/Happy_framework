"""
H.A.P.P.Y. 10.2 -- VOIX SUPERTONIC (locale, voix d'homme naturelle : la voix de HAPPY, et celle de ses vidéos)
====================================================================
Supertonic 3 (Supertone) est un modèle de synthèse vocale de 99 millions de paramètres, en 31 langues, qui tourne sur le
processeur, sans Internet, avec onnxruntime (déjà là pour Piper). Dix voix sont fournies avec le modèle ; HAPPY utilise
par défaut une voix d'homme claire, posée et sûre d'elle, façon majordome, en conversation comme dans les vidéos. Elle ne copie la voix d'aucun acteur.

    * le modèle (≈ 130 Mo) se télécharge une fois, au premier lancement ou à ta demande, dans ~/.happy/voix/supertonic, et son empreinte est vérifiée ;
    * licences : code d'exemple de Supertone sous MIT (la suite d'étapes ci-dessous en vient), modèle sous OpenRAIL-M :
      usage libre, vidéos publiées comprises, à condition de dire que la voix est générée (les vidéos de HAPPY le disent)
      et de ne pas s'en servir pour se faire passer pour quelqu'un ;
    * en cas de souci, HAPPY repasse tout seul sur Piper, puis sur la voix de Windows.
"""
import hashlib
import json
import os
import re
import shutil
import tarfile
import threading
import time
import unicodedata
import urllib.request
import wave

import happy_intonation
import happy_timbre

_core = None
_verrou = threading.RLock()
_moteur = {"m": None, "erreur": "", "cout": 0.0}       # cout : secondes de calcul par seconde de voix et par pas, mesurées sur ce PC
_telechargement = {"en_cours": False, "message": "", "pourcent": 0}

URL = "https://github.com/k2-fsa/sherpa-onnx/releases/download/tts-models/sherpa-onnx-supertonic-3-tts-int8-2026-05-11.tar.bz2"
EMPREINTE = "82fa96f91c4ef8abaae3a14a3f4153facf88bed821d1f7331cec2700f432c427"
FICHIERS = ("duration_predictor.int8.onnx", "text_encoder.int8.onnx", "vector_estimator.int8.onnx", "vocoder.int8.onnx",
            "tts.json", "unicode_indexer.bin", "voice.bin")
LANGUES = ("fr", "en", "es", "de", "ja")
ETAPES = 8                     # pas de calcul du son : plus haut = plus fin et plus lent (5 à 12)
LECTURES = (7, 11, 23, 31, 47, 59)       # hasards de départ : autant de façons de lire la même phrase
ETAPES_VITE = 5                # pour répondre sans attendre
PAUSE_VIRGULE = 0.2            # s de silence quand une longue phrase est coupée à une virgule
VOIX = {"homme_majordome": 7, "homme_expressif": 10, "homme_grave": 6, "homme": 9, "homme_vif": 5}      # numéros dans voice.bin ; la première est la voix automatique
MELANGE = (6, 5, 0.3)          # la voix 10 n'est pas dans voice.bin : c'est la grave, avec 30 % de la vive, pour un ton de majordome calme et expressif
HAUTEURS = {"homme_majordome": 104, "homme_expressif": 102, "homme_grave": 90, "homme": 91, "homme_vif": 131}      # Hz : la hauteur habituelle de chaque voix, gardée d'une phrase à l'autre
GRAVE = {"homme_expressif": 1.5}         # demi-tons en moins : la voix entière descend, timbre compris, comme une bande ralentie ; _debit rattrape le temps
VITESSE = 1.05
RYTHME = {"fr": (0.772, 0.163, 0.067), "en": (0.644, 0.176, 0.074)}      # durée habituelle de la première voix : une part fixe, puis par syllabe, puis par virgule (s)
INTONATION = ("fr", "en")                # langues dont les fins de phrase sont vérifiées ; les autres sont dites telles que le modèle les lit
POSE = {"homme_majordome": 0.88, "homme_expressif": 0.90}         # part du débit : il prend son temps
PHRASE_COURTE = 60             # une réponse courte (« C'est fait. ») est gardée en mémoire vive : redite, elle part tout de suite
LONGUEUR_MAX = 260             # caractères par morceau : au-delà la voix se fatigue
_SIGNES = str.maketrans({"–": "-", "‑": "-", "—": "-", "_": " ", "“": '"', "”": '"', "«": "", "»": "", "‘": "'", "’": "'", "`": "'",
                         "[": " ", "]": " ", "|": " ", "/": " ", "#": " ", "→": " ", "←": " ", "\\": " ", "\u202f": " ", "\xa0": " "})


# Les phrases de la présentation, dites par la première voix : le hasard de départ qui donne la lecture la plus naturelle, choisi parmi quatorze. {} : ton prénom.
MEILLEURES = {
    "Bonsoir.": 31, "My name is HAPPY, and I work for {}.": 11, "Je lis tes mails et je prépare les réponses.": 127,
    "Je transforme tes cours en fiches et en quiz, et je te fais réviser.": 83, "I open your apps, arrange your windows, set the sound.": 7,
    "A lost document?": 97, "Je l'écris, je l'essaie, et je l'ouvre.": 59, "Un cours difficile ?": 113,
    "Je documente ton code, je vérifie qu'aucun secret n'y traîne, puis je publie.": 127, "Je surveille la maison.": 151,
    "An unknown device on the wifi?": 47, "Je te suis aussi sur ton téléphone.": 101, "Two claps, and I'm there.": 47,
    "And when you want to build something big…": 113, "I am HAPPY.": 31, "Je m'appelle HAPPY, et je travaille pour {}.": 127, "Let me show you.": 97,
    "Rien ne part sans ton accord.": 127, "I turn your lessons into notes and quizzes, and I help you revise.": 139, "By voice.": 83,
    "I search through what is written inside.": 11, "An idea for an app?": 47, "J'en fais une vidéo animée, avec la voix.": 31,
    "Et seulement si tu me dis oui.": 47, "Un appareil inconnu sur le wifi ?": 59, "I warn you.": 59, "I'm also with you on your phone.": 127,
    "A closed fist, and I go quiet.": 71, "we go to the workshop.": 11, "And this is only the beginning.": 7, "Laisse-moi te montrer.": 11,
    "Bonjour.": 11, "I read your emails and prepare the replies.": 83, "J'ouvre tes applis, je range tes fenêtres, je règle le son.": 113,
    "Un document perdu ?": 31, "Une idée d'appli ?": 113, "Describe it.": 47, "A hard lesson?": 139,
    "I document your code, check that no secret is left in it, then publish.": 101, "Je te préviens.": 23,
    "Si ton PC ralentit, je cherche pourquoi, et je le répare avec toi.": 7, "Deux claquements de mains, et j'arrive.": 11,
    "Et quand tu veux construire quelque chose de grand…": 71, "Je suis HAPPY.": 59, "Good evening.": 47, "Hello.": 23,
    "Nothing goes out without your approval.": 59, "À la voix.": 47, "Je cherche dans ce qu'il y a écrit dedans.": 71, "Décris-la.": 11,
    "I write it, test it, and open it.": 97, "I turn it into an animated video, with a voice.": 139, "And only if you say yes.": 71,
    "I watch over the house.": 7, "If your PC slows down, I look for the reason and repair it with you.": 11, "Un poing fermé, et je me tais.": 71,
    "on passe à l'atelier.": 23, "Et ce n'est que le début.": 31}

# Ce que le modèle lit mal en français, écrit comme il se dit.
_FRANCAIS = [(re.compile(m), r) for m, r in (
    (r"\b([01]?\d|2[0-3]) ?h ?([0-5]\d)\b", r"\1 heures \2"), (r"\b([01]?\d|2[0-3]) ?h\b", r"\1 heures"), (r"\b(0?1) heures\b", "une heure"),
    (r"(?<=\d) ?Go\b", " gigaoctets"), (r"(?<=\d) ?Mo\b", " mégaoctets"), (r"(?<=\d) ?Ko\b", " kilooctets"), (r"(?<=\d) ?To\b", " téraoctets"),
    (r"(?<=\d) ?km\b", " kilomètres"), (r"(?<=\d) ?min\b", " minutes"), (r"(?<=\d),(?=\d)", " virgule "), (r"(?<=\d)\.(?=\d)", " point "))]
_UNITES = ("zéro un deux trois quatre cinq six sept huit neuf dix onze douze treize quatorze quinze seize dix-sept dix-huit dix-neuf").split()
_DIZAINES = {2: "vingt", 3: "trente", 4: "quarante", 5: "cinquante", 6: "soixante", 7: "soixante", 8: "quatre-vingt", 9: "quatre-vingt"}
_courtes = {}                                                  # réponses courtes déjà dites {(texte, langue, voix, vitesse, effet): son}


# Ces mots-là, il les dit bien mieux écrits à l'oreille (vérifié en faisant réécouter les phrases à Whisper : « HAPPY » devenait « Apille », « 87 », « 47 » ; « atelier » se disait « atlier »).
_OREILLE = [(re.compile(m, re.I), r) for m, r in ((r"\bhappy\b", "Hapi"), (r"\batelier(s?)\b", r"ateulier\1"), (r"\bPC\b", "pécé"), (r"\bton oui(?=\s*(?:[.,;:!?…]|$))", "ton wi"), (r"\bquiz\b", "couize"), (r"\bdix[- ]sept\b", "dissète"), (r"\bsept\b", "sète"), (r"\bsoixante\b", "soissante"), (r"\bquatre[- ]vingts?\b", "quatrevint"), (r"\bvingts?\b", "vint"))]


def _en_lettres(n: int) -> str:
    """1563 -> mille cinq cent soixante-trois : en chiffres, le modèle se trompe parfois de nombre."""
    if n < 20:
        return _UNITES[n]
    if n < 100:
        d, u = divmod(n, 10)
        if d in (7, 9):
            u += 10
        if u == 0:
            return _DIZAINES[d] + ("s" if d == 8 else "")
        return _DIZAINES[d] + (" et " if u in (1, 11) and d < 8 else "-") + _UNITES[u]
    for valeur, nom in ((10 ** 9, "milliard"), (10 ** 6, "million"), (1000, "mille"), (100, "cent")):
        if n >= valeur:
            q, reste = divmod(n, valeur)
            q_dit = re.sub(r"(vingt|cent)s$", r"\1", _en_lettres(q)) if valeur == 1000 else _en_lettres(q)
            debut = nom if q == 1 and valeur <= 1000 else f"{q_dit} {nom}" + ("s" if q > 1 and (valeur > 1000 or (valeur == 100 and not reste)) else "")
            return debut + (" " + _en_lettres(reste) if reste else "")
    return str(n)


def _nombre(m) -> str:
    chiffres = re.sub(r"\s", "", m.group(0))
    if len(chiffres) > 12 or (chiffres[0] == "0" and len(chiffres) > 2):
        return " ".join(_UNITES[int(c)] for c in chiffres)
    return ("zéro " if chiffres[0] == "0" and len(chiffres) == 2 else "") + _en_lettres(int(chiffres))


def _prenom() -> str:
    return _core.prenom_utilisateur() if hasattr(_core, "prenom_utilisateur") else ""


def _effet() -> str:
    """La présence de la voix choisie dans Réglages › Audio."""
    return str(getattr(_core, "CONFIG", {}).get("voix_effet") or "aucun")


def _dossier() -> str:
    return os.path.join(_core.DOSSIER_DONNEES, "voix", "supertonic")


def modele_present() -> bool:
    return all(os.path.isfile(os.path.join(_dossier(), f)) for f in FICHIERS)


def parle(langue: str) -> bool:
    return langue in LANGUES and modele_present()


def actif(langue: str = "") -> bool:
    """Une voix d'homme est celle de HAPPY (Réglages › Audio), et elle peut dire cette langue tout de suite."""
    return _core.CONFIG.get("voix_moteur") in VOIX and parle(langue or langue_parlee())


def langue_parlee() -> str:
    return (_core._voix_langue() or {}).get("langue") or "fr"


def _charger() -> dict:
    with _verrou:
        if _moteur["m"] is None:
            import numpy as np
            import onnxruntime as ort
            options = ort.SessionOptions()
            options.intra_op_num_threads = max(1, min(4, (os.cpu_count() or 2) // 2))       # le PC reste utilisable
            d = _dossier()
            sessions = [ort.InferenceSession(os.path.join(d, f), options, providers=["CPUExecutionProvider"]) for f in FICHIERS[:4]]
            with open(os.path.join(d, "tts.json"), encoding="utf-8") as f:
                reglages = json.load(f)
            with open(os.path.join(d, "voice.bin"), "rb") as f:
                brut = f.read()
            n, a, b, _n, c, e = (int(x) for x in np.frombuffer(brut[:48], dtype="<i8"))       # tailles, puis les deux tableaux
            valeurs = np.frombuffer(brut[48:], dtype="<f4")
            timbres, rythmes = valeurs[:n * a * b].reshape(n, a, b), valeurs[n * a * b:].reshape(n, c, e)
            i, k, part = MELANGE
            timbres, rythmes = (np.concatenate([x, ((1 - part) * x[i] + part * x[k])[None]]).astype(np.float32) for x in (timbres, rythmes))
            _moteur["m"] = {"duree": sessions[0], "texte": sessions[1], "pas": sessions[2], "son": sessions[3],
                            "lettres": np.fromfile(os.path.join(d, "unicode_indexer.bin"), dtype="<i4"),
                            "timbre": timbres, "rythme": rythmes,
                            "taux": int(reglages["ae"]["sample_rate"]),
                            "bloc": int(reglages["ae"]["base_chunk_size"]) * int(reglages["ttl"]["chunk_compress_factor"]),
                            "canaux": int(reglages["ttl"]["latent_dim"]) * int(reglages["ttl"]["chunk_compress_factor"])}
        return _moteur["m"]


def _preparer(texte: str, langue: str = "fr") -> str:
    for motif, dit in _FRANCAIS if langue == "fr" else ():
        texte = motif.sub(dit, texte)
    if langue == "fr":
        texte = re.sub(r"\b[1-9]\d{0,2}(?:[ \u202f\xa0]\d{3})+\b|\b\d+\b", _nombre, re.sub(r"\b1er\b", "premier", texte))
        texte = re.sub(r"(?<=[a-zé])-(?=(?:dix|onze|douze|treize|quatorze|quinze|seize|vingt|un|deux|trois|quatre|cinq|six|sept|huit|neuf)\b)", " ", texte)
        for motif, dit in _OREILLE:
            texte = motif.sub(dit, texte)
    else:
        texte = re.sub(r"\bHAPPY\b", "Happy", texte)             # en majuscules, il l'épelle
    t = re.sub(r"[☀-➿\U0001f000-\U0001faff♥☆♡©]", "", texte.translate(_SIGNES))
    t = re.sub(r"\s+([,.'])", r"\1", re.sub(r"\s+", " ", t)).strip()
    return t if re.search(r"[.!?;:,'\")}…。」』]$", t) else t + "."


def _morceaux(texte: str) -> list:
    """Coupe aux fins de phrase, puis aux virgules si une phrase est trop longue."""
    r = [""]
    for bout in re.split(r"(?<=[.!?…。])\s+", texte):
        for p in ([bout] if len(bout) <= LONGUEUR_MAX else re.split(r"(?<=[,;:、])\s*", bout)):
            if r[-1] and len(r[-1]) + len(p) + 1 > LONGUEUR_MAX:
                r.append("")
            r[-1] = (r[-1] + " " + p).strip()
    return [x for x in r if x]


def _regulier(texte: str, langue: str, duree: float) -> float:
    """Le modèle dit une phrase vite et la suivante lentement : ce facteur ramène sa durée vers le débit habituel de la voix."""
    if langue not in RYTHME:
        return 1.0
    fixe, syllabe, virgule = RYTHME[langue]
    prevue = fixe + syllabe * len(re.findall(r"[aeiouyéèêàâîôûùœ]+", texte.lower())) + virgule * len(re.findall(r"[,;:]", texte))
    return max(0.8, min(1.25, (prevue / max(0.1, duree)) ** 0.85))


def _dire(m: dict, texte: str, langue: str, voix: int, vitesse: float, etapes: int = ETAPES, graine: int = 7):
    import numpy as np
    codes = np.array([ord(c) for c in f"<{langue}>{unicodedata.normalize('NFKD', texte)}</{langue}>"])
    ids = np.where(codes < len(m["lettres"]), m["lettres"][np.minimum(codes, len(m["lettres"]) - 1)], -1)
    ids = ids[ids >= 0].astype(np.int64)[None]
    masque = np.ones((1, 1, ids.shape[1]), np.float32)
    timbre, rythme = m["timbre"][voix:voix + 1], m["rythme"][voix:voix + 1]
    duree = m["duree"].run(None, {"text_ids": ids, "style_dp": rythme, "text_mask": masque})[0]
    duree = duree * (_regulier(texte, langue, float(duree.max())) if voix == next(iter(VOIX.values())) else 1.0) / vitesse
    encode = m["texte"].run(None, {"text_ids": ids, "style_ttl": timbre, "text_mask": masque})[0]
    n = max(1, int(-(-float(duree.max()) * m["taux"] // m["bloc"])))
    son = np.random.default_rng(graine).standard_normal((1, m["canaux"], n)).astype(np.float32)      # même texte, même voix à chaque fois
    for i in range(etapes):
        son = m["pas"].run(None, {"noisy_latent": son, "text_emb": encode, "style_ttl": timbre, "text_mask": masque,
                                  "latent_mask": np.ones((1, 1, n), np.float32), "current_step": np.array([i], np.float32),
                                  "total_step": np.array([etapes], np.float32)})[0]
    return m["son"].run(None, {"latent": son})[0].reshape(-1)[:int(float(duree.max()) * m["taux"])]


def synthese_vers(texte: str, chemin: str, langue: str = "fr", voix: str = "homme", vitesse: float = VITESSE, etapes: int = ETAPES, silence_avant: float = 0.0) -> bool:
    """Texte -> fichier WAV (16 bits, mono). False en cas d'échec : l'appelant prend une autre voix."""
    try:
        import numpy as np
        m, bouts = _charger(), []
        for x, genre in happy_intonation.phrases(texte, LONGUEUR_MAX, langue) if langue in INTONATION else [(x, "") for x in _morceaux(texte.strip())]:
            bouts += [happy_intonation.niveler(happy_intonation.decaler(_lire(m, x, langue, voix, vitesse, etapes, genre), -GRAVE.get(voix, 0.0))), np.zeros(int(happy_intonation.silence_apres(genre) * m["taux"]), np.float32)]
        audio = np.concatenate(bouts[:-1])                         # même gain partout : deux réponses de suite ont le même volume
        audio = happy_timbre.traiter(audio, m["taux"], _effet())
        audio = np.clip(audio * min(1.3, 0.89 / max(1e-4, float(np.abs(audio).max()))), -1, 1)
        _ecrire(chemin, (audio * 32767).astype("<i2").tobytes(), m["taux"], silence_avant)
        _moteur["erreur"] = ""
        return True
    except Exception as e:
        _moteur["erreur"] = str(e)[:160]
        _core.logger.exception("Supertonic : synthèse impossible, autre voix utilisée.")
        return False


def _lire(m: dict, texte: str, langue: str, voix: str, vitesse: float, etapes: int, genre: str):
    """Une phrase lue par le modèle, avec la bonne intonation. Quand rien ne presse (présentation, vidéo) et que le PC suit, il la lit plusieurs
    fois et la lecture la plus juste est gardée : elle n'a presque plus besoin de retouche."""
    essais, prepare, prenom = [], _preparer(texte, langue), _prenom()
    connue = MEILLEURES.get(re.sub(rf"\b{re.escape(prenom)}\b", "{}", texte) if prenom else texte) if voix == next(iter(VOIX)) else None
    for n, graine in enumerate((connue,) if connue else LECTURES):
        with _verrou:                                              # une lecture à la fois : une vidéo en préparation ne fait pas attendre une réponse
            debut = time.perf_counter()
            son = _dire(m, prepare, langue, VOIX[voix], max(0.7, min(1.6, vitesse * _debit(texte, voix))), etapes, graine)
            cout = (time.perf_counter() - debut) / max(0.5, len(son) / m["taux"]) / etapes
            _moteur["cout"] = cout if not _moteur["cout"] else 0.7 * _moteur["cout"] + 0.3 * cout
        if langue not in INTONATION:
            return son
        vue = happy_intonation.analyser(son, m["taux"], texte, genre, langue)
        essais.append((happy_intonation.defaut(vue, HAUTEURS[voix]), n, son, vue))
        if etapes < ETAPES or essais[-1][0] < 0.5 or _moteur["cout"] * etapes * (n + 2) > 0.9:
            break
    _note, _n, son, vue = min(essais, key=lambda e: e[:2])
    return happy_intonation.intoner(son, m["taux"], texte, genre, HAUTEURS[voix], vue, langue == "fr" or texte.rstrip(" .!?,").endswith(prenom or "\0"))


def _ecrire(chemin: str, son: bytes, taux: int, silence_avant: float = 0.0):
    with wave.open(chemin, "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(taux)
        f.writeframes(b"\x00\x00" * int(taux * silence_avant) + son)


def _debit(texte: str, voix: str) -> float:
    """Le modèle expédie les morceaux très courts (« C'est fait. ») : ils sont ralentis, d'autant plus qu'ils sont courts."""
    return 2 ** (GRAVE.get(voix, 0.0) / 12) * POSE.get(voix, 1.0) * (1 - 0.18 * max(0.0, 1 - len(texte) / 28))


def _etapes_parole(premiere: bool) -> int:
    """La première phrase part vite ; les suivantes, calculées pendant qu'il parle, sont plus fines, si le PC suit."""
    if premiere:
        return ETAPES_VITE
    return max(ETAPES_VITE, min(ETAPES, int(0.6 / _moteur["cout"]))) if _moteur["cout"] else ETAPES_VITE


def parole_vers(texte: str, chemin: str, silence_avant: float = 0.0) -> bool:
    """Une phrase de la conversation, avec la voix et le débit choisis dans Réglages › Audio."""
    langue, voix = langue_parlee(), _core.CONFIG.get("voix_moteur")
    vitesse = VITESSE * float(_core.CONFIG.get("voix_vitesse", 1.0) or 1.0)
    cle = (texte, langue, voix, round(vitesse, 2), _effet())
    garde = _courtes.get(cle)
    if garde is not None:
        _ecrire(chemin, *garde, silence_avant)
        return True
    if not synthese_vers(texte, chemin, langue, voix, vitesse, _etapes_parole(silence_avant <= PAUSE_VIRGULE), silence_avant):
        return False
    if len(texte) <= PHRASE_COURTE:
        with wave.open(chemin, "rb") as f:
            f.readframes(int(f.getframerate() * silence_avant))
            _courtes[cle] = (f.readframes(f.getnframes()), f.getframerate())
        while len(_courtes) > 60:
            _courtes.pop(next(iter(_courtes)))
    return True


def couper_parole(texte: str) -> list:
    """[(morceau, silence avant)] : HAPPY dit le premier pendant qu'il calcule le suivant. Une longue première phrase part dès une virgule."""
    phrases = [""]
    for p in re.split(r"(?<=[.!?…。])\s+", texte.strip()):
        if len(phrases[-1]) >= 24:
            phrases.append("")
        phrases[-1] = (phrases[-1] + " " + p).strip()
    pause = max(0.0, float(_core.CONFIG.get("voix_piper_pause", 0.40)))
    r = [(p, pause if i else 0.0) for i, p in enumerate(phrases) if p]
    virgule = min((m.end() for m in re.finditer(r"[,;:、]\s*", r[0][0]) if 30 <= m.end() <= len(r[0][0]) - 20), default=0) if r else 0
    if virgule and len(r[0][0]) > 80:
        premiere = r[0][0]
        r[:1] = [(premiere[:virgule].strip(), 0.0), (premiere[virgule:].strip(), PAUSE_VIRGULE)]
    return r


def telecharger() -> dict:
    """Télécharge le modèle (une seule fois), en arrière-plan."""
    if _telechargement["en_cours"]:
        return {"ok": False, "message": "Téléchargement déjà en cours."}
    _telechargement.update(en_cours=True, pourcent=0, message="Téléchargement de la voix d'homme naturelle (≈ 130 Mo)…")
    threading.Thread(target=_telecharger, daemon=True, name="jarvis-supertonic-dl").start()
    return {"ok": True, "message": _telechargement["message"]}


def _telecharger():
    d = _dossier()
    partiel = os.path.join(d, "modele.part")
    try:
        os.makedirs(d, exist_ok=True)
        empreinte, recu = hashlib.sha256(), 0
        with urllib.request.urlopen(urllib.request.Request(URL, headers={"User-Agent": "HAPPY"}), timeout=60) as r, open(partiel, "wb") as f:
            total = int(r.headers.get("Content-Length") or 0)
            while bloc := r.read(1 << 20):
                f.write(bloc)
                empreinte.update(bloc)
                recu += len(bloc)
                _telechargement["pourcent"] = int(recu * 100 / total) if total else 0
        if empreinte.hexdigest() != EMPREINTE:
            raise ValueError("fichier reçu différent de celui attendu")
        with tarfile.open(partiel, "r:bz2") as archive:
            for membre in archive:                                 # seulement les fichiers attendus, rangés à plat
                nom = os.path.basename(membre.name)
                if membre.isfile() and (nom in FICHIERS or nom == "LICENSE"):
                    with archive.extractfile(membre) as source, open(os.path.join(d, nom), "wb") as f:
                        shutil.copyfileobj(source, f)
        _moteur["m"] = None
        _telechargement["message"] = "Voix d'homme prête."
    except Exception as e:
        _core.logger.exception("Supertonic : téléchargement impossible.")
        _telechargement["message"] = f"Téléchargement impossible : {str(e)[:120]}"
    finally:
        _telechargement["en_cours"] = False
        if os.path.exists(partiel):
            os.remove(partiel)
    if actif():
        try:
            _charger()                                             # chargée maintenant : la prochaine réponse n'attend pas
        except Exception:
            _core.logger.exception("Supertonic : modèle illisible.")


def etat() -> dict:
    return {"modele": modele_present(), "telechargement": _telechargement["en_cours"], "pourcent": _telechargement["pourcent"],
            "message": _telechargement["message"] or _moteur["erreur"]}


def enregistrer(core):
    global _core
    _core = core
