import hashlib
import hmac
import json
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch
from flask import Flask
from werkzeug.exceptions import Conflict, BadGateway, NotFound
from services.shared_whatsapp_service import shared_inbox


class SharedWhatsAppTests(unittest.TestCase):
    def setUp(self):
        self.app=Flask(__name__)
        self.app.config.update(CRM_INTEGRATION_API_KEY="key",CRM_INTEGRATION_SIGNING_SECRET="secret")
        self.context=self.app.app_context();self.context.push()
        self.mapping=patch("services.shared_whatsapp_service.TenantSyncSource")
        self.model=self.mapping.start()
        self.model.query.filter_by.return_value.first.return_value=SimpleNamespace(source_tenant_id="linked-only")
        self.tid=patch("services.shared_whatsapp_service.current_tenant_id",return_value=59);self.tid.start()
        self.user=patch("services.shared_whatsapp_service.current_user",return_value={});self.user.start()
        self.permission=patch("services.shared_whatsapp_service.has_permission",return_value=True);self.permission.start()
        self.creds=patch("services.shared_whatsapp_service.whatsapp_credentials",return_value=("token","111","waba"));self.creds.start()

    def tearDown(self):
        patch.stopall();self.context.pop()

    @patch("services.shared_whatsapp_service.requests.post")
    def test_mapping_and_number_are_server_resolved_and_request_signed(self,post):
        post.return_value=Mock(status_code=200)
        post.return_value.json.return_value={"source":"automation","items":[],"total":0}
        shared_inbox()
        self.model.query.filter_by.assert_called_once_with(crm_tenant_id=59,source_system="chatbot")
        args=post.call_args.kwargs
        self.assertEqual(json.loads(args["data"])["tenant_id"],"linked-only")
        self.assertEqual(json.loads(args["data"])["phone_number_id"],"111")
        stamp=args["headers"]["X-CRM-Timestamp"]
        expected=hmac.new(b'secret',b'whatsapp-inbox.v1\n'+stamp.encode()+b'.'+args["data"],hashlib.sha256).hexdigest()
        self.assertEqual(args["headers"]["X-CRM-Signature"],expected)
        self.assertFalse(args["allow_redirects"])

    @patch("services.shared_whatsapp_service.requests.post")
    def test_unlinked_never_requests_remote_data(self,post):
        self.model.query.filter_by.return_value.first.return_value=None
        self.assertIsNone(shared_inbox());post.assert_not_called()

    @patch("services.shared_whatsapp_service.requests.post")
    def test_staff_cannot_read_unassigned_contacts(self,post):
        with patch("services.shared_whatsapp_service.has_permission",return_value=False), \
             patch("routes.communication.scoped_customers") as customers, \
             patch("routes.communication.scoped_leads") as leads:
            customers.return_value.with_entities.return_value.all.return_value=[("9999999999",)]
            leads.return_value.with_entities.return_value.all.return_value=[]
            with self.assertRaises(NotFound):shared_inbox(phone="918888888888")
            post.assert_not_called()

    @patch("services.shared_whatsapp_service.requests.post")
    def test_staff_list_is_filtered_by_crm_ownership(self,post):
        with patch("services.shared_whatsapp_service.has_permission",return_value=False), \
             patch("routes.communication.scoped_customers") as customers, \
             patch("routes.communication.scoped_leads") as leads:
            customers.return_value.with_entities.return_value.all.return_value=[("9999999999",)]
            leads.return_value.with_entities.return_value.all.return_value=[]
            post.return_value=Mock(status_code=200)
            post.return_value.json.return_value={"source":"automation","items":[{"phone":"919999999999"},{"phone":"918888888888"}],"total":2}
            result=shared_inbox()
            self.assertEqual(result["items"],[{"phone":"919999999999"}])
            self.assertEqual(result["total"],1)

    @patch("services.shared_whatsapp_service.requests.post")
    def test_number_mismatch_is_not_empty_success_or_legacy_fallback(self,post):
        post.return_value=Mock(status_code=409)
        with self.assertRaises(Conflict):shared_inbox()

    @patch("services.shared_whatsapp_service.requests.post")
    def test_remote_redirect_and_invalid_data_fail_closed(self,post):
        post.return_value=Mock(status_code=302)
        with self.assertRaises(BadGateway):shared_inbox()
        post.return_value=Mock(status_code=200)
        post.return_value.json.return_value={"source":"wrong"}
        with self.assertRaises(BadGateway):shared_inbox()
