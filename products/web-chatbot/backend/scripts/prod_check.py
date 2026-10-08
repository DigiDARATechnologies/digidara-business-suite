"""Read-only production health check. Prints no secret values.

Run from the compose directory on the server:
    docker compose exec -T backend python - < prod_check.py
"""
import hashlib
import json
import os
import urllib.parse
import urllib.request

# Expected fingerprints (length, sha256[:8]) of the values in backend/.env.production.
EXPECTED = {
    "DATABASE_URL": (80, "029f15fd"),
    "JWT_SECRET_KEY": (64, "987c2eb1"),
    "FRONTEND_ORIGIN": (39, "69b9e0da"),
    "PUBLIC_APP_BASE_URL": (39, "69b9e0da"),
    "OPENAI_API_KEY": (164, "3c1ab527"),
    "META_APP_ID": (15, "d3a50679"),
    "META_APP_SECRET": (32, "fed7ca50"),
    "WHATSAPP_WEBHOOK_VERIFY_TOKEN": (48, "e5c5a65d"),
    "MESSENGER_WEBHOOK_VERIFY_TOKEN": (36, "fce4be48"),
    "INSTAGRAM_WEBHOOK_VERIFY_TOKEN": (51, "ba4d278c"),
    "WHATSAPP_TOKEN_ENCRYPTION_KEY": (44, "4ca14bfd"),
    "INSTAGRAM_APP_ID": (16, "06808bb7"),
    "INSTAGRAM_APP_SECRET": (32, "bb38a45e"),
    "GOOGLE_CLIENT_ID": (72, "0c9d5ea1"),
    "GOOGLE_CLIENT_SECRET": (35, "0fd7f76b"),
    "GOOGLE_REDIRECT_URI": (68, "6719a913"),
}
OPTIONAL = ["GMAIL_SMTP_USER", "GMAIL_SMTP_APP_PASSWORD", "CHAT_MODEL", "EMBEDDING_MODEL"]

ok_count = 0
fail_count = 0


def report(ok, name, detail=""):
    global ok_count, fail_count
    if ok:
        ok_count += 1
    else:
        fail_count += 1
    print(f"[{'OK  ' if ok else 'FAIL'}] {name}{' - ' + detail if detail else ''}")


def http_json(url, headers=None):
    req = urllib.request.Request(url, headers=headers or {})
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            return r.status, json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read() or b"{}")
        except Exception:
            return e.code, {}
    except Exception as e:
        return 0, {"error": str(e)}


def err(body):
    e = body.get("error", body)
    return (e.get("message") if isinstance(e, dict) else str(e))[:160]


print("== 1. Environment values vs .env.production")
for key, (length, sha) in EXPECTED.items():
    v = os.environ.get(key, "")
    if not v:
        report(False, key, "MISSING")
        continue
    got = (len(v), hashlib.sha256(v.encode()).hexdigest()[:8])
    report(got == (length, sha), key, "matches" if got == (length, sha) else f"DIFFERENT (len={got[0]})")
for key in OPTIONAL:
    print(f"[info] {key}: {'set' if os.environ.get(key) else 'not set'}")
print(f"[info] FRONTEND_ORIGIN={os.environ.get('FRONTEND_ORIGIN')}")
print(f"[info] PUBLIC_APP_BASE_URL={os.environ.get('PUBLIC_APP_BASE_URL')}")

print("\n== 2. Database")
conns = {}
try:
    from sqlalchemy import create_engine, text
    eng = create_engine(os.environ["DATABASE_URL"], pool_pre_ping=True)
    with eng.connect() as c:
        report(True, "DB connect")
        ver = c.execute(text("SELECT version_num FROM alembic_version")).scalar()
        report(ver and ver.startswith("0025"), "alembic version", f"{ver} (latest code = 0025)")
        for t in ["tenants", "users", "agents", "knowledge_chunks", "conversations", "messages", "leads"]:
            print(f"[info] {t}: {c.execute(text(f'SELECT COUNT(*) FROM {t}')).scalar()} rows")
        conns["whatsapp"] = c.execute(text(
            "SELECT agent_id, phone_number_id, display_phone_number, access_token FROM whatsapp_connections")).fetchall()
        conns["messenger"] = c.execute(text(
            "SELECT agent_id, page_id, page_name, page_access_token FROM messenger_connections")).fetchall()
        conns["instagram"] = c.execute(text(
            "SELECT agent_id, ig_account_id, ig_username, access_token FROM instagram_connections")).fetchall()
