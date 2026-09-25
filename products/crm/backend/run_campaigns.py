import logging
import signal
import time
import threading
from contextlib import contextmanager

from app import create_app
from extensions import db
from services.campaign_service import process_due_campaigns


logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s campaign-worker %(message)s")
logger = logging.getLogger("campaign-worker")

# Worker state management
class WorkerState:
    def __init__(self):
        self.running = True
        self.shutdown_requested = False
        self.currently_processing = False
        self.processing_lock = threading.Lock()
        self.shutdown_complete = threading.Event()
    
    def request_shutdown(self):
        """Request graceful shutdown"""
        self.shutdown_requested = True
        self.running = False
    
    def is_processing(self):
        """Check if currently processing campaigns"""
        with self.processing_lock:
            return self.currently_processing
    
    def set_processing(self, processing):
        """Set processing state"""
        with self.processing_lock:
            self.currently_processing = processing
    
    def wait_for_completion(self, timeout=30):
        """Wait for current processing to complete"""
        start_time = time.time()
        while self.is_processing() and (time.time() - start_time) < timeout:
            time.sleep(0.1)
        return not self.is_processing()

worker_state = WorkerState()


@contextmanager
def campaign_lock(app):
    """Context manager for MySQL campaign worker lock with proper cleanup"""
    lock_connection = None
    lock_cursor = None
    lock_acquired = False
    
    try:
        with app.app_context():
            if db.engine.dialect.name in {"mysql", "mariadb"}:
                lock_connection = db.engine.raw_connection()
                lock_cursor = lock_connection.cursor()
                # Try to acquire lock with timeout of 0 (non-blocking)
                lock_cursor.execute("SELECT GET_LOCK('digidara_campaign_worker', 0)")
                lock_result = lock_cursor.fetchone()[0]
                
                if lock_result != 1:
                    logger.error("another campaign worker owns the database lock; exiting")
                    raise RuntimeError("Lock acquisition failed")
                
                lock_acquired = True
                logger.info("MySQL campaign worker lock acquired")
        
        yield lock_connection, lock_cursor
        
    finally:
        if lock_cursor and lock_connection and lock_acquired:
            try:
                with app.app_context():
                    lock_cursor.execute("SELECT RELEASE_LOCK('digidara_campaign_worker')")
                    lock_result = lock_cursor.fetchone()[0]
                    logger.info(f"MySQL campaign worker lock released (result: {lock_result})")
            except Exception as e:
                logger.error(f"Error releasing MySQL lock: {e}")
            finally:
                lock_cursor.close()
                lock_connection.close()


def graceful_shutdown(signum, frame):
    """Handle shutdown signals gracefully"""
    signal_name = signal.Signals(signum).name if hasattr(signal, 'Signals') else str(signum)
    logger.info(f"Received {signal_name} signal, initiating graceful shutdown...")
    
    worker_state.request_shutdown()
    
    # Wait for current processing to complete
    if worker_state.is_processing():
        logger.info("Waiting for current campaign processing to complete...")
        if worker_state.wait_for_completion(timeout=30):
            logger.info("Current processing completed gracefully")
        else:
            logger.warning("Shutdown timeout reached, forcing exit")
    
    worker_state.shutdown_complete.set()


def signal_handler(signum, frame):
    """Signal handler that runs in separate thread to avoid blocking"""
    # Run graceful shutdown in separate thread to avoid signal handler issues
    shutdown_thread = threading.Thread(target=graceful_shutdown, args=(signum, frame))
    shutdown_thread.daemon = True
    shutdown_thread.start()


def main():
    # Setup signal handlers for graceful shutdown
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    
    app = create_app()
    interval = app.config["CAMPAIGN_WORKER_INTERVAL_SECONDS"]
    
    logger.info("Campaign worker starting...")
    logger.info(f"Configuration: send_enabled={app.config['CAMPAIGN_SEND_ENABLED']}, interval={interval}s")
    logger.info(f"Batch size: {app.config['CAMPAIGN_BATCH_SIZE']}, Max retries: {app.config['CAMPAIGN_MAX_RETRIES']}")
    
    try:
        with campaign_lock(app) as (lock_connection, lock_cursor):
            logger.info("Campaign worker started successfully")
            
            while worker_state.running:
                if worker_state.shutdown_requested:
                    logger.info("Shutdown requested, exiting main loop")
                    break
                
                worker_state.set_processing(True)
                
                with app.app_context():
                    try:
                        result = process_due_campaigns()
                        if result.get("processed"):
                            logger.info(f"Processed {result['processed']} campaigns, {result.get('campaigns', 0)} total")
                    except Exception as e:
                        db.session.rollback()
                        logger.exception(f"Campaign processing failed: {e}")
                    finally:
                        db.session.remove()
                
                worker_state.set_processing(False)
                
                # Check for shutdown request before sleeping
                if worker_state.shutdown_requested:
                    logger.info("Shutdown requested, skipping sleep interval")
                    break
                
                time.sleep(interval)
    
    except RuntimeError as e:
        if "Lock acquisition failed" in str(e):
            logger.error("Exiting due to lock acquisition failure")
            return 1
        else:
            logger.exception(f"Unexpected error in main loop: {e}")
            return 1
    
    except Exception as e:
        logger.exception(f"Fatal error in campaign worker: {e}")
        return 1
    
    finally:
        # Ensure any final cleanup
        logger.info("Campaign worker shutdown complete")
        worker_state.shutdown_complete.set()
    
    return 0


if __name__ == "__main__":
    exit_code = main()
    logger.info(f"Campaign worker exiting with code {exit_code}")
    exit(exit_code)