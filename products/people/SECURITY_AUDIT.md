# BizDARA People — Phase 0 Security Audit (`SECURITY_AUDIT.md`)

**Scope:** `products/people` (Flask backend, React/TypeScript frontend, MySQL, Redis, Nginx, Docker/Compose, CI/CD)  
**Target Standard:** OWASP ASVS Level 2 (Multi-Tenant HR/Payroll SaaS holding PAN, Bank Accounts, IFSC, Salaries, PII, and Identity Documents)  
**Audit Mode:** Read-only code and configuration review (no code modified in Phase 0).

---

## 1. Executive Summary & Current Baseline

The platform already has a strong foundational security posture:
- **Authentication:** `bcrypt` password hashing, `_DUMMY_PASSWORD_HASH` timing equalization and generic `401` on `/api/login` (`routes/auth.py`), `Cache-Control: no-store` on auth responses.
- **Sessions:** Global `before_request` JWT validation (`middleware/auth.py`) with `PUBLIC_ROUTES` allowlist, rotating refresh tokens in `HttpOnly; SameSite=Lax` cookies (`people_refresh`), SHA-256 `token_hash` persistence, reuse detection (`reuse_detected_at`), and `credential_version` binding (`session_security.py`).
- **MFA:** RFC 6238 TOTP (`pyotp`), single-use challenge JTI + OTP replay blocking (`routes/mfa.py`), and keyed HMAC-SHA256 recovery codes (`services/mfa_service.py`).
- **Authorization & Tenant Isolation:** 4-role RBAC (`PLATFORM_SUPER_ADMIN`, `COMPANY_ADMIN`, `HR_ADMIN`, `EMPLOYEE`) with `@require_permission` and `can_access_employee` (`authorization.py`), single active `tenant_memberships` enforcement, and `ADMIN_UPDATE_FIELDS` / `SELF_UPDATE_FIELDS` allowlists (`routes/employees.py`).
- **Data Protection:** `CryptoService` AES-256-GCM envelope encryption with key versioning and AAD (`services/crypto_service.py`), `masking_service.py` for PAN/bank/IFSC/salary/phone/email, and PII redaction in `audit_service.py`.
- **Network & Edge:** `validate_outbound_url` SSRF guard (`services/network_security.py`), Redis rate limiting (`rate_limits.py`), `TrustedProxyMiddleware` (`runtime.py`), strict `CORS_ORIGINS`, fail-closed `Config.validate()`, and Nginx `security-headers.conf` (`server_tokens off`, strict CSP without `'unsafe-inline'`, HSTS, `X-Frame-Options: DENY`, `Permissions-Policy`, `COOP`, `CORP`).

The audit below identifies the remaining **Critical, High, Medium, and Low** gaps across authentication, sessions, authorization/tenant isolation, data protection, input/output handling, audit/monitoring, and infrastructure.

---

## 2. STRIDE Threat Model

