"""
H.A.P.P.Y. -- DOCTEUR PC, SCANNER EN DIRECT : le PC vu de l'intérieur, à la seconde
=====================================================================================
Trois outils du Docteur PC, tous sur de VRAIES mesures (rien n'est animé sans donnée derrière) :

  1. LE SCANNER : processeur (chaque cœur, fréquence réelle), carte graphique (charge par moteur, mémoire vidéo),
     RAM, disque (débit et activité), réseau, batterie, zone thermique et bridage du processeur.
     Windows donne la carte graphique, la fréquence réelle et la zone thermique par ses compteurs de performance :
     un seul PowerShell les lit en continu, et seulement tant que le scanner est ouvert.
  2. LE RADAR DES PROGRAMMES : qui prend le processeur, la RAM, le disque, la carte graphique, regroupé par appli
     comme le Gestionnaire des tâches. Le coupable d'un ralentissement est nommé. Fermer (fenêtres d'abord, forcer
     ensuite seulement si tu le redemandes) ou CALMER (priorité basse, annulable). Jamais un composant du système.
  3. LE DÉMARRAGE ET LE BANC D'ESSAI : la durée réelle des derniers démarrages et ce qui les ralentit (journal
     « Diagnostics-Performance » de Windows) ; un test de vitesse du disque (sans le cache de Windows), du processeur
     (un cœur, tous les cœurs, et sa perte de vitesse quand il chauffe) et de la mémoire, comparé à ce que ton
     matériel devrait faire et à tes tests précédents.
"""
import datetime
import hashlib
import json
import mmap
import os
import re
import subprocess
import tempfile
import threading
import time

import happy_disque
import happy_os

try:
    import psutil
except ImportError:                          # pragma: no cover
    psutil = None

WINDOWS = os.name == "nt"
MO = 1024 * 1024
GO = 1024 * MO
_core = None
_verrou = threading.RLock()

# ====================================================================== 1. MESURES EN DIRECT
# Compteurs de performance de Windows lus DANS HAPPY par la bibliothèque PDH, avec leurs noms anglais
# (PdhAddEnglishCounter) : ça marche sur un Windows en français, sans PowerShell ni WMI (qui coûtaient eux-mêmes
# du processeur), et ce sont les mêmes chiffres que le Gestionnaire des tâches.
COMPTEURS_PDH = {
    "gpu_moteur": r"\GPU Engine(*)\Utilization Percentage",
    "gpu_dediee": r"\GPU Adapter Memory(*)\Dedicated Usage",
    "gpu_partagee": r"\GPU Adapter Memory(*)\Shared Usage",
    "zone_temp": r"\Thermal Zone Information(*)\Temperature",
    "zone_limite": r"\Thermal Zone Information(*)\% Passive Limit",
    "perf_cpu": r"\Processor Information(_Total)\% Processor Performance",
    "freq_base": r"\Processor Information(_Total)\Processor Frequency",
    "proc_cpu": r"\Process(*)\% Processor Time",
    "proc_id": r"\Process(*)\ID Process",
    "proc_io": r"\Process(*)\IO Data Bytes/sec",
    "proc_ram": r"\Process(*)\Working Set - Private",
}


class Compteurs:
    """Une requête PDH ouverte une fois ; chaque lecture donne les valeurs depuis la lecture précédente."""

    def __init__(self):
        self.ok = None             # None : pas encore essayé ; False : PDH indisponible
        self.q = None
        self.h = {}
        self.erreur = ""

    def _ouvrir(self):
        import ctypes
        from ctypes import wintypes
        self.ct, self.wt = ctypes, wintypes
        self.pdh = ctypes.WinDLL("pdh")
        self.q = wintypes.HANDLE()
        if self.pdh.PdhOpenQueryW(None, None, ctypes.byref(self.q)) != 0:
            raise OSError("PdhOpenQuery")
        for cle, chemin in COMPTEURS_PDH.items():
            h = wintypes.HANDLE()
            if self.pdh.PdhAddEnglishCounterW(self.q, chemin, None, ctypes.byref(h)) == 0:
                self.h[cle] = h
        self.pdh.PdhCollectQueryData(self.q)

    def _tableau(self, h) -> list:
        ct, wt = self.ct, self.wt

        class Valeur(ct.Structure):
            _fields_ = [("statut", wt.DWORD), ("double", ct.c_double)]

        class Element(ct.Structure):
            _fields_ = [("nom", wt.LPWSTR), ("valeur", Valeur)]
        taille, nombre = wt.DWORD(0), wt.DWORD(0)
        FMT = 0x00000200 | 0x00008000          # PDH_FMT_DOUBLE | PDH_FMT_NOCAP100
        r = self.pdh.PdhGetFormattedCounterArrayW(h, FMT, ct.byref(taille), ct.byref(nombre), None)
        if r != ct.c_long(0x800007D2).value or not taille.value:       # PDH_MORE_DATA attendu
            return []
        tampon = ct.create_string_buffer(taille.value)
        if self.pdh.PdhGetFormattedCounterArrayW(h, FMT, ct.byref(taille), ct.byref(nombre), tampon) != 0:
            return []
        el = ct.cast(tampon, ct.POINTER(Element * nombre.value)).contents
        return [(e.nom or "", e.valeur.double) for e in el if e.valeur.statut in (0, 1)]

    def lire(self) -> dict:
        """{compteur: [(instance, valeur)]} ; {} hors Windows ou si Windows refuse."""
        if not WINDOWS or self.ok is False:
            return {}
        with _verrou:
            try:
                if self.q is None:
                    self._ouvrir()
                    time.sleep(0.25)                 # deux lectures : un débit a besoin d'un intervalle
                if self.pdh.PdhCollectQueryData(self.q) != 0:
                    return {}
                self.ok = True
                return {cle: self._tableau(h) for cle, h in self.h.items()}
            except Exception as e:
                self.ok, self.erreur = False, str(e)[:120]
                _core and _core.logger.warning("Scanner : compteurs de Windows indisponibles (%s)", e)
                return {}


