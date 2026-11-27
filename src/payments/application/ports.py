from collections.abc import Callable
from contextlib import AbstractAsyncContextManager
from datetime import datetime
from enum import StrEnum
from typing import Protocol
from uuid import UUID

from payments.domain.payment import Payment, PaymentData, PaymentStatus, WebhookStatus


class EventType(StrEnum):
    PROCESS_PAYMENT = "payment.process"
    PAYMENT_DEAD_LETTER = "payment.dead_letter"


class PaymentStore(Protocol):
    async def create(
        self, key: str, request_hash: str, data: PaymentData
    ) -> Payment | None: ...

    async def get_by_key(self, key: str) -> tuple[Payment, str]: ...

    async def get(self, payment_id: UUID) -> Payment | None: ...

    async def complete(
        self, payment_id: UUID, status: PaymentStatus, processed_at: datetime
    ) -> Payment | None: ...

    async def record_webhook_result(
        self, payment_id: UUID, attempt: int, status: WebhookStatus, next_attempt: int
    ) -> bool: ...

    async def add_event(
        self,
        payment_id: UUID,
        event_type: EventType,
        attempt: int,
        available_at: datetime,
        error: str | None = None,
    ) -> None: ...


UnitOfWork = Callable[[], AbstractAsyncContextManager[PaymentStore]]
