"""File-upload-based bulk calling (Excel/CSV), as an alternative to Google Sheets.

Every function here is shaped as a drop-in match for the corresponding
google_sheets_service function (read_sheet_data / update_sheet_status /
update_sheet_feedback), so telephony_service.trigger_next_queued_call and
the /calls endpoints can dispatch between "a real Google Sheet URL" and
"an uploaded batch" purely by checking is_upload_reference(sheet_url) and
picking the matching pair of functions — no other call site needs to know
the storage differs.

An uploaded batch has no live external document, so status write-backs go
to the bulk_upload_rows table instead of a spreadsheet; the same
/calls/sheet-status endpoint already built for Google Sheets reads it back
for the campaign-progress UI.
"""

from __future__ import annotations

import csv
import io
import uuid
from typing import Any

from app.services.google_sheets_service import find_header_row

UPLOAD_PREFIX = "upload:"

_ROW_FIELDS = (
    "name", "phone", "language", "status",
    "investigated_course", "internship_or_course", "course_duration",
)


def is_upload_reference(sheet_url: str) -> bool:
    return (sheet_url or "").startswith(UPLOAD_PREFIX)


def _upload_id(sheet_url: str) -> str:
    return sheet_url[len(UPLOAD_PREFIX):]


def _parse_csv(content: bytes) -> list[list[str]]:
    text = content.decode("utf-8-sig", errors="replace")
    return list(csv.reader(text.splitlines()))


def _cell_to_str(cell: Any) -> str:
    """Excel stores a phone-number column as numeric unless explicitly
    formatted as Text, so openpyxl hands back a Python float/int rather
    than a string. A plain str(cell) then turns 8438875547 into
    "8438875547.0" -- normalize_phone() strips the "." (not the trailing
    "0"), silently mangling the number into a different, wrong one. Whole
    numbers must be rendered without a decimal point."""
    if cell is None:
        return ""
    if isinstance(cell, float) and cell.is_integer():
        return str(int(cell))
    return str(cell).strip()


def _parse_xlsx(content: bytes) -> list[list[str]]:
    from openpyxl import load_workbook

    workbook = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
    sheet = workbook.worksheets[0]
    records = []
    for row in sheet.iter_rows(values_only=True):
        records.append([_cell_to_str(cell) for cell in row])
    workbook.close()
    return records


def parse_file(filename: str, content: bytes) -> list[dict[str, Any]]:
    """Parse an uploaded .csv/.xlsx file into the same row shape read_sheet_data produces."""
    extension = (filename or "").rsplit(".", 1)[-1].lower()
    if extension == "csv":
        records = _parse_csv(content)
    elif extension in ("xlsx", "xlsm"):
        records = _parse_xlsx(content)
    else:
        raise ValueError("Unsupported file type; upload a .csv or .xlsx file")
    if not records:
        return []

    header_row_index, headers, header_map = find_header_row(records)
    results = []
    for idx, row in enumerate(records[header_row_index:], start=header_row_index + 1):
        if len(row) < len(headers):
            row = row + [""] * (len(headers) - len(row))
        row_dict = {headers[i]: row[i] for i in range(len(headers))}
        normalized: dict[str, Any] = {"row_number": idx}
        for key in _ROW_FIELDS:
            if key in header_map:
                normalized[key] = (row_dict.get(header_map[key]) or "").strip()
        results.append(normalized)
    return results


def create_batch(
    db, tenant_id: int, campaign_id: int, filename: str, rows: list[dict[str, Any]],
) -> str:
    """Persist parsed rows and return a sheet_url-shaped reference for them."""
    upload_id = str(uuid.uuid4())
    cursor = db.cursor()
    for row in rows:
        phone = (row.get("phone") or "").strip()
        if not phone:
            continue
        cursor.execute(
            """INSERT INTO bulk_upload_rows
                   (upload_id, tenant_id, campaign_id, row_index, name, phone, language,
                    investigated_course, internship_or_course, course_duration, status, source_filename)
               VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,'',%s)""",
            (
                upload_id, tenant_id, campaign_id, row.get("row_number"),
                row.get("name"), phone, row.get("language"),
                row.get("investigated_course"), row.get("internship_or_course"),
                row.get("course_duration"), filename,
            ),
        )
    db.commit()
    return f"{UPLOAD_PREFIX}{upload_id}"


