import json
from datetime import datetime
from decimal import Decimal
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, JsonValue, field_validator

from payments.domain.payment import Currency, Payment, PaymentStatus, WebhookStatus


class CreatePaymentRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    amount: Annotated[Decimal, Field(gt=0, max_digits=18, decimal_places=2)]
    currency: Currency
    description: str
    metadata: dict[str, JsonValue] = Field(default_factory=dict)
    webhook_url: HttpUrl

    @field_validator("description", "metadata")
    @classmethod
    def validate_json_data(
        cls, value: str | dict[str, JsonValue]
    ) -> str | dict[str, JsonValue]:
        serialized = json.dumps(value, ensure_ascii=False, allow_nan=False)
        try:
            serialized.encode("utf-8")
        except UnicodeEncodeError as error:
            raise ValueError("Text must be valid UTF-8") from error
        if r"\u0000" in serialized.replace(r"\\", ""):
            raise ValueError("Text cannot contain null characters")
        return value

    @field_validator("webhook_url")
    @classmethod
    def validate_webhook_url(cls, value: HttpUrl) -> HttpUrl:
        if value.username is not None or value.password is not None:
            raise ValueError("Webhook URL cannot contain credentials")
        return value


class AcceptedPayment(BaseModel):
    payment_id: UUID
    status: PaymentStatus
    created_at: datetime


class PaymentDetails(AcceptedPayment):
    amount: Decimal
    currency: Currency
    description: str
    metadata: dict[str, JsonValue]
    webhook_url: str
    processed_at: datetime | None
    webhook_status: WebhookStatus

    @classmethod
    def from_payment(cls, payment: Payment) -> "PaymentDetails":
        return cls(
            payment_id=payment.id,
            status=payment.status,
            created_at=payment.created_at,
            amount=payment.data.amount,
            currency=payment.data.currency,
            description=payment.data.description,
            metadata=payment.data.metadata,
            webhook_url=payment.data.webhook_url,
            processed_at=payment.processed_at,
            webhook_status=payment.webhook_status,
        )
