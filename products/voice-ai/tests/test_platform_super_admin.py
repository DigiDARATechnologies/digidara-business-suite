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
               CREATE TABLE subscription_button_checkouts (id INTEGER PRIMARY KEY, tenant_id INT, product TEXT,
                   binding TEXT);
               CREATE TABLE payment_webhook_events (id INTEGER PRIMARY KEY, razorpay_event_id TEXT, event_type TEXT,
                   payload_json TEXT, created_at TEXT);
               CREATE TABLE call_logs (id INTEGER PRIMARY KEY, tenant_id INT, duration INT,
                   estimated_openai_cost_usd REAL, created_at TEXT);
               CREATE TABLE shared_service_usage (id INTEGER PRIMARY KEY, tenant_id INT, service TEXT,
                   estimated_cost_usd REAL, created_at TEXT);
               INSERT INTO tenants (id, name, slug) VALUES (1, 'DigiDara Technologies', 'digidara'),
                   (7, 'Acme Academy', 'acme');"""
        )
        # MySQL functions the platform queries use (GREATEST returns float so "/" is real division, as in MySQL).
        self.connection.create_function("DATE_FORMAT", 2, lambda value, _fmt: str(value)[:7] if value else None)
        self.connection.create_function("CEIL", 1, lambda v: None if v is None else -int(-float(v) // 1))
        self.connection.create_function("GREATEST", 2, lambda a, b: float(max(a, b)))
        self.connection.execute("ALTER TABLE tenants ADD COLUMN current_period_end TEXT")
        self.connection.execute("ALTER TABLE tenants ADD COLUMN created_at TEXT")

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


def razorpay_event(db, event_type, payment, subscription=None, order=None, event_id=None):
    payload = {"payment": {"entity": payment}}
    if subscription:
        payload["subscription"] = {"entity": subscription}
    if order:
        payload["order"] = {"entity": order}
    db.connection.execute(
        "INSERT INTO payment_webhook_events (razorpay_event_id, event_type, payload_json) VALUES (?,?,?)",
        (event_id or f"evt_{payment['id']}_{event_type}", event_type, json.dumps({"event": event_type, "payload": payload})),
    )


class AllPaymentsTests(unittest.TestCase):
    """Received money comes from the signed Razorpay webhooks, not list prices."""

    def setUp(self):
        self.db = Sqlite()
        now = datetime.utcnow()
        self.this_month_unix = int(datetime(now.year, now.month, 2, 10, 0).timestamp())
        self.this_month = datetime(now.year, now.month, 2, 10, 0).strftime("%Y-%m-%d %H:%M:%S")
        self.db.connection.executescript(
            f"""INSERT INTO plans VALUES ('starter', 149900);
                INSERT INTO subscriptions (id, tenant_id, plan_code, razorpay_subscription_id, status, current_period_end, created_at)
                VALUES (1, 7, 'starter', 'sub_PLAN', 'active', '2999-01-01 00:00:00', '{self.this_month}'),
                       (2, 7, 'starter', 'sub_OLD', 'cancelled', NULL, '2026-01-01 00:00:00');
                INSERT INTO number_slots (id, tenant_id, source, status, razorpay_subscription_id, created_at)
                VALUES (6, 7, 'razorpay', 'active', 'sub_SLOT', '{self.this_month}');
                INSERT INTO minute_topups (id, tenant_id, minutes, amount_paise, status, source, razorpay_order_id, paid_at, created_at)
                VALUES (1, 7, 200, 0, 'paid', 'manual', NULL, '{self.this_month}', '{self.this_month}'),
                       (2, 7, 500, 75000, 'paid', 'razorpay', 'order_TOPUP', '{self.this_month}', '{self.this_month}');"""
        )
        plan_payment = {"id": "pay_PLAN", "amount": 149900, "status": "captured", "email": "owner@acme.in",
                        "contact": "+919000000001", "method": "upi", "created_at": self.this_month_unix,
                        "subscription_id": "sub_PLAN", "invoice_id": "inv_1"}
        # Razorpay sends the same charge as payment.captured AND subscription.charged: count it once.
        razorpay_event(self.db, "payment.captured", plan_payment)
        razorpay_event(self.db, "subscription.charged", plan_payment, subscription={"id": "sub_PLAN", "notes": {}})
        razorpay_event(self.db, "subscription.charged",
                       {"id": "pay_SLOT", "amount": 29900, "status": "captured", "created_at": self.this_month_unix},
                       subscription={"id": "sub_SLOT", "notes": {"kind": "phone_number", "tenant_id": "7"}})
        razorpay_event(self.db, "order.paid",
                       {"id": "pay_TOPUP", "amount": 75000, "status": "captured", "order_id": "order_TOPUP",
                        "created_at": self.this_month_unix}, order={"id": "order_TOPUP", "notes": {"kind": "minute_pack"}})
        razorpay_event(self.db, "payment.captured",
                       {"id": "pay_OLD", "amount": 149900, "amount_refunded": 49900, "status": "refunded",
                        "created_at": 1767225600, "notes": {}})  # 2026-01-01, partly refunded, no workspace link
        razorpay_event(self.db, "payment.failed",
                       {"id": "pay_FAIL", "amount": 149900, "status": "failed", "created_at": self.this_month_unix,
                        "notes": {"tenant_id": "7"}})

    def result(self):
        with patch("app.services.plan_service.phone_number_price_paise", return_value=29900):
            return platform_admin.list_payments(SUPER, db=self.db)

    def test_real_charges_are_counted_once_and_matched_to_the_workspace(self):
        result = self.result()
        by_ref = {p["reference"]: p for p in result["payments"]}
        self.assertEqual({"pay_PLAN", "pay_SLOT", "pay_TOPUP", "pay_OLD", "pay_FAIL", None}, set(by_ref))
        self.assertEqual(("plan_subscription", "Acme Academy", 149900), (by_ref["pay_PLAN"]["type"], by_ref["pay_PLAN"]["tenant_name"], by_ref["pay_PLAN"]["amount_paise"]))
        self.assertEqual(("owner@acme.in", "+919000000001", "upi"), (by_ref["pay_PLAN"]["email"], by_ref["pay_PLAN"]["phone"], by_ref["pay_PLAN"]["method"]))
        self.assertEqual(("number_slot", "Acme Academy"), (by_ref["pay_SLOT"]["type"], by_ref["pay_SLOT"]["tenant_name"]))
        self.assertEqual(("minute_topup", "Acme Academy"), (by_ref["pay_TOPUP"]["type"], by_ref["pay_TOPUP"]["tenant_name"]))
        self.assertIsNone(by_ref["pay_OLD"]["tenant_id"])
        self.assertFalse(by_ref["pay_FAIL"]["counts_as_received"])
        manual = by_ref[None]
        self.assertEqual(("manual_credit", False), (manual["type"], manual["counts_as_received"]))
        self.assertEqual(5, len(result["payments"]) - 1, "razorpay top-up listed once, not again from minute_topups")

    def test_totals_use_amounts_actually_charged_net_of_refunds(self):
        summary = self.result()["summary"]
        self.assertEqual(149900 + 29900 + 75000, summary["received_this_month_paise"])
        self.assertEqual(149900 + 29900 + 75000 + (149900 - 49900), summary["received_all_time_paise"])
        self.assertEqual(49900, summary["refunded_paise"])
        self.assertEqual(4, summary["payments_received"])
        self.assertEqual(1, summary["failed_payments"])
        self.assertEqual(1, summary["unmatched_payments"])
        self.assertEqual(1, summary["active_subscriptions"])
        self.assertEqual(1, summary["active_number_slots"])
        self.assertEqual(149900 + 29900, summary["monthly_recurring_paise"])

    def test_recurring_records_carry_list_prices_separately(self):
        recurring = {r["reference"]: r for r in self.result()["recurring"]}
        self.assertEqual(149900, recurring["sub_PLAN"]["list_price_paise"])
        self.assertEqual(29900, recurring["sub_SLOT"]["list_price_paise"])
        self.assertEqual("cancelled", recurring["sub_OLD"]["status"])

    def test_dashboard_overview(self):
        self.db.connection.executescript(
            f"""UPDATE tenants SET subscription_status='active', created_at='{self.this_month}' WHERE id=7;
                INSERT INTO tenants (id, name, slug, subscription_status, created_at) VALUES (9, 'New Co', 'newco', 'pending_approval', '{self.this_month}');
                INSERT INTO tenants (id, name, slug, subscription_status, current_period_end, created_at) VALUES (10, 'Old Trial', 'old', 'trialing', '2020-01-01 00:00:00', '2025-01-01 00:00:00');
                INSERT INTO app_users (tenant_id, email, full_name, role_code) VALUES (7, 'a@acme.in', 'A', 'admin'), (1, 'boss@x.in', 'P', 'platform_admin');
                INSERT INTO call_logs (tenant_id, duration, estimated_openai_cost_usd, created_at) VALUES (7, 61, 0.5, '{self.this_month}'), (7, 30, 0.5, '{self.this_month}');"""
        )
        with patch("app.services.plan_service.phone_number_price_paise", return_value=29900):
            result = platform_admin.dashboard(SUPER, db=self.db)
        self.assertEqual(4, result["workspaces"]["total"])
        self.assertEqual(1, result["workspaces"]["paid"])
        self.assertEqual(1, result["workspaces"]["pending_approval"])
        self.assertEqual(1, result["workspaces"]["trials_ended"])
        self.assertEqual(1, result["users"]["total"], "the platform admin account is not counted as a user")
        self.assertEqual({"calls": 2, "minutes": 3, "ai_cost_inr": 85.0}, result["this_month"])
        self.assertEqual(12, len(result["monthly"]))
        self.assertEqual((149900 + 29900 + 75000) / 100, result["monthly"][-1]["revenue_inr"])
        self.assertEqual(["New Co"], [w["name"] for w in result["pending_workspaces"]])
        self.assertEqual(4, len(result["recent_payments"]), "every captured payment, newest first")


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
