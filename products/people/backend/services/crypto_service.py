import base64
import logging
import os
import secrets
from typing import Dict, Optional, Union
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.exceptions import InvalidTag

logger = logging.getLogger(__name__)

DEFAULT_KEY_VERSION = "v1"


def generate_encryption_key() -> str:
    """Generates a cryptographically secure 256-bit AES key encoded as a URL-safe base64 string."""
    return base64.b64encode(secrets.token_bytes(32)).decode("utf-8")


def _decode_key_bytes(raw_key: Union[str, bytes]) -> bytes:
    """Safely decodes a 256-bit (32 bytes) key from base64, hex, or raw bytes."""
    if isinstance(raw_key, bytes):
        if len(raw_key) == 32:
            return raw_key
        raw_key = raw_key.decode("utf-8", errors="ignore")

    raw_str = str(raw_key).strip()
    try:
        decoded = base64.b64decode(raw_str)
        if len(decoded) == 32:
            return decoded
    except Exception:
        pass

    try:
        decoded = bytes.fromhex(raw_str)
        if len(decoded) == 32:
            return decoded
    except Exception:
        pass

    # Pad or hash to 32 bytes if length mismatch
    import hashlib
    return hashlib.sha256(raw_str.encode("utf-8")).digest()


def _derive_or_get_master_key(version: str = "v1") -> bytes:
    """Retrieve 256-bit encryption key from environment variable.

    Checks:
    1. FIELD_ENCRYPTION_KEY_{version.upper()}
    2. FIELD_ENCRYPTION_KEY (for default v1)
    In production environments, fails closed if no explicit key is configured.
    """
    env = os.environ.get("APP_ENV", os.environ.get("FLASK_ENV", "development")).lower()
    v_env_key = f"FIELD_ENCRYPTION_KEY_{version.upper()}"
    raw_key = os.environ.get(v_env_key) or (os.environ.get("FIELD_ENCRYPTION_KEY") if version == "v1" else None)

    if raw_key:
        return _decode_key_bytes(raw_key)

    if env in ("production", "prod"):
        raise RuntimeError(
            f"FIELD_ENCRYPTION_KEY for version '{version}' must be explicitly configured in production; "
            "derived or fallback encryption keys are strictly prohibited."
        )

    # Deterministic fallback derivation for local testing and development only
    fallback_seed = os.environ.get("SECRET_KEY") or os.environ.get("JWT_SECRET") or "digidara-dev-field-encryption-master-seed"
    import hashlib
    return hashlib.sha256(f"crypto_master_{version}_{fallback_seed}".encode("utf-8")).digest()


