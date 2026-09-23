# Chatbot natural-language test matrix — DigiDARA People

One plain-English question per supported capability, covering the live-data
intent registry, the workflow-guidance patterns, tenant knowledge and edge
cases. Run it against a live stack to see whether every capability is reachable
by the phrasing a real user would type.

```bash
# from products/people, with the stack running
python scripts/chatbot_nl_matrix.py                       # prints PASS/REVIEW per question
python scripts/chatbot_nl_matrix.py --out report.md       # also writes a markdown report
python scripts/chatbot_nl_matrix.py --base http://host:8080 --email user@x --password '...'
```

Credentials default to `CHATBOT_TEST_EMAIL` / `CHATBOT_TEST_PASSWORD`, falling
back to the untracked `.env` `ADMIN_EMAIL` / `ADMIN_PASSWORD`. The report holds
live tenant answers, so write it outside the repository.

**Verdicts:** `PASS` = the intended capability answered. `REVIEW` = the question
fell back to a generic message, a knowledge miss, or the wrong route.

**Last run:** 2026-09-23, `admin@example.com`, `http://127.0.0.1:8080` —
**111 PASS, 0 REVIEW**.

## Attendance (17)

| # | Question |
|---|---|
| 1 | who is absent today |
| 2 | who is present today |
| 3 | who is late today |
| 4 | who is working from home today |
| 5 | show today's attendance summary |
| 6 | show today's detailed attendance |
| 7 | show attendance for September 2026 |
| 8 | attendance trend |
| 9 | attendance by department this month |
| 10 | compare attendance this month and last month |
| 11 | who has the least late arrivals |
| 12 | show overtime report this month |
| 13 | show shift report this month |
| 14 | show attendance anomalies |
| 15 | who is most frequently absent |
| 16 | who is most frequently late |
| 17 | who came after 10 am today |

## Leave (16)

| # | Question |
|---|---|
| 18 | who is on leave today |
| 19 | show pending leave requests |
| 20 | show leave status |
| 21 | my leave balance |
| 22 | show leave summary this month |
| 23 | leave ranking who took the most leave |
| 24 | leave trend last 6 months |
| 25 | show upcoming leaves |
| 26 | show rejected leave requests |
| 27 | leave analytics this month |
| 28 | who took long leave |
| 29 | how many leave days did each employee take this month |
| 30 | show approved leave this month |
| 31 | show leave requests |
| 32 | leave report for September 2026 |
| 33 | leave by department this month |

## Payroll (16)

| # | Question |
|---|---|
| 34 | show payroll summary for this month |
| 35 | show employee wise payroll |
| 36 | payroll for this month |
| 37 | show payroll trend |
| 38 | compare this month payroll with last month |
| 39 | payroll analytics |
| 40 | how much salary was paid this month |
| 41 | who got paid this month |
| 42 | whose payroll was generated this month |
| 43 | show pending payroll |
| 44 | payroll paid report |
| 45 | show detailed payroll this month |
| 46 | payroll by department this month |
| 47 | show payroll generated today |
| 48 | who is the highest paid employee |
| 49 | show payroll report for August 2026 |

## Employees (11)

| # | Question |
|---|---|
| 50 | how many employees do we have |
| 51 | show active employees |
| 52 | show inactive employees |
| 53 | show all employees |
| 54 | find employee Riyas |
| 55 | who joined this month |
| 56 | show departments |
| 57 | employee distribution by department |
| 58 | headcount growth |
| 59 | show employee exits |
| 60 | active versus inactive employees |

## Resignations (8)

| # | Question |
|---|---|
| 61 | show resignations |
| 62 | show pending resignations |
| 63 | show approved resignations |
| 64 | show rejected resignations |
| 65 | show serving notice employees |
| 66 | show resignations this month |
| 67 | resignation analytics |
| 68 | attrition trend |

## Approvals, dashboard and company (5)

| # | Question |
|---|---|
| 69 | show pending approvals |
| 70 | show me the hr dashboard |
| 71 | give me today's hr summary |
| 72 | what needs my attention today |
| 73 | show company profile |

## Policies and product knowledge (7)

| # | Question |
|---|---|
| 74 | show policies |
| 75 | show announcements |
| 76 | what is the leave policy |
| 77 | What is DigiDARA People? |
| 78 | what features does this platform have |
| 79 | is my data secure |
| 80 | hello |

## Workflow how-to (19 — covers all 21 guidance patterns)

| # | Question |
|---|---|
| 81 | how do I apply for leave |
| 82 | how do I approve leave |
| 83 | how do I generate payroll |
| 84 | how do I add an employee |
| 85 | how do I edit employee details |
| 86 | how do I deactivate an employee |
| 87 | how do I mark attendance |
| 88 | how do I process a resignation |
| 89 | how do I view employee documents |
| 90 | how do I view attendance |
| 91 | how do I view payroll |
| 92 | how do I use reports and dashboards |
| 93 | how do I configure integrations |
| 94 | how do I manage user credentials |
| 95 | how do I create a policy |
| 96 | how do I publish an announcement |
| 97 | how do I check my payslip |
| 98 | how do I fill timesheets |
| 99 | how do I change my password |

## Edge cases and robustness (8)

| # | Question |
|---|---|
| 100 | who is on late for last 10 days |
| 101 | who is on late for last ten days |
| 102 | show notice period |
| 103 | show employee wise payroll for augest 2026 |
| 104 | asdkjh qwerty zxcv |
| 105 | show me everything |
| 106 | who is onleave today |
| 107 | who is serving noticeperiod |

## Capability phrasings added after the first 107-case pass (4)

| # | Question |
|---|---|
| 108 | show inactive employee |
| 109 | who is on absent for last 10 days |
| 110 | who is on present for last 10 days |
| 111 | show the resignation status |

Appended so the existing case IDs stay stable; each one has a regression test in
`backend/tests/api/test_p0_p1_routing_fixes.py`.

## Notes

- Per-case expectations: `live` (deterministic live data), `workflow`
  (workflow guidance), `answer` (grounded knowledge or model answer), `any`
  (must return something useful without crashing).
- Cases 100/101 exercise the span handler `attendance_last_days` ("last 10 days"
  and "last ten days"): a span question must never fall into the single-date
  `attendance()` lookup.
- Case 102 exercises the action-word-guarded `notice period` listing, which
  keeps "what is the notice period?" out of the listing path.
- Case 103 verifies the month-typo guard in `parse_period` (a misspelled month
  must never resolve to a different month).
- Cases 106/107 exercise `normalize_compounds`: glued HR compounds ("onleave",
  "noticeperiod") must classify and route exactly like their spaced forms.
- Case 5 ("show today's attendance summary") returns the counts plus per-status
  name sections. The workforce/attention digests reuse the same summary with
  the compact counts-only form.
- Cases 108-110 cover singular/plural employee listings and span attendance
  ("who is on absent for last 10 days", "who is on present for last 10 days").
  Status states use one grouped query; absence is aggregated day by day over
  working days only, so a weekend or company holiday never reads as an absence.
- Case 111 routes a resignation "status" question to the lifecycle funnel
  (pending / approved / rejected) instead of a bare pending list.
- When a capability is added to `LIVE_DATA_INTENTS` or `WORKFLOW_GUIDANCE`, add
  its natural phrasing here and to `CASES` in `scripts/chatbot_nl_matrix.py`,
  then re-run.


