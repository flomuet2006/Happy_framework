"""Tests ciblés du stockage sécurisé des clés de la passerelle."""
import json
import os
import tempfile
import unittest
from unittest import mock

import happy_passerelle as hp


class FauxKeyring:
    def __init__(self):
        self.data = {}

    def set_password(self, service, user, password):
        self.data[(service, user)] = password

    def get_password(self, service, user):
        return self.data.get((service, user))

    def delete_password(self, service, user):
        self.data.pop((service, user), None)


class TestCoffreSecurise(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.tmp.name, "coffre.dat")
        self.addCleanup(self.tmp.cleanup)
        self.path_patch = mock.patch.object(hp, "_fichier_coffre", return_value=self.path)
        self.path_patch.start()
        self.addCleanup(self.path_patch.stop)

    def lire_json(self):
        with open(self.path, encoding="utf-8") as fh:
            return json.load(fh)

    def test_refuse_stockage_si_aucun_coffre_disponible(self):
        with mock.patch.object(hp.os, "name", "posix"):
            with mock.patch.object(hp, "_keyring_backend_securise", return_value=None):
                with self.assertRaises(hp.CoffreIndisponible):
                    hp.coffre_ecrire("groq", "SECRET-TEST-123")
        self.assertFalse(os.path.exists(self.path))

    def test_ancienne_entree_base64_non_lue(self):
        with open(self.path, "w", encoding="utf-8") as fh:
            json.dump({"groq": {"t": "clair", "v": "U0VDUkVU"}}, fh)
        self.assertEqual(hp.coffre_lire("groq"), "")

    def test_stockage_et_lecture_via_trousseau(self):
        faux = FauxKeyring()
        with mock.patch.object(hp.os, "name", "posix"):
            with mock.patch.object(hp, "_keyring_backend_securise", return_value=(faux, object())):
                hp.coffre_ecrire("groq", "SECRET-TEST-456")
                self.assertEqual(hp.coffre_lire("groq"), "SECRET-TEST-456")
        contenu = self.lire_json()
        self.assertEqual(contenu["groq"], {"t": "keyring"})
        self.assertNotIn("SECRET-TEST-456", json.dumps(contenu))

    def test_migration_ancienne_cle_vers_trousseau(self):
        faux = FauxKeyring()
        with open(self.path, "w", encoding="utf-8") as fh:
            json.dump({"groq": {"t": "clair", "v": "U0VDUkVULU1JR1JBVEVE"}}, fh)
        with mock.patch.object(hp.os, "name", "posix"):
            with mock.patch.object(hp, "_keyring_backend_securise", return_value=(faux, object())):
                self.assertEqual(hp.coffre_migrer_anciennes_entrees(), 1)
                self.assertEqual(hp.coffre_lire("groq"), "SECRET-MIGRATED")
        contenu = self.lire_json()
        self.assertEqual(contenu["groq"], {"t": "keyring"})

    def test_echec_dpapi_ne_declenche_pas_de_repli(self):
        with mock.patch.object(hp.os, "name", "nt"):
            with mock.patch.object(hp, "_dpapi", side_effect=OSError("DPAPI indisponible")):
                with self.assertRaises(OSError):
                    hp.coffre_ecrire("groq", "SECRET-TEST-789")
        self.assertFalse(os.path.exists(self.path))


if __name__ == "__main__":
    unittest.main()
