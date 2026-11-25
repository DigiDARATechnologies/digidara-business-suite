from flask import Flask, jsonify, g
from flask_cors import CORS
from pathlib import Path
from dotenv import load_dotenv
import os
import re

load_dotenv()
root_env = Path(__file__).resolve().parents[1] / '.env'
if root_env.exists():
    load_dotenv(dotenv_path=root_env, override=False)

from rate_limits import limiter, register_rate_limit_handler
from db import init_db
from routes.employees import employees_bp
from routes.attendance import attendance_bp
from routes.approvals import approvals_bp
from routes.payroll import payroll_bp
from routes.settings import settings_bp, company_bp
from routes.payments import payments_bp
from routes.notifications import notifications_bp
from routes.admin_payroll import admin_payroll_bp
from routes.auth import auth_bp
from routes.google_auth import google_auth_bp
from routes.leave import leave_bp
from routes.checkin import checkin_bp
from routes.activity import activity_bp
from routes.sync import sync_bp
from routes.integrations import integrations_bp
from routes.documents import documents_bp
from routes.chatbot import chatbot_bp
from routes.resignation import resignation_bp
from routes.whatsapp import whatsapp_bp
from routes.me import me_bp
from routes.departments import departments_bp
from routes.policies import policies_bp
from routes.admin_ai import admin_ai_bp
from routes.ai import ai_bp
from routes.platform import platform_bp
from routes.razorpay_test import razorpay_test_bp
from routes.family import family_bp
from routes.work_requests import work_requests_bp
from routes.salary_register import salary_register_bp
from flask_mail import Mail, Message
from middleware.auth import register_auth_middleware
from config import Config
from runtime import TrustedProxyMiddleware, register_request_observability, register_error_handlers, install_log_redaction

Config.validate()
install_log_redaction()

app = Flask(__name__)
app.wsgi_app = TrustedProxyMiddleware(app.wsgi_app, Config.TRUSTED_PROXY_CIDRS, Config.TRUSTED_PROXY_HOPS)
register_request_observability(app)
register_error_handlers(app)

# ─── Security: Restrict CORS to known origins ─────────────────────────────────
_raw_origins = os.environ.get(
    "CORS_ORIGINS",
    "http://localhost:5173,http://localhost:5174,http://localhost:5175,http://localhost:3000,http://127.0.0.1:5173,http://127.0.0.1:5174"
)
ALLOWED_ORIGINS = [o.strip() for o in _raw_origins.split(",") if o.strip()]

CORS(
    app,
    origins=ALLOWED_ORIGINS,
    supports_credentials=True,
    allow_headers=["Content-Type", "Authorization"],
    methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
)

# ─── Mail Configuration ────────────────────────────────────────────────────────
app.config['MAIL_SERVER'] = os.environ.get('MAIL_SERVER', 'smtp.gmail.com')
app.config['MAIL_PORT'] = int(os.environ.get('MAIL_PORT', 587))
app.config['MAIL_USE_TLS'] = os.environ.get('MAIL_USE_TLS', 'true').lower() == 'true'
app.config['MAIL_USERNAME'] = os.environ.get('MAIL_USERNAME')
app.config['MAIL_PASSWORD'] = os.environ.get('MAIL_PASSWORD')
app.config['MAIL_DEFAULT_SENDER'] = os.environ.get('MAIL_DEFAULT_SENDER')

mail = Mail(app)

# ─── Rate Limiting ─────────────────────────────────────────────────────────────
limiter.init_app(app)
register_rate_limit_handler(app)

# ─── Register JWT Auth Middleware ──────────────────────────────────────────────
register_auth_middleware(app)

# ─── Public Contact Form API ──────────────────────────────────────────────────
@app.route('/api/contact', methods=['POST'])
@limiter.limit("5 per minute")
def contact_form():
    from flask import request
    data = request.get_json(silent=True) or {}
    user_email = str(data.get('email', '')).strip()
    phone = str(data.get('phone', '')).strip()
    if not user_email or not phone:
        return jsonify({"success": False, "error": "Email and phone number are required"}), 400

    phone_digits = re.sub(r"\D", "", phone)
    if len(phone_digits) < 7 or len(phone_digits) > 15:
        return jsonify({"success": False, "error": "Enter a valid phone number"}), 400
    
    name = data.get('name', 'N/A')
    company = data.get('company', 'N/A')
    message = data.get('message', 'N/A')

    # Send a real email via SMTP
    try:
        msg = Message(
            subject=f"New Inquiry from {name} ({company})",
            recipients=[app.config['MAIL_DEFAULT_SENDER']], # Send to your own inbox
            body=f"You have a new contact form submission:\n\n"
                 f"Name: {name}\n"
                 f"Email: {user_email}\n"
                 f"Phone: {phone}\n"
                 f"Company: {company}\n"
                 f"Message:\n{message}"
        )
        mail.send(msg)
        delivered = True
        print("CONTACT_MAIL_SENT")
    except Exception as e:
        delivered = False
        print("CONTACT_MAIL_UNAVAILABLE")
        # We still return success to the user so they don't see a server error,
        # but the log will help debug credentials.
        # Alternatively, return 500 if the user absolutely needs to know.
    
    return jsonify({"success": True, "message": "Inquiry received.", "notification_sent": delivered}), 200