def read_rows(sheet_url: str, *, tenant_id: int) -> list[dict[str, Any]]:
    """Drop-in match for google_sheets_service.read_sheet_data's signature/shape.

    BUG-002: an upload_id is only a lookup key, not an authorization -- every
    query is scoped to the caller's tenant, so another tenant's reference
    simply matches nothing."""
    from app.database.db import get_db_connection

    db = get_db_connection()
    try:
        cursor = db.cursor()
        cursor.execute(
            """SELECT row_index, name, phone, language, status,
                      investigated_course, internship_or_course, course_duration
               FROM bulk_upload_rows WHERE upload_id=%s AND tenant_id=%s ORDER BY row_index""",
            (_upload_id(sheet_url), tenant_id),
        )
        rows = cursor.fetchall()
    finally:
        db.close()
    return [
        {
            "row_number": row["row_index"],
            "name": row.get("name") or "",
            "phone": row.get("phone") or "",
            "language": row.get("language") or "",
            "status": row.get("status") or "",
            "investigated_course": row.get("investigated_course") or "",
            "internship_or_course": row.get("internship_or_course") or "",
            "course_duration": row.get("course_duration") or "",
        }
        for row in rows
    ]


def update_status(sheet_url: str, row_number: int, status: str, *, tenant_id: int) -> None:
    """Drop-in match for google_sheets_service.update_sheet_status."""
    from app.database.db import get_db_connection

    db = get_db_connection()
    try:
        cursor = db.cursor()
        cursor.execute(
            "UPDATE bulk_upload_rows SET status=%s WHERE upload_id=%s AND row_index=%s AND tenant_id=%s",
            (status, _upload_id(sheet_url), row_number, tenant_id),
        )
        db.commit()
    finally:
        db.close()


def update_feedback(sheet_url: str, row_number: int, feedback_data: dict[str, Any], *, tenant_id: int) -> None:
    """Drop-in match for google_sheets_service.update_sheet_feedback.

    There is no live document to write summary/transcript/etc. back to, so
    only status is tracked here — the rest already persists to call_logs.
    """
    status = feedback_data.get("status")
    if status:
        update_status(sheet_url, row_number, status, tenant_id=tenant_id)


def upload_exists(db, sheet_url: str, *, tenant_id: int) -> bool:
    """True when this upload reference belongs to the caller's tenant."""
    cursor = db.cursor()
    cursor.execute(
        "SELECT 1 AS present FROM bulk_upload_rows WHERE upload_id=%s AND tenant_id=%s LIMIT 1",
        (_upload_id(sheet_url), tenant_id),
    )
    return cursor.fetchone() is not None


_RESULT_HEADERS = (
    "Row", "Name", "Phone", "Language", "Investigated Course",
    "Internship or Course", "Course Duration", "Call Status",
    "Duration (sec)", "Summary", "Lead Score", "Qualification",
    "Lead Status", "Follow Up Date", "Joining Date",
)


def build_results_workbook(db, sheet_url: str, *, tenant_id: int) -> bytes:
    """Build a downloadable .xlsx with each uploaded row's original data plus
    its actual call outcome -- the uploaded-file equivalent of what
    update_sheet_feedback already writes back to a live Google Sheet.

    Joins on (sheet_url, sheet_row) rather than customer/campaign, since a
    customer can accumulate multiple call_logs rows across retries; sheet_row
    is unique per uploaded row and immune to that ambiguity.
    """
    from openpyxl import Workbook

    upload_id = _upload_id(sheet_url)
    cursor = db.cursor()
    cursor.execute(
        """SELECT bur.row_index, bur.name, bur.phone, bur.language,
                  bur.investigated_course, bur.internship_or_course, bur.course_duration,
                  cl.status AS call_status, cl.duration, cl.summary,
                  cl.lead_score, cl.qualification, cl.lead_status,
                  cl.followup_date, cl.joining_date
           FROM bulk_upload_rows bur
           LEFT JOIN call_logs cl
               ON cl.sheet_url = %s AND cl.sheet_row = bur.row_index AND cl.tenant_id = bur.tenant_id
           WHERE bur.upload_id = %s AND bur.tenant_id = %s
           ORDER BY bur.row_index""",
        (sheet_url, upload_id, tenant_id),
    )
    rows = cursor.fetchall()

    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Call Results"
    sheet.append(_RESULT_HEADERS)
    for row in rows:
        sheet.append([
            row["row_index"], row.get("name") or "", row.get("phone") or "",
            row.get("language") or "", row.get("investigated_course") or "",
            row.get("internship_or_course") or "", row.get("course_duration") or "",
            row.get("call_status") or "", row.get("duration") or "",
            row.get("summary") or "", row.get("lead_score"),
            row.get("qualification") or "", row.get("lead_status") or "",
            str(row["followup_date"]) if row.get("followup_date") else "",
            str(row["joining_date"]) if row.get("joining_date") else "",
        ])

    buffer = io.BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


