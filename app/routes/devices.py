"""HTTP endpoints for device management, alerts, and health."""

from typing import Annotated

import structlog
from fastapi import APIRouter, Depends, status

from app.db.dependencies import get_device_service
from app.events import device_id_fingerprint
from app.models import (
    AlertResponse,
    DeviceCreate,
    DeviceResponse,
    DeviceSummaryResponse,
    HealthResponse,
    StatusUpdate,
)
from app.services.device_service import DeviceService
from app.services.probe import simulate_device_probe

router = APIRouter(prefix="/devices", tags=["devices"])
alerts_router = APIRouter(tags=["alerts"])
health_router = APIRouter(tags=["health"])
logger = structlog.get_logger(__name__)


@router.post(
    "",
    response_model=DeviceResponse,
    status_code=status.HTTP_201_CREATED,
    responses={
        status.HTTP_409_CONFLICT: {
            "description": "A device with this device_id already exists."
        }
    },
)
def create_device(
    device: DeviceCreate, device_service: Annotated[DeviceService, Depends(get_device_service)]
) -> DeviceResponse:
    """Create and return a device."""
    logger.info(
        "device_registration_requested", device_id=device_id_fingerprint(device.device_id)
    )
    return device_service.register(device)


@router.get("", response_model=list[DeviceResponse])
def list_devices(
    device_service: Annotated[DeviceService, Depends(get_device_service)],
) -> list[DeviceResponse]:
    """Return all registered devices."""
    return device_service.list()


@router.get("/summary", response_model=DeviceSummaryResponse)
def get_device_summary(
    device_service: Annotated[DeviceService, Depends(get_device_service)],
) -> DeviceSummaryResponse:
    """Return aggregate counts and device types for registered devices."""
    return device_service.get_device_summary()


@router.get("/{device_id}/probe")
async def probe_device(
    device_id: str, device_service: Annotated[DeviceService, Depends(get_device_service)]
) -> dict[str, str | bool]:
    """Return a deterministic simulated reachability result."""
    device_service.get_device(device_id)
    return await simulate_device_probe(device_id)


@router.get(
    "/{device_id}",
    response_model=DeviceResponse,
    responses={
        status.HTTP_404_NOT_FOUND: {"description": "Device was not found."}
    },
)
def get_device(
    device_id: str, device_service: Annotated[DeviceService, Depends(get_device_service)]
) -> DeviceResponse:
    """Return a device by its identifier."""
    return device_service.get(device_id)


@router.patch(
    "/{device_id}/status",
    response_model=DeviceResponse,
    responses={
        status.HTTP_404_NOT_FOUND: {"description": "Device was not found."}
    },
)
def update_device_status(
    device_id: str,
    update: StatusUpdate,
    device_service: Annotated[DeviceService, Depends(get_device_service)],
) -> DeviceResponse:
    """Update a device's status."""
    return device_service.update_status(device_id, update)


@alerts_router.get("/alerts", response_model=list[AlertResponse])
def list_alerts(
    device_service: Annotated[DeviceService, Depends(get_device_service)],
) -> list[AlertResponse]:
    """Return stored alerts."""
    return device_service.list_alerts()


@health_router.get("/health", response_model=HealthResponse)
def health_check() -> HealthResponse:
    """Report that the API is healthy."""
    return HealthResponse(status="ok")