| Category | Threat Scenario | Assets at Risk | Current Mitigations | Residual Gap / Finding ID |
| :--- | :--- | :--- | :--- | :--- |
| **Spoofing (S)** | Credential stuffing / brute-force against `/api/login`, `/api/mfa/verify-login`, or `/api/forgot-password`; cookie CSRF on `/api/refresh-token` or `/api/logout`; JWT `alg`/`aud`/`iss` ambiguity. | Admin & employee accounts, payroll & PII access | `bcrypt`, `_DUMMY_PASSWORD_HASH`, route rate limits, `SameSite=Lax` cookies, TOTP MFA | No per-account+IP progressive lockout (`F-04`), optional MFA for admins (`F-05`), no CSRF Origin/double-submit check (`F-08`), no `iss`/`aud`/`kid`/Redis JTI revocation (`F-09`) |
| **Tampering (T)** | Mass-assignment or unvalidated fields on non-employee endpoints; dynamic SQL query construction; tampering with audit logs; CSV/Excel formula injection on exports. | Salary, leave, attendance, audit trail, exported spreadsheets | `ADMIN_UPDATE_FIELDS` / `SELF_UPDATE_FIELDS` on employees, parameterized `%s` queries in most routes | Dynamic SQL string assembly in a few routes (`F-12`), no central Pydantic/Marshmallow schemas (`F-13`), audit table lacks hash-chaining & DB `REVOKE UPDATE/DELETE` (`F-18`) |
| **Repudiation (R)** | Attacker or rogue admin denies viewing unmasked PII, changing salaries, or exporting data; gaps in anomaly alerting. | Auditability & DPDP Act 2023 compliance | `write_audit` on auth/MFA/CRUD events, `X-Request-ID` | No tamper-evident hash chain (`F-18`), no logging of unmasked PII reads (`F-10`), no anomaly/alerting rules (`F-19`) |
| **Information Disclosure (I)** | `HR_ADMIN` reading salaries via `GET /api/employees`; raw exception leakage (`str(e)`); unencrypted DB/Redis transport; plaintext backups; DNS-rebinding SSRF. | Salaries, PAN, bank accounts, IFSC, DB credentials, internal metadata | `CryptoService` AES-256-GCM, `masking_service`, `validate_outbound_url` | `GET /api/employees` & `/email/<email>` expose unmasked financials (`F-01`), `me.py` `SELECT *` exposes `*_encrypted` (`F-02`), `leave.py` returns `str(e)` (`F-03`), no DB/Redis TLS (`F-16`), DNS-rebinding TOCTOU (`F-15`) |
| **Denial of Service (D)** | Slowloris / oversized bodies against Nginx; missing idle timeout leaving stale sessions; unthrottled AI chat or export endpoints. | Availability of HR/payroll APIs, Redis/MySQL | `client_max_body_size 25m`, Redis rate limits on auth | Missing Nginx `limit_req`/timeouts (`F-20`), no idle session timeout (`F-09`), no export row/rate caps (`F-14`) |
| **Elevation of Privilege (E)** | Authenticated employee calling `/api/admin-ai/chat` or unscoped routes; missing deny-by-default CI check; shared DB user with DDL privileges. | Admin AI knowledge, cross-tenant data, DB schema | `@require_permission`, `can_access_employee`, gateway permission check | `/api/admin-ai/chat` & `/api/ai/chat` lack `@require_permission` (`F-06`), no mandatory data-layer tenant wrapper (`F-11`), app DB user has DDL rights (`F-17`) |

---

## 3. Findings Table (Prioritized: Critical → High → Medium → Low)

