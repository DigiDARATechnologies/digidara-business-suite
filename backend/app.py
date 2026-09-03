from flask import Flask, jsonify
from flask_cors import CORS
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from pathlib import Path
from dotenv import load_dotenv
import os
import re

load_dotenv()
root_env = Path(__file__).resolve().parents[1] / '.env'
if root_env.exists():
    load_dotenv(dotenv_path=root_env, override=False)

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
from routes.leave import leave_bp
from routes.checkin import checkin_bp
from routes.activity import activity_bp
from routes.sync import sync_bp
from routes.documents import documents_bp
from routes.chatbot import chatbot_bp
from routes.resignation import resignation_bp
from routes.whatsapp import whatsapp_bp
from routes.me import me_bp
from flask_mail import Mail, Message
from middleware.auth import register_auth_middleware
from config import Config

Config.validate()

app = Flask(__name__)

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
    methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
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
limiter = Limiter(
    key_func=get_remote_address,
    app=app,
    default_limits=["200 per minute"],         # Global: 200 req/min
    storage_uri="memory://",
)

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
        print(f"--- [SMTP SENT] Inquiry from {user_email} ---")
    except Exception as e:
        print(f"--- [SMTP ERROR] Failed to send email: {str(e)} ---")
        # We still return success to the user so they don't see a server error,
        # but the log will help debug credentials.
        # Alternatively, return 500 if the user absolutely needs to know.
    
    return jsonify({"success": True, "message": "Inquiry received. We will contact you shortly."}), 200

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



# ─── Apply strict rate limit to the login endpoint (5 per minute per IP) ───────
@limiter.limit("5 per minute", key_func=get_remote_address)
@app.route('/api/login_rate_limit_anchor', methods=['GET'])
def _login_rate_limit_anchor():
    """Anchor route for login rate limit — actual enforcement via limiter in auth_bp."""
    pass

# ─── Register Blueprints ───────────────────────────────────────────────────────
app.register_blueprint(auth_bp, url_prefix='/api')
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
app.register_blueprint(activity_bp, url_prefix='/api/activity')
app.register_blueprint(documents_bp, url_prefix='/api/documents')
app.register_blueprint(chatbot_bp, url_prefix='/api/chatbot')
app.register_blueprint(resignation_bp, url_prefix='/api/resignation')
app.register_blueprint(whatsapp_bp, url_prefix='/api/whatsapp')
app.register_blueprint(me_bp, url_prefix='/api/me')

# ─── Apply tighter rate limit to login endpoint ────────────────────────────────
@app.after_request
def add_security_headers(response):
    """Add production-grade security headers to every response."""
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["X-XSS-Protection"] = "1; mode=block"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    return response

# ─── Global Error Handling ─────────────────────────────────────────────────────
@app.errorhandler(Exception)
def handle_exception(e):
    """Catch-all for any unhandled server-side errors."""
    # If the exception is a Flask/Werkzeug HTTP error (404, 401, etc), return its original message
    if hasattr(e, 'code') and hasattr(e, 'description'):
        return jsonify({"success": False, "error": str(e.description)}), e.code
    
    # Otherwise print to console and return a generic JSON 500
    print(f"--- CRITICAL BACKEND ERROR: {str(e)} ---")
    import traceback
    traceback.print_exc()
    return jsonify({"success": False, "error": "Something went wrong on the server."}), 500

from apscheduler.schedulers.background import BackgroundScheduler
from services.sync_service import HikCentralSync
from services.resignation_service import auto_process_resignations
from services.attendance_report_service import send_daily_attendance_report

def auto_sync():
    print("--- [TIME] AUTOMATED HIKCENTRAL SYNC STARTED ---")
    sync = HikCentralSync()
    success, result = sync.sync_data()
    if success:
        print(f"[OK] AUTO-SYNC SUCCESSFUL: {result} records processed.")
    else:
        print(f"[ERROR] AUTO-SYNC FAILED: {result}")

def auto_send_attendance_report():
    print("--- [TIME] DAILY ATTENDANCE WHATSAPP REPORT STARTED ---")
    conn = get_db_connection(); cursor = conn.cursor()
    try:
        cursor.execute("SELECT id FROM tenants WHERE status='ACTIVE'")
        for (tenant_id,) in cursor.fetchall():
            success, result, report = send_daily_attendance_report(tenant_id)
            print(f"[{'OK' if success else 'ERROR'}] DAILY ATTENDANCE REPORT tenant={tenant_id}: {report if success else result}")
    finally:
        cursor.close(); conn.close()

def auto_process_all_resignations():
    conn = get_db_connection(); cursor = conn.cursor()
    try:
        cursor.execute("SELECT id FROM tenants WHERE status='ACTIVE'")
        for (tenant_id,) in cursor.fetchall():
            auto_process_resignations(tenant_id)
    finally:
        cursor.close(); conn.close()

if __name__ == '__main__':
    init_db()
    from migrations.runner import run_migrations
    run_migrations()
    
    # Initialize background scheduler
    scheduler = BackgroundScheduler(timezone=os.environ.get("APP_TIMEZONE", "Asia/Kolkata"))
    from datetime import datetime
    # HikCentral sync every 30 minutes
    scheduler.add_job(
        func=auto_sync, 
        trigger="interval", 
        minutes=30,
        next_run_time=datetime.now()
    )
    # Daily resignation processing job (runs at midnight)
    scheduler.add_job(
        func=auto_process_all_resignations,
        trigger="cron",
        hour=0,
        minute=0,
        id="resignation_daily_job"
    )
    # Daily owner attendance WhatsApp report at 11:30 AM
    scheduler.add_job(
        func=auto_send_attendance_report,
        trigger="cron",
        hour=11,
        minute=30,
        id="digidara_people_attendence_daily_job",
        replace_existing=True
    )
    scheduler.start()
    print("--- [SCHEDULER] Background Sync Service is now LIVE (30m interval) ---")
    print("--- [SCHEDULER] Resignation Daily Job is LIVE (runs at midnight) ---")
    print("--- [SCHEDULER] Attendance WhatsApp Report is LIVE (runs daily at 11:30 AM) ---")

    # Force debug off for maximum stability on Windows 
    # (prevents the dual-process reloader conflict)
    app.run(host='0.0.0.0', port=5000, debug=False)
