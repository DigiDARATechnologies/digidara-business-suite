from datetime import datetime
from html import escape
from urllib.parse import urlparse

from flask import current_app

from extensions import db
from models import Tenant, User
from services.account_email_service import configured, send_account_email


def eligible_for_welcome(user):
    if not (
        user
        and user.role == "admin"
        and (user.email_verified_at or not user.email_verification_required)
        and not user.welcome_email_sent_at
    ):
        return False
    owner = (
        User.query
        .filter_by(tenant_id=user.tenant_id, role="admin", is_active=1)
        .order_by(User.created_at.asc(), User.id.asc())
        .first()
    )
    return bool(owner and owner.id == user.id)


def dashboard_url():
    base = str(current_app.config.get("CRM_FRONTEND_URL") or "").rstrip("/")
    parsed = urlparse(base)
    return f"{base}/dashboard" if parsed.scheme in {"http", "https"} and parsed.netloc else ""


def welcome_content(user, tenant):
    first_name = str(user.name or "there").strip().split()[0]
    company_name = str(tenant.name or "your company").strip()
    url = dashboard_url()
    text = (
        f"Hi {first_name},\n\n"
        "A warm welcome to DigiDARA AI Powered CRM — your workspace is ready.\n\n"
        f"{company_name} now has one place to organize leads, follow up at the right time, "
        "and keep the whole team moving together.\n\n"
        "Start by adding your first lead, inviting your team, and configuring your communication channels."
        + (f"\n\nOpen your CRM: {url}" if url else "")
        + "\n\nWe’re delighted to have you with us.\nThe DigiDARA AI Powered CRM Team"
    )
    safe_name = escape(first_name)
    safe_company = escape(company_name)
    safe_url = escape(url, quote=True)
    action = (
        f'<a href="{safe_url}" style="display:inline-block;background:#2563eb;color:#ffffff;'
        'text-decoration:none;font-weight:700;padding:13px 22px;border-radius:9px;">Open your CRM workspace</a>'
        if url else ""
    )
    html = f"""<!doctype html>
<html><body style="margin:0;background:#f4f7fb;font-family:Arial,sans-serif;color:#10213d;">
  <div style="max-width:620px;margin:0 auto;padding:32px 18px;">
    <div style="background:linear-gradient(135deg,#08265d,#1455b8);padding:30px;border-radius:18px 18px 0 0;color:#fff;">
      <div style="font-size:13px;font-weight:700;letter-spacing:1.5px;color:#8fd3ff;">DIGIDARA AI POWERED CRM</div>
      <h1 style="margin:12px 0 8px;font-size:30px;line-height:1.2;">A warm welcome, {safe_name}!</h1>
      <p style="margin:0;color:#dbeafe;font-size:16px;line-height:1.6;">Your {safe_company} workspace is ready to turn conversations into lasting customer relationships.</p>
    </div>
    <div style="background:#fff;padding:30px;border-radius:0 0 18px 18px;box-shadow:0 10px 30px rgba(15,35,70,.08);">
      <p style="font-size:16px;line-height:1.7;margin-top:0;">Everything your team needs is now in one focused place:</p>
      <div style="background:#f8fafc;border:1px solid #e2e8f0;border-radius:12px;padding:18px 20px;margin:20px 0;line-height:1.9;">
        <div>✨ Capture and organize every lead</div>
        <div>🎯 Follow up with clarity and confidence</div>
        <div>🤝 Invite your team with role-based access</div>
        <div>📈 See your pipeline and progress at a glance</div>
      </div>
      <p style="font-size:15px;line-height:1.7;">Start by adding your first lead, inviting your team, and configuring your communication channels.</p>
      <div style="margin:26px 0;">{action}</div>
      <p style="font-size:15px;line-height:1.7;margin-bottom:0;">We’re delighted to have you with us.<br><strong>The DigiDARA AI Powered CRM Team</strong></p>
    </div>
  </div>
</body></html>"""
    return text, html


def send_first_login_welcome(user):
    """Best-effort, one-time welcome for a verified workspace owner."""
    if not eligible_for_welcome(user) or not configured():
        return False
    tenant = db.session.get(Tenant, user.tenant_id)
    if not tenant:
        return False
    text, html = welcome_content(user, tenant)
    try:
        send_account_email(user.email, "Welcome to DigiDARA AI Powered CRM — your workspace is ready", text, html=html)
    except Exception:
        current_app.logger.warning("Tenant welcome email delivery failed user_id=%s", user.id)
        return False
    user.welcome_email_sent_at = datetime.utcnow()
    db.session.commit()
    return True
