"""Contracts for device and alert storage."""

from typing import Protocol

from app.models import AlertResponse, DeviceCreate, DeviceResponse, StatusUpdate


class DeviceRepository(Protocol):
    """Storage operations required by device services and alert handling."""

    def add_device(self, device: DeviceCreate) -> DeviceResponse: ...

    def list_devices(self) -> list[DeviceResponse]: ...

    def get_device(self, device_id: str) -> DeviceResponse | None: ...

    def update_status(
        self, device_id: str, update: StatusUpdate
    ) -> DeviceResponse | None: ...

    def save_alert(self, alert: AlertResponse) -> AlertResponse: ...

    def list_alerts(self) -> list[AlertResponse]: ...

    def replace_device(
        self, device_id: str, device: DeviceCreate
    ) -> DeviceResponse | None: ...

    def delete_device(self, device_id: str) -> bool: ...
