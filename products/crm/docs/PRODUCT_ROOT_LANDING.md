# Product root landing page (11 November 2026)

The aaPanel vhost for crm.bizdara.com serves the shared business landing release at its root. The application continues serving login and other routes. Keep these locations before the app proxy:

```nginx
location = / {
    root /www/wwwroot/bizdara.com/current;
    try_files /crm/index.html =404;
}
location ^~ /crm/ {
    root /www/wwwroot/bizdara.com/current;
    try_files $uri $uri/index.html /crm/index.html;
}
```

The remaining app/API proxy locations stay in place. Validate with nginx -t before reloading. CRM also allows https://fonts.googleapis.com in style-src and https://fonts.gstatic.com in font-src for this marketing page.

Razorpay credentials and webhook secrets are server-only settings and are never committed. Database plan mappings and unpaid-checkout migration backups remain private server data.

## Recurring billing on the approved account

CRM subscriptions use Razorpay monthly autopay with plan IDs from server settings (RZP_CRM_PLAN_*); the CRM never creates Razorpay plans. Deploy steps, settings and the live test are in docs/RAZORPAY_AUTOPAY.md. Base catalogue prices exclude GST; the Razorpay plans include 18% GST. Pre-autopay subscriptions are kept as legacy at their original price.
