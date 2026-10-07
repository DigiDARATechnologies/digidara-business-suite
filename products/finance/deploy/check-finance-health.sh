#!/usr/bin/env bash
set -Eeuo pipefail

# Performs non-mutating readiness checks for the deployed Finance stack. It is
# intended for cron or an external monitor and exits non-zero on any failure.

health_url="${FINANCE_HEALTH_URL:-https://finance.digidaraaiagents.com/api/health}"
backup_dir="${FINANCE_BACKUP_DIR:-$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)/backups/mysql}"
max_disk_percent="${FINANCE_MAX_DISK_PERCENT:-85}"
max_backup_age_hours="${FINANCE_MAX_BACKUP_AGE_HOURS:-30}"
containers=(
  "${FINANCE_MYSQL_CONTAINER:-digidara-finance-mysql}"
  "${FINANCE_BACKEND_CONTAINER:-digidara-finance-backend}"
  "${FINANCE_FRONTEND_CONTAINER:-digidara-finance-frontend}"
)

for numeric_value in "${max_disk_percent}" "${max_backup_age_hours}"; do
  if [[ ! "${numeric_value}" =~ ^[0-9]+$ ]]; then
    echo "Monitoring thresholds must be whole numbers." >&2
    exit 64
  fi
done

failures=0
report_failure() {
  echo "FAIL: $*" >&2
  failures=$((failures + 1))
}

echo "Finance health check started: $(date -u +%Y-%m-%dT%H:%M:%SZ)"

if curl --fail --silent --show-error --max-time 15 "${health_url}" >/dev/null; then
  echo "OK: public API health endpoint"
else
  report_failure "public API health endpoint is unavailable: ${health_url}"
fi

for container in "${containers[@]}"; do
  if ! status="$(docker inspect --format '{{if .State.Health}}{{.State.Health.Status}}{{else}}{{.State.Status}}{{end}}' "${container}" 2>/dev/null)"; then
    report_failure "container was not found: ${container}"
  elif [[ "${status}" == "healthy" || "${status}" == "running" ]]; then
    echo "OK: ${container} (${status})"
  else
    report_failure "${container} status is ${status}"
  fi
done

disk_percent="$(df -P / | awk 'NR == 2 {gsub(/%/, "", $5); print $5}')"
if [[ -z "${disk_percent}" || ! "${disk_percent}" =~ ^[0-9]+$ ]]; then
  report_failure "could not determine root filesystem usage"
elif (( disk_percent >= max_disk_percent )); then
  report_failure "root filesystem usage is ${disk_percent}% (threshold: ${max_disk_percent}%)"
else
  echo "OK: root filesystem usage is ${disk_percent}%"
fi

latest_backup=""
if [[ -d "${backup_dir}" ]]; then
  latest_backup="$(find "${backup_dir}" -maxdepth 1 -type f -name 'finance-*.sql.gz' -printf '%T@ %p\n' | sort -nr | head -n 1 | cut -d' ' -f2-)"
fi
if [[ -z "${latest_backup}" ]]; then
  report_failure "no Finance backup found in ${backup_dir}"
else
  backup_age_hours=$(( ($(date +%s) - $(stat -c %Y "${latest_backup}")) / 3600 ))
  if (( backup_age_hours > max_backup_age_hours )); then
    report_failure "latest backup is ${backup_age_hours} hours old (threshold: ${max_backup_age_hours}): ${latest_backup}"
  else
    echo "OK: latest backup is ${backup_age_hours} hours old"
  fi
fi

if (( failures > 0 )); then
  echo "Finance health check failed with ${failures} issue(s)." >&2
  exit 1
fi

echo "Finance health check passed."
