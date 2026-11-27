import logging
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime, timedelta
from uuid import UUID

from payments.application.ports import EventType, UnitOfWork
from payments.domain.payment import Payment, PaymentStatus, WebhookStatus

logger = logging.getLogger(__name__)
MAX_ATTEMPTS = 3


class PaymentNotFound(Exception):
    pass


async def process_payment(
    uow: UnitOfWork,
    gateway: Callable[[], Awaitable[PaymentStatus]],
    webhook: Callable[[Payment], Awaitable[str | None]],
    payment_id: UUID,
    attempt: int,
) -> None:
    async with uow() as store:
        payment = await store.get(payment_id)
    if payment is None:
        raise PaymentNotFound(payment_id)
    if payment.webhook_status != WebhookStatus.PENDING or payment.attempt != attempt:
        return

    if payment.status == PaymentStatus.PENDING:
        status = await gateway()
        async with uow() as store:
            payment = await store.complete(payment_id, status, datetime.now(UTC))
        if payment is None:
            return

    error = await webhook(payment)
    now = datetime.now(UTC)
    async with uow() as store:
        if error is None:
            await store.record_webhook_result(
                payment_id, attempt, WebhookStatus.DELIVERED, attempt
            )
            return

        if attempt == MAX_ATTEMPTS:
            changed = await store.record_webhook_result(
                payment_id, attempt, WebhookStatus.FAILED, attempt
            )
            if changed:
                await store.add_event(
                    payment_id, EventType.PAYMENT_DEAD_LETTER, attempt, now, error
                )
        else:
            next_attempt = attempt + 1
            changed = await store.record_webhook_result(
                payment_id, attempt, WebhookStatus.PENDING, next_attempt
            )
            if changed:
                available_at = now + timedelta(seconds=2 ** (attempt - 1))
                await store.add_event(
                    payment_id, EventType.PROCESS_PAYMENT, next_attempt, available_at
                )

    if changed:
        logger.warning(
            "Webhook failed payment_id=%s attempt=%s reason=%s",
            payment_id,
            attempt,
            error,
        )
