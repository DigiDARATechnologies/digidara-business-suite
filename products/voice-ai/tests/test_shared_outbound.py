import os
import unittest
from unittest.mock import MagicMock, patch
from app.services import plivo_provisioning_service as provisioning
from app.services import campaign_number_service as numbers
from app.services import tenant_credentials_service as credentials

class SharedOutboundTests(unittest.TestCase):
    def test_only_explicit_active_grant_uses_verified_owner(self):
        db = MagicMock()
        db.cursor.return_value.fetchall.return_value = [{"id": 12}, {"id": 42}]
        owner = {"auth_id": "owner", "auth_token": "secret", "from_number": "+918031727125"}
        with patch.dict(os.environ, {"PLIVO_SHARED_OUTBOUND_GRANTS": "12:42"}), patch.object(provisioning, "get_verified_tenant_calling_credentials", side_effect=lambda d,t: owner if t == 42 else None):
            self.assertEqual(provisioning.get_shared_outbound_credentials(db, 12), owner)
            self.assertIsNone(provisioning.get_shared_outbound_credentials(db, 13))
            db.cursor.return_value.fetchall.return_value = [{"id": 12}]
            self.assertIsNone(provisioning.get_shared_outbound_credentials(db, 12))

    def test_no_chains_or_unverified_source_or_self_grants(self):
        db = MagicMock()
        db.cursor.return_value.fetchall.return_value = [{"id": 12}, {"id": 42}]
        with patch.dict(os.environ, {"PLIVO_SHARED_OUTBOUND_GRANTS": "12:42,42:50"}), patch.object(provisioning, "get_verified_tenant_calling_credentials", return_value=None):
            self.assertIsNone(provisioning.get_shared_outbound_credentials(db, 12))
        with patch.dict(os.environ, {"PLIVO_SHARED_OUTBOUND_GRANTS": "12:12,bad"}):
            self.assertIsNone(provisioning.get_shared_outbound_credentials(db, 12))

    def test_dedicated_number_takes_precedence(self):
        with patch.dict(os.environ, {"PLIVO_SHARED_OUTBOUND_GRANTS": "12:42"}), patch.object(provisioning, "get_verified_tenant_calling_credentials", return_value={"from_number": "own"}):
            self.assertIsNone(provisioning.get_shared_outbound_credentials(MagicMock(), 12))

    def test_number_cannot_be_used_for_inbound_campaign(self):
        available = [{"number": "+918031727125", "outbound": True, "inbound": False}]
        with patch.object(numbers, "list_tenant_numbers", return_value=available):
            self.assertEqual(numbers.validate_campaign_number(None,12,"outbound",available[0]["number"]), available[0]["number"])
            for direction in ("inbound", "both"):
                with self.assertRaisesRegex(ValueError, "outbound calls only"):
                    numbers.validate_campaign_number(None,12,direction,available[0]["number"])

    def test_provider_resolution_uses_grant_without_copying_secrets(self):
        grant = {"auth_id": "owner", "auth_token": "token", "from_number": "+918031727125"}
        with patch.object(provisioning,"get_shared_outbound_credentials",return_value=grant), patch.object(credentials,"set_credential") as write:
            self.assertEqual(credentials.resolve_plivo_credentials(MagicMock(),12),grant)
            write.assert_not_called()

    def test_shared_number_list_is_outbound_only(self):
        db = MagicMock()
        db.cursor.return_value.fetchall.return_value = []
        with patch.object(numbers,"get_verified_tenant_calling_credentials",return_value=None), patch.object(numbers,"get_shared_outbound_credentials",return_value={"from_number":"+918031727125"}), patch.object(numbers.receptionist_service,"list_receptionists",return_value=[]):
            self.assertEqual(numbers.list_tenant_numbers(db,12),[{"number":"+918031727125","inbound":False,"outbound":True}])
