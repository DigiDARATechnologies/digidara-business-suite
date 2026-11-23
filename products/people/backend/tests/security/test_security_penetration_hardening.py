import base64
import json
import time
import pytest
from flask import Flask, g, jsonify

from app import app
from services.crypto_service import CryptoService, crypto_service
from services.storage_service import StorageService, inspect_magic_bytes
from services.mfa_service import (
    generate_mfa_secret,
    verify_totp,
    generate_recovery_codes,
    verify_and_consume_recovery_code,
)
from routes.mfa import (
    issue_mfa_challenge_token,
    decode_mfa_challenge_token,
    _is_jti_consumed,
    _consume_jti,
    _is_otp_replayed,
    _record_used_otp,
)
import pyotp


@pytest.fixture
def client():
    app.config["TESTING"] = True
    with app.test_client() as client:
        yield client


# ==============================================================================
# PHASE 2: MFA SECURITY & PENETRATION TESTS
# ==============================================================================

def test_mfa_challenge_token_structure_and_expiry():
    token = issue_mfa_challenge_token(user_id=10, membership_id=20)
    claims = decode_mfa_challenge_token(token)
    assert claims["user_id"] == 10
    assert claims["membership_id"] == 20
    assert claims["purpose"] == "mfa_challenge"
    assert "jti" in claims
    assert claims["exp"] > claims["iat"]


def test_mfa_challenge_token_replay_protection():
    token = issue_mfa_challenge_token(user_id=15, membership_id=25)
    claims = decode_mfa_challenge_token(token)
    jti = claims["jti"]

    assert not _is_jti_consumed(jti)
    # Simulate first consumption
    _consume_jti(jti, expire_at=time.time() + 300)
    # Second check must detect replay
    assert _is_jti_consumed(jti)


def test_mfa_otp_replay_prevention():
    user_id = 999
    time_step = int(time.time() // 30)

    assert not _is_otp_replayed(user_id, time_step)
    _record_used_otp(user_id, time_step)
    assert _is_otp_replayed(user_id, time_step)


def test_mfa_recovery_codes_single_use_lifecycle():
    plain, hashed = generate_recovery_codes(4)
    code = plain[0]

    # First use succeeds and updates remaining list
    ok, remaining = verify_and_consume_recovery_code(code, hashed)
    assert ok is True
    assert len(remaining) == 3

    # Replay of the exact same code fails
    ok_again, _ = verify_and_consume_recovery_code(code, remaining)
    assert ok_again is False


# ==============================================================================
# PHASE 3: MULTI-TENANT ISOLATION TESTS
# ==============================================================================

def test_multi_tenant_cross_tenant_aad_tamper_rejection():
    """Tenant A's ciphertext injected into Tenant B must fail decryption due to AAD mismatch."""
    svc = CryptoService()
    secret_value = "ACCOUNT-TENANT-A-SECRET-9999"

    # Encrypted under Tenant A
    cipher_a = svc.encrypt(secret_value, tenant_id=1, record_id=100, field_name="bank_account")
    assert cipher_a is not None

    # Attempt to decrypt under Tenant B
    decrypted_b = svc.decrypt(cipher_a, tenant_id=2, record_id=200, field_name="bank_account")
    # Must reject cross-tenant ciphertext substitution
    assert decrypted_b is None


def test_multi_tenant_storage_key_isolation():
    storage = StorageService()
    key_a = storage.build_object_key(tenant_id=101, employee_id=5, file_uuid="uuid-1", ext="pdf")
    key_b = storage.build_object_key(tenant_id=102, employee_id=5, file_uuid="uuid-1", ext="pdf")

    assert key_a.startswith("tenants/101/")
    assert key_b.startswith("tenants/102/")
    assert key_a != key_b


# ==============================================================================
# PHASE 4: ENCRYPTION AT REST (AES-256-GCM) INTEGRITY TESTS
# ==============================================================================

def test_aes_256_gcm_ciphertext_tampering():
    svc = CryptoService()
    plain = "TOP-SECRET-FINANCIALS"
    enc = svc.encrypt(plain, tenant_id=7, record_id=42, field_name="basic_salary")

    parts = enc.split("$")
    assert len(parts) == 3
    version, nonce_b64, ct_b64 = parts

    # Tamper with 1 byte of ciphertext
    ct_bytes = bytearray(base64.b64decode(ct_b64))
    ct_bytes[0] ^= 0xFF
    tampered_ct = f"{version}${nonce_b64}${base64.b64encode(ct_bytes).decode('utf-8')}"

    # Must raise or return None safely
    assert svc.decrypt(tampered_ct, tenant_id=7, record_id=42, field_name="basic_salary") is None


def test_aes_256_gcm_wrong_key_fails_cleanly():
    key1 = b"\x01" * 32
    key2 = b"\x02" * 32
    svc1 = CryptoService(master_key=key1)
    svc2 = CryptoService(master_key=key2)

    enc = svc1.encrypt("CONFIDENTIAL", tenant_id=5, record_id=10, field_name="pan")
    dec = svc2.decrypt(enc, tenant_id=5, record_id=10, field_name="pan")
    assert dec is None


# ==============================================================================
# PHASE 5: STORAGE SECURITY & TRAVERSAL PREVENTION
# ==============================================================================

def test_storage_path_traversal_prevention(tmp_path):
    from services.storage_service import LocalStorageProvider
    provider = LocalStorageProvider(root_dir=str(tmp_path))

    with pytest.raises(ValueError, match="Path traversal"):
        provider.put_object("../../etc/passwd", b"evil", "text/plain")

    with pytest.raises(ValueError, match="Path traversal"):
        provider.get_object("../../../windows/win.ini")


def test_storage_magic_byte_disguised_executable():
    windows_exe = b"MZ\x90\x00\x03\x00\x00\x00\x04\x00\x00\x00"
    detected = inspect_magic_bytes(windows_exe, declared_ext="pdf")
    assert detected is None, "Executable disguised as PDF must not be identified as PDF"


# ==============================================================================
# PHASE 6, 7 & 8: AUDIT & SECURITY HEADERS
# ==============================================================================

def test_security_headers_hsts_csp_permissions(client):
    res = client.get("/api/health")
    assert res.status_code == 200
    headers = res.headers

    assert headers.get("X-Content-Type-Options") == "nosniff"
    assert headers.get("X-Frame-Options") == "DENY"
    assert "max-age=31536000" in headers.get("Strict-Transport-Security", "")
    assert "default-src 'self'" in headers.get("Content-Security-Policy", "")
    assert "camera=(), microphone=(), geolocation=()" in headers.get("Permissions-Policy", "")
