#!/usr/bin/env bash
set -euo pipefail

base_url="${PEOPLE_SMOKE_BASE_URL:-http://127.0.0.1:8080}"
attempts="${PEOPLE_SMOKE_ATTEMPTS:-90}"

request() {
  curl --fail --silent --show-error --max-time 10 "$1"
}

wait_for() {
  local url="$1"
  local label="$2"
  for ((attempt = 1; attempt <= attempts; attempt++)); do
    if request "$url" >/dev/null; then
      echo "$label ok"
      return 0
    fi
    sleep 2
  done
  echo "$label failed after $attempts attempts: $url" >&2
  return 1
}

wait_for "$base_url/" "frontend"
wait_for "$base_url/api/health" "backend health"
wait_for "$base_url/api/ready" "backend readiness"

health="$(request "$base_url/api/health")"
ready="$(request "$base_url/api/ready")"
[[ "$health" == *'"status"'* ]] || { echo "health response has no status" >&2; exit 1; }
[[ "$ready" == *'"status"'* ]] || { echo "readiness response has no status" >&2; exit 1; }

echo "People post-deploy smoke gate passed"
