# Gmail tenant isolation — 23 October 2026

The Settings Gmail card previously used email_credentials(), whose fallback list
included global SMTP and active Gmail integrations from other workspaces in the
agency. An unconfigured workspace could therefore display another sender and use
that inbox for customer communication.

Customer-email credential selection now uses only complete credential pairs from
the current/explicit tenant's integration record or its legacy CompanySettings row.
The Gmail settings response uses that same tenant-only resolver, so an unconfigured
workspace returns configured=false, secret_configured=false and an empty address.
Incomplete credentials are not combined across sources or tenants. Missing setup
skips customer delivery before an SMTP connection is attempted.

Login OTP email first uses the workspace sender. When it is absent, login-only mail
may use the existing account_email_service and its explicit CRM_ACCOUNT_SMTP_* / SMTP_*
configuration. Account verification/reset/invitation behavior in that service is
unchanged. A configured but failing workspace SMTP sender is not silently replaced.
No credentials, database rows, WhatsApp behavior or platform SMTP settings changed.

Regression coverage: same-agency Gmail cannot be borrowed; global SMTP cannot mark a
workspace configured or send customer mail; own credentials still resolve; login OTP
uses the explicit account sender only when local setup is missing; missing account
configuration skips, and account transport details are not returned to the client.

Deployment requires the normal CRM branch push/CI. No SQL migration is needed.
Workspaces relying on the old fallback must configure their own Gmail for customer
email. Platform account-email configuration must exist for unconfigured workspaces
to receive login OTPs via the platform sender.

Verification: exact CRM command python -m unittest discover -s tests -p "test_*.py" ran 581 tests in 967.290 seconds: OK. Focused integration service tests (5) and login sender tests (4) also passed independently. Backend-only change; frontend was not changed. No real emails were sent. No push or deployment performed.
