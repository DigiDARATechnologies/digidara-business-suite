import hashlib
import hmac
import json
import unittest
from datetime import datetime
import test_whatsapp_signup as fixtures
from extensions import db
from models import Campaign, CampaignRecipient, Integration, MessageLog

class MetaStatusRelayTests(unittest.TestCase):
    setUp = fixtures.WhatsAppSignupTests.setUp
    tearDown = fixtures.WhatsAppSignupTests.tearDown
    def seed(self):
        db.session.add(Integration(name="WhatsApp",type="whatsapp",tenant_id=1,is_active=True,config={"api_key":"fake","waba_id":"123","sender_number":"456"}))
        campaign=Campaign(name="test",tenant_id=1,status="completed")
        db.session.add(campaign);db.session.flush()
        recipient=CampaignRecipient(campaign_id=campaign.id,tenant_id=1,normalized_phone="919999999999",provider_message_id="wamid.test",status="accepted",accepted_at=datetime.utcnow())
        db.session.add(recipient);db.session.commit()
        return recipient
    def send(self,status="delivered",phone="456",waba="123",signature=True):
        payload={"entry":[{"id":waba,"changes":[{"field":"messages","value":{"metadata":{"phone_number_id":phone},"messages":[{"id":"ignored","from":"919999999999","text":{"body":"STOP"}}],"statuses":[{"id":"wamid.test","status":status,"timestamp":"1792828800","errors":[{"code":131049,"title":"Meta declined delivery"}]}]}}]}]}
        raw=json.dumps(payload).encode();headers={"Content-Type":"application/json"}
        if signature:headers["X-Hub-Signature-256"]="sha256="+hmac.new(b"private-app-secret",raw,hashlib.sha256).hexdigest()
        return self.client.post("/api/campaigns/meta-status-events",data=raw,headers=headers)
    def test_signed_delivery_is_scoped_and_duplicate_safe(self):
        r=self.seed();self.assertEqual(self.send().get_json()["processed"],1)
        self.assertEqual(r.status,"delivered");self.assertIsNotNone(r.delivered_at)
        self.assertEqual(self.send().get_json()["processed"],0);self.assertEqual(r.reply_count,0)
    def test_wrong_account_phone_or_signature_cannot_update(self):
        r=self.seed();self.assertEqual(self.send(signature=False).status_code,403)
        self.assertEqual(self.send(phone="999").get_json()["processed"],0)
        self.assertEqual(self.send(waba="999").get_json()["processed"],0)
        self.assertEqual(r.status,"accepted")
    def test_provider_failure_reason_is_recorded(self):
        r=self.seed();self.assertEqual(self.send(status="failed").status_code,200)
        self.assertEqual(r.status,"failed");self.assertEqual(r.error_code,"131049")
        self.assertEqual(r.error_message,"Meta declined delivery")
    def test_signed_status_updates_customer_communication_without_campaign(self):
        db.session.add(Integration(name="WhatsApp",type="whatsapp",tenant_id=1,is_active=True,config={"api_key":"fake","waba_id":"123","sender_number":"456"}))
        log=MessageLog(tenant_id=1,recipient_type="customer",recipient_id=10,recipient_name="Customer",channel="WhatsApp",message_body="Update",status="accepted",provider_status="accepted",provider_message_id="wamid.test")
        db.session.add(log);db.session.commit()
        response=self.send(status="delivered")
        self.assertEqual(response.status_code,200);self.assertEqual(response.get_json()["processed"],1)
        self.assertEqual(log.status,"delivered");self.assertEqual(log.provider_status,"delivered")
        response=self.send(status="failed")
        self.assertEqual(response.status_code,200);self.assertEqual(response.get_json()["processed"],1)
        self.assertEqual(log.status,"failed");self.assertEqual(log.error_message,"Meta error 131049: Meta declined delivery")
