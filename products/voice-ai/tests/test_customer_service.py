"""Tests for the shared customer column-list constant.

get_customer_by_id, get_customer_by_email, and get_all_customers each used
to hand-write the same 10-column SELECT list -- a schema change to
customers would have needed updating all three by hand, with a real chance
of missing one (see TECHNICAL_DEBT.md). These tests pin the queries to the
shared _CUSTOMER_COLUMNS constant so the three stay in sync."""

import unittest
from unittest.mock import MagicMock

from app.services import customer_service


class SharedCustomerColumnsTests(unittest.TestCase):
    def test_get_customer_by_id_uses_the_shared_column_list(self):
        db = MagicMock()
        db.cursor.return_value.fetchone.return_value = None
        customer_service.get_customer_by_id(db, 5, 42)
        sql = db.cursor.return_value.execute.call_args.args[0]
        self.assertIn(f"SELECT {customer_service._CUSTOMER_COLUMNS} FROM customers", sql)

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
