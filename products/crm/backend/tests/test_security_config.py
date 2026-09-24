import unittest

from config import validate_security_secrets


class SecurityConfigTestCase(unittest.TestCase):
    def test_insecure_or_missing_secrets_are_rejected(self):
        values = [
            ("", "a-valid-independent-jwt-secret"),
            ("a-valid-independent-session-secret", ""),
            ("dev-secret", "a-valid-independent-jwt-secret"),
            ("a-valid-independent-session-secret", "dev-jwt-secret"),
            ("replace_with_a_random_secret", "replace_with_a_different_random_secret"),
        ]

        for secret_key, jwt_secret_key in values:
            with self.subTest(secret_key=secret_key, jwt_secret_key=jwt_secret_key):
                with self.assertRaisesRegex(RuntimeError, "Secure application secrets are required"):
                    validate_security_secrets(
                        {"SECRET_KEY": secret_key, "JWT_SECRET_KEY": jwt_secret_key}
                    )

    def test_matching_secrets_are_rejected(self):
        shared = "one-secret-must-not-sign-both-token-types"

        with self.assertRaisesRegex(RuntimeError, "must be different"):
            validate_security_secrets({"SECRET_KEY": shared, "JWT_SECRET_KEY": shared})

    def test_independent_secrets_are_accepted(self):
        validate_security_secrets(
            {
                "SECRET_KEY": "session-secret-generated-from-secure-randomness",
                "JWT_SECRET_KEY": "jwt-secret-generated-from-separate-randomness",
            }
        )


if __name__ == "__main__":
    unittest.main()
