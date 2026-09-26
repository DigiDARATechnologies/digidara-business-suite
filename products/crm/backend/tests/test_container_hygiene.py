import unittest
from pathlib import Path


PRODUCT_ROOT = Path(__file__).resolve().parents[2]


class ContainerHygieneTestCase(unittest.TestCase):
    def test_python_images_run_as_fixed_non_root_user(self):
        backend = (PRODUCT_ROOT / "backend" / "Dockerfile").read_text(encoding="utf-8")
        bot = (PRODUCT_ROOT / "Dockerfile.bot").read_text(encoding="utf-8")

        self.assertIn("USER 10001:10001", backend)
        self.assertIn("USER 10001:10001", bot)
        self.assertIn("COPY --chown=crm:crm", backend)
        self.assertIn("COPY --chown=crm:crm", bot)
        self.assertIn('CMD ["gunicorn"', bot)

    def test_frontend_uses_unprivileged_nginx_port(self):
        dockerfile = (PRODUCT_ROOT / "frontend" / "Dockerfile").read_text(encoding="utf-8")
        nginx = (PRODUCT_ROOT / "frontend" / "nginx.conf").read_text(encoding="utf-8")

        self.assertIn("nginxinc/nginx-unprivileged:alpine", dockerfile)
        self.assertIn("USER nginx", dockerfile)
        self.assertIn("listen 8080;", nginx)

    def test_application_services_drop_privileges(self):
        compose = (PRODUCT_ROOT / "docker-compose.yml").read_text(encoding="utf-8")

        self.assertIn("no-new-privileges:true", compose)
        self.assertIn("cap_drop:", compose)
        self.assertIn("- ALL", compose)
        self.assertIn('"8080:8080"', compose)


if __name__ == "__main__":
    unittest.main()
