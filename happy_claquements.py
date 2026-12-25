"""
H.A.P.P.Y. -- CLAQUEMENTS DE MAINS : le détecteur (numpy, sans IA, rien n'est enregistré)
========================================================================================
Il reçoit le son du micro par petits blocs et reconnaît DEUX claquements de mains.

Un claquement, même à l'autre bout d'une pièce qui résonne, garde quatre traits que les autres bruits ont rarement
tous ensemble :
    * il part d'un coup (quelques millisecondes) ;
    * il remplit toutes les hauteurs de son à la fois, sans note dominante (une porte est sourde, une voix a des notes) ;
    * sa couleur est « moyenne » : ni grave comme un coup à la porte, ni aiguë comme une clé ou une souris ;
    * il s'éteint régulièrement : 10 ms collé au micro, 60 à 150 ms avec l'écho d'une pièce.
Puis vient la règle du DOUBLE : deux claquements qui se ressemblent (mêmes mains, même endroit), espacés de 0,15 à 0,9 s,
sans autre bruit aussi fort juste avant, entre les deux ni juste après (des applaudissements ne déclenchent rien).

Mesuré sur 122 vrais claquements et 840 autres bruits (jeu de sons ESC-50), placés dans des pièces simulées : à 2 m, 94
doubles claquements reconnus sur 100 (l'ancien détecteur, réglé pour des mains collées au micro : aucun).
10.2 : avec un micro cinquante fois moins amplifié (carte son discrète, réduction de bruit), 68 sur 100 au réglage normal, contre
aucun quand seul le volume absolu comptait ; 1 à 3 fausses alertes sur 100 autres bruits.
"""
import time

BORDS = (400, 600, 900, 1300, 1900, 2800, 4000, 5600, 7600)      # huit bandes, du médium à l'aigu (Hz)

# Pourquoi un son n'est pas un claquement (affiché dans Réglages › Audio)
RAISONS = {"faible": "trop faible", "sourd": "trop sourd", "aigu": "trop aigu", "long": "trop long", "sec": "trop bref, comme un clic", "lent": "trop progressif",
           "note": "plutôt une voix ou une note"}


def _pente(v, mauvais, bon):
    """0 à `mauvais`, 1 à `bon`, en ligne droite entre les deux."""
    return max(0.0, min(1.0, (v - mauvais) / (bon - mauvais)))


