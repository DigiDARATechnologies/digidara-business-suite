"""Platform super-admin account, all-users and all-payments views.

Runs the real endpoint/service functions; SQL runs on in-memory SQLite.
"""

import json
import sqlite3
import unittest
from datetime import datetime
from unittest.mock import MagicMock, patch

from fastapi import HTTPException

from app.api import auth as auth_api
from app.api import platform_admin
from app import manage_platform_admin
from app.services import permissions_service, workspace_service
from app.services.auth_service import WorkspaceRequiredError, verify_password

SUPER = {"id": 900, "tenant_id": 1, "role_code": "platform_admin"}
DIGIDARA_ADMIN = {"id": 1, "tenant_id": 42, "role_code": "admin"}
CUSTOMER_ADMIN = {"id": 2, "tenant_id": 7, "role_code": "admin"}
AGENT_ON_PLATFORM = {"id": 3, "tenant_id": 42, "role_code": "agent"}


class _Cursor:
    def __init__(self, connection):
        self._cursor = connection.cursor()
        self.rowcount = -1

    def execute(self, sql, params=()):
        sql = sql.replace("%s", "?").replace("UTC_TIMESTAMP()", "CURRENT_TIMESTAMP")
        self._cursor.execute(sql, params)
        self.rowcount = self._cursor.rowcount

    def _dict(self, row):
        return None if row is None else {c[0]: v for c, v in zip(self._cursor.description, row)}

    def fetchall(self):
        return [self._dict(r) for r in self._cursor.fetchall()]

    def fetchone(self):
        return self._dict(self._cursor.fetchone())


class Sqlite:
    def __init__(self):
        self.connection = sqlite3.connect(":memory:")
        self.connection.executescript(
            """CREATE TABLE tenants (id INTEGER PRIMARY KEY, name TEXT, slug TEXT, status TEXT DEFAULT 'active',
                   subscription_status TEXT DEFAULT 'trialing');
               CREATE TABLE app_users (id INTEGER PRIMARY KEY, tenant_id INT, email TEXT, password_hash TEXT,
                   full_name TEXT, role_code TEXT DEFAULT 'agent', is_active INT DEFAULT 1, mfa_enabled INT DEFAULT 0,
                   failed_login_attempts INT DEFAULT 0, locked_until TEXT, last_login_at TEXT,
                   password_changed_at TEXT, created_at TEXT DEFAULT CURRENT_TIMESTAMP);
               CREATE TABLE payment_page_payments (id INTEGER PRIMARY KEY, razorpay_payment_id TEXT, product TEXT,
                   amount_paise INT, email TEXT, phone TEXT, status TEXT, tenant_id INT, paid_until TEXT,
                   applied_at TEXT, created_at TEXT);
               CREATE TABLE minute_topups (id INTEGER PRIMARY KEY, tenant_id INT, minutes INT, amount_paise INT,
                   status TEXT, source TEXT, razorpay_order_id TEXT, paid_at TEXT, created_at TEXT);
               CREATE TABLE plans (code TEXT, price_inr_paise INT);
               CREATE TABLE subscriptions (id INTEGER PRIMARY KEY, tenant_id INT, plan_code TEXT,
                   razorpay_subscription_id TEXT, status TEXT, current_period_end TEXT, created_at TEXT);
               CREATE TABLE number_slots (id INTEGER PRIMARY KEY, tenant_id INT, source TEXT, status TEXT,
                   razorpay_subscription_id TEXT, paid_until TEXT, created_at TEXT);
               INSERT INTO tenants (id, name, slug) VALUES (1, 'DigiDara Technologies', 'digidara'),
                   (7, 'Acme Academy', 'acme');"""
        )

    def cursor(self):
        return _Cursor(self.connection)

    def commit(self):
        self.connection.commit()

    def close(self):
        pass


class AccessTests(unittest.TestCase):
    def test_who_is_a_platform_admin(self):
        self.assertTrue(platform_admin.is_platform_admin(SUPER))
        self.assertTrue(platform_admin.is_platform_admin(DIGIDARA_ADMIN))
        self.assertFalse(platform_admin.is_platform_admin(CUSTOMER_ADMIN))
        self.assertFalse(platform_admin.is_platform_admin(AGENT_ON_PLATFORM))

    def test_everyone_else_gets_404(self):
        for user in (CUSTOMER_ADMIN, AGENT_ON_PLATFORM):
            with self.subTest(user=user):
                with self.assertRaises(HTTPException) as raised:
                    platform_admin.current_platform_admin(user)
                self.assertEqual(404, raised.exception.status_code)
        self.assertIs(SUPER, platform_admin.current_platform_admin(SUPER))

    def test_access_flags_the_platform_only_account(self):
        self.assertEqual({"allowed": True, "platform_only": True}, platform_admin.access(SUPER))
        self.assertEqual({"allowed": True, "platform_only": False}, platform_admin.access(DIGIDARA_ADMIN))
        self.assertEqual({"allowed": False, "platform_only": False}, platform_admin.access(CUSTOMER_ADMIN))

    def test_super_admin_cannot_open_any_workspace_screen(self):
        with patch.object(auth_api, "_authenticated_user", return_value=dict(SUPER)):
            for dependency in (auth_api.current_admin, auth_api.current_user):
                with self.subTest(dependency=dependency.__name__):
                    with self.assertRaises(HTTPException) as raised:
                        dependency("Bearer x", db=MagicMock())
                    self.assertEqual(403, raised.exception.status_code)
        self.assertFalse(permissions_service.allowed(MagicMock(), SUPER, "customers", "view"))


