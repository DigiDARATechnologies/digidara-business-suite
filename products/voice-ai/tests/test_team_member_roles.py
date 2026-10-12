"""Tests for POST /admin/users accepting a role_code, closing the gap where
every invited team member was hardcoded to role_code='admin' regardless of
the schema's own 'agent' default -- there was previously no way to create a
limited-permission teammate at all."""

import unittest
from unittest.mock import MagicMock, patch

from app.api.auth import TeamMemberInput, create_admin


class TeamMemberRoleTests(unittest.TestCase):
    def _create(self, db, **kwargs):
        payload = {"full_name": "New Person", "email": "new@example.com", "password": "long-password-1"}
        payload.update(kwargs)
        with patch("app.api.auth.hash_password", return_value="hash"), \
             patch("app.services.plan_service.check_seat_available"):
            return create_admin(
                TeamMemberInput(**payload), admin={"id": 7, "tenant_id": 42}, db=db,
            )

    def test_defaults_to_agent_role_when_omitted(self):
        db = MagicMock()
        db.cursor.return_value.lastrowid = 5
        self._create(db)
        insert_call = db.cursor.return_value.execute.call_args_list[0]
        self.assertEqual("agent", insert_call.args[1][4])

    def test_can_explicitly_create_another_admin(self):
        db = MagicMock()
        db.cursor.return_value.lastrowid = 6
        result = self._create(db, role_code="admin")
        insert_call = db.cursor.return_value.execute.call_args_list[0]
        self.assertEqual("admin", insert_call.args[1][4])
        self.assertEqual("Administrator created", result["message"])

    def test_agent_creation_message_differs_from_admin(self):
        db = MagicMock()
        db.cursor.return_value.lastrowid = 7
        result = self._create(db, role_code="agent")
        self.assertEqual("Team member created", result["message"])

    def test_invalid_role_code_is_rejected_by_validation(self):
        with self.assertRaises(Exception):
            TeamMemberInput(full_name="X", email="x@example.com", password="long-password-1", role_code="superuser")

    def test_creates_a_matching_tenant_membership_row(self):
        db = MagicMock()
        db.cursor.return_value.lastrowid = 8
        self._create(db, role_code="agent")
        membership_call = db.cursor.return_value.execute.call_args_list[1]
        self.assertIn("INSERT INTO tenant_memberships", membership_call.args[0])
        self.assertEqual((8, 42, "agent"), membership_call.args[1])

    def test_audit_log_records_the_assigned_role(self):
        db = MagicMock()
        db.cursor.return_value.lastrowid = 8
        self._create(db, role_code="agent")
        audit_call = db.cursor.return_value.execute.call_args_list[2]
        self.assertIn("team_member_created", audit_call.args[0])
        self.assertIn('"role_code": "agent"', audit_call.args[1][3])


if __name__ == "__main__":
    unittest.main()
