# Tenant Google sign-in

Google sign-in is an optional, invite-only authentication method. Google proves
the person's identity; CRM remains authoritative for tenant membership, account
status, role, and permissions.

## Flow

1. Open `/login` and choose **Continue with Google**. No company code is required.
2. CRM creates a short-lived, single-use database transaction containing a
   hashed OAuth state value, nonce, and safe return path.
3. Google authenticates the user using OpenID Connect scopes `openid email profile`.
4. The backend exchanges the authorization code, verifies the signed ID token,
   and checks issuer, audience, time, nonce, verified email, and `sub`.
5. CRM finds an existing link for Google's stable `sub` identifier. On first
   use, it finds the invited user by verified email and creates that link.
   The linked user's tenant determines which company dashboard opens.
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
GOOGLE_OIDC_CLIENT_ID=000000000000-example.apps.googleusercontent.com
GOOGLE_OIDC_CLIENT_SECRET=replace-with-secret-manager-value
GOOGLE_OIDC_REDIRECT_URI=http://localhost:5002/api/auth/google/callback
GOOGLE_OIDC_STATE_TTL_SECONDS=300
CRM_FRONTEND_URL=http://localhost:5173
```

Production redirect URIs must use HTTPS. Plain HTTP is accepted only for
`localhost` and `127.0.0.1`. `CRM_FRONTEND_URL` must be the public frontend
origin, without a trailing path.

Apply `backend/migrations/20260925_google_oidc_login.sql` to an existing MySQL
database before deploying the application. Fresh installations receive the
same tables from `backend/schema.sql`.

## Provisioning and tenant behaviour

An administrator must create or invite the CRM user before their first Google
login. The normalized, Google-verified email must uniquely match the user's
email in an active tenant. Google login never creates tenants, users, roles, or
admins.

If the same Google account belongs to multiple tenants, CRM does not guess;
the user must use a tenant-specific `/t/<tenant-slug>/login` link. Existing
roles and permissions are unchanged.

## Verification checklist

- Open `/login` and confirm the Google button is available without a company code.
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
