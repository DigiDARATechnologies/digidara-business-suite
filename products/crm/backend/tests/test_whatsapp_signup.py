import os
os.environ['DATABASE_URL']='sqlite:///:memory:'
os.environ['DIGIDARA_SKIP_AUTO_APP']='1'
os.environ['SECRET_KEY']='test-whatsapp-signup-secret-key-over-32-bytes'
os.environ['JWT_SECRET_KEY']='test-whatsapp-signup-jwt-key-over-32-bytes'
import hashlib
import hmac
import json
import unittest
from datetime import datetime, timedelta
from unittest.mock import patch, Mock
from flask_jwt_extended import create_access_token
from app import create_app
from extensions import db
from models import Tenant, User, CompanySettings, Integration, OAuthLoginTransaction, WhatsAppConnection
from services.integration_service import integration_config
from services import meta_signup_service as meta

class WhatsAppSignupTests(unittest.TestCase):
    def setUp(self):
        self.app=create_app()
        self.app.config.update(TESTING=True, CRM_META_SIGNUP_ENABLED=True, CRM_META_APP_ID='698441159664391',
            CRM_META_CONFIG_ID='1109732815045379', CRM_META_APP_SECRET='private-app-secret',
            CRM_META_WEBHOOK_VERIFY_TOKEN='private-verification-token', CRM_META_PUBLIC_URL='https://crm.example.com', CRM_AGENCY_ID=None)
        self.context=self.app.app_context();self.context.push()
        db.drop_all();db.create_all()
        db.session.add_all([Tenant(id=1,name='A',slug='a',status='active'),Tenant(id=2,name='B',slug='b',status='active')]);db.session.flush()
        self.admin=User(name='A',email='a@example.com',role='admin',tenant_id=1,is_active=True)
        self.other=User(name='B',email='b@example.com',role='admin',tenant_id=2,is_active=True)
        self.admin.set_password('Test@12345');self.other.set_password('Test@12345')
        db.session.add_all([self.admin,self.other]);db.session.commit()
        self.headers={'Authorization':'Bearer '+create_access_token(identity=str(self.admin.id))}
        self.other_headers={'Authorization':'Bearer '+create_access_token(identity=str(self.other.id))}
        self.client=self.app.test_client()
    def tearDown(self):
        db.session.remove();db.drop_all();self.context.pop()
    def session(self,headers=None):
        r=self.client.post('/api/settings/whatsapp/signup-session',headers=headers or self.headers)
        self.assertEqual(r.status_code,200,r.get_json())
        self.assertNotIn('private-',r.get_data(as_text=True))
        self.assertEqual(r.headers['Cache-Control'],'no-store')
        return r.get_json()['session']
    def body(self,state):return {'session':state,'code':'one-time-code','waba_id':'1234','phone_number_id':'5678'}
    def connect(self,body,headers=None):return self.client.post('/api/settings/whatsapp/connect',json=body,headers=headers or self.headers)
    def test_success_stores_only_encrypted_token_and_number_in_own_workspace(self):
        state=self.session()
        with patch.object(meta,'exchange_and_validate',return_value=('private-customer-token',{'display_phone_number':'+919876543210','verified_name':'Business'})),patch.object(meta,'subscribe_and_register',return_value='123456') as subscribe:
            r=self.connect(self.body(state))
        self.assertEqual(r.status_code,200,r.get_json())
        self.assertTrue(r.get_json()['whatsapp']['configured'])
        self.assertNotIn('private-customer-token',r.get_data(as_text=True))
        raw=Integration.query.filter_by(tenant_id=1,type='whatsapp').one().config
        self.assertNotIn('api_key',raw);self.assertIn('encrypted_api_key',raw)
        self.assertNotIn('private-customer-token',json.dumps(raw))
        self.assertEqual(integration_config('whatsapp',tenant_id=1)['api_key'],'private-customer-token')
        self.assertEqual(integration_config('whatsapp',tenant_id=2),{})
        self.assertFalse(CompanySettings.query.filter_by(tenant_id=1).one().whatsapp_api_token)
        self.assertFalse(subscribe.call_args.kwargs['reconnect'])
        self.assertEqual(self.connect(self.body(state)).status_code,409)
    def test_session_is_bound_to_user_workspace_and_expiry(self):
        state=self.session()
        with patch.object(meta,'exchange_and_validate') as exchange:
            self.assertEqual(self.connect(self.body(state),self.other_headers).status_code,409)
            transaction=OAuthLoginTransaction.query.filter_by(provider='whatsapp').one()
            transaction.expires_at=datetime.utcnow()-timedelta(seconds=1);db.session.commit()
            self.assertEqual(self.connect(self.body(state)).status_code,409)
            exchange.assert_not_called()
    def test_meta_failure_does_not_replace_existing_manual_connection(self):
        db.session.add(Integration(tenant_id=1,name='WhatsApp',type='whatsapp',config={'api_key':'old-token','sender_number':'old-number'}));db.session.commit()
        with patch.object(meta,'exchange_and_validate',side_effect=meta.SignupError('Meta unavailable',502)):
            r=self.connect(self.body(self.session()))
        self.assertEqual(r.status_code,502)
        self.assertEqual(integration_config('whatsapp')['api_key'],'old-token')
        self.assertEqual(WhatsAppConnection.query.count(),0)
    def test_other_workspace_manual_number_is_not_taken(self):
        db.session.add(Integration(tenant_id=2,name='WhatsApp',type='whatsapp',config={'sender_number':'5678','waba_id':'1234'}));db.session.commit()
        with patch.object(meta,'exchange_and_validate') as exchange:
            self.assertEqual(self.connect(self.body(self.session())).status_code,409)
            exchange.assert_not_called()
    def test_missing_configuration_and_invalid_input_fail_closed(self):
        self.assertEqual(self.connect({'session':'x'}).status_code,400)
        self.app.config['CRM_META_SIGNUP_ENABLED']=False
        self.assertEqual(self.client.post('/api/settings/whatsapp/signup-session',headers=self.headers).status_code,503)
    def test_anonymous_and_non_admin_cannot_connect(self):
        self.assertEqual(self.client.post('/api/settings/whatsapp/signup-session').status_code,401)
        self.admin.role='staff';db.session.commit()
        self.assertEqual(self.client.post('/api/settings/whatsapp/signup-session',headers=self.headers).status_code,403)
    def test_session_creation_rate_limit_is_enforced(self):
        with patch('routes.integrations._inbound_rate_limited',return_value=True):
            self.assertEqual(self.client.post('/api/settings/whatsapp/signup-session',headers=self.headers).status_code,429)
    def test_signed_webhook_scopes_events_and_rejects_other_numbers(self):
        db.session.add(WhatsAppConnection(tenant_id=1,waba_id='1234',phone_number_id='5678',display_phone_number='+919876543210',connected_at=datetime.utcnow()));db.session.commit()
        data={'entry':[{'id':'1234','changes':[{'field':'messages','value':{'metadata':{'phone_number_id':'5678'},'statuses':[]}}, {'field':'messages','value':{'metadata':{'phone_number_id':'9999'}}}]}]}
        raw=json.dumps(data).encode();signature='sha256='+hmac.new(b'private-app-secret',raw,hashlib.sha256).hexdigest()
        self.assertEqual(self.client.post('/api/settings/whatsapp/webhook',data=raw,content_type='application/json').status_code,403)
        with patch('services.campaign_service.process_webhook_payload',return_value={'processed':0}) as process,patch('services.whatsapp_template_status.process_template_status_webhook'):
            r=self.client.post('/api/settings/whatsapp/webhook',data=raw,content_type='application/json',headers={'X-Hub-Signature-256':signature})
        self.assertEqual(r.status_code,200)
        self.assertEqual(process.call_args.kwargs['tenant_id'],1)
        self.assertEqual(len(process.call_args.args[0]['entry'][0]['changes']),1)
    def test_webhook_verification_needs_exact_secret(self):
        r=self.client.get('/api/settings/whatsapp/webhook',query_string={'hub.mode':'subscribe','hub.verify_token':'private-verification-token','hub.challenge':'challenge'})
        self.assertEqual(r.get_data(as_text=True),'challenge')
        self.assertEqual(self.client.get('/api/settings/whatsapp/webhook?hub.mode=subscribe&hub.verify_token=wrong').status_code,403)
    def test_graph_errors_never_expose_provider_body_or_credentials(self):
        response=Mock(ok=False);response.json.return_value={'error':{'message':'private-token-body'}}
        with patch.object(meta.requests,'request',return_value=response) as call:
            with self.assertRaises(meta.SignupError) as failure:meta.graph('GET','123',token='private-token')
        self.assertNotIn('private-token',str(failure.exception))
        self.assertFalse(call.call_args.kwargs['allow_redirects'])
        self.assertEqual(call.call_args.kwargs['timeout'],(5,20))
    def test_existing_external_subscription_is_not_overridden(self):
        with patch.object(meta,'graph',return_value={'data':[{'id':'automation'}]}) as graph:
            with self.assertRaises(meta.SignupError) as error:meta.subscribe_and_register('token','1234','5678')
        self.assertEqual(error.exception.status,409);self.assertEqual(graph.call_count,1)
    def test_validated_token_must_match_app_scopes_and_number(self):
        valid={'is_valid':True,'app_id':'698441159664391','scopes':['whatsapp_business_management','whatsapp_business_messaging']}
        with patch.object(meta,'graph',side_effect=[{'access_token':'short-token'},{'access_token':'token'},{'data':valid},{'data':[{'id':'5678','display_phone_number':'number'}]}]):
            self.assertEqual(meta.exchange_and_validate('code','1234','5678')[0],'token')
        for detail in [dict(valid,app_id='other'),dict(valid,scopes=[]),dict(valid,is_valid=False),dict(valid,expires_at=1)]:
            with patch.object(meta,'graph',side_effect=[{'access_token':'short-token'},{'access_token':'token'},{'data':detail}]):
                with self.assertRaises(meta.SignupError):meta.exchange_and_validate('code','1234','5678')
        with patch.object(meta,'graph',side_effect=[{'access_token':'short-token'},{'access_token':'token'},{'data':valid},{'data':[{'id':'other'}]}]):
            with self.assertRaises(meta.SignupError):meta.exchange_and_validate('code','1234','5678')

    def test_manual_setup_cannot_replace_or_claim_a_managed_number(self):
        db.session.add(WhatsAppConnection(tenant_id=2,waba_id='1234',phone_number_id='5678',display_phone_number='number'))
        db.session.commit()
        body={'provider':'whatsapp','whatsapp_business_account_id':'1234','whatsapp_phone_number_id':'5678','whatsapp_api_token':'token'}
        self.assertEqual(self.client.put('/api/settings/integrations',headers=self.headers,json=body).status_code,409)
        body['whatsapp_phone_number_id']='9999'
        self.assertEqual(self.client.put('/api/settings/integrations',headers=self.other_headers,json=body).status_code,409)

    def test_new_registration_and_callback_override_are_account_scoped(self):
        with patch.object(meta,'graph',side_effect=[{'data':[]},{'success':True},{'success':True}]) as graph:
            pin=meta.subscribe_and_register('token','1234','5678')
        self.assertRegex(pin,r'^[0-9]{6}$')
        self.assertEqual(graph.call_args_list[1].args[1],'5678/register')
        self.assertEqual(graph.call_args_list[2].args[1],'1234/subscribed_apps')
        callback=graph.call_args_list[2].kwargs['json']
        self.assertEqual(callback['override_callback_uri'],'https://crm.example.com/api/settings/whatsapp/webhook')
        self.assertEqual(callback['verify_token'],'private-verification-token')

    def test_registration_progress_survives_callback_failure_without_exposing_pin(self):
        with patch.object(meta,'exchange_and_validate',return_value=('private-token',{'display_phone_number':'number'})), patch.object(meta,'graph',side_effect=[{'data':[]},{'success':True},meta.SignupError('Callback unavailable',502)]):
            response=self.connect(self.body(self.session()))
        self.assertEqual(response.status_code,502)
        pending=Integration.query.filter_by(tenant_id=1,type='whatsapp').one().config
        self.assertTrue(pending['pending_registration_complete'])
        self.assertIn('encrypted_registration_pin',pending)
        self.assertIsNone(WhatsAppConnection.query.one().connected_at)
        self.assertNotIn('private-token',json.dumps(pending))
        with patch.object(meta,'exchange_and_validate',return_value=('private-token',{'display_phone_number':'number'})), patch.object(meta,'graph',return_value={'success':True}) as graph:
            response=self.connect(self.body(self.session()))
        self.assertEqual(response.status_code,200,response.get_json())
        self.assertEqual(graph.call_count,1)
        self.assertEqual(graph.call_args.args[1],'1234/subscribed_apps')
        self.assertIsNotNone(WhatsAppConnection.query.one().connected_at)
