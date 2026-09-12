"""Private tenant administration for inbound receptionists."""
from fastapi import APIRouter, Depends, HTTPException, status
from app.api.auth import current_admin
from app.database.db import get_db
from app.schemas.receptionist import ReceptionistCreate, ReceptionistUpdate
from app.services import receptionist_service

router = APIRouter(prefix="/receptionists", tags=["Receptionists"])

@router.get("")
def list_items(admin=Depends(current_admin), db=Depends(get_db)):
    return receptionist_service.list_receptionists(db, admin["tenant_id"])

@router.post("", status_code=status.HTTP_201_CREATED)
def create_item(data: ReceptionistCreate, admin=Depends(current_admin), db=Depends(get_db)):
    try:
        return receptionist_service.create_receptionist(db, admin["tenant_id"], data.model_dump())
    except ValueError as exc:
        raise HTTPException(400, str(exc))

@router.put("/{receptionist_id}")
def update_item(receptionist_id: int, data: ReceptionistUpdate, admin=Depends(current_admin), db=Depends(get_db)):
    try:
        result = receptionist_service.update_receptionist(db, receptionist_id, admin["tenant_id"], data.model_dump(exclude_unset=True))
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    if not result:
        raise HTTPException(404, "Receptionist not found")
    return result
