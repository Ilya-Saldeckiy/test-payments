from uuid import UUID

from payments.application.ports import UnitOfWork
from payments.domain.payment import Payment


async def get_payment(uow: UnitOfWork, payment_id: UUID) -> Payment | None:
    async with uow() as store:
        return await store.get(payment_id)
