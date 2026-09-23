"""Natural-language capability matrix for the DigiDARA People chatbot.

Asks one plain-English question per supported capability (73 live-data
intents, 21 workflow how-to patterns, knowledge/product questions and edge
cases) against the running API, then reports how each one was routed:

    PASS    the intended capability answered it
    REVIEW  it fell back to a generic message or the wrong route

Usage (from products/people, with the stack running):

    python scripts/chatbot_nl_matrix.py
    python scripts/chatbot_nl_matrix.py --out report.md
    python scripts/chatbot_nl_matrix.py --base http://127.0.0.1:8080

Credentials come from CHATBOT_TEST_EMAIL / CHATBOT_TEST_PASSWORD, or from the
untracked products/people/.env ADMIN_EMAIL / ADMIN_PASSWORD. Never commit a
real password into this file.
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

import requests

GENERIC_MARKERS = (
    "couldn't find matching operational data",
    "couldn't find specific information",
    "ai response service is temporarily unavailable",
    "no operational data is available",
)

# HR answers contain ₹ and bullet characters; the Windows console defaults to
# cp1252 and would abort the run on the first payroll answer.
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

# (group, natural-language question, expected routing)
# expectation: live | workflow | answer | any
CASES: list[tuple[str, str, str]] = [
    # ── Attendance ───────────────────────────────────────────────────────────
    ("Attendance", "who is absent today", "live"),
    ("Attendance", "who is present today", "live"),
    ("Attendance", "who is late today", "live"),
    ("Attendance", "who is working from home today", "live"),
    ("Attendance", "show today's attendance summary", "live"),
    ("Attendance", "show today's detailed attendance", "live"),
    ("Attendance", "show attendance for September 2026", "live"),
    ("Attendance", "attendance trend", "live"),
    ("Attendance", "attendance by department this month", "live"),
    ("Attendance", "compare attendance this month and last month", "live"),
    ("Attendance", "who has the least late arrivals", "live"),
    ("Attendance", "show overtime report this month", "live"),
    ("Attendance", "show shift report this month", "live"),
    ("Attendance", "show attendance anomalies", "live"),
    ("Attendance", "who is most frequently absent", "live"),
    ("Attendance", "who is most frequently late", "live"),
    ("Attendance", "who came after 10 am today", "live"),
    ("Attendance", "who is on absent for last 10 days", "live"),
    ("Attendance", "who is on present for last 10 days", "live"),
    # ── Leave ────────────────────────────────────────────────────────────────
    ("Leave", "who is on leave today", "live"),
    ("Leave", "show pending leave requests", "live"),
    ("Leave", "show leave status", "live"),
    ("Leave", "my leave balance", "live"),
    ("Leave", "show leave summary this month", "live"),
    ("Leave", "leave ranking who took the most leave", "live"),
    ("Leave", "leave trend last 6 months", "live"),
    ("Leave", "show upcoming leaves", "live"),
    ("Leave", "show rejected leave requests", "live"),
    ("Leave", "leave analytics this month", "live"),
    ("Leave", "who took long leave", "live"),
    ("Leave", "how many leave days did each employee take this month", "live"),
    ("Leave", "show approved leave this month", "live"),
    ("Leave", "show leave requests", "live"),
    ("Leave", "leave report for September 2026", "live"),
    ("Leave", "leave by department this month", "live"),
    # ── Payroll ──────────────────────────────────────────────────────────────
    ("Payroll", "show payroll summary for this month", "live"),
    ("Payroll", "show employee wise payroll", "live"),
    ("Payroll", "payroll for this month", "live"),
    ("Payroll", "show payroll trend", "live"),
    ("Payroll", "compare this month payroll with last month", "live"),
    ("Payroll", "payroll analytics", "live"),
    ("Payroll", "how much salary was paid this month", "live"),
    ("Payroll", "who got paid this month", "live"),
    ("Payroll", "whose payroll was generated this month", "live"),
    ("Payroll", "show pending payroll", "live"),
    ("Payroll", "payroll paid report", "live"),
    ("Payroll", "show detailed payroll this month", "live"),
    ("Payroll", "payroll by department this month", "live"),
    ("Payroll", "show payroll generated today", "live"),
    ("Payroll", "who is the highest paid employee", "live"),
    ("Payroll", "show payroll report for August 2026", "live"),
    # ── Employees ────────────────────────────────────────────────────────────
    ("Employees", "how many employees do we have", "live"),
    ("Employees", "show active employees", "live"),
    ("Employees", "show inactive employees", "live"),
    ("Employees", "show inactive employee", "live"),
    ("Employees", "show all employees", "live"),
    ("Employees", "find employee Riyas", "live"),
    ("Employees", "who joined this month", "live"),
    ("Employees", "show departments", "live"),
    ("Employees", "employee distribution by department", "live"),
    ("Employees", "headcount growth", "live"),
    ("Employees", "show employee exits", "live"),
    ("Employees", "active versus inactive employees", "live"),
    # ── Resignations / approvals / dashboard / company ───────────────────────
    ("Resignations", "show resignations", "live"),
    ("Resignations", "show pending resignations", "live"),
    ("Resignations", "show approved resignations", "live"),
    ("Resignations", "show rejected resignations", "live"),
    ("Resignations", "show serving notice employees", "live"),
    ("Resignations", "show resignations this month", "live"),
    ("Resignations", "resignation analytics", "live"),
    ("Resignations", "attrition trend", "live"),
    ("Resignations", "show the resignation status", "live"),
    ("Approvals", "show pending approvals", "live"),
    ("Dashboard", "show me the hr dashboard", "live"),
    ("Dashboard", "give me today's hr summary", "live"),
    ("Dashboard", "what needs my attention today", "live"),
    ("Company", "show company profile", "live"),
    # ── Knowledge, workflow guidance and edge cases ──────────────────────────
    ("Policies", "show policies", "answer"),
    ("Policies", "show announcements", "answer"),
    ("Policies", "what is the leave policy", "answer"),
    ("Knowledge", "What is DigiDARA People?", "answer"),
    ("Knowledge", "what features does this platform have", "answer"),
    ("Knowledge", "is my data secure", "answer"),
    ("Knowledge", "hello", "answer"),
    ("Workflow", "how do I apply for leave", "workflow"),
    ("Workflow", "how do I approve leave", "workflow"),
    ("Workflow", "how do I generate payroll", "workflow"),
    ("Workflow", "how do I add an employee", "workflow"),
    ("Workflow", "how do I edit employee details", "workflow"),
    ("Workflow", "how do I deactivate an employee", "workflow"),
    ("Workflow", "how do I mark attendance", "workflow"),
    ("Workflow", "how do I process a resignation", "workflow"),
    ("Workflow", "how do I view employee documents", "workflow"),
    ("Workflow", "how do I view attendance", "workflow"),
    ("Workflow", "how do I view payroll", "workflow"),
    ("Workflow", "how do I use reports and dashboards", "workflow"),
    ("Workflow", "how do I configure integrations", "workflow"),
    ("Workflow", "how do I manage user credentials", "workflow"),
    ("Workflow", "how do I create a policy", "workflow"),
    ("Workflow", "how do I publish an announcement", "workflow"),
    ("Workflow", "how do I check my payslip", "workflow"),
    ("Workflow", "how do I fill timesheets", "workflow"),
    ("Workflow", "how do I change my password", "workflow"),
    ("Edge", "who is on late for last 10 days", "live"),
    ("Edge", "who is on late for last ten days", "live"),
    ("Edge", "show notice period", "live"),
    ("Edge", "who is onleave today", "live"),
    ("Edge", "who is serving noticeperiod", "live"),
    ("Edge", "show employee wise payroll for augest 2026", "live"),
    ("Edge", "asdkjh qwerty zxcv", "any"),
    ("Edge", "show me everything", "any"),
]


def load_credentials(root: Path):
    """Env vars first, then the untracked .env, so no secret is committed here."""
    email = os.environ.get("CHATBOT_TEST_EMAIL")
    password = os.environ.get("CHATBOT_TEST_PASSWORD")
    env_file = root / ".env"
    if env_file.exists() and not (email and password):
        for line in env_file.read_text(encoding="utf-8", errors="ignore").splitlines():
            if not email and line.startswith("ADMIN_EMAIL="):
                email = line.split("=", 1)[1].strip()
            if not password and line.startswith("ADMIN_PASSWORD="):
                password = line.split("=", 1)[1].strip()
    return email, password


def login(base: str, email: str, password: str) -> str:
    response = requests.post(f"{base}/api/login", json={"email": email, "password": password}, timeout=30)
    response.raise_for_status()
    return response.json()["token"]


def ask(base: str, token: str, question: str):
    response = requests.post(
        f"{base}/api/chatbot/ask",
        json={"message": question},
        headers={"Authorization": f"Bearer {token}"},
        timeout=120,
    )
    data = response.json() if response.content else {}
    return response.status_code, data


def judge(expectation: str, status: int, data: dict):
    """PASS when the intended capability answered; REVIEW otherwise."""
    text = str(data.get("response") or data.get("answer") or "")
    mode = str(data.get("response_mode") or "")
    generic = any(marker in text.lower() for marker in GENERIC_MARKERS)
    if status != 200:
        return "REVIEW", mode, text or f"HTTP {status}"
    if expectation == "live":
        ok = mode == "deterministic_live_data"
    elif expectation == "workflow":
        ok = mode == "workflow_guidance"
    elif expectation == "answer":
        ok = bool(text) and not generic
    else:
        ok = bool(text)
    if generic and expectation != "any":
        ok = False
    return ("PASS" if ok else "REVIEW"), mode, text


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", default=os.environ.get("CHATBOT_TEST_BASE", "http://127.0.0.1:8080"))
    parser.add_argument("--email")
    parser.add_argument("--password")
    parser.add_argument("--out", help="write a markdown report to this path")
    args = parser.parse_args()

    root = Path(__file__).resolve().parents[1]
    env_email, env_password = load_credentials(root)
    email = args.email or env_email
    password = args.password or env_password
    if not email or not password:
        print("Missing credentials: set CHATBOT_TEST_EMAIL/CHATBOT_TEST_PASSWORD "
              "or ADMIN_EMAIL/ADMIN_PASSWORD in products/people/.env")
        return 2

    token = login(args.base, email, password)
    print(f"Authenticated as {email} against {args.base} - {len(CASES)} questions\n")

    rows = []
    tally = {"PASS": 0, "REVIEW": 0}
    for group, question, expectation in CASES:
        try:
            status, data = ask(args.base, token, question)
        except Exception as exc:  # a transport failure must not stop the run
            status, data = 0, {"response": f"request failed: {exc}"}
        verdict, mode, text = judge(expectation, status, data)
        tally[verdict] += 1
        snippet = " ".join(text.split())[:120]
        intent = data.get("intent") or "-"
        rows.append((group, question, expectation, verdict, mode or "-", intent, snippet))
        print(f"[{verdict:6}] {group:<12} {question}\n           -> mode={mode or '-'} "
              f"intent={intent} :: {snippet}", flush=True)

    print(f"\nSummary: {tally['PASS']} PASS, {tally['REVIEW']} REVIEW of {len(CASES)} questions")
    if args.out:
        lines = ["# Chatbot natural-language capability matrix", "",
                 f"- Endpoint: `{args.base}/api/chatbot/ask`",
                 f"- Questions: {len(CASES)} - PASS {tally['PASS']}, REVIEW {tally['REVIEW']}", "",
                 "| Verdict | Group | Question | Expected | Mode | Intent | Answer |",
                 "|---|---|---|---|---|---|---|"]
        for group, question, expectation, verdict, mode, intent, snippet in rows:
            lines.append(f"| {verdict} | {group} | {question} | {expectation} | {mode} | "
                         f"{intent} | {snippet.replace('|', '/')} |")
        Path(args.out).write_text("\n".join(lines), encoding="utf-8")
        print(f"Report written to {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())


