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

    def attempt(attempt_port, attempt_tls):
        stage = "connect"
        try:
            if attempt_port == 465:
                server_factory = lambda: smtplib.SMTP_SSL(host, attempt_port, timeout=30, context=ssl.create_default_context())
            else:
                server_factory = lambda: smtplib.SMTP(host, attempt_port, timeout=30)
            with server_factory() as server:
                if attempt_tls and attempt_port != 465:
                    stage = "starttls"
                    server.starttls(context=ssl.create_default_context())
                stage = "login"
                server.login(user, password)
                stage = "send"
                server.sendmail(user, [to], msg.as_string())
            return None, None
        except Exception as exc:
            return exc, stage

    exc, stage = attempt(port, use_tls)
    if exc is None:
        return {"ok": True, "smtp_port": port}

    # Some hosting providers block or prematurely close Gmail's STARTTLS route.
    # Retry with Gmail's implicit-TLS route only before message submission starts,
    # so an ambiguous send failure can never create a duplicate email.
    detail = str(exc).strip() or type(exc).__name__
    connection_failure = (
        isinstance(exc, (smtplib.SMTPServerDisconnected, ConnectionError, TimeoutError))
        or "connection unexpectedly closed" in detail.lower()
    )
    if host.lower() == "smtp.gmail.com" and port == 587 and stage != "send" and connection_failure:
        fallback_exc, _ = attempt(465, True)
        if fallback_exc is None:
            return {"ok": True, "smtp_port": 465, "fallback": True}
        exc = fallback_exc
        detail = str(exc).strip() or type(exc).__name__

    if host.lower() == "smtp.gmail.com" and (
        isinstance(exc, (smtplib.SMTPServerDisconnected, ConnectionError, TimeoutError))
        or "connection unexpectedly closed" in detail.lower()
    ):
        detail = "Gmail did not accept the SMTP connection. Verify the Gmail app password and allow outbound SMTP access to smtp.gmail.com on ports 587 or 465."
    return {"ok": False, "error": detail}
