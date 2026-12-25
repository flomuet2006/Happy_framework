import os as _os
RACINE = _os.environ.get("JARVIS_RACINE") or _os.path.abspath(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", ".."))
# 10.2 : claquements avec de faux micros : très peu amplifié, saturé, muet, qui ne s'ouvre pas, qui se fige. En temps réel.
import os, sys, threading, time
from types import SimpleNamespace as NS
os.environ["HOME"] = os.path.abspath("home_mc_%d" % int(time.time())); os.makedirs(os.environ["HOME"], exist_ok=True)
for v in ("JARVIS_SANS_MCP", "JARVIS_SANS_TELEGRAM", "JARVIS_SANS_VECTEURS", "JARVIS_SANS_EVOLUTION", "JARVIS_SANS_MODELE"):
    os.environ[v] = "1"
sys.path.insert(0, RACINE)
import numpy as np
import happy as j
import happy_accueil as AC

SR, rng = 16000, np.random.default_rng(3)
FAIBLE, SATURE, MUET, FERME, FIGE = range(5)
OUVERTS, RECUS, MAINS = [], [], {"claque": False}
j.VOIX_DISPONIBLE = True
j.parler = lambda *a, **k: None
j.evenement_interface = lambda t, **d: RECUS.append(d) if t == "claquement" else None


def clap(n=4800):
    """Un claquement à 2 m : le son direct puis l'écho de la pièce, cinquante fois moins amplifié que d'habitude."""
    t = np.arange(800) / SR
    son = rng.normal(0, 1, 800) * 0.6 * np.exp(-t / 0.004) * np.minimum(1, t / 0.0005)
    echo = rng.normal(0, 1, n) * np.exp(-6.9 * np.arange(n) / n)
    echo /= np.sqrt((echo ** 2).sum())
    return np.convolve(son, np.concatenate([[0.5], np.zeros(63), echo]))[:n] * 0.02


class Micro:
    def __init__(self, genre):
        self.genre, self.stream, self.t, self.i = genre, None if genre == FERME else self, time.time(), 0
        self.reste = np.zeros(0)

    def __enter__(self):
        OUVERTS.append(self.genre)
        return self

    def __exit__(self, *a):
        pass

    def read(self, n):
        self.i += 1
        time.sleep(max(0, self.t + self.i * n / SR - time.time()))
        if self.genre == FIGE and self.i > 20:
            time.sleep(60)
        if self.genre == MUET:
            return np.zeros(n, np.int16).tobytes()
        if self.genre == SATURE:
            return (np.where(rng.random(n) > 0.5, 1, -1) * 32000).astype(np.int16).tobytes()
        bruit = rng.normal(0, 0.00004, n)
        if MAINS["claque"] and self.i % 50 in (0, 14):           # un double claquement toutes les 1,5 s
            self.reste = clap()
        if len(self.reste):
            bruit[:len(self.reste[:n])] += self.reste[:n]
            self.reste = self.reste[n:]
        return (bruit * 32767).round().astype(np.int16).tobytes()


j._ouvrir_micro = lambda **k: Micro(j.CONFIG.get("micro_index"))


def attendre(fait, s=12):
    fin = time.time() + s
    while time.time() < fin and not fait():
        if int(time.time() * 5) % 5 == 0:
            AC.regler("jauge", True)                             # comme la page, tant que la jauge est affichée
        time.sleep(0.1)
    return bool(fait())


volumes = lambda: [d["volume"] for d in RECUS if "volume" in d]
print("=== 1) micro très peu amplifié, réglage d'origine")
j.CONFIG.update(micro_index=FAIBLE, claquements_actif=False, claquements_sensibilite=50, claquements_profil=None)
AC.regler("jauge", True)
AC.regler("essayer", True)
MAINS["claque"] = True
print("   double claquement reconnu :", attendre(lambda: AC._etat["detections"] > 0), "|", AC._etat["message"])

print("\n=== 2) « Régler sur mes claquements » avec ce micro")
MAINS["claque"] = False
AC.regler("calibrer", True)
attendre(lambda: AC._etat_guide()["etape"] == "claque")
MAINS["claque"] = True
print("   réglage enregistré :", attendre(lambda: j.CONFIG.get("claquements_profil"), 20), "|", AC._etat["message"])
avant = AC._etat["detections"]
print("   reconnu ensuite :", attendre(lambda: AC._etat["detections"] > avant))

print("\n=== 3) changement de micro en cours d'écoute")
MAINS["claque"] = False
AC.regler("essayer", True)
j.CONFIG["micro_index"] = SATURE
print("   nouveau micro ouvert :", attendre(lambda: OUVERTS[-1] == SATURE, 3), "| très fort sans arrêt :",
      attendre(lambda: "très fort" in AC._etat["message"], 6), "| jauge :", volumes()[-1] > 90)
j.CONFIG["micro_index"] = MUET
attendre(lambda: OUVERTS[-1] == MUET, 3)
RECUS.clear()
attendre(lambda: len(volumes()) > 8, 4)
print("   micro muet : la jauge redescend à", volumes()[-1])
AC.regler("calibrer", True)
attendre(lambda: AC._etat_guide()["etape"] == "claque")
AC._guide["fin"] = time.time() + 1                               # sans attendre les 25 s
attendre(lambda: AC._etat["message"], 4)
print("  ", AC._etat["message"])
AC.regler("essayer", True)
j.CONFIG["micro_index"] = FERME
print("   micro qui ne s'ouvre pas :", attendre(lambda: "indisponible" in AC._etat["message"], 4), "|", AC._etat["message"], "| page prévenue :", RECUS[-1])
j.CONFIG["micro_index"] = FAIBLE
print("   bon micro repris sans attendre 30 s :", attendre(lambda: OUVERTS[-1] == FAIBLE, 2))

print("\n=== 4) micro qui se fige : HAPPY le rouvre tout seul")
j.CONFIG["micro_index"] = FIGE
attendre(lambda: OUVERTS[-1] == FIGE, 3)
n = len(OUVERTS)
print("   rouvert :", attendre(lambda: len(OUVERTS) > n, 9))
AC.activer_claquements(False)
os._exit(0) if sys.stdout.flush() is None else None
