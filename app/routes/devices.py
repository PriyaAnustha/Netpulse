"""HTTP endpoints for device management, alerts, and health."""

from fastapi import APIRouter, HTTPException, status

from app.models import (
    AlertResponse,
    DeviceCreate,
    DeviceResponse,
    HealthResponse,
    StatusUpdate,
)
from app.services.device_service import (
    DeviceAlreadyExistsError,
    DeviceNotFoundError,
    device_service,
)

router = APIRouter(prefix="/devices", tags=["devices"])
alerts_router = APIRouter(tags=["alerts"])
health_router = APIRouter(tags=["health"])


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
def create_device(device: DeviceCreate) -> DeviceResponse:
    """Create and return a device."""
    try:
        return device_service.register(device)
    except DeviceAlreadyExistsError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail=str(exc)
        ) from exc


@router.get("", response_model=list[DeviceResponse])
def list_devices() -> list[DeviceResponse]:
    """Return all registered devices."""
    return device_service.list()


@router.get(
    "/{device_id}",
    response_model=DeviceResponse,
    responses={
        status.HTTP_404_NOT_FOUND: {"description": "Device was not found."}
    },
)
def get_device(device_id: str) -> DeviceResponse:
    """Return a device by its identifier."""
    try:
        return device_service.get(device_id)
    except DeviceNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)
        ) from exc


@router.patch(
    "/{device_id}/status",
    response_model=DeviceResponse,
    responses={
        status.HTTP_404_NOT_FOUND: {"description": "Device was not found."}
    },
)
def update_device_status(device_id: str, update: StatusUpdate) -> DeviceResponse:
    """Update a device's status."""
    try:
        return device_service.update_status(device_id, update)
    except DeviceNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)
        ) from exc


@alerts_router.get("/alerts", response_model=list[AlertResponse])
def list_alerts() -> list[AlertResponse]:
    """Return alerts from the shared in-memory repository."""
    return device_service.list_alerts()


@health_router.get("/health", response_model=HealthResponse)
def health_check() -> HealthResponse:
    """Report that the API is healthy."""
    return HealthResponse(status="ok")
