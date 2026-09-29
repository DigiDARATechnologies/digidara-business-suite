"""Per-tenant custom customer fields ("Add fields") and the DigiDARA-only course fields."""

import json
import unittest
from unittest.mock import MagicMock, patch

from fastapi import HTTPException

from app.schemas.customer import CustomerCreate, CustomerUpdate
from app.services import customer_fields_service as fields
from app.services import customer_service

DEFS = [
    {"id": 1, "key": "budget", "label": "Budget", "type": "number", "options": []},
    {"id": 2, "key": "visit_date", "label": "Visit date", "type": "date", "options": []},
    {"id": 3, "key": "plan", "label": "Plan", "type": "select", "options": ["Basic", "Pro"]},
    {"id": 4, "key": "notes", "label": "Notes", "type": "text", "options": []},
]


class ValidateValuesTests(unittest.TestCase):
    def test_valid_values_pass_and_blanks_are_dropped(self):
        out = fields.validate_values(DEFS, {"budget": " 1500.50 ", "visit_date": "2026-10-01", "plan": "Pro", "notes": "", "extra": None} if False else
                                     {"budget": " 1500.50 ", "visit_date": "2026-10-01", "plan": "Pro", "notes": ""})
        self.assertEqual({"budget": "1500.50", "visit_date": "2026-10-01", "plan": "Pro"}, out)

    def test_none_means_untouched(self):
        self.assertIsNone(fields.validate_values(DEFS, None))

    def test_bad_values_are_refused(self):
        for values in ({"budget": "abc"}, {"visit_date": "01/10/2026"}, {"plan": "Gold"}, {"nope": "x"}, {"notes": "x" * 256}):
            with self.subTest(values=values):
                with self.assertRaises(fields.CustomFieldError):
                    fields.validate_values(DEFS, values)


