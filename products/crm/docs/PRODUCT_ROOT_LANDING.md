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

Production uses BILLING_GST_INCLUSIVE=true, BILLING_LIVE_VALIDATION_ENABLED=false and BILLING_CHECKOUT_ENABLED=true. Configure the approved account API credentials and a product-specific RAZORPAY_WEBHOOK_SECRET privately. Base catalog prices exclude GST; the recurring provider plans include 18% GST. Store the new account plan IDs in crm_plans; retain existing paid allowances and review old unfinished checkouts before account migration.
