import os
import unittest
from unittest.mock import Mock, patch
os.environ['DATABASE_URL']='sqlite:///:memory:'
os.environ['DIGIDARA_SKIP_AUTO_APP']='1'
os.environ['SECRET_KEY']='campaign-worker-test-secret-32-bytes'
os.environ['JWT_SECRET_KEY']='campaign-worker-test-jwt-secret-32-bytes'
from app import create_app
from extensions import db
from models import Tenant,CompanySettings,Campaign,CampaignRecipient,Lead,Customer,MessageLog
from services.campaign_service import send_recipient,process_due_campaigns

class CampaignWorkerIsolationTest(unittest.TestCase):
    def setUp(self):
        self.app=create_app();self.app.config.update(TESTING=True,CAMPAIGN_SEND_ENABLED=True,CAMPAIGN_DELAY_MS=0,CAMPAIGN_QUIET_HOURS_START='',CAMPAIGN_QUIET_HOURS_END='',WHATSAPP_ACCESS_TOKEN='legacy-token',WHATSAPP_PHONE_NUMBER_ID='legacy-sender')
        self.ctx=self.app.app_context();self.ctx.push();db.drop_all();db.create_all()
        for tid in (1,2,3):
            db.session.add(Tenant(id=tid,name=str(tid),slug=str(tid)))
        db.session.flush()
        self.recipients=[]
        for tid in (2,3):
            db.session.add(CompanySettings(tenant_id=tid,whatsapp_api_token=f'token-{tid}',whatsapp_phone_number_id=f'sender-{tid}'))
            lead=Lead(tenant_id=tid,name=f'Lead {tid}',phone=f'1202555010{tid}',service='Test',ai_followup_enabled=False)
            campaign=Campaign(tenant_id=tid,name=f'Campaign {tid}',template_name='test',template_language='en',status='queued')
            db.session.add_all([lead,campaign]);db.session.flush()
            rec=CampaignRecipient(tenant_id=tid,campaign_id=campaign.id,lead_id=lead.id,normalized_phone=lead.phone,status='queued',rendered_variables={})
            db.session.add(rec);self.recipients.append(rec)
        db.session.commit()
    def tearDown(self):
        db.session.remove();db.drop_all();self.ctx.pop()
    def fake_response(self,url,**kwargs):
        response=Mock(ok=True,status_code=200,content=b'ok');response.json.return_value={'messages':[{'id':url.split('/')[-2]}]};return response
    @patch('services.whatsapp_service.requests.post')
    def test_global_worker_uses_each_campaign_credentials(self,post):
        post.side_effect=self.fake_response
        result=process_due_campaigns(limit=2)
        self.assertEqual(result['processed'],2)
        self.assertEqual([call.args[0].split('/')[-2] for call in post.call_args_list],['sender-2','sender-3'])
        self.assertEqual([call.kwargs['headers']['Authorization'] for call in post.call_args_list],['Bearer token-2','Bearer token-3'])
        self.assertEqual({row.tenant_id for row in MessageLog.query.all()},{2,3})
    @patch('services.campaign_service.send_whatsapp_template')
    def test_foreign_recipient_lead_and_customer_fail_before_send(self,send):
        a,b=self.recipients
        a.tenant_id=3;db.session.commit();self.assertFalse(send_recipient(a));send.assert_not_called()
        a.tenant_id=2;a.status='queued';a.lead_id=b.lead_id;db.session.commit();db.session.expire_all()
        self.assertFalse(send_recipient(a));send.assert_not_called()
        a.lead_id=None;a.status='queued'
        customer=Customer(tenant_id=3,lead_id=b.lead_id,name='Foreign',phone='12025550103',service='Test')
        db.session.add(customer);db.session.flush();a.customer_id=customer.id;db.session.commit()
        self.assertFalse(send_recipient(a));send.assert_not_called();self.assertEqual(a.error_code,'tenant_mismatch')
    @patch('services.whatsapp_service.requests.post')
    def test_tenant_without_credentials_does_not_use_legacy_account(self,post):
        settings=CompanySettings.query.filter_by(tenant_id=2).one();settings.whatsapp_api_token=None;settings.whatsapp_phone_number_id=None;db.session.commit()
        send_recipient(self.recipients[0]);post.assert_not_called()
        self.assertEqual(self.recipients[0].status,'failed')
    @patch('services.whatsapp_service.requests.post')
    def test_existing_accepted_recipient_is_not_sent_twice(self,post):
        post.side_effect=self.fake_response
        self.assertTrue(send_recipient(self.recipients[0]));self.assertFalse(send_recipient(self.recipients[0]));self.assertEqual(post.call_count,1)
