"""
H.A.P.P.Y. 10.2 -- VOIX NATURELLE (locale : la voix de HAPPY, et celle de ses vidéos)
====================================================================
Pocket TTS (Kyutai) est un modèle de synthèse vocale de 100 millions de paramètres, fait pour tourner sur un processeur
ordinaire, sans Internet. HAPPY le calcule avec onnxruntime (déjà là pour Piper) : ni PyTorch ni carte graphique.

    * une langue = un modèle, dans ~/.happy/voix/naturelle/<langue> (≈ 130 Mo). Il se télécharge une fois, depuis la page officielle
      de Kyutai (≈ 220 Mo), son empreinte est vérifiée, puis il est allégé (poids sur 8 bits) et le fichier d'origine est effacé ;
    * la voix française est celle d'un narrateur de livres audio du domaine public (LibriVox, corpus CML-TTS), l'anglaise celle d'un
      locuteur du corpus VCTK. Aucune n'imite un acteur ; licences dans LICENCES_TIERCES.md ;
    * les graphes du calcul, sans leurs poids, et l'empreinte de la voix française sont dans web/voix ;
    * en cas de souci, HAPPY repasse tout seul sur Piper, puis sur la voix de Windows.
"""
import hashlib
import json
import os
import re
import shutil
import struct
import threading
import time
import urllib.request
import wave

import happy_pannes
import happy_timbre

_core = None
_verrou = threading.RLock()
_moteur = {"m": {}, "erreur": ""}                              # m : {langue: modèle chargé}
_telechargement = {"en_cours": False, "message": "", "pourcent": 0, "langue": ""}

URL = "https://huggingface.co/kyutai/pocket-tts-without-voice-cloning/resolve/0fc18535ef60b43603130f82832a2b6dbbe6b04b/languages/{}/"
# {langue: (nom chez Kyutai, {fichier: empreinte})}. La voix anglaise, espagnole et allemande vient avec le modèle, la française est dans web/voix.
MODELES = {
    "fr": ("french", {"model.safetensors": "56366cfed6c25bfcd3bf4c61e66e06efaf52e78a5d06e1dcade1c588495bc699",
                     "tokenizer.json": "6211acffe9cb95172f71f0051f18e26ea305b2b32ea00b331ee976551c70887f"}),
    "en": ("english", {"model.safetensors": "4c56cbd171c63e8a26ea61f5d48b8a0cd8f3c51f4652c0ab9a19bfcced8c931d",
                     "tokenizer.json": "f498428e1eafee50492f7be13dc9bfafcfc12e508cd0eb1b01c92ecd5d8c6687",
                     "embeddings/paul.safetensors": "940ebd4c051aec0a9f7802f5ba36f3265be68029f5ae01c4b1322d50cfb4e03d"}),
    "es": ("spanish", {"model.safetensors": "c4988ff376692f2ab1e85b17350755b08f16e49c0b5f0de8b271efa9abd71de7",
                     "tokenizer.json": "9ade09bbdc64ab2b59952b90773fa0890b780ece4fd5aef0d36a00c6ad5f0531",
                     "embeddings/paul.safetensors": "f12174f23762f26ca8808bc438273c709d851cffebf3338ee1c7361233f881f1"}),
    "de": ("german", {"model.safetensors": "9fe42605604832349e3f495177bde56b77ae8fee73b2ed4b63236092ccde7621",
                     "tokenizer.json": "2d77849811e3d1b6ae80e5b11b203f57e1847901104d8a0573b34f46f8dddb53",
                     "embeddings/paul.safetensors": "3b4afcddd3c88a4daa3a19a8e3d84a1c08cb06483442d3623d10bd00bdbe9bf5"}),
}
LANGUES = tuple(MODELES)
VOIX = ("homme",)                                              # la voix automatique
FICHIERS = ("pas.onnx", "pas.bin", "son.onnx", "son.bin", "lettres.json", "entree.npz")
TAUX = 24000
IMAGES = 12.5                                                  # pas de calcul par seconde de voix
VARIETE = 0.3                                                  # part de hasard dans la lecture : plus bas = plus régulier
FIN = -4.0                                                     # au-dessus, le modèle estime que la phrase est finie
VOLUME = 0.115                                                 # le même pour toutes les phrases : un « Oui. » ne doit pas être murmuré
PAUSE = 0.33                                                   # s de silence entre deux morceaux
PAUSE_VIRGULE = 0.2                                            # s de silence quand une longue phrase est coupée à une virgule
PHRASE_COURTE = 60             # une réponse courte (« C'est fait. ») est gardée en mémoire vive : redite, elle part tout de suite
LONGUEUR_MAX = 150             # caractères par morceau
_SIGNES = str.maketrans({"–": ",", "‑": "-", "—": ",", "_": " ", "“": "", "”": "", "„": "", '"': "", "«": "", "»": "", "‘": "'", "’": "'", "`": "'", ";": ",", ":": ",",
                         "(": "", ")": "", "[": "", "]": "", "|": " ", "/": " ", "#": " ", "→": " ", "←": " ", "\\": " ", "\u202f": " ", "\xa0": " "})