_compteurs = Compteurs()


def depuis_pdh(p: dict) -> tuple:
    """Tableaux PDH bruts -> (compteurs pour lire_compteurs, mesures par processus {pid: {...}}) (pur, testable)."""
    c = {}
    moteurs, parpid = {}, {}
    for nom, v in p.get("gpu_moteur") or []:
        m = re.search(r"pid_(\d+).*engtype_([A-Za-z0-9]+)", nom)
        if m:
            moteurs[m.group(2)] = moteurs.get(m.group(2), 0.0) + v
            if v > 0:
                parpid[m.group(1)] = parpid.get(m.group(1), 0.0) + v
    if p.get("gpu_moteur"):
        c["gpu_moteurs"], c["gpu_pid"] = moteurs, parpid
    ded = sum(v for _n, v in p.get("gpu_dediee") or [])
    par = sum(v for _n, v in p.get("gpu_partagee") or [])
    if ded or par:
        c["gpu_memoire"] = ded if ded >= 512 * MO else ded + par          # carte intégrée : elle prend sa mémoire dans la RAM
    temps = dict(p.get("zone_temp") or [])
    lim = dict(p.get("zone_limite") or [])
    if temps:
        c["thermique"] = [{"nom": n, "kelvin": v, "limite": lim.get(n, 100)} for n, v in temps.items()]
    if p.get("perf_cpu") and p.get("freq_base"):
        c["perf_cpu"], c["freq_base"] = p["perf_cpu"][0][1], p["freq_base"][0][1]
    ids = dict(p.get("proc_id") or [])
    procs = {}
    cpu, io, ram = dict(p.get("proc_cpu") or []), dict(p.get("proc_io") or []), dict(p.get("proc_ram") or [])
    for inst, pid in ids.items():
        pid = int(pid)
        if pid <= 0 or inst.lower() in ("_total", "idle"):
            continue
        procs[pid] = {"cpu": cpu.get(inst), "io": io.get(inst), "ram": ram.get(inst)}
    return c, procs


def lire_compteurs(c: dict, n_coeurs: int = 1) -> dict:
    """Compteurs bruts de Windows -> carte graphique, fréquence réelle, chaleur et bridage (pur, testable)."""
    r = {}
    moteurs = c.get("gpu_moteurs") or {}
    if isinstance(moteurs, dict) and moteurs:
        par_type = {str(k).lower(): min(100.0, float(v or 0)) for k, v in moteurs.items()}
        r["gpu"] = round(max(par_type.values()), 1)              # comme le Gestionnaire des tâches : le moteur le plus chargé
        r["gpu_moteurs"] = {k: round(v, 1) for k, v in sorted(par_type.items(), key=lambda kv: -kv[1])[:4]}
    if c.get("gpu_memoire"):
        r["gpu_memoire"] = int(c["gpu_memoire"])
    pids = c.get("gpu_pid") or {}
    if isinstance(pids, dict):
        r["gpu_pid"] = {int(k): min(100.0, float(v or 0)) for k, v in pids.items() if str(k).isdigit()}
    zones = c.get("thermique") or []
    zones = [zones] if isinstance(zones, dict) else zones
    temps = [z for z in zones if isinstance(z, dict) and 250 < float(z.get("kelvin") or 0) < 400]
    if temps:
        chaude = max(temps, key=lambda z: float(z["kelvin"]))
        r["chaleur"] = round(float(chaude["kelvin"]) - 273.15, 1)
        r["chaleur_zone"] = str(chaude.get("nom", ""))[-24:]
    limites = [int(z.get("limite") or 100) for z in zones if isinstance(z, dict) and z.get("limite") is not None]
    if limites and min(limites) < 100:
        r["bridage"] = 100 - min(limites)                          # % de vitesse retirée par la protection thermique
    if c.get("perf_cpu") and c.get("freq_base"):
        r["freq_mhz"] = round(float(c["freq_base"]) * float(c["perf_cpu"]) / 100)
        r["freq_base"] = round(float(c["freq_base"]))
    return r


