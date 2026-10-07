#!/usr/bin/env bash
set -Eeuo pipefail

# Finds the newest Finance backup and restores it only into the disposable
# verification container created by verify-finance-backup.sh.

script_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
backup_dir="${FINANCE_BACKUP_DIR:-${script_dir}/../backups/mysql}"

if [[ ! -d "${backup_dir}" ]]; then
  echo "Finance backup directory was not found: ${backup_dir}" >&2
  exit 1
fi

latest_backup="$(find "${backup_dir}" -maxdepth 1 -type f -name 'finance-*.sql.gz' -printf '%T@ %p\n' | sort -nr | head -n 1 | cut -d' ' -f2-)"
if [[ -z "${latest_backup}" ]]; then
  echo "No Finance backup files were found in: ${backup_dir}" >&2
  exit 1
fi

echo "Verifying newest Finance backup: ${latest_backup}"
exec "${script_dir}/verify-finance-backup.sh" "${latest_backup}"
