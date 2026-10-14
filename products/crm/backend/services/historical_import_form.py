"""Opt-in historical form provisioning. Never alters the current default form."""
from copy import deepcopy
from services.lead_customization_service import fresh_config


def with_historical_import_form(configuration):
    result = deepcopy(configuration)
    forms = result.setdefault("forms", [])
    if any(f.get("key") == "historical_import" for f in forms):
        return result
    form = deepcopy(fresh_config()["forms"][0])
    form.update(key="historical_import", name="Historical imported enquiry", is_default=False,
                description="Imported Chatbot/WhatsApp history. Course details may be incomplete.")
    form["fields"].append({"key":"cf_historical_course", "label":"Course Name", "type":"text",
                           "visible":True, "required":False})
    form["fields"].append({"key":"cf_historical_internship", "label":"Internship Name", "type":"text",
                           "visible":True, "required":False})
    forms.append(form)
    return result
