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
