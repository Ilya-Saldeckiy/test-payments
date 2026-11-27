## Запуск

```bash
docker compose up --build -d
```

### Базовые переменные для тестов

```bash
# передать переменные в терминал

PAYMENTS_URL='http://127.0.0.1:8000/api/v1/payments'
API_KEY='local-dev-key'
IDEMPOTENCY_KEY="demo-order-$(date +%s)"

BODY='{
  "amount": "1490.50",
  "currency": "RUB",
  "description": "Оплата заказа №1001",
  "metadata": {"order_id": "1001"},
  "webhook_url": "https://example.test/webhooks/payments"
}'
```

### Команды для тестирования АПИ

POST /api/v1/payments

```bash
curl -i -sS "$PAYMENTS_URL" \
  -H "X-API-Key: $API_KEY" \
  -H "Idempotency-Key: $IDEMPOTENCY_KEY" \
  -H 'Content-Type: application/json' \
  -d "$BODY"
```

Конфликт ключа идемпотентности

```bash
curl -i -sS "$PAYMENTS_URL" \
  -H "X-API-Key: $API_KEY" \
  -H "Idempotency-Key: $IDEMPOTENCY_KEY" \
  -H 'Content-Type: application/json' \
  -d "${BODY/1490.50/1590.50}"
```

GET /api/v1/payments/{payment_id}

```bash
PAYMENT_ID='payment_id-из-ответа выше'

curl -i -sS "$PAYMENTS_URL/$PAYMENT_ID" \
  -H "X-API-Key: $API_KEY"
```

Отсувствующий платёж

```bash
curl -i -sS "$PAYMENTS_URL/00000000-0000-0000-0000-000000000000" \
  -H "X-API-Key: $API_KEY"
```

Не валидный ID 
```bash
curl -i -sS "$PAYMENTS_URL/not-a-uuid" \
  -H "X-API-Key: $API_KEY"
```

## Информация по архитектуре

Код расположен в `src/payments`. `api/` и `worker/` содержат точки входа, `domain/` - модель платежа, `application/` - сценарии и их контракты, `infrastructure/` - адаптеры PostgreSQL, RabbitMQ, шлюза и webhook. Миграции в `migrations/` версионируют схему независимо от ORM-моделей.
