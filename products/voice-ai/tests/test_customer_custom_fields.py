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

    def test_update_renames_and_replaces_options_but_keeps_key_and_type(self):
        conn = MagicMock()
        cursor = conn.cursor.return_value
        cursor.fetchall.return_value = [{"id": 4, "field_key": "plan", "label": "Plan", "field_type": "select", "options": '["Basic"]'}]
        out = fields.update_definition(conn, 7, 4, "Pricing plan", ["Basic", "Pro", "Pro", " "])
        self.assertEqual({"id": 4, "key": "plan", "label": "Pricing plan", "type": "select", "options": ["Basic", "Pro"]}, out)
        sql, params = cursor.execute.call_args.args
        self.assertIn("UPDATE customer_field_definitions SET label=%s, options=%s WHERE id=%s AND tenant_id=%s", sql)
        self.assertEqual(("Pricing plan", '["Basic", "Pro"]', 4, 7), params)

    def test_update_of_a_non_select_ignores_options_and_rules_apply(self):
        conn = MagicMock()
        cursor = conn.cursor.return_value
        cursor.fetchall.return_value = [{"id": 1, "field_key": "budget", "label": "Budget", "field_type": "number", "options": None}]
        self.assertEqual([], fields.update_definition(conn, 7, 1, "Max budget", ["x"])["options"])
        with self.assertRaises(fields.CustomFieldError):
            fields.update_definition(conn, 7, 1, "  ", None)
        cursor.fetchall.return_value = [{"id": 2, "field_key": "plan", "label": "Plan", "field_type": "select", "options": '["a"]'}]
        with self.assertRaises(fields.CustomFieldError):
            fields.update_definition(conn, 7, 2, "Plan", [])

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
        base = {"name": "A", "email": "a@example.com"}
        self.assertEqual("english", CustomerCreate(**base).language)
        self.assertEqual("english", CustomerCreate(**base, language=None).language)
        self.assertEqual("tamil", CustomerCreate(**base, language=" Tamil ").language)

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
