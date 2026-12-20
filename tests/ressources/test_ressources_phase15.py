import threading
import time
import unittest
from concurrent.futures import ThreadPoolExecutor

import happy_ressources as hr


class RessourcesTests(unittest.TestCase):
    def test_limite_workers_et_file(self):
        gate = threading.Event()
        mgr = hr.GestionnaireRessources(hr.Limites(workers=1, file_max=1),
            sonde=lambda: {"cpu_pct": 0, "ram_pct": 0})
        try:
            f1 = mgr.soumettre(lambda: gate.wait(2), nom="bloquee")
            f2 = mgr.soumettre(lambda: 42, nom="en_attente")
            with self.assertRaises(hr.SurchargeRessources):
                mgr.soumettre(lambda: 3)
            gate.set()
            self.assertTrue(f1.result(2))
            self.assertEqual(f2.result(2), 42)
        finally:
            gate.set(); mgr.arreter()

    def test_refus_sous_pression_cpu(self):
        mgr = hr.GestionnaireRessources(hr.Limites(workers=1),
            sonde=lambda: {"cpu_pct": 99, "ram_pct": 20})
        try:
            with self.assertRaises(hr.SurchargeRessources):
                mgr.soumettre(lambda: None)
        finally:
            mgr.arreter()

    def test_refus_sous_pression_ram(self):
        mgr = hr.GestionnaireRessources(hr.Limites(workers=1),
            sonde=lambda: {"cpu_pct": 10, "ram_pct": 99})
        try:
            with self.assertRaises(hr.SurchargeRessources):
                mgr.soumettre(lambda: None)
        finally:
            mgr.arreter()

    def test_suivi_et_retrait_processus(self):
        mgr = hr.GestionnaireRessources(hr.Limites(workers=1),
            sonde=lambda: {"cpu_pct": 0, "ram_pct": 0})
        try:
            self.assertTrue(mgr.enregistrer_processus(12345, nom="test"))
            self.assertEqual(mgr.instantane()["tracked_processes"][0]["pid"], 12345)
            self.assertTrue(mgr.retirer_processus(12345))
            self.assertFalse(mgr.retirer_processus(12345))
        finally:
            mgr.arreter()

    def test_tache_executee_et_etat_termine(self):
        mgr = hr.GestionnaireRessources(hr.Limites(workers=1),
            sonde=lambda: {"cpu_pct": 0, "ram_pct": 0})
        try:
            f = mgr.soumettre(lambda: "ok")
            self.assertEqual(f.result(2), "ok")
            self.assertEqual(mgr.instantane()["tasks_running"], 0)
        finally:
            mgr.arreter()

    def test_snapshot_sans_psutil_requis(self):
        mgr = hr.GestionnaireRessources(hr.Limites(workers=1), sonde=lambda: {
            "cpu_pct": None, "ram_pct": None, "available": False})
        try:
            snap = mgr.instantane()
            self.assertIn("system", snap)
            self.assertFalse(snap["system"]["available"])
        finally:
            mgr.arreter()


if __name__ == "__main__":
    unittest.main()