class DetecteurClaquements:
    """`ajouter(bloc)` (int16, 16 kHz, n'importe quelle taille) renvoie True quand un DOUBLE claquement vient d'être entendu.
    `profil` : tes propres claquements, mesurés par le réglage guidé (happy_accueil) ; None = réglage d'origine."""

    PAS = 32                       # une mesure de volume toutes les 2 ms
    SUITE = 100                    # 200 ms écoutées après l'attaque avant de juger un son
    ECART_MIN, ECART_MAX = 0.15, 0.9
    PAIRE = 0.40                   # note minimale de la paire (sensibilité 50)
    CALME = 0.45                   # secondes de calme attendues après le second claquement

    def __init__(self, sensibilite: int = 50, taux: int = 16000, bloc: int = 480, profil: dict = None):
        import numpy as np
        self.np = np
        s = max(0, min(100, int(sensibilite)))
        self.s = s
        self.seuil = 0.045 * (0.25 ** (s / 50))               # volume minimal dans une pièce normale : 0,045 .. 0,011 (défaut) .. 0,003
        self.fois = 16 * 0.5 ** (s / 50)                      # micro faible ou antibruit : combien de fois le bruit de fond suffit (16 .. 8 .. 4)
        self.moyenne = 0.0                                    # décalage continu du micro, retiré avant la mesure
        self.libre = False                                    # réglage guidé : on te demande de claquer, tout son sec compte
        self.exigence = 0.55 - 0.004 * s                      # note minimale d'un claquement « net » : 0,55 .. 0,35 .. 0,15
        self.profil = profil or None
        self.taux = taux
        self.x = np.zeros(0, dtype=np.float32)                # son récent (≈ 1,5 s)
        self.e = np.zeros(0, dtype=np.float32)                # son volume, puis le même sans les graves
        self.h = np.zeros(0, dtype=np.float32)
        self.dernier = 0.0                                    # dernier échantillon, pour filtrer sans couture
        self.origine = 0                                      # n° du premier échantillon gardé
        self.vu = 16                                          # n° de la prochaine mesure à examiner
        self.sons = []                                        # sons brusques récents (dictionnaires)
        self.journal = []                                     # les cinq derniers, pour l'affichage
        self.note = 0.0
        self.refus = ""                                       # pourquoi la dernière paire n'a pas compté
        f = np.fft.rfftfreq(1024, 1 / taux)
        self._f, self._i = f, np.searchsorted(f, BORDS)

    # -- un son --------------------------------------------------------------------------------------------------------
    def _spectre(self, a: int, b: int):
        np = self.np
        s = np.abs(np.fft.rfft(self.x[max(0, a):max(1, b)], 1024)) ** 2
        return s, np.array([s[i:j].sum() for i, j in zip(self._i, self._i[1:])]) + 1e-12

    def _mesurer(self, i: int, fond: float) -> dict:
        """Les traits du son brusque qui commence à la mesure `i`."""
        np, h = self.np, self.h
        debut = h[i:i + 12]
        j = i + int(np.argmax(debut))
        p = float(h[j])
        attaque = (int(np.argmax(h[i:j + 1] > 0.9 * p)) - int(np.argmax(h[i:j + 1] > 0.2 * p))) * 2
        lisse = np.convolve(h[j:i + self.SUITE], np.ones(5) / 5, "same")
        court = np.nonzero(lisse[2:] <= max(0.25 * p, 1.5 * fond))[0]
        duree = (int(court[0]) + 2 if len(court) else len(lisse)) * 2
        a = i * self.PAS - 16
        s1, b1 = self._spectre(a, a + 512)
        s0, b0 = self._spectre(a - 1100, a - 76)
        s = np.maximum(s1 - s0 / 2, 0)                        # sans le bruit de fond (musique, ventilateur)
        v = 10 * np.log10(np.maximum(b1 - b0 / 2, 1e-12) / b1.max() + 1e-4)
        return {"fond": fond, "t": self.origine / self.taux + i * self.PAS / self.taux, "volume": float(self.e[i:i + 12].max()), "net": p,
                "attaque": attaque, "duree": duree, "brillance": float((self._f * s).sum() / (s.sum() + 1e-12)),
                "bandes": int((b1 > 5 * b0).sum()), "etalement": float(v.std()), "couleur": v - v.mean()}

    def _noter(self, m: dict):
        """Note de 0 à 1 (1 = claquement typique) et, sinon, la raison la plus nette."""
        pr = self.profil or {}
        grave, aigu, long, court = 900.0, 6000.0, 230.0, 10.0
        etal, bandes = max(8.0, float(pr.get("etalement", 0)) + 1.5), min(6.0, float(pr.get("bandes", 6)))   # un antibruit creuse le son : on part du tien
        if pr:                                                # tes claquements à toi : la fenêtre se resserre autour d'eux
            grave, aigu = min(900.0, max(300.0, 0.5 * pr["brillance"])), min(7000.0, max(3000.0, 1.9 * pr["brillance"]))
            court = max(4.0, min(24.0, 0.5 * pr["duree"]))
            long = max(90.0, min(260.0, 2.2 * pr["duree"]))
        notes = {"sourd": _pente(m["brillance"], grave, 1.45 * grave), "aigu": _pente(m["brillance"], aigu, 0.72 * aigu),
                 "long": _pente(m["duree"], long, 0.62 * long), "lent": _pente(m["attaque"], 26, 13), "sec": _pente(m["duree"], 2, court),
                 "note": min(_pente(m["etalement"], etal + 5.0, etal), _pente(m["bandes"], bandes - 3, bandes))}
        note = 1.0
        for n in notes.values():
            note *= n
        return note, ("" if note >= self.exigence else min(notes, key=notes.get))

    def _seuil(self, fond: float) -> float:
        """Volume à dépasser : le réglage de sensibilité, ou le milieu entre ta pièce et tes claquements."""
        if self.profil:
            milieu = (max(self.profil["fond"], 1e-4) * self.profil["volume"]) ** 0.5
            return max(0.0004, min(0.5 * self.profil["volume"], milieu * 2 ** ((50 - self.s) / 25)))
        # Un micro peu amplifié, ou un antibruit, laisse un claquement fort cent fois plus bas : ce qui compte est qu'il
        # sorte nettement du bruit de fond, pas son volume absolu.
        return min(self.seuil, max(0.0006, self.fois * fond)) if fond else self.seuil

    def seuil_actuel(self) -> float:
        """Le trait de la jauge : le niveau à dépasser maintenant."""
        return self._seuil(float(self.np.median(self.e[-500:])) if len(self.e) else 0.0)

    # -- le flux -------------------------------------------------------------------------------------------------------
    def ajouter(self, bloc) -> bool:
        np, P = self.np, self.PAS
        nouveau = np.asarray(bloc, dtype=np.float32) / 32768.0
        if len(nouveau):
            self.moyenne += 0.1 * (float(nouveau.mean()) - self.moyenne)
            nouveau = nouveau - self.moyenne
        self.x = np.concatenate([self.x, nouveau])
        n0, n = len(self.e), len(self.x) // P
        if n > n0:
            brut = self.x[n0 * P:n * P]
            filtre = brut - 0.97 * np.concatenate([[self.dernier], brut[:-1]])
            self.dernier = float(brut[-1])
            self.e = np.concatenate([self.e, np.sqrt(np.mean(np.square(brut.reshape(-1, P)), axis=1)) + 1e-7])
            self.h = np.concatenate([self.h, np.sqrt(np.mean(np.square(filtre.reshape(-1, P)), axis=1)) + 1e-7])
        i = self.vu
        while i < n - self.SUITE:
            if self.e[i] > min(0.6 * self.seuil, 0.0004) and self.h[i] > 2.5 * self.h[i - 15:i - 3].mean():
                fond = float(np.median(self.h[max(0, i - 400):i - 1]))
                if self.h[i] > 2.5 * fond:
                    self._juger(self._mesurer(i, fond), float(np.median(self.e[max(0, i - 400):i - 1])))
                    i += 60                                   # 120 ms : un seul événement par son
                    continue
            i += 1
        self.vu = i
        trop = min(n - 750, i - 420)                          # on garde 1,5 s
        if trop > 0:
            self.x, self.e, self.h = self.x[trop * P:], self.e[trop:], self.h[trop:]
            self.origine, self.vu = self.origine + trop * P, self.vu - trop
        return self._double(self.origine / self.taux + len(self.x) / self.taux)

    def _juger(self, m: dict, fond: float):
        note, raison = self._noter(m)
        if m["volume"] < self._seuil(fond) or m["net"] < 6 * m["fond"]:
            note, raison = 0.0, "faible"
        elif self.libre and note < self.exigence and m["attaque"] <= 20 and m["duree"] >= 4:
            note, raison = self.exigence, ""
        m.update(note=note, raison=raison, niveau=2 if note >= self.exigence else 1 if note >= 0.4 * self.exigence else 0)
        self.sons.append(m)
        self.journal = (self.journal + [{"heure": time.strftime("%H:%M:%S"), "niveau": m["niveau"], "raison": raison,
                                         "volume": round(m["volume"], 3), "brillance": int(m["brillance"]),
                                         "duree_ms": int(m["duree"])}])[-5:]

    def _ressemblance(self, a: dict, b: dict) -> float:
        """1 = les mêmes mains, au même endroit (volume et couleur proches) ; 0 = deux sons sans rapport."""
        np = self.np
        volume = abs(20 * np.log10(a["net"] / b["net"]))
        couleur = float(np.sqrt(np.mean(np.square(a["couleur"] - b["couleur"]))))
        return _pente(volume, 15, 7) * _pente(couleur, 9, 4)

    def _double(self, maintenant: float) -> bool:
        self.sons = [s for s in self.sons if maintenant - s["t"] < 5.0]
        if not self.sons or maintenant - self.sons[-1]["t"] > 3.0:
            return False
        claps = [s for s in self.sons if s["niveau"] and not s.get("fait")]
        plus_fort = max([s["net"] for s in claps], default=0.0)
        claps = [s for s in claps if s["net"] >= 0.2 * plus_fort]                 # une syllabe de la télé n'est pas un claquement
        if len(claps) < 2:
            return False
        a, b = claps[-2], claps[-1]
        ecart = b["t"] - a["t"]
        if maintenant - b["t"] < max(self.CALME, 1.25 * ecart) + self.SUITE * self.PAS / self.taux:
            return False                                      # un troisième bruit peut encore arriver (batterie, horloge)
        for s in claps:
            s["fait"] = True
        fort = 0.4 * min(a["net"], b["net"])                  # un bruit nettement plus faible ne gêne pas
        autres = [s["t"] for s in self.sons if s is not a and s is not b and s["net"] >= fort]
        if ecart < self.ECART_MIN or ecart > self.ECART_MAX:
            self.refus = "espace"
        elif [t for t in autres if a["t"] - 0.8 <= t] or len([t for t in autres if a["t"] - 3.0 <= t]) >= 3:
            self.refus = "autre"
        else:
            self.note = (a["note"] * b["note"]) ** 0.5 * self._ressemblance(a, b)
            if self.note < self.PAIRE - 0.004 * (self.s - 50):
                self.refus = "differents"
                return False
            self.refus = ""
            return True
        return False