# Ce que le modèle lit mal en français, écrit comme il se dit.
_FRANCAIS = [(re.compile(m), r) for m, r in (
    (r"\b([01]?\d|2[0-3]) ?h ?([0-5]\d)\b", r"\1 heures \2"), (r"\b([01]?\d|2[0-3]) ?h\b", r"\1 heures"), (r"\b(0?1) heures\b", "une heure"),
    (r"(?<=\d) ?Go\b", " gigaoctets"), (r"(?<=\d) ?Mo\b", " mégaoctets"), (r"(?<=\d) ?Ko\b", " kilooctets"), (r"(?<=\d) ?To\b", " téraoctets"),
    (r"(?<=\d) ?km\b", " kilomètres"), (r"(?<=\d) ?min\b", " minutes"), (r"(?<=\d),(?=\d)", " virgule "), (r"(?<=\d)\.(?=\d)", " point "))]
_UNITES = ("zéro un deux trois quatre cinq six sept huit neuf dix onze douze treize quatorze quinze seize dix-sept dix-huit dix-neuf").split()
_DIZAINES = {2: "vingt", 3: "trente", 4: "quarante", 5: "cinquante", 6: "soixante", 7: "soixante", 8: "quatre-vingt", 9: "quatre-vingt"}
_courtes = {}                                                  # réponses courtes déjà dites {(texte, langue, vitesse, effet): son}

# Ces mots-là, il les dit mieux écrits à l'oreille (vérifié en faisant réécouter les phrases à Whisper).
_OREILLE = [(re.compile(m, re.I), r) for m, r in ((r"\bPC\b", "pécé"), (r"\bappli(s?)\b", r"application\1"))]


# « Un document perdu ? » : écrit avec un seul point d'interrogation, il le dit comme une affirmation ; avec deux, sa voix monte. « Où est-il ? » descend, comme chez nous.
_OUVERTE = re.compile(r"\b(?:qui|quoi|que|qu'est|où|quand|comment|pourquoi|combien|quel(?:le)?s?|lequel|laquelle|what|who|where|when|why|how|which|whose)\b", re.I)


def _monter(texte: str) -> str:
    return re.sub(r"[^.!?…]+\?(?!\?)", lambda m: m[0] if _OUVERTE.search(re.sub(r"\b(?:tu veux|veux-tu|est-ce) qu[e']", "", m[0], flags=re.I)) else m[0] + "?", texte)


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


def _effet() -> str:
    """La présence de la voix choisie dans Réglages › Audio."""
    return str(getattr(_core, "CONFIG", {}).get("voix_effet") or "aucun")


