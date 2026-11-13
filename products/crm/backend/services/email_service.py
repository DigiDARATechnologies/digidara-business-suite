import smtplib
import ssl
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from models import CompanySettings
from routes.utils import current_tenant_id
from services.integration_service import integration_config


def email_credentials(tenant_id=None):
    tenant_id = tenant_id if tenant_id is not None else current_tenant_id()
    settings = CompanySettings.query.filter_by(tenant_id=tenant_id).first()
    configured = integration_config("gmail", tenant_id=tenant_id)

    # Customer email must use only this workspace. Platform account email
    # has its own service and must not imply a workspace Gmail connection.
    # Prefer a complete workspace-specific pair. Incomplete local values must
    # never be combined with a password belonging to another sender.
    candidates = [
        configured,
        {
            "from_email": settings.gmail_address if settings else "",
            "app_password": settings.gmail_app_password if settings else "",
        },
    ]
    source = next((item for item in candidates if item.get("from_email") and item.get("app_password")), {})
    host = source.get("smtp_host") or "smtp.gmail.com"
    user = source.get("from_email") or ""
    password = source.get("app_password") or ""
    try:
        port = int(source.get("smtp_port") or 587)
    except (TypeError, ValueError):
        port = 587
    use_tls = source.get("use_tls", True)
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
        if port == 465:
            server_factory = lambda: smtplib.SMTP_SSL(host, port, timeout=30, context=ssl.create_default_context())
        else:
            server_factory = lambda: smtplib.SMTP(host, port, timeout=30)
        with server_factory() as server:
            if use_tls and port != 465:
                server.starttls(context=ssl.create_default_context())
            server.login(user, password)
            server.sendmail(user, [to], msg.as_string())
        return {"ok": True}
    except Exception as exc:
        detail = str(exc).strip() or type(exc).__name__
        if isinstance(exc, (smtplib.SMTPServerDisconnected, ConnectionError)) or "connection unexpectedly closed" in detail.lower():
            detail = "Email server closed the connection before confirming delivery. Verify the Gmail app password and allow outbound SMTP access to smtp.gmail.com."
        return {"ok": False, "error": detail}
