#!/usr/bin/env bash
set -Eeuo pipefail

# Creates a consistent, compressed MySQL backup from the running Finance
# container. The live database is never modified by this script.

finance_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
env_file="${FINANCE_ENV_FILE:-${finance_dir}/.env}"
backup_dir="${FINANCE_BACKUP_DIR:-${finance_dir}/backups/mysql}"
mysql_container="${FINANCE_MYSQL_CONTAINER:-digidara-finance-mysql}"
retention_days="${FINANCE_BACKUP_RETENTION_DAYS:-35}"

if [[ ! -r "${env_file}" ]]; then
  echo "Finance environment file is not readable: ${env_file}" >&2
  exit 1
fi

# Read only the database keys we need. A dotenv file is configuration, not a
# shell script: sourcing it would execute values containing shell characters.
read_dotenv_value() {
  local key="$1"
  local line value
  line="$(grep -E "^[[:space:]]*(export[[:space:]]+)?${key}=" "${env_file}" | tail -n 1 || true)"
  value="${line#*=}"
  value="${value%$'\r'}"
  if [[ "${value}" =~ ^\".*\"$ || "${value}" =~ ^\'.*\'$ ]]; then
    value="${value:1:${#value}-2}"
  fi
  printf '%s' "${value}"
}

DB_NAME="${DB_NAME:-$(read_dotenv_value DB_NAME)}"
DB_USER="${DB_USER:-$(read_dotenv_value DB_USER)}"
DB_PASSWORD="${DB_PASSWORD:-$(read_dotenv_value DB_PASSWORD)}"

: "${DB_NAME:?DB_NAME must be set in the Finance environment file}"
: "${DB_PASSWORD:?DB_PASSWORD must be set in the Finance environment file}"

if [[ ! "${DB_NAME}" =~ ^[A-Za-z0-9_]+$ ]]; then
  echo "DB_NAME must contain only letters, numbers, and underscores." >&2
  exit 1
fi
if [[ ! "${retention_days}" =~ ^[0-9]+$ ]]; then
  echo "FINANCE_BACKUP_RETENTION_DAYS must be a whole number." >&2
  exit 1
fi
if ! docker inspect --type container "${mysql_container}" >/dev/null 2>&1; then
  echo "Finance MySQL container was not found: ${mysql_container}" >&2
  exit 1
fi

umask 077
mkdir -p "${backup_dir}"
timestamp="$(date -u +%Y%m%dT%H%M%SZ)"
backup_file="${backup_dir}/finance-${DB_NAME}-${timestamp}.sql.gz"
temporary_file="${backup_file}.partial"

cleanup() { rm -f "${temporary_file}"; }
trap cleanup EXIT

echo "Creating Finance MySQL backup: ${backup_file}"
docker exec -e MYSQL_PWD="${DB_PASSWORD}" "${mysql_container}" \
  mysqldump --user="${DB_USER:-root}" --single-transaction --quick --routines --events --triggers --databases "${DB_NAME}" \
  | gzip -9 > "${temporary_file}"

gzip -t "${temporary_file}"
mv "${temporary_file}" "${backup_file}"
sha256sum "${backup_file}" > "${backup_file}.sha256"

# Keep a bounded local recovery window. Copy verified backups to off-server
# storage separately; local retention is not a substitute for disaster recovery.
find "${backup_dir}" -type f \( -name 'finance-*.sql.gz' -o -name 'finance-*.sql.gz.sha256' \) -mtime +"${retention_days}" -delete

echo "Backup completed and verified: ${backup_file}"