def signature(langue: str) -> str:
    """Change dès que la même phrase ne donnerait plus le même son : c'est la clé des phrases gardées de la présentation."""
    with open(_empreinte(langue), "rb") as f:
        return "naturelle1" + _effet() + hashlib.sha1(f.read()).hexdigest()[:8]


def _empreinte(langue: str) -> str:
    """La voix à prendre pour cette langue : celle livrée avec HAPPY, sinon celle livrée avec le modèle."""
    livree = os.path.join(_graphes(), f"{langue}.npy")
    return livree if os.path.isfile(livree) else os.path.join(_dossier(langue), "voix.npy")


def _graphes() -> str:
    import sys
    return os.path.join(getattr(sys, "_MEIPASS", None) or os.path.dirname(os.path.abspath(__file__)), "web", "voix")


def _dossier(langue: str = "") -> str:
    return os.path.join(_core.DOSSIER_DONNEES, "voix", "naturelle", langue)


def modele_present(langue: str = "") -> bool:
    langue = langue or langue_parlee()
    return os.path.isfile(_empreinte(langue)) and all(os.path.isfile(os.path.join(_dossier(langue), f)) for f in FICHIERS)


def parle(langue: str) -> bool:
    return langue in LANGUES and modele_present(langue)


def actif(langue: str = "") -> bool:
    """La voix naturelle est celle de HAPPY (Réglages › Audio), et elle peut dire cette langue tout de suite."""
    return _core.CONFIG.get("voix_moteur") in VOIX and parle(langue or langue_parlee())


def langue_parlee() -> str:
    return (_core._voix_langue() or {}).get("langue") or "fr"


class _Lettres:
    """Le texte en morceaux de mots connus du modèle : la suite la plus probable, comme le fait SentencePiece."""

    def __init__(self, chemin: str):
        with open(chemin, encoding="utf-8") as f:
            mots = json.load(f)["model"]["vocab"]
        self.mots = {m: (i, p) for i, (m, p) in enumerate(mots)}
        self.long, self.pire = max(map(len, self.mots)), min(p for _, p in mots) - 10

    def __call__(self, texte: str) -> list:
        codes = []
        for mot in re.findall("▁[^▁]*", "▁" + texte.replace(" ", "▁")):
            mieux = [(0.0, 0, [])] + [(-1e9, 0, [])] * len(mot)
            for j in range(1, len(mot) + 1):
                for i in range(max(0, j - self.long), j):
                    connu = self.mots.get(mot[i:j])
                    if connu:
                        essai = (mieux[i][0] + connu[1], i, [connu[0]])
                    elif i == j - 1:                               # signe inconnu : ses octets
                        essai = (mieux[i][0] + self.pire, i, [self.mots[f"<0x{o:02X}>"][0] for o in mot[i].encode()])
                    else:
                        continue
                    if essai[0] > mieux[j][0]:
                        mieux[j] = essai
            j, morceaux = len(mot), []
            while j:
                morceaux = mieux[j][2] + morceaux
                j = mieux[j][1]
            codes += morceaux
        return codes


