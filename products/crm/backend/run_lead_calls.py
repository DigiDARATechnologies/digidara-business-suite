"""Run as a supervised separate process. Never starts telephone calls."""
import os
os.environ["DIGIDARA_SKIP_AUTO_APP"] = "1"
import signal
import time
from datetime import datetime, timedelta
from app import create_app
from extensions import db
from models.lead_call import LeadCall
from services.lead_call_analysis import process_one
from services.lead_call_service import reconcile
from services.tely_call_service import TELY_MARKER, process_tely_downloads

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
                # One worker process per CRM installation; jobs also have atomic expiring leases.
                # Tely calls are placed by Tely, never reconciled through Plivo.
                for call in LeadCall.query.filter(LeadCall.ended_at.is_(None), LeadCall.caller_id != TELY_MARKER,
                        LeadCall.created_at < datetime.utcnow() - timedelta(seconds=60)).limit(50).all():
                    reconcile(call)
                    db.session.commit()
                for _ in range(10):
                    if not process_one():
                        break
                process_tely_downloads()
            except Exception:
                db.session.rollback()  # Never log tokens, provider URLs, audio or transcript.
                app.logger.error("Lead call worker failed; will retry")
            finally:
                db.session.remove()
        time.sleep(10)


if __name__ == "__main__":
    main()
