"""Per-tenant custom customer fields.

Only DigiDARA's own workspace (tenant 1) collects the ed-tech fields
investigated_course / internship_or_course / course_duration. Every other tenant
defines the extra fields it actually needs ("Add fields" in the Add customer
popup): a label plus a type (text, number, date, select). Definitions live in
customer_field_definitions; a customer's values are a small JSON object on
customers.custom_fields keyed by the field's key.
"""

from __future__ import annotations

import datetime
import json
import re
from typing import Any, Dict, List, Optional

DIGIDARA_TENANT_ID = 1
COURSE_FIELDS = ("investigated_course", "internship_or_course", "course_duration")

FIELD_TYPES = ("text", "number", "date", "select")
MAX_FIELDS_PER_TENANT = 30
MAX_OPTIONS = 50
MAX_VALUE_LENGTH = 255
MAX_LABEL_LENGTH = 60


class CustomFieldError(ValueError):
    """Invalid field definition or value (mapped to HTTP 422 by the API)."""


def make_key(label: str) -> str:
    key = re.sub(r"[^a-z0-9]+", "_", (label or "").strip().lower()).strip("_")[:40]
    if not key:
        raise CustomFieldError("Field name must contain letters or digits.")
    return key


def _clean_options(options: Optional[List[str]]) -> List[str]:
    seen: List[str] = []
    for raw in options or []:
        option = str(raw).strip()[:80]
        if option and option not in seen:
            seen.append(option)
    return seen


def list_definitions(conn: Any, tenant_id: int) -> List[Dict[str, Any]]:
    cursor = conn.cursor()
    cursor.execute(
        "SELECT id, field_key, label, field_type, options FROM customer_field_definitions "
        "WHERE tenant_id=%s ORDER BY position, id",
        (tenant_id,),
    )
    out = []
    for row in cursor.fetchall():
        options = row["options"]
        if isinstance(options, (str, bytes)):
            try:
                options = json.loads(options)
            except ValueError:
                options = []
        out.append(
            {
                "id": row["id"],
                "key": row["field_key"],
                "label": row["label"],
                "type": row["field_type"],
                "options": options or [],
            }
        )
    return out


def create_definition(
    conn: Any, tenant_id: int, label: str, field_type: str, options: Optional[List[str]] = None,
) -> Dict[str, Any]:
    label = (label or "").strip()
    if not label or len(label) > MAX_LABEL_LENGTH:
        raise CustomFieldError(f"Field name is required (max {MAX_LABEL_LENGTH} characters).")
    if field_type not in FIELD_TYPES:
        raise CustomFieldError(f"Field type must be one of: {', '.join(FIELD_TYPES)}.")
    cleaned = _clean_options(options)
    if field_type == "select" and not cleaned:
        raise CustomFieldError("A dropdown field needs at least one option.")
    if len(cleaned) > MAX_OPTIONS:
        raise CustomFieldError(f"A dropdown field can have at most {MAX_OPTIONS} options.")
    key = make_key(label)
    if key in COURSE_FIELDS or key in {"name", "email", "phone", "language", "source", "id"}:
        raise CustomFieldError("That name is reserved; choose another.")
    existing = list_definitions(conn, tenant_id)
    if len(existing) >= MAX_FIELDS_PER_TENANT:
        raise CustomFieldError(f"At most {MAX_FIELDS_PER_TENANT} custom fields are allowed.")
    if any(item["key"] == key for item in existing):
        raise CustomFieldError("A field with this name already exists.")
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO customer_field_definitions (tenant_id, field_key, label, field_type, options, position) "
        "VALUES (%s,%s,%s,%s,%s,%s)",
        (tenant_id, key, label, field_type, json.dumps(cleaned) if field_type == "select" else None, len(existing)),
    )
    conn.commit()
    return {"id": cursor.lastrowid, "key": key, "label": label, "type": field_type,
            "options": cleaned if field_type == "select" else []}


def _value_fits(definition: Dict[str, Any], value: str) -> bool:
    try:
        validate_values([definition], {definition["key"]: value})
        return True
    except CustomFieldError:
        return False


