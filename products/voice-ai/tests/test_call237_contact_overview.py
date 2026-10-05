"""Real call 237 (2026-10-05): a Tamil caller asked for the office address,
the transcript was garbled, the per-turn lookup missed, and the always-on
overview had no contact details -- the reply was "I don't have the exact
office address". Contact details must always be in the overview."""

import unittest
from unittest.mock import patch

from app.livekit_agent import memory_kb as kb


class ContactAlwaysInOverviewTests(unittest.TestCase):
    def test_digidara_tamil_overview_has_address_and_phone(self):
        core = kb.get_core_facts("ta", tenant_id=kb.DIGIDARA_TENANT_ID)
        self.assertIn("620002", core)
        self.assertIn("95004 06945", core)

    def test_digidara_english_overview_has_address(self):
        core = kb.get_core_facts("en", tenant_id=kb.DIGIDARA_TENANT_ID)
        self.assertIn("620002", core)

    def test_other_tenant_contact_collection_comes_first(self):
        tenant = 9202
        corpus = [
            kb.Document(f"doc{i}__0", f"Topic {i} " + "detail " * 60, f"topic{i}", {})
            for i in range(6)
        ] + [kb.Document("our_contact__0", "Call 044 1234 5678, 12 Mount Road, Chennai.", "contact", {})]
        kb.invalidate_tenant_index(tenant)
        try:
            with patch.object(kb, "_build_corpus", return_value=corpus):
                core = kb.get_core_facts("en", tenant_id=tenant)
        finally:
            kb.invalidate_tenant_index(tenant)
        self.assertIn("Mount Road", core.splitlines()[1])


if __name__ == "__main__":
    unittest.main()
