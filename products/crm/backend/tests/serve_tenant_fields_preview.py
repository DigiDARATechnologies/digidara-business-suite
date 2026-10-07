"""Disposable local UI verification server. Never connects to production data."""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ["DATABASE_URL"] = "sqlite:///:memory:"
os.environ["DIGIDARA_SKIP_AUTO_APP"] = "1"
os.environ["JWT_COOKIE_SECURE"] = "0"
os.environ["OPENAI_API_KEY"] = ""
os.environ["GROQ_API_KEY"] = ""
os.environ["CORS_ORIGINS"] = "http://127.0.0.1:5180"
os.environ["SECRET_KEY"] = "local-preview-only-not-production-secret"
os.environ["JWT_SECRET_KEY"] = "local-preview-only-not-production-jwt-secret"

from app import create_app
from routes import leads

app = create_app()
app.config.update(TESTING=True, JWT_COOKIE_SECURE=False, OPENAI_API_KEY="", GROQ_API_KEY="")
for name in ("classify_and_apply_lead_type", "score_and_apply_lead", "rescore_if_changed", "send_lead_acknowledgement", "send_lead_assignment_notification", "send_customer_welcome"):
    setattr(leads, name, lambda *args, **kwargs: {})

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5002, use_reloader=False, debug=False)
