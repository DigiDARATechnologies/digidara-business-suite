# CRM integration validation - 13 October 2026 (review revision)

Base: origin/product/crm_latest 1f8589a; scope remains products/crm only.
Exact requested command, from products/crm/backend:
`python -m unittest discover -s tests -p "test_*.py"`
Python 3.11.0. Result: **485 tests run in 815.898 seconds (manual-mode correction rerun), OK** (no skips).
CI syntax command `python -m compileall -q .` also passed. The workflow's extra -v
only changes verbosity; test selection is the same explicit test_*.py pattern.

Discovery verification (in isolated subprocesses, no test execution):
- Current package marker + explicit CI pattern: 485 test IDs.
- Current package marker + default pattern: identical 485 IDs.
- Local namespace package with marker execution bypassed + explicit pattern:
  identical 485 IDs, including multiplicity.
Sorted ID-list SHA-256 in all three modes:
d2d0a61865eb2008497b8f6ae57d0845e8dbf8ef385e8514922f6d43bb4008c0
See integration-discovery-check.json. tests/__init__.py contains only a docstring,
adds no tests, and prevents an installed third-party tests package shadowing imports.
Without correct local package resolution the earlier run had two collection errors;
the comparison does not claim those broken imports were valid discovery.

New regression: required custom Course Name field causes skipped, no durable receipt;
configuration is fixed and the SAME event_id is redelivered and accepted. Failed
requests also leave zero receipts; accepted replay still does not re-update or re-ack.
Sync stats/API/UI expose rejected and gave_up independently of retryable failed.

Frontend `npm run build`: PASS, 4.08 seconds. Failure-only sync results now say
No leads were accepted, rather than claiming no events matched selection.
Diff whitespace checks passed. No dependency/lockfile changes.

Previous read-only live duplicate-link preflight found no conflicts; rerun before
migration. Reconciliation: ten exact accepted activities, thirty not found with a
reproduced required custom-select failure. Corrected events keep original IDs; terminal
Voice states require manually approved requeue. No live replay or config fix occurred.

Not performed: live MySQL migration/concurrent sender stress, nginx syntax/reload,
live acknowledgement-producing test, push, code deploy, restart, URL rotation, deletion.

Manual-mode correction: the unchanged CRM backend was rerun with the exact command above.
Only deployment notes changed in CRM to state that Send now/counts work with auto-send off.
Voice CI rerun: 1129 tests, OK (skipped=1), 14.499 seconds. Shared creation-time filtering
remains intact; manual mode coverage executes the actual eligibility/count SQL.
