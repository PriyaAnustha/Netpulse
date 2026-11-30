"""Tests for the device management API."""

from fastapi.testclient import TestClient

from app.main import app
from app.models import AlertResponse, DeviceCreate, StatusUpdate
from app.repositories.device_repository import InMemoryDeviceRepository
from app.services.device_service import (
    DeviceAlreadyExistsError,
    DeviceNotFoundError,
    DeviceService,
)

client = TestClient(app)


def test_repository_keeps_instance_storage_and_returns_copies() -> None:
    """Keep state per repository and protect stored objects from mutation."""
    repository = InMemoryDeviceRepository()
    device = DeviceCreate(
        device_id="REPO-101",
        name="Router",
        device_type="router",
        ip_address="192.0.2.20",
    )

    added = repository.add_device(device)
    added.name = "Changed returned object"
    fetched = repository.get_device("REPO-101")
    assert fetched is not None
    assert fetched.name == "Router"

    fetched.status = "offline"
    listed = repository.list_devices()
    assert listed[0].status == "online"

    updated = repository.update_status(
        "REPO-101", StatusUpdate(status="offline")
    )
    assert updated is not None
    updated.name = "Changed update result"
    assert repository.get_device("REPO-101").name == "Router"
    assert InMemoryDeviceRepository().list_devices() == []


def test_repository_stores_alerts_and_returns_copies() -> None:
    """Persist alerts for the repository lifetime without exposing stored objects."""
    repository = InMemoryDeviceRepository()
    alert = AlertResponse(device_id="REPO-101", message="Device is offline")

    saved = repository.save_alert(alert)
    saved.message = "Changed returned alert"
    listed = repository.list_alerts()
    assert listed[0].message == "Device is offline"

    listed[0].message = "Changed listed alert"
    assert repository.list_alerts()[0].message == "Device is offline"


def test_service_register_rejects_duplicate_device_ids() -> None:
    """Raise a domain error when a device identifier is already registered."""
    service = DeviceService(InMemoryDeviceRepository())
    device = DeviceCreate(
        device_id="SERVICE-101",
        name="Router",
        device_type="router",
        ip_address="192.0.2.30",
    )
    service.register(device)

    try:
        service.register(device)
    except DeviceAlreadyExistsError:
        pass
    else:
        raise AssertionError("Expected duplicate registration to fail")


def test_service_update_requires_existing_device() -> None:
    """Raise a domain error when updating a missing device."""
    service = DeviceService(InMemoryDeviceRepository())

    try:
        service.update_status("MISSING", StatusUpdate(status="offline"))
    except DeviceNotFoundError:
        pass
    else:
        raise AssertionError("Expected missing-device update to fail")


def test_offline_alert_stub_only_runs_on_online_to_offline_transition(
    monkeypatch,
) -> None:
    """Invoke the alert stub only for the first online-to-offline transition."""
    import app.services.device_service as device_service_module

    repository = InMemoryDeviceRepository()
    service = DeviceService(repository)
    service.register(
        DeviceCreate(
            device_id="SERVICE-102",
            name="Switch",
            device_type="switch",
            ip_address="192.0.2.31",
        )
    )
    alert_calls: list[tuple[InMemoryDeviceRepository, str]] = []
    monkeypatch.setattr(
        device_service_module,
        "create_offline_alert",
        lambda repo, device_id: alert_calls.append((repo, device_id)),
    )

    service.update_status("SERVICE-102", StatusUpdate(status="offline"))
    service.update_status("SERVICE-102", StatusUpdate(status="offline"))
    service.update_status("SERVICE-102", StatusUpdate(status="online"))
    assert alert_calls == [(repository, "SERVICE-102")]

    offline_repository = InMemoryDeviceRepository()
    offline_service = DeviceService(offline_repository)
    offline_service.register(
        DeviceCreate(
            device_id="SERVICE-103",
            name="Server",
            device_type="server",
            ip_address="192.0.2.32",
            status="offline",
        )
    )
    offline_service.update_status(
        "SERVICE-103", StatusUpdate(status="offline")
    )
    assert alert_calls == [(repository, "SERVICE-102")]


