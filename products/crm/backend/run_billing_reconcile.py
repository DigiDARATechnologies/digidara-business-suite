"""Hourly Razorpay autopay reconciliation. Run as a supervised separate process.

Re-fetches every non-final CRM subscription from Razorpay and fixes status
drift in case a webhook was missed, then fills missing invoice links. It never
creates, patches or reprices subscriptions. Logs never include keys, secrets
or customer payment details.
"""
import os

os.environ["DIGIDARA_SKIP_AUTO_APP"] = "1"

import signal  # noqa: E402
import time  # noqa: E402

from app import create_app  # noqa: E402
from extensions import db  # noqa: E402
from services import autopay_service, billing_config  # noqa: E402

INTERVAL_SECONDS = max(300, int(os.getenv("BILLING_RECONCILE_INTERVAL_SECONDS", "3600")))
running = True


def stop(*_):
    global running
    running = False


def main():
    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    app = create_app()
    while running:
        with app.app_context():
            try:
                if billing_config.configured():
                    counts = autopay_service.reconcile()
                    app.logger.info("Billing reconcile: %s", counts)
                else:
                    app.logger.error("Billing reconcile skipped: billing is not configured")
            except Exception:
                db.session.rollback()
                app.logger.error("Billing reconcile failed; will retry next cycle")
            finally:
                db.session.remove()
        slept = 0
        while running and slept < INTERVAL_SECONDS:
            time.sleep(5)
            slept += 5


if __name__ == "__main__":
    main()
