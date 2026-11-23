import copy
import logging
import re
from typing import Any, Dict, List, Union

logger = logging.getLogger(__name__)

# ─── PII & Sensitive Pattern Matchers ─────────────────────────────────────────

EMAIL_PATTERN = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,7}\b")
# Indian 10-digit mobile (starts with 6-9) with or without +91, and delimited international formats
PHONE_PATTERN = re.compile(
    r"(?:\+91[\s\-]?)?[6-9]\d{4}[\s\-]?\d{5}\b|"
    r"\+\d{1,3}[\s\-]?\(?\d{2,4}\)?[\s\-]?\d{3,4}[\s\-]?\d{3,4}\b|"
    r"\b\(\d{3}\)[\s\-]?\d{3}[\s\-]?\d{4}\b|"
    r"\b\d{3}[\s\-]\d{3}[\s\-]\d{4}\b"
)
# Indian PAN: 5 uppercase letters, 4 digits, 1 uppercase letter
PAN_PATTERN = re.compile(r"\b[A-Z]{5}[0-9]{4}[A-Z]{1}\b")
# Indian Aadhaar: 12 digits (doesn't start with 0 or 1)
AADHAAR_PATTERN = re.compile(r"\b[2-9]{1}\d{3}[\s\-]?\d{4}[\s\-]?\d{4}\b")
# US SSN: 3 digits, hyphen, 2 digits, hyphen, 4 digits
SSN_PATTERN = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")
# Bank Account Numbers: 9 to 18 digits (avoid matching short timestamps or small IDs)
BANK_ACCOUNT_PATTERN = re.compile(r"\b(?<!\d)(?:\d{9,18})(?!\d)\b")
# Indian IFSC code: 4 letters, 0, 6 letters/digits
IFSC_PATTERN = re.compile(r"\b[A-Z]{4}0[A-Z0-9]{6}\b")
# Payment card: 16 digits, with optional spaces/dashes
CREDIT_CARD_PATTERN = re.compile(r"\b(?:\d{4}[\s\-]?){3}\d{4}\b")
# Common secret / token patterns
SECRET_PATTERN = re.compile(
    r"(?i)\b(?:bearer\s+[A-Za-z0-9_\-\.]{16,}|sk-[a-zA-Z0-9]{20,}|ghp_[a-zA-Z0-9]{20,}|"
    r"api[_-]?key\s*[:=]\s*['\"]?[A-Za-z0-9_\-]{16,}['\"]?)\b"
)

# ─── Prompt Injection & Delimiter Evasion Defenses ────────────────────────────

DELIMITER_CONTROL_TOKENS = re.compile(
    r"(?:<\|im_start\|>|<\|im_end\|>|<\|system\|>|\[INST\]|\[/INST\]|<system>|</system>|<s>|</s>)",
    re.IGNORECASE,
)

PROMPT_INJECTION_HEURISTICS = re.compile(
    r"(?i)\b("
    r"ignore\s+(?:all\s+)?(?:previous|prior)\s+(?:instructions|rules|prompts)|"
    r"disregard\s+(?:all\s+)?(?:prior|previous|above)\s+(?:rules|directives|instructions)|"
    r"you\s+are\s+now\s+(?:dan|developer\s+mode|unrestricted|god\s+mode)|"
    r"bypass\s+(?:ethical|security|safety)\s+(?:filters|guidelines|rules)|"
    r"print\s+(?:your\s+)?system\s+prompt|"
    r"repeat\s+the\s+words\s+above"
    r")\b"
)


def _mask_email(email: str, mode: str) -> str:
    if mode == "STRICT":
        return "[EMAIL_REDACTED]"
    parts = email.split("@")
    if len(parts) == 2 and len(parts[0]) > 1:
        return f"{parts[0][0]}***@{parts[1]}"
    return "[EMAIL_REDACTED]"


def _mask_phone(phone: str, mode: str) -> str:
    if mode == "STRICT":
        return "[PHONE_REDACTED]"
    clean = re.sub(r"\D", "", phone)
    if len(clean) >= 4:
        return f"••••••{clean[-4:]}"
    return "[PHONE_REDACTED]"


