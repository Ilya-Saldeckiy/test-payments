import hashlib
import json

from payments.application.ports import EventType, UnitOfWork
from payments.domain.payment import Payment, PaymentData


class IdempotencyConflict(Exception):
    pass


async def create_payment(uow: UnitOfWork, key: str, data: PaymentData) -> Payment:
    serialized = json.dumps(
        {
            "amount": format(data.amount, ".2f"),
            "currency": data.currency,
            "description": data.description,
            "metadata": data.metadata,
            "webhook_url": data.webhook_url,
        },
        sort_keys=True,
        allow_nan=False,
        separators=(",", ":"),
    )
    request_hash = hashlib.sha256(serialized.encode()).hexdigest()

    async with uow() as store:
        payment = await store.create(key, request_hash, data)
        if payment is not None:
            await store.add_event(
                payment.id, EventType.PROCESS_PAYMENT, 1, payment.created_at
            )
            return payment

        payment, existing_hash = await store.get_by_key(key)
        if existing_hash != request_hash:
            raise IdempotencyConflict
        return payment
