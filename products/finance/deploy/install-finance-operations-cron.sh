#!/usr/bin/env bash
set -Eeuo pipefail

# Installs only the Finance-owned system cron file. This avoids editing an
# operator's aaPanel crontab and keeps the schedule consistent across deploys.

if [[ "$(id -u)" -ne 0 ]]; then
  echo "Run this installer as root." >&2
  exit 77
fi

script_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
finance_dir="$(cd "${script_dir}/.." && pwd)"
cron_file="${FINANCE_CRON_FILE:-/etc/cron.d/digidara-finance-backup}"
backup_dir="${FINANCE_BACKUP_DIR:-/srv/backups/digidara-finance/mysql}"

for script in backup-finance-mysql.sh verify-latest-finance-backup.sh check-finance-health.sh; do
  if [[ ! -x "${script_dir}/${script}" ]]; then
    echo "Required executable script was not found: ${script_dir}/${script}" >&2
    exit 1
  fi
done

install -d -m 0755 "$(dirname "${cron_file}")"
temporary_file="$(mktemp "${cron_file}.XXXXXX")"
cleanup() { rm -f "${temporary_file}"; }
trap cleanup EXIT

printf '%s\n' \
  "FINANCE_BACKUP_DIR=${backup_dir}" \
  "15 2 * * * root ${script_dir}/backup-finance-mysql.sh >> /var/log/digidara-finance-backup.log 2>&1" \
  "30 4 1 * * root ${script_dir}/verify-latest-finance-backup.sh >> /var/log/digidara-finance-backup-verify.log 2>&1" \
  "*/10 * * * * root ${script_dir}/check-finance-health.sh >> /var/log/digidara-finance-health.log 2>&1" \
  > "${temporary_file}"

install -o root -g root -m 0644 "${temporary_file}" "${cron_file}"
echo "Installed Finance operations schedule: ${cron_file}"
printf '%s\n' "Backup directory: ${backup_dir}"