# ─── Health check and index endpoints ──────────────────────────────────────────
@app.route('/', methods=['GET'])
def index():
    return jsonify({
        "success": True, 
        "message": "DigiDARA People Backend is running. Please access the application via the frontend at http://localhost:5173."
    }), 200

@app.route('/api', methods=['GET'])
def api_index():
    return jsonify({
        "success": True, 
        "message": "DigiDARA People API version 1.0.0"
    }), 200

@app.route('/api/health', methods=['GET'])
def health_check():
    return jsonify({"status": "ok", "message": "Backend is running"}), 200


@app.route('/api/ready', methods=['GET'])
def readiness_check():
    from db import get_db_connection
    from services.runtime_readiness import check
    ready, reason = check(get_db_connection)
    return jsonify({"status": "ready" if ready else "unavailable", "reason": reason}), 200 if ready else 503



# ─── Register Blueprints ───────────────────────────────────────────────────────
app.register_blueprint(auth_bp, url_prefix='/api')
app.register_blueprint(google_auth_bp, url_prefix='/api')
app.register_blueprint(employees_bp, url_prefix='/api/employees')
app.register_blueprint(attendance_bp, url_prefix='/api/attendance')
app.register_blueprint(approvals_bp, url_prefix='/api/approvals')
app.register_blueprint(payroll_bp, url_prefix='/api/payroll')
app.register_blueprint(settings_bp, url_prefix='/api/settings')
app.register_blueprint(company_bp, url_prefix='/api/company')
app.register_blueprint(payments_bp, url_prefix='/api/payments')
app.register_blueprint(notifications_bp, url_prefix='/api/notifications')
app.register_blueprint(admin_payroll_bp, url_prefix='/api/admin/payroll')
app.register_blueprint(leave_bp, url_prefix='/api/leave')
app.register_blueprint(checkin_bp, url_prefix='/api')
app.register_blueprint(sync_bp, url_prefix='/api/sync')
app.register_blueprint(integrations_bp, url_prefix='/api/integrations')
app.register_blueprint(activity_bp, url_prefix='/api/activity')
app.register_blueprint(documents_bp, url_prefix='/api/documents')
app.register_blueprint(chatbot_bp, url_prefix='/api/chatbot')
app.register_blueprint(resignation_bp, url_prefix='/api/resignation')
app.register_blueprint(whatsapp_bp, url_prefix='/api/whatsapp')
app.register_blueprint(me_bp, url_prefix='/api/me')
app.register_blueprint(departments_bp, url_prefix='/api/departments')
app.register_blueprint(policies_bp, url_prefix='/api/policies')
app.register_blueprint(admin_ai_bp, url_prefix='/api/admin-ai')
app.register_blueprint(ai_bp, url_prefix='/api/ai')
app.register_blueprint(platform_bp, url_prefix='/api/platform')
from routes.billing import billing_bp
from routes.mfa import mfa_bp
from routes.audit import audit_bp
from routes.ai_features import ai_features_bp
app.register_blueprint(billing_bp, url_prefix='/api/billing')
app.register_blueprint(mfa_bp, url_prefix='/api')
app.register_blueprint(audit_bp, url_prefix='/api')
app.register_blueprint(ai_features_bp, url_prefix='/api/ai')
app.register_blueprint(razorpay_test_bp, url_prefix='/api/razorpay-test')
app.register_blueprint(family_bp, url_prefix='/api/family')
app.register_blueprint(work_requests_bp, url_prefix='/api/work-requests')
app.register_blueprint(salary_register_bp, url_prefix='/api/salary-register')

# ─── Apply tighter rate limit and enterprise security headers ─────────────────
@app.after_request
def add_security_headers(response):
    """Add enterprise-grade security headers to every response."""
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["X-XSS-Protection"] = "1; mode=block"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; "
        "script-src 'self' 'unsafe-inline'; "
        "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
        "font-src 'self' data: https://fonts.gstatic.com; "
        "img-src 'self' data: blob: https:; "
        "connect-src 'self'; "
        "frame-ancestors 'none'; "
        "object-src 'none';"
    )
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    return response

# ─── Global Error Handling ─────────────────────────────────────────────────────
@app.errorhandler(Exception)
def handle_exception(e):
    """Catch-all for any unhandled server-side errors."""
    # If the exception is a Flask/Werkzeug HTTP error (404, 401, etc), return its original message
    if hasattr(e, 'code') and hasattr(e, 'description'):
        return jsonify({"success": False, "error": str(e.description)}), e.code
    
    # Otherwise print to console and return a generic JSON 500
    app.logger.error("request_failed request_id=%s error_type=%s", getattr(g,'request_id','unavailable'), type(e).__name__)
    return jsonify({"success": False, "error": "Something went wrong on the server."}), 500

# Compatibility wrappers use the dedicated scheduler's durable execution path.
from scheduler import (sync_hikcentral as auto_sync,
                       auto_send_attendance_report,
                       auto_process_all_resignations)

if __name__ == '__main__':
    init_db()
    app.run(host='0.0.0.0', port=5000, debug=False)
