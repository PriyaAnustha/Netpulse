"""FastAPI application entry point."""

from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
import re
import time
import traceback
import uuid

import structlog
from fastapi import Depends, FastAPI, Request
from fastapi.responses import JSONResponse
from starlette.responses import Response

from app.db import models as _db_models
from app.db.database import Base, engine, get_session
from app.events import device_id_fingerprint
from app.logging_config import configure_logging
from app.routes.devices import alerts_router, health_router, router as devices_router
from app.services.device_service import (
    DeviceAlreadyExistsError,
    DeviceNotFoundError,
)

logger = structlog.get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Create the lab database tables at application startup."""
    configure_logging()
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title="Device Management API",
    version="1.0.0",
    lifespan=lifespan,
    dependencies=[Depends(get_session, scope="function")],
)


@app.middleware("http")
async def request_id_middleware(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    """Bind a safe request ID for logs and return it to the caller."""
    structlog.contextvars.clear_contextvars()
    start = time.perf_counter()
    status_code = 500
    try:
        supplied = request.headers.getlist("X-Request-ID")
        if len(supplied) == 1 and re.fullmatch(r"[A-Za-z0-9_-]{1,64}", supplied[0]):
            request_id = supplied[0]
        else:
            request_id = uuid.uuid4().hex
        structlog.contextvars.bind_contextvars(request_id=request_id)
        response = await call_next(request)
        status_code = response.status_code
        response.headers["X-Request-ID"] = request_id
        return response
    except Exception as exc:
        frames = traceback.extract_tb(exc.__traceback__)
        logger.exception(
            "request_failed",
            error_type=type(exc).__name__,
            stack_trace=[
                {"file": frame.filename, "line": frame.lineno, "function": frame.name}
                for frame in frames
            ],
            exc_info=False,
        )
        raise
    finally:
        try:
            route = request.scope.get("route")
            path = getattr(route, "path", request.url.path)
            logger.info(
                "request_completed",
                method=request.method,
                path=path,
                status_code=status_code,
                duration_ms=round((time.perf_counter() - start) * 1000, 3),
            )
        finally:
            structlog.contextvars.clear_contextvars()


@app.exception_handler(DeviceAlreadyExistsError)
async def device_already_exists_handler(
    request: Request, exc: DeviceAlreadyExistsError
) -> JSONResponse:
    """Translate duplicate-device domain errors to HTTP 409 responses."""
    logger.warning(
        "domain_error",
        error_type=type(exc).__name__,
        device_id=device_id_fingerprint(exc.device_id) if exc.device_id is not None else None,
    )
    return JSONResponse(
        status_code=409,
        content={"detail": str(exc)},
    )


@app.exception_handler(DeviceNotFoundError)
async def device_not_found_handler(
    request: Request, exc: DeviceNotFoundError
) -> JSONResponse:
    """Translate missing-device domain errors to HTTP 404 responses."""
    logger.warning(
        "domain_error",
        error_type=type(exc).__name__,
        device_id=device_id_fingerprint(exc.device_id) if exc.device_id is not None else None,
    )
    return JSONResponse(
        status_code=404,
        content={"detail": str(exc)},
    )


app.include_router(devices_router)
app.include_router(alerts_router)
app.include_router(health_router)
