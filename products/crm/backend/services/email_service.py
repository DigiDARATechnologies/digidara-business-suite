import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from flask import current_app
from extensions import db
from models import CompanySettings
from routes.utils import current_tenant_id
from services.integration_service import integration_config


def email_credentials(tenant_id=None):
    tenant_id = tenant_id if tenant_id is not None else current_tenant_id()
    settings = CompanySettings.query.filter_by(tenant_id=tenant_id).first()
    configured = integration_config("gmail", tenant_id=tenant_id)
    host = configured.get("smtp_host") or (current_app.config.get("SMTP_HOST") if tenant_id == 1 else "") or "smtp.gmail.com"
    user = configured.get("from_email") or (settings.gmail_address if settings else "") or (current_app.config.get("SMTP_USER") if tenant_id == 1 else "")
    password = configured.get("app_password") or (settings.gmail_app_password if settings else "") or (current_app.config.get("SMTP_PASS") if tenant_id == 1 else "")
    try:
        port = int(configured.get("smtp_port") or current_app.config.get("SMTP_PORT", 587))
    except (TypeError, ValueError):
        port = 587
    use_tls = configured.get("use_tls", True)
    if isinstance(use_tls, str):
        use_tls = use_tls.strip().lower() in {"1", "true", "yes", "on"}
    return host, user, str(password or "").replace(" ", ""), port, bool(use_tls)


def send_email(to, subject, html, tenant_id=None):
    host, user, password, port, use_tls = email_credentials(tenant_id)
    if not host or not user or not password:
        return {"ok": False, "skipped": True, "error": "Gmail address and app password are required in Settings > Integrations."}
    if not to:
        return {"ok": False, "skipped": True, "error": "Recipient email address is required."}
    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"] = user
    msg["To"] = to
    msg.attach(MIMEText(html, "html"))
    try:
        with smtplib.SMTP(host, port, timeout=30) as server:
            if use_tls:
                server.starttls()
            server.login(user, password)
            server.sendmail(user, [to], msg.as_string())
        return {"ok": True}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}