def update_definition(
    conn: Any, tenant_id: int, definition_id: int, label: str,
    options: Optional[List[str]] = None, field_type: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    """Rename a field, change its type, and/or change a dropdown's options.

    The key never changes (saved values are stored under it). When the type or the
    options change, saved customer values that no longer fit the definition are
    removed from those customers; the count is returned as `cleared_values`.
    Returns None when the field does not exist for this tenant.
    """
    current = next((item for item in list_definitions(conn, tenant_id) if item["id"] == definition_id), None)
    if current is None:
        return None
    label = (label or "").strip()
    if not label or len(label) > MAX_LABEL_LENGTH:
        raise CustomFieldError(f"Field name is required (max {MAX_LABEL_LENGTH} characters).")
    new_type = field_type or current["type"]
    if new_type not in FIELD_TYPES:
        raise CustomFieldError(f"Field type must be one of: {', '.join(FIELD_TYPES)}.")
    cleaned: List[str] = []
    if new_type == "select":
        cleaned = _clean_options(options if options is not None else current["options"])
        if not cleaned:
            raise CustomFieldError("A dropdown field needs at least one option.")
        if len(cleaned) > MAX_OPTIONS:
            raise CustomFieldError(f"A dropdown field can have at most {MAX_OPTIONS} options.")
    updated = {**current, "label": label, "type": new_type, "options": cleaned}

    cursor = conn.cursor()
    cleared = 0
    if new_type != current["type"] or (new_type == "select" and cleaned != current["options"]):
        cursor.execute(
            "SELECT id, custom_fields FROM customers WHERE tenant_id=%s AND custom_fields IS NOT NULL "
            "AND JSON_CONTAINS_PATH(custom_fields, 'one', %s)",
            (tenant_id, "$." + json.dumps(current["key"])),
        )
        for row in cursor.fetchall():
            stored = parse_stored(row["custom_fields"])
            value = stored.get(current["key"])
            if value is not None and not _value_fits(updated, value):
                stored.pop(current["key"])
                cursor.execute(
                    "UPDATE customers SET custom_fields=%s WHERE id=%s AND tenant_id=%s",
                    (json.dumps(stored) if stored else None, row["id"], tenant_id),
                )
                cleared += 1
    cursor.execute(
        "UPDATE customer_field_definitions SET label=%s, field_type=%s, options=%s WHERE id=%s AND tenant_id=%s",
        (label, new_type, json.dumps(cleaned) if new_type == "select" else None, definition_id, tenant_id),
    )
    conn.commit()
    return {**updated, "cleared_values": cleared}


def delete_definition(conn: Any, tenant_id: int, definition_id: int) -> bool:
    cursor = conn.cursor()
    cursor.execute(
        "SELECT field_key FROM customer_field_definitions WHERE id=%s AND tenant_id=%s", (definition_id, tenant_id)
    )
    row = cursor.fetchone()
    if not row:
        return False
    cursor.execute("DELETE FROM customer_field_definitions WHERE id=%s AND tenant_id=%s", (definition_id, tenant_id))
    conn.commit()
    return True


def validate_values(definitions: List[Dict[str, Any]], values: Optional[Dict[str, Any]]) -> Optional[Dict[str, str]]:
    """Check submitted values against this tenant's definitions. Blank values are dropped."""
    if values is None:
        return None
    by_key = {item["key"]: item for item in definitions}
    clean: Dict[str, str] = {}
    for key, raw in values.items():
        definition = by_key.get(key)
        if definition is None:
            raise CustomFieldError(f"Unknown custom field '{key}'.")
        value = "" if raw is None else str(raw).strip()
        if not value:
            continue
        if len(value) > MAX_VALUE_LENGTH:
            raise CustomFieldError(f"'{definition['label']}' is too long (max {MAX_VALUE_LENGTH} characters).")
        if definition["type"] == "number":
            try:
                float(value)
            except ValueError:
                raise CustomFieldError(f"'{definition['label']}' must be a number.")
        elif definition["type"] == "date":
            try:
                datetime.date.fromisoformat(value)
            except ValueError:
                raise CustomFieldError(f"'{definition['label']}' must be a date (YYYY-MM-DD).")
        elif definition["type"] == "select" and value not in definition["options"]:
            raise CustomFieldError(f"'{value}' is not an option for '{definition['label']}'.")
        clean[key] = value
    return clean


def parse_stored(value: Any) -> Dict[str, str]:
    if not value:
        return {}
    if isinstance(value, (bytes, str)):
        try:
            value = json.loads(value)
        except ValueError:
            return {}
    return {str(k): str(v) for k, v in value.items()} if isinstance(value, dict) else {}
