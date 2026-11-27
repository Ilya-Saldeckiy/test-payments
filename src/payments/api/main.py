from contextlib import asynccontextmanager
from functools import partial

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from payments.api.routes import router
from payments.config import ApiSettings
from payments.infrastructure.db.payments import payment_uow
from payments.infrastructure.db.session import make_database


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = ApiSettings()
    engine, sessions = make_database(settings.database_url.get_secret_value())
    app.state.api_key = settings.api_key.get_secret_value().encode()
    app.state.uow = partial(payment_uow, sessions)
    try:
        yield
    finally:
        await engine.dispose()


app = FastAPI(title="Async Payments", lifespan=lifespan, openapi_url=None)
app.include_router(router)


@app.exception_handler(RequestValidationError)
async def validation_error(
    _request: Request, error: RequestValidationError
) -> JSONResponse:
    detail = [
        {"loc": item["loc"], "msg": item["msg"], "type": item["type"]}
        for item in error.errors()
    ]
    return JSONResponse(status_code=422, content={"detail": detail})
