# Finance production operations

## Backup and recovery

The scripts in `deploy/` read only the required database values from the Finance production `.env` at runtime; they never source or execute the file. Do not commit that file, backup files, checksums, or storage credentials.

Install the scripts on the production host with executable permissions:

```bash
chmod 750 deploy/backup-finance-mysql.sh deploy/verify-finance-backup.sh deploy/verify-latest-finance-backup.sh deploy/check-finance-health.sh deploy/install-finance-operations-cron.sh deploy/audit-finance-production-env.sh deploy/replicate-finance-backups-s3.sh
```

Create a verified local backup:

```bash
FINANCE_DIR=/path/to/products/finance \
FINANCE_BACKUP_DIR=/srv/backups/digidara-finance/mysql \
FINANCE_BACKUP_RETENTION_DAYS=35 \
/path/to/products/finance/deploy/backup-finance-mysql.sh
```

The backup script uses `mysqldump --single-transaction`, compresses the result, validates the gzip stream, and writes a SHA-256 checksum. It does not alter the production database.

Verify a backup by restoring it into a short-lived isolated MySQL 8.4 container:

```bash
/path/to/products/finance/deploy/verify-finance-backup.sh \
  /srv/backups/digidara-finance/mysql/finance-digidara_finance-YYYYMMDDTHHMMSSZ.sql.gz
```

The restore-verification script never connects to the live Finance MySQL container. It removes its temporary database container when it exits.

## Schedule

Install the Finance-owned system cron file as root. This does not modify aaPanel's existing crontab:

```bash
FINANCE_BACKUP_DIR=/srv/backups/digidara-finance/mysql \
/path/to/products/finance/deploy/install-finance-operations-cron.sh
```

It installs a daily 02:15 backup, a monthly 04:30 isolated restore verification, and a health check every 10 minutes. The schedule is stored at `/etc/cron.d/digidara-finance-backup`.

Copy successful backups to encrypted off-server storage. Local Docker volumes and local disk alone do not provide disaster recovery.

### Encrypted off-server replication

`deploy/replicate-finance-backups-s3.sh` uploads backup archives and their SHA-256 checksums to an S3-compatible bucket without deleting remote objects. It requires server-side encryption (`AES256` by default) and supports AWS S3 or a compatible endpoint such as Backblaze B2.

Keep storage credentials in the root user's AWS CLI profile (`/root/.aws/credentials`, mode `600`) or another protected server-side credential mechanism. Do **not** put storage credentials in the Finance `.env`, browser, repository, or GitHub workflow logs.

After creating an encrypted bucket and configuring credentials, run:

```bash
FINANCE_BACKUP_DIR=/srv/backups/digidara-finance/mysql \
FINANCE_S3_BUCKET=your-private-encrypted-bucket \
/path/to/products/finance/deploy/replicate-finance-backups-s3.sh
```

For an S3-compatible provider, set `FINANCE_S3_ENDPOINT_URL` to its documented endpoint. After a successful manual replication, schedule it separately from the local backup job.

## Production health checks

- API/database: `https://finance.digidaraaiagents.com/api/health`
- Frontend container: `docker inspect --format '{{.State.Health.Status}}' digidara-finance-frontend`
- Backend container: `docker inspect --format '{{.State.Health.Status}}' digidara-finance-backend`
- Disk capacity: `df -h /`

Alert on non-200 API health responses, unhealthy/restarting containers, backup/restore failures, and disk usage above the agreed threshold.

`deploy/check-finance-health.sh` checks those conditions without changing production data. It exits non-zero on failure, so it can be used by an external uptime monitor or alerting service. Its defaults are a maximum root-disk usage of 85% and a maximum backup age of 30 hours; override them with `FINANCE_MAX_DISK_PERCENT` and `FINANCE_MAX_BACKUP_AGE_HOURS` when necessary.

## Secrets and access

- Store production credentials only in the server environment file and GitHub Environment secrets; never commit them or paste them into tickets, chat, or logs.
- Rotate `DB_PASSWORD`, `JWT_SECRET`, SMTP credentials, AI-provider keys, and the default-admin password immediately if exposed.
- After rotating a credential, update the server environment, deploy, verify `/api/health`, and confirm the affected workflow (login, email, or AI) before revoking the previous credential.
- Restrict production deployment secrets to the Finance production environment and require review for changes to the deployment workflow.

Run the non-printing production environment audit before and after secret rotation:

```bash
/path/to/products/finance/deploy/audit-finance-production-env.sh
```

The audit checks environment-file permissions, production HTTPS and CORS configuration, minimum secret lengths, and complete SMTP configuration. It does not source the dotenv file or print credentials.
