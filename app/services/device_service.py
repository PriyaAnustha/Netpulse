from __future__ import annotations

import structlog

from app.events import create_offline_alert
from app.models import (
    AlertResponse,
    DeviceCreate,
    DeviceResponse,
    DeviceStatus,
    DeviceSummary,
)
from app.repositories.contracts import DeviceRepository


class DeviceAlreadyExistsError(Exception):
    pass


class DeviceNotFoundError(Exception):
    pass


class DeviceService:
    def __init__(self, repository: DeviceRepository) -> None:
        self._repository = repository

    def register(self, device: DeviceCreate) -> DeviceResponse:
        if self._repository.get_device(device.device_id) is not None:
            raise DeviceAlreadyExistsError(device.device_id)
        registered = self._repository.add_device(device)
        structlog.get_logger(__name__).info(
            "device_registered", device_id=device.device_id
        )
        return registered

    def list(
        self,
        *,
        status: DeviceStatus | None = None,
        device_type: str | None = None,
        search: str | None = None,
        limit: int | None = None,
        offset: int | None = None,
    ) -> list[DeviceResponse]:
        devices = self._repository.list_devices()

        if status is not None:
            devices = [device for device in devices if device.status == status]
        if device_type is not None:
            devices = [
                device
                for device in devices
                if device.device_type == device_type
            ]
        if search:
            needle = search.casefold()
            devices = [
                device
                for device in devices
                if needle in device.name.casefold()
                or needle in str(device.ip_address).casefold()
            ]

        devices.sort(key=lambda device: device.device_id)
        if limit is None:
            if offset is None:
                return devices
            limit = 50
        start = offset or 0
        return devices[start : start + limit]

    def get_device_summary(self) -> DeviceSummary:
        devices = self._repository.list_devices()
        return DeviceSummary(
            total_devices=len(devices),
            online_count=sum(device.status == "online" for device in devices),
            offline_count=sum(device.status == "offline" for device in devices),
            device_types=sorted({device.device_type for device in devices}),
        )

    def get_device(self, device_id: str) -> DeviceResponse:
        device = self._repository.get_device(device_id)
        if device is None:
            raise DeviceNotFoundError(device_id)
        return device

    def get(self, device_id: str) -> DeviceResponse:
        return self.get_device(device_id)

    def update_status(
        self, device_id: str, status: DeviceStatus
    ) -> DeviceResponse:
        current = self._repository.get_device(device_id)
        if current is None:
            raise DeviceNotFoundError(device_id)

        updated = self._repository.update_status(device_id, status)
        if updated is None:
            raise DeviceNotFoundError(device_id)

        if current.status != status:
            structlog.get_logger(__name__).info(
                "device_status_changed",
                device_id=device_id,
                old_status=current.status,
                new_status=status,
            )

        if current.status == "online" and status == "offline":
            create_offline_alert(self._repository, device_id)
            structlog.get_logger(__name__).info(
                "offline_alert_created", device_id=device_id
            )
        return updated

    def list_alerts(self) -> list[AlertResponse]:
        return self._repository.list_alerts()