def _charger(langue: str = "") -> dict:
    langue = langue or langue_parlee()
    with _verrou:
        if langue not in _moteur["m"]:
            import numpy as np
            import onnxruntime as ort
            options, d = ort.SessionOptions(), _dossier(langue)
            options.intra_op_num_threads = max(1, min(4, (os.cpu_count() or 2) // 2))       # le PC reste utilisable
            pas, son = (ort.InferenceSession(os.path.join(d, f), options, providers=["CPUExecutionProvider"]) for f in ("pas.onnx", "son.onnx"))
            with np.load(os.path.join(d, "entree.npz")) as e:
                m = {"pas": pas, "son": son, "mots": e["mots"].astype(np.float32), "entre": e["entre"].astype(np.float32).T, "lettres": _Lettres(os.path.join(d, "lettres.json"))}
                m["debut"] = (e["debut"].astype(np.float32) @ m["entre"])[None]
            voix = np.load(_empreinte(langue)).astype(np.float32)
            if voix.ndim == 2:                                     # la voix telle qu'entendue : le modèle l'écoute une fois, puis s'en souvient
                voix = pas.run(["nouveau"], {"x": voix[None], "passe": np.zeros((0, *voix_forme(pas)), np.float32), "bruit": np.zeros((1, 32), np.float32)})[0]
            m["voix"] = voix
            _moteur["m"].clear()                                   # une langue à la fois en mémoire
            _moteur["m"][langue] = m
        return _moteur["m"][langue]


def voix_forme(session) -> tuple:
    return tuple(next(e for e in session.get_inputs() if e.name == "passe").shape[1:])


def _preparer(texte: str, langue: str = "fr") -> str:
    for motif, dit in _FRANCAIS if langue == "fr" else ():
        texte = motif.sub(dit, texte)
    if langue == "fr":
        texte = re.sub(r"\b[1-9]\d{0,2}(?:[ \u202f\xa0]\d{3})+\b|\b\d+\b", _nombre, re.sub(r"\b1er\b", "premier", texte))
        for motif, dit in _OREILLE:
            texte = motif.sub(dit, texte)
    texte = re.sub(r"\bHAPPY\b", "Happy", texte)                   # en majuscules, il l'épelle
    t = re.sub(r"[☀-➿\U0001f000-\U0001faff♥☆♡©]", "", texte.translate(_SIGNES))
    t = re.sub(r"\s+([,.!?…'])", r"\1", " ".join(t.split()))
    t = re.sub(r"([.!?…])\s*,", r"\1", re.sub(r",(?:\s*,)+", ",", t)).strip(" ,-")
    t = t[:1].upper() + t[1:]
    return _monter(t if not t or t[-1] in ".!?…" else t + ".")


def _morceaux(texte: str) -> list:
    """Des morceaux de quelques phrases, coupés aux fins de phrase, puis aux virgules si une phrase est trop longue."""
    r = [""]
    for bout in re.split(r"(?<=[.!?…])\s+", texte.strip()):
        for p in ([bout] if len(bout) <= LONGUEUR_MAX else re.split(r"(?<=[,;:])\s*", bout)):
            if r[-1] and (len(r[-1]) + len(p) + 1 > LONGUEUR_MAX or r[-1].endswith("??") or p.endswith("??")):       # une question se dit d'un trait
                r.append("")
            r[-1] = (r[-1] + " " + p).strip()
    return [x for x in r if x]


def _dire(m: dict, texte: str, graine: int = 7):
    """Le texte préparé -> le son. Le modèle avance par pas de 80 ms et dit lui-même quand la phrase est finie. None : il ne s'est pas arrêté."""
    import numpy as np
    hasard, codes = np.random.default_rng(graine), m["lettres"](texte)          # même texte, même lecture à chaque fois
    maxi, reste = int((len(codes) / 3 + 2) * IMAGES), 5 if len(texte.split()) <= 4 else 3
    n = len(m["voix"])
    passe = np.zeros((n + len(codes) + maxi + 1, *m["voix"].shape[1:]), np.float32)
    passe[:n] = m["voix"]
    x, sons, fin = np.concatenate([m["mots"][codes], m["debut"]]), [], None
    for k in range(maxi):
        son, stop, neuf = m["pas"].run(["latent", "fin", "nouveau"], {"x": x[None], "passe": passe[:n], "bruit": hasard.standard_normal((1, 32)).astype(np.float32) * VARIETE ** 0.5})
        passe[n:n + len(neuf)] = neuf
        n += len(neuf)
        if fin is None and k >= 4 and stop[0, 0] > FIN:
            fin = k
        if fin is not None and k >= fin + reste:
            break
        sons.append(son[0])
        x = (son[0] @ m["entre"])[None]
    else:
        return None
    audio = m["son"].run(None, {"latents": np.array(sons, np.float32)[None]})[0].reshape(-1).copy()
    audio[:120] *= np.linspace(0, 1, 120, dtype=np.float32)
    audio[-240:] *= np.linspace(1, 0, 240, dtype=np.float32)
    return audio


def _etirer(son, vitesse: float):
    """Plus vite ou plus lentement, à la même hauteur : des tranches de 40 ms recollées là où elles se ressemblent."""
    import numpy as np
    if abs(vitesse - 1) < 0.02 or len(son) < 4000:
        return son
    pas, large = 480, 960
    fenetre, sortie = np.hanning(large + 1)[:-1].astype(np.float32), np.zeros(int(len(son) / vitesse) + 2 * large, np.float32)
    son, avant, k = np.concatenate([son, np.zeros(2 * large, np.float32)]), 0, 0
    while (k + 2) * pas < len(sortie) and int(k * pas * vitesse) + large + 240 < len(son):
        i = int(k * pas * vitesse)
        if k:
            suite, a = son[avant + pas:avant + pas + large], max(0, i - 240)
            zone = son[a:i + 240 + large]
            if len(suite) == large and len(zone) > large:
                i = a + int(np.argmax(np.correlate(zone, suite, "valid") / np.sqrt(np.convolve(zone ** 2, np.ones(large, np.float32), "valid") + 1e-3)))
        sortie[k * pas:k * pas + large] += son[i:i + large] * fenetre
        avant, k = i, k + 1
    return sortie[:k * pas]


def _lire(m: dict, texte: str, langue: str):
    """Un morceau, relu avec un autre hasard s'il ne s'arrête pas ou si sa durée ne colle pas au texte (un mot avalé ou répété)."""
    essais = []
    for graine in (7, 11, 23):
        with _verrou:                                              # une lecture à la fois : une vidéo en préparation ne fait pas attendre une réponse
            son = _dire(m, texte, graine)
        if son is not None:
            attendu = 0.35 + 0.062 * len(texte)
            ecart = max(len(son) / TAUX / attendu, attendu / max(0.1, len(son) / TAUX))
            if ecart < 1.9:
                return son
            essais.append((ecart, graine, son))
    if not essais:
        raise RuntimeError("la voix ne s'est pas arrêtée")
    return min(essais, key=lambda e: e[:2])[2]


def synthese_vers(texte: str, chemin: str, langue: str = "fr", voix: str = "homme", vitesse: float = 1.0, silence_avant: float = 0.0) -> bool:
    """Texte -> fichier WAV (16 bits, mono). False en cas d'échec : l'appelant prend une autre voix."""
    try:
        import numpy as np
        m, bouts = _charger(langue), []
        for x in _morceaux(_preparer(texte, langue)):
            bouts += [_lire(m, x, langue), np.zeros(int(PAUSE * TAUX), np.float32)]
        audio = _etirer(np.concatenate(bouts[:-1]), vitesse)
        audio = happy_timbre.traiter(audio, TAUX, _effet())
        fort = np.abs(audio)
        moyen = float(np.sqrt((fort[fort > 0.01] ** 2).mean())) if (fort > 0.01).any() else VOLUME
        audio = np.clip(audio * min(4.0, VOLUME / moyen, 0.95 / max(1e-4, float(fort.max()))), -1, 1)       # un seul gain du début à la fin
        _ecrire(chemin, (audio * 32767).astype("<i2").tobytes(), TAUX, silence_avant)
        _moteur["erreur"] = ""
        return True
    except Exception as e:
        _moteur["erreur"] = str(e)[:160]
        _core.logger.exception("Voix naturelle : synthèse impossible, autre voix utilisée.")
        return False


def _ecrire(chemin: str, son: bytes, taux: int, silence_avant: float = 0.0):
    with wave.open(chemin, "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(taux)
        f.writeframes(b"\x00\x00" * int(taux * silence_avant) + son)


def parole_vers(texte: str, chemin: str, silence_avant: float = 0.0) -> bool:
    """Une phrase de la conversation, avec le débit choisi dans Réglages › Audio."""
    langue, vitesse = langue_parlee(), float(_core.CONFIG.get("voix_vitesse", 1.0) or 1.0)
    cle = (texte, langue, round(vitesse, 2), _effet())
    garde = _courtes.get(cle)
    if garde is not None:
        _ecrire(chemin, *garde, silence_avant)
        return True
    if not synthese_vers(texte, chemin, langue, vitesse=vitesse, silence_avant=silence_avant):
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


def telecharger(langue: str = "") -> dict:
    """Télécharge la voix d'une langue (une seule fois), en arrière-plan."""
    langue = langue or langue_parlee()
    if langue not in LANGUES:
        return {"ok": False, "message": "Cette voix ne parle pas cette langue."}
    if _telechargement["en_cours"]:
        return {"ok": False, "message": "Téléchargement déjà en cours."}
    _telechargement.update(en_cours=True, pourcent=0, langue=langue, message="Téléchargement de la voix naturelle (≈ 220 Mo, 130 une fois installée)…")
    threading.Thread(target=_telecharger, args=(langue,), daemon=True, name="jarvis-voix-dl").start()
    return {"ok": True, "message": _telechargement["message"]}


def _recevoir(url: str, chemin: str, attendue: str, suivre: bool = False):
    empreinte, recu = hashlib.sha256(), 0
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "HAPPY"}), timeout=60) as r, open(chemin, "wb") as f:
        total = int(r.headers.get("Content-Length") or 0)
        while bloc := r.read(1 << 20):
            f.write(bloc)
            empreinte.update(bloc)
            recu += len(bloc)
            if suivre and total:
                _telechargement["pourcent"] = int(recu * 97 / total)
    if empreinte.hexdigest() != attendue:
        raise ValueError("fichier reçu différent de celui attendu")