ACTIVE_ROW_STATUSES = ("calling", "ongoing", "initiated", "ringing", "in-progress", "in progress")
# A row is only "calling" if it changed recently: a stopped or crashed run can
# leave one stuck forever, which would otherwise block deleting the file.
_ACTIVE_SQL = f"(LOWER(status) IN {ACTIVE_ROW_STATUSES!r} AND updated_at >= NOW() - INTERVAL 20 MINUTE)"


def list_uploads(db, *, tenant_id: int) -> list[dict[str, Any]]:
    """Every uploaded file for the Bulk Calling page, newest first, with progress."""
    cursor = db.cursor()
    cursor.execute(
        f"""SELECT bur.upload_id, MAX(bur.source_filename) filename, MAX(bur.campaign_id) campaign_id,
                   MAX(c.campaign_name) campaign_name, MIN(bur.created_at) uploaded_at,
                   COUNT(*) total_rows,
                   SUM(LOWER(bur.status)='completed') completed,
                   SUM(LOWER(bur.status) IN ('failed','busy','no-answer')) failed,
                   SUM(LOWER(bur.status) IN ('canceled','cancelled','do_not_call','do not call')) cancelled,
                   SUM(LOWER(bur.status) IN {ACTIVE_ROW_STATUSES!r} AND bur.updated_at >= NOW() - INTERVAL 20 MINUTE) in_progress,
                   SUM(LOWER(bur.status) IN {ACTIVE_ROW_STATUSES!r} AND bur.updated_at < NOW() - INTERVAL 20 MINUTE) stuck
            FROM bulk_upload_rows bur
            LEFT JOIN campaigns c ON c.id=bur.campaign_id AND c.tenant_id=bur.tenant_id
            WHERE bur.tenant_id=%s
            GROUP BY bur.upload_id ORDER BY uploaded_at DESC LIMIT 100""",
        (tenant_id,),
    )
    uploads = []
    for row in cursor.fetchall():
        counts = {k: int(row.get(k) or 0) for k in ("total_rows", "completed", "failed", "cancelled", "in_progress")}
        counts["failed"] += int(row.get("stuck") or 0)  # never finished: report as not completed
        counts["pending"] = max(0, counts["total_rows"] - counts["completed"] - counts["failed"]
                                - counts["cancelled"] - counts["in_progress"])
        uploads.append({
            "upload_id": row["upload_id"], "sheet_url": f"{UPLOAD_PREFIX}{row['upload_id']}",
            "filename": row.get("filename") or "Uploaded file", "campaign_id": row.get("campaign_id"),
            "campaign_name": row.get("campaign_name"), "uploaded_at": str(row.get("uploaded_at") or ""),
            **counts,
        })
    return uploads


class UploadInProgress(Exception):
    """A call from this file is live; deleting now would orphan it."""


def delete_upload(db, upload_id: str, *, tenant_id: int) -> int:
    """Delete an uploaded file's rows (stops its remaining calls). Call history is kept."""
    cursor = db.cursor()
    cursor.execute(
        f"""SELECT COUNT(*) total, SUM({_ACTIVE_SQL}) active
            FROM bulk_upload_rows WHERE upload_id=%s AND tenant_id=%s""",
        (upload_id, tenant_id),
    )
    found = cursor.fetchone() or {}
    if not int(found.get("total") or 0):
        return 0
    if int(found.get("active") or 0):
        raise UploadInProgress()
    cursor.execute("DELETE FROM bulk_upload_rows WHERE upload_id=%s AND tenant_id=%s", (upload_id, tenant_id))
    db.commit()
    return int(found["total"])
