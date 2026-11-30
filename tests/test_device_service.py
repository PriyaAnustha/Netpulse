"""Unit tests for device service business rules."""

from collections.abc import Iterator
from unittest.mock import Mock

import pytest

import app.services.device_service as device_service_module
from app.models import DeviceCreate, DeviceStatus, StatusUpdate
from app.repositories.device_repository import InMemoryDeviceRepository
from app.services.device_service import (
    DeviceAlreadyExistsError,
    DeviceNotFoundError,
    DeviceService,
)


@pytest.fixture
def device_context() -> Iterator[tuple[InMemoryDeviceRepository, DeviceService]]:
    """Provide fresh in-memory storage and service for each test."""
    repository = InMemoryDeviceRepository()
    yield repository, DeviceService(repository)


def make_device(
    device_id: str = "DEV-201", status: DeviceStatus = "online"
) -> DeviceCreate:
    """Create valid device input for service tests."""
    return DeviceCreate(
        device_id=device_id,
        name="Test Router",
        device_type="router",
        ip_address="192.0.2.201",
        status=status,
    )


def test_register_stores_and_returns_device(
    device_context: tuple[InMemoryDeviceRepository, DeviceService],
) -> None:
    """Register a device and retrieve the matching stored data."""
    repository, service = device_context

    created = service.register(make_device())

    assert created.device_id == "DEV-201"
    assert service.get("DEV-201") == created
    assert repository.list_devices() == [created]


def test_get_device_summary_for_empty_repository(
    device_context: tuple[InMemoryDeviceRepository, DeviceService],
) -> None:
    """Return zero counts and no types when there are no registered devices."""
    _, service = device_context

    summary = service.get_device_summary()

    assert summary.model_dump() == {
        "total_devices": 0,
        "online_count": 0,
        "offline_count": 0,
        "device_types": [],
    }


def test_get_device_summary_counts_statuses_and_sorts_device_types(
    device_context: tuple[InMemoryDeviceRepository, DeviceService],
) -> None:
    """Summarize repository devices with unique, sorted device types."""
    _, service = device_context
    service.register(make_device("DEV-202"))
    service.register(make_device("DEV-203", status="offline"))
    service.register(
        DeviceCreate(
            device_id="DEV-204",
            name="Test Switch",
            device_type="switch",
            ip_address="192.0.2.204",
        )
    )

    summary = service.get_device_summary()

    assert summary.model_dump() == {
        "total_devices": 3,
        "online_count": 2,
        "offline_count": 1,
        "device_types": ["router", "switch"],
    }


def test_register_raises_for_duplicate_id(
    device_context: tuple[InMemoryDeviceRepository, DeviceService],
) -> None:
    """Reject registration when the device ID is already present."""
    _, service = device_context
    service.register(make_device())

    with pytest.raises(DeviceAlreadyExistsError):
        service.register(make_device())


def test_get_raises_for_missing_device(
    device_context: tuple[InMemoryDeviceRepository, DeviceService],
) -> None:
    """Raise the service domain error when a device does not exist."""
    _, service = device_context

    with pytest.raises(DeviceNotFoundError):
        service.get("UNKNOWN")


def test_initial_offline_registration_does_not_create_alert(
    device_context: tuple[InMemoryDeviceRepository, DeviceService],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Do not create a transition alert for a device registered offline."""
    _, service = device_context
    create_alert = Mock()
    monkeypatch.setattr(device_service_module, "create_offline_alert", create_alert)

    device = service.register(make_device(status="offline"))

    assert device.status == "offline"
    create_alert.assert_not_called()


def test_online_to_offline_and_repeated_offline_create_one_alert(
    device_context: tuple[InMemoryDeviceRepository, DeviceService],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Call the offline alert creator once for one online-to-offline transition."""
    repository, service = device_context
    service.register(make_device())
    create_alert = Mock()
    monkeypatch.setattr(device_service_module, "create_offline_alert", create_alert)

    service.update_status("DEV-201", StatusUpdate(status="offline"))
    service.update_status("DEV-201", StatusUpdate(status="offline"))

    create_alert.assert_called_once_with(repository, "DEV-201")


def test_online_to_offline_persists_only_one_alert(
    device_context: tuple[InMemoryDeviceRepository, DeviceService],
) -> None:
    """Persist one alert for an online-to-offline transition."""
    repository, service = device_context
    service.register(make_device())

    service.update_status("DEV-201", StatusUpdate(status="offline"))
    service.update_status("DEV-201", StatusUpdate(status="offline"))

    alerts = repository.list_alerts()
    assert len(alerts) == 1
    assert alerts[0].device_id == "DEV-201"
    assert alerts[0].message == "Device DEV-201 is offline"
