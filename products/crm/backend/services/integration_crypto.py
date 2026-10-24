import base64
import hashlib
from cryptography.fernet import Fernet
from flask import current_app

def cipher():
    configured = current_app.config.get("CRM_META_TOKEN_KEY")
    if configured:
        return Fernet(configured.encode())
    secret = current_app.config.get("SECRET_KEY") or ""
    if not secret:
        raise RuntimeError("Integration encryption is not configured")
    return Fernet(base64.urlsafe_b64encode(hashlib.sha256(("crm-whatsapp:" + secret).encode()).digest()))

def encrypt(value):
    return cipher().encrypt(value.encode()).decode()

def decrypt(value):
    return cipher().decrypt(value.encode()).decode()
