from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from payments.application.ports import EventType
from payments.domain.payment import (
    Currency,
    Payment,
    PaymentData,
    PaymentStatus,
    WebhookStatus,
)
from payments.infrastructure.db.models import OutboxRow, PaymentRow


def to_payment(row: PaymentRow) -> Payment:
    return Payment(
        id=row.id,
        data=PaymentData(
            amount=row.amount,
            currency=Currency(row.currency),
            description=row.description,
            metadata=row.extra_data,
            webhook_url=row.webhook_url,
        ),
        status=PaymentStatus(row.status),
        created_at=row.created_at,
        processed_at=row.processed_at,
        webhook_status=WebhookStatus(row.webhook_status),
        attempt=row.attempt,
    )


class PostgresPaymentStore:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create(
        self, key: str, request_hash: str, data: PaymentData
    ) -> Payment | None:
        query = (
            insert(PaymentRow)
            .values(
                id=uuid4(),
                idempotency_key=key,
                request_hash=request_hash,
                amount=data.amount,
                currency=data.currency,
                description=data.description,
                extra_data=data.metadata,
                webhook_url=data.webhook_url,
            )
            .on_conflict_do_nothing(index_elements=[PaymentRow.idempotency_key])
            .returning(PaymentRow)
        )
        row = await self.session.scalar(query)
        return to_payment(row) if row is not None else None

    async def get_by_key(self, key: str) -> tuple[Payment, str]:
        result = await self.session.scalars(
            select(PaymentRow).where(PaymentRow.idempotency_key == key)
        )
        row = result.one()
        return to_payment(row), row.request_hash

    async def get(self, payment_id: UUID) -> Payment | None:
        row = await self.session.get(PaymentRow, payment_id)
        return to_payment(row) if row is not None else None

    async def complete(
        self, payment_id: UUID, status: PaymentStatus, processed_at: datetime
    ) -> Payment | None:
        query = (
            update(PaymentRow)
            .where(
                PaymentRow.id == payment_id, PaymentRow.status == PaymentStatus.PENDING
            )
            .values(status=status, processed_at=processed_at)
            .returning(PaymentRow)
        )
        row = await self.session.scalar(query)
        return to_payment(row) if row is not None else None

    async def record_webhook_result(
        self, payment_id: UUID, attempt: int, status: WebhookStatus, next_attempt: int
    ) -> bool:
        query = (
            update(PaymentRow)
            .where(
                PaymentRow.id == payment_id,
                PaymentRow.webhook_status == WebhookStatus.PENDING,
                PaymentRow.attempt == attempt,
            )
            .values(webhook_status=status, attempt=next_attempt)
            .returning(PaymentRow.id)
        )
        return await self.session.scalar(query) is not None

    async def add_event(
        self,
        payment_id: UUID,
        event_type: EventType,
        attempt: int,
        available_at: datetime,
        error: str | None = None,
    ) -> None:
        self.session.add(
            OutboxRow(
                id=uuid4(),
                payment_id=payment_id,
                event_type=event_type,
                attempt=attempt,
                available_at=available_at,
                error=error,
            )
        )


@asynccontextmanager
async def payment_uow(
    sessions: async_sessionmaker,
) -> AsyncIterator[PostgresPaymentStore]:
    async with sessions.begin() as session:
        yield PostgresPaymentStore(session)
