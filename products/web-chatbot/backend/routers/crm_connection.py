from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from auth import AuthenticatedUser, current_user
from database import get_db
import crm_connection_service as service

router = APIRouter(prefix="/api/crm-connection", tags=["crm-connection"])


def workspace_owner(user: AuthenticatedUser = Depends(current_user)) -> AuthenticatedUser:
    if user.role not in {"owner", "admin"}:
        raise HTTPException(403, "Workspace owner access required")
    return user


class ConnectInput(BaseModel):
    code: str = Field(min_length=1, max_length=64)


def _call(fn, *args):
    try:
        return fn(*args)
    except service.CrmConnectionError as exc:
        raise HTTPException(exc.status_code, str(exc)) from exc


@router.get("")
def status(user: AuthenticatedUser = Depends(workspace_owner)):
    return _call(service.connection_status, user.tenant_id)


@router.post("")
def connect(body: ConnectInput, db: Session = Depends(get_db), user: AuthenticatedUser = Depends(workspace_owner)):
    return _call(service.connect, db, user.tenant_id, body.code)


@router.delete("")
def disconnect(user: AuthenticatedUser = Depends(workspace_owner)):
    return _call(service.disconnect, user.tenant_id)
