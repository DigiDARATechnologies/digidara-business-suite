import base64
import json
import pytest
from flask import Flask, g, jsonify

from services.crypto_service import CryptoService, crypto_service
from services.masking_service import (
    mask_bank_account,
    mask_ifsc,
    mask_pan,
    mask_salary,
    mask_phone,
    mask_email,
)
from services.storage_service import (
    LocalStorageProvider,
    StorageService,
    inspect_magic_bytes,
)
from services.mfa_service import (
    generate_mfa_secret,
    get_totp_uri,
    generate_qr_code_data_uri,
    verify_totp,
    generate_recovery_codes,
    verify_and_consume_recovery_code,
)
import pyotp


def test_crypto_service_aes_256_gcm_envelope():
    svc = CryptoService()
    plaintext = "HDFC000123456789"
    tenant_id = 42
    record_id = 101

    enc = svc.encrypt(plaintext, tenant_id=tenant_id, record_id=record_id, field_name="bank_account")
    assert enc.startswith("v1$")
    assert enc.count("$") == 2
    assert plaintext not in enc

    # Decrypt with correct AAD
    dec = svc.decrypt(enc, tenant_id=tenant_id, record_id=record_id, field_name="bank_account")
    assert dec == plaintext

    # Tampered ciphertext fails
    tampered = enc[:-4] + "AAAA"
    assert svc.decrypt(tampered, tenant_id=tenant_id, record_id=record_id, field_name="bank_account") is None


def test_field_masking_utilities():
    assert mask_bank_account("123456789012") == "••••••••9012"
    assert mask_bank_account("1234") == "••••"
    assert mask_ifsc("HDFC0001234") == "HDFC••••34"
    assert mask_pan("ABCDE1234F") == "ABCDE••••F"
    assert mask_salary(75000.0) == "••••••"
    assert mask_phone("9876543210") == "••••••3210"
    assert mask_email("alex.smith@example.com") == "al••••••••@example.com"


def test_magic_byte_inspection():
    pdf_bytes = b"%PDF-1.4 header bytes here"
    png_bytes = b"\x89PNG\r\n\x1a\n\x00\x00"
    jpg_bytes = b"\xff\xd8\xff\xe0\x00\x10"
    exe_disguised_as_pdf = b"MZ\x90\x00\x03\x00\x00\x00"

    assert inspect_magic_bytes(pdf_bytes, "pdf") == "application/pdf"
    assert inspect_magic_bytes(png_bytes, "png") == "image/png"
    assert inspect_magic_bytes(jpg_bytes, "jpg") == "image/jpeg"
    assert inspect_magic_bytes(exe_disguised_as_pdf, "pdf") is None


def test_storage_service_tenant_isolation(tmp_path):
    storage = StorageService()
    key = storage.build_object_key(tenant_id=7, employee_id=99, file_uuid="abc-123", ext="pdf")
    assert key == "tenants/7/employees/99/abc-123.pdf"


def test_mfa_totp_and_recovery_codes():
    secret = generate_mfa_secret()
    assert len(secret) == 32

    uri = get_totp_uri(secret, "admin@enterprise.com", issuer_name="DigiDARA")
    assert "admin%40enterprise.com" in uri and "DigiDARA" in uri

    qr_uri = generate_qr_code_data_uri(uri)
    assert qr_uri.startswith("data:image/png;base64,")

    # Generate valid current code
    totp = pyotp.TOTP(secret)
    current_code = totp.now()
    assert verify_totp(secret, current_code) is True
    assert verify_totp(secret, "000000") is False

    # Recovery codes
    plain, hashed = generate_recovery_codes(8)
    assert len(plain) == 8
    assert len(hashed) == 8

    # Consume single-use code
    code_to_use = plain[0]
    matched, remaining = verify_and_consume_recovery_code(code_to_use, hashed)
    assert matched is True
    assert len(remaining) == 7

    # Second attempt with same code fails
    matched_again, _ = verify_and_consume_recovery_code(code_to_use, remaining)
    assert matched_again is False


def test_security_headers_present():
    from app import app
    client = app.test_client()
    res = client.get("/api/health")
    assert res.headers.get("X-Content-Type-Options") == "nosniff"
    assert res.headers.get("X-Frame-Options") == "DENY"
    assert res.headers.get("Strict-Transport-Security") == "max-age=31536000; includeSubDomains"
    assert "Content-Security-Policy" in res.headers
    assert res.headers.get("Permissions-Policy") == "camera=(), microphone=(), geolocation=()"
