# Product root landing page (11 November 2026)

The aaPanel vhost for voiceai.bizdara.com serves the shared business landing release at its root. The application continues serving login and other routes. Keep these locations before the app proxy:

```nginx
location = / {
    root /www/wwwroot/bizdara.com/current;
    try_files /voiceai/index.html =404;
}
location ^~ /voiceai/ {
    root /www/wwwroot/bizdara.com/current;
    try_files $uri $uri/index.html /voiceai/index.html;
}
```

The remaining app/API proxy locations stay in place. Validate with nginx -t before reloading. CRM also allows https://fonts.googleapis.com in style-src and https://fonts.gstatic.com in font-src for this marketing page.

Razorpay credentials and webhook secrets are server-only settings and are never committed. Database plan mappings and unpaid-checkout migration backups remain private server data.

The frontend refresh workflow resolves the built Compose image tag if Docker no longer has the running container digest. It validates the image before replacing the business-domain frontend and retains the previous image for rollback.
