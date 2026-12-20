"""
H.A.P.P.Y. -- MOT DE RÉVEIL « HAPPY » AVEC PORCUPINE (Picovoice) : hors ligne, instantané, précis
================================================================================================
Porcupine n'écoute QUE le mot choisi (ici « Happy ») : rien n'est transcrit, rien ne part sur Internet.

Mise en place (une fois, gratuite pour un usage personnel -- vérifie les conditions sur picovoice.ai) :
    1. Compte sur console.picovoice.ai -> copie ta « AccessKey ».
    2. Porcupine -> « Train a wake word » -> écris « Happy » (choisis la langue de ta prononciation :
       français si tu dis « apy », anglais si tu dis « héppy ») -> Windows -> télécharge le .ppn.
       (Pour le français, télécharge aussi le fichier de langue porcupine_params_fr.pv.)
    3. HAPPY : Réglages › Audio › Mot de réveil › « Happy » (Porcupine) : colle la clé et choisis le .ppn.
    Installation du module : pip install pvporcupine
La clé reste dans config.json sur ce PC. Porcupine vérifie sa clé en ligne au démarrage, puis tourne hors ligne.
"""
import os


class Detecteur:
    """`detecte(bloc_int16)` pour chaque bloc de `frame_length` échantillons (512) à 16 kHz."""

    def __init__(self, cle: str, modele_ppn: str, modele_langue: str = "", sensibilite: float = 0.6):
        try:
            import pvporcupine
        except ImportError as e:
            raise RuntimeError("Le module « pvporcupine » n'est pas installé (pip install pvporcupine).") from e
        if not (cle or "").strip():
            raise RuntimeError("Colle ta AccessKey Picovoice (console.picovoice.ai).")
        if not modele_ppn or not os.path.isfile(modele_ppn):
            raise RuntimeError("Fichier du mot « Happy » (.ppn) introuvable : télécharge-le depuis la console Picovoice.")
        if modele_langue and not os.path.isfile(modele_langue):
            raise RuntimeError("Fichier de langue (.pv) introuvable.")
        args = dict(access_key=cle.strip(), keyword_paths=[modele_ppn],
                    sensitivities=[max(0.0, min(1.0, float(sensibilite)))])
        if modele_langue:
            args["model_path"] = modele_langue
        try:
            self._p = pvporcupine.create(**args)
        except Exception as e:
            raise RuntimeError(f"Porcupine refuse de démarrer : {str(e)[:160]}") from e
        self.frame_length = self._p.frame_length
        self.sample_rate = self._p.sample_rate

    def detecte(self, bloc) -> bool:
        return self._p.process(bloc) >= 0

    def close(self):
        try:
            self._p.delete()
        except Exception:
            pass


def creer(config: dict) -> Detecteur:
    return Detecteur(str(config.get("porcupine_cle") or ""), str(config.get("porcupine_modele") or ""),
                     str(config.get("porcupine_langue_pv") or ""), config.get("porcupine_sensibilite", 0.6))
