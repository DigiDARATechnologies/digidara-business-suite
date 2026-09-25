"""BUG-011 (Voice AI Bugs, High, Compliance): do-not-call hash was format-dependent.

An opt-out on one customer row (`09384283226`) did not stop a call placed
against another row / sheet row / CRM request for the same number written
another way (`9384283226`, `+91 93842 83226`, `919384283226`), because the
suppression list was keyed on a hash of raw digits with no normalisation on
either side. These tests run the real functions on a real SQL database.
"""

import hashlib
import sqlite3
import unittest

from app.services import suppression_service as sup
from app.services import telephony_service

SPELLINGS = [
    "09384283226",
    "9384283226",
    "+91 93842 83226",
    "+919384283226",
    "919384283226",
    "0091 9384283226",
    "(+91) 93842-83226",
    " 93842 83226 ",
]


class _Cursor:
    def __init__(self, connection):
        self._cursor = connection.cursor()

    def execute(self, sql, params=()):
        self._cursor.execute(sql.replace("%s", "?"), params)

    def fetchone(self):
        row = self._cursor.fetchone()
        return None if row is None else {c[0]: v for c, v in zip(self._cursor.description, row)}


class _Db:
    def __init__(self):
        self.connection = sqlite3.connect(":memory:")
        self.connection.executescript(
            """CREATE TABLE customers (id INTEGER PRIMARY KEY, tenant_id INT, phone TEXT,
                   do_not_call INT DEFAULT 0, is_active INT DEFAULT 1);
               CREATE TABLE suppression_list (tenant_id INT, phone_hash TEXT, reason TEXT, source TEXT,
                   UNIQUE (tenant_id, phone_hash));"""
        )

    def cursor(self):
        return _Cursor(self.connection)

    def add_customer(self, customer_id, tenant_id, phone):
        self.connection.execute("INSERT INTO customers (id, tenant_id, phone) VALUES (?,?,?)", (customer_id, tenant_id, phone))

    def opt_out(self, tenant_id, stored_hash):
        self.connection.execute("INSERT INTO suppression_list VALUES (?,?,?,?)", (tenant_id, stored_hash, "customer_opt_out", "test"))


class CanonicalFormTests(unittest.TestCase):
    def test_every_spelling_of_one_number_has_the_same_key(self):
        keys = {sup.suppression_hash(spelling) for spelling in SPELLINGS}
        self.assertEqual(1, len(keys))
        self.assertEqual({"919384283226"}, {sup.canonical_digits(s) for s in SPELLINGS})

    def test_a_different_number_has_a_different_key(self):
        self.assertNotEqual(sup.suppression_hash("9384283226"), sup.suppression_hash("9384283227"))

    def test_non_indian_numbers_keep_their_digits(self):
        self.assertEqual("14155550100", sup.canonical_digits("+1 (415) 555-0100"))

    def test_empty_input_has_no_variants(self):
        self.assertEqual(set(), sup.phone_variants(""))
        self.assertEqual(set(), sup.phone_variants(None))

    def test_the_lookup_covers_every_legacy_raw_spelling(self):
        wanted = {hashlib.sha256(v.encode()).hexdigest() for v in ("09384283226", "9384283226", "919384283226")}
        self.assertTrue(wanted <= set(sup.suppression_hashes("+91 93842 83226")))


class DoNotCallEnforcementTests(unittest.TestCase):
    def setUp(self):
        self.db = _Db()
        # the ticket's scenario: two rows for one person, one number, two spellings
        self.db.add_customer(1, 7, "09384283226")
        self.db.add_customer(2, 7, "9384283226")
        self.db.add_customer(3, 7, "9000000000")  # someone else
        self.db.add_customer(4, 8, "9384283226")  # another tenant, same number

    def test_the_ticket_scenario_opt_out_on_row_a_blocks_row_b(self):
        # what the realtime opt-out writes now: the canonical hash of row A's phone
        self.db.opt_out(7, sup.suppression_hash("09384283226"))
        self.assertTrue(telephony_service.is_suppressed(self.db, 2, 7), "row B (other spelling) must be blocked")
        self.assertTrue(telephony_service.is_suppressed(self.db, 1, 7))

    def test_every_dial_path_spelling_is_blocked(self):
        self.db.opt_out(7, sup.suppression_hash("09384283226"))
        for spelling in SPELLINGS:
            with self.subTest(spelling=spelling):
                self.assertTrue(telephony_service.is_suppressed(self.db, 3, 7, phone_number=spelling))

    def test_opt_outs_already_stored_under_a_raw_spelling_still_work(self):
        # what the OLD code wrote: sha256 of the raw digits as stored on the row
        for old_key in ("09384283226", "9384283226", "919384283226"):
            with self.subTest(stored_as=old_key):
                self.db.connection.execute("DELETE FROM suppression_list")
                self.db.opt_out(7, hashlib.sha256(old_key.encode()).hexdigest())
                self.assertTrue(telephony_service.is_suppressed(self.db, 1, 7))
                self.assertTrue(telephony_service.is_suppressed(self.db, 2, 7))
                self.assertTrue(telephony_service.is_suppressed(self.db, 3, 7, phone_number="+91 93842 83226"))

    def test_an_opt_out_never_blocks_other_numbers_or_other_tenants(self):
        self.db.opt_out(7, sup.suppression_hash("09384283226"))
        self.assertFalse(telephony_service.is_suppressed(self.db, 3, 7), "a different person")
        self.assertFalse(telephony_service.is_suppressed(self.db, 4, 8), "same number, another tenant's list")

    def test_the_per_customer_flag_still_blocks(self):
        self.db.connection.execute("UPDATE customers SET do_not_call=1 WHERE id=3")
        self.assertTrue(telephony_service.is_suppressed(self.db, 3, 7))

    def test_nothing_suppressed_means_the_call_is_allowed(self):
        self.assertFalse(telephony_service.is_suppressed(self.db, 1, 7))
        self.assertFalse(telephony_service.is_suppressed(self.db, 2, 7, phone_number="+91 93842 83226"))


class RealtimeOptOutWritesTheCanonicalKeyTests(unittest.TestCase):
    """The three opt-out blocks in openai_realtime.py must use the shared helper."""

    def test_no_block_still_hashes_raw_digits(self):
        import pathlib

        source = pathlib.Path("app/api/openai_realtime.py").read_text(encoding="utf-8")
        self.assertNotIn('hashlib.sha256(phone.encode("utf-8")).hexdigest()', source)
        self.assertEqual(3, source.count("suppression_service.suppression_hash(phone)"))


if __name__ == "__main__":
    unittest.main()
