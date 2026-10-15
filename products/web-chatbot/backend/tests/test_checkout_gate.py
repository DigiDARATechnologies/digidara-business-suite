import os
from unittest.mock import patch

import billing_service


def test_test_keys_close_checkout_unless_overridden():
    with patch.dict(os.environ, {"RAZORPAY_KEY_ID": "rzp_test_x", "BILLING_CHECKOUT_ENABLED": ""}):
        assert not billing_service.checkout_enabled()
    with patch.dict(os.environ, {"RAZORPAY_KEY_ID": "rzp_test_x", "BILLING_CHECKOUT_ENABLED": "true"}):
        assert billing_service.checkout_enabled()
    with patch.dict(os.environ, {"RAZORPAY_KEY_ID": "rzp_live_x", "BILLING_CHECKOUT_ENABLED": ""}):
        assert billing_service.checkout_enabled()
