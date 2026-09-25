"""Do-not-call suppression keys.

BUG-011: the suppression list is keyed on a hash of the phone number, but the
opt-out was hashed from the customer's stored spelling and the dial check from
whatever spelling the dial path supplied, with no normalisation. `09384283226`,
`9384283226`, `+91 93842 83226` and `919384283226` are one number but four
hashes, so an opt-out recorded on one customer row did not stop a call placed
against another row (or a sheet/CRM request) written differently.

Both sides now derive the key from one canonical form. New opt-outs are stored
under the canonical hash; the dial-time check also looks for every common
spelling of the same Indian mobile, so opt-outs already stored under a raw
spelling keep working without a backfill.
"""

import hashlib
import re


def _digits(value) -> str:
    return re.sub(r"\D+", "", str(value or ""))


def canonical_digits(phone) -> str:
    """Digits-only canonical form: country code included, no trunk prefix.

    09384283226 / 9384283226 / +91 93842 83226 / 0091 9384283226 -> 919384283226
    (numbers that are not Indian mobiles keep their digits as given)."""
    digits = _digits(phone)
    if digits.startswith("00"):
        digits = digits[2:]
    if len(digits) == 11 and digits.startswith("0"):
        digits = digits[1:]
    if len(digits) == 10:
        return "91" + digits
    return digits


def phone_variants(phone) -> set:
    """Every digit spelling under which this number may have been stored."""
    raw = _digits(phone)
    canonical = canonical_digits(phone)
    variants = {raw, canonical}
    if len(canonical) == 12 and canonical.startswith("91"):
        national = canonical[2:]
        variants |= {national, "0" + national, "91" + national, "0091" + national}
    return {variant for variant in variants if variant}


def _sha256(digits: str) -> str:
    return hashlib.sha256(digits.encode("utf-8")).hexdigest()


def suppression_hash(phone) -> str:
    """The key new opt-outs are written under."""
    return _sha256(canonical_digits(phone))


def suppression_hashes(phone) -> list:
    """Every key an opt-out for this number may be stored under (canonical first)."""
    canonical = suppression_hash(phone)
    return [canonical] + sorted(_sha256(v) for v in phone_variants(phone) if _sha256(v) != canonical)
