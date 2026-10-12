"""Settings > Permissions: admin always allowed, agent configurable, defaults = old access."""
import unittest
from unittest.mock import MagicMock

from fastapi import HTTPException

from app.api.auth import require_permission
from app.services import permissions_service as perms

ADMIN = {"id": 1, "tenant_id": 42, "role_code": "admin"}
AGENT = {"id": 2, "tenant_id": 42, "role_code": "agent"}


def _db(overrides=()):
    db = MagicMock()
    db.cursor.return_value.fetchall.return_value = [
        {"page_key": page, "action": action, "allowed": allowed} for page, action, allowed in overrides
    ]
    return db


class DefaultsTests(unittest.TestCase):
    def test_agent_defaults_match_the_access_agents_had_before(self):
        grid = perms.matrix(_db(), 42, "agent")
        for page in ("customers", "campaigns"):
            self.assertEqual(grid[page], {"view": True, "create": True, "update": True, "delete": True})
        self.assertTrue(all(grid["calls"].values()))
        self.assertTrue(all(grid["bulk_calling"].values()))
        self.assertTrue(grid["leads"]["view"])
        # Admin-only before -> off by default for agents.
        for page in ("dashboard", "analytics", "knowledge_base", "playground"):
            self.assertFalse(any(grid[page].values()), page)

    def test_admin_always_has_everything(self):
        grid = perms.matrix(_db([("customers", "delete", False)]), 42, "admin")
        self.assertTrue(all(all(actions.values()) for actions in grid.values()))
        self.assertTrue(perms.allowed(_db(), ADMIN, "analytics", "view"))

    def test_overrides_apply_and_hiding_a_page_turns_off_its_actions(self):
        db = _db([("customers", "delete", False), ("analytics", "view", True), ("campaigns", "view", False)])
        grid = perms.matrix(db, 42, "agent")
        self.assertFalse(grid["customers"]["delete"])
        self.assertTrue(grid["customers"]["update"])
        self.assertTrue(grid["analytics"]["view"])
        self.assertFalse(any(grid["campaigns"].values()))

    def test_unknown_roles_and_actions_are_denied(self):
        self.assertFalse(perms.allowed(_db(), {"tenant_id": 42, "role_code": "viewer"}, "customers", "view"))
        self.assertFalse(perms.allowed(_db(), AGENT, "customers", "explode"))


class SaveTests(unittest.TestCase):
    def test_only_differences_from_defaults_are_stored(self):
        db = _db()
        grid = perms.matrix(_db(), 42, "agent")
        grid["customers"]["delete"] = False
        grid["analytics"]["view"] = True
        perms.save_agent_matrix(db, 42, grid)
        inserts = [c.args[1] for c in db.cursor.return_value.execute.call_args_list if "INSERT" in c.args[0]]
        self.assertEqual(sorted(inserts), [(42, "analytics", "view", 1), (42, "customers", "delete", 0)])

    def test_unchecking_view_switches_the_whole_page_off(self):
        db = _db()
        grid = perms.matrix(_db(), 42, "agent")
        grid["campaigns"]["view"] = False
        perms.save_agent_matrix(db, 42, grid)
        stored = {c.args[1][1:3]: c.args[1][3] for c in db.cursor.return_value.execute.call_args_list if "INSERT" in c.args[0]}
        self.assertEqual({k: v for k, v in stored.items() if k[0] == "campaigns"},
                         {("campaigns", "view"): 0, ("campaigns", "create"): 0, ("campaigns", "update"): 0, ("campaigns", "delete"): 0})


class DependencyTests(unittest.TestCase):
    def test_agent_without_permission_gets_403_with_a_clear_message(self):
        check = require_permission(("analytics", "view"))
        with self.assertRaises(HTTPException) as ctx:
            check(user=AGENT, db=_db())
        self.assertEqual(ctx.exception.status_code, 403)
        self.assertIn("Settings > Permissions", ctx.exception.detail)

    def test_any_listed_permission_is_enough(self):
        check = require_permission(("analytics", "view"), ("customers", "view"))
        self.assertEqual(check(user=AGENT, db=_db()), AGENT)

    def test_admin_passes_without_reading_overrides(self):
        db = _db()
        self.assertEqual(require_permission(("playground", "use"))(user=ADMIN, db=db), ADMIN)
        db.cursor.assert_not_called()

    def test_granted_admin_area_lets_the_agent_in(self):
        self.assertEqual(require_permission(("playground", "use"))(user=AGENT, db=_db([("playground", "use", True)])), AGENT)


if __name__ == "__main__":
    unittest.main()