class CryptoService:
    """Application-Layer Envelope Encryption using AES-256-GCM with Key Versioning.

    Provides:
    - Authenticated encryption using AES-256-GCM.
    - Unique 96-bit nonces per operation.
    - Domain-bound Authenticated Additional Data (AAD) binding tenant and record context.
    - Key versioning (v1, v2, etc.) and safe zero-downtime key rotation.
    - Tag authentication and tampering rejection.

    Envelope Format: {version}${nonce_b64}${ciphertext_tag_b64}
    """

    def __init__(self, master_key: Optional[bytes] = None, current_version: str = DEFAULT_KEY_VERSION):
        self.current_version = os.environ.get("CURRENT_KEY_VERSION", current_version)
        self.key_ring: Dict[str, bytes] = {}
        self.ciphers: Dict[str, AESGCM] = {}

        # Initialize primary key
        initial_key = master_key or _derive_or_get_master_key(self.current_version)
        self.register_key(self.current_version, initial_key)

        # Check for any secondary version keys in environment (e.g. FIELD_ENCRYPTION_KEY_V2)
        for v_num in range(1, 10):
            v_tag = f"v{v_num}"
            if v_tag not in self.key_ring:
                env_val = os.environ.get(f"FIELD_ENCRYPTION_KEY_{v_tag.upper()}")
                if env_val:
                    self.register_key(v_tag, _decode_key_bytes(env_val))

    def register_key(self, version: str, key_bytes: Union[str, bytes]) -> None:
        """Registers a key version in the active key ring."""
        clean_bytes = _decode_key_bytes(key_bytes)
        self.key_ring[version] = clean_bytes
        self.ciphers[version] = AESGCM(clean_bytes)

    def _build_aad(self, tenant_id: Union[int, str, None], record_id: Union[int, str, None], field_name: str) -> bytes:
        t_str = str(tenant_id) if tenant_id is not None else "0"
        r_str = str(record_id) if record_id is not None else "0"
        return f"tenant:{t_str}:rec:{r_str}:field:{field_name.lower()}".encode("utf-8")

    def encrypt(
        self,
        plaintext: Union[str, int, float, None],
        tenant_id: Union[int, str, None] = None,
        record_id: Union[int, str, None] = None,
        field_name: str = "general",
        key_version: Optional[str] = None
    ) -> Optional[str]:
        """Encrypts plaintext with AES-256-GCM and binds to AAD."""
        if plaintext is None or plaintext == "":
            return None

        str_val = str(plaintext)
        target_version = key_version or self.current_version

        # Avoid double encryption under the same version
        if str_val.startswith(f"{target_version}$") and str_val.count("$") == 2:
            return str_val

        if target_version not in self.ciphers:
            self.register_key(target_version, _derive_or_get_master_key(target_version))

        cipher = self.ciphers[target_version]
        nonce = secrets.token_bytes(12)  # 96-bit unique nonce
        aad = self._build_aad(tenant_id, record_id, field_name)

        ciphertext_and_tag = cipher.encrypt(nonce, str_val.encode("utf-8"), aad)

        nonce_b64 = base64.b64encode(nonce).decode("utf-8")
        ct_b64 = base64.b64encode(ciphertext_and_tag).decode("utf-8")

        return f"{target_version}${nonce_b64}${ct_b64}"

    def decrypt(
        self,
        ciphertext_package: Optional[str],
        tenant_id: Union[int, str, None] = None,
        record_id: Union[int, str, None] = None,
        field_name: str = "general"
    ) -> Optional[str]:
        """Decrypts and authenticates ciphertext with AES-256-GCM and verifies AAD."""
        if not ciphertext_package:
            return None

        # Check if legacy unencrypted plaintext
        if not (isinstance(ciphertext_package, str) and "$" in ciphertext_package and ciphertext_package.count("$") == 2):
            return str(ciphertext_package)

        parts = ciphertext_package.split("$")
        version, nonce_b64, ct_b64 = parts[0], parts[1], parts[2]

        if version not in self.ciphers:
            try:
                self.register_key(version, _derive_or_get_master_key(version))
            except Exception:
                raise ValueError(f"Key version '{version}' is not registered in the key ring")

        cipher = self.ciphers[version]

        try:
            nonce = base64.b64decode(nonce_b64)
            ciphertext_and_tag = base64.b64decode(ct_b64)
            aad = self._build_aad(tenant_id, record_id, field_name)

            decrypted_bytes = cipher.decrypt(nonce, ciphertext_and_tag, aad)
            return decrypted_bytes.decode("utf-8")
        except InvalidTag:
            logger.warning(
                "SECURITY ALERT: AES-GCM ciphertext tampering or AAD mismatch detected for field %s (tenant=%s, record=%s)",
                field_name, tenant_id, record_id
            )
            # Retry with relaxed record_id=None for pending records
            if record_id is not None:
                try:
                    relaxed_aad = self._build_aad(tenant_id, None, field_name)
                    decrypted_bytes = cipher.decrypt(nonce, ciphertext_and_tag, relaxed_aad)
                    return decrypted_bytes.decode("utf-8")
                except Exception:
                    pass
            return None
        except Exception as e:
            logger.error("Decryption failed for field %s (tenant=%s, record=%s): %s", field_name, tenant_id, record_id, e)
            return None

    def rotate_key(
        self,
        ciphertext_package: Optional[str],
        tenant_id: Union[int, str, None] = None,
        record_id: Union[int, str, None] = None,
        field_name: str = "general",
        target_version: str = "v2"
    ) -> Optional[str]:
        """Rotates an existing encrypted envelope to a new key version with a fresh nonce.

        Decodes using the version specified in the envelope, authenticates the tag,
        and re-encrypts under target_version.
        """
        if not ciphertext_package:
            return None

        decrypted = self.decrypt(ciphertext_package, tenant_id=tenant_id, record_id=record_id, field_name=field_name)
        if decrypted is None:
            logger.error("Cannot rotate key: Decryption failed for field %s", field_name)
            return None

        return self.encrypt(
            decrypted,
            tenant_id=tenant_id,
            record_id=record_id,
            field_name=field_name,
            key_version=target_version
        )

    def blind_index(self, value: Optional[str], purpose: str = "general") -> Optional[str]:
        """Compute deterministic keyed HMAC-SHA256 blind index for searching encrypted fields."""
        if not value:
            return None
        import hashlib
        import hmac
        normalized = str(value).strip().lower()
        raw_key = os.environ.get("BLIND_INDEX_KEY")
        key = _decode_key_bytes(raw_key) if raw_key else _derive_or_get_master_key(DEFAULT_KEY_VERSION)
        return hmac.new(key, f"blind:{purpose}:{normalized}".encode("utf-8"), hashlib.sha256).hexdigest()

    def generate_tenant_dek(self) -> bytes:
        return secrets.token_bytes(32)

    def wrap_tenant_dek(self, raw_dek: bytes, tenant_id: int, key_version: str = DEFAULT_KEY_VERSION) -> str:
        encoded_dek = base64.b64encode(raw_dek).decode("utf-8")
        return self.encrypt(encoded_dek, tenant_id=tenant_id, record_id=tenant_id, field_name="tenant_dek", key_version=key_version)

    def unwrap_tenant_dek(self, wrapped_dek: str, tenant_id: int) -> Optional[bytes]:
        decoded = self.decrypt(wrapped_dek, tenant_id=tenant_id, record_id=tenant_id, field_name="tenant_dek")
        return base64.b64decode(decoded) if decoded else None


# Global singleton instance
crypto_service = CryptoService()
