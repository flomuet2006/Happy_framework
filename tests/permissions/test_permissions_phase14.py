import os
import tempfile
import time
import unittest
from unittest.mock import patch

import happy_permissions as p


class PermissionPolicyPhase14Tests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.patch = patch.object(p, "_store_path", return_value=os.path.join(self.tmp.name, "permissions.json"))
        self.patch.start()
        p.enregistrer_outils_connus({"ajouter_note", "supprimer_note", "lire_notes"})

    def tearDown(self):
        self.patch.stop()
        self.tmp.cleanup()

    def test_owner_confirmation_required_to_change_policy(self):
        self.assertFalse(p.configurer_permission("agent", "ajouter_note", "write", actor_role="agent", owner_confirmed=True))
        self.assertFalse(p.configurer_permission("agent", "ajouter_note", "write", actor_role="owner", owner_confirmed=False))

    def test_agent_denied_by_default_and_explicit_grant(self):
        self.assertFalse(p.evaluate_tool("ajouter_note", role="agent").allowed)
        self.assertTrue(p.configurer_permission("agent", "ajouter_note", "write", actor_role="owner", owner_confirmed=True))
        self.assertTrue(p.evaluate_tool("ajouter_note", role="agent").allowed)

    def test_guest_and_remote_cannot_receive_write_grants(self):
        self.assertFalse(p.configurer_permission("guest", "ajouter_note", "write", actor_role="owner", owner_confirmed=True))
        self.assertFalse(p.configurer_permission("remote", "ajouter_note", "action", actor_role="owner", owner_confirmed=True))

    def test_remote_allowlist_keeps_existing_note_workflow(self):
        decision = p.evaluate_tool("ajouter_note", remote=True, remote_allowlist={"ajouter_note"})
        self.assertTrue(decision.allowed)

    def test_deny_overrides_existing_grant(self):
        p.configurer_permission("agent", "ajouter_note", "write", actor_role="owner", owner_confirmed=True)
        p.configurer_permission("agent", "ajouter_note", "deny", actor_role="owner", owner_confirmed=True)
        self.assertFalse(p.evaluate_tool("ajouter_note", role="agent").allowed)

    def test_temporary_grant_expires(self):
        self.assertTrue(p.accorder_temporaire("agent", "ajouter_note", 1, actor_role="owner", owner_confirmed=True))
        self.assertTrue(p.evaluate_tool("ajouter_note", role="agent").allowed)
        with patch.object(p.time, "time", return_value=time.time() + 2):
            self.assertFalse(p.evaluate_tool("ajouter_note", role="agent").allowed)

    def test_revocation_is_immediate(self):
        p.configurer_permission("agent", "ajouter_note", "write", actor_role="owner", owner_confirmed=True)
        self.assertTrue(p.evaluate_tool("ajouter_note", role="agent").allowed)
        self.assertTrue(p.revoquer_permission("agent", "ajouter_note", actor_role="owner", owner_confirmed=True))
        self.assertFalse(p.evaluate_tool("ajouter_note", role="agent").allowed)

    def test_unknown_and_critical_never_granted_to_agent(self):
        self.assertFalse(p.configurer_permission("agent", "outil_inconnu", "write", actor_role="owner", owner_confirmed=True))
        self.assertFalse(p.configurer_permission("agent", "supprimer_note", "write", actor_role="owner", owner_confirmed=True))


if __name__ == "__main__":
    unittest.main()
