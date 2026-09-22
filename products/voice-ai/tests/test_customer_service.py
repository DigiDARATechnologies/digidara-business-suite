"""Tests for the shared customer column-list constant.

get_customer_by_id, get_customer_by_email, and get_all_customers each used
to hand-write the same 10-column SELECT list -- a schema change to
customers would have needed updating all three by hand, with a real chance
of missing one (see TECHNICAL_DEBT.md). These tests pin the queries to the
shared _CUSTOMER_COLUMNS constant so the three stay in sync."""

import unittest
from unittest.mock import MagicMock, patch

from fastapi import HTTPException

from app.api import customer as customer_api
from app.schemas.customer import CustomerCreate, CustomerResponse
from app.services import customer_service


class SharedCustomerColumnsTests(unittest.TestCase):
    def test_get_customer_by_id_uses_the_shared_column_list(self):
        db = MagicMock()
        db.cursor.return_value.fetchone.return_value = None
        customer_service.get_customer_by_id(db, 5, 42)
        sql = db.cursor.return_value.execute.call_args.args[0]
        self.assertIn(f"SELECT {customer_service._CUSTOMER_COLUMNS} FROM customers", sql)


class CustomerPhoneValidationTests(unittest.TestCase):
    def test_cm_email_typo_is_rejected_without_correction(self):
        with self.assertRaises(ValueError):
            CustomerCreate(name="Asha", email="asha@example.cm", phone="9384283226")

    def test_email_domain_suffix_with_digits_is_rejected_without_correction(self):
        with self.assertRaises(ValueError):
            CustomerCreate(name="Asha", email="asha@example.c0d", phone="9384283226")

    def test_response_allows_legacy_invalid_email_to_keep_customer_lists_readable(self):
        customer = CustomerResponse(
            id=49, name="Legacy customer", email="legacy@example.c0d",
            phone="9874561230", created_at="2026-09-22 23:22:16",
        )
        self.assertEqual(customer.email, "legacy@example.c0d")

    def test_equivalent_indian_phone_formats_normalize_to_one_value(self):
        for phone in ("9384283226", "09384283226", "+91 93842 83226", "91-93842-83226", "9384283226.0"):
            customer = CustomerCreate(name="Asha", email="asha@example.com", phone=phone)
            self.assertEqual(customer.phone, "9384283226")

    def test_phone_with_letters_is_rejected(self):
        with self.assertRaises(ValueError):
            CustomerCreate(name="Asha", email="asha@example.com", phone="932abc")

    def test_phone_lookup_normalizes_legacy_stored_formats(self):
        db = MagicMock()
        db.cursor.return_value.fetchone.return_value = {"id": 47, "phone": "09384283226", "tenant_id": 21}
        customer = customer_service.get_customer_by_normalized_phone(db, "+91 93842 83226", 21)
        self.assertEqual(customer["id"], 47)
        sql, values = db.cursor.return_value.execute.call_args.args
        self.assertIn("REGEXP_REPLACE(phone", sql)
        self.assertEqual(values, (21, "9384283226"))

    def test_create_route_rejects_a_phone_match_in_another_format(self):
        db = MagicMock()
        payload = CustomerCreate(name="New Asha", email="new-asha@example.com", phone="09384283226")
        with patch.object(customer_service, "get_customer_by_email", return_value=None), \
             patch.object(customer_service, "get_customer_by_normalized_phone", return_value={"id": 45}):
            with self.assertRaises(HTTPException) as raised:
                customer_api.create_customer(payload, admin={"tenant_id": 21}, db=db)
        self.assertEqual(raised.exception.status_code, 400)
        self.assertEqual(raised.exception.detail, "A customer with this phone number already exists.")

    def test_get_customer_by_email_uses_the_shared_column_list(self):
        db = MagicMock()
        db.cursor.return_value.fetchone.return_value = None
        customer_service.get_customer_by_email(db, "a@example.com", 42)
        sql = db.cursor.return_value.execute.call_args.args[0]
        self.assertIn(f"SELECT {customer_service._CUSTOMER_COLUMNS} FROM customers", sql)

    def test_get_all_customers_uses_the_shared_column_list(self):
        db = MagicMock()
        db.cursor.return_value.fetchall.return_value = []
        customer_service.get_all_customers(db, 42)
        sql = db.cursor.return_value.execute.call_args.args[0]
        self.assertIn(f"SELECT {customer_service._CUSTOMER_COLUMNS} FROM customers", sql)


if __name__ == "__main__":
    unittest.main()
