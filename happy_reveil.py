"""
H.A.P.P.Y. -- MOT DE RÉVEIL LOCAL « Hey Jarvis » (hors ligne, instantané)
============================================================================
Avant : en veille, CHAQUE phrase entendue partait chez Google pour être
transcrite, juste pour savoir si elle contenait « Happy » (lent, coûteux en
réseau, et pas très discret).

Maintenant : un petit réseau de neurones tourne sur le PC et écoute seulement
« Hey Jarvis ». Rien ne quitte le PC tant que tu ne l'as pas appelé, et la
détection prend moins d'un dixième de seconde.

C'est le pipeline d'openWakeWord (Apache 2.0, modèles du projet openWakeWord),
réécrit ici avec onnxruntime + numpy seulement (déjà présents pour la voix
Piper) : pas de scipy ni de scikit-learn à embarquer dans l'exe.
    audio 16 kHz -> mel-spectrogramme -> empreinte vocale (96 valeurs / 80 ms)
                 -> modèle « hey jarvis » sur les 16 dernières empreintes -> score 0..1

Les trois modèles (~3,6 Mo) sont téléchargés une seule fois dans
~/.happy/reveil/. Tu peux y déposer ton propre modèle .onnx (entraîné avec
openWakeWord, par exemple pour « Happy » seul) et le choisir dans config.json
(« reveil_local_modele »).
"""
import os
import threading
import urllib.request

URL_BASE = "https://github.com/dscripka/openWakeWord/releases/download/v0.5.1/"
FICHIERS_BASE = ("melspectrogram.onnx", "embedding_model.onnx")
MODELE_DEFAUT = "hey_jarvis_v0.1.onnx"
TAILLE_BLOC = 1280                # 80 ms à 16 kHz
_verrou = threading.Lock()


def dossier_modeles(dossier_donnees: str) -> str:
    return os.path.join(dossier_donnees, "reveil")


def telecharger(dossier: str, modele: str = MODELE_DEFAUT):
    """Télécharge ce qui manque (une seule fois)."""
    os.makedirs(dossier, exist_ok=True)
    for nom in (*FICHIERS_BASE, modele):
        chemin = os.path.join(dossier, nom)
        if os.path.exists(chemin) and os.path.getsize(chemin) > 10_000:
            continue
        if os.sep in nom or "/" in nom or not nom.endswith(".onnx"):
            raise ValueError(f"nom de modèle invalide : {nom}")
        tmp = chemin + ".part"
        with urllib.request.urlopen(URL_BASE + nom, timeout=60) as r, open(tmp, "wb") as f:
            f.write(r.read(20_000_000))
        os.replace(tmp, chemin)


class Detecteur:
    """Détecteur en flux : `score(bloc_int16)` pour chaque bloc de 1280 échantillons à 16 kHz."""

    def __init__(self, dossier: str, modele: str = MODELE_DEFAUT):
        import numpy as np
        import onnxruntime as ort
        self.np = np
        opts = ort.SessionOptions()
        opts.inter_op_num_threads = 1
        opts.intra_op_num_threads = 1
        charger = lambda nom: ort.InferenceSession(os.path.join(dossier, nom) if not os.path.isabs(nom) else nom,
                                                   sess_options=opts, providers=["CPUExecutionProvider"])
        self.mel = charger("melspectrogram.onnx")
        self.emb = charger("embedding_model.onnx")
        self.mot = charger(modele)
        self.mel_entree = self.mel.get_inputs()[0].name
        self.emb_entree = self.emb.get_inputs()[0].name
        self.mot_entree = self.mot.get_inputs()[0].name
        self.n_empreintes = int(self.mot.get_inputs()[0].shape[1])        # 16 pour « hey jarvis »
        self.reinitialiser()

    # -- étapes du pipeline (identiques à openwakeword.utils.AudioFeatures) --
    def _melspec(self, x):
        np = self.np
        sortie = self.mel.run(None, {self.mel_entree: x.astype(np.float32)[None, :]})[0]
        return np.squeeze(sortie) / 10 + 2

    def _empreintes(self, fenetres):
        np = self.np
        sortie = self.emb.run(None, {self.emb_entree: fenetres.astype(np.float32)[..., None]})[0]
        return sortie.reshape(sortie.shape[0], -1)

    def reinitialiser(self):
        np = self.np
        self.brut = np.zeros(0, dtype=np.int16)
        self.reste = np.zeros(0, dtype=np.int16)
        self.mels = np.ones((76, 32), dtype=np.float32)
        # comme openWakeWord : le tampon d'empreintes démarre sur 4 s de bruit
        bruit = np.random.default_rng(0).integers(-1000, 1000, 16000 * 4).astype(np.int16)
        spec = self._melspec(bruit)
        fenetres = np.array([spec[i:i + 76] for i in range(0, spec.shape[0] - 75, 8)])
        self.empreintes = self._empreintes(fenetres)
        self.blocs = 0

    def score(self, audio) -> float:
        """Score maximal (0..1) sur les blocs complets de `audio` (int16, 16 kHz, mono)."""
        np = self.np
        x = np.concatenate((self.reste, np.asarray(audio, dtype=np.int16)))
        meilleur = 0.0
        while x.shape[0] >= TAILLE_BLOC:
            bloc, x = x[:TAILLE_BLOC], x[TAILLE_BLOC:]
            self.brut = np.concatenate((self.brut, bloc))[-(TAILLE_BLOC + 480):]
            if self.brut.shape[0] < 400:
                continue
            self.mels = np.vstack((self.mels, self._melspec(self.brut)))[-970:]
            fenetre = self.mels[-76:]
            if fenetre.shape[0] == 76:
                self.empreintes = np.vstack((self.empreintes, self._empreintes(fenetre[None]).reshape(1, -1)))[-120:]
            p = float(self.mot.run(None, {self.mot_entree: self.empreintes[-self.n_empreintes:][None].astype(np.float32)})[0].reshape(-1)[0])
            self.blocs += 1
            if self.blocs <= 5:            # comme openWakeWord : pas de détection pendant l'amorçage
                p = 0.0
            meilleur = max(meilleur, p)
        self.reste = x
        return meilleur


_detecteur = {"obj": None, "erreur": "", "cle": None}


def obtenir(dossier_donnees: str, modele: str = "") -> "Detecteur":
    """Détecteur prêt (téléchargement au premier usage). Lève une exception si impossible."""
    modele = modele or MODELE_DEFAUT
    with _verrou:
        if _detecteur["obj"] is not None and _detecteur["cle"] == modele:
            return _detecteur["obj"]
        dossier = dossier_modeles(dossier_donnees)
        if os.path.isabs(modele):                       # modèle personnel : seuls les modèles de base sont téléchargés
            if not all(os.path.exists(os.path.join(dossier, n)) for n in FICHIERS_BASE):
                telecharger(dossier)
        else:
            telecharger(dossier, modele)
        d = Detecteur(dossier, modele)
        _detecteur.update(obj=d, cle=modele, erreur="")
        return d
