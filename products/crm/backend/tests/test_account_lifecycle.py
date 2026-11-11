import os,unittest,hashlib
from datetime import datetime,timedelta
from unittest.mock import patch
os.environ['DATABASE_URL']='sqlite:///:memory:'
os.environ['DIGIDARA_SKIP_AUTO_APP']='1'
os.environ['SECRET_KEY']='account-lifecycle-test-secret-long'
os.environ['JWT_SECRET_KEY']='account-lifecycle-test-jwt-secret-long'
from app import create_app
from extensions import db
from models import Tenant,User,Role,AccountToken,AuthSession
from flask_jwt_extended import create_access_token
from routes.auth import issue_tokens
from routes.account import issue_account_token

class AccountLifecycleTest(unittest.TestCase):
 def setUp(self):
  self.app=create_app();self.app.config.update(TESTING=True,SMTP_HOST='mail.example.invalid',SMTP_USER='sender@example.invalid',SMTP_PASS='fake',CRM_SUPPORT_EMAIL='sender@example.invalid',CRM_FRONTEND_URL='https://crm.example.invalid')
  self.ctx=self.app.app_context();self.ctx.push();db.drop_all();db.create_all()
  for tid in (1,2):
   db.session.add(Tenant(id=tid,name=str(tid),slug=str(tid),extra_user_count=5,subscription_status='active'));db.session.flush();db.session.add(Role(tenant_id=tid,key='staff',label='Staff',is_system=1))
  self.user=User(tenant_id=1,name='Admin',email='admin@example.invalid',role='admin',phone='+12025550101',is_active=1);self.user.set_password('OldPassword123!');db.session.add(self.user);db.session.commit()
  self.client=self.app.test_client();self.headers={'Authorization':'Bearer '+create_access_token(identity=str(self.user.id))}
 def tearDown(self):
  db.session.remove();db.drop_all();self.ctx.pop()
 def token(self,purpose):
  raw=issue_account_token(self.user,purpose,30);db.session.commit();return raw
 @patch('routes.account.send_account_email')
 def test_reset_generic_response_and_secure_single_use_link(self,mail):
  a=self.client.post('/api/auth/password-reset/request',json={'email':self.user.email});b=self.client.post('/api/auth/password-reset/request',json={'email':'unknown@example.invalid'})
  self.assertEqual(a.status_code,202);self.assertEqual(a.get_json(),b.get_json());self.assertEqual(mail.call_count,1)
  raw=mail.call_args.args[2].split('#token=')[1].split()[0];row=AccountToken.query.one();self.assertNotEqual(row.token_hash,raw);self.assertEqual(row.token_hash,hashlib.sha256(raw.encode()).hexdigest())
  self.assertIn(f'href="https://crm.example.invalid/account/reset#token={raw}"',mail.call_args.args[3])
  tokens=issue_tokens(self.user);db.session.commit()
  payload={'token':raw,'password':'NewPassword123!','password_confirmation':'NewPassword123!'}
  self.assertEqual(self.client.post('/api/auth/password-reset/complete',json=payload).status_code,200)
  self.assertTrue(self.user.check_password('NewPassword123!'));self.assertIsNotNone(AuthSession.query.one().revoked_at)
  self.assertEqual(self.client.get('/api/auth/me',headers={'Authorization':'Bearer '+tokens['access_token']}).status_code,401)
  self.assertEqual(self.client.post('/api/auth/password-reset/complete',json=payload).status_code,400)
 def test_expired_token_and_wrong_purpose_cannot_change_password(self):
  raw=self.token('verify');payload={'token':raw,'password':'NewPassword123!','password_confirmation':'NewPassword123!'}
  self.assertEqual(self.client.post('/api/auth/password-reset/complete',json=payload).status_code,400)
  row=AccountToken.query.one();row.expires_at=datetime.utcnow()-timedelta(seconds=1);db.session.commit()
  self.assertEqual(self.client.post('/api/auth/email-verification/complete',json={'token':raw}).status_code,400);self.assertTrue(self.user.check_password('OldPassword123!'))
 def test_verification_gates_workspace_and_completes(self):
  self.user.email_verification_required=True;db.session.commit();raw=self.token('verify')
  self.assertEqual(self.client.get('/api/leads/',headers=self.headers).status_code,403)
  self.assertEqual(self.client.get('/api/auth/me',headers=self.headers).status_code,200)
  self.assertEqual(self.client.post('/api/auth/email-verification/complete',json={'token':raw}).status_code,200)
  self.assertEqual(self.client.get('/api/leads/',headers=self.headers).status_code,200)
 @patch('routes.account.send_account_email')
 def test_invite_accept_and_foreign_resend_denial(self,mail):
  response=self.client.post('/api/employees/invitations',headers=self.headers,json={'name':'Invitee','email':'invitee@example.invalid','phone':'+12025550102','role':'staff'})
  self.assertEqual(response.status_code,201);uid=response.get_json()['user_id'];user=db.session.get(User,uid);self.assertFalse(user.is_active)
  raw=mail.call_args.args[2].split('#token=')[1].split()[0]
  foreign=User(tenant_id=2,name='Other',email='other@example.invalid',role='admin',is_active=1);foreign.set_password('Password123!');db.session.add(foreign);db.session.commit()
  denied=self.client.post(f'/api/employees/{uid}/invitation/resend',headers={'Authorization':'Bearer '+create_access_token(identity=str(foreign.id))})
  self.assertEqual(denied.status_code,404)
  self.assertEqual(self.client.post('/api/auth/invitation/accept',json={'token':raw,'password':'InvitePassword123!','password_confirmation':'InvitePassword123!'}).status_code,200)
  self.assertTrue(user.is_active);self.assertEqual(user.tenant_id,1);self.assertIsNotNone(user.email_verified_at)
 @patch('routes.account.send_account_email')
 def test_failed_mail_keeps_pending_invite_and_support_reports_address(self,mail):
  mail.side_effect=RuntimeError('provider error')
  result=self.client.post('/api/employees/invitations',headers=self.headers,json={'name':'Pending','email':'pending@example.invalid','phone':'+12025550103','role':'staff'})
  self.assertEqual(result.status_code,503);self.assertFalse(User.query.filter_by(email='pending@example.invalid').one().is_active)
  self.assertEqual(self.client.get('/api/public/support').get_json()['email'],'sender@example.invalid')

 def test_link_does_not_survive_an_email_address_change(self):
  raw=self.token('reset');self.user.email='changed@example.invalid';db.session.commit()
  response=self.client.post('/api/auth/password-reset/complete',json={'token':raw,'password':'ChangedPassword123!','password_confirmation':'ChangedPassword123!'})
  self.assertEqual(response.status_code,400);self.assertTrue(self.user.check_password('OldPassword123!'))

 def test_internal_rollout_can_pause_public_workspace_signup(self):
  self.app.config['CRM_SELF_SERVICE_SIGNUP_ENABLED']=False
  response=self.client.post('/api/auth/signup',json={})
  self.assertEqual(response.status_code,503)
  self.assertFalse(self.client.get('/api/public/support').get_json()['signup_open'])

 def test_accepted_deactivated_invitee_cannot_be_reactivated_by_resend(self):
  self.user.signup_method='invite';self.user.email_verified_at=datetime.utcnow();self.user.is_active=0
  admin=User(tenant_id=1,name='Other admin',email='admin2@example.invalid',role='admin',is_active=1);admin.set_password('Password123!');db.session.add(admin);db.session.commit()
  headers={'Authorization':'Bearer '+create_access_token(identity=str(admin.id))}
  self.assertEqual(self.client.post(f'/api/employees/{self.user.id}/invitation/resend',headers=headers).status_code,409)

 @patch('routes.auth.google_exchange_code')
 def test_google_callback_cannot_finish_workspace_creation_after_signup_closed(self,exchange):
  from models import OAuthSignupTransaction
  from routes.auth import complete_google_signup
  now=datetime.utcnow();transaction=OAuthSignupTransaction(id='issued-before-close',provider='google',state_hash='f'*64,nonce='test-nonce',organization_name='Paused',expires_at=now+timedelta(minutes=5))
  db.session.add(transaction);db.session.commit()
  self.app.config.update(CRM_SELF_SERVICE_SIGNUP_ENABLED=False,GOOGLE_TENANT_SIGNUP_ENABLED=True,GOOGLE_OIDC_ENABLED=True,GOOGLE_OIDC_CLIENT_ID='client',GOOGLE_OIDC_CLIENT_SECRET='secret',GOOGLE_OIDC_REDIRECT_URI='https://crm.example.invalid/api/auth/google/callback')
  with self.app.test_request_context('/api/auth/google/callback?code=test-code'):
   response=complete_google_signup(transaction,now)
   self.assertEqual(response.status_code,302)
  exchange.assert_not_called();self.assertEqual(Tenant.query.count(),2)

 @patch('routes.account.send_account_email')
 def test_account_links_can_move_without_changing_google_frontend(self,mail):
  self.app.config['CRM_ACCOUNT_FRONTEND_URL']='https://crm.new.example.invalid'
  response=self.client.post('/api/auth/password-reset/request',json={'email':self.user.email})
  self.assertEqual(response.status_code,202)
  self.assertIn('https://crm.new.example.invalid/account/reset#token=',mail.call_args.args[2])
  self.assertEqual(self.app.config['CRM_FRONTEND_URL'],'https://crm.example.invalid')
