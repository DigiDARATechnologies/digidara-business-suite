# Main business domain migration: bizdara.com

Scope: apex and www only. Product subdomains keep existing addresses.

DNS prerequisite in Hostinger > Domains > bizdara.com > DNS / Nameservers:
- A @ -> 72.61.236.216
- CNAME www -> bizdara.com
- Remove conflicting A/AAAA records for these two names only; retain MX/TXT and product records.

Staging nginx config: deploy/bizdara-http-staging.conf. Shares the existing atomic release directory, so future business-landing deployments update both domains. No existing site config changed during staging.

After both names resolve to this server: issue certbot webroot certificate for bizdara.com and www.bizdara.com using /www/wwwroot/bizdara.com/acme; enable HTTPS with that certificate and redirect HTTP to HTTPS. Verify every main website route, assets, VERSION and renewal configuration. Only after verification, redirect the old apex/www to https://bizdara.com preserving path and query. Extend deployment smoke checks to cover the new domain before retiring old routing. Keep old certificate and release backups.

Do not rename the storage directory merely to change the public domain. Do not replace product subdomain URLs in this phase.

2026-10-27 staging verified: nginx syntax passed and reloaded; local Host-based VERSION matches the existing release, /crm returns 200, /automation redirects to the existing product. Old public HTTPS site remains healthy. Public bizdara.com still points to 2.57.91.91; DNS, SSL activation and old-domain redirects remain pending the user's later DNS update.

Final phase: canonical URLs now use bizdara.com per route; deployment smoke checks use both new hosts. Existing release storage remains unchanged. The old apex/www are retained as redirect-only sites with their SSL certificates. Never delete their website directory in aaPanel. Product links keep existing subdomains.

2026-10-27 final migration: copied releases/backups to /www/wwwroot/bizdara.com; current symlink and deployment metadata reference only new releases. aaPanel bizdara.com path updated with panel database backup. Root-owned deployment helper backed up and updated. Old apex/www redirect preserving path/query; product vhosts untouched. nginx syntax and live redirect passed. All five release/rollback tests passed on Linux (Windows symlink replacement prevented two tests locally); all six frontend builds passed. Canonical preparation validated. SSL renewal dry-run pending. Old domain registration remains required for existing product subdomains until migration.

Final verification: Actions 40558148615 retry passed build/deploy; server VERSION 902039809fd4102e4ebf76a7a37d176b51bdb7ed. Both new hosts canonical URLs verified. SSL renewal dry-run succeeded. First deploy failed due CRLF in manually transferred helper shebang; normalized root helper to LF and retried successfully. New site independent; old main retained only for redirects.

2026-10-28 product stage: all six DNS names resolve. aaPanel native AddSite registered IDs 27-32, backed panel DB to /root/bizdara-product-migration-20261028002719. Issued shared SAN certificate products.bizdara.com for all six names; cloned working reverse proxies, TLS1.2/1.3 and existing security rules, original domains retained. CORS accepts new origins; runtime envs backed up mode600. CRM account/public/internal integration URLs and Voice public/internal integration URLs updated. People activation links updated. Automation frontend rebuilt with new API and public URLs; preserves old dashboard origin alongside new origin in backend CORS. Old Google/Meta/payment/telephony callbacks remain until external allowlists are updated. No tenant data or credentials moved. New backend health and preflight CORS checks passed for all products. React review: URL string changes only; no hook/component behaviour changes. All business landing builds passed.
