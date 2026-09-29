"""Tenant-admin export and call-content retention controls."""

from __future__ import annotations

import json

from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import BaseModel, Field

from app.api.auth import current_admin
from app.database.db import get_db
from app.services import data_lifecycle_service

router = APIRouter(prefix="/data", tags=["Data privacy"])


class RetentionPolicyUpdate(BaseModel):
    retention_days: int = Field(ge=1, le=3650)


class RetentionRunRequest(BaseModel):
    confirmation: str


@router.get("/export", summary="Export this tenant's application data")
def export_data(admin=Depends(current_admin), db=Depends(get_db)):
    tenant_id = admin["tenant_id"]
    try:
        payload = data_lifecycle_service.export_tenant_data(db, tenant_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail="Tenant not found") from exc
    cursor = db.cursor()
    cursor.execute(
        "INSERT INTO audit_logs (tenant_id,actor_user_id,action,resource_type,result) "
        "VALUES (%s,%s,'tenant_data_export','tenant','success')",
        (tenant_id, admin["id"]),
    )
    db.commit()
    return Response(
        content=payload,
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="tenant-{tenant_id}-data-export.zip"'},
    )


@router.get("/retention-policy", summary="Read this tenant's call-content retention period")
def get_retention_policy(admin=Depends(current_admin), db=Depends(get_db)):
    cursor = db.cursor()
    cursor.execute(
        "SELECT data_retention_days FROM tenants WHERE id=%s",
        (admin["tenant_id"],),
    )
    row = cursor.fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Tenant not found")
    return {"retention_days": int(row["data_retention_days"]), "applies_to": "new calls"}


@router.put("/retention-policy", summary="Set the retention period for new calls")
def set_retention_policy(
    body: RetentionPolicyUpdate, admin=Depends(current_admin), db=Depends(get_db),
):
    tenant_id = admin["tenant_id"]
    cursor = db.cursor()
    cursor.execute(
        "UPDATE tenants SET data_retention_days=%s WHERE id=%s",
        (body.retention_days, tenant_id),
    )
    cursor.execute(
        """INSERT INTO audit_logs
           (tenant_id,actor_user_id,action,resource_type,result,metadata_json)
           VALUES (%s,%s,'retention_policy_updated','tenant','success',%s)""",
        (tenant_id, admin["id"], json.dumps({"retention_days": body.retention_days})),
    )
    db.commit()
    return {"retention_days": body.retention_days, "applies_to": "new calls"}


@router.get("/retention/preview", summary="Count expired call content before deletion")
def retention_preview(admin=Depends(current_admin), db=Depends(get_db)):
    return data_lifecycle_service.preview_expired_call_content(db, admin["tenant_id"])


@router.post("/retention/run", summary="Delete expired recordings and scrub call content")
def run_retention(
    body: RetentionRunRequest,
    admin=Depends(current_admin),
    db=Depends(get_db),
):
    if body.confirmation != "DELETE_EXPIRED_CALL_CONTENT":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Explicit confirmation is required: DELETE_EXPIRED_CALL_CONTENT",
        )
    tenant_id = admin["tenant_id"]
    counts = data_lifecycle_service.purge_expired_call_content(db, tenant_id)
    cursor = db.cursor()
    cursor.execute(
        """INSERT INTO audit_logs
           (tenant_id,actor_user_id,action,resource_type,result,metadata_json)
           VALUES (%s,%s,'expired_call_content_purged','retention','success',%s)""",
        (tenant_id, admin["id"], json.dumps(counts)),
    )
    db.commit()
    return counts
