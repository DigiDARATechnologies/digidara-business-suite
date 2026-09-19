# pyright: reportMissingImports=false
"""Validate, configure, map, and run the approved HikCentral integration."""
import argparse
import os
import sys
from pathlib import Path


BACKEND_ROOT = Path(__file__).resolve().parents[1] / "backend"
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

import psycopg2

from config import Config
from db import get_db_connection
from services.integration_config import (
    LEGACY_SOURCE,
    bootstrap_legacy_hikcentral,
    save_integration,
)
from services.integration_execution import execute_integration
from services.integration_mappings import save_mapping


REQUIRED_PROVIDER_VARS = ("PG_HOST", "PG_USER", "PG_PASS")
SYNC_SINCE = "2025-01-01"


def auto_provision_enabled():
    return os.environ.get("HIKCENTRAL_AUTO_PROVISION", "false").strip().lower() in ("1", "true", "yes")


def parse_args():
    parser = argparse.ArgumentParser(
        description="Set up the tenant-owned HikCentral attendance integration."
    )
    parser.add_argument(
        "--owner-slug",
        default=Config.LEGACY_INTEGRATION_OWNER_SLUG,
        help="Tenant slug that owns the approved HikCentral source.",
    )
    parser.add_argument(
        "--map",
        dest="mapping_pairs",
        action="append",
        default=[],
        metavar="EXTERNAL_ID=LOCAL_EMPLOYEE_ID",
        help="Create or enable a reviewed mapping; repeat for multiple employees.",
    )
    parser.add_argument(
        "--check-only",
        action="store_true",
        help="Validate the provider and print unmapped IDs without changing data.",
    )
    parser.add_argument(
        "--no-sync",
        action="store_true",
        help="Configure mappings but do not run attendance synchronization.",
    )
    return parser.parse_args()


def require_provider_environment():
    missing = [name for name in REQUIRED_PROVIDER_VARS if not os.environ.get(name, "").strip()]
    if missing:
        raise RuntimeError("Missing required HikCentral settings: " + ", ".join(missing))
    try:
        int(os.environ.get("PG_PORT", "5432"))
    except ValueError as error:
        raise RuntimeError("PG_PORT must be an integer") from error


def provider_connection():
    return psycopg2.connect(
        host=Config.PG_HOST,
        port=Config.PG_PORT,
        dbname=Config.PG_NAME,
        user=Config.PG_USER,
        password=Config.PG_PASSWORD,
        connect_timeout=10,
        options="-c statement_timeout=60000",
    )


def test_provider_connection():
    connection = cursor = None
    try:
        connection = provider_connection()
        cursor = connection.cursor()
        cursor.execute("SELECT 1")
        cursor.fetchone()
    except Exception as error:
        raise RuntimeError(f"HikCentral PostgreSQL connection failed: {error}") from error
    finally:
        if cursor is not None:
            cursor.close()
        if connection is not None:
            connection.close()
    print(f"HikCentral PostgreSQL connection OK: {Config.PG_HOST}:{Config.PG_PORT}/{Config.PG_NAME}")


def provider_employee_ids():
    connection = cursor = None
    try:
        connection = provider_connection()
        cursor = connection.cursor()
        cursor.execute(
            """SELECT DISTINCT employee_id
               FROM access_records
               WHERE access_datetime > %s AND employee_id IS NOT NULL
               ORDER BY employee_id""",
            (SYNC_SINCE,),
        )
        return [str(row[0]).strip() for row in cursor.fetchall() if row[0] is not None]
    except Exception as error:
        raise RuntimeError(f"Could not read HikCentral access records: {error}") from error
    finally:
        if cursor is not None:
            cursor.close()
        if connection is not None:
            connection.close()


def tenant_and_integration(connection, owner_slug, ensure_ready=True):
    cursor = connection.cursor(dictionary=True)
    try:
        cursor.execute(
            "SELECT id FROM tenants WHERE slug=%s AND status='ACTIVE'",
            (owner_slug,),
        )
        tenant = cursor.fetchone()
        if not tenant:
            raise RuntimeError(f"Active tenant not found: {owner_slug}")
        tenant_id = tenant["id"]
        cursor.execute(
            """SELECT id, secret_ref FROM tenant_integrations
               WHERE tenant_id=%s AND integration_type='hikcentral'
               AND provider='hikcentral_postgres' FOR UPDATE""",
            (tenant_id,),
        )
        row = cursor.fetchone()
        if row and row["secret_ref"] not in (None, LEGACY_SOURCE):
            raise RuntimeError("Existing HikCentral integration uses an unsupported credential source")
        if not row and not ensure_ready:
            raise RuntimeError("HikCentral integration has not been created for this tenant")
        if not row:
            bootstrap_legacy_hikcentral(connection, owner_slug)
            connection.commit()
            cursor.execute(
                """SELECT id, secret_ref FROM tenant_integrations
                   WHERE tenant_id=%s AND integration_type='hikcentral'
                   AND provider='hikcentral_postgres' FOR UPDATE""",
                (tenant_id,),
            )
            row = cursor.fetchone()
        if not row or row["secret_ref"] != LEGACY_SOURCE:
            raise RuntimeError("HikCentral integration is not bound to the approved environment source")
        if ensure_ready:
            save_integration(
                connection,
                tenant_id,
                None,
                {"enabled": True, "config": {}, "display_name": "Legacy HikCentral"},
                row["id"],
            )
            connection.commit()
        elif not row["secret_ref"] == LEGACY_SOURCE:
            raise RuntimeError("HikCentral integration is not bound to the approved environment source")
        return tenant_id, row["id"]
    finally:
        cursor.close()