def _telecharger(langue: str):
    nom, empreintes = MODELES[langue]
    d, travail = _dossier(langue), _dossier(langue) + ".part"
    try:
        shutil.rmtree(travail, ignore_errors=True)
        os.makedirs(travail)
        for fichier, attendue in empreintes.items():               # le modèle, ses mots, puis sa voix
            _recevoir(URL.format(nom) + fichier, os.path.join(travail, os.path.basename(fichier)), attendue, fichier == "model.safetensors")
        _alleger(travail, langue)
        with _verrou:
            _moteur["m"].pop(langue, None)
            shutil.rmtree(d, ignore_errors=True)
            os.replace(travail, d)
        _telechargement.update(pourcent=100, message="Voix naturelle prête.")
        _menage()
    except Exception as e:
        _core.logger.exception("Voix naturelle : téléchargement impossible.")
        _telechargement["message"] = f"Téléchargement impossible : {happy_pannes.raison(e)}"
    finally:
        _telechargement["en_cours"] = False
        shutil.rmtree(travail, ignore_errors=True)
    if langue == langue_parlee() and actif():
        try:
            _charger()                                             # chargée maintenant : la prochaine réponse n'attend pas
        except Exception:
            _core.logger.exception("Voix naturelle : modèle illisible.")


def _tenseurs(chemin: str) -> tuple:
    """(lire(nom), noms) d'un fichier safetensors, un tableau à la fois : 220 Mo ne tiennent pas d'un coup en mémoire pour rien."""
    import numpy as np
    with open(chemin, "rb") as f:
        n = struct.unpack("<Q", f.read(8))[0]
        table = json.loads(f.read(n))

    def lire(nom: str):
        t = table[nom]
        a, b = t["data_offsets"]
        with open(chemin, "rb") as f:
            f.seek(8 + n + a)
            brut = f.read(b - a)
        if t["dtype"] == "BF16":                                   # la moitié haute d'un nombre sur 32 bits
            return (np.frombuffer(brut, "<u2").astype("<u4") << 16).view("<f4").reshape(t["shape"])
        return np.frombuffer(brut, {"F32": "<f4", "I64": "<i8"}[t["dtype"]]).reshape(t["shape"])
    return lire, [k for k in table if k != "__metadata__"]


