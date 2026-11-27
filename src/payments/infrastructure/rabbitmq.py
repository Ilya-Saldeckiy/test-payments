from faststream.rabbit import (
    Channel,
    QueueType,
    RabbitBroker,
    RabbitExchange,
    RabbitQueue,
)

from payments.application.ports import EventType

payments_exchange = RabbitExchange("payments", durable=True)
dead_letter_exchange = RabbitExchange("payments.dlx", durable=True)
dead_letter_queue = RabbitQueue("payments.dlq", durable=True)
payments_queue = RabbitQueue(
    "payments.new",
    queue_type=QueueType.QUORUM,
    durable=True,
    arguments={
        "x-single-active-consumer": True,
        "x-delivery-limit": 2,
        "x-dead-letter-exchange": dead_letter_exchange.name,
        "x-dead-letter-routing-key": dead_letter_queue.name,
        "x-dead-letter-strategy": "at-least-once",
        "x-overflow": "reject-publish",
    },
)

outbox_destinations = {
    EventType.PROCESS_PAYMENT: (payments_exchange, payments_queue.name),
    EventType.PAYMENT_DEAD_LETTER: (dead_letter_exchange, dead_letter_queue.name),
}


def make_broker(url: str) -> RabbitBroker:
    return RabbitBroker(
        url,
        default_channel=Channel(
            prefetch_count=1, publisher_confirms=True, on_return_raises=True
        ),
    )


async def declare_dead_letters(broker: RabbitBroker) -> None:
    exchange = await broker.declare_exchange(dead_letter_exchange)
    queue = await broker.declare_queue(dead_letter_queue)
    await queue.bind(exchange, routing_key=dead_letter_queue.name)