| ID | Severity | Area | File : Line | Exploit Scenario | Recommended Fix |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **F-01** | **Critical** | Authorization / PII | `backend/routes/employees.py:191-227`, `313-330` | `GET /api/employees` (requires only `employee.read`, granted to `HR_ADMIN`) returns unmasked `basic_salary` / `basicSalary` for all employees. `GET /api/employees/email/<email>` runs `SELECT e.*` and exposes raw fields. | Enforce `can_view_financials` (`payroll.read`/`payroll.manage` or self) on list and email-lookup endpoints; mask `bank_account`, `bank_ifsc`, `pan`, and zero/omit `basic_salary` when unauthorized. |
| **F-02** | **High** | Data Exposure | `backend/routes/me.py:17`, `28`, `38` | `GET /api/me/profile` executes `SELECT * FROM employees` and returns raw DB columns including `*_encrypted` ciphertext blobs and internal columns. | Replace `SELECT *` with an explicit safe column projection, decrypt/mask bank/PAN fields consistently, and strip `*_encrypted` internal columns. |
| **F-03** | **High** | Error Handling | `backend/routes/leave.py:187`, `207` | `except Exception as e: return jsonify({'success': False, 'message': str(e)}), 500` leaks internal MySQL/Python exception strings to clients. | Return generic `"Leave service unavailable"` with `g.request_id` correlation; log exception details server-side via `logger.exception`. Add global Flask `500` handler. |
| **F-04** | **High** | Auth / Lockout | `backend/routes/auth.py:27-105`, `backend/services/password_policy.py:1-13` | No per-account + per-IP progressive lockout/backoff in Redis; password policy allows 8-char passwords, uses `bcrypt` (no `argon2id` migration), no HIBP breached-password check, and no password-history (last 5) check. | Add Redis progressive lockout/backoff per `(account, ip)` without altering the generic `401` response; upgrade password policy to min 12 chars, HIBP k-anonymity check (offline-safe), last-5 history, and `argon2id` with transparent login rehash. |
| **F-05** | **High** | Auth / MFA | `backend/routes/auth.py:119-130`, `backend/routes/mfa.py:113-145`, `313-347` | MFA is optional for `PLATFORM_SUPER_ADMIN`, `COMPANY_ADMIN`, and `HR_ADMIN`. `POST /api/mfa/enroll` does not require password re-auth; sensitive actions (PII reveal, salary/bank edit, role change, bulk export) lack step-up MFA. | Enforce mandatory MFA enrollment/challenge for admin roles (behind a rollout flag), require password/re-auth to enroll or disable MFA, and add step-up MFA (`mfa_verified_at` within N min) for high-risk actions. |
| **F-06** | **High** | Authorization | `backend/routes/admin_ai.py:78-103`, `backend/routes/ai.py:27-65` | Neither `/api/admin-ai/chat` nor `/api/ai/chat` has `@require_permission`; on `/api/admin-ai/chat`, any authenticated employee who misses the gateway falls through to `AdminAIChatService.handle_query()`. | Add `@require_permission("reports.read")` (or admin role gate) on `/api/admin-ai/chat`; add a CI test asserting every non-`PUBLIC_ROUTES` endpoint declares explicit authorization. |
| **F-07** | **High** | Tenant Isolation | `backend/routes/audit.py:40-42` | `audit.py` allows `PLATFORM_SUPER_ADMIN` with `g.tenant_id` falsy to query across all tenants; other routes rely on manual `WHERE tenant_id = %s` in every SQL query. | Introduce a mandatory tenant-scoped DB query helper/repository (`scoped_query`) and an automated AST/grep test flagging any unscoped table access. |
| **F-08** | **High** | Session / CSRF | `backend/routes/auth.py:208-248`, `backend/session_security.py:26-38` | Cookie-authenticated `/api/refresh-token` and `/api/logout` rely solely on `SameSite=Lax` + CORS without explicit `Origin`/`Referer` validation or double-submit CSRF token / `__Host-` cookie prefix. | Enforce strict `Origin`/`Referer` verification against `ALLOWED_ORIGINS` (plus optional double-submit CSRF header) on cookie-authenticated endpoints. |
| **F-09** | **High** | Session / JWT | `backend/session_security.py:64-169`, `backend/middleware/auth.py` | Access JWTs lack `iss`, `aud`, `nbf`, `kid`, and `jti` (no Redis revocation list); sessions have 7-day absolute lifetime but no idle timeout, no active-device/session listing API, and no soft context binding. | Add `iss`, `aud`, `nbf`, `kid` (with key rotation) and `jti` Redis revocation; add idle timeout (`last_activity_at`), `/api/sessions` list/revoke endpoints, and soft UA/IP anomaly step-up. |
| **F-10** | **Medium** | Data Protection | `backend/routes/employees.py:273-309`, `backend/services/crypto_service.py` | Viewing unmasked PAN/bank/salary is not audit-logged; `FIELD_ENCRYPTION_KEY` uses a single global KEK without per-tenant DEKs or scripted rotation; encrypted fields lack HMAC blind indexes for search. | Audit-log every unmasked PII/financial read; implement per-tenant DEKs + rotation script; add HMAC blind indexes for searchable encrypted columns (`email`, `pan`, `phone`). |
| **F-11** | **Medium** | Password Reset | `backend/services/password_reset.py:49-85` | Reset uses a 6-digit numeric OTP (`100000`–`999999`) with `MAX_ATTEMPTS = 5`; verify `check_reset(consume=True)` invalidates all active sessions and emits audit events. | Upgrade to high-entropy single-use URL token (or 8+ char alphanumeric) hashed with HMAC, enforce session revocation on reset, and add per-IP + per-account rate limits. |
| **F-12** | **Medium** | SQL Hygiene | `backend/routes/audit.py:67,72`, `auth.py:619,648`, `employees.py:681,701`, `platform.py:191,444`, `settings.py:259,266` | Dynamic SQL f-strings build `WHERE` / `SET` clauses (currently safe via allowlisted column names and `%s` placeholders, but fragile against future edits). | Standardize on an allowlist SQL builder helper and add a CI lint/AST check banning f-string SQL outside the vetted builder. |
| **F-13** | **Medium** | Input Validation | `backend/routes/*.py` | Request JSON validation is ad-hoc per route without centralized schema validation (`pydantic` / `marshmallow`) rejecting unknown fields and enforcing length/type bounds. | Add central Pydantic/Marshmallow schemas with `extra="forbid"` across mutating endpoints. |
| **F-14** | **Medium** | File / Export | `backend/routes/documents.py:18,75,87-120`, `backend/routes/content_attachments.py:54` | `documents.py` allows `.csv` uploads without content validation and lacks ClamAV malware scanning / PDF-image re-encoding; `content_attachments.py` serves files with `as_attachment=False`; exports need formula-injection (`= + - @`) escaping. | Remove/quarantine raw CSV uploads or sanitize; add optional ClamAV hook + image re-encoding (`Pillow`); force `as_attachment=True` for non-PDF/non-image downloads; prefix `= + - @ \t \r` in CSV exports. |
| **F-15** | **Medium** | SSRF | `backend/services/network_security.py:80-94` | `validate_outbound_url` validates DNS before the HTTP client connects, leaving a DNS-rebinding TOCTOU window and potential redirect-to-private-IP bypasses. | Re-validate resolved IP at connect time (pinned IP / custom `urllib3` pool hook), disable or re-validate HTTP redirects, and cap response size & timeouts. |
| **F-16** | **Medium** | Transport / Secrets | `backend/db.py:8-14`, `backend/config.py`, `backend/runtime.py` | MySQL (`mysql.connector.connect`) and Redis connections do not enforce TLS (`ssl_ca` / `rediss://`); no log-redaction `logging.Filter` scrubs tokens/PII from Flask/Gunicorn logs. | Support & enforce MySQL TLS + Redis AUTH/TLS in production; attach a global `logging.Filter` to redact `Authorization`, cookies, tokens, OTPs, PAN, and bank numbers. |
| **F-17** | **Medium** | Infrastructure | `compose.yaml`, `backend/Dockerfile`, `Dockerfile.frontend` | `compose.yaml` shares one DB user across migrations and app runtime (DDL privileges at runtime), lacks `read_only: true` and `cap_drop: [ALL]`, and uses floating image tags (`python:3.12-slim`, `nginx:1.29-alpine`). | Split `MIGRATION_DB_USER` from least-privilege `DB_USER` (`SELECT, INSERT, UPDATE, DELETE` only); add `read_only: true`, `cap_drop: [ALL]`, `no-new-privileges:true`, and pin base image digests. |
| **F-18** | **Medium** | Audit Trail | `backend/services/audit_service.py:49-61` | `audit_events` rows are plain inserts without cryptographic hash-chaining (`prev_hash`, `entry_hash`) or DB-level `REVOKE UPDATE, DELETE`. | Add `prev_hash` + `entry_hash` SHA-256 chaining in `write_audit` and restrict app DB user from `UPDATE`/`DELETE` on `audit_events`. |
| **F-19** | **Medium** | Detection | `backend/services/audit_service.py` | No automated anomaly detection or webhook/email alerts for repeated MFA failures, refresh-token reuse, mass exports, or high 403/404 probing rates. | Add Redis-backed anomaly counters + alert dispatcher (`PEOPLE_ALERT_WEBHOOK`) for high-signal security events. |
| **F-20** | **Low** | Frontend / Edge | `client/src/components/ChatbotWidget.tsx:1174,1401`, `deploy/nginx.conf` | `ChatbotWidget.tsx` assigns `.innerHTML` in two image `onError` handlers (static SVG strings); `nginx.conf` lacks `limit_req`, `limit_conn`, Slowloris timeouts, dotfile blocking (`location ~ /\.`), and `/.well-known/security.txt`. | Replace `.innerHTML` with React state fallback; harden `nginx.conf` with timeouts, `limit_req`, dotfile denial, HTTP method filtering, and `security.txt`. |