def load_mapping_state(connection, tenant_id, integration_id):
    cursor = connection.cursor(dictionary=True)
    try:
        cursor.execute(
            """SELECT id, external_id, local_entity_id, enabled
               FROM tenant_integration_mappings
               WHERE tenant_id=%s AND integration_id=%s""",
            (tenant_id, integration_id),
        )
        return {row["external_id"]: row for row in cursor.fetchall()}
    finally:
        cursor.close()


def parse_mapping_pairs(pairs):
    mappings = {}
    for pair in pairs:
        external_id, separator, local_id = pair.partition("=")
        if not separator or not external_id.strip() or not local_id.isdigit():
            raise RuntimeError(f"Invalid mapping '{pair}'; use EXTERNAL_ID=LOCAL_EMPLOYEE_ID")
        mappings[external_id.strip()] = int(local_id)
    return mappings


def apply_mapping(connection, tenant_id, integration_id, external_id, local_id, existing):
    payload = {
        "entity_type": "employee",
        "external_id": external_id,
        "local_entity_id": local_id,
        "enabled": True,
    }
    mapping_id = existing.get(external_id, {}).get("id") if existing else None
    save_mapping(connection, tenant_id, None, integration_id, payload, mapping_id)
    connection.commit()
    print(f"Mapped HikCentral {external_id} -> local employee {local_id}")


def load_local_employees(connection, tenant_id):
    cursor = connection.cursor(dictionary=True)
    try:
        cursor.execute(
            """SELECT id, first_name, last_name, email, status
               FROM employees WHERE tenant_id=%s ORDER BY id""",
            (tenant_id,),
        )
        return cursor.fetchall()
    finally:
        cursor.close()


def prompt_for_mappings(connection, tenant_id, integration_id, unmapped, existing):
    if not unmapped or not sys.stdin.isatty():
        return
    print("\nLocal employees:")
    for employee in load_local_employees(connection, tenant_id):
        print(f"  {employee['id']}: {employee['first_name']} {employee['last_name']} <{employee['email']}> [{employee['status']}]")
    print("\nEnter a local employee ID for each provider ID, or press Enter to skip.")
    for external_id in unmapped:
        answer = input(f"HikCentral employee {external_id}: ").strip()
        if not answer:
            continue
        if not answer.isdigit():
            print("Skipped: local employee ID must be numeric.")
            continue
        apply_mapping(connection, tenant_id, integration_id, external_id, int(answer), existing)
        existing[external_id] = {"local_entity_id": int(answer), "enabled": True}


def main():
    args = parse_args()
    require_provider_environment()
    test_provider_connection()
    provider_ids = provider_employee_ids()
    connection = None
    try:
        connection = get_db_connection()
        tenant_id, integration_id = tenant_and_integration(
            connection, args.owner_slug, ensure_ready=not args.check_only
        )
        existing = load_mapping_state(connection, tenant_id, integration_id)
        mapped_ids = {key for key, value in existing.items() if value["enabled"]}
        unmapped = [external_id for external_id in provider_ids if external_id not in mapped_ids]
        print(f"Found {len(provider_ids)} HikCentral employee IDs; {len(unmapped)} need mappings.")
        if unmapped:
            print("Unmapped IDs: " + ", ".join(unmapped))
        if args.check_only:
            return 0
        for external_id, local_id in parse_mapping_pairs(args.mapping_pairs).items():
            if external_id not in provider_ids:
                raise RuntimeError(f"Mapping ID {external_id} was not found in access_records")
            apply_mapping(connection, tenant_id, integration_id, external_id, local_id, existing)
            existing[external_id] = {"local_entity_id": local_id, "enabled": True}
        mapped_ids = {key for key, value in existing.items() if value["enabled"]}
        unmapped = [external_id for external_id in provider_ids if external_id not in mapped_ids]
        if auto_provision_enabled() and unmapped:
            print("Automatic provisioning is enabled; unmapped IDs will use <ID>@HIKCENTRAL_EMAIL_DOMAIN.")
        else:
            prompt_for_mappings(connection, tenant_id, integration_id, unmapped, existing)
        if args.no_sync:
            return 0
        summary = execute_integration(connection, tenant_id, integration_id, "sync_attendance")
        pending_activations = summary.pop("_pending_activations", [])
        connection.commit()
        if pending_activations:
            from services.activation_delivery import deliver_pending_activations
            deliver_pending_activations(pending_activations)
            print(f"Activation emails queued: {len(pending_activations)}")
        print(f"HikCentral attendance sync complete: {summary}")
        return 0
    finally:
        if connection is not None:
            try:
                connection.rollback()
            finally:
                connection.close()


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        print("\nSetup cancelled.", file=sys.stderr)
        raise SystemExit(130)
    except Exception as error:
        print(f"Setup failed: {error}", file=sys.stderr)
        raise SystemExit(1)