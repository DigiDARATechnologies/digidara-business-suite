import hashlib
import hmac
import os

_ITERATIONS = 260_000
_SCHEME = "pbkdf2_sha256"


def hash_password(password: str) -> str:
    salt = os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, _ITERATIONS)
    return f"{_SCHEME}${_ITERATIONS}${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        scheme, iterations_str, salt_hex, digest_hex = stored_hash.split("$")
    except ValueError:
        return False
    if scheme != _SCHEME:
        return False
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), bytes.fromhex(salt_hex), int(iterations_str))
    return hmac.compare_digest(digest.hex(), digest_hex)


def hash_reset_token(raw_token: str) -> str:
    # Reset tokens are looked up by their hash, like an API key, so a DB read
    # never exposes a usable token.
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()