class DefinitionTests(unittest.TestCase):
    def _conn(self, existing=()):
        conn = MagicMock()
        cursor = conn.cursor.return_value
        cursor.fetchall.return_value = [
            {"id": i, "field_key": k, "label": k, "field_type": "text", "options": None} for i, k in enumerate(existing, 1)
        ]
        cursor.lastrowid = 9
        return conn, cursor

    def test_key_is_derived_from_the_label(self):
        self.assertEqual("lead_source", fields.make_key("  Lead  Source! "))
        with self.assertRaises(fields.CustomFieldError):
            fields.make_key("!!!")

    def test_create_a_field(self):
        conn, cursor = self._conn()
        created = fields.create_definition(conn, 7, "Lead Source", "select", ["Web", "Referral", "Web"])
        self.assertEqual({"id": 9, "key": "lead_source", "label": "Lead Source", "type": "select", "options": ["Web", "Referral"]}, created)
        sql, params = cursor.execute.call_args.args
        self.assertIn("INSERT INTO customer_field_definitions", sql)
        self.assertEqual(7, params[0])

    def test_rules(self):
        conn, _ = self._conn(["budget"])
        for label, kind, options in (("Budget", "text", None), ("Plan", "select", []), ("X", "boolean", None),
                                     ("", "text", None), ("Name", "text", None), ("Investigated course", "text", None)):
            with self.subTest(label=label, kind=kind):
                with self.assertRaises(fields.CustomFieldError):
                    fields.create_definition(conn, 7, label, kind, options)

    def test_a_dropdown_can_have_many_options_up_to_the_limit(self):
        conn, _ = self._conn()
        many = [f"Option {i}" for i in range(fields.MAX_OPTIONS)]
        self.assertEqual(many, fields.create_definition(conn, 7, "Big list", "select", many)["options"])
        with self.assertRaises(fields.CustomFieldError):
            fields.create_definition(conn, 7, "Too big", "select", many + ["one more"])

    def _update_conn(self, key, kind, options, stored_rows=()):
        """First fetchall = definitions, second = the customers holding a value for the field."""
        conn = MagicMock()
        cursor = conn.cursor.return_value
        definition = {"id": 4, "field_key": key, "label": key.title(), "field_type": kind,
                      "options": json.dumps(options) if options is not None else None}
        cursor.fetchall.side_effect = [[definition], list(stored_rows)]
        return conn, cursor

    def _updates(self, cursor):
        return [c.args for c in cursor.execute.call_args_list if c.args[0].startswith("UPDATE")]

    def test_rename_only_touches_the_definition(self):
        conn, cursor = self._update_conn("plan", "select", ["Basic"])
        out = fields.update_definition(conn, 7, 4, "Pricing plan", ["Basic"])
        self.assertEqual({"id": 4, "key": "plan", "label": "Pricing plan", "type": "select", "options": ["Basic"], "cleared_values": 0}, out)
        updates = self._updates(cursor)
        self.assertEqual(1, len(updates))
        self.assertEqual(("Pricing plan", "select", '["Basic"]', 4, 7), updates[0][1])

    def test_new_options_are_cleaned_and_kept(self):
        conn, cursor = self._update_conn("plan", "select", ["Basic"])
        out = fields.update_definition(conn, 7, 4, "Plan", ["Basic", "Pro", "Pro", " "])
        self.assertEqual(["Basic", "Pro"], out["options"])

    def test_changing_the_type_clears_only_values_that_no_longer_fit(self):
        rows = [{"id": 1, "custom_fields": '{"budget": "12", "notes": "n"}'},
                {"id": 2, "custom_fields": '{"budget": "abc"}'},
                {"id": 3, "custom_fields": '{"budget": "7.5"}'}]
        conn, cursor = self._update_conn("budget", "text", None, rows)
        out = fields.update_definition(conn, 7, 4, "Budget", None, "number")
        self.assertEqual("number", out["type"])
        self.assertEqual(1, out["cleared_values"])
        updates = self._updates(cursor)
        customer_updates = [u for u in updates if u[0].startswith("UPDATE customers")]
        self.assertEqual([(None, 2, 7)], [u[1] for u in customer_updates])
        self.assertTrue(any(u[0].startswith("UPDATE customer_field_definitions") and u[1][1] == "number" for u in updates))

    def test_removed_dropdown_options_clear_their_values(self):
        rows = [{"id": 1, "custom_fields": '{"plan": "Basic"}'}, {"id": 2, "custom_fields": '{"plan": "Gold", "x": "1"}'}]
        conn, cursor = self._update_conn("plan", "select", ["Basic", "Gold"], rows)
        out = fields.update_definition(conn, 7, 4, "Plan", ["Basic"])
        self.assertEqual(1, out["cleared_values"])
        customer_updates = [u for u in self._updates(cursor) if u[0].startswith("UPDATE customers")]
        self.assertEqual([('{"x": "1"}', 2, 7)], [u[1] for u in customer_updates])

    def test_switching_to_a_dropdown_needs_options_and_rules_apply(self):
        conn, _ = self._update_conn("budget", "number", None)
        with self.assertRaises(fields.CustomFieldError):
            fields.update_definition(conn, 7, 4, "Budget", [], "select")
        conn, _ = self._update_conn("budget", "number", None)
        with self.assertRaises(fields.CustomFieldError):
            fields.update_definition(conn, 7, 4, "Budget", None, "blob")
        conn, _ = self._update_conn("budget", "number", None)
        with self.assertRaises(fields.CustomFieldError):
            fields.update_definition(conn, 7, 4, "  ", None)

    def test_update_of_another_tenants_or_missing_field_is_none(self):
        conn = MagicMock()
        conn.cursor.return_value.fetchall.return_value = []
        self.assertIsNone(fields.update_definition(conn, 7, 99, "X", None))

    def test_field_limit(self):
        conn, _ = self._conn([f"f{i}" for i in range(fields.MAX_FIELDS_PER_TENANT)])
        with self.assertRaises(fields.CustomFieldError):
            fields.create_definition(conn, 7, "One more", "text")

    def test_delete_is_scoped_to_the_tenant(self):
        conn, cursor = self._conn()
        cursor.fetchone.return_value = None
        self.assertFalse(fields.delete_definition(conn, 7, 3))
        self.assertEqual((3, 7), cursor.execute.call_args.args[1])


