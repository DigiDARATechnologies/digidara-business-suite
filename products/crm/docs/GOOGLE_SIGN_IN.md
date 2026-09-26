# Tenant Google sign-in

Google proves the person's identity; CRM remains authoritative for tenant
membership, account status, role, and permissions. There are two distinct
flows: opt-in new-company signup and invite-only sign-in for existing members.

## New company signup

`/signup` is a separate, opt-in Google flow for a new company owner. It creates
one active tenant inside the **existing CRM database** (not a physical MySQL
database), a first CRM admin, that admin's Google identity link, tenant-scoped
roles/permissions, clean company settings, and default AI follow-up templates
in one transaction. Existing leads, customers, campaigns, and employees are
not copied. A Google email or subject already linked to an existing CRM user
cannot sign up again; invited staff must use `/t/<tenant-slug>/login`.

Before enabling signup on an existing MySQL installation, back up the database
and apply `backend/migrations/20260925_google_tenant_signup.sql`. Set
`GOOGLE_TENANT_SIGNUP_ENABLED=1` alongside the existing Google OIDC settings
and restart the backend. Signup stays disabled by default. A newly signed-up
tenant must configure its own WhatsApp and email credentials before those
channels can send; legacy deployment-wide credentials belong only to tenant 1.
The deployment-wide `WEBSITE_DB_*` and `BOT_DB_*` connectors are likewise
legacy-tenant-only. New tenants cannot sync or view those contacts until a
tenant-specific connector is explicitly implemented and configured. Loading
the dashboard does not import legacy contacts into a new workspace.
The global Voice AI and chatbot sync tenant IDs also apply only to the legacy
tenant. New tenants require an explicit `tenant_sync_sources` mapping before
manual product sync; Voice AI calling remains unavailable until its campaign
configuration is tenant-specific.

For local testing of the `product/crm_latest` worktree, run **both** the
backend and Vite frontend from `.worktrees/crm_latest/products/crm`. Running
either one from the root `products/crm` directory starts older code without
the `/signup` route. The worktree does not automatically inherit the root
product's untracked `.env`; point the worktree backend at your existing local
configuration without committing or copying secrets into Git.

## Flow

1. Open `/t/<tenant-slug>/login`, for example `/t/digidara-legacy/login`.
2. CRM creates a short-lived, single-use database transaction containing a
   hashed OAuth state value, nonce, tenant, and safe return path.
3. Google authenticates the user using OpenID Connect scopes `openid email profile`.
4. The backend exchanges the authorization code, verifies the signed ID token,
   and checks issuer, audience, time, nonce, verified email, and `sub`.
5. CRM finds the verified email inside the tenant selected before the redirect.
   Unknown users are denied. A first successful login links Google's stable
   `sub` identifier to the existing CRM user.
6. CRM issues its normal HttpOnly access and refresh cookies and redirects to
   `/dashboard`. Google access and refresh tokens are never stored.

## Google Cloud setup

1. Create or select a Google Cloud project.
2. Configure the OAuth consent screen, application name, support email, logo,
   privacy-policy link, and production domain. While the app is in testing,
   add the people who will test it as test users.
3. Create an **OAuth 2.0 Client ID** with application type **Web application**.
4. Add the exact redirect URI. Google compares it exactly, including scheme,
   hostname, port, path, and trailing slash.

Local redirect URI:

```text
http://localhost:5002/api/auth/google/callback
```

Production example:

```text
https://api.example.com/api/auth/google/callback
```

The implementation performs a backend redirect flow, so a JavaScript origin is
not required for Google Identity Services. If one is added for future browser
features, use only the exact CRM frontend origin.

## Configuration

Set these values in the backend secret environment. Never expose the client
secret through a `VITE_` variable.

```dotenv
GOOGLE_OIDC_ENABLED=1
GOOGLE_TENANT_SIGNUP_ENABLED=1
GOOGLE_OIDC_CLIENT_ID=000000000000-example.apps.googleusercontent.com
GOOGLE_OIDC_CLIENT_SECRET=replace-with-secret-manager-value
GOOGLE_OIDC_REDIRECT_URI=http://localhost:5002/api/auth/google/callback
GOOGLE_OIDC_STATE_TTL_SECONDS=300
CRM_FRONTEND_URL=http://localhost:5173
```

Production redirect URIs must use HTTPS. Plain HTTP is accepted only for
`localhost` and `127.0.0.1`. `CRM_FRONTEND_URL` must be the public frontend
origin, without a trailing path.

Apply both `backend/migrations/20260925_google_oidc_login.sql` and
`backend/migrations/20260925_google_tenant_signup.sql` to an existing MySQL
database before deploying the application. Fresh installations receive the
same tables from `backend/schema.sql`.

## Provisioning and tenant behaviour

For an existing company's `/t/<slug>/login`, an administrator must create or
invite the CRM user before their first Google login. The normalized,
Google-verified email must equal the user's email in the selected tenant.
That sign-in flow never creates tenants, users, roles, or admins. In contrast,
`/signup` creates exactly one new company and its first admin after Google
verification.

The same email may exist in multiple tenants when invited by admins. The tenant
slug in the initial sign-in URL selects the membership; the callback cannot
override it. Existing roles and permissions are unchanged.

## Verification checklist

- Open `/t/<tenant-slug>/login` and confirm the tenant name and Google button.
- Open `/signup`, create a company with an uninvited Google account, and confirm
  the dashboard opens with that tenant's admin and no business records.
- Try an existing invited email on `/signup`; it must not create a new tenant.
- Sign in with an invited active account and confirm `/dashboard` opens.
- Confirm `/api/auth/me` returns the expected tenant-scoped user.
- Try an uninvited account and confirm access is denied.
- Suspend the user or tenant and confirm access is denied.
- Confirm browser storage and redirect URLs contain no Google or CRM tokens.
- Confirm password plus WhatsApp OTP login still works.
- Confirm production cookies have the `Secure` and `HttpOnly` attributes.

## Troubleshooting

`redirect_uri_mismatch` means the value in `GOOGLE_OIDC_REDIRECT_URI` differs
from the authorized redirect URI in Google Cloud. Compare every character and
restart the backend after changing configuration.

If the button is not shown, check that all three Google credentials are set,
`GOOGLE_OIDC_ENABLED=1`, the tenant slug exists and is active, and the redirect
URI is HTTPS or an allowed localhost URI.

## Rotation and rollback

To rotate credentials, create a replacement OAuth client, update the backend
secret values, update the authorized redirect URI, and restart the backend.
Existing CRM sessions remain governed by CRM session expiry and revocation.

For immediate rollback, set `GOOGLE_OIDC_ENABLED=0` and restart the backend.
Password and OTP authentication remain available. Existing identity links may
remain in the database; they contain identifiers, not Google access tokens.
