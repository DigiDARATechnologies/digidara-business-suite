#!/usr/bin/env bash
set -Eeuo pipefail

# Audits the Finance production dotenv file without sourcing or printing secret
# values. It is safe to run on a production server before or after a rotation.

finance_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
env_file="${FINANCE_ENV_FILE:-${finance_dir}/.env}"

if [[ ! -r "${env_file}" ]]; then
  echo "Finance environment file is not readable: ${env_file}" >&2
  exit 1
fi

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

issues=0
report_issue() {
  echo "FAIL: $*" >&2
  issues=$((issues + 1))
}

required_value=""
require_value() {
  local key="$1"
  required_value="$(read_dotenv_value "${key}")"
  if [[ -z "${required_value}" ]]; then
    report_issue "${key} is missing or empty"
  fi
}

mode="$(stat -c '%a' "${env_file}")"
if (( (8#${mode} & 0077) != 0 )); then
  report_issue "${env_file} permissions are ${mode}; restrict the file to owner access (for example, chmod 600)"
else
  echo "OK: environment file permissions are restricted"
fi

require_value NODE_ENV
node_env="${required_value}"
if [[ "${node_env}" != "production" ]]; then
  report_issue "NODE_ENV must be production"
else
  echo "OK: NODE_ENV is production"
fi

require_value FRONTEND_URL
frontend_url="${required_value}"
if [[ -z "${frontend_url}" ]]; then
  :
elif [[ ! "${frontend_url}" =~ ^https:// ]]; then
  report_issue "FRONTEND_URL must use HTTPS in production"
elif [[ "${frontend_url}" =~ (localhost|127\.0\.0\.1) ]]; then
  report_issue "FRONTEND_URL must not point to localhost in production"
else
  echo "OK: FRONTEND_URL is a public HTTPS origin"
fi

require_value CORS_ORIGINS
cors_origins="${required_value}"
if [[ -z "${cors_origins}" ]]; then
  :
elif [[ "${cors_origins}" =~ (localhost|127\.0\.0\.1) ]]; then
  report_issue "CORS_ORIGINS contains a local development origin"
else
  echo "OK: CORS_ORIGINS contains no local development origin"
fi

require_value JWT_SECRET
jwt_secret="${required_value}"
if (( ${#jwt_secret} < 32 )); then
  report_issue "JWT_SECRET must be at least 32 characters"
else
  echo "OK: JWT_SECRET meets the minimum length"
fi

require_value DB_PASSWORD
db_password="${required_value}"
if (( ${#db_password} < 16 )); then
  report_issue "DB_PASSWORD must be at least 16 characters"
else
  echo "OK: DB_PASSWORD meets the minimum length"
fi

smtp_present=0
smtp_missing=0
for key in SMTP_HOST SMTP_USER SMTP_PASS SMTP_FROM_EMAIL; do
  value="$(read_dotenv_value "${key}")"
  [[ -n "${value}" ]] && smtp_present=$((smtp_present + 1)) || smtp_missing=$((smtp_missing + 1))
done
if (( smtp_present > 0 && smtp_missing > 0 )); then
  report_issue "SMTP configuration is incomplete; configure SMTP_HOST, SMTP_USER, SMTP_PASS, and SMTP_FROM_EMAIL together"
elif (( smtp_present == 4 )); then
  echo "OK: SMTP delivery configuration is complete"
else
  report_issue "SMTP is not configured; email delivery features are unavailable"
fi

if (( issues > 0 )); then
  echo "Finance production environment audit failed with ${issues} issue(s)." >&2
  exit 1
fi

echo "Finance production environment audit passed."
