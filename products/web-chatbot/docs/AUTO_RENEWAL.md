# Automation monthly auto-renewal

Automation uses native Razorpay Subscriptions for monthly plans, without a one-time plan option. Token packs remain one-time purchases.

Existing server configuration was verified read-only on 26 October 2026: live API key, all three monthly INR plans matching the stored amounts, and the enabled Automation billing webhook with subscription lifecycle events. No keys or webhook secrets changed.

The customer chooses Subscribe in Billing, completes the Razorpay mandate, and receives paid access after a signed subscription.charged event validates the workspace subscription ID, plan, captured amount, INR currency and period end. Authorisation alone does not activate paid access. Reopening unfinished checkout resumes the existing subscription instead of creating another mandate. Owners/admins manage subscriptions. Active cancellation is scheduled at cycle end; incomplete mandates can be cancelled immediately.

Backend tests use mocked Razorpay requests and a temporary SQLite database. A real customer-authorised payment and subsequent renewal remain to be verified; no real mandate or payment was created during this work. Existing pricing and token reset rules are unchanged.
