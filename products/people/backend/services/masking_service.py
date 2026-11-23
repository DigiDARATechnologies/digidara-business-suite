from typing import Optional, Union


def mask_bank_account(account: Optional[str]) -> str:
    if not account:
        return ""
    clean = str(account).strip()
    if len(clean) <= 4:
        return "•" * len(clean)
    return "•" * (len(clean) - 4) + clean[-4:]


def mask_ifsc(ifsc: Optional[str]) -> str:
    if not ifsc:
        return ""
    clean = str(ifsc).strip().upper()
    if len(clean) <= 4:
        return "••••"
    # Show first 4 (bank code) and last 2, mask the rest
    prefix = clean[:4]
    suffix = clean[-2:] if len(clean) >= 6 else clean[-1]
    return f"{prefix}••••{suffix}"


def mask_pan(pan: Optional[str]) -> str:
    if not pan:
        return ""
    clean = str(pan).strip().upper()
    if len(clean) <= 5:
        return "•" * len(clean)
    # Standard PAN is 10 chars: ABCDE1234F -> ABCDE••••F
    return clean[:5] + "••••" + clean[-1:]


def mask_salary(amount: Union[float, int, str, None]) -> str:
    if amount is None or amount == "":
        return "••••"
    return "••••••"


def mask_phone(phone: Optional[str]) -> str:
    if not phone:
        return ""
    clean = str(phone).strip()
    if len(clean) <= 4:
        return "••••"
    return "•" * (len(clean) - 4) + clean[-4:]


def mask_email(email: Optional[str]) -> str:
    if not email or "@" not in email:
        return ""
    user, domain = email.split("@", 1)
    if len(user) <= 2:
        masked_user = user[0] + "•"
    else:
        masked_user = user[:2] + "•" * (len(user) - 2)
    return f"{masked_user}@{domain}"
