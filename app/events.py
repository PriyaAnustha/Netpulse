"""Application events emitted after device changes."""

from dataclasses import dataclass
from hashlib import sha256
from typing import Literal

import structlog

from app.models import AlertResponse
from app.repositories.contracts import DeviceRepository

logger = structlog.get_logger(__name__)

DeviceEventType = Literal["device.created", "device.updated", "device.deleted"]


@dataclass(frozen=True)
class DeviceEvent:
    """Describes a device lifecycle event."""

    event_type: DeviceEventType
    device_id: str


def publish_event(event: DeviceEvent) -> None:
    """Log a device lifecycle event for application-level observability."""
    event_names = {
        "device.created": "device_registered",
        "device.updated": "device_updated",
        "device.deleted": "device_deleted",
    }
    logger.info(
        event_names[event.event_type], device_id=device_id_fingerprint(event.device_id)
    )


def device_id_fingerprint(device_id: str) -> str:
    """Avoid logging untrusted device identifiers or their contents."""
    return sha256(device_id.encode("utf-8", errors="surrogatepass")).hexdigest()


def create_offline_alert(
    repository: DeviceRepository, device_id: str
) -> None:
    """Create an alert when a device transitions to offline."""
    repository.save_alert(
        AlertResponse(device_id=device_id, message=f"Device {device_id} is offline")
    )
