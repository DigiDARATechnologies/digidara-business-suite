import logging

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from auth import AuthenticatedUser, current_user
from crm_credentials_service import (
    UnsafeEndpointError,
    crm_credential_status,
    delete_crm_credential,
    set_crm_credential,
)
from database import get_db
from schemas import CrmCredentialStatus, CrmCredentialUpdate

logger = logging.getLogger("digidara.crm_credentials")

router = APIRouter(prefix="/api/crm-credentials", tags=["crm-credentials"])


@router.get("", response_model=CrmCredentialStatus)
def get_status(
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(current_user),
) -> dict:
    """Masked status only -- never returns the stored endpoint/api_key/
    signing_secret. tenant_id always comes from the authenticated session,
    never from request input."""
    return crm_credential_status(db, user.tenant_id)


@router.put("", response_model=CrmCredentialStatus)
def update_credential(
    body: CrmCredentialUpdate,
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(current_user),
) -> dict:
    try:
        set_crm_credential(
            db,
            user.tenant_id,
            endpoint=body.endpoint or "",
            api_key=body.api_key or "",
            signing_secret=body.signing_secret or "",
        )
    except (UnsafeEndpointError, ValueError) as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc
    logger.info("CRM credential updated for tenant %s", user.tenant_id)
    return crm_credential_status(db, user.tenant_id)


@router.delete("", status_code=status.HTTP_204_NO_CONTENT)
def delete_credential(
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(current_user),
) -> None:
    """Removes this tenant's stored CRM credential, falling it back to the
    shared env credentials again."""
    delete_crm_credential(db, user.tenant_id)
