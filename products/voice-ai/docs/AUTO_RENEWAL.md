# Voice AI opt-in monthly auto-renewal

Pay once stays available through the existing Payment Pages. Recurring checkout is separate and admin-only; users explicitly authorise Razorpay, and client success never grants access. No customer subscriptions or charges were created during implementation.

## Verified live plans (2026-10-24)

| Product | Public plan ID | Base paise | Monthly INR paise including 18% GST |
|---|---|---:|---:|
| starter | plan_TrgyiqOuaxcV4i | 149900 | 176882 |
| pro | plan_Trh33gT9cPYDmZ | 499900 | 589882 |
| premium | plan_Trh3tgTKHZs2l1 | 1299900 | 1533882 |
| phone_number | plan_Trh4dQPdTlKzlt | 29900 | 35282 |

The number ID supplied initially omitted its final t. All four were fetched using the server's live credentials and verified as monthly INR plans. Each new recurring checkout rechecks period/interval/currency/amount and the local base price. This configuration belongs to the current merchant account; account/price changes need a reviewed mapping update.

## Rollout gate

Keep BILLING_AUTO_RENEWAL_ENABLED=0 (also the default) until live webhook setup is confirmed. On the existing https://voiceai.digidaraaibusiness.com/api/billing/webhook enable subscription.authenticated, subscription.activated, subscription.charged, subscription.pending, subscription.halted, subscription.paused, subscription.resumed, subscription.cancelled, subscription.completed, subscription.updated. Preserve payment.captured, order.paid, URL, and the existing signing secret. On read-only inspection only the two payment events were enabled. An attempted event-only PATCH returned 404; no settings update was confirmed. The user deferred the dashboard step, so do not activate the gate yet.

Once saved, verify the enabled events via read-only API, then set the gate to 1 and recreate backend only when no calls are active. No schema migration is required. Reverting the gate hides/blocks new authorisations but does not cancel existing mandates; webhook processing must continue for existing subscriptions.

## Behaviour

GET /billing/auto-renewal reports the gate and current pending/active plan. POST /billing/auto-renewal accepts product and optional slot_id (number renewals only). A tenant row lock serialises concurrent new checkouts. Created/authenticated/active/pending/halted/paused subscriptions prevent duplicate plan subscriptions. An abandoned checkout can be cancelled explicitly before retrying.

A current paid plan can authorise only the same plan; its first charge is scheduled at its UTC paid expiry. Other-plan switches are blocked until expiry. Active accounts without a known expiry require operator review. Existing manual number slots keep their paid access and identity; the recurring subscription is attached to that slot and scheduled at paid_until. New slots remain pending until paid activation. Authorisation alone grants neither plan nor number. Future cancellation does not revoke prepaid access. Confirmation of the next charge is via signed provider events.

POST /billing/auto-renewal/cancel scopes the subscription/slot to the admin's tenant and checks current provider state before choosing immediate versus period-end cancellation. Pending number rows are cancellable in the UI. Existing paid numbers are preserved through their expiry. Lifecycle updates for these new checkouts require paid_count and a valid paid cycle before plan access is granted. Existing direct subscription paths retain their checks.

Customer approval may be required for card/UPI charges above INR 15,000; Premium is INR 15,338.82. Do not promise completely unattended charging for every payment method. Initial mandate authorisation may involve a provider verification payment. Subscription duration is the existing finite 120 monthly cycles.

## Validation and limits

Full unittest results and browser/build verification are recorded in AI_WORK_SESSION_LOG.md. Browser tests mock all payment APIs and the Razorpay widget. Real mandate authorisation, cancellation and renewal payment remain untested and need a consenting customer after activation. Events discarded before webhook setup cannot be reconstructed automatically. Provider create responses lost before local persistence still need operator reconciliation; do not blindly retry or grant access. No live customer test payments should be initiated by deployment.

## Incomplete checkout recovery
Created subscriptions show Continue authorisation. The authenticated /billing/auto-renewal/resume endpoint fetches the tenant-owned pending subscription, checks current provider state, and returns its allowlisted HTTPS short_url. Navigation opens hosted Razorpay in the same tab, avoiding a new subscription or popup dependency. Number checkouts use the tenant-owned slot ID. Already authorised/paid subscriptions cannot be reopened by this endpoint.

2026-10-26: The active Voice AI billing UI now uses monthly-only native Razorpay subscription checkout via /billing/auto-renewal for plans and new number slots. It no longer mounts the combined Subscription/OneTime widget. Existing payment-page and widget callbacks remain for historical payments. Minute packs remain one-time purchases.
