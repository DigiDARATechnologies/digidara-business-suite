"""Long-running, tenant-aware AI follow-up worker."""
import argparse
import json
import logging
import os
import signal
import time

os.environ["DIGIDARA_SKIP_AUTO_APP"] = "1"

from app import create_app
from extensions import db
from models import Tenant
from routes.ai_followups import process_due_followups
from routes.utils import tenant_context
from services.ai_followup_service import seed_sequence_templates


logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s followup-worker %(message)s")
logger = logging.getLogger("followup-worker")
running = True


def stop_worker(*_args):
    global running
    running = False


def process_all_tenants(limit):
    remaining = min(max(limit, 1), 500)
    totals = {"sent": 0, "skipped": 0, "failed": 0, "generated": 0, "claimed": 0}
    for tenant in Tenant.query.filter_by(status="active").order_by(Tenant.id):
        with tenant_context(tenant.id):
            result = process_due_followups(limit=remaining)
        if result.get("busy"):
            totals["busy"] = True
            break
        for key in ("sent", "skipped", "failed", "generated", "claimed"):
            totals[key] += result.get(key, 0)
        remaining -= result.get("claimed", 0)
        if remaining <= 0:
            break
    return totals


def main():
    parser = argparse.ArgumentParser(description="Process due DigiDARA AI follow-ups")
    parser.add_argument("--limit", type=int, default=50)
    args = parser.parse_args()
    signal.signal(signal.SIGINT, stop_worker)
    signal.signal(signal.SIGTERM, stop_worker)
    app = create_app()
    interval = max(int(os.getenv("FOLLOWUP_POLL_SECONDS", "300")), 1)

    logger.info("AI followup worker starting with poll_interval=%ss", interval)
    while running:
        with app.app_context():
            try:
                seed_sequence_templates()
                logger.info("Followup cycle completed: %s", json.dumps(process_all_tenants(args.limit), sort_keys=True))
            except Exception:
                db.session.rollback()
                logger.exception("Followup processing failed")
            finally:
                db.session.remove()
        if running:
            time.sleep(interval)

    logger.info("AI followup worker stopped")


if __name__ == "__main__":
    main()
