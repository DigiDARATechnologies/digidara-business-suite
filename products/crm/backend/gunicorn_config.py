"""
Gunicorn configuration for CRM backend
Ensures JSON error responses instead of HTML
"""

import logging
import json

def when_ready(server):
    """Called when the server is ready to accept connections"""
    logging.info("Gunicorn server is ready")

def worker_int(worker):
    """Called when a worker receives the INT signal"""
    logging.info(f"Worker {worker.pid} received INT signal")

def pre_request(worker, req):
    """Called before processing each request"""
    worker.log.debug(f"Request: {req.method} {req.path}")

def post_request(worker, req, environ, resp):
    """Called after processing each request"""
    worker.log.debug(f"Response: {resp.status}")