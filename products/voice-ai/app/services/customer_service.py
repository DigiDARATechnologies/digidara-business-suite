import datetime
import re
from typing import List, Optional, Dict, Any
import json
from app.schemas.customer import CustomerCreate, CustomerUpdate, normalize_customer_phone
from app.services import customer_fields_service as fields_service

# The standard column set for a customer record -- shared by every read
# below so a schema change (e.g. a new column that should be part of the
# standard select set) only needs updating in one place.
_CUSTOMER_COLUMNS = (
    "id, tenant_id, name, email, phone, language, investigated_course, "
    "internship_or_course, course_duration, custom_fields, source, created_at"
)

def row_to_dict(row: Any) -> Dict[str, Any]:
    """Helper to convert a row object to a standard Python dictionary."""
    if not row:
        return {}
    d = dict(row)
    for key, val in d.items():
        if isinstance(val, (datetime.datetime, datetime.date)):
            d[key] = val.strftime("%Y-%m-%d %H:%M:%S")
    if "custom_fields" in d:
        d["custom_fields"] = fields_service.parse_stored(d["custom_fields"])
    return d


def _prepare_field_values(conn: Any, tenant_id: int, data: Dict[str, Any]) -> None:
    """Apply the per-tenant field rules to a create/update payload in place.

    The ed-tech course fields belong to DigiDARA's own workspace only -- other
    tenants' values are dropped. custom_fields are validated against the tenant's
    definitions and stored as JSON.
    """
    if tenant_id != fields_service.DIGIDARA_TENANT_ID:
        for key in fields_service.COURSE_FIELDS:
            data.pop(key, None)
    if "custom_fields" in data:
        values = fields_service.validate_values(
            fields_service.list_definitions(conn, tenant_id), data["custom_fields"]
        )
        data["custom_fields"] = json.dumps(values) if values is not None else None

def get_customer_by_id(
    conn: Any, customer_id: int, tenant_id: int,
) -> Optional[Dict[str, Any]]:
    """Retrieves a single customer by their database ID."""
    cursor = conn.cursor()
    cursor.execute(f"SELECT {_CUSTOMER_COLUMNS} FROM customers WHERE id = %s AND tenant_id = %s", (customer_id, tenant_id))
    row = cursor.fetchone()
    if row:
        return row_to_dict(row)
    return None

def get_customer_by_email(
    conn: Any, email: str, tenant_id: int,
) -> Optional[Dict[str, Any]]:
    """Retrieves a single customer by their email address."""
    cursor = conn.cursor()
    cursor.execute(f"SELECT {_CUSTOMER_COLUMNS} FROM customers WHERE email = %s AND tenant_id = %s", (email, tenant_id))
    row = cursor.fetchone()
    if row:
        return row_to_dict(row)
    return None


def get_customer_by_normalized_phone(
    conn: Any, phone: str, tenant_id: int, exclude_customer_id: Optional[int] = None,
) -> Optional[Dict[str, Any]]:
    """Find a tenant customer by phone despite legacy display formatting."""
    normalized_phone = normalize_customer_phone(phone)
    if not normalized_phone:
        return None
    cursor = conn.cursor()
    exclusion = "" if exclude_customer_id is None else " AND id <> %s"
    query = f"""
        SELECT {_CUSTOMER_COLUMNS} FROM customers
        WHERE tenant_id=%s
          AND CASE
                WHEN REGEXP_REPLACE(phone, '[^0-9]', '') REGEXP '^0[0-9]{{10}}$'
                    THEN SUBSTRING(REGEXP_REPLACE(phone, '[^0-9]', ''), 2)
                WHEN REGEXP_REPLACE(phone, '[^0-9]', '') REGEXP '^91[0-9]{{10}}$'
                    THEN SUBSTRING(REGEXP_REPLACE(phone, '[^0-9]', ''), 3)
                ELSE REGEXP_REPLACE(phone, '[^0-9]', '')
              END = %s{exclusion}
        ORDER BY id DESC LIMIT 1
    """
    values = [tenant_id, normalized_phone]
    if exclude_customer_id is not None:
        values.append(exclude_customer_id)
    cursor.execute(query, tuple(values))
    row = cursor.fetchone()
    return row_to_dict(row) if row else None

def get_all_customers(
    conn: Any, tenant_id: int, skip: int = 0, limit: int = 100,
) -> List[Dict[str, Any]]:
    """Retrieves a list of all customers with pagination."""
    cursor = conn.cursor()
    cursor.execute(
        f"SELECT {_CUSTOMER_COLUMNS} FROM customers WHERE tenant_id=%s ORDER BY id DESC LIMIT %s OFFSET %s",
        (tenant_id, limit, skip)
    )
    rows = cursor.fetchall()
    return [row_to_dict(row) for row in rows]

