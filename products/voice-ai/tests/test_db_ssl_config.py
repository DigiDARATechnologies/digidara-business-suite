import os
import unittest
from unittest.mock import patch

from app.database.db import _ssl_config


class DatabaseSslConfigTests(unittest.TestCase):
    def test_defaults_to_no_ssl_for_local_mysql(self):
        with patch.dict(os.environ, {"DB_SSL_CA": "", "DB_SSL_REQUIRED": ""}, clear=False):
            self.assertIsNone(_ssl_config())

    def test_explicit_ca_path_is_used_verbatim(self):
        with patch.dict(os.environ, {"DB_SSL_CA": "/etc/ssl/provider-ca.pem"}, clear=False):
            self.assertEqual(_ssl_config(), {"ca": "/etc/ssl/provider-ca.pem"})

    def test_ssl_required_alone_uses_the_public_ca_bundle(self):
        with patch.dict(os.environ, {"DB_SSL_CA": "", "DB_SSL_REQUIRED": "true"}, clear=False):
            config = _ssl_config()
        self.assertIsNotNone(config)
        self.assertTrue(config["ca"].endswith(".pem"))

    def test_explicit_ca_path_takes_priority_over_ssl_required(self):
        with patch.dict(
            os.environ,
            {"DB_SSL_CA": "/etc/ssl/provider-ca.pem", "DB_SSL_REQUIRED": "true"},
            clear=False,
        ):
            self.assertEqual(_ssl_config(), {"ca": "/etc/ssl/provider-ca.pem"})


if __name__ == "__main__":
    unittest.main()
