"""Enterprise password policy shared by every route that sets a password.

Rules (NIST 800-63B informed, plus the complexity the security roadmap asks
for): 12-128 characters, upper- and lower-case letters, a digit and a symbol,
not a known breached password, not a trivially decorated common word, and not
built from the account's own email/login.

The policy is only enforced when a password is *set*; existing accounts keep
signing in with their current password and adopt the policy on next change.
"""

import re
from functools import lru_cache
from pathlib import Path


MIN_LENGTH = 12
MAX_LENGTH = 128
POLICY_MESSAGE = (
    "Password must be 12-128 characters and include upper- and lower-case "
    "letters, a number and a symbol."
)
BREACH_LIST_PATH = Path(__file__).with_name("breached_passwords.txt")
# Words that stay guessable however many digits/symbols are bolted on.
COMMON_BASE_WORDS = {
    "password", "passw", "pass", "admin", "administrator", "welcome", "qwerty",
    "qwertyuiop", "asdfgh", "letmein", "iloveyou", "changeme", "default",
    "login", "user", "test", "digidara", "crm", "abc", "abcdef", "secret",
}


@lru_cache(maxsize=1)
def breached_passwords():
    """Top-100k breached passwords (SecLists, xato-net) of 10+ characters.

    Shorter entries are omitted: even with up to two symbols stripped (see
    ``_breach_candidates``) they could never satisfy the 12-character rule.
    """
    try:
        lines = BREACH_LIST_PATH.read_text(encoding="utf-8").splitlines()
    except OSError:
        return frozenset()
    return frozenset(
        line.strip().lower() for line in lines if line.strip() and not line.startswith("#")
    )


def _breach_candidates(lowered):
    # Breach corpora are overwhelmingly lower-case alphanumerics, so also test
    # the password with decorative symbols removed ("Qwertyuiop12!!" etc.).
    return {lowered, re.sub(r"[^a-z0-9]", "", lowered)}


def password_policy_error(password, *, email=None, login_id=None, name=None):
    """Return a user-facing reason the password is rejected, or ``None``."""
    if not isinstance(password, str):
        return POLICY_MESSAGE
    if len(password) < MIN_LENGTH or len(password) > MAX_LENGTH:
        return POLICY_MESSAGE
    if not (
        re.search(r"[a-z]", password)
        and re.search(r"[A-Z]", password)
        and re.search(r"\d", password)
        and re.search(r"[^A-Za-z0-9]", password)
    ):
        return POLICY_MESSAGE
    lowered = password.lower()
    if _breach_candidates(lowered) & breached_passwords():
        return "This password has appeared in a known data breach. Choose a different password."
    if re.sub(r"[^a-z]", "", lowered) in COMMON_BASE_WORDS:
        return "This password is too easy to guess. Avoid common words such as 'password' or 'admin'."
    if re.search(r"(.)\1{3,}", password):
        return "Password must not repeat the same character four or more times in a row."
    personal = set()
    if email and "@" in str(email):
        personal.add(str(email).split("@", 1)[0].lower())
    if login_id:
        personal.add(str(login_id).lower())
    for part in re.split(r"\s+", str(name or "")):
        personal.add(part.lower())
    if any(len(token) >= 4 and token in lowered for token in personal):
        return "Password must not contain your name, email or login ID."
    return None
