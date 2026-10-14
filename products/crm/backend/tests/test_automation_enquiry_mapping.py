import unittest
from routes.integrations import automation_custom_values
from services.historical_import_form import with_historical_import_form
from services.lead_customization_service import fresh_config


class AutomationEnquiryMappingTests(unittest.TestCase):
    def form(self):
        return {"fields": [{"key":"cf_course", "label":"Course Name", "type":"select", "required":True,
                            "options":[{"key":"python", "label":"Python", "active":True},
                                       {"key":"retired", "label":"Old", "active":False}]}]}

    def test_maps_native_course_to_tenant_option(self):
        self.assertEqual({"cf_course":"python"}, automation_custom_values({"course_name":" PYTHON "},self.form(),{}))

    def test_never_guesses_missing_retired_or_unknown_choice(self):
        for value in [None,"", "Other", "Old"]:
            self.assertEqual({},automation_custom_values({"course_name":value},self.form(),{}))

    def test_explicit_custom_answer_wins_and_input_is_unchanged(self):
        supplied={"cf_course":"explicit"}
        self.assertEqual(supplied,automation_custom_values({"course_name":"Python"},self.form(),supplied))
        self.assertEqual({"cf_course":"explicit"},supplied)

    def test_ambiguous_option_label_not_selected(self):
        form=self.form();form["fields"][0]["options"].append({"key":"python2","label":"Python"})
        self.assertEqual({},automation_custom_values({"course_name":"Python"},form,{}))

    def test_historical_form_is_optional_idempotent_and_preserves_default(self):
        config=fresh_config()
        original=config["forms"][0].copy()
        updated=with_historical_import_form(config)
        self.assertEqual(len(config["forms"]),1)
        self.assertEqual(updated["forms"][0],original)
        form=updated["forms"][-1]
        self.assertFalse(form["is_default"])
        self.assertFalse(next(f for f in form["fields"] if f["key"]=="cf_historical_course")["required"])
        self.assertEqual(updated,with_historical_import_form(updated))
