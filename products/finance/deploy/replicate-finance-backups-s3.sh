#!/usr/bin/env bash
set -Eeuo pipefail

# Copies verified Finance backup files to an S3-compatible bucket. It never
# deletes remote objects and requires server-side encryption for each upload.

finance_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
backup_dir="${FINANCE_BACKUP_DIR:-${finance_dir}/backups/mysql}"
bucket="${FINANCE_S3_BUCKET:-}"
prefix="${FINANCE_S3_PREFIX:-digidara-finance/mysql}"
encryption="${FINANCE_S3_ENCRYPTION:-AES256}"
endpoint_url="${FINANCE_S3_ENDPOINT_URL:-}"

if ! command -v aws >/dev/null 2>&1; then
  echo "AWS CLI is required for off-server backup replication." >&2
  exit 69
fi
if [[ -z "${bucket}" ]]; then
  echo "FINANCE_S3_BUCKET must name the encrypted off-server backup bucket." >&2
  exit 64
fi
if [[ ! "${bucket}" =~ ^[a-z0-9][a-z0-9.-]{1,61}[a-z0-9]$ ]]; then
  echo "FINANCE_S3_BUCKET is not a valid bucket name." >&2
  exit 64
fi
if [[ ! -d "${backup_dir}" ]]; then
  echo "Finance backup directory was not found: ${backup_dir}" >&2
  exit 1
fi
if [[ "${encryption}" != "AES256" && "${encryption}" != "aws:kms" ]]; then
  echo "FINANCE_S3_ENCRYPTION must be AES256 or aws:kms." >&2
  exit 64
fi

aws_args=()
if [[ -n "${endpoint_url}" ]]; then
  aws_args+=(--endpoint-url "${endpoint_url}")
fi

shopt -s nullglob
files=("${backup_dir}"/finance-*.sql.gz "${backup_dir}"/finance-*.sql.gz.sha256)
if (( ${#files[@]} == 0 )); then
  echo "No Finance backup files were found in: ${backup_dir}" >&2
  exit 1
fi

echo "Checking access to off-server Finance backup bucket: ${bucket}"
aws "${aws_args[@]}" s3api head-bucket --bucket "${bucket}"

for file in "${files[@]}"; do
  object_key="${prefix%/}/$(basename "${file}")"
  echo "Uploading encrypted backup object: ${object_key}"
  aws "${aws_args[@]}" s3 cp "${file}" "s3://${bucket}/${object_key}" --sse "${encryption}" --only-show-errors
  aws "${aws_args[@]}" s3api head-object --bucket "${bucket}" --key "${object_key}" >/dev/null
done

echo "Off-server Finance backup replication completed. Remote objects were not deleted."
