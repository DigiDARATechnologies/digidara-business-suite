#!/usr/bin/env bash
# Works under both bash (shebang honoured) and POSIX sh (called via sh smoke.sh).
# pipefail is bash-only; use a compatibility guard.
set -eu
# shellcheck disable=SC3040
(set -o pipefail 2>/dev/null) && set -o pipefail || true

base_url="${PEOPLE_SMOKE_BASE_URL:-}"
attempts="${PEOPLE_SMOKE_ATTEMPTS:-90}"

# The self-hosted deploy script uses an isolated Compose project whose
# frontend port can be published dynamically. Discover its port when the
# caller did not provide a target URL.
if [ -z "$base_url" ]; then
  deploy_project="${PEOPLE_DEPLOY_PROJECT:-people-test}"
  discovered_port=""
  if command -v docker >/dev/null 2>&1; then
    frontend_id="$(docker ps -q --filter "name=${deploy_project}-frontend" | head -n 1)"
    if [ -n "$frontend_id" ]; then
      discovered_port="$(docker inspect --format '{{(index (index .NetworkSettings.Ports "80/tcp") 0).HostPort}}' "$frontend_id" 2>/dev/null || true)"
      if [ -z "$discovered_port" ]; then
        discovered_port="$(docker port "$frontend_id" 80 2>/dev/null | awk -F: '{print $NF}' | head -n 1 || true)"
      fi
    fi
  fi

  # Probe candidate ports to find which one responds to People backend health.
  # Try: discovered docker port, env-configured FRONTEND_PORT, then 8081, 8080.
  base_url=""
  for port in "$discovered_port" "${FRONTEND_PORT:-}" 8081 8080; do
    [ -n "$port" ] || continue
    if curl --fail --silent --max-time 2 "http://127.0.0.1:${port}/api/health" >/dev/null 2>&1; then
      base_url="http://127.0.0.1:${port}"
      break
    fi
  done

  # Fallback when services are still starting up: use the first non-empty candidate
  if [ -z "$base_url" ]; then
    if [ -n "$discovered_port" ]; then
      base_url="http://127.0.0.1:${discovered_port}"
    elif [ -n "${FRONTEND_PORT:-}" ]; then
      base_url="http://127.0.0.1:${FRONTEND_PORT}"
    else
      base_url="http://127.0.0.1:8080"
    fi
  fi
fi

echo "Smoke target: $base_url"

request() {
  curl --fail --silent --show-error --max-time 10 "$1"
}

wait_for() {
  local url="$1"
  local label="$2"
  local attempt=1
  while [ "$attempt" -le "$attempts" ]; do
    if request "$url" >/dev/null; then
      echo "$label ok"
      return 0
    fi
    sleep 2
    attempt=$((attempt + 1))
  done
  echo "$label failed after $attempts attempts: $url" >&2
  return 1
}

wait_for "$base_url/" "frontend"
wait_for "$base_url/api/health" "backend health"
wait_for "$base_url/api/ready" "backend readiness"

health="$(request "$base_url/api/health")"
ready="$(request "$base_url/api/ready")"
case "$health" in *'"status"'*) ;; *) echo "health response has no status" >&2; exit 1 ;; esac
case "$ready" in *'"status"'*) ;; *) echo "readiness response has no status" >&2; exit 1 ;; esac

echo "People post-deploy smoke gate passed"