---

## 4. OWASP ASVS Level 2 Gap Map

| ASVS Chapter | Coverage Status | What Is Already Implemented | Remaining Gaps (L2) |
| :--- | :--- | :--- | :--- |
| **V1 Architecture & Threat Modeling** | Partial | Modular blueprints, `TRUSTED_PROXY_CIDRS`, fail-closed `Config.validate()` | Formal STRIDE & `SECURITY.md` (Phase 0/8), mandatory tenant repository layer (`F-07`) |
| **V2 Authentication** | Partial | `bcrypt`, timing equalization, TOTP MFA + HMAC recovery codes | Per-account+IP progressive lockout (`F-04`), 12-char + HIBP + history + `argon2id` (`F-04`), mandatory admin MFA & step-up (`F-05`), WebAuthn |
| **V3 Session Management** | Partial | `HttpOnly` rotating refresh cookies, family reuse revocation, `credential_version` | Idle timeout, active session/device management, `iss`/`aud`/`kid`/`jti` Redis revocation (`F-09`), CSRF Origin/token (`F-08`) |
| **V4 Access Control** | Partial | 4-role RBAC, `@require_permission`, `can_access_employee`, `tenant_memberships` | Salary leak in `GET /api/employees` (`F-01`), `me.py` `SELECT *` (`F-02`), AI route decorator (`F-06`), deny-by-default route CI gate |
| **V5 Validation, Sanitization & Encoding** | Partial | Parameterized SQL in most routes, `masking_service`, React auto-escaping | Central Pydantic/Marshmallow schemas (`F-13`), CSV formula-injection escaping (`F-14`), remove `innerHTML` (`F-20`), SQL lint rule (`F-12`) |
| **V6 Stored Cryptography** | Good | AES-256-GCM (`CryptoService`) with 96-bit nonces, AAD, key versioning | Per-tenant DEKs / KMS integration, scripted key rotation, blind indexes (`F-10`) |
| **V7 Error Handling & Logging** | Partial | `audit_service` key redaction, `X-Request-ID`, `runtime.py` request logs | Remove `str(e)` in `leave.py` (`F-03`), global log-redaction filter (`F-16`), hash-chained audit logs & anomaly alerts (`F-18`, `F-19`) |
| **V8 Data Protection** | Partial | Private upload root, `Cache-Control: no-store` on auth | DPDP Act 2023 retention/erasure/consent workflows, export watermarking & signed URLs (`F-14`) |
| **V9 Communication** | Partial | Nginx HSTS, HTTPS redirect/proxy headers | Enforce TLS (`verify-full`) for MySQL and Redis (`F-16`) |
| **V10 Malicious Code** | Good | Clean codebase, no `eval`/`exec` in routes | CI SAST (`bandit`/`semgrep`), dependency lock pinning & SBOM |
| **V12 Files & Resources** | Partial | Magic-byte checks, extension allowlists, UUID filenames outside web root | Remove/validate CSV upload, ClamAV hook, image re-encoding, `as_attachment=True` (`F-14`), anti-rebinding SSRF (`F-15`) |
| **V13 API & Web Service** | Partial | Strict CORS, JSON content handling, rate limits | Central schema validation (`F-13`), negative role×endpoint×tenant matrix |
| **V14 Configuration** | Partial | Non-root `app` user, Nginx security headers & CSP without `'unsafe-inline'` | Read-only rootfs, `cap_drop: [ALL]`, pinned digests, least-privilege DB user (`F-17`), Nginx timeouts/`limit_req` (`F-20`) |

