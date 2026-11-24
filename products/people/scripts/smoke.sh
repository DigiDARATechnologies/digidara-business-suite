#!/usr/bin/env bash
set -euo pipefail

base_url="${PEOPLE_SMOKE_BASE_URL:-}"
attempts="${PEOPLE_SMOKE_ATTEMPTS:-90}"

# The self-hosted deploy script uses an isolated Compose project whose
# frontend port can be published dynamically.  Discover its port when the
# caller did not provide a target URL.  For a normal local stack there is no
# people-test container, so the documented localhost:8080 default remains.
if [[ -z "$base_url" ]]; then
  deploy_project="${PEOPLE_DEPLOY_PROJECT:-people-test}"
  if command -v docker >/dev/null 2>&1; then
    frontend_id="$(docker ps -q --filter "name=${deploy_project}-frontend" | head -n 1)"
    if [[ -n "$frontend_id" ]]; then
      frontend_port="$(docker inspect --format '{{(index (index .NetworkSettings.Ports "80/tcp") 0).HostPort}}' "$frontend_id" 2>/dev/null || true)"
      if [[ -n "$frontend_port" ]]; then
        base_url="http://127.0.0.1:${frontend_port}"
      fi
    fi
  fi
  base_url="${base_url:-http://127.0.0.1:8080}"
fi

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