def _alleger(d: str, langue: str):
    """Le modèle de Kyutai -> les fichiers de HAPPY : gros tableaux sur 8 bits, le reste sur 16, dans l'ordre attendu par les graphes de web/voix."""
    import numpy as np
    lire = _tenseurs(os.path.join(d, "model.safetensors"))[0]
    with open(os.path.join(_graphes(), "recette.json"), encoding="utf-8") as f:
        recette = json.load(f)
    for graphe, poids in recette.items():
        with open(os.path.join(d, graphe + ".bin"), "wb") as f:
            def poser(x):
                f.write(b"\0" * (-f.tell() % 64) + x.tobytes())
            for nom, tourne, genre, forme in poids:
                x = lire(nom)
                x = x.T if tourne and x.ndim == 2 else x
                if list(x.shape) != forme:
                    raise ValueError(f"modèle inattendu ({nom})")
                if genre == "i8":
                    echelle = np.maximum(np.abs(x).max(0), 1e-9) / 127
                    poser(np.round(x / echelle).astype("<i1"))
                    poser(echelle.astype("<f4"))
                else:
                    poser(x.astype("<f2"))
        shutil.copyfile(os.path.join(_graphes(), graphe + ".onnx"), os.path.join(d, graphe + ".onnx"))
    np.savez(os.path.join(d, "entree.npz"), **{k: lire(n).astype("<f2") for k, n in (
        ("mots", "flow_lm.conditioner.embed.weight"), ("entre", "flow_lm.input_linear.weight"), ("debut", "flow_lm.bos_emb"))})
    fournie = os.path.join(d, "paul.safetensors")
    if os.path.isfile(fournie):                                    # la voix livrée avec le modèle : ce qu'il retient de l'avoir entendue
        lire, noms = _tenseurs(fournie)
        couches = [lire(f"transformer.layers.{i}.self_attn/cache")[:, 0].transpose(1, 0, 2, 3) for i in range(sum(n.endswith("/cache") for n in noms))]
        np.save(os.path.join(d, "voix.npy"), np.stack(couches, 1).astype("<f2"))
        os.remove(fournie)
    os.replace(os.path.join(d, "tokenizer.json"), os.path.join(d, "lettres.json"))
    os.remove(os.path.join(d, "model.safetensors"))


