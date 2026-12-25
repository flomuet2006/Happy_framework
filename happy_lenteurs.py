"""
H.A.P.P.Y. -- LES PARTIES LENTES (Réglages › Coûts et qualité)
==============================================================
But : savoir s'il existe un vrai point lent dans HAPPY, avant de penser à le réécrire
(numpy d'abord, Rust/PyO3 seulement en dernier recours). Trois mesures :

1. Le démarrage : durée de chaque étape et de chaque module happy_*.py chargé par
   _brancher (import + enregistrement), depuis le lancement du processus.
2. Les tâches de fond : temps de processeur consommé par chaque fil (thread) nommé,
   lu avec psutil (vigie, proactif, poste, scanner, constellation...).
3. Un profil à la demande (60 s par défaut) : 20 fois par seconde, pour chaque fil qui a
   VRAIMENT utilisé le processeur depuis la mesure précédente, on note la fonction
   happy_*.py en cours. Un fil qui attend (sommeil, réseau, IA) n'est pas compté :
   on voit où part le calcul, pas l'attente. L'attente de l'IA est dans le tableau de
   qualité (temps de réponse par service).

cProfile ne suit qu'un seul fil et ralentit tout le programme : ce profil par
échantillons marche sur tous les fils et coûte presque rien.
"""
import os
import re
import sys
import threading
import time

_verrou = threading.Lock()
_modules = []                   # [{"nom", "ms", "ok"}] dans l'ordre de chargement
_etapes = []                    # [{"nom", "s"}] secondes depuis le lancement du processus
_profil = {"en_cours": False, "debut": 0.0, "duree_s": 0, "resultat": None}
_core = None


def enregistrer(core):
    global _core
    _core = core


def _debut_processus() -> float:
    try:
        import psutil
        return psutil.Process().create_time()
    except Exception:
        return _IMPORT_T


_IMPORT_T = time.time()


def noter_module(nom: str, ms: float, ok: bool = True):
    with _verrou:
        _modules.append({"nom": str(nom)[:60], "ms": round(float(ms), 1), "ok": bool(ok)})


def etape(nom: str):
    """Marque une étape du démarrage (« serveur web prêt »...)."""
    with _verrou:
        _etapes.append({"nom": str(nom)[:60], "s": round(time.time() - _debut_processus(), 2)})


# ------------------------------------------------------------------ fils (threads)
def _fils_cpu() -> dict:
    """native_id -> secondes de processeur (utilisateur + système)."""
    try:
        if sys.platform == "darwin":
            return _fils_cpu_mac()
        import psutil
        return {t.id: t.user_time + t.system_time for t in psutil.Process().threads()}
    except Exception:
        return {}


def _fils_cpu_mac() -> dict:
    """La même chose sur Mac, où psutil numérote les fils 1, 2, 3… sans lien avec ceux de Python : on demande au système, fil par fil."""
    import ctypes
    systeme = ctypes.CDLL(None)
    systeme.pthread_mach_thread_np.argtypes, systeme.pthread_mach_thread_np.restype = [ctypes.c_void_p], ctypes.c_uint32
    systeme.thread_info.argtypes = [ctypes.c_uint32, ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p]
    sortie = {}
    for t in threading.enumerate():
        port = systeme.pthread_mach_thread_np(t.ident) if t.ident else 0
        infos, taille = (ctypes.c_int32 * 10)(), ctypes.c_uint32(10)          # thread_basic_info : utilisateur (s, µs), système (s, µs)…
        if port and systeme.thread_info(port, 3, infos, ctypes.byref(taille)) == 0:
            sortie[t.native_id] = infos[0] + infos[2] + (infos[1] + infos[3]) / 1e6
    return sortie


def _noms_fils() -> dict:
    return {t.native_id: t.name for t in threading.enumerate() if getattr(t, "native_id", None)}


def taches_de_fond(limite: int = 10) -> list:
    """Les fils qui ont consommé le plus de processeur depuis le lancement."""
    cpu, noms = _fils_cpu(), _noms_fils()
    lignes = [{"nom": re.sub(r"^Thread-\d+ \((.+)\)$", r"\1", noms.get(tid, "fil système")), "cpu_s": round(s, 2)}
              for tid, s in cpu.items() if noms.get(tid) != "happy-profil"]
    regroupes = {}
    for l in lignes:                       # les fils sans nom Python (bibliothèques) sont regroupés
        regroupes[l["nom"]] = round(regroupes.get(l["nom"], 0) + l["cpu_s"], 2)
    return sorted(({"nom": n, "cpu_s": s} for n, s in regroupes.items()), key=lambda x: -x["cpu_s"])[:limite]


# ------------------------------------------------------------------ profil par échantillons
_RACINE = os.path.dirname(os.path.abspath(__file__))


def _lieu(frame):
    """(module happy, fonction) le plus profond de la pile, sinon (bibliothèque, fonction)."""
    externe = None
    f = frame
    while f is not None:
        fichier = f.f_code.co_filename
        base = os.path.basename(fichier)
        if base.startswith("happy") and base.endswith(".py") and base != "happy_lenteurs.py":
            nom = f.f_code.co_name
            # <genexpr>, <listcomp>, <lambda> : rattachés à la fonction qui les contient
            while nom.startswith("<") and f.f_back is not None and f.f_back.f_code.co_filename == fichier:
                f = f.f_back
                nom = f.f_code.co_name
            return base[:-3], nom
        if externe is None:
            externe = (os.path.splitext(base)[0] or "?", f.f_code.co_name)
        f = f.f_back
    return externe or ("?", "?")


