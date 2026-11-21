"""Generate the Super Admin console login for the server .env file.

    docker exec -it crm-test-backend python scripts/set_super_admin_password.py

It asks for a username and a password (typed twice, never shown) and prints
three lines to paste into the backend .env file. Only a one-way argon2 hash
of the password is printed; the password itself is never stored anywhere.
After saving .env, recreate the backend so it reads the new values.
"""
import base64
import getpass
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from argon2 import PasswordHasher  # noqa: E402

from services.password_policy import password_policy_error  # noqa: E402


def main() -> int:
    username = input("Super Admin username: ").strip()
    if len(username) < 3:
        print("Username must be at least 3 characters.")
        return 1
    password = getpass.getpass("Super Admin password: ")
    problem = password_policy_error(password, login_id=username)
    if problem:
        print(problem)
        return 1
    if getpass.getpass("Type the password again: ") != password:
        print("The passwords do not match.")
        return 1
    encoded = base64.b64encode(PasswordHasher().hash(password).encode()).decode()
    print("\nAdd these lines to the backend .env file (replace any old ones):\n")
    print(f"SUPER_ADMIN_USERNAME={username}")
    print(f"SUPER_ADMIN_PASSWORD_HASH_B64={encoded}")
    print("SUPER_ADMIN_UNLOCK_MINUTES=30")
    print("\nThen restart the backend. Changing these values locks every open Super Admin session.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