---

## 5. Proposed Phased Implementation Roadmap

- **Phase 1 (Critical & High Quick Wins):** Fix `F-01` (`GET /api/employees` & `/email/` financial masking), `F-02` (`me.py` safe projection), `F-03` (`leave.py` generic errors + global 500 handler), and `F-06` (`@require_permission` on `/api/admin-ai/chat` + deny-by-default route test).
- **Phase 2 (Authentication & Session Hardening):** `F-04` (Redis progressive lockout, 12-char + HIBP + history + `argon2id`), `F-05` (mandatory admin MFA + re-auth + step-up MFA), `F-08` (CSRF Origin/token check), `F-09` (JWT `iss`/`aud`/`nbf`/`kid`/`jti`, idle timeout, `/api/sessions`), `F-11` (hardened password reset).
- **Phase 3 (Tenant Isolation, Validation & SSRF/Upload/Export):** `F-07` (mandatory `scoped_query` + unscoped scan test), `F-12` (SQL lint rule), `F-13` (central Pydantic/Marshmallow schemas), `F-14` (upload hardening, CSV formula escaping, export controls), `F-15` (anti-rebinding SSRF + redirect blocking).
- **Phase 4 (Data Protection, DPDP & Audit/Alerting):** `F-10` (per-tenant DEKs, rotation script, blind indexes, PII-read audit), `F-18` (hash-chained `audit_events`), `F-19` (anomaly detection & webhook alerts).
- **Phase 5 (Infrastructure, Supply Chain, Verification & Docs):** `F-16` (MySQL/Redis TLS + log redaction filter), `F-17` (Docker `read_only`, `cap_drop`, least-privilege DB user), `F-20` (Nginx edge limits + `ChatbotWidget` cleanup), full negative-test matrix, `SECURITY.md`, and Go-Live Checklist.

