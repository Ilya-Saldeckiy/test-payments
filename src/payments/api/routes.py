from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status

from payments.api.auth import require_api_key
from payments.api.schemas import AcceptedPayment, CreatePaymentRequest, PaymentDetails
from payments.application.create_payment import IdempotencyConflict, create_payment
from payments.application.get_payment import get_payment
from payments.domain.payment import PaymentData

router = APIRouter(prefix="/api/v1/payments", dependencies=[Depends(require_api_key)])


@router.post("", status_code=status.HTTP_202_ACCEPTED)
async def create(
    body: CreatePaymentRequest,
    request: Request,
    idempotency_key: Annotated[
        str, Header(alias="Idempotency-Key", min_length=1, max_length=255)
    ],
) -> AcceptedPayment:
    if not idempotency_key.strip() or "\x00" in idempotency_key:
        raise HTTPException(status_code=422, detail="Invalid Idempotency-Key")

    data = PaymentData(
        body.amount,
        body.currency,
        body.description,
        body.metadata,
        str(body.webhook_url),
    )
    try:
        payment = await create_payment(request.app.state.uow, idempotency_key, data)
    except IdempotencyConflict as error:
        raise HTTPException(
            status_code=409,
            detail="Idempotency-Key already used with a different payload",
        ) from error

    return AcceptedPayment(
        payment_id=payment.id, status=payment.status, created_at=payment.created_at
    )


@router.get("/{payment_id}")
async def get(payment_id: UUID, request: Request) -> PaymentDetails:
    payment = await get_payment(request.app.state.uow, payment_id)
    if payment is None:
        raise HTTPException(status_code=404, detail="Payment not found")
    return PaymentDetails.from_payment(payment)