class Direct:
    """Débits et charges : différence entre deux lectures des compteurs de psutil."""

    def __init__(self):
        self.prec = None
        self.procs = {}            # pid -> (t, cpu_s, io_octets, nom)
        self.radar = {"t": 0, "groupes": []}
        self.historique = []       # (t, cpu, ram%) pour repérer une charge qui DURE
        self.calmes = {}           # nom -> [identités]

    def instantane(self) -> dict:
        if psutil is None:
            return {"ok": False, "message": "psutil absent : mesures en direct impossibles."}
        t = time.time()
        r = {"ok": True, "t": t, "coeurs": psutil.cpu_count(logical=True) or 1, "coeurs_physiques": psutil.cpu_count(logical=False) or 0}
        r["cpu_coeurs"] = psutil.cpu_percent(None, percpu=True)
        r["cpu"] = round(sum(r["cpu_coeurs"]) / max(1, len(r["cpu_coeurs"])), 1)
        try:
            f = psutil.cpu_freq()
            r["freq_max"] = round(f.max) if f and f.max else None
        except Exception:
            r["freq_max"] = None
        vm = psutil.virtual_memory()
        r["ram"] = {"total": vm.total, "utilise": vm.total - vm.available, "pct": vm.percent}
        try:
            sw = psutil.swap_memory()
            r["swap"] = {"total": sw.total, "utilise": sw.used, "pct": sw.percent}
        except Exception:
            pass
        try:
            du = psutil.disk_usage(os.environ.get("SystemDrive", "C:") + "\\" if WINDOWS else "/")
            r["disque_place"] = {"total": du.total, "libre": du.free, "pct": du.percent}
        except Exception:
            pass
        d = psutil.disk_io_counters()
        n = psutil.net_io_counters()
        cur = {"t": t, "d": d, "n": n}
        if self.prec and t - self.prec["t"] > 0.2:
            dt = t - self.prec["t"]
            pd, pn = self.prec["d"], self.prec["n"]
            if d and pd:
                r["disque"] = {"lecture": max(0, (d.read_bytes - pd.read_bytes) / dt), "ecriture": max(0, (d.write_bytes - pd.write_bytes) / dt)}
                if hasattr(d, "read_time"):
                    occupe = ((d.read_time - pd.read_time) + (d.write_time - pd.write_time)) / (dt * 1000) * 100
                    r["disque"]["activite"] = round(max(0.0, min(100.0, occupe)), 1)
            if n and pn:
                r["reseau"] = {"recu": max(0, (n.bytes_recv - pn.bytes_recv) / dt), "envoye": max(0, (n.bytes_sent - pn.bytes_sent) / dt)}
        self.prec = cur
        try:
            b = psutil.sensors_battery()
            if b:
                r["batterie"] = {"pct": round(b.percent), "secteur": bool(b.power_plugged),
                                 "reste_s": b.secsleft if isinstance(b.secsleft, int) and b.secsleft > 0 else None}
        except Exception:
            pass
        brut, par_pid = depuis_pdh(_compteurs.lire())
        comp = lire_compteurs(brut, r["coeurs"])
        gpu_pid = comp.pop("gpu_pid", {})
        r["compteurs"] = _compteurs.ok if WINDOWS else False
        r.update(comp)
        if t - self.radar["t"] >= 2:
            self.radar = {"t": t, "groupes": self._radar(gpu_pid, par_pid)}
        r["programmes"] = self.radar["groupes"]
        self.historique = [h for h in self.historique if t - h[0] < 30] + [(t, r["cpu"], r["ram"]["pct"], (r.get("disque") or {}).get("activite", 0))]
        r["coupable"] = coupable(self.historique, r["programmes"], r.get("bridage"))
        r["calmes"] = sorted(self.calmes)
        try:
            import happy_autonomie as AU
            r["boost"] = dict(AU._boost.etat)
        except Exception:
            pass
        return r

    def _radar(self, gpu_pid: dict, par_pid: dict = None) -> list:
        """Programmes regroupés par nom (chrome = tous ses processus) : processeur, RAM, disque, carte graphique."""
        t = time.time()
        n_coeurs = psutil.cpu_count(logical=True) or 1
        vus, groupes = {}, {}
        moi = _famille_happy()
        for p in psutil.process_iter(["pid", "name"]):
            try:
                pid, nom = p.info["pid"], p.info["name"] or "?"
                if pid in (0, 4):
                    continue
                with p.oneshot():
                    ct = p.cpu_times()
                    cpu_s = ct.user + ct.system
                    rss = p.memory_info().rss
                    try:
                        io = p.io_counters()
                        io_o = io.read_bytes + io.write_bytes
                    except (psutil.AccessDenied, AttributeError):
                        io_o = 0
            except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess, OSError):
                continue
            vus[pid] = (t, cpu_s, io_o, nom)
            pr = self.procs.get(pid)
            cpu = io_s = 0.0
            if pr and pr[3] == nom and t > pr[0]:
                cpu = max(0.0, (cpu_s - pr[1]) / (t - pr[0]) / n_coeurs * 100)
                io_s = max(0.0, (io_o - pr[2]) / (t - pr[0]))
            w = (par_pid or {}).get(pid)
            if w:                       # Windows : ses propres compteurs (fiables même pour les processus du système)
                if w.get("cpu") is not None:
                    cpu = w["cpu"] / n_coeurs
                if w.get("io") is not None:
                    io_s = w["io"]
                if w.get("ram"):
                    rss = w["ram"]
            cpu = min(cpu, 100.0)       # un programme ne peut pas dépasser le PC entier
            g = groupes.setdefault(nom.lower(), {"nom": nom, "pids": [], "cpu": 0.0, "ram": 0, "disque": 0.0, "gpu": 0.0,
                                                 "protege": est_protege(nom), "happy": False,
                                                 "explication": EXPLICATIONS.get(nom.lower(), "")})
            g["pids"].append(pid)
            g["cpu"] += cpu
            g["ram"] += rss
            g["disque"] += io_s
            g["gpu"] += gpu_pid.get(pid, 0.0)
            if pid in moi:
                g["happy"] = True
                g["protege"] = True
        self.procs = vus
        liste = []
        for g in groupes.values():
            g["nb"] = len(g["pids"])
            g["cpu"], g["disque"], g["gpu"] = round(g["cpu"], 1), round(g["disque"]), round(min(100.0, g["gpu"]), 1)
            g["calme"] = g["nom"].lower() in self.calmes
            g.pop("pids")
            liste.append(g)
        # on garde les plus gourmands de chaque catégorie (la liste complète serait illisible)
        garde = set()
        for cle in ("cpu", "ram", "disque", "gpu"):
            for g in sorted(liste, key=lambda x: -x[cle])[:10]:
                if g[cle] > 0:
                    garde.add(g["nom"].lower())
        return sorted((g for g in liste if g["nom"].lower() in garde), key=lambda x: -(x["cpu"] * 4 + x["ram"] / GO * 10 + x["gpu"]))

    # ------------------------------------------------------------------ actions (bouton de l'interface uniquement)
    def _pids(self, nom: str) -> list:
        moi = _famille_happy()
        out = []
        for p in psutil.process_iter(["pid", "name", "create_time"]):
            if (p.info["name"] or "").lower() == nom.lower() and p.info["pid"] not in moi:
                out.append({"pid": p.info["pid"], "nom": p.info["name"], "creation": p.info["create_time"]})
        return out

    def calmer(self, nom: str, oui: bool = True) -> dict:
        nom = str(nom or "")
        if est_protege(nom):
            return {"ok": False, "message": f"« {nom} » fait partie du système (ou de HAPPY) : je n'y touche pas."}
        cibles = self._pids(nom)
        if not cibles:
            return {"ok": False, "message": f"« {nom} » n'est plus ouvert."}
        basse = getattr(psutil, "BELOW_NORMAL_PRIORITY_CLASS", 10)
        normale = getattr(psutil, "NORMAL_PRIORITY_CLASS", 0)
        faits = 0
        for c in cibles:
            try:
                psutil.Process(c["pid"]).nice(basse if oui else normale)
                faits += 1
            except (psutil.NoSuchProcess, psutil.AccessDenied, OSError):
                pass
        if not faits:
            return {"ok": False, "message": f"Windows refuse de changer la priorité de « {nom} » (programme lancé en administrateur ?)."}
        if oui:
            self.calmes[nom.lower()] = cibles
            return {"ok": True, "message": f"« {nom} » passe maintenant après tes autres programmes quand le processeur est saturé "
                                           f"({faits} processus). Il continue de marcher. « Rétablir » l'annule."}
        self.calmes.pop(nom.lower(), None)
        return {"ok": True, "message": f"« {nom} » retrouve sa priorité normale."}

    def fermer(self, nom: str, forcer: bool = False) -> dict:
        nom = str(nom or "")
        if est_protege(nom):
            return {"ok": False, "message": f"« {nom} » fait partie du système (ou de HAPPY) : je ne le ferme pas."}
        cibles = self._pids(nom)
        if not cibles:
            return {"ok": True, "message": f"« {nom} » est déjà fermé."}
        if not WINDOWS:
            return {"ok": False, "message": "Fermeture possible seulement sous Windows."}
        if not forcer:                 # comme la croix de la fenêtre : l'appli peut te demander d'enregistrer
            for c in cibles:
                subprocess.run(["taskkill", "/PID", str(c["pid"])], capture_output=True, timeout=10,
                               creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            time.sleep(3)
            restants = [c for c in cibles if _meme(c)]
            if not restants:
                return {"ok": True, "message": f"« {nom} » est fermé."}
            return {"ok": True, "restant": True, "message": f"Fermeture demandée à « {nom} », mais {len(restants)} processus tournent encore "
                                                            "(arrière-plan, ou une fenêtre « enregistrer ? » attend ta réponse). "
                                                            "Tu peux forcer : le travail non enregistré serait perdu."}
        tues = 0
        for c in cibles:
            if _meme(c):
                try:
                    psutil.Process(c["pid"]).kill()
                    tues += 1
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    pass
        return {"ok": bool(tues), "message": f"« {nom} » arrêté de force ({tues} processus)." if tues else
                f"Windows refuse d'arrêter « {nom} » (programme lancé en administrateur ?)."}


_PROTEGES = {
    "system", "registry", "smss.exe", "csrss.exe", "wininit.exe", "services.exe", "lsass.exe", "lsaiso.exe", "winlogon.exe",
    "svchost.exe", "dwm.exe", "explorer.exe", "fontdrvhost.exe", "memory compression", "secure system", "msmpeng.exe",
    "nissrv.exe", "securityhealthservice.exe", "audiodg.exe", "spoolsv.exe", "sihost.exe", "ctfmon.exe", "taskhostw.exe",
    "runtimebroker.exe", "searchhost.exe", "searchindexer.exe", "startmenuexperiencehost.exe", "shellexperiencehost.exe",
    "textinputhost.exe", "wudfhost.exe", "conhost.exe", "dllhost.exe", "system idle process", "idle", "wmiprvse.exe",
    "mpdefendercoreservice.exe", "smartscreen.exe", "lockapp.exe", "logonui.exe", "userinit.exe", "vgc.exe", "vgtray.exe",
    "tailscaled.exe", "tailscale-ipn.exe", "tiworker.exe", "trustedinstaller.exe", "msiexec.exe", "wuauclt.exe",
    "usocoreworker.exe", "mousocoreworker.exe", "searchprotocolhost.exe", "searchfilterhost.exe", "compattelrunner.exe",
    "sppsvc.exe", "memcompression", "system interrupts", "securityhealthsystray.exe", "dashost.exe",
}

# Ce que fait un composant de Windows quand il prend des ressources (affiché à côté de son nom)
EXPLICATIONS = {
    "tiworker.exe": "Windows installe des mises à jour : c'est normal, ça s'arrête seul. Ne l'interromps pas.",
    "trustedinstaller.exe": "Windows installe des mises à jour : laisse-le finir.",
    "msiexec.exe": "une installation de logiciel est en cours : l'arrêter peut la casser.",
    "usocoreworker.exe": "Windows Update prépare ou cherche des mises à jour.",
    "mousocoreworker.exe": "Windows Update prépare ou cherche des mises à jour.",
    "msmpeng.exe": "l'antivirus Microsoft Defender analyse des fichiers.",
    "mpdefendercoreservice.exe": "l'antivirus Microsoft Defender travaille.",
    "searchindexer.exe": "Windows indexe tes fichiers pour la recherche.",
    "searchprotocolhost.exe": "Windows indexe tes fichiers pour la recherche.",
    "wmiprvse.exe": "un programme interroge Windows sur le matériel (WMI) : regarde quel programme tourne en même temps.",
    "svchost.exe": "des services de Windows regroupés (mises à jour, réseau, audio…).",
    "memcompression": "Windows compresse la mémoire parce que la RAM est presque pleine.",
    "compattelrunner.exe": "Windows vérifie la compatibilité de tes programmes (télémétrie) : ponctuel.",
    "dwm.exe": "l'affichage des fenêtres ; s'il chauffe, c'est souvent le pilote graphique.",
    "system": "le cœur de Windows et les pilotes ; une charge forte et durable pointe souvent un pilote.",
    "system interrupts": "les interruptions matérielles ; une charge forte pointe un pilote ou un appareil défaillant.",
}


def est_protege(nom: str) -> bool:
    n = str(nom or "").lower()
    return n in _PROTEGES or n.removesuffix(".exe") in {"python", "pythonw", "happy", "happyweb", "jarvis", "jarvisweb"}


def _famille_happy() -> set:
    try:
        moi = psutil.Process()
        return {moi.pid} | {p.pid for p in moi.children(recursive=True)} | {p.pid for p in moi.parents()}
    except Exception:
        return {os.getpid()}


def _meme(c: dict) -> bool:
    try:
        p = psutil.Process(c["pid"])
        return p.name().lower() == str(c["nom"]).lower() and abs(p.create_time() - c["creation"]) < 0.05
    except Exception:
        return False


def _virgule(x: float) -> str:
    return f"{x:.1f}".replace(".", ",")


def coupable(historique: list, programmes: list, bridage=None) -> dict:
    """Ralentissement qui DURE (au moins ~6 s) -> le programme responsable, nommé (pur, testable)."""
    if len(historique) < 3:
        return {}
    recents = [h for h in historique if historique[-1][0] - h[0] <= 8]
    if len(recents) < 3:
        return {}
    cpu = min(h[1] for h in recents)
    ram = min(h[2] for h in recents)
    dis = min(h[3] for h in recents)
    autres = [g for g in programmes if not g.get("happy")]
    if cpu >= 85 and autres:
        g = max(autres, key=lambda x: x["cpu"])
        if g["cpu"] >= 15:
            return {"genre": "cpu", "nom": g["nom"], "valeur": g["cpu"], "protege": g["protege"],
                    "texte": f"Processeur saturé depuis plusieurs secondes : « {g['nom']} » en prend {g['cpu']:.0f} %."
                             + (" " + g["explication"][0].upper() + g["explication"][1:] if g.get("explication") else "")
                             + (" Il est en plus bridé par la chaleur." if bridage else "")}
    if ram >= 90 and autres:
        g = max(autres, key=lambda x: x["ram"])
        return {"genre": "ram", "nom": g["nom"], "valeur": g["ram"], "protege": g["protege"],
                "texte": f"Mémoire presque pleine : « {g['nom']} » occupe {_virgule(g['ram'] / GO)} Go."}
    if dis >= 90 and autres:
        g = max(autres, key=lambda x: x["disque"])
        if g["disque"] > 5 * MO:
            return {"genre": "disque", "nom": g["nom"], "valeur": g["disque"], "protege": g["protege"],
                    "texte": f"Disque saturé : « {g['nom']} » lit ou écrit {g['disque'] / MO:.0f} Mo/s."}
    return {}


_direct = Direct()


# ====================================================================== 2. DÉMARRAGE
_SCRIPT_DEMARRAGE = r"""
$ErrorActionPreference = 'Stop'
$r = @{ ok = $true }
try {
  $ev = Get-WinEvent -FilterHashtable @{ LogName = 'Microsoft-Windows-Diagnostics-Performance/Operational'; Id = @(100, 101, 102, 103, 106, 109); StartTime = (Get-Date).AddDays(-60) } -MaxEvents 400
  $r.evenements = @($ev | ForEach-Object {
    $d = @{}; foreach ($x in ([xml]$_.ToXml()).Event.EventData.Data) { $d[$x.Name] = "$($x.'#text')" }
    @{ t = $_.TimeCreated.ToString('s'); id = [int]$_.Id; d = $d } })
} catch {
  $r.ok = $false; $r.erreur = "$($_.Exception.Message)"
  $r.refus = ($_.Exception -is [System.UnauthorizedAccessException]) -or ("$_" -match 'unauthori|non autoris|refus|denied')
}
$r | ConvertTo-Json -Depth 5 -Compress
"""
_GENRES_DEMARRAGE = {101: "appli", 102: "pilote", 103: "service", 106: "tâche de fond", 109: "appareil"}


def analyser_demarrage(r: dict) -> dict:
    """Journal Diagnostics-Performance -> durée des derniers démarrages et ce qui les ralentit (pur, testable)."""
    evs = r.get("evenements") or []
    evs = [evs] if isinstance(evs, dict) else evs
    boots, freins = [], {}
    for e in evs:
        d = e.get("d") or {}
        try:
            i = int(e.get("id") or 0)
        except (TypeError, ValueError):
            continue
        if i == 100:
            try:
                ms = int(d.get("BootTime") or 0)
            except ValueError:
                continue
            if ms <= 0:
                continue
            boots.append({"t": str(e.get("t", ""))[:16], "s": round(ms / 1000, 1),
                          "noyau_s": round(int(d.get("MainPathBootTime") or 0) / 1000, 1),
                          "apres_s": round(int(d.get("BootPostBootTime") or 0) / 1000, 1),
                          "applis": int(d.get("BootNumStartupApps") or 0) if str(d.get("BootNumStartupApps") or "").isdigit() else None})
        elif i in _GENRES_DEMARRAGE:
            nom = d.get("FriendlyName") or d.get("Name") or "?"
            try:
                perte = int(d.get("DegradationTime") or 0)
            except ValueError:
                perte = 0
            if perte <= 0:
                continue
            f = freins.setdefault(nom.lower(), {"nom": nom, "fichier": d.get("Name", ""), "genre": _GENRES_DEMARRAGE[i], "fois": 0, "perte_ms": 0})
            f["fois"] += 1
            f["perte_ms"] += perte
    boots.sort(key=lambda b: b["t"], reverse=True)
    liste = sorted(freins.values(), key=lambda f: -f["perte_ms"])[:10]
    for f in liste:
        f["perte_moy_s"] = round(f["perte_ms"] / f["fois"] / 1000, 1)
    res = {"ok": True, "demarrages": boots[:10], "freins": liste}
    if boots:
        recents = [b["s"] for b in boots[:5]]
        res["moyenne_s"] = round(sum(recents) / len(recents), 1)
        res["dernier_s"] = boots[0]["s"]
        res["verdict"] = ("rapide" if res["moyenne_s"] < 30 else "correct" if res["moyenne_s"] < 60 else
                          "lent" if res["moyenne_s"] < 120 else "très lent")
        if len(boots) >= 6:
            anciens = [b["s"] for b in boots[5:10]]
            res["avant_s"] = round(sum(anciens) / len(anciens), 1)
    return res


def commande_elevee(script: str) -> str:
    """PowerShell qui lance `script` avec la fenêtre d'autorisation de Windows. Start-Process ne met AUCUN guillemet autour des
    arguments : sans ceux-ci, un nom d'utilisateur avec une espace coupait le chemin en deux et rien ne se lançait."""
    if happy_os.paquet_store():             # dernier verrou : la version du Store ne demande jamais les droits administrateur
        raise PermissionError(happy_os.MSG_SANS_ADMIN)
    chemin = str(script).replace("'", "''")
    return ("Start-Process powershell -Verb RunAs -Wait -WindowStyle Hidden -ArgumentList "
            f"'-NoProfile -ExecutionPolicy Bypass -File \"{chemin}\"'")


def lire_demarrage(admin: bool = False) -> dict:
    if not WINDOWS:
        return {"ok": False, "message": "Le journal de démarrage n'existe que sous Windows."}
    import base64
    store = happy_os.paquet_store()
    if admin and store:
        return {"ok": False, "message": happy_os.MSG_SANS_ADMIN}
    if not admin:
        code = base64.b64encode(("[Console]::OutputEncoding = [Text.Encoding]::UTF8\n" + _SCRIPT_DEMARRAGE).encode("utf-16-le")).decode()
        p = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-EncodedCommand", code],
                           capture_output=True, text=True, timeout=90, encoding="utf-8", errors="replace",
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        try:
            r = json.loads(p.stdout or "{}")
        except ValueError:
            r = {"ok": False}
    else:                                   # lecture SEULE, avec la fenêtre d'autorisation de Windows
        sortie = os.path.join(tempfile.gettempdir(), f"happy_demarrage_{os.getpid()}.json")
        script = os.path.join(tempfile.gettempdir(), "happy_demarrage.ps1")
        with open(script, "w", encoding="utf-8-sig") as f:
            f.write(_SCRIPT_DEMARRAGE.replace("$r | ConvertTo-Json -Depth 5 -Compress",
                                              f"$r | ConvertTo-Json -Depth 5 -Compress | Out-File -LiteralPath '{sortie.replace(chr(39), chr(39) * 2)}' -Encoding utf8"))
        try:
            os.remove(sortie)
        except OSError:
            pass
        subprocess.run(["powershell", "-NoProfile", "-Command", commande_elevee(script)],
                       timeout=180, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        try:
            with open(sortie, encoding="utf-8-sig") as f:
                r = json.load(f)
        except (OSError, ValueError):
            return {"ok": False, "message": "Lecture non faite (autorisation de Windows refusée ?)."}
    if not r.get("ok"):
        if r.get("refus") and store:
            return {"ok": False, "message": happy_os.MSG_SANS_ADMIN}
        if r.get("refus") and not admin:
            return {"ok": False, "admin": True, "message": "Windows réserve ce journal aux administrateurs. Clique « Lire avec l'autorisation » : "
                                                         "HAPPY le lit seulement, sans rien modifier."}
        return {"ok": False, "message": "Journal de démarrage illisible : " + str(r.get("erreur", ""))[:120]}
    return analyser_demarrage(r)


# ====================================================================== 3. BANC D'ESSAI
# Vitesses typiques en lecture séquentielle (Mo/s) : en dessous de la moitié, quelque chose bride le disque.
ATTENDU_DISQUE = {"nvme": (1500, "SSD NVMe"), "ssd": (450, "SSD SATA"), "hdd": (100, "disque dur")}


def genre_disque(bus: str, media: str) -> str:
    b, m = str(bus).lower(), str(media).lower()
    if "nvme" in b:
        return "nvme"
    if "hdd" in m or m == "3":
        return "hdd"
    if "ssd" in m or m == "4":
        return "ssd"
    return ""


def _ouvrir_direct(chemin: str, ecrire: bool):
    """Fichier sans le cache de Windows (FILE_FLAG_NO_BUFFERING) : on mesure le DISQUE, pas la mémoire."""
    import ctypes
    from ctypes import wintypes
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.CreateFileW.restype = wintypes.HANDLE
    k.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID, wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
    GENERIC_READ, GENERIC_WRITE = 0x80000000, 0x40000000
    NO_BUFFERING, WRITE_THROUGH, SEQUENTIAL = 0x20000000, 0x80000000, 0x08000000
    h = k.CreateFileW(chemin, GENERIC_WRITE if ecrire else GENERIC_READ, 0, None, 2 if ecrire else 3,
                      NO_BUFFERING | SEQUENTIAL | (WRITE_THROUGH if ecrire else 0), None)
    if h in (None, wintypes.HANDLE(-1).value):
        raise OSError(ctypes.get_last_error(), "CreateFile")
    return k, h


def tester_disque(dossier: str, taille: int = 1 * GO, bloc: int = 4 * MO, progres=None) -> dict:
    """Écriture puis lecture séquentielle d'un fichier temporaire, puis lectures aléatoires de 4 Ko. Le fichier est supprimé."""
    chemin = os.path.join(dossier, "happy_banc_essai.tmp")
    buf = mmap.mmap(-1, bloc)                                    # mémoire alignée sur la page (exigé sans cache)
    buf.write(os.urandom(min(bloc, MO)) * (bloc // min(bloc, MO)))
    res = {}
    ouverts, vues = [], []
    try:
        if WINDOWS:
            import ctypes
            from ctypes import wintypes
            tampon = (ctypes.c_char * bloc).from_buffer(buf)
            vues.append(tampon)
            lu = wintypes.DWORD()
            k, h = _ouvrir_direct(chemin, True)
            ouverts.append((k, h))
            t = time.perf_counter()
            for i in range(taille // bloc):
                if not k.WriteFile(h, tampon, bloc, ctypes.byref(lu), None):
                    raise OSError(ctypes.get_last_error(), "WriteFile")
                if progres and i % 16 == 0:
                    progres(0.5 * i * bloc / taille)
            k.CloseHandle(h)
            ouverts.clear()
            res["ecriture"] = taille / (time.perf_counter() - t) / MO
            k, h = _ouvrir_direct(chemin, False)
            ouverts.append((k, h))
            t = time.perf_counter()
            for i in range(taille // bloc):
                if not k.ReadFile(h, tampon, bloc, ctypes.byref(lu), None) or lu.value == 0:
                    break
                if progres and i % 16 == 0:
                    progres(0.5 + 0.4 * i * bloc / taille)
            res["lecture"] = taille / (time.perf_counter() - t) / MO
            # aléatoire : 4 Ko n'importe où dans le fichier, une requête à la fois (ce que ressent le système au quotidien)
            import random
            petit = (ctypes.c_char * 4096).from_buffer(buf)
            vues.append(petit)
            n, t = 0, time.perf_counter()
            k.SetFilePointerEx.argtypes = [wintypes.HANDLE, ctypes.c_longlong, ctypes.c_void_p, wintypes.DWORD]
            while time.perf_counter() - t < 3:
                k.SetFilePointerEx(h, random.randrange(taille // 4096) * 4096, None, 0)
                k.ReadFile(h, petit, 4096, ctypes.byref(lu), None)
                n += 1
            duree = time.perf_counter() - t
            res["aleatoire_iops"] = round(n / duree)
            res["latence_ms"] = round(duree / max(1, n) * 1000, 2)
        else:                                                    # hors Windows : approximatif (le cache peut fausser la lecture)
            t = time.perf_counter()
            with open(chemin, "wb") as f:
                for _ in range(taille // bloc):
                    f.write(buf)
                f.flush()
                os.fsync(f.fileno())
            res["ecriture"] = taille / (time.perf_counter() - t) / MO
            t = time.perf_counter()
            with open(chemin, "rb") as f:
                while f.read(bloc):
                    pass
            res["lecture"] = taille / (time.perf_counter() - t) / MO
            res["approximatif"] = True
    finally:
        for k, h in ouverts:
            k.CloseHandle(h)
        vues.clear()
        tampon = petit = None
        try:
            buf.close()
        except BufferError:
            pass
        try:
            os.remove(chemin)
        except OSError:
            pass
    return {k: (round(v) if isinstance(v, float) and k in ("ecriture", "lecture") else v) for k, v in res.items()}


def _travail(duree: float, compte: list, i: int, arret: threading.Event):
    bloc = os.urandom(MO)
    fin = time.perf_counter() + duree
    while time.perf_counter() < fin and not arret.is_set():
        hashlib.sha256(bloc).digest()          # hashlib relâche le verrou de Python : les fils tournent vraiment en parallèle
        compte[i] += 1


def tester_processeur(duree_chauffe: float = 20.0, progres=None) -> dict:
    """Score un cœur, puis tous les cœurs pendant `duree_chauffe` s : la vitesse qui baisse en chauffant = bridage thermique."""
    arret = threading.Event()
    c = [0]
    _travail(3.0, c, 0, arret)
    un = c[0] / 3.0
    n = os.cpu_count() or 1
    comptes = [0] * n
    fils = [threading.Thread(target=_travail, args=(duree_chauffe, comptes, i, arret), daemon=True) for i in range(n)]
    for f in fils:
        f.start()
    courbe, dernier, t0 = [], 0, time.perf_counter()
    while any(f.is_alive() for f in fils):
        time.sleep(1.0)
        total = sum(comptes)
        courbe.append(total - dernier)
        dernier = total
        if progres:
            progres(min(1.0, (time.perf_counter() - t0) / duree_chauffe))
    courbe = [x for x in courbe if x > 0]
    return analyser_courbe(un, courbe, n)


def analyser_courbe(un: float, courbe: list, n: int) -> dict:
    """(pur, testable) Score par seconde sur la durée : début contre fin = perte due à la chaleur ou à l'alimentation."""
    if len(courbe) < 6:
        return {"un_coeur": round(un), "tous": round(sum(courbe) / max(1, len(courbe))), "coeurs": n}
    debut = sum(courbe[1:4]) / 3
    fin = sum(courbe[-3:]) / 3
    perte = max(0.0, (debut - fin) / debut * 100) if debut else 0.0
    tous = sum(courbe) / len(courbe)
    return {"un_coeur": round(un), "tous": round(tous), "coeurs": n, "echelle": round(tous / un, 1) if un else None,
            "perte_chaleur": round(perte), "courbe": [round(x) for x in courbe]}


def tester_memoire() -> dict:
    """Copie de 256 Mo en mémoire, 5 fois : débit de la RAM (Go/s)."""
    src = bytearray(256 * MO)
    meilleur = 0.0
    for _ in range(5):
        t = time.perf_counter()
        dst = bytes(src)
        d = time.perf_counter() - t
        meilleur = max(meilleur, len(dst) / d / GO)
        del dst
    return {"copie_go_s": round(meilleur, 1)}


def verdict_banc(r: dict, genre: str, precedent: dict = None) -> list:
    """Phrases de conclusion (pur, testable) : vitesse attendue selon le type de disque, perte à chaud, évolution."""
    phrases = []
    d = r.get("disque") or {}
    if d.get("lecture") and genre in ATTENDU_DISQUE:
        mini, nom = ATTENDU_DISQUE[genre]
        if d["lecture"] < mini * 0.5:
            phrases.append(("alerte", f"Ton {nom} lit à {d['lecture']} Mo/s : moins de la moitié de ce qu'il devrait faire (≈ {mini} Mo/s ou plus). "
                                      "Causes fréquentes : disque presque plein, mode d'économie d'énergie, pilote de stockage générique, "
                                      "ou SSD qui chauffe."))
        else:
            phrases.append(("ok", f"Ton {nom} lit à {d['lecture']} Mo/s et écrit à {d.get('ecriture', '?')} Mo/s : normal pour ce type de disque."))
    if d.get("latence_ms") is not None:
        lat = d["latence_ms"]
        phrases.append(("alerte" if lat > (5 if genre == "hdd" else 0.5) else "ok",
                        f"Réactivité du disque : {d.get('aleatoire_iops')} petites lectures par seconde ({str(lat).replace('.', ',')} ms chacune)."))
    p = r.get("processeur") or {}
    if p.get("perte_chaleur") is not None:
        perte = p["perte_chaleur"]
        if perte >= 15:
            phrases.append(("alerte", f"Ton processeur perd {perte} % de sa vitesse après quelques secondes à fond : il chauffe ou manque "
                                      "de courant (ventilateurs, poussière, chargeur, mode d'alimentation)."))
        else:
            phrases.append(("ok", f"Ton processeur tient sa vitesse à fond (perte {perte} %) : le refroidissement suit."))
        if p.get("echelle") and p.get("coeurs", 1) > 1:
            phrases.append(("info", f"Avec tous ses cœurs, il va {str(p['echelle']).replace('.', ',')} fois plus vite qu'avec un seul ({p['coeurs']} fils)."))
    if precedent:
        for cle, sous, nom in (("disque", "lecture", "Lecture du disque"), ("processeur", "tous", "Processeur (tous les cœurs)"),
                               ("memoire", "copie_go_s", "Mémoire")):
            a, b = (precedent.get(cle) or {}).get(sous), (r.get(cle) or {}).get(sous)
            if a and b:
                ecart = (b - a) / a * 100
                if abs(ecart) >= 10:
                    phrases.append(("alerte" if ecart < 0 else "ok",
                                    f"{nom} : {'+' if ecart > 0 else '−'}{abs(ecart):.0f} % depuis le test du {precedent.get('quand', '?')}."))
    return phrases


class Banc:
    def __init__(self):
        self.etat = {"en_cours": "", "progres": 0.0, "resultat": None}

    def lancer(self, dossier_donnees: str, genre: str = "") -> dict:
        with _verrou:
            if self.etat["en_cours"]:
                return {"ok": False, "message": "Un test est déjà en cours."}
            self.etat.update(en_cours="disque", progres=0.0)
        threading.Thread(target=self._executer, args=(dossier_donnees, genre), daemon=True, name="happy-banc-essai").start()
        return {"ok": True, "message": "Banc d'essai lancé : environ 40 secondes. Évite d'utiliser le PC pendant le test."}

    def _executer(self, dossier_donnees: str, genre: str):
        r = {"quand": datetime.datetime.now().strftime("%d/%m/%Y %H:%M"), "genre_disque": genre}
        try:
            dossier = tempfile.gettempdir()                     # sur le disque système, dans ton dossier temporaire
            libre = psutil.disk_usage(dossier).free if psutil else 10 * GO
            taille = GO if libre > 8 * GO else 256 * MO
            r["disque"] = tester_disque(dossier, taille, progres=lambda x: self.etat.update(progres=x))
            self.etat.update(en_cours="processeur", progres=0.0)
            r["processeur"] = tester_processeur(progres=lambda x: self.etat.update(progres=x))
            self.etat.update(en_cours="memoire", progres=0.0)
            r["memoire"] = tester_memoire()
            historique = lire_historique(dossier_donnees)
            r["verdicts"] = verdict_banc(r, genre, historique[-1] if historique else None)
            ecrire_historique(dossier_donnees, historique + [{k: v for k, v in r.items() if k != "verdicts"}])
        except Exception as e:
            r["erreur"] = f"Test interrompu : {str(e)[:140]}"
            if _core:
                _core.logger.exception("Banc d'essai")
        finally:
            self.etat.update(en_cours="", progres=1.0, resultat=r)


def _chemin_historique(dossier_donnees: str) -> str:
    d = os.path.join(dossier_donnees, "docteur")
    os.makedirs(d, exist_ok=True)
    return os.path.join(d, "banc_essai.json")


def lire_historique(dossier_donnees: str) -> list:
    return happy_disque.lire_json(_chemin_historique(dossier_donnees), [], list)


def ecrire_historique(dossier_donnees: str, h: list):
    happy_disque.ecrire_json(_chemin_historique(dossier_donnees), h[-20:], indent=None)


_banc = Banc()


# ====================================================================== 4. POINT D'ENTRÉE (depuis happy_docteur.regler)
def regler(cle: str, valeur=None, genre_disque_systeme: str = "") -> dict:
    if cle == "direct":
        return _direct.instantane()
    if cle == "calmer":
        return _direct.calmer(str((valeur or {}).get("nom", "")), bool((valeur or {}).get("oui", True)))
    if cle == "fermer_programme":
        return _direct.fermer(str((valeur or {}).get("nom", "")), bool((valeur or {}).get("forcer", False)))
    if cle == "demarrage":
        return lire_demarrage(admin=bool(valeur))
    if cle == "banc":
        return _banc.lancer(_core.DOSSIER_DONNEES, genre_disque_systeme)
    if cle == "banc_etat":
        h = lire_historique(_core.DOSSIER_DONNEES)
        return {"ok": True, **_banc.etat, "historique": h[-8:]}
    return {"ok": False, "message": "Action inconnue."}


def enregistrer(core):
    global _core
    _core = core
