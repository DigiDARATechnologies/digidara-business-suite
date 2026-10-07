import unittest
from unittest.mock import patch
from flask import Flask
from services.account_email_service import send_account_email,configured

class AccountEmailTransportTests(unittest.TestCase):
 def setUp(self):
  self.app=Flask('mail-transport-tests');self.app.config.update(CRM_ACCOUNT_SMTP_HOST='smtp.example.invalid',CRM_ACCOUNT_SMTP_PORT='587',CRM_ACCOUNT_SMTP_USER='platform@example.invalid',CRM_ACCOUNT_SMTP_PASS='test-secret',CRM_ACCOUNT_SMTP_FROM_EMAIL='platform@example.invalid',SMTP_HOST='legacy.example.invalid',SMTP_USER='legacy@example.invalid',SMTP_PASS='legacy-secret')
  self.ctx=self.app.app_context();self.ctx.push()
 def tearDown(self):self.ctx.pop()
 @patch('services.account_email_service.smtplib.SMTP')
 def test_tls_transport_uses_platform_credentials_and_correct_envelope(self,smtp):
  send_account_email('recipient@example.invalid','Verify email','Verification link')
  smtp.assert_called_once_with('smtp.example.invalid',587,timeout=20)
  server=smtp.return_value;server.starttls.assert_called_once();server.login.assert_called_once_with('platform@example.invalid','test-secret')
  message=server.send_message.call_args.args[0];self.assertEqual(message['From'],'platform@example.invalid');self.assertEqual(message['To'],'recipient@example.invalid')
 @patch('services.account_email_service.smtplib.SMTP_SSL')
 def test_port_465_uses_verified_ssl_transport(self,smtp):
  self.app.config['CRM_ACCOUNT_SMTP_PORT']='465';send_account_email('recipient@example.invalid','Invite','Invite link')
  self.assertEqual(smtp.call_args.args[:2],('smtp.example.invalid',465));self.assertIsNotNone(smtp.call_args.kwargs['context'])
  smtp.return_value.send_message.assert_called_once()
 @patch('services.account_email_service.smtplib.SMTP')
 def test_unconfigured_sender_fails_without_network(self,smtp):
  self.app.config['CRM_ACCOUNT_SMTP_PASS']='';self.app.config['SMTP_PASS']='';self.assertFalse(configured())
  with self.assertRaises(RuntimeError):send_account_email('recipient@example.invalid','Reset','Reset link')
  smtp.assert_not_called()