class AllUsersTests(unittest.TestCase):
    def setUp(self):
        self.db = Sqlite()
        self.db.connection.executescript(
            f"""INSERT INTO app_users (id, tenant_id, email, password_hash, full_name, role_code, last_login_at, locked_until)
                VALUES (1, 7, 'owner@acme.in', 'pbkdf2_sha256$SECRET-HASH', 'Owner', 'admin', '{datetime.utcnow():%Y-%m-%d %H:%M:%S}', NULL),
                       (2, 7, 'agent@acme.in', 'pbkdf2_sha256$SECRET-HASH', 'Agent', 'agent', NULL, '2999-01-01 00:00:00');"""
        )

    def test_lists_every_user_with_workspace_and_never_a_password_hash(self):
        result = platform_admin.list_users(SUPER, db=self.db)
        self.assertNotIn("SECRET-HASH", json.dumps(result))
        self.assertTrue(all("password_hash" not in u for u in result["users"]))
        by_email = {u["email"]: u for u in result["users"]}
        self.assertEqual("Acme Academy", by_email["owner@acme.in"]["tenant_name"])
        self.assertTrue(by_email["agent@acme.in"]["is_locked"])
        self.assertEqual(
            {"users": 2, "active": 2, "admins": 1, "agents": 1, "logged_in_30_days": 1, "locked": 1},
            result["summary"],
        )


class AllPaymentsTests(unittest.TestCase):
    def setUp(self):
        self.db = Sqlite()
        this_month = datetime.utcnow().strftime("%Y-%m-05 10:00:00")
        self.db.connection.executescript(
            f"""INSERT INTO payment_page_payments (id, razorpay_payment_id, product, amount_paise, email, phone, status, tenant_id, created_at)
                VALUES (1, 'pay_A', 'growth', 499900, 'owner@acme.in', '+91900', 'applied', 7, '{this_month}'),
                       (2, 'pay_B', 'starter', 199900, 'stranger@x.in', NULL, 'unmatched', NULL, '2026-01-02 09:00:00');
                INSERT INTO minute_topups (id, tenant_id, minutes, amount_paise, status, source, razorpay_order_id, paid_at, created_at)
                VALUES (1, 7, 500, 75000, 'paid', 'razorpay', 'order_1', '{this_month}', '{this_month}'),
                       (2, 7, 100, 15000, 'pending', 'razorpay', 'order_2', NULL, '{this_month}');
                INSERT INTO plans VALUES ('growth', 499900);
                INSERT INTO subscriptions (id, tenant_id, plan_code, razorpay_subscription_id, status, created_at)
                VALUES (1, 7, 'growth', 'sub_1', 'active', '{this_month}');
                INSERT INTO number_slots (id, tenant_id, source, status, created_at) VALUES (1, 7, 'manual', 'active', '{this_month}');"""
        )

    def test_one_list_of_every_payment_with_honest_totals(self):
        with patch("app.services.plan_service.phone_number_price_paise", return_value=29900):
            result = platform_admin.list_payments(SUPER, db=self.db)
        types = sorted(p["type"] for p in result["payments"])
        self.assertEqual(
            ["minute_topup", "minute_topup", "number_slot", "payment_page", "payment_page", "plan_subscription"], types
        )
        unmatched = next(p for p in result["payments"] if p["reference"] == "pay_B")
        self.assertIsNone(unmatched["tenant_name"])
        subscription = next(p for p in result["payments"] if p["type"] == "plan_subscription")
        self.assertTrue(subscription["amount_is_list_price"])
        self.assertEqual("Acme Academy", subscription["tenant_name"])
        # Received = captured Payment Page payments + paid top-ups; list prices and pending top-ups excluded.
        self.assertEqual(499900 + 199900 + 75000, result["summary"]["received_all_time_paise"])
        self.assertEqual(499900 + 75000, result["summary"]["received_this_month_paise"])
        self.assertEqual(1, result["summary"]["unmatched_payments"])
        self.assertEqual(1, result["summary"]["active_subscriptions"])
        self.assertEqual(1, result["summary"]["active_number_slots"])


