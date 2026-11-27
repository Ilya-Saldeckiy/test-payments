from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings


class DatabaseSettings(BaseSettings):
    database_url: SecretStr


class ApiSettings(DatabaseSettings):
    api_key: SecretStr = Field(min_length=1)


class WorkerSettings(DatabaseSettings):
    rabbitmq_url: SecretStr
    outbox_poll_interval: float = Field(default=0.25, gt=0)
    webhook_timeout: float = Field(default=5, gt=0)
