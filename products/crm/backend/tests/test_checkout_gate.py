import os
import unittest
from unittest.mock import patch

from services import razorpay_service


class CheckoutGateTest(unittest.TestCase):
    def test_test_keys_close_checkout_unless_overridden(self):
        with patch.dict(os.environ, {"BILLING_RAZORPAY_KEY_ID": "rzp_test_x", "BILLING_CHECKOUT_ENABLED": ""}):
            self.assertFalse(razorpay_service.checkout_enabled())
        with patch.dict(os.environ, {"BILLING_RAZORPAY_KEY_ID": "rzp_test_x", "BILLING_CHECKOUT_ENABLED": "true"}):
            self.assertTrue(razorpay_service.checkout_enabled())
        with patch.dict(os.environ, {"BILLING_RAZORPAY_KEY_ID": "rzp_live_x", "BILLING_CHECKOUT_ENABLED": ""}):
            self.assertTrue(razorpay_service.checkout_enabled())

    def test_checkout_is_not_ready_without_both_credentials(self):
        with patch.dict(os.environ, {
            "BILLING_RAZORPAY_KEY_ID": "rzp_live_x",
            "BILLING_RAZORPAY_KEY_SECRET": "",
            "RAZORPAY_KEY_SECRET": "",
            "BILLING_CHECKOUT_ENABLED": "",
        }):
            self.assertFalse(razorpay_service.checkout_ready())
            self.assertIn("not configured", razorpay_service.checkout_unavailable_reason())

    def test_checkout_is_ready_with_live_credentials(self):
        with patch.dict(os.environ, {
            "BILLING_RAZORPAY_KEY_ID": "rzp_live_x",
            "BILLING_RAZORPAY_KEY_SECRET": "secret_x",
            "RAZORPAY_KEY_SECRET": "",
            "BILLING_CHECKOUT_ENABLED": "",
        }):
            self.assertTrue(razorpay_service.checkout_ready())
            self.assertIsNone(razorpay_service.checkout_unavailable_reason())

    def test_testing_upgrade_is_disabled_when_razorpay_is_configured(self):
        with patch.dict(os.environ, {
            "BILLING_TEST_UPGRADE_ENABLED": "true",
            "BILLING_RAZORPAY_KEY_ID": "rzp_live_x",
            "BILLING_RAZORPAY_KEY_SECRET": "secret_x",
        }):
            self.assertFalse(razorpay_service.test_upgrade_enabled())

    def test_testing_upgrade_requires_explicit_flag(self):
        with patch.dict(os.environ, {
            "BILLING_TEST_UPGRADE_ENABLED": "true",
            "BILLING_RAZORPAY_KEY_ID": "",
            "BILLING_RAZORPAY_KEY_SECRET": "",
            "RAZORPAY_KEY_ID": "",
            "RAZORPAY_KEY_SECRET": "",
        }):
            self.assertTrue(razorpay_service.test_upgrade_enabled())