except Exception as e:
    report(False, "DB", str(e)[:200])

print("\n== 3. Token encryption key")
fernet = None
try:
    from cryptography.fernet import Fernet
    fernet = Fernet(os.environ["WHATSAPP_TOKEN_ENCRYPTION_KEY"].encode())
    report(True, "Fernet key valid")
except Exception as e:
    report(False, "Fernet key", str(e)[:160])

print("\n== 4. OpenAI")
s, b = http_json("https://api.openai.com/v1/models/gpt-4o-mini",
                 {"Authorization": f"Bearer {os.environ.get('OPENAI_API_KEY', '')}"})
report(s == 200, "OpenAI key", "valid" if s == 200 else f"HTTP {s}: {err(b)}")

print("\n== 5. Meta app credentials")
gv = os.environ.get("META_GRAPH_API_VERSION", "v21.0")
q = urllib.parse.urlencode({"client_id": os.environ.get("META_APP_ID", ""),
                            "client_secret": os.environ.get("META_APP_SECRET", ""),
                            "grant_type": "client_credentials"})
s, b = http_json(f"https://graph.facebook.com/{gv}/oauth/access_token?{q}")
app_token = b.get("access_token")
report(s == 200 and app_token, "META_APP_ID/SECRET", "valid" if app_token else f"HTTP {s}: {err(b)}")
if app_token:
    s, b = http_json(f"https://graph.facebook.com/{gv}/{os.environ['META_APP_ID']}/subscriptions?"
                     + urllib.parse.urlencode({"access_token": app_token}))
    for sub in b.get("data", []):
        fields = ",".join(f["name"] if isinstance(f, dict) else f for f in sub.get("fields", []))
        print(f"[info] webhook {sub.get('object')}: active={sub.get('active')} url={sub.get('callback_url')} fields={fields}")
    if not b.get("data"):
        print(f"[info] app-level webhook subscriptions: none listed ({err(b) if s != 200 else 'empty'})")

print("\n== 6. Saved channel connections (token still valid?)")


def check_token(label, url):
    s, b = http_json(url)
    report(s == 200, label, "token valid" if s == 200 else f"HTTP {s}: {err(b)}")


for row in conns.get("whatsapp", []):
    try:
        tok = fernet.decrypt(row[3].encode()).decode()
        check_token(f"WhatsApp {row[2]} (agent {row[0]})",
                    f"https://graph.facebook.com/{gv}/{row[1]}?fields=display_phone_number,quality_rating&access_token={tok}")
    except Exception as e:
        report(False, f"WhatsApp agent {row[0]}", f"cannot decrypt token: {type(e).__name__}")
for row in conns.get("messenger", []):
    try:
        tok = fernet.decrypt(row[3].encode()).decode()
        check_token(f"Messenger page {row[2]} (agent {row[0]})",
                    f"https://graph.facebook.com/{gv}/{row[1]}/subscribed_apps?access_token={tok}")
    except Exception as e:
        report(False, f"Messenger agent {row[0]}", f"cannot decrypt token: {type(e).__name__}")
for row in conns.get("instagram", []):
    try:
        tok = fernet.decrypt(row[3].encode()).decode()
        check_token(f"Instagram @{row[2]} (agent {row[0]})",
                    f"https://graph.instagram.com/{gv}/me?fields=user_id,username&access_token={tok}")
    except Exception as e:
        report(False, f"Instagram agent {row[0]}", f"cannot decrypt token: {type(e).__name__}")
for ch in ["whatsapp", "messenger", "instagram"]:
    if ch in conns and not conns[ch]:
        print(f"[info] {ch}: no connection saved yet (connect it from the dashboard)")

print(f"\n== RESULT: {ok_count} OK, {fail_count} FAIL")