def _echantillonner(duree_s: float, frequence: float):
    moi = threading.get_ident()
    natifs = {t.ident: getattr(t, "native_id", None) for t in threading.enumerate()}
    avant = _fils_cpu()
    t0, cpu0 = time.time(), time.process_time()
    compte, total = {}, 0
    pas = 1.0 / frequence
    try:
        while time.time() - t0 < duree_s and _profil["en_cours"]:
            time.sleep(pas)
            maintenant = _fils_cpu()
            pile = sys._current_frames()
            if len(natifs) != threading.active_count():
                natifs = {t.ident: getattr(t, "native_id", None) for t in threading.enumerate()}
            for ident, frame in pile.items():
                if ident == moi:
                    continue
                nid = natifs.get(ident)
                if nid is None or maintenant.get(nid, 0) - avant.get(nid, 0) < pas * 0.2:
                    continue                        # ce fil attendait : pas compté
                cle = _lieu(frame)
                compte[cle] = compte.get(cle, 0) + 1
                total += 1
            avant = maintenant
            del pile
    finally:
        duree = max(0.001, time.time() - t0)
        cpu_proc = time.process_time() - cpu0
        par_module = {}
        for (module, fonction), n in compte.items():
            par_module[module] = par_module.get(module, 0) + n
        res = {"fin": time.time(), "duree_s": round(duree, 1), "echantillons": total,
               "cpu_pct": round(100 * cpu_proc / duree / max(1, os.cpu_count() or 1), 1),
               "cpu_un_coeur_pct": round(100 * cpu_proc / duree, 1),
               "modules": sorted(({"module": m, "pct": round(100 * n / total, 1) if total else 0}
                                  for m, n in par_module.items()), key=lambda x: -x["pct"])[:10],
               "fonctions": sorted(({"module": m, "fonction": fn, "pct": round(100 * n / total, 1) if total else 0}
                                    for (m, fn), n in compte.items()), key=lambda x: -x["pct"])[:12]}
        res["verdict"] = verdict(res)
        with _verrou:
            _profil.update(en_cours=False, resultat=res)


def verdict(res: dict) -> str:
    """Phrase simple : y a-t-il un point lent qui mériterait mieux que Python ?"""
    if not res.get("echantillons"):
        return "HAPPY n'a presque rien calculé pendant la mesure : rien à optimiser, il attend surtout (toi, le réseau ou l'IA)."
    haut = dict((res.get("fonctions") or [{}])[0])
    haut["module"] = str(haut.get("module", "")).replace("happy_", "", 1)
    charge = res.get("cpu_un_coeur_pct", 0)
    if charge < 15:
        return (f"Le processeur est peu utilisé ({charge} % d'un cœur) : aucun point lent ne justifie un autre langage. "
                f"Le plus gros poste est {haut.get('module')}.{haut.get('fonction')}.")
    if haut.get("pct", 0) >= 30:
        return (f"Point chaud : {haut.get('module')}.{haut.get('fonction')} prend {haut.get('pct')} % du calcul "
                f"({charge} % d'un cœur). À regarder d'abord : un calcul en boucle Python à passer en numpy ? "
                "Rust/PyO3 seulement si numpy ne suffit pas.")
    return (f"Le calcul ({charge} % d'un cœur) est réparti sans point chaud net : mieux vaut réduire la fréquence "
            "des tâches de fond que changer de langage.")


def demarrer_profil(duree_s: float = 60, frequence: float = 20) -> dict:
    duree_s = max(5.0, min(600.0, float(duree_s or 60)))
    with _verrou:
        if _profil["en_cours"]:
            return {"ok": False, "message": "Une mesure est déjà en cours."}
        _profil.update(en_cours=True, debut=time.time(), duree_s=duree_s)
    threading.Thread(target=_echantillonner, args=(duree_s, frequence), daemon=True, name="happy-profil").start()
    return {"ok": True, "message": f"Mesure lancée pour {int(duree_s)} s : utilise HAPPY normalement."}


def arreter_profil():
    _profil["en_cours"] = False


def etat() -> dict:
    with _verrou:
        modules = list(_modules)
        etapes = list(_etapes)
        profil = {k: v for k, v in _profil.items()}
    total_modules = round(sum(m["ms"] for m in modules), 1)
    return {"demarrage": {"etapes": etapes, "total_s": etapes[-1]["s"] if etapes else None,
                          "modules_ms": total_modules, "nb_modules": len(modules),
                          "modules": sorted(modules, key=lambda m: -m["ms"])[:10]},
            "taches": taches_de_fond(),
            "profil": {"en_cours": profil["en_cours"],
                       "reste_s": max(0, int(profil["debut"] + profil["duree_s"] - time.time())) if profil["en_cours"] else 0,
                       "resultat": profil["resultat"]}}
