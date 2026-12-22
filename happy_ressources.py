"""Gestionnaire central et prudent des ressources de HAPPY (phase 1.5).

Centralise les travaux Python soumis par le noyau : concurrence bornée, file
bornée, admission sous pression CPU/RAM, suivi des tâches et processus déclarés.
N'interrompt pas arbitrairement les threads ou processus existants.
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, Future
from dataclasses import dataclass
import os
import threading
import time
import uuid
from typing import Any, Callable, Iterable

try:
    import psutil as _psutil
except Exception:  # psutil reste facultatif
    _psutil = None


@dataclass(frozen=True)
class Limites:
    workers: int = max(2, min(4, os.cpu_count() or 2))
    file_max: int = 32
    cpu_max_pct: float = 95.0
    ram_max_pct: float = 94.0
    duree_longue_s: float = 60.0


class SurchargeRessources(RuntimeError):
    """La tâche n'a pas été admise afin de préserver la réactivité du système."""


class GestionnaireRessources:
    def __init__(self, limites: Limites | None = None, *, sonde=None):
        self.limites = limites or Limites()
        self._sonde = sonde or self._sonder_systeme
        self._verrou_sonde = threading.Lock()
        self._dernier_sondage = 0.0
        self._cache_systeme = None
        self._executor = ThreadPoolExecutor(
            max_workers=self.limites.workers, thread_name_prefix="happy-worker")
        self._slots = threading.BoundedSemaphore(self.limites.workers + self.limites.file_max)
        self._lock = threading.RLock()
        self._tasks: dict[str, dict[str, Any]] = {}
        self._processes: dict[int, dict[str, Any]] = {}
        self._ferme = False

    def _sonder_systeme(self):
        """Échantillonne au plus une fois par seconde et partage un instantané cohérent."""
        maintenant = time.monotonic()
        with self._verrou_sonde:
            if self._cache_systeme is not None and maintenant - self._dernier_sondage < 1.0:
                cache = dict(self._cache_systeme)
                cache["age_s"] = round(maintenant - self._dernier_sondage, 2)
                return cache
            mesure = self._lire_systeme()
            mesure["age_s"] = 0.0
            self._cache_systeme = mesure
            self._dernier_sondage = time.monotonic()
            return dict(mesure)

    @staticmethod
    def _lire_systeme():
        if _psutil is None:
            return {"cpu_pct": None, "ram_pct": None, "process_count": None,
                    "ram_total_mb": None, "ram_disponible_mb": None,
                    "process_ram_mb": None, "thread_count": threading.active_count(), "available": False}
        try:
            memoire = _psutil.virtual_memory()
            try:
                process_ram = _psutil.Process(os.getpid()).memory_info().rss / (1024 * 1024)
            except Exception:
                process_ram = None
            return {"cpu_pct": float(_psutil.cpu_percent(interval=None)),
                    "ram_pct": float(memoire.percent),
                    "ram_total_mb": round(memoire.total / (1024 * 1024), 1),
                    "ram_disponible_mb": round(memoire.available / (1024 * 1024), 1),
                    "process_ram_mb": round(process_ram, 1) if process_ram is not None else None,
                    "process_count": len(_psutil.pids()),
                    "thread_count": threading.active_count(), "available": True}
        except Exception:
            return {"cpu_pct": None, "ram_pct": None, "process_count": None,
                    "ram_total_mb": None, "ram_disponible_mb": None,
                    "process_ram_mb": None, "thread_count": threading.active_count(), "available": False}

    def instantane(self):
        try:
            system = dict(self._sonde())
        except Exception:
            system = {"available": False}
        with self._lock:
            tasks = list(self._tasks.values())
            processes = list(self._processes.values())
        now = time.monotonic()
        running = [t for t in tasks if t["state"] == "running"]
        queued = [t for t in tasks if t["state"] == "queued"]
        return {"system": system, "workers_max": self.limites.workers,
                "file_max": self.limites.file_max, "tasks_running": len(running),
                "tasks_queued": len(queued), "tasks_total": len(tasks),
                "long_tasks": [{"id": t["id"], "name": t["name"],
                                "duration_s": round(now - t["started"], 1)}
                               for t in running if now - t["started"] >= self.limites.duree_longue_s],
                "tracked_processes": processes, "psutil_available": _psutil is not None}

    def _verifier_pression(self):
        s = self._sonde()
        cpu, ram = s.get("cpu_pct"), s.get("ram_pct")
        if cpu is not None and cpu >= self.limites.cpu_max_pct:
            raise SurchargeRessources(f"CPU à {cpu:.0f}% (seuil {self.limites.cpu_max_pct:.0f}%).")
        if ram is not None and ram >= self.limites.ram_max_pct:
            raise SurchargeRessources(f"RAM à {ram:.0f}% (seuil {self.limites.ram_max_pct:.0f}%).")

    def soumettre(self, fonction: Callable, /, *args, nom: str | None = None,
                  verifier_pression: bool = True, **kwargs) -> Future:
        with self._lock:
            if self._ferme:
                raise RuntimeError("Le gestionnaire de ressources est arrêté.")
        if verifier_pression:
            self._verifier_pression()
        if not self._slots.acquire(blocking=False):
            raise SurchargeRessources("File de travaux HAPPY saturée ; tâche refusée sans attente.")
        ident = uuid.uuid4().hex[:12]
        label = (nom or getattr(fonction, "__name__", "tache"))[:100]
        with self._lock:
            self._tasks[ident] = {"id": ident, "name": label, "state": "queued",
                                  "submitted": time.monotonic(), "started": None}

        def run():
            with self._lock:
                self._tasks[ident]["state"] = "running"
                self._tasks[ident]["started"] = time.monotonic()
            try:
                return fonction(*args, **kwargs)
            finally:
                with self._lock:
                    item = self._tasks.get(ident)
                    if item:
                        item["state"] = "done"
                        item["finished"] = time.monotonic()
                    self._purger_historique()
                self._slots.release()

        try:
            future = self._executor.submit(run)
        except Exception:
            with self._lock:
                self._tasks.pop(ident, None)
            self._slots.release()
            raise
        future.happy_task_id = ident
        def liberer_si_annule(f):
            if f.cancelled():
                with self._lock:
                    item = self._tasks.get(ident)
                    if item:
                        item["state"] = "cancelled"
                        item["finished"] = time.monotonic()
                    self._purger_historique()
                self._slots.release()
        future.add_done_callback(liberer_si_annule)
        return future

    def _purger_historique(self):
        """Conserve un historique borné pour éviter une fuite mémoire."""
        terminees = sorted((t for t in self._tasks.values()
                           if t["state"] in {"done", "cancelled"}),
                           key=lambda t: t.get("finished", 0))
        for item in terminees[:-500]:
            self._tasks.pop(item["id"], None)

    def executer_plusieurs(self, fonctions: Iterable[Callable], *, nom="lot"):
        futures = []
        try:
            for i, fn in enumerate(fonctions):
                futures.append(self.soumettre(fn, nom=f"{nom}-{i+1}"))
            return [f.result() for f in futures]
        except Exception:
            for future in futures:
                future.cancel()
            # Ne laisse pas tourner en arrière-plan des outils du lot après
            # un refus d'admission ou une erreur d'un autre outil.
            for future in futures:
                if not future.cancelled():
                    try:
                        future.result()
                    except Exception:
                        pass
            raise

    def enregistrer_processus(self, pid: int, *, nom="processus", categorie="general") -> bool:
        try:
            pid = int(pid)
            if pid <= 0:
                return False
        except (TypeError, ValueError):
            return False
        with self._lock:
            self._processes[pid] = {"pid": pid, "name": str(nom)[:100],
                                    "category": str(categorie)[:40], "registered": time.time()}
        return True

    def retirer_processus(self, pid: int) -> bool:
        with self._lock:
            return self._processes.pop(int(pid), None) is not None

    def arreter(self, attendre=True):
        with self._lock:
            self._ferme = True
        self._executor.shutdown(wait=attendre, cancel_futures=not attendre)


# Pendant les tests, un pic de CPU ou de RAM de la machine ne refuse aucun travail : le résultat n'en dépend pas.
_GESTIONNAIRE = GestionnaireRessources(Limites(cpu_max_pct=101.0, ram_max_pct=101.0) if os.environ.get("JARVIS_TEST") else None)

def gestionnaire():
    return _GESTIONNAIRE

def instantane_ressources():
    return _GESTIONNAIRE.instantane()

def soumettre(fonction, /, *args, **kwargs):
    return _GESTIONNAIRE.soumettre(fonction, *args, **kwargs)
