"""Application events emitted after device changes."""

import logging
from dataclasses import dataclass
from typing import Literal

from app.repositories.device_repository import InMemoryDeviceRepository

logger = logging.getLogger(__name__)

DeviceEventType = Literal["device.created", "device.updated", "device.deleted"]


@dataclass(frozen=True)
class DeviceEvent:
    """Describes a device lifecycle event."""

    event_type: DeviceEventType
    device_id: str


def publish_event(event: DeviceEvent) -> None:
    """Log a device lifecycle event for application-level observability."""
    logger.info(
        "Device event: %s",
        event.event_type,
        extra={"event_type": event.event_type, "device_id": event.device_id},
    )


def create_offline_alert(
    repository: InMemoryDeviceRepository, device_id: str
) -> None:
    """Create an alert when a device transitions to offline."""
    # TODO: Build and persist an offline alert.
    pass
