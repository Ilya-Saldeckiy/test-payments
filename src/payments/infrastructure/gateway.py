import asyncio
import random

from payments.domain.payment import PaymentStatus


async def simulate_payment() -> PaymentStatus:
    await asyncio.sleep(random.uniform(2, 5))
    return PaymentStatus.SUCCEEDED if random.random() < 0.9 else PaymentStatus.FAILED