class ManagePlatformAdminTests(unittest.TestCase):
    def setUp(self):
        self.db = Sqlite()

    def user(self, email):
        cursor = self.db.cursor()
        cursor.execute("SELECT * FROM app_users WHERE email=%s", (email,))
        return cursor.fetchone()

    def test_creates_the_account_with_a_hashed_password(self):
        with patch.dict("os.environ", {"PLATFORM_ADMIN_TENANT_IDS": "42"}):
            result = manage_platform_admin.upsert_platform_admin(self.db, "AdminAdmin@DigidaraAdmin.com", "a-long-password!")
        self.assertEqual("created", result)
        row = self.user("adminadmin@digidaraadmin.com")
        self.assertEqual("platform_admin", row["role_code"])
        self.assertEqual(1, row["tenant_id"], "workspace 42 does not exist here, so it falls back to workspace 1")
        self.assertNotEqual("a-long-password!", row["password_hash"])
        self.assertTrue(verify_password("a-long-password!", row["password_hash"]))

    def test_running_again_sets_a_new_password_and_unlocks(self):
        manage_platform_admin.upsert_platform_admin(self.db, "boss@digidaraadmin.com", "first-password-1")
        self.db.connection.execute(
            "UPDATE app_users SET failed_login_attempts=5, locked_until='2999-01-01', is_active=0 WHERE email='boss@digidaraadmin.com'"
        )
        self.assertEqual("updated", manage_platform_admin.upsert_platform_admin(self.db, "boss@digidaraadmin.com", "second-password-2"))
        row = self.user("boss@digidaraadmin.com")
        self.assertTrue(verify_password("second-password-2", row["password_hash"]))
        self.assertEqual((0, None, 1), (row["failed_login_attempts"], row["locked_until"], row["is_active"]))
        self.assertIsNotNone(row["password_changed_at"], "old sessions must be signed out")

    def test_never_takes_over_a_workspace_user(self):
        self.db.connection.execute(
            "INSERT INTO app_users (tenant_id, email, password_hash, full_name, role_code) VALUES (7,'owner@acme.in','h','O','admin')"
        )
        with self.assertRaises(manage_platform_admin.SetupError):
            manage_platform_admin.upsert_platform_admin(self.db, "owner@acme.in", "a-long-password!")
        self.assertEqual("admin", self.user("owner@acme.in")["role_code"])

    def test_rejects_a_short_password(self):
        with self.assertRaises(manage_platform_admin.SetupError):
            manage_platform_admin.upsert_platform_admin(self.db, "boss@digidaraadmin.com", "short")
        self.assertIsNone(self.user("boss@digidaraadmin.com"))

    def test_reports_the_workspace_id_to_sign_in_with(self):
        manage_platform_admin.upsert_platform_admin(self.db, "Boss@DigidaraAdmin.com", "a-long-password!")
        self.assertEqual("digidara", manage_platform_admin.workspace_id_for(self.db, "boss@digidaraadmin.com"))
        self.assertIsNone(manage_platform_admin.workspace_id_for(self.db, "nobody@x.in"))

    def test_disable(self):
        manage_platform_admin.upsert_platform_admin(self.db, "boss@digidaraadmin.com", "a-long-password!")
        self.assertTrue(manage_platform_admin.disable_platform_admin(self.db, "boss@digidaraadmin.com"))
        self.assertEqual(0, self.user("boss@digidaraadmin.com")["is_active"])


class SignInRestrictionTests(unittest.TestCase):
    def test_google_sign_in_is_refused_for_the_super_admin(self):
        db = MagicMock()
        db.cursor.return_value.fetchone.return_value = {
            "id": 900, "tenant_id": 1, "email": "boss@digidaraadmin.com", "full_name": "P", "role_code": "platform_admin",
            "is_active": 1, "workspace_slug": "digidara", "tenant_name": "DigiDara", "matching_accounts": 1,
        }
        with self.assertRaises(WorkspaceRequiredError):
            workspace_service.find_or_create_user_via_google(db, email="boss@digidaraadmin.com", full_name="P")

    def test_forgot_password_never_finds_the_super_admin(self):
        from app.services import password_reset_service

        db = MagicMock()
        db.cursor.return_value.fetchall.return_value = []
        self.assertEqual(0, password_reset_service.request_reset(db, "boss@digidaraadmin.com"))
        sql = db.cursor.return_value.execute.call_args_list[0].args[0]
        self.assertIn("role_code<>'platform_admin'", sql)


if __name__ == "__main__":
    unittest.main()
