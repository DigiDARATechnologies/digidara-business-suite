import re
import unittest
from pathlib import Path


class NginxRedactionTests(unittest.TestCase):
    def test_both_proxy_patches_omit_bearer_paths_and_keep_routing(self):
        directory = Path(__file__).resolve().parents[2] / "deploy"
        for filename, upstream in (("nginx-host-inbound-redaction.patch", "http://127.0.0.1:18080"),
                                   ("nginx-frontend-inbound-redaction.patch", "http://backend:5002")):
            patch = (directory / filename).read_text()
            fmt = re.search(r"log_format crm_inbound_safe '([^']+)'", patch).group(1)
            self.assertNotRegex(fmt, r"\$(?:request(?:_uri)?|uri|args|http_\w+)\b")
            self.assertIn("$request_method", fmt)
            self.assertIn("if=$crm_regular_log", patch)
            self.assertIn("location ^~ /api/integrations/inbound/", patch)
            self.assertIn("proxy_pass " + upstream, patch)
            self.assertIn("error_log /dev/null crit", patch)
