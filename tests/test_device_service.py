import asyncio

import pytest

from app.models import DeviceCreate
from app.repositories.device_repository import InMemoryDeviceRepository
from app.services.device_service import (
    DeviceAlreadyExistsError,
    DeviceNotFoundError,
    DeviceService,
)
from app.services.probe import simulate_device_probe


@pytest.fixture
def service() -> DeviceService:
    return DeviceService(InMemoryDeviceRepository())


def make_device(
    device_id: str = "RTR-101",
    status: str = "online",
    device_type: str = "router",
) -> DeviceCreate:
    return DeviceCreate(
        device_id=device_id,
        name="Branch Router",
        device_type=device_type,
        ip_address="192.168.10.1",
        status=status,
    )


def test_register_device(service: DeviceService) -> None:
    registered = service.register(make_device())

    assert registered.device_id == "RTR-101"
    assert registered.status == "online"
    assert service.get("RTR-101") == registered


def test_duplicate_device_id_raises(service: DeviceService) -> None:
    service.register(make_device())

    with pytest.raises(DeviceAlreadyExistsError):
        service.register(make_device())


def test_missing_device_id_raises(service: DeviceService) -> None:
    with pytest.raises(DeviceNotFoundError):
        service.get("missing")


def test_initial_offline_registration_creates_no_alert(
    service: DeviceService,
) -> None:
    service.register(make_device(status="offline"))

    assert service.list_alerts() == []


def test_online_to_offline_transition_creates_one_alert(
    service: DeviceService,
) -> None:
    service.register(make_device())

    updated = service.update_status("RTR-101", "offline")

    alerts = service.list_alerts()
    assert updated.status == "offline"
    assert len(alerts) == 1
    assert alerts[0].device_id == "RTR-101"
    assert alerts[0].timestamp.tzinfo is not None


def test_repeated_offline_updates_do_not_create_more_alerts(
    service: DeviceService,
) -> None:
    service.register(make_device())
    service.update_status("RTR-101", "offline")

    service.update_status("RTR-101", "offline")

    assert len(service.list_alerts()) == 1


def test_list_searches_names_and_ip_addresses(service: DeviceService) -> None:
    service.register(make_device("RTR-101"))

    assert [device.device_id for device in service.list(search="Branch")] == [
        "RTR-101"
    ]
    assert [device.device_id for device in service.list(search="192.168.10")] == [
        "RTR-101"
    ]
    assert service.list(search="NoSuchDevice") == []


def test_empty_device_summary(service: DeviceService) -> None:
    summary = service.get_device_summary()

    assert summary.total_devices == 0
    assert summary.online_count == 0
    assert summary.offline_count == 0
    assert summary.device_types == []


def test_device_summary_counts_and_sorts_types(service: DeviceService) -> None:
    service.register(make_device("RTR-101", "online", "router"))
    service.register(make_device("SRV-101", "offline", "server"))
    service.register(make_device("SWT-101", "online", "switch"))
    service.register(make_device("RTR-102", "offline", "router"))

    summary = service.get_device_summary()

    assert summary.total_devices == 4
    assert summary.online_count == 2
    assert summary.offline_count == 2
    assert summary.device_types == ["router", "server", "switch"]


def test_simulated_probe_result_does_not_change_device_or_alerts(
    service: DeviceService,
) -> None:
    service.register(make_device())

    result = asyncio.run(simulate_device_probe("RTR-101"))

    assert result == {
        "device_id": "RTR-101",
        "reachable": True,
        "simulated": True,
    }
    assert service.get_device("RTR-101").status == "online"
    assert service.list_alerts() == []