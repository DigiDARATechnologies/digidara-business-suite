# Finance production operations

## Backup and recovery

The scripts in `deploy/` read only the required database values from the Finance production `.env` at runtime; they never source or execute the file. Do not commit that file, backup files, checksums, or storage credentials.

Install the scripts on the production host with executable permissions:

```bash
chmod 750 deploy/backup-finance-mysql.sh deploy/verify-finance-backup.sh deploy/verify-latest-finance-backup.sh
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

Use a service account that can read the Finance `.env` and access Docker. Example cron entries:

```cron
15 2 * * * FINANCE_BACKUP_DIR=/srv/backups/digidara-finance/mysql /path/to/products/finance/deploy/backup-finance-mysql.sh >> /var/log/digidara-finance-backup.log 2>&1
30 4 1 * * FINANCE_BACKUP_DIR=/srv/backups/digidara-finance/mysql /path/to/products/finance/deploy/verify-latest-finance-backup.sh >> /var/log/digidara-finance-backup-verify.log 2>&1
```

Copy successful backups to encrypted off-server storage. Local Docker volumes and local disk alone do not provide disaster recovery.

## Production health checks

- API/database: `https://finance.digidaraaiagents.com/api/health`
- Frontend container: `docker inspect --format '{{.State.Health.Status}}' digidara-finance-frontend`
- Backend container: `docker inspect --format '{{.State.Health.Status}}' digidara-finance-backend`
- Disk capacity: `df -h /`

Alert on non-200 API health responses, unhealthy/restarting containers, backup/restore failures, and disk usage above the agreed threshold.