def test_device_crud_lifecycle() -> None:
    """Create, retrieve, and update a device."""
    created_response = client.post(
        "/devices",
        json={
            "device_id": "DEV-101",
            "name": "Router-01",
            "device_type": "router",
            "ip_address": "192.0.2.10",
        },
    )
    assert created_response.status_code == 201
    created = created_response.json()
    device_id = created["device_id"]
    assert created == {
        "device_id": device_id,
        "name": "Router-01",
        "device_type": "router",
        "ip_address": "192.0.2.10",
        "status": "online",
    }

    assert client.get(f"/devices/{device_id}").json() == created

    updated_response = client.patch(
        f"/devices/{device_id}/status", json={"status": "offline"}
    )
    assert updated_response.status_code == 200
    assert updated_response.json()["status"] == "offline"


def test_device_summary_static_route_returns_summary_shape() -> None:
    """Resolve the static summary route before the device ID route."""
    response = client.get("/devices/summary")

    assert response.status_code == 200
    assert set(response.json()) == {
        "total_devices",
        "online_count",
        "offline_count",
        "device_types",
    }


def test_device_probe_is_simulated_and_does_not_change_device_status() -> None:
    """Return a simulated probe result without mutating device state."""
    payload = {
        "device_id": "DEV-PROBE",
        "name": "Probe router",
        "device_type": "router",
        "ip_address": "192.0.2.41",
    }
    assert client.post("/devices", json=payload).status_code == 201

    response = client.get("/devices/DEV-PROBE/probe")

    assert response.status_code == 200
    assert response.json() == {
        "device_id": "DEV-PROBE",
        "reachable": True,
        "simulated": True,
    }
    assert client.get("/devices/DEV-PROBE").json()["status"] == "online"


def test_probe_missing_device_returns_not_found() -> None:
    """Use the shared domain error handler when probing a missing device."""
    response = client.get("/devices/DEV-PROBE-MISSING/probe")

    assert response.status_code == 404
    assert response.json() == {"detail": "Device not found"}


def test_device_creation_validates_required_fields() -> None:
    """Reject device input with empty required values."""
    response = client.post(
        "/devices",
        json={
            "device_id": "DEV-102",
            "name": "",
            "device_type": "router",
            "ip_address": "192.0.2.11",
        },
    )
    assert response.status_code == 422


def test_update_missing_device_returns_not_found() -> None:
    """Return 404 when an update targets an unknown device."""
    response = client.patch(
        "/devices/DEV-99999/status", json={"status": "offline"}
    )
    assert response.status_code == 404
    assert response.json() == {"detail": "Device not found"}

    get_response = client.get("/devices/DEV-99999")
    assert get_response.status_code == 404
    assert get_response.json() == {"detail": "Device not found"}


def test_device_creation_rejects_non_ipv4_and_unknown_enums() -> None:
    """Reject invalid address, device type, and status values."""
    base = {
        "device_id": "DEV-103",
        "name": "Device",
        "device_type": "router",
        "ip_address": "2001:db8::1",
    }
    assert client.post("/devices", json=base).status_code == 422

    invalid_type = {**base, "ip_address": "192.0.2.12", "device_type": "firewall"}
    assert client.post("/devices", json=invalid_type).status_code == 422

    invalid_status = {**base, "ip_address": "192.0.2.12", "status": "maintenance"}
    assert client.post("/devices", json=invalid_status).status_code == 422


def test_health_endpoint_returns_ok() -> None:
    """Return the health response for the API."""
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_duplicate_registration_returns_conflict() -> None:
    """Translate duplicate device registration to HTTP 409."""
    payload = {
        "device_id": "DEV-DUPLICATE",
        "name": "Duplicate test device",
        "device_type": "router",
        "ip_address": "192.0.2.40",
    }
    assert client.post("/devices", json=payload).status_code == 201
    response = client.post("/devices", json=payload)
    assert response.status_code == 409
    assert response.json() == {"detail": "Device already exists"}
