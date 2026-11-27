import asyncio
import logging
from datetime import UTC, datetime, timedelta

from faststream.rabbit import RabbitBroker
from sqlalchemy.ext.asyncio import async_sessionmaker

from payments.infrastructure.db.outbox import get_pending_event
from payments.infrastructure.rabbitmq import outbox_destinations

logger = logging.getLogger(__name__)


async def publish_next(sessions: async_sessionmaker, broker: RabbitBroker) -> bool:
    async with sessions.begin() as session:
        event = await get_pending_event(session)
        if event is None:
            return False

        exchange, routing_key = outbox_destinations[event.event_type]
        payload = {
            "event_id": str(event.id),
            "event_type": event.event_type,
            "payment_id": str(event.payment_id),
            "attempt": event.attempt,
        }
        if event.error is not None:
            payload["error"] = event.error

        try:
            async with asyncio.timeout(5):
                confirmation = await broker.publish(
                    payload,
                    exchange=exchange,
                    routing_key=routing_key,
                    message_id=str(event.id),
                    persist=True,
                    mandatory=True,
                )
                if not confirmation:
                    raise RuntimeError("Missing RabbitMQ publisher confirmation")
        except Exception:
            logger.exception("Outbox publish failed event_id=%s", event.id)
            event.available_at = datetime.now(UTC) + timedelta(seconds=2)
            return False

        event.published_at = datetime.now(UTC)
        return True


async def relay_outbox(
    sessions: async_sessionmaker, broker: RabbitBroker, poll_interval: float
) -> None:
    while True:
        try:
            if await publish_next(sessions, broker):
                continue
        except Exception:
            logger.exception("Outbox transaction failed")
            await asyncio.sleep(2)
        else:
            await asyncio.sleep(poll_interval)
