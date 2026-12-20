import json
import os
import tempfile
import unittest
from unittest.mock import patch

import happy_permissions as policy
import happy_guardian as guardian


class PermissionTests(unittest.TestCase):
    def test_read_allowed_owner(self):
        d = policy.evaluate_tool("lire_notes")
        self.assertTrue(d.allowed)
        self.assertEqual(d.risk, "read")

    def test_remote_requires_allowlist(self):
        self.assertFalse(policy.evaluate_tool("ouvrir_fichier", remote=True,
                                               remote_allowlist={"lire_notes"}).allowed)
        self.assertTrue(policy.evaluate_tool("lire_notes", remote=True,
                                              remote_allowlist={"lire_notes"}).allowed)

    def test_guest_read_only(self):
        self.assertTrue(policy.evaluate_tool("lire_notes", guest=True).allowed)
        self.assertFalse(policy.evaluate_tool("ajouter_note", guest=True).allowed)

    def test_unknown_denied(self):
        self.assertFalse(policy.evaluate_tool("outil_inconnu", known=False).allowed)

    def test_critical_requires_confirmation(self):
        d = policy.evaluate_tool("supprimer_note")
        self.assertTrue(d.allowed)
        self.assertTrue(d.requires_confirmation)


class GuardianTests(unittest.TestCase):
    def test_audit_does_not_store_argument_values(self):
        with tempfile.TemporaryDirectory() as td:
            with patch.object(guardian, "_log_path", return_value=os.path.join(td, "audit.jsonl")):
                guardian.controler_outil("lire_notes", arguments={"token": "SECRET_VALUE"})
                with open(os.path.join(td, "audit.jsonl"), encoding="utf-8") as f:
                    raw = f.read()
                self.assertIn('"token"', raw)
                self.assertNotIn("SECRET_VALUE", raw)

    def test_mcp_requires_explicit_approval(self):
        self.assertFalse(guardian.autoriser_mcp("write", approved=False, server="test"))
        self.assertTrue(guardian.autoriser_mcp("write", approved=True, server="test"))

    def test_result_duration_is_bounded(self):
        with tempfile.TemporaryDirectory() as td:
            with patch.object(guardian, "_log_path", return_value=os.path.join(td, "audit.jsonl")):
                guardian.enregistrer_resultat("calculer", ok=True, duration_ms=10**12)
                with open(os.path.join(td, "audit.jsonl"), encoding="utf-8") as f:
                    event = json.loads(f.read())
                self.assertEqual(event["duration_ms"], 86_400_000)


if __name__ == "__main__":
    unittest.main()