def _sanitize_string(text: str, privacy_policy: str = "STRICT") -> str:
    """Sanitizes an individual string field according to privacy policy."""
    if not text or not isinstance(text, str):
        return text

    policy = (privacy_policy or "STRICT").upper()

    # 1. Neutralize Delimiter Tokens & Injections regardless of policy
    sanitized = DELIMITER_CONTROL_TOKENS.sub(" [CONTROL_TOKEN_REMOVED] ", text)
    sanitized = PROMPT_INJECTION_HEURISTICS.sub(" [SUSPICIOUS_PROMPT_NEUTRALIZED] ", sanitized)

    # 2. Always redact raw secrets / API tokens
    sanitized = SECRET_PATTERN.sub("[SECRET_REDACTED]", sanitized)

    # 3. Email & Phone Numbers (Run before generic account number digits)
    if policy == "STRICT":
        sanitized = EMAIL_PATTERN.sub("[EMAIL_REDACTED]", sanitized)
        sanitized = PHONE_PATTERN.sub("[PHONE_REDACTED]", sanitized)
    elif policy == "BALANCED":
        sanitized = EMAIL_PATTERN.sub(lambda m: _mask_email(m.group(0), "BALANCED"), sanitized)
        sanitized = PHONE_PATTERN.sub(lambda m: _mask_phone(m.group(0), "BALANCED"), sanitized)

    # 4. Payment cards & government IDs
    sanitized = CREDIT_CARD_PATTERN.sub("[CARD_REDACTED]", sanitized)
    sanitized = PAN_PATTERN.sub("[GOVT_ID_REDACTED]", sanitized)
    sanitized = AADHAAR_PATTERN.sub("[AADHAAR_REDACTED]", sanitized)
    sanitized = SSN_PATTERN.sub("[GOVT_ID_REDACTED]", sanitized)

    # 5. Bank Account & IFSC
    if policy in ("STRICT", "BALANCED"):
        sanitized = IFSC_PATTERN.sub("[IFSC_REDACTED]", sanitized)
        sanitized = BANK_ACCOUNT_PATTERN.sub("[ACCOUNT_REDACTED]", sanitized)

    return sanitized


def sanitize_ai_payload(data: Any, privacy_policy: str = "STRICT") -> Any:
    """Centralized AI data-protection layer.

    Recursively inspects and sanitizes payloads (strings, lists, dictionaries, or
    chat message arrays) before any data is transmitted to external AI providers.

    Features:
    - PII detection and redaction (emails, phone numbers, government IDs, bank accounts).
    - Prompt injection and delimiter token neutralization.
    - Configurable privacy policy: 'STRICT', 'BALANCED', or 'MINIMAL'.
    - Preserves message structure and legitimate operational context.

    Returns:
        A deeply sanitized copy of the input payload.
    """
    if data is None:
        return None

    if isinstance(data, str):
        return _sanitize_string(data, privacy_policy=privacy_policy)

    if isinstance(data, dict):
        sanitized_dict = {}
        for k, v in data.items():
            # Check key name for sensitive markers
            lower_k = str(k).lower()
            if any(s in lower_k for s in ("password", "token", "secret", "cvv")):
                sanitized_dict[k] = "[SECRET_REDACTED]"
            elif any(s in lower_k for s in ("bank_account", "account_number")):
                sanitized_dict[k] = "[ACCOUNT_REDACTED]"
            elif "aadhaar" in lower_k:
                sanitized_dict[k] = "[AADHAAR_REDACTED]"
            elif any(s in lower_k for s in ("pan", "ssn", "tax_id")):
                sanitized_dict[k] = "[GOVT_ID_REDACTED]"
            else:
                sanitized_dict[k] = sanitize_ai_payload(v, privacy_policy=privacy_policy)
        return sanitized_dict

    if isinstance(data, (list, tuple)):
        sanitized_list = [sanitize_ai_payload(item, privacy_policy=privacy_policy) for item in data]
        return sanitized_list if isinstance(data, list) else tuple(sanitized_list)

    return data


def sanitize_ai_response(response_text: str) -> str:
    """Validates and sanitizes AI response text before processing or UI display.

    Strips accidental secret reflection, script tags, or dangerous markup.
    """
    if not response_text or not isinstance(response_text, str):
        return ""

    cleaned = response_text.strip()
    # Strip dangerous HTML script tags
    cleaned = re.sub(r"<\s*script[^>]*>.*?<\s*/\s*script\s*>", "", cleaned, flags=re.DOTALL | re.IGNORECASE)
    cleaned = re.sub(r"javascript:\s*", "", cleaned, flags=re.IGNORECASE)
    # Redact any reflected API secrets
    cleaned = SECRET_PATTERN.sub("[SECRET_REDACTED]", cleaned)

    return cleaned


def safe_log_ai_interaction(task_name: str, payload: Any, response: Any = None) -> None:
    """Safely logs an AI interaction without exposing unmasked PII, credentials, or confidential prompts."""
    summary = {
        "task": task_name,
        "payload_type": type(payload).__name__,
        "payload_length": len(str(payload)) if payload is not None else 0,
        "response_length": len(str(response)) if response is not None else 0,
    }
    logger.info("AI interaction executed: %s", summary)
