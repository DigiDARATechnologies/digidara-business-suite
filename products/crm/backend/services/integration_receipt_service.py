"""Reserve an event before ingestion; commit result and lead changes together."""
import json
from sqlalchemy.exc import IntegrityError
from extensions import db
from models import IntegrationReceipt


def ingest_with_receipts(rows, tenant_for, ingest, normalize):
    created = updated = unlinked = 0
    skipped, items, results = [], [], []
    for index, row in enumerate(rows):
        if not isinstance(row, dict):
            result = {"event_id": None, "status": "skipped", "reason": "Lead must be an object"}
            skipped.append({"index": index, "reason": result["reason"]})
            results.append(result)
            continue
        event_id = str(row.get("event_id") or row.get("_event_id") or "").strip()
        source = row.get("_receipt_source") or row.get("source_system") or "webhook"
        tenant_id = tenant_for({"source_system": source}, row)
        receipt = None
        result = None
        if len(event_id) > 190:
            result = {"event_id": None, "status": "skipped", "reason": "Event id exceeds 190 characters"}
        elif event_id and tenant_id is not None:
            key = dict(crm_tenant_id=tenant_id, source_system=source, event_id=event_id)
            # A unique INSERT serializes concurrent deliveries of the same event.
            # The loser waits for the winning transaction and reads its result.
            try:
                with db.session.begin_nested():
                    receipt = IntegrationReceipt(**key, result_json="{}")
                    db.session.add(receipt)
                    db.session.flush()
            except IntegrityError:
                receipt = IntegrationReceipt.query.filter_by(**key).with_for_update().one()
                result = {**json.loads(receipt.result_json), "replayed": True}
        if result is None:
            try:
                with db.session.begin_nested():
                    n, u, rejects, accepted, missing_link = ingest([row], tenant_for, normalize)
                unlinked += missing_link
                if accepted:
                    result = {"event_id": event_id or None, "status": "accepted", "lead_id": accepted[0]["id"],
                              "created": bool(n), "updated": bool(u)}
                    items.extend(accepted)
                    created += n
                    updated += u
                else:
                    result = {"event_id": event_id or None, "status": "skipped", "reason": rejects[0]["reason"] if rejects else "Lead not accepted"}
            except Exception as exc:
                # Never persist SQL, parameters, credential URLs or provider bodies.
                result = {"event_id": event_id or None, "status": "failed", "reason": "Ingestion failed: " + type(exc).__name__}
            if receipt is not None:
                if result["status"] == "accepted":
                    receipt.result_json = json.dumps(result)
                else:
                    # Local reservation only: rejection/failure must not poison
                    # this event id after configuration or transient issues heal.
                    db.session.delete(receipt)
                    db.session.flush()
        if result["status"] != "accepted":
            skipped.append({"index": index, "reason": result.get("reason", "Lead not accepted")})
        results.append({"index": index, **result})
    return created, updated, skipped, items, unlinked, results


def result_counts(results):
    return {status: sum(r["status"] == status for r in results) for status in ("accepted", "skipped", "failed")}


def result_http_status(created, results):
    if results and not any(r["status"] == "accepted" for r in results):
        return 503 if any(r["status"] == "failed" for r in results) else 422
    return 201 if created else 200