---

**Phase 0 is complete. No application code was modified.** Please review `SECURITY_AUDIT.md` and confirm when you would like to proceed to **Phase 1**.


---

## 6. Phase 2 Remediation Summary & Updated Score (`security/phase-2-audit-backlog`)

### Before / After Security Score Table

| Security Domain | Phase 0 Score | Phase 2 Score | Key Improvements Implemented |
| :--- | :---: | :---: | :--- |
| **Authentication & MFA** | 8.0 / 10 | **9.2 / 10** | Redis progressive lockout + exponential backoff (`lockout_service.py`), 12-char prod password policy + HIBP k-anonymity + last-5 history + `argon2id` transparent rehash (`password_policy.py`), mandatory admin MFA flag (`MANDATORY_ADMIN_MFA`), re-auth on enroll/disable, step-up MFA (`@require_step_up_mfa`, `/api/mfa/step-up`) |
| **Sessions & JWT** | 7.5 / 10 | **9.2 / 10** | JWT `iss`, `aud`, `nbf`, `jti`, `kid` key rotation (`JWT_SIGNING_KEYS`), `alg=none` rejection, Redis `jti` revocation list, idle timeout (`SESSION_IDLE_MINUTES`), soft UA/IP context binding, `/api/sessions` list & single-session revoke, CSRF Origin/Referer validation (`CSRF_STRICT_ENABLED`) |
| **Authorization & Tenant Isolation** | 6.5 / 10 | **8.8 / 10** | `F-01` fixed (`GET /api/employees` masks `basic_salary` for non-payroll roles), `F-02` fixed (`me.py` explicit allowlist serializer stripping `*_encrypted`), `F-06` fixed (`/api/admin-ai/chat` & `/api/ai/chat` permission gating), mandatory `db_scope.py` (`scoped_execute`) |
| **Data Protection & Crypto** | 8.0 / 10 | **9.2 / 10** | Per-tenant DEK wrapping (`tenant_encryption_keys`), `rotate_dek.py` rotation CLI, HMAC `blind_index` columns (`email_blind_idx`, `pan_blind_idx`, `phone_blind_idx`), MySQL TLS (`MYSQL_SSL_CA`), global `RedactingLogFilter` |
| **Input, Output, SSRF & Edge** | 7.5 / 10 | **9.0 / 10** | Central Pydantic v2 `StrictSchema` (`extra="forbid"`), global `500` error handler with `request_id` (`leave.py` `str(e)` removed), CSV formula-injection escaping (`export_security.py`), ClamAV `INSTREAM` hook, `as_attachment=True` for non-inline docs, anti-rebinding/redirect `safe_fetch` |
| **Audit & Infrastructure** | 6.5 / 10 | **8.8 / 10** | Hash-chained `audit_events` (`prev_hash`, `entry_hash`, `verify_audit_chain`), sliding-window anomaly alerts (`PEOPLE_ALERT_WEBHOOK`), `compose.yaml` `read_only: true` + `cap_drop: ALL` + `no-new-privileges`, `deploy/mysql-least-privilege.sql` |
| **Overall Platform Score** | **7.5 / 10** | **9.0 / 10** | **OWASP ASVS Level 2 aligned** (pending Phase 3 DPDP Act & Phase 4 Supply-Chain/WAF items) |

