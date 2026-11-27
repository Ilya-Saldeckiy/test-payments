from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from payments.infrastructure.db.models import OutboxRow


async def get_pending_event(session: AsyncSession) -> OutboxRow | None:
    query = (
        select(OutboxRow)
        .where(OutboxRow.published_at.is_(None), OutboxRow.available_at <= func.now())
        .order_by(OutboxRow.available_at, OutboxRow.created_at, OutboxRow.id)
        .limit(1)
        .with_for_update(skip_locked=True)
    )
    return await session.scalar(query)
