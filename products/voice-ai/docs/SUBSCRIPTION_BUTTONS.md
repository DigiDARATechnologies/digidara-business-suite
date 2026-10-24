# Voice AI Razorpay combined checkout

One Subscribe action opens the configured Razorpay widget. Customers choose Subscription or OneTime there. Minute packs keep their existing checkout. Existing recurring subscriptions retain recovery and cancellation controls.

Button mapping is in app/services/subscription_button_service.py. No secrets in frontend or configuration. Live checkout uses the existing BILLING_AUTO_RENEWAL_ENABLED gate and live credentials.

The admin endpoint creates a random reference, stores only its SHA256 with authenticated tenant/product/15-minute expiry, and passes the reference as a hidden form field. The official widget serializes it into notes. Only signature-verified webhooks may resolve this reference. Subscription ID binding is unique and reused for future renewals. Plan ID must match the product; authorisation alone grants nothing. One-time payments require captured status, exact gross amount and INR; reference/payment uniqueness and tenant locks prevent duplicate grants. One-time number checkout adds a new manual slot. Payment ledger/binding/grant commit together.

Missing references or mismatched data never resolve a new button purchase by customer email. Amount-only fallback for old Payment Pages is removed because the merchant account hosts multiple products. Old page payments still require a known page ID; missing provenance needs operator reconciliation from the signed event/payment records. Do not auto-assign by amount.

Limitations: this widget creates immediate subscriptions, so opening a new combined plan checkout is blocked for already-paid active plans or existing recurring subscriptions. Scheduling a renewal after prepaid expiry remains supported by the older service but is not exposed as a separate website action. Existing number renewal needs support; this button adds a number slot. These restrictions avoid silently overlapping paid periods.

Deployment: init_db creates subscription_button_checkouts idempotently on backend startup. Keep existing webhook URL/secret and subscription/payment events. No real subscription, mandate or charge is created by automated tests. Razorpay documentation currently limits this Subscription Button product to cards for recurring payments; one-time supports other payment methods.

Acceptance still requires a consenting live payment for each mode to verify Razorpay persists voice_checkout_reference in signed subscription/payment notes and that the correct workspace receives access. If the provider omits it, checkout must remain fail closed until that metadata path is confirmed. Do not claim live payment verification from mocked UI or webhook tests.

Reference: https://razorpay.com/docs/payments/payment-button/subscription-buttons/
