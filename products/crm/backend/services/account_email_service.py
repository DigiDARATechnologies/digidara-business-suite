import ssl
import smtplib
from email.message import EmailMessage
from flask import current_app

def setting(key, default=None):
    return current_app.config.get("CRM_ACCOUNT_"+key) or current_app.config.get(key, default)

def configured():
    return all(setting(key) for key in ('SMTP_HOST','SMTP_USER','SMTP_PASS'))

def send_account_email(recipient, subject, text, html=None):
    if not configured():
        raise RuntimeError('Account email is not configured.')
    msg=EmailMessage();msg['Subject']=subject;msg['From']=setting('SMTP_FROM_EMAIL') or setting('SMTP_USER');msg['To']=recipient;msg.set_content(text)
    if html:
        msg.add_alternative(html, subtype='html')
    port=int(setting('SMTP_PORT',587));context=ssl.create_default_context()
    if port==465:
        server=smtplib.SMTP_SSL(setting('SMTP_HOST'),port,timeout=20,context=context)
    else:
        server=smtplib.SMTP(setting('SMTP_HOST'),port,timeout=20)
    with server:
        if port!=465: server.starttls(context=context)
        server.login(setting('SMTP_USER'),setting('SMTP_PASS'));server.send_message(msg)
