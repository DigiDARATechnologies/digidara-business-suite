"""One policy for all new passwords: 8–72 UTF-8 bytes (bcrypt limit)."""
PASSWORD_ERROR = 'Password must contain 8 to 72 UTF-8 bytes.'


def valid_password(value):
    return isinstance(value, str) and 8 <= len(value.encode('utf-8')) <= 72


def hash_password(value):
    if not valid_password(value):
        raise ValueError(PASSWORD_ERROR)
    import bcrypt
    return bcrypt.hashpw(value.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
