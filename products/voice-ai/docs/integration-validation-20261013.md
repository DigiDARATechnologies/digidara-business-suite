# Voice integration validation - 13 October 2026 (review revision)

Fresh base origin/product/voice-ai 1011a57; four phase diffs remain product-scoped.
Exact backend CI command: `python -m unittest discover -s tests -q` from products/voice-ai.
Environment: Python 3.11.0, ENVIRONMENT=development, PYTHONDONTWRITEBYTECODE=1.
Final review result: **1129 tests run, OK (skipped=1)**, 14.499 seconds (manual-mode correction rerun).
One opt-in live DB integration test is skipped; no production DB test ran.

Regression coverage: terminal rejected with reason, retryable failure and MAX_ATTEMPTS
cap including preexisting capped failures; conditional CRM-only webhook receipts;
external bare 2xx accepted and redirects rejected; manual delivery and non-zero waiting counts work with auto_send=False; retry_due
skips that workspace;
creation-time eligibility SQL prevents history backfill on both manual and background paths; disabled tenants do not starve
eligible enabled tenants. The history test executes actual selection SQL against SQLite
with only placeholder/MySQL string-function adaptation. Claim SQL remains mocked.

No live MySQL migration/concurrency stress or nginx syntax/reload check was performed.
No server files, data, service state or credentials changed. Main workspace untouched.
