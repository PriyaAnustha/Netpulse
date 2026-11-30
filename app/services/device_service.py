"""Business operations for device management."""

from __future__ import annotations

from app.events import DeviceEvent, create_offline_alert, publish_event
from app.models import (
    AlertResponse,
    DeviceCreate,
    DeviceResponse,
    DeviceSummaryResponse,
    StatusUpdate,
)
from app.repositories.contracts import DeviceRepository
from app.repositories.device_repository import InMemoryDeviceRepository


class DeviceAlreadyExistsError(Exception):
    """Raised when registering a device ID that is already in use."""


class DeviceNotFoundError(Exception):
    """Raised when an operation references a device that does not exist."""


class DeviceService:
    """Apply device business operations using the device repository."""

    def __init__(self, repository: DeviceRepository) -> None:
        """Create a service backed by the given repository."""
        self._repository = repository

    def list(self) -> list[DeviceResponse]:
        """Return all devices."""
        return self._repository.list_devices()

    def list_devices(self) -> list[DeviceResponse]:
        """Return all devices."""
        return self.list()

    def get_device_summary(self) -> DeviceSummaryResponse:
        """Return aggregate device counts and sorted unique device types."""
        devices = self._repository.list_devices()
        status_counts = {"online": 0, "offline": 0}
        device_types = set()

        for device in devices:
            status_counts[device.status] += 1
            device_types.add(device.device_type)

        return DeviceSummaryResponse(
            total_devices=len(devices),
            online_count=status_counts["online"],
            offline_count=status_counts["offline"],
            device_types=sorted(device_types),
        )

    def register(self, device: DeviceCreate) -> DeviceResponse:
        """Register a device unless its identifier is already in use."""
        if self._repository.get_device(device.device_id) is not None:
            raise DeviceAlreadyExistsError("Device already exists")
        created = self._repository.add_device(device)
        publish_event(
            DeviceEvent(event_type="device.created", device_id=created.device_id)
        )
        return created

    def get(self, device_id: str) -> DeviceResponse:
        """Return one device or raise when it is missing."""
        device = self._repository.get_device(device_id)
        if device is None:
            raise DeviceNotFoundError("Device not found")
        return device

    def get_device(self, device_id: str) -> DeviceResponse:
        """Return one device or raise when it is missing."""
        return self.get(device_id)

    def create_device(self, device: DeviceCreate) -> DeviceResponse:
        """Alias for registering a device."""
        return self.register(device)

    def replace_device(self, device_id: str, device: DeviceCreate) -> DeviceResponse:
        """Replace a device and emit its update event."""
        updated = self._repository.replace_device(device_id, device)
        if updated is None:
            raise DeviceNotFoundError("Device not found")
        publish_event(DeviceEvent(event_type="device.updated", device_id=device_id))
        return updated

    def update_status(self, device_id: str, update: StatusUpdate) -> DeviceResponse:
        """Update device status and alert on an online-to-offline transition."""
        existing = self._repository.get_device(device_id)
        if existing is None:
            raise DeviceNotFoundError("Device not found")

        updated = self._repository.update_status(device_id, update)
        if updated is None:
            raise DeviceNotFoundError("Device not found")
        if existing.status == "online" and updated.status == "offline":
            create_offline_alert(self._repository, device_id)
        publish_event(DeviceEvent(event_type="device.updated", device_id=device_id))
        return updated

    def update_device(self, device_id: str, update: StatusUpdate) -> DeviceResponse:
        """Alias for updating a device's status."""
        return self.update_status(device_id, update)

    def save_alert(self, alert: AlertResponse) -> AlertResponse:
        """Store and return an alert through the repository."""
        return self._repository.save_alert(alert)

    def list_alerts(self) -> list[AlertResponse]:
        """Return all alerts through the repository."""
        return self._repository.list_alerts()

    def delete_device(self, device_id: str) -> None:
        """Delete a device and emit its deletion event."""
        if not self._repository.delete_device(device_id):
            raise DeviceNotFoundError("Device not found")
        publish_event(DeviceEvent(event_type="device.deleted", device_id=device_id))


device_service = DeviceService(InMemoryDeviceRepository())
