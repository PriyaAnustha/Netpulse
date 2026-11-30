"""FastAPI application entry point."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Request
from fastapi.responses import JSONResponse

from app.db import models as _db_models
from app.db.database import Base, engine, get_session
from app.routes.devices import alerts_router, health_router, router as devices_router
from app.services.device_service import (
    DeviceAlreadyExistsError,
    DeviceNotFoundError,
)

@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Create the lab database tables at application startup."""
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title="Device Management API",
    version="1.0.0",
    lifespan=lifespan,
    dependencies=[Depends(get_session, scope="function")],
)


@app.exception_handler(DeviceAlreadyExistsError)
async def device_already_exists_handler(
    request: Request, exc: DeviceAlreadyExistsError
) -> JSONResponse:
    """Translate duplicate-device domain errors to HTTP 409 responses."""
    return JSONResponse(
        status_code=409,
        content={"detail": str(exc)},
    )


@app.exception_handler(DeviceNotFoundError)
async def device_not_found_handler(
    request: Request, exc: DeviceNotFoundError
) -> JSONResponse:
    """Translate missing-device domain errors to HTTP 404 responses."""
    return JSONResponse(
        status_code=404,
        content={"detail": str(exc)},
    )


app.include_router(devices_router)
app.include_router(alerts_router)
app.include_router(health_router)
