import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.mime.image import MIMEImage
import os
import re
from html import escape
from config import Config
from pathlib import Path

class MailService:
    LOGO_CONTENT_ID = "digidara-logo"

    @staticmethod
    def _logo_path():
        return Path(__file__).resolve().parent.parent / "assets" / "DD logo.jpg"

    @staticmethod
    def _render_template(title, intro, content_html, security_note):
        """Render the shared, email-client-friendly DigiDARA People layout."""
        return f"""<!doctype html>
<html lang="en">
  <body style="margin:0;background:#f1f5f9;font-family:Arial,sans-serif;color:#0f172a;">
    <table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="background:#f1f5f9;padding:32px 12px;">
      <tr><td align="center">
        <table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="max-width:600px;background:#ffffff;border:1px solid #e2e8f0;border-radius:20px;overflow:hidden;box-shadow:0 12px 30px rgba(15,23,42,.08);">
          <tr><td style="padding:28px 32px;text-align:center;background:linear-gradient(135deg,#0755b5,#0f766e);">
            <img src="cid:{MailService.LOGO_CONTENT_ID}" width="72" alt="DigiDARA" style="display:block;margin:0 auto 14px;max-height:72px;">
            <div style="font-size:13px;font-weight:700;letter-spacing:2px;color:#dbeafe;text-transform:uppercase;">DigiDARA People</div>
            <h1 style="margin:8px 0 0;font-size:26px;line-height:1.25;color:#ffffff;">{escape(title)}</h1>
          </td></tr>
          <tr><td style="padding:32px;">
            <p style="margin:0 0 22px;font-size:16px;line-height:1.65;color:#334155;">{escape(intro)}</p>
            {content_html}
            <div style="margin-top:26px;padding:14px 16px;border-radius:12px;background:#fff7ed;border:1px solid #fed7aa;font-size:13px;line-height:1.55;color:#9a3412;">
              <strong>Security notice:</strong> {escape(security_note)}
            </div>
          </td></tr>
          <tr><td style="padding:20px 32px;text-align:center;background:#f8fafc;border-top:1px solid #e2e8f0;font-size:12px;line-height:1.6;color:#64748b;">
            This is an automated message. Please do not reply.<br>
            Secure HR Platform by DigiDARA Technologies
          </td></tr>
        </table>
      </td></tr>
    </table>
  </body>
</html>"""

    @staticmethod
    def send_email(to_email, subject, body_html):
        """Sends a secure HTML email using SMTP configuration from .env"""
        
        # 1. Load configuration
        server_host = os.getenv("MAIL_SERVER", "").strip()
        username = os.getenv("MAIL_USERNAME", "").strip().replace("\\@", "@")
        # Google displays App Passwords in four groups. Whitespace is visual only.
        password = "".join(os.getenv("MAIL_PASSWORD", "").strip().strip("\"'").split())
        configured_sender = os.getenv("MAIL_DEFAULT_SENDER", "").strip().replace("\\@", "@")
        sender = configured_sender or username

        try:
            server_port = int(os.getenv("MAIL_PORT", "587").strip())
        except ValueError:
            print("MAIL_NOT_SENT reason=invalid_smtp_port")
            return False

        if not all([server_host, username, password]):
            print("MAIL_NOT_SENT reason=smtp_not_configured")
            return False
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", username):
            print("MAIL_NOT_SENT reason=invalid_smtp_username")
            return False
        if server_host.lower() == "smtp.gmail.com":
            # Gmail requires the authenticated address as the message sender.
            sender = username
            if len(password) != 16:
                print("MAIL_NOT_SENT reason=invalid_google_app_password_length")
                return False

        # 2. Prepare the email
        msg = MIMEMultipart("related")
        msg['From'] = sender
        msg['To'] = to_email
        msg['Subject'] = subject

        # Attach HTML body
        msg.attach(MIMEText(body_html, 'html'))
        logo_path = MailService._logo_path()
        if logo_path.is_file():
            with logo_path.open("rb") as logo_file:
                logo = MIMEImage(logo_file.read(), _subtype="jpeg")
            logo.add_header("Content-ID", f"<{MailService.LOGO_CONTENT_ID}>")
            logo.add_header("Content-Disposition", "inline", filename="DD-logo.jpg")
            msg.attach(logo)

        try:
            # 3. Connect and Send
            server = smtplib.SMTP(server_host, server_port, timeout=10)
            server.starttls()  # Secure the connection
            server.login(username, password)
            server.send_message(msg)
            server.quit()
            print("MAIL_SENT")
            return True
        except Exception as e:
            print("MAIL_NOT_SENT reason=smtp_error")
            return False

    @staticmethod
    def send_otp_email(to_email, otp_code):
        """Send the password-reset OTP using the shared branded template."""
        subject = "Reset Your Password - DigiDARA People"
        safe_otp = escape(str(otp_code))
        content = f"""
          <div style="padding:22px;text-align:center;background:#f8fafc;border:1px dashed #94a3b8;border-radius:14px;">
            <div style="margin-bottom:8px;font-size:12px;font-weight:700;letter-spacing:1.5px;color:#64748b;text-transform:uppercase;">Verification code</div>
            <div style="font-family:'Courier New',monospace;font-size:36px;font-weight:700;letter-spacing:10px;color:#0755b5;">{safe_otp}</div>
          </div>
          <p style="margin:18px 0 0;text-align:center;font-size:14px;color:#64748b;">This code expires in <strong>15 minutes</strong> and can only be used once.</p>
        """
        html = MailService._render_template(
            "Password reset verification",
            "We received a request to reset your password. Enter the verification code below to continue.",
            content,
            "If you did not request this reset, ignore this email and do not share the code.",
        )
        # Return the actual SMTP result so the UI never claims an email was sent
        # when authentication or delivery failed.
        return MailService.send_email(to_email, subject, html)

    @staticmethod
    def send_activation_email(to_email, activation_url):
        """Send a one-time employee account activation link."""
        safe_url = escape(str(activation_url), quote=True)
        content = f"""
          <div style="text-align:center;margin:28px 0;">
            <a href="{safe_url}" style="display:inline-block;padding:14px 24px;border-radius:12px;background:#0f766e;color:#ffffff;text-decoration:none;font-size:16px;font-weight:700;">Set password and activate account</a>
          </div>
          <p style="margin:0;text-align:center;font-size:14px;line-height:1.6;color:#64748b;">This private activation link expires in <strong>24 hours</strong>.</p>
        """
        html = MailService._render_template(
            "Activate your employee account",
            "Welcome to DigiDARA People. Your employee account is ready; create your password to activate access.",
            content,
            "If you were not expecting this invitation, do not open the activation link and contact your administrator.",
        )
        return MailService.send_email(
            to_email, "Activate your DigiDARA People account", html
        )
