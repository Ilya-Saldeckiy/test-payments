import asyncio
from uuid import NAMESPACE_URL, uuid5

import httpx

from payments.domain.payment import Payment


class WebhookClient:
    def __init__(self, client: httpx.AsyncClient, timeout: float) -> None:
        self.client = client
        self.timeout = timeout

    async def send(self, payment: Payment) -> str | None:
        assert payment.processed_at is not None
        event_id = str(uuid5(NAMESPACE_URL, f"payment.processed:{payment.id}"))
        try:
            async with (
                asyncio.timeout(self.timeout),
                self.client.stream(
                    "POST",
                    payment.data.webhook_url,
                    headers={"Idempotency-Key": event_id},
                    json={
                        "event_id": event_id,
                        "event_type": "payment.processed",
                        "payment_id": str(payment.id),
                        "status": payment.status.value,
                        "amount": str(payment.data.amount),
                        "currency": payment.data.currency.value,
                        "processed_at": payment.processed_at.isoformat(),
                    },
                ) as response,
            ):
                if response.is_success:
                    return None
                return f"HTTP {response.status_code}"
        except (TimeoutError, httpx.TimeoutException):
            return "webhook timeout"
        except (httpx.RequestError, httpx.InvalidURL) as error:
            return type(error).__name__
