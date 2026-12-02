from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from time import perf_counter
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, PlainTextResponse
import structlog

from app.db.database import Base, engine
from app.db import models as _orm_models
from app.logging_config import configure_logging
from app.repositories.contracts import DeviceRepository
from app.routes.devices import router as devices_router
from app.dependencies import get_device_service
from app.services.device_service import (
    DeviceAlreadyExistsError,
    DeviceNotFoundError,
    DeviceService,
)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    configure_logging()
    Base.metadata.create_all(bind=engine)
    yield


def create_app(repository: DeviceRepository | None = None) -> FastAPI:
    app = FastAPI(
        title="NetPulse Device API", version="1.0.0", lifespan=lifespan
    )
    if repository is not None:
        app.dependency_overrides[get_device_service] = lambda: DeviceService(
            repository
        )
    app.include_router(devices_router)

    @app.middleware("http")
    async def request_tracing_middleware(request: Request, call_next):
        structlog.contextvars.clear_contextvars()
        supplied_request_id = request.headers.get("X-Request-ID", "")
        if supplied_request_id.isascii() and supplied_request_id.replace(
            "_", "a"
        ).replace("-", "a").isalnum() and 1 <= len(supplied_request_id) <= 64:
            request_id = supplied_request_id
        else:
            request_id = uuid4().hex

        request.scope["request_id"] = request_id
        structlog.contextvars.bind_contextvars(request_id=request_id)
        started_at = perf_counter()
        logger = structlog.get_logger("app.request")
        try:
            response = await call_next(request)
        except Exception as error:
            duration_ms = round((perf_counter() - started_at) * 1000, 2)
            logger.exception(
                "request_failed", error_type=type(error).__name__
            )
            logger.info(
                "request_completed",
                method=request.method,
                path=request.url.path,
                status_code=500,
                duration_ms=duration_ms,
            )
            raise
        else:
            response.headers["X-Request-ID"] = request_id
            route = request.scope.get("route")
            path = getattr(route, "path", request.url.path)
            logger.info(
                "request_completed",
                method=request.method,
                path=path,
                status_code=response.status_code,
                duration_ms=round((perf_counter() - started_at) * 1000, 2),
            )
            return response
        finally:
            structlog.contextvars.clear_contextvars()

    @app.exception_handler(DeviceAlreadyExistsError)
    async def device_already_exists_handler(
        request: Request, error: DeviceAlreadyExistsError
    ) -> JSONResponse:
        structlog.get_logger("app.errors").warning(
            "device_already_exists",
            error_type=type(error).__name__,
            device_id=error.args[0],
        )
        return JSONResponse(
            status_code=409,
            content={"detail": f"Device '{error.args[0]}' already exists."},
        )

    @app.exception_handler(DeviceNotFoundError)
    async def device_not_found_handler(
        request: Request, error: DeviceNotFoundError
    ) -> JSONResponse:
        structlog.get_logger("app.errors").warning(
            "device_not_found",
            error_type=type(error).__name__,
            device_id=error.args[0],
        )
        return JSONResponse(
            status_code=404,
            content={"detail": f"Device '{error.args[0]}' not found."},
        )

    @app.exception_handler(Exception)
    async def unexpected_error_handler(
        request: Request, error: Exception
    ) -> PlainTextResponse:
        request_id = request.scope.get("request_id")
        headers = {"X-Request-ID": request_id} if request_id else {}
        return PlainTextResponse(
            "Internal Server Error", status_code=500, headers=headers
        )

    @app.get("/health", response_model=dict[str, str])
    def health() -> dict[str, str]:
        return {"status": "ok"}

    return app


app = create_app()