import asyncio
import logging
from contextlib import suppress
from functools import partial

import httpx
from faststream import FastStream

from payments.application.process_payment import process_payment
from payments.config import WorkerSettings
from payments.infrastructure.db.payments import payment_uow
from payments.infrastructure.db.session import make_database
from payments.infrastructure.gateway import simulate_payment
from payments.infrastructure.rabbitmq import declare_dead_letters, make_broker
from payments.infrastructure.webhook import WebhookClient
from payments.worker.outbox_relay import relay_outbox
from payments.worker.subscriber import register_subscriber


async def main() -> None:
    settings = WorkerSettings()
    engine, sessions = make_database(settings.database_url.get_secret_value())
    broker = make_broker(settings.rabbitmq_url.get_secret_value())
    app = FastStream(broker)
    relay: asyncio.Task[None] | None = None

    @app.on_startup
    async def prepare_broker() -> None:
        await broker.connect()
        await declare_dead_letters(broker)

    @app.after_startup
    async def start_relay() -> None:
        nonlocal relay
        relay = asyncio.create_task(
            relay_outbox(sessions, broker, settings.outbox_poll_interval)
        )

    @app.on_shutdown
    async def stop_relay() -> None:
        if relay is not None:
            relay.cancel()
            with suppress(asyncio.CancelledError):
                await relay

    try:
        async with httpx.AsyncClient(
            follow_redirects=False, trust_env=False, timeout=None
        ) as client:
            webhook = WebhookClient(client, settings.webhook_timeout)
            process = partial(
                process_payment,
                partial(payment_uow, sessions),
                simulate_payment,
                webhook.send,
            )
            register_subscriber(broker, process)
            await app.run()
    finally:
        await engine.dispose()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    logging.getLogger("httpx").setLevel(logging.WARNING)
    asyncio.run(main())