def create_customer(
    conn: Any, tenant_id: int, customer_in: CustomerCreate,
) -> Dict[str, Any]:
    """Inserts a new customer. Raises pymysql.IntegrityError if email is a duplicate."""
    cursor = conn.cursor()
    data = customer_in.model_dump()
    data["phone"] = normalize_customer_phone(data.get("phone"))
    _prepare_field_values(conn, tenant_id, data)
    fields = ["tenant_id"]
    placeholders = ["%s"]
    values = [tenant_id]
    for k, v in data.items():
        fields.append(k)
        placeholders.append("%s")
        values.append(v)
    query = f"INSERT INTO customers ({', '.join(fields)}) VALUES ({', '.join(placeholders)})"
    cursor.execute(query, tuple(values))
    conn.commit()
    new_id = cursor.lastrowid
    
    # Retrieve and return the created customer
    return get_customer_by_id(conn, new_id, tenant_id)

def update_customer(
    conn: Any, customer_id: int, tenant_id: int, customer_in: CustomerUpdate,
) -> Optional[Dict[str, Any]]:
    """Updates selected fields of an existing customer."""
    # Check if the customer exists first
    existing = get_customer_by_id(conn, customer_id, tenant_id)
    if not existing:
        return None

    update_data = customer_in.model_dump(exclude_unset=True)
    if "phone" in update_data:
        update_data["phone"] = normalize_customer_phone(update_data["phone"])
    _prepare_field_values(conn, tenant_id, update_data)
    if not update_data:
        return existing

    fields = []
    values = []
    for key, val in update_data.items():
        fields.append(f"{key} = %s")
        values.append(val)
    
    values.extend((customer_id, tenant_id))
    query = f"UPDATE customers SET {', '.join(fields)} WHERE id = %s AND tenant_id = %s"
    
    cursor = conn.cursor()
    cursor.execute(query, tuple(values))
    conn.commit()

    return get_customer_by_id(conn, customer_id, tenant_id)

def upsert_customer(
    conn: Any,
    tenant_id: int,
    name: str,
    phone: str,
    language: Optional[str] = None,
    investigated_course: Optional[str] = None,
    internship_or_course: Optional[str] = None,
    course_duration: Optional[str] = None,
    sheet_url: Optional[str] = None,
    sheet_row: Optional[int] = None,
) -> int:
    """Find-or-create a customer from sheet-driven campaign data by phone number.

    Sheet rows have no real email address, so — matching the working pattern
    already used by /calls/run-sheet — a synthesized, stable email
    (`{digits}@example.com`) is used as the lookup/uniqueness key. Returns
    the customer id.
    """
    clean_phone = normalize_customer_phone(phone)
    if not clean_phone:
        raise ValueError("Phone number is empty")
    mock_email = f"{clean_phone}@example.com"

    normalized_language = (language or "").strip().lower() or None
    if normalized_language not in (None, "english", "tamil"):
        normalized_language = None

    existing = get_customer_by_normalized_phone(conn, clean_phone, tenant_id)
    if not existing:
        existing = get_customer_by_email(conn, mock_email, tenant_id)
    if existing:
        customer_id = existing["id"]
        update_kwargs = {
            "name": name or existing.get("name"),
            "phone": clean_phone,
            "investigated_course": investigated_course,
            "internship_or_course": internship_or_course,
            "course_duration": course_duration,
        }
        # customers.language is NOT NULL. Only touch it when the sheet/caller
        # actually supplied a valid one, so re-syncing a row with no Language
        # column doesn't wipe out a language already set via the DTMF menu or
        # a previous call.
        if normalized_language is not None:
            update_kwargs["language"] = normalized_language
        update_customer(
            conn, customer_id, tenant_id, CustomerUpdate(**update_kwargs)
        )
    else:
        created = create_customer(conn, tenant_id, CustomerCreate(
            name=name or "Customer",
            email=mock_email,
            phone=clean_phone,
            # customers.language is NOT NULL; default brand-new customers to
            # english when no language is specified, matching the rest of the
            # app's established default (e.g. app/api/call.py).
            language=normalized_language or "english",
            investigated_course=investigated_course,
            internship_or_course=internship_or_course,
            course_duration=course_duration,
        ))
        customer_id = created["id"]

    if sheet_url is not None or sheet_row is not None:
        cursor = conn.cursor()
        cursor.execute(
            "UPDATE customers SET sheet_url=%s, sheet_row=%s "
            "WHERE id=%s AND tenant_id=%s",
            (sheet_url, sheet_row, customer_id, tenant_id),
        )
        conn.commit()

    return customer_id


def delete_customer(conn: Any, customer_id: int, tenant_id: int) -> bool:
    """Deletes a customer by ID. Returns True if successfully deleted, False if customer didn't exist."""
    existing = get_customer_by_id(conn, customer_id, tenant_id)
    if not existing:
        return False
        
    cursor = conn.cursor()
    cursor.execute(
        "DELETE FROM customers WHERE id = %s AND tenant_id = %s",
        (customer_id, tenant_id),
    )
    conn.commit()
    return True