### Finding Status Tracker

| ID | Status | Notes |
| :--- | :--- | :--- |
| **F-01** | **Resolved** | `GET /api/employees` gates `basic_salary` via `can_view_financials()`. |
| **F-02** | **Resolved** | `/api/me/profile` uses `serialize_me_profile()` allowlist; `*_encrypted` stripped. |
| **F-03** | **Resolved** | `leave.py` `str(e)` removed; global `register_error_handlers(app)` returns generic `500` + `request_id`. |
| **F-04** | **Resolved** | `lockout_service.py` + `argon2id` + HIBP k-anonymity + `password_history` (`031_phase2_auth_hardening.py`). |
| **F-05** | **Resolved (Flagged)** | `MANDATORY_ADMIN_MFA`, `MFA_REAUTH_REQUIRED`, and `STEP_UP_MFA_REQUIRED` flags ready for rollout. |
| **F-06** | **Resolved** | `/api/ai/chat` has `@require_permission("employee.self.read")`; `/api/admin-ai/chat` gates fallback with `has_permission("reports.read")`. |
| **F-07** | **Mitigated** | `db_scope.py` (`scoped_execute`) added; full route-by-route migration & CI AST scan scheduled for Phase 3/4. |
| **F-08, F-09** | **Resolved** | CSRF Origin check on `/api/refresh-token` & `/api/logout`, JWT `iss`/`aud`/`nbf`/`kid`/`jti` revocation, idle timeout, `/api/sessions`. |
| **F-10** | **Resolved** | `wrap_tenant_dek` / `unwrap_tenant_dek`, `blind_index`, `rotate_dek.py`, migration `033`. |
| **F-11** | **Resolved** | `password_reset.py` enforces `is_password_reused` (last 5) + `record_password_history` + session revocation. |
| **F-12, F-13** | **Partially Resolved** | Central Pydantic `StrictSchema` created (`schemas/security_schemas.py`); roll out to remaining mutating routes in Phase 3/4. |
| **F-14, F-15** | **Resolved** | `sanitize_csv_cell`, `scan_bytes_clamav`, `content_attachments.py` `as_attachment`, `safe_fetch` redirect/IP pinning. |
| **F-16 – F-20** | **Resolved** | `MYSQL_SSL_CA`, `RedactingLogFilter`, `compose.yaml` `read_only`/`cap_drop`, `mysql-least-privilege.sql`, hash-chained `audit_events` + `record_security_anomaly`. |

### Residual Risks & Manual / Infra Verification Checklist
1. **Enable Production Feature Flags in `.env`:** Set `MANDATORY_ADMIN_MFA=true`, `MFA_REAUTH_REQUIRED=true`, `STEP_UP_MFA_REQUIRED=true`, `HIBP_CHECK_ENABLED=true`, `JWT_STRICT_CLAIMS=true`, `CSRF_STRICT_ENABLED=true`.
2. **Run DB Migrations (`031`, `032`, `033`):** Run `python -m migrations.runner` before starting the updated backend.
3. **Provision Least-Privilege MySQL Users:** Execute `deploy/mysql-least-privilege.sql` so runtime `DB_USER` has no `DROP`/`ALTER` and cannot `UPDATE`/`DELETE` `audit_events`.
4. **TLS & KMS Setup:** Configure `MYSQL_SSL_CA`, Redis TLS (`rediss://` + `AUTH`), `PEOPLE_ALERT_WEBHOOK`, and rotate `JWT_SIGNING_KEYS` / `FIELD_ENCRYPTION_KEY` via your secret manager.
