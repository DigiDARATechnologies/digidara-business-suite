"""BUG-015 (Voice AI Bugs, Medium): number purchase reused any compliance application and skipped the 080/022 prefix policy.

POST /provisioning/plivo/numbers/buy passed the client's `number` and
`compliance_application_id` straight to Plivo: any application id (another
workspace's, a rejected or still-pending one) could back a purchase, and any
number could be bought, not just the supported 080 / 022 series. Every rule is
now enforced before the subaccount is created or anything is bought (a real,
recurring cost).
"""

import unittest
from unittest.mock import MagicMock, patch

from fastapi import HTTPException

from app.api import provisioning as api
from app.services import plivo_provisioning_service as service

APPROVED = {"status": "accepted", "provisioned_number": None}


def _db(application):
    db = MagicMock()
    cursor = db.cursor.return_value
    cursor.fetchone.return_value = application
    return db, cursor


class NumberPolicyTests(unittest.TestCase):
    def test_supported_series_are_accepted_in_every_spelling(self):
        for number in ("918031452648", "+91 80 3145 2648", "08031452648", "8031452648", "912233445566", "+912233445566"):
            with self.subTest(number=number):
                self.assertEqual(12, len(service.validate_number_policy(number)))

    def test_other_numbers_are_refused(self):
        for number in ("919876543210", "911147000000", "+14155550100", "918131452648", "80314526", "", "abcdef", "9180314526489999"):
            with self.subTest(number=number):
                with self.assertRaises(service.PurchasePolicyError):
                    service.validate_number_policy(number)

    def test_canonical_form(self):
        self.assertEqual("918031452648", service.canonical_indian_number("08031452648"))
        self.assertEqual("918031452648", service.canonical_indian_number("0091 80 3145 2648"))


class PurchaseIsGatedBeforeAnyMoneyIsSpentTests(unittest.TestCase):
    def _provision(self, db, number="918031452648", application="app-1"):
        client = MagicMock()
        with patch.object(service, "_main_account_client", return_value=client), \
             patch.object(service, "_ensure_subaccount", return_value={"auth_id": "SA1", "auth_token": "t"}) as subaccount, \
             patch.object(service.tenant_credentials_service, "get_credential", return_value={"auth_id": "SA1", "auth_token": "t"}), \
             patch.object(service.tenant_credentials_service, "set_credential"):
            try:
                result = service.provision_number(db, 3, number, application)
            except service.PurchasePolicyError as exc:
                return client, subaccount, exc
        return client, subaccount, result

    def test_a_number_outside_080_022_is_refused_and_nothing_is_bought(self):
        db, _ = _db(APPROVED)
        client, subaccount, outcome = self._provision(db, number="919876543210")
        self.assertIsInstance(outcome, service.PurchasePolicyError)
        client.numbers.buy.assert_not_called()
        subaccount.assert_not_called()

    def test_another_workspaces_or_unknown_application_is_refused(self):
        db, cursor = _db(None)  # no row for (tenant 3, that id)
        client, subaccount, outcome = self._provision(db)
        self.assertIn("Unknown compliance application", str(outcome))
        client.numbers.buy.assert_not_called()
        subaccount.assert_not_called()
        sql, params = cursor.execute.call_args.args
        self.assertIn("tenant_id=%s AND plivo_compliance_id=%s", sql)
        self.assertEqual((3, "app-1"), params, "looked up by THIS tenant, never by the id alone")

    def test_an_application_that_is_not_approved_is_refused(self):
        for status in ("pending", "rejected", "", None, "submitted"):
            with self.subTest(status=status):
                db, _ = _db({"status": status, "provisioned_number": None})
                client, _, outcome = self._provision(db)
                self.assertIn("not approved", str(outcome))
                client.numbers.buy.assert_not_called()

    def test_an_application_already_backing_another_number_is_refused(self):
        db, _ = _db({"status": "accepted", "provisioned_number": "918031000000"})
        client, _, outcome = self._provision(db, number="918031452648")
        self.assertIn("already backs another number", str(outcome))
        client.numbers.buy.assert_not_called()

    def test_an_approved_application_buys_the_number(self):
        for status in ("accepted", "approved", "ACCEPTED"):
            with self.subTest(status=status):
                db, _ = _db({"status": status, "provisioned_number": None})
                client, _, outcome = self._provision(db)
                self.assertEqual("918031452648", outcome["number"])
                client.numbers.buy.assert_called_once_with(number="918031452648", compliance_application_id="app-1")

    def test_retrying_the_same_number_on_its_own_application_is_allowed(self):
        db, _ = _db({"status": "accepted", "provisioned_number": "+91 80 3145 2648"})
        client, _, outcome = self._provision(db, number="08031452648")
        self.assertEqual("08031452648", outcome["number"])
        client.numbers.buy.assert_called_once()


class EndpointMappingTests(unittest.TestCase):
    def test_a_policy_refusal_is_a_422_not_a_502(self):
        with patch.object(api.provisioning, "provision_number", side_effect=service.PurchasePolicyError("no")):
            with self.assertRaises(HTTPException) as raised:
                api.buy_number(number="1", compliance_application_id="x", admin={"tenant_id": 1}, db=MagicMock())
        self.assertEqual(422, raised.exception.status_code)

    def test_a_provider_failure_is_still_a_502(self):
        with patch.object(api.provisioning, "provision_number", side_effect=service.ProvisioningError("no balance")):
            with self.assertRaises(HTTPException) as raised:
                api.buy_number(number="1", compliance_application_id="x", admin={"tenant_id": 1}, db=MagicMock())
        self.assertEqual(502, raised.exception.status_code)


if __name__ == "__main__":
    unittest.main()


# Paid number slots are covered in test_plan_limits; these tests exercise the
# provisioning flow itself, so the slot check is stubbed out for the module.
_slot_patch = None


def setUpModule():
    global _slot_patch
    from unittest.mock import patch as _patch
    _slot_patch = _patch("app.services.plan_service.check_phone_number_available", return_value=None)
    _slot_patch.start()


def tearDownModule():
    _slot_patch.stop()
