import time

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

import razorpay_test_service as razorpay
from auth import AuthenticatedUser, current_user

router = APIRouter(prefix="/api/razorpay-test", tags=["razorpay-test"])


class OrderRequest(BaseModel):
    amount_paise: int | float | str | None = None


class VerifyRequest(BaseModel):
    razorpay_order_id: str = ""
    razorpay_payment_id: str = ""
    razorpay_signature: str = ""


def _http_error(exc: razorpay.RazorpayTestError) -> HTTPException:
    return HTTPException(status_code=exc.status, detail=str(exc))


@router.get("/config")
def config(user: AuthenticatedUser = Depends(current_user)) -> dict:
    return razorpay.status()


@router.post("/order", status_code=201)
def create_order(body: OrderRequest, user: AuthenticatedUser = Depends(current_user)) -> dict:
    try:
        amount = razorpay.normalize_amount_paise(body.amount_paise)
        return razorpay.create_order(amount, f"chatbot_test_{user.user_id[:8]}_{int(time.time())}")
    except razorpay.RazorpayTestError as exc:
        raise _http_error(exc)


@router.post("/verify")
def verify(body: VerifyRequest, user: AuthenticatedUser = Depends(current_user)) -> dict:
    if not razorpay.verify_payment_signature(body.razorpay_order_id, body.razorpay_payment_id, body.razorpay_signature):
        raise HTTPException(status_code=400, detail="Signature verification failed")
    return {"verified": True, "payment": razorpay.fetch_payment_summary(body.razorpay_payment_id)}
