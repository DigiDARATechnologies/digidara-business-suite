"""Admin-only Razorpay TEST-mode page API: create a test order, then verify
the signature Checkout returns. Refuses anything but rzp_test_ keys, so it
can never move real money. Independent of the production subscription
billing in app/api/billing.py."""

from __future__ import annotations

import time
from typing import Any, Optional, Union

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app.api.auth import current_admin
from app.services import razorpay_test_service as razorpay

router = APIRouter(prefix="/razorpay-test", tags=["Razorpay Test"])


class OrderRequest(BaseModel):
    amount_paise: Optional[Union[int, float, str]] = None


class VerifyRequest(BaseModel):
    razorpay_order_id: str = ""
    razorpay_payment_id: str = ""
    razorpay_signature: str = ""


def _http_error(exc: razorpay.RazorpayTestError) -> HTTPException:
    return HTTPException(status_code=exc.status, detail=str(exc))


@router.get("/config")
def config(admin: dict = Depends(current_admin)) -> dict[str, Any]:
    return razorpay.status()


@router.post("/order", status_code=201)
def create_order(body: OrderRequest, admin: dict = Depends(current_admin)) -> dict[str, Any]:
    try:
        amount = razorpay.normalize_amount_paise(body.amount_paise)
        return razorpay.create_order(amount, f"voice_test_{admin.get('tenant_id')}_{int(time.time())}")
    except razorpay.RazorpayTestError as exc:
        raise _http_error(exc)


@router.post("/verify")
def verify(body: VerifyRequest, admin: dict = Depends(current_admin)) -> dict[str, Any]:
    if not razorpay.verify_payment_signature(body.razorpay_order_id, body.razorpay_payment_id, body.razorpay_signature):
        raise HTTPException(status_code=400, detail="Signature verification failed")
    return {"verified": True, "payment": razorpay.fetch_payment_summary(body.razorpay_payment_id)}
