import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
import os
from config import Config

class MailService:
    @staticmethod
    def send_email(to_email, subject, body_html):
        """Sends a secure HTML email using SMTP configuration from .env"""
        
        # 1. Load configuration
        server_host = os.getenv("MAIL_SERVER")
        server_port = int(os.getenv("MAIL_PORT", 587))
        username    = os.getenv("MAIL_USERNAME")
        password    = os.getenv("MAIL_PASSWORD")
        sender      = os.getenv("MAIL_DEFAULT_SENDER", username)

        if not all([server_host, username, password]):
            print("MAIL_NOT_SENT reason=smtp_not_configured")
            return False

        # 2. Prepare the email
        msg = MIMEMultipart()
        msg['From'] = sender
        msg['To'] = to_email
        msg['Subject'] = subject

        # Attach HTML body
        msg.attach(MIMEText(body_html, 'html'))

        try:
            # 3. Connect and Send
            server = smtplib.SMTP(server_host, server_port)
            server.starttls()  # Secure the connection
            server.login(username, password)
            server.send_message(msg)
            server.quit()
            print(f"✅ EMAIL SENT: To {to_email}")
            return True
        except Exception as e:
            print(f"❌ MAIL SENDING FAILED: {str(e)}")
            return False

    @staticmethod
    def send_otp_email(to_email, otp_code):
        """Special template for sending 6-digit OTP codes in the background"""
        subject = "Reset Your Password - DigiDARA People"
        
        html = f"""
        <html>
            <body style="font-family: Arial, sans-serif; background-color: #f4f4f4; padding: 20px;">
                <div style="max-width: 600px; margin: 0 auto; background: #ffffff; padding: 30px; border-radius: 10px; box-shadow: 0 4px 10px rgba(0,0,0,0.1);">
                    <div style="text-align: center; margin-bottom: 30px;">
                        <img src="https://digidara.in/logo.png" alt="DigiDARA Logo" style="height: 60px;">
                        <h1 style="color: #3b82f6; margin-top: 10px;">Security Verification</h1>
                    </div>
                    <p style="font-size: 16px; color: #333;">Hello,</p>
                    <p style="font-size: 16px; color: #333;">We received a request to reset your password. Use the secure 6-digit code below to complete the process:</p>
                    <div style="text-align: center; background: #f8fafc; padding: 20px; border-radius: 8px; margin: 30px 0; border: 1px dashed #cbd5e1;">
                        <span style="font-size: 36px; font-weight: bold; color: #2563eb; letter-spacing: 12px; font-family: 'Courier New', monospace;">{otp_code}</span>
                    </div>
                    <p style="font-size: 14px; color: #64748b;">This code is valid for <b>15 minutes</b> and can only be used once.</p>
                    <p style="font-size: 14px; color: #dc2626;"><b>If you did not request this, please change your account password immediately.</b></p>
                    <hr style="border: 0; border-top: 1px solid #e2e8f0; margin: 40px 0;">
                    <p style="font-size: 11px; color: #94a3b8; text-align: center; line-height: 1.5;">This is an automated security message. Please do not reply.<br>Secure HR Platform by DigiDARA Technologies</p>
                </div>
            </body>
        </html>
        """
        
        # We send this in a separate thread so the website doesn't wait
        import threading
        thread = threading.Thread(target=MailService.send_email, args=(to_email, subject, html))
        thread.start()
        
        return True # Return true immediately because we started the background process
