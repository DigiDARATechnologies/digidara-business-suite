#!/usr/bin/env bash
set -euo pipefail

# These suites exercise real MySQL migrations and deliberately alter schema
# state. Run each against a fresh schema so collection order can never change
# the result. All other tests run together first.
integration_tests=(
  backend/tests/security/test_phase_a.py
  backend/tests/security/test_employee_search.py
  backend/tests/security/test_multi_tenant_identity_mysql.py
  backend/tests/security/test_phase_b.py
  backend/tests/security/test_phase_c.py
  backend/tests/security/test_phase_d.py
  backend/tests/security/test_phase_e.py
  backend/tests/security/test_phase_f1_jobs.py
  backend/tests/security/test_phase_f2_integrations.py
  backend/tests/security/test_phase_f3_mappings.py
  backend/tests/security/test_phase_f4_delivery_security.py
  backend/tests/security/test_phase_g1_payroll_leave_integrity.py
  backend/tests/security/test_phase_g2_attendance_integrity.py
)

ignore_args=()
for test_file in "${integration_tests[@]}"; do
  ignore_args+=("--ignore=$test_file")
done

python -m pytest -q "${ignore_args[@]}"

db_container="${PEOPLE_TEST_DB_CONTAINER:?PEOPLE_TEST_DB_CONTAINER is required}"
db_name="${PHASE_A_MYSQL_TEST_DATABASE:?PHASE_A_MYSQL_TEST_DATABASE is required}"
[[ "$db_name" =~ ^[A-Za-z0-9_]+$ ]] || { echo "Unsafe test database name" >&2; exit 2; }

assert_mysql_ready() {
  docker exec "$db_container" sh -c \
    'MYSQL_PWD="$MYSQL_ROOT_PASSWORD" mysqladmin -h127.0.0.1 -uroot ping --silent' >/dev/null
}

suite_index=0
for test_file in "${integration_tests[@]}"; do
  suite_index=$((suite_index + 1))
  echo "Running isolated MySQL suite: $test_file"
  suite_db="${db_name}_${suite_index}"
  assert_mysql_ready
  docker exec "$db_container" sh -c \
    "MYSQL_PWD=\"\$MYSQL_ROOT_PASSWORD\" mysql -h127.0.0.1 -uroot -e 'CREATE DATABASE \`$suite_db\` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;'"
  set +e
  PHASE_A_MYSQL_TEST_DATABASE="$suite_db" python -m pytest -q "$test_file"
  suite_status=$?
  set -e
  if assert_mysql_ready; then
    docker exec "$db_container" sh -c \
      "MYSQL_PWD=\"\$MYSQL_ROOT_PASSWORD\" mysql -h127.0.0.1 -uroot -e 'DROP DATABASE \`$suite_db\`;'"
  else
    echo "MySQL became unavailable while running $test_file" >&2
    exit 1
  fi
  if (( suite_status != 0 )); then
    exit "$suite_status"
  fi
done
