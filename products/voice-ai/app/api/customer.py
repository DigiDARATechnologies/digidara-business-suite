import pymysql
from fastapi import APIRouter, Depends, HTTPException, status
from typing import List, Optional
from app.database.db import get_db
from app.api.auth import current_admin, current_user, require_permission
from app.schemas.customer import CustomerCreate, CustomerUpdate, CustomerResponse
from app.services import customer_fields_service, customer_service
from pydantic import BaseModel, Field
from app.api.pagination import Limit, Skip

router = APIRouter(dependencies=[Depends(current_user)])

@router.post(
    "/customers", 
    response_model=CustomerResponse, 
    status_code=status.HTTP_201_CREATED,
    summary="Create a new customer",
    description="Registers a new customer with name, email, and optional phone."
)
def create_customer(
    customer_in: CustomerCreate, 
    admin=Depends(require_permission(("customers", "create"))),
    db: pymysql.Connection = Depends(get_db)
):
    try:
        # Check if email is already registered to provide a cleaner error message
        existing = customer_service.get_customer_by_email(
            db, customer_in.email, admin["tenant_id"]
        )
        if existing:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Customer with email '{customer_in.email}' already exists."
            )

        if customer_in.phone:
            existing_phone = customer_service.get_customer_by_normalized_phone(
                db, customer_in.phone, admin["tenant_id"]
            )
            if existing_phone:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="A customer with this phone number already exists."
                )
        
        return customer_service.create_customer(
            db, admin["tenant_id"], customer_in
        )
    except customer_fields_service.CustomFieldError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc))
    except pymysql.IntegrityError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Database integrity error: {str(e)}"
        )

@router.get(
    "/customers", 
    response_model=List[CustomerResponse],
    summary="Retrieve all customers",
    description="Fetches a list of customers with pagination support."
)
def read_customers(
    skip: Skip = 0,
    limit: Limit = 100,
    admin=Depends(require_permission(("customers", "view"), ("calls", "place"), ("bulk_calling", "view"), ("leads", "view"))),
    db: pymysql.Connection = Depends(get_db)
):
    return customer_service.get_all_customers(
        db, admin["tenant_id"], skip=skip, limit=limit
    )

class FieldDefinitionIn(BaseModel):
    label: str = Field(..., min_length=1, max_length=60)
    type: str = Field("text", description="text | number | date | select")
    options: list[str] = Field(default_factory=list, description="Choices for a select field")


@router.get("/customers/fields", summary="List this workspace's custom customer fields")
def list_customer_fields(admin=Depends(require_permission(("customers", "view"), ("leads", "view"))), db: pymysql.Connection = Depends(get_db)):
    return customer_fields_service.list_definitions(db, admin["tenant_id"])


@router.post("/customers/fields", status_code=status.HTTP_201_CREATED, summary="Add a custom customer field")
def add_customer_field(body: FieldDefinitionIn, admin=Depends(current_admin), db: pymysql.Connection = Depends(get_db)):
    try:
        return customer_fields_service.create_definition(db, admin["tenant_id"], body.label, body.type, body.options)
    except customer_fields_service.CustomFieldError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc))


class FieldDefinitionUpdate(BaseModel):
    label: str = Field(..., min_length=1, max_length=60)
    type: Optional[str] = Field(None, description="text | number | date | select; omit to keep the current type")
    options: list[str] = Field(default_factory=list, description="Choices for a select field")


@router.put("/customers/fields/{field_id}", summary="Rename a custom customer field or change its dropdown options")
def update_customer_field(field_id: int, body: FieldDefinitionUpdate, admin=Depends(current_admin), db: pymysql.Connection = Depends(get_db)):
    try:
        updated = customer_fields_service.update_definition(
            db, admin["tenant_id"], field_id, body.label, body.options, body.type
        )
    except customer_fields_service.CustomFieldError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc))
    if updated is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Field not found.")
    return updated


@router.delete("/customers/fields/{field_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Remove a custom customer field")
def delete_customer_field(field_id: int, admin=Depends(current_admin), db: pymysql.Connection = Depends(get_db)):
    if not customer_fields_service.delete_definition(db, admin["tenant_id"], field_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Field not found.")


@router.get(
    "/customers/{id}", 
    response_model=CustomerResponse,
    summary="Retrieve a customer by ID",
    description="Fetches details of a specific customer using their unique ID."
)
def read_customer(
    id: int, 
    admin=Depends(require_permission(("customers", "view"), ("calls", "view"), ("leads", "view"))),
    db: pymysql.Connection = Depends(get_db)
):
    customer = customer_service.get_customer_by_id(db, id, admin["tenant_id"])
    if not customer:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Customer with ID {id} not found."
        )
    return customer

@router.put(
    "/customers/{id}", 
    response_model=CustomerResponse,
    summary="Update an existing customer",
    description="Modifies specified fields of a customer by ID."
)
def update_customer(
    id: int, 
    customer_in: CustomerUpdate, 
    admin=Depends(require_permission(("customers", "update"))),
    db: pymysql.Connection = Depends(get_db)
):
    # Check if target customer exists
    customer = customer_service.get_customer_by_id(db, id, admin["tenant_id"])
    if not customer:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Customer with ID {id} not found."
        )

    # Check for email conflict if the email is being updated
    if customer_in.email and customer_in.email != customer["email"]:
        existing = customer_service.get_customer_by_email(
            db, customer_in.email, admin["tenant_id"]
        )
        if existing:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Customer with email '{customer_in.email}' already exists."
            )

    if customer_in.phone:
        existing_phone = customer_service.get_customer_by_normalized_phone(
            db, customer_in.phone, admin["tenant_id"], exclude_customer_id=id
        )
        if existing_phone:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="A customer with this phone number already exists."
            )

    try:
        updated = customer_service.update_customer(
            db, id, admin["tenant_id"], customer_in
        )
        return updated
    except customer_fields_service.CustomFieldError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc))
    except pymysql.IntegrityError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Database integrity error: {str(e)}"
        )

@router.delete(
    "/customers/{id}",
    summary="Delete a customer",
    description="Permanently deletes a customer record from the database."
)
def delete_customer(
    id: int, 
    admin=Depends(require_permission(("customers", "delete"))),
    db: pymysql.Connection = Depends(get_db)
):
    success = customer_service.delete_customer(db, id, admin["tenant_id"])
    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Customer with ID {id} not found."
        )
    return {"message": f"Customer with ID {id} deleted successfully."}
