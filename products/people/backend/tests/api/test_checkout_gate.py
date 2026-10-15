import os
from unittest.mock import patch

from routes import billing


def test_test_keys_close_checkout_unless_overridden():
    with patch.dict(os.environ, {"BILLING_RAZORPAY_KEY_ID": "rzp_test_x", "BILLING_CHECKOUT_ENABLED": ""}):
        assert not billing.checkout_enabled()
    with patch.dict(os.environ, {"BILLING_RAZORPAY_KEY_ID": "rzp_test_x", "BILLING_CHECKOUT_ENABLED": "on"}):
        assert billing.checkout_enabled()
    with patch.dict(os.environ, {"BILLING_RAZORPAY_KEY_ID": "rzp_live_x", "BILLING_CHECKOUT_ENABLED": ""}):
        assert billing.checkout_enabled()