def _menage():
    """La nouvelle voix est là : le modèle des anciennes voix d'homme (≈ 130 Mo) et les phrases qu'elles avaient enregistrées sont effacés."""
    base = os.path.join(_core.DOSSIER_DONNEES, "voix")
    ancien = os.path.join(base, "supertonic")
    for f in ("duration_predictor.int8.onnx", "text_encoder.int8.onnx", "vector_estimator.int8.onnx", "vocoder.int8.onnx", "tts.json", "unicode_indexer.bin", "voice.bin", "LICENSE", "modele.part"):
        try:
            os.remove(os.path.join(ancien, f))
        except OSError:
            pass
    try:
        os.rmdir(ancien)                                           # seulement s'il est vide : un fichier à toi y reste
    except OSError:
        pass
    presentation = os.path.join(base, "presentation")
    for f in os.listdir(presentation) if os.path.isdir(presentation) else ():
        if re.fullmatch(r"[0-9a-f]{20}\.wav", f):
            try:
                os.remove(os.path.join(presentation, f))
            except OSError:
                pass                                               # en train d'être lue


def etat(langue: str = "") -> dict:
    langue = langue or langue_parlee()
    ici = _telechargement["langue"] in ("", langue)
    return {"modele": langue in LANGUES and modele_present(langue), "telechargement": _telechargement["en_cours"], "pourcent": _telechargement["pourcent"],
            "possible": langue in LANGUES, "message": (_telechargement["message"] if ici else "") or _moteur["erreur"]}


def enregistrer(core):
    global _core
    _core = core
