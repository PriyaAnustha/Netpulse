from typing import Annotated

import structlog
from fastapi import APIRouter, Depends, Query, status

from app.dependencies import get_device_service
from app.models import (
    AlertResponse,
    DeviceCreate,
    DeviceProbeResponse,
    DeviceResponse,
    DeviceStatus,
    DeviceSummary,
    DeviceType,
    StatusUpdate,
)
from app.services.device_service import DeviceService
from app.services.probe import simulate_device_probe


router = APIRouter()


@router.post(
    "/devices",
    response_model=DeviceResponse,
    status_code=status.HTTP_201_CREATED,
    responses={409: {"description": "A device with this ID already exists."}},
)
def register_device(
    device: DeviceCreate,
    service: Annotated[DeviceService, Depends(get_device_service)],
) -> DeviceResponse:
    structlog.get_logger(__name__).info(
        "device_registration_requested", device_id=device.device_id
    )
    return service.register(device)


@router.get("/devices", response_model=list[DeviceResponse])
def list_devices(
    service: Annotated[DeviceService, Depends(get_device_service)],
    status: Annotated[DeviceStatus | None, Query()] = None,
    device_type: Annotated[DeviceType | None, Query()] = None,
    search: Annotated[str | None, Query()] = None,
    limit: Annotated[int | None, Query(ge=1, le=100)] = None,
    offset: Annotated[int | None, Query(ge=0)] = None,
) -> list[DeviceResponse]:
    return service.list(
        status=status,
        device_type=device_type,
        search=search,
        limit=limit,
        offset=offset,
    )


@router.get("/devices/summary", response_model=DeviceSummary)
def get_device_summary(
    service: Annotated[DeviceService, Depends(get_device_service)],
) -> DeviceSummary:
    return service.get_device_summary()


@router.get(
    "/devices/{device_id}",
    response_model=DeviceResponse,
    responses={404: {"description": "Device not found."}},
)
def get_device(
    device_id: str,
    service: Annotated[DeviceService, Depends(get_device_service)],
) -> DeviceResponse:
    return service.get_device(device_id)


def get_existing_device(
    device_id: str,
    service: Annotated[DeviceService, Depends(get_device_service)],
) -> DeviceResponse:
    return service.get_device(device_id)


@router.get("/devices/{device_id}/probe", response_model=DeviceProbeResponse)
async def probe_device(
    device: Annotated[DeviceResponse, Depends(get_existing_device)],
) -> DeviceProbeResponse:
    return await simulate_device_probe(device.device_id)


@router.patch(
    "/devices/{device_id}/status",
    response_model=DeviceResponse,
    responses={404: {"description": "Device not found."}},
)
def update_device_status(
    device_id: str,
    update: StatusUpdate,
    service: Annotated[DeviceService, Depends(get_device_service)],
) -> DeviceResponse:
    return service.update_status(device_id, update.status)


@router.get("/alerts", response_model=list[AlertResponse])
def list_alerts(
    service: Annotated[DeviceService, Depends(get_device_service)],
) -> list[AlertResponse]:
    return service.list_alerts()