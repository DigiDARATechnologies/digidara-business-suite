import logging
import signal
import time

from app import create_app
from extensions import db
from services.ai_followup_service import seed_sequence_templates


logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s followup-worker %(message)s")
logger = logging.getLogger("followup-worker")
running = True


def stop_worker(*_args):
    global running
    running = False


def main():
    signal.signal(signal.SIGINT, stop_worker)
    signal.signal(signal.SIGTERM, stop_worker)
    app = create_app()
    interval = int(os.getenv("FOLLOWUP_POLL_SECONDS", "300"))
    
    logger.info("AI followup worker starting...")
    logger.info(f"Configuration: poll_interval={interval}s")
    logger.info(f"Test mode: {os.getenv('AI_FOLLOWUP_TEST_MODE', '0')}")
    
    while running:
        with app.app_context():
            try:
                seed_sequence_templates()
                logger.info("AI followup templates seeded/updated")
            except Exception as e:
                db.session.rollback()
                logger.exception(f"Followup processing failed: {e}")
            finally:
                db.session.remove()
        time.sleep(interval)
    
    logger.info("stopped")


if __name__ == "__main__":
    import os
    main()