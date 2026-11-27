import asyncio
import logging
from collections.abc import Awaitable, Callable
from typing import Annotated, Literal
from uuid import UUID

from faststream import AckPolicy
from faststream.rabbit import RabbitBroker
from faststream.rabbit.annotations import RabbitMessage
from pydantic import BaseModel, Field, ValidationError

from payments.application.process_payment import MAX_ATTEMPTS, PaymentNotFound
from payments.infrastructure.rabbitmq import payments_exchange, payments_queue

logger = logging.getLogger(__name__)


class PaymentMessage(BaseModel):
    event_id: UUID
    event_type: Literal["payment.process"]
    payment_id: UUID
    attempt: Annotated[int, Field(ge=1, le=MAX_ATTEMPTS, strict=True)]


async def raw_body(message: RabbitMessage) -> bytes:
    return message.body


def register_subscriber(
    broker: RabbitBroker, process: Callable[[UUID, int], Awaitable[None]]
) -> None:
    @broker.subscriber(
        payments_queue,
        payments_exchange,
        ack_policy=AckPolicy.MANUAL,
        decoder=raw_body,
        no_reply=True,
    )
    async def handle(body: bytes, message: RabbitMessage) -> None:
        try:
            event = PaymentMessage.model_validate_json(body)
            await process(event.payment_id, event.attempt)
        except (ValidationError, PaymentNotFound):
            logger.warning("Invalid payment message message_id=%s", message.message_id)
            await message.reject(requeue=False)
        except Exception:
            logger.exception(
                "Payment processing interrupted message_id=%s", message.message_id
            )
            redeliveries = message.headers.get("x-delivery-count", 0)
            if redeliveries < MAX_ATTEMPTS - 1:
                await asyncio.sleep(2**redeliveries)
            await message.reject(requeue=True)
        else:
            await message.ack()
