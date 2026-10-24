import unittest
from types import SimpleNamespace
from unittest.mock import patch
from flask import Flask
from routes.auth import send_login_otp_email

class LoginEmailSenderTests(unittest.TestCase):
    def setUp(self):
        app = Flask(__name__)
        app.config['LOGIN_OTP_TTL_SECONDS'] = 300
        context = app.app_context(); context.push(); self.addCleanup(context.pop)
        self.challenge = SimpleNamespace(tenant_id=2, user=SimpleNamespace(email='staff@example.com', name='Staff'))

    def test_missing_workspace_gmail_uses_explicit_account_sender_for_login_only(self):
        with patch('routes.auth.send_email', return_value={'ok': False, 'skipped': True}), patch('routes.auth.account_email_configured', return_value=True), patch('routes.auth.send_account_email') as send:
            result = send_login_otp_email(self.challenge, '123456')
        self.assertTrue(result['ok'])
        self.assertEqual(send.call_args.args[0], 'staff@example.com')
        self.assertIn('123456', send.call_args.args[2])

    def test_own_workspace_sender_does_not_invoke_platform_email(self):
        with patch('routes.auth.send_email', return_value={'ok': True}) as own, patch('routes.auth.send_account_email') as platform:
            self.assertTrue(send_login_otp_email(self.challenge, '123456')['ok'])
        self.assertEqual(own.call_args.kwargs['tenant_id'], 2)
        platform.assert_not_called()

    def test_absent_account_sender_does_not_borrow_an_inbox(self):
        with patch('routes.auth.send_email', return_value={'ok': False, 'skipped': True}), patch('routes.auth.account_email_configured', return_value=False), patch('routes.auth.send_account_email') as platform:
            self.assertFalse(send_login_otp_email(self.challenge, '123456')['ok'])
        platform.assert_not_called()

    def test_account_transport_error_is_not_exposed(self):
        with patch('routes.auth.send_email', return_value={'ok': False, 'skipped': True}), patch('routes.auth.account_email_configured', return_value=True), patch('routes.auth.send_account_email', side_effect=RuntimeError('private-transport-detail')):
            result = send_login_otp_email(self.challenge, '123456')
        self.assertFalse(result['ok'])
        self.assertNotIn('private-transport-detail', result['error'])
