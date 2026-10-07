#!/usr/bin/env bash
set -Eeuo pipefail

# Restores one compressed Finance backup into a disposable MySQL container.
# It never connects to, alters, or replaces the live production database.

if [[ $# -ne 1 ]]; then
  echo "Usage: $0 /absolute/path/to/finance-backup.sql.gz" >&2
  exit 64
fi

backup_file="$1"
if [[ ! -f "${backup_file}" ]]; then
  echo "Backup file was not found: ${backup_file}" >&2
  exit 1
fi
if [[ "${backup_file}" != *.sql.gz ]]; then
  echo "Backup file must be a .sql.gz file." >&2
  exit 1
fi
if [[ -f "${backup_file}.sha256" ]]; then
  (cd "$(dirname "${backup_file}")" && sha256sum --check "$(basename "${backup_file}").sha256")
fi
gzip -t "${backup_file}"

container_name="finance-backup-verify-$(date +%s)-$RANDOM"
temporary_password="$(od -An -N24 -tx1 /dev/urandom | tr -d ' \n')"

cleanup() { docker rm -f "${container_name}" >/dev/null 2>&1 || true; }
trap cleanup EXIT

docker run -d --rm --name "${container_name}" \
  -e MYSQL_ROOT_PASSWORD="${temporary_password}" \
  --tmpfs /var/lib/mysql:rw,noexec,nosuid,size=1g \
  mysql:8.4 >/dev/null

for _ in $(seq 1 60); do
  if docker exec "${container_name}" mysqladmin ping -h127.0.0.1 -uroot -p"${temporary_password}" --silent >/dev/null 2>&1; then
    break
  fi
  sleep 2
done
docker exec "${container_name}" mysqladmin ping -h127.0.0.1 -uroot -p"${temporary_password}" --silent >/dev/null

echo "Restoring backup into disposable verification container..."
gzip -dc "${backup_file}" | docker exec -i -e MYSQL_PWD="${temporary_password}" "${container_name}" mysql -uroot

database_count="$(docker exec -e MYSQL_PWD="${temporary_password}" "${container_name}" mysql -N -uroot -e "SELECT COUNT(*) FROM information_schema.schemata WHERE schema_name NOT IN ('information_schema', 'mysql', 'performance_schema', 'sys');")"
if [[ "${database_count}" -lt 1 ]]; then
  echo "Restore verification failed: the backup did not restore an application database." >&2
  exit 1
fi

echo "Restore verification passed. The temporary verification container will now be removed."
