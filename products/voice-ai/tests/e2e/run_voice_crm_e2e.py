"""Real cross-process Voice AI -> CRM integration test.

Exercises the REAL integration path end to end:
  real Voice MySQL database -> crm_outbox_events -> the real worker
  (crm_outbox_service.deliver_pending) -> real HTTP(S) request ->
  a real CRM process (POST /api/integrations/leads) -> real CRM
  database -> lead created/updated.

The CRM endpoint must be a PUBLIC https URL (Voice's SSRF guard in
app/services/tenant_credentials_service.py rejects private/http
destinations by design); point an HTTPS tunnel (localtunnel/ngrok) at
the CRM process to satisfy it without weakening any validation.

Phases (driven by an outer script, e.g. a shell loop):
  setup    -- create tenant/customer/campaign/call_log, store per-tenant
              CRM credentials, enqueue the voice.call.completed event.
  deliver  -- run one real deliver_pending() pass and report the outcome
              (exit code 0 when an event was delivered).
  status   -- print outbox event rows (status/attempt_count/last_error).

Usage:
  python tests/e2e/run_voice_crm_e2e.py setup \
      --endpoint https://<public-host>/api/integrations/leads \
      --api-key <CRM_INTEGRATION_API_KEY> \
      --signing-secret <CRM_INTEGRATION_SIGNING_SECRET>
  python tests/e2e/run_voice_crm_e2e.py deliver
  python tests/e2e/run_voice_crm_e2e.py status
"""
from __future__ import annotations

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from app.database.db import get_db_connection, init_db  # noqa: E402
from app.services import crm_outbox_service  # noqa: E402
from app.services import tenant_credentials_service as creds  # noqa: E402

TENANT_SLUG = "e2e-voice-crm"


def _connect():
    return get_db_connection()


def phase_setup(args) -> int:
    init_db()
    conn = _connect()
    cursor = conn.cursor()
    cursor.execute("SELECT id FROM tenants WHERE slug=%s", (TENANT_SLUG,))
    row = cursor.fetchone()
    if row:
        tenant_id = int(row["id"])
    else:
        cursor.execute(
            "INSERT INTO tenants (name, slug) VALUES (%s, %s)",
            ("E2E Voice CRM Tenant", TENANT_SLUG),
        )
        tenant_id = int(cursor.lastrowid)
    cursor.execute(
        "INSERT INTO campaigns (tenant_id, campaign_name, objective, ai_prompt) "
        "VALUES (%s, %s, %s, %s)",
        (tenant_id, "E2E Inbound Receptionist", "e2e", "e2e"),
    )
    campaign_id = int(cursor.lastrowid)
    cursor.execute(
        "INSERT INTO customers (tenant_id, name, email, phone, investigated_course) "
        "VALUES (%s, %s, %s, %s, %s)",
        (tenant_id, "Priya E2E", "priya.e2e@example.com", "919876543210", "GenAI Course"),
    )
    customer_id = int(cursor.lastrowid)
    cursor.execute(
        """INSERT INTO call_logs
             (customer_id, campaign_id, tenant_id, provider_call_id, status,
              call_direction, qualification, lead_score, summary, quick_summary,
              outcome, followup_required, followup_date, transcript)
           VALUES (%s, %s, %s, %s, %s, 'inbound', %s, %s, %s, %s, %s, 1, %s, %s)""",
        (
            customer_id, campaign_id, tenant_id, "e2e-provider-call-001",
            "completed", "qualified", 80,
            "Wanted GenAI course fee details; callback on Monday",
            "Course fee enquiry; follow-up Monday",
            "callback_requested", "2026-09-14",
            "E2E transcript stays inside Voice AI",
        ),
    )
    call_log_id = int(cursor.lastrowid)
    conn.commit()

    creds.set_credential(conn, tenant_id, "crm", {
        "endpoint": args.endpoint,
        "api_key": args.api_key,
        "signing_secret": args.signing_secret,
    })

    cursor.execute("SELECT * FROM call_logs WHERE id=%s", (call_log_id,))
    updated_log = cursor.fetchone()
    enqueued = crm_outbox_service.enqueue_completed_call(conn, updated_log)
    print(json.dumps({
        "phase": "setup", "tenant_id": tenant_id, "customer_id": customer_id,
        "call_log_id": call_log_id, "enqueued": enqueued,
    }))
    return 0 if enqueued else 2


def phase_deliver(_args) -> int:
    conn = _connect()
    delivered = crm_outbox_service.deliver_pending(conn)
    print(json.dumps({"phase": "deliver", "delivered": delivered}))
    return 0 if delivered else 3


def phase_status(_args) -> int:
    conn = _connect()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT id, event_key, external_id, status, attempt_count, last_error "
        "FROM crm_outbox_events ORDER BY id DESC LIMIT 5"
    )
    for row in cursor.fetchall():
        print(json.dumps(row, default=str))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="phase", required=True)
    setup_p = sub.add_parser("setup")
    setup_p.add_argument("--endpoint", required=True)
    setup_p.add_argument("--api-key", required=True)
    setup_p.add_argument("--signing-secret", required=True)
    sub.add_parser("deliver")
    sub.add_parser("status")
    args = parser.parse_args()
    return {"setup": phase_setup, "deliver": phase_deliver, "status": phase_status}[args.phase](args)


if __name__ == "__main__":
    raise SystemExit(main())
