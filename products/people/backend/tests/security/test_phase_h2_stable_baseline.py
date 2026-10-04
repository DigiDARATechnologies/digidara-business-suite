"""Static H2 checks for CI portability, dependency disposition and docs."""
from pathlib import Path
import re

import pytest


PRODUCT=Path(__file__).resolve().parents[3]
REPOSITORY=next((path for path in (PRODUCT,*PRODUCT.parents)
                 if (path/'.github/workflows/people-ci.yml').is_file()),None)


def text(path): return path.read_text(encoding='utf-8')


def workflow_text():
    if REPOSITORY is None: pytest.skip('repository workflow is outside this product-only mount')
    return text(REPOSITORY/'.github/workflows/people-ci.yml')


def test_ci_uses_node24_action_majors():
    workflow=workflow_text()
    assert 'actions/checkout@v4' not in workflow
    assert 'actions/setup-python@v5' not in workflow
    assert 'actions/setup-node@v4' not in workflow
    assert 'actions/checkout@v5' in workflow
    assert 'actions/setup-python@v6' in workflow and 'actions/setup-node@v5' in workflow


def test_ci_preserves_people_scope_and_single_backend_run():
    workflow=workflow_text()
    assert 'products/people/**' in workflow
    assert 'scripts/run_backend_tests.sh' in workflow
    assert 'working-directory: products/people' in workflow


def test_ci_validates_disposable_redis_and_mysql():
    workflow=workflow_text()
    for expected in ('mysql:8.4','redis:7.4-alpine','redis-cli ping','log-bin-trust-function-creators'):
        assert expected in workflow


@pytest.mark.parametrize('dockerfile', ['backend/Dockerfile','Dockerfile.frontend'])
def test_ci_docker_context_is_product_root(dockerfile):
    workflow=workflow_text()
    assert f'docker build --file {dockerfile}' in workflow
    assert f'docker build --file {dockerfile}' in workflow and ' .' in workflow


def test_ci_contains_no_local_absolute_paths():
    workflow=workflow_text()
    assert not re.search(r'[A-Za-z]:\\|/app/',workflow)


def test_mysql_driver_disposition_matches_runtime_usage():
    requirements=text(PRODUCT/'backend/requirements.txt')
    assert 'mysql-connector-python==' in requirements and 'pymysql==' in requirements
    assert 'import pymysql' in text(PRODUCT/'backend/routes/admin_payroll.py')
    assert 'import pymysql' in text(PRODUCT/'backend/routes/notifications.py')
    assert 'import mysql.connector' in text(PRODUCT/'backend/db.py')


def test_frontend_lockfile_and_node_contract():
    workflow=workflow_text()
    assert (PRODUCT/'package-lock.json').is_file()
    assert 'node-version: "22"' in workflow and 'npm ci' in workflow


@pytest.mark.parametrize('document',['README.md','docs/STABLE_BASELINE_V1.md','docs/STABLE_BASELINE_V1_FINDINGS.md','docs/STABLE_BASELINE_V1_RELEASE_CHECKLIST.md','docs/PHASE_A_H_COMPLETION.md'])
def test_required_stable_baseline_documents(document): assert (PRODUCT/document).is_file()


def test_readme_documents_operational_contract():
    readme=text(PRODUCT/'README.md')
    for value in ('mysql','redis','scheduler','/api/health','/api/ready','python -m migrations.runner','npm ci','TRUSTED_PROXY_CIDRS','fail-closed'):
        assert value in readme


def test_finding_matrix_has_every_required_identifier():
    matrix=text(PRODUCT/'docs/STABLE_BASELINE_V1_FINDINGS.md')
    for identifier in [*(f'K{i}' for i in range(1,11)),*(f'N{i}' for i in range(1,21)),*(f'PSC-0{i}' for i in range(1,6))]:
        assert f'| {identifier} |' in matrix
    assert '31 CLOSED' in matrix
    assert '1 CLOSED — REVIEWED ARCHITECTURAL DECISION' in matrix
    assert '3 CLOSED FOR BASELINE — EXTERNAL ACTIVATION OUT OF SCOPE' in matrix
    assert '0 CONTAINED' in matrix and '0 ACCEPTED LIMITATION' in matrix


def test_release_checklist_has_all_operational_stages():
    checklist=text(PRODUCT/'docs/STABLE_BASELINE_V1_RELEASE_CHECKLIST.md')
    for heading in ('## Pre-deploy','## Deploy','## Post-deploy','## Rollback'):
        assert heading in checklist


def test_latest_application_migration_cleans_orphan_google_identities():
    versions=sorted(path.name for path in (PRODUCT/'backend/migrations/versions').glob('[0-9][0-9][0-9]_*.py'))
    assert '023_tenant_file_cleanup.py' in versions
    assert versions[-1] >= '023_tenant_file_cleanup.py'
