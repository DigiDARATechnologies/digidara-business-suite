"""Dedicated production scheduler for HikCentral attendance synchronization."""
import logging
import os
from datetime import datetime
from zoneinfo import ZoneInfo

from apscheduler.schedulers.blocking import BlockingScheduler
from config import Config
from services.sync_service import HikCentralSync

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
logger = logging.getLogger("digidara.scheduler")
APP_TIMEZONE = os.environ.get("APP_TIMEZONE", "Asia/Kolkata")


def sync_hikcentral():
    """N13: Resolve the configured owner tenant explicitly before invoking sync."""
    logger.info("HikCentral automatic synchronization started")
    from db import get_db_connection
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute(
            "SELECT id FROM tenants WHERE slug=%s AND status='ACTIVE'",
            (Config.LEGACY_INTEGRATION_OWNER_SLUG,)
        )
        owner = cursor.fetchone()
    finally:
        cursor.close()
        conn.close()

    if not owner:
        logger.error("HikCentral sync aborted: configured owner tenant '%s' not found", Config.LEGACY_INTEGRATION_OWNER_SLUG)
        return

    success, result = HikCentralSync().sync_data(owner_tenant_id=owner['id'])
    if success:
        logger.info("HikCentral automatic synchronization completed: %s records processed", result)
    else:
        logger.error("HikCentral automatic synchronization failed: %s", result)


def main():
    interval = max(1, int(os.environ.get("HIKCENTRAL_SYNC_INTERVAL_MINUTES", "30")))
    scheduler = BlockingScheduler(timezone=APP_TIMEZONE)
    scheduler.add_job(sync_hikcentral, "interval", minutes=interval, id="hikcentral_sync",
                      replace_existing=True, coalesce=True, max_instances=1,
                      next_run_time=datetime.now(ZoneInfo(APP_TIMEZONE)))
    logger.info("HikCentral scheduler active; interval=%s minutes timezone=%s", interval, APP_TIMEZONE)
    scheduler.start()


if __name__ == "__main__":
    main()
