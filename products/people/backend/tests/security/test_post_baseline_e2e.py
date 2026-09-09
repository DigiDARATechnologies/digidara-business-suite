"""Post-baseline production-entrypoint regression coverage."""
from pathlib import Path


PRODUCT_ROOT = Path(__file__).resolve().parents[3]


def test_backend_entrypoint_provisions_fresh_admin_before_gunicorn():
    script = (PRODUCT_ROOT / "scripts" / "start-backend.sh").read_text()
    migrate = script.index("python -m migrations.runner")
    provision = script.index("provision_initial_admin")
    serve = script.index("exec gunicorn")

    assert migrate < provision < serve
