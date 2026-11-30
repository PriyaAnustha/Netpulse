"""In-memory data access for devices and alerts."""

from app.models import AlertResponse, DeviceCreate, DeviceResponse, StatusUpdate


class InMemoryDeviceRepository:
    """Keep device and alert records in memory for the process lifetime."""

    def __init__(self) -> None:
        """Create empty, instance-scoped device and alert storage."""
        self._devices: dict[str, DeviceResponse] = {}
        self._alerts: list[AlertResponse] = []

    def add_device(self, device: DeviceCreate) -> DeviceResponse:
        """Store a device and return a copy of the stored record."""
        stored = DeviceResponse(**device.model_dump())
        self._devices[stored.device_id] = stored
        return stored.model_copy(deep=True)

    def list_devices(self) -> list[DeviceResponse]:
        """Return copies of all stored devices in insertion order."""
        return [device.model_copy(deep=True) for device in self._devices.values()]

    def get_device(self, device_id: str) -> DeviceResponse | None:
        """Return a copy of a device, or None when it does not exist."""
        device = self._devices.get(device_id)
        return device.model_copy(deep=True) if device is not None else None

    def update_status(
        self, device_id: str, update: StatusUpdate
    ) -> DeviceResponse | None:
        """Update a device status and return a copy, or None if missing."""
        existing = self._devices.get(device_id)
        if existing is None:
            return None
        updated = existing.model_copy(update=update.model_dump(), deep=True)
        self._devices[device_id] = updated
        return updated.model_copy(deep=True)

    def save_alert(self, alert: AlertResponse) -> AlertResponse:
        """Store an alert and return a copy of it."""
        stored = alert.model_copy(deep=True)
        self._alerts.append(stored)
        return stored.model_copy(deep=True)

    def list_alerts(self) -> list[AlertResponse]:
        """Return copies of all stored alerts in insertion order."""
        return [alert.model_copy(deep=True) for alert in self._alerts]

    def replace_device(
        self, device_id: str, device: DeviceCreate
    ) -> DeviceResponse | None:
        """Replace an existing device record and return a copy."""
        if device_id not in self._devices:
            return None
        if device.device_id != device_id:
            raise ValueError("device_id in request must match the path")
        return self.add_device(device)

    def delete_device(self, device_id: str) -> bool:
        """Delete a device and report whether it existed."""
        return self._devices.pop(device_id, None) is not None
