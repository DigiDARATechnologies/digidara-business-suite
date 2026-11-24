# Razorpay monthly autopay — deploy and live test

Customers subscribe on **Settings → Plan & Billing** and pay by Razorpay
autopay (UPI AutoPay, card or netbanking/debit-card e-mandate), charged
automatically every month. Monthly only; a yearly cycle can be added later
with `RZP_CRM_PLAN_<PLAN>_Y` settings.

| Plan | Ex-GST | GST 18% | Razorpay plan amount (incl. GST) |
|---|---|---|---|
| starter | ₹999 | ₹179.82 | ₹1,178.82 |
| growth | ₹2,999 | ₹539.82 | ₹3,538.82 |
| pro | ₹6,999 | ₹1,259.82 | ₹8,258.82 |
| business | ₹14,999 | ₹2,699.82 | ₹17,698.82 |

The CRM never creates Razorpay plans and never changes the API keys (the same
account serves Tely, Voice AI and Automation).

## Access rule

| Situation | Access |
|---|---|
| Trial, active or authorised subscription, exempt workspace | Full |
| Autopay payment failed (pending/halted) | Full for 3 days, red banner |
| …then, or a trial / paid period / cancelled plan has ended | Read-only for 7 days |
| …then | Locked: Admin → billing page, Employee → "subscription inactive" |

Locking only starts once `BILLING_LOCK_START` is set. Workspaces whose access
ended earlier get their 7 read-only days counted from that date.

## Legacy subscriptions

Every subscription that existed before autopay (including the two
"BizDARA CRM Pro Monthly" `plan_TynyXfHvl6KA6d` subscriptions) is marked
`is_legacy`. They keep their own price and are never patched or repriced. They
are cancelled only if the workspace admin turns autopay off, or after the
admin's replacement subscription is authorised (change of plan).

## Deploy

1. **Back up the database.**
2. **Migration** (additive, safe to re-run):
   ```sh
   docker exec -i <mysql-container> sh -c 'MYSQL_PWD="$MYSQL_ROOT_PASSWORD" mysql -uroot digidara_crm12' \
     < backend/migrations/20261125_razorpay_autopay.sql
   ```
   The last statement lists the existing Razorpay subscriptions and their
   workspaces. Check that the two legacy Pro subscriptions are mapped to the
   right workspaces (`is_legacy = 1`).
3. **Razorpay dashboard → Subscriptions → Plans**: create four monthly plans
   (interval 1, INR) with the amounts in the table above.
4. **Server `.env`** (never commit):
   ```
   RZP_KEY_ID=...            # or keep the existing BILLING_RAZORPAY_KEY_ID
   RZP_KEY_SECRET=...        # or keep the existing BILLING_RAZORPAY_KEY_SECRET
   RZP_CRM_WEBHOOK_SECRET=...   # or keep RAZORPAY_WEBHOOK_SECRET
   RZP_CRM_PLAN_STARTER_M=plan_...
   RZP_CRM_PLAN_GROWTH_M=plan_...
   RZP_CRM_PLAN_PRO_M=plan_...
   RZP_CRM_PLAN_BUSINESS_M=plan_...
   BILLING_LOCK_START=YYYY-MM-DD   # leave empty until you want locking
   ```
   If anything is missing the CRM still runs, logs `BILLING NOT CONFIGURED`
   and shows "Billing temporarily unavailable" on the billing page.
5. **Compose**: add the `billing-reconcile-worker` service (see
   `docker-compose.yml`) to `docker-compose.server.yml`, then rebuild and
   recreate every service built from `./backend` plus the frontend:
   ```sh
   docker compose -f docker-compose.server.yml build backend frontend billing-reconcile-worker
   docker compose -f docker-compose.server.yml up -d --no-build --force-recreate backend frontend billing-reconcile-worker
   ```
6. **Host nginx (aaPanel)**:
   - `/api/` (including `/api/razorpay/webhook`) must proxy to the backend
     unchanged: no body rewriting, no auth, no caching. Run `nginx -t` before
     reloading.
   - If the host sets its own `Content-Security-Policy` for crm.bizdara.com, add
     `https://checkout.razorpay.com` to `script-src`,
     `https://api.razorpay.com https://checkout.razorpay.com` to `frame-src`
     and `https://*.razorpay.com` to `img-src` (the container's
     `frontend/nginx.conf` already has them).
7. **Razorpay dashboard → Webhooks** for the CRM: URL
   `https://crm.bizdara.com/api/razorpay/webhook` (the old
   `/api/billing/webhook` keeps working), secret = `RZP_CRM_WEBHOOK_SECRET`,
   events: `subscription.authenticated`, `subscription.activated`,
   `subscription.charged`, `subscription.pending`, `subscription.halted`,
   `subscription.cancelled`, `subscription.completed`, `subscription.updated`,
   `payment.failed`, `invoice.paid`, and keep `payment.captured` (old payment
   page purchases).
8. **Smoke checks**
   ```sh
   curl -s https://crm.bizdara.com/api/health
   curl -s -o /dev/null -w '%{http_code}\n' -X POST https://crm.bizdara.com/api/razorpay/webhook \
     -H 'Content-Type: application/json' -H 'X-Razorpay-Signature: bad' -d '{}'   # expect 400
   docker compose -f docker-compose.server.yml logs --since=10m backend billing-reconcile-worker | grep -i billing
   ```

## Live test with ₹1 (your own UPI), then cancel

Use a separate test workspace: the DigiDARA company workspace is exempt and
cannot subscribe.

1. In Razorpay create a monthly plan of ₹1 ("CRM autopay test").
2. Temporarily set `RZP_CRM_PLAN_STARTER_M` to that plan ID and recreate the
   backend.
3. Sign in to the test workspace as Admin → Plan & Billing. The Starter card
   must show "₹999 + GST /month" and the confirm modal the full price (the
   test plan only changes what Razorpay charges).
4. Subscribe with your UPI app and approve the mandate.
   - In trial: Razorpay authorises now; the first ₹1 debit happens at trial
     end. To test a charge immediately, use a workspace whose trial has ended.
5. Check: the billing page shows "Autopay set up"/"Active", the payment
   method is UPI, the Razorpay dashboard shows the subscription with notes
   `app=crm, workspace_id=<id>`, and after the charge the "Autopay payments"
   table has one row with an invoice link (the link can take up to an hour,
   filled by the reconcile worker).
6. Webhook log: Razorpay dashboard → Webhooks → deliveries all `200`.
7. Click **Turn off autopay** → Razorpay shows "cancel at cycle end"; the page
   shows "Access until <date>".
8. Restore `RZP_CRM_PLAN_STARTER_M` to the real Starter plan and recreate the
   backend. Optionally cancel the test subscription immediately in the
   Razorpay dashboard.
