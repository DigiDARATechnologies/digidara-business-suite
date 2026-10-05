"""Campaigns say whether they are for inbound, outbound or both calls, and
which of the tenant's own numbers they use. DigiDARA's receptionist had been
answering with an outbound follow-up script until it was re-pointed by hand;
an inbound/both campaign now links that number's receptionist itself."""

import unittest
from unittest.mock import MagicMock, patch

from app.schemas.campaign import CampaignCreate
from app.services import campaign_number_service as numbers
from app.services import campaign_service

TENANT = 7
OWN = [
    {"number": "+918031727125", "inbound": True, "outbound": True},
    {"number": "+914400000000", "inbound": True, "outbound": False},
]


class ValidateCampaignNumberTests(unittest.TestCase):
    def setUp(self):
        self._p = patch.object(numbers, "list_tenant_numbers", return_value=OWN)
        self._p.start()

    def tearDown(self):
        self._p.stop()

    def test_outbound_without_number_uses_the_default(self):
        self.assertIsNone(numbers.validate_campaign_number(MagicMock(), TENANT, "outbound", None))

    def test_inbound_requires_a_number(self):
        with self.assertRaises(numbers.CampaignNumberError):
            numbers.validate_campaign_number(MagicMock(), TENANT, "inbound", "")

    def test_number_must_belong_to_the_tenant(self):
        with self.assertRaises(numbers.CampaignNumberError):
            numbers.validate_campaign_number(MagicMock(), TENANT, "inbound", "+919999999999")

    def test_inbound_only_number_cannot_dial_out(self):
        with self.assertRaises(numbers.CampaignNumberError):
            numbers.validate_campaign_number(MagicMock(), TENANT, "both", "+914400000000")
        self.assertEqual(
            numbers.validate_campaign_number(MagicMock(), TENANT, "inbound", "04400000000".replace("0", "91", 1)),
            "+914400000000",
        )

    def test_number_formats_are_normalised(self):
        self.assertEqual(
            numbers.validate_campaign_number(MagicMock(), TENANT, "both", "080 3172 7125"),
            "+918031727125",
        )


class LinkInboundNumberTests(unittest.TestCase):
    def test_existing_receptionist_is_pointed_at_the_campaign(self):
        db = MagicMock()
        with patch.object(numbers.receptionist_service, "list_receptionists",
                          return_value=[{"id": 3, "phone_number": "+918031727125"}]):
            rid = numbers.link_inbound_number(db, TENANT, 22, "+918031727125")
        self.assertEqual(rid, 3)
        sql, params = db.cursor.return_value.execute.call_args.args
        self.assertIn("UPDATE receptionists SET campaign_id", sql)
        self.assertEqual(params, (22, 3, TENANT))

    def test_number_without_receptionist_gets_one(self):
        db = MagicMock()
        db.cursor.return_value.fetchone.return_value = {"name": "Acme"}
        with patch.object(numbers.receptionist_service, "list_receptionists", return_value=[]), \
             patch.object(numbers.receptionist_service, "create_receptionist", return_value={"id": 9}) as create:
            rid = numbers.link_inbound_number(db, TENANT, 22, "+918031727125")
        self.assertEqual(rid, 9)
        data = create.call_args.args[2]
        self.assertEqual(data["campaign_id"], 22)
        self.assertEqual(data["business_name"], "Acme")


class CampaignServiceDirectionTests(unittest.TestCase):
    def _create(self, direction, number):
        db = MagicMock()
        db.cursor.return_value.lastrowid = 22
        with patch.object(numbers, "list_tenant_numbers", return_value=OWN), \
             patch.object(numbers, "link_inbound_number") as link, \
             patch.object(campaign_service, "get_campaign_by_id", return_value={"id": 22}), \
             patch.object(campaign_service.campaign_qa_service, "schedule_qa_bank"):
            campaign_service.create_campaign(db, TENANT, CampaignCreate(
                campaign_name="Inbound", objective="Answer callers", ai_prompt="Be helpful",
                call_direction=direction, phone_number=number,
            ))
        insert = next(c.args for c in db.cursor.return_value.execute.call_args_list if "INSERT" in c.args[0])
        return insert, link

    def test_inbound_campaign_links_its_number(self):
        insert, link = self._create("inbound", "+918031727125")
        self.assertEqual(insert[1][-2:], ("inbound", "+918031727125"))
        link.assert_called_once_with(unittest.mock.ANY, TENANT, 22, "+918031727125")

    def test_outbound_campaign_does_not_touch_receptionists(self):
        insert, link = self._create("outbound", None)
        self.assertEqual(insert[1][-2:], ("outbound", None))
        link.assert_not_called()

    def test_campaign_answering_a_number_cannot_be_deleted(self):
        with patch.object(campaign_service, "get_campaign_by_id", return_value={"id": 22}), \
             patch.object(numbers, "receptionists_using_campaign", return_value=[{"id": 1}]):
            with self.assertRaises(numbers.CampaignNumberError):
                campaign_service.delete_campaign(MagicMock(), 22, TENANT)


class OutboundGuardTests(unittest.TestCase):
    def test_inbound_only_campaign_never_dials_out(self):
        from app.services import telephony_service
        db = MagicMock()
        db.cursor.return_value.fetchone.return_value = {"call_direction": "inbound"}
        with patch.object(telephony_service, "has_owned_call_context", return_value=True), \
             patch.object(telephony_service, "get_telephony_provider") as provider:
            result = telephony_service.start_outbound_call(db, TENANT, 1, "+919876543210", 22)
        self.assertEqual(result["status"], "inbound_only_campaign")
        provider.assert_not_called()


if __name__ == "__main__":
    unittest.main()