class TenantRulesInServiceTests(unittest.TestCase):
    def _prepared(self, tenant_id, data):
        with patch.object(fields, "list_definitions", return_value=DEFS):
            customer_service._prepare_field_values(MagicMock(), tenant_id, data)
        return data

    def test_other_tenants_lose_the_course_fields(self):
        data = self._prepared(5, {"name": "a", "investigated_course": "AI", "internship_or_course": "x", "course_duration": "3m"})
        self.assertEqual({"name": "a"}, data)

    def test_digidara_keeps_the_course_fields(self):
        data = self._prepared(1, {"investigated_course": "AI", "course_duration": "3m"})
        self.assertEqual({"investigated_course": "AI", "course_duration": "3m"}, data)

    def test_custom_fields_are_validated_then_stored_as_json(self):
        data = self._prepared(5, {"custom_fields": {"budget": "10", "notes": ""}})
        self.assertEqual({"budget": "10"}, json.loads(data["custom_fields"]))
        with self.assertRaises(fields.CustomFieldError):
            self._prepared(5, {"custom_fields": {"budget": "ten"}})

    def test_rows_come_back_with_parsed_custom_fields(self):
        row = customer_service.row_to_dict({"id": 1, "custom_fields": '{"budget": "10"}'})
        self.assertEqual({"budget": "10"}, row["custom_fields"])
        self.assertEqual({}, customer_service.row_to_dict({"id": 1, "custom_fields": None})["custom_fields"])


class SchemaTests(unittest.TestCase):
    def test_language_defaults_to_english_on_create(self):
        """Found on the test server: omitting language inserted NULL into a NOT NULL column (HTTP 400)."""
        base = {"name": "A", "email": "a@example.com", "phone": "9384283226"}
        self.assertEqual("english", CustomerCreate(**base).language)
        self.assertEqual("english", CustomerCreate(**base, language=None).language)
        self.assertEqual("tamil", CustomerCreate(**base, language=" Tamil ").language)

    def test_create_requires_phone_before_reaching_the_database(self):
        from pydantic import ValidationError

        with self.assertRaises(ValidationError):
            CustomerCreate(name="A", email="a@example.com")

    def test_update_leaves_language_alone_when_not_sent(self):
        self.assertNotIn("language", CustomerUpdate(name="x").model_dump(exclude_unset=True))


class FieldRoutesTests(unittest.TestCase):
    def test_a_bad_definition_is_a_422(self):
        from app.api import customer as api
        with self.assertRaises(HTTPException) as raised:
            api.add_customer_field(api.FieldDefinitionIn(label="Name", type="text"), admin={"tenant_id": 5}, db=MagicMock())
        self.assertEqual(422, raised.exception.status_code)

    def test_deleting_a_missing_field_is_a_404(self):
        from app.api import customer as api
        with patch.object(api.customer_fields_service, "delete_definition", return_value=False):
            with self.assertRaises(HTTPException) as raised:
                api.delete_customer_field(3, admin={"tenant_id": 5}, db=MagicMock())
        self.assertEqual(404, raised.exception.status_code)

    def test_updating_a_missing_field_is_a_404(self):
        from app.api import customer as api
        with patch.object(api.customer_fields_service, "update_definition", return_value=None):
            with self.assertRaises(HTTPException) as raised:
                api.update_customer_field(3, api.FieldDefinitionUpdate(label="X"), admin={"tenant_id": 5}, db=MagicMock())
        self.assertEqual(404, raised.exception.status_code)

    def test_field_routes_are_registered_before_the_id_route(self):
        from app.api import customer as api
        paths = [r.path for r in api.router.routes]
        self.assertLess(paths.index("/customers/fields"), paths.index("/customers/{id}"))


if __name__ == "__main__":
    unittest.main()
