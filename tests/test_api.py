import asyncio
import json

import pytest
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient
from fastapi.exceptions import RequestValidationError
from fastapi.routing import APIRoute
from pydantic import ValidationError

from app.main import create_app
from app.models import DeviceCreate
from app.repositories.device_repository import InMemoryDeviceRepository
from app.routes.devices import router as devices_router
from app.services.device_service import (
    DeviceAlreadyExistsError,
    DeviceNotFoundError,
)


@pytest.fixture
def app() -> FastAPI:
    return create_app(InMemoryDeviceRepository())


def make_request(app: FastAPI) -> Request:
    return Request(
        {
            "type": "http",
            "asgi": {"version": "3.0"},
            "http_version": "1.1",
            "method": "GET",
            "scheme": "http",
            "server": ("testserver", 80),
            "client": ("testclient", 123),
            "path": "/",
            "raw_path": b"/",
            "query_string": b"",
            "headers": [],
            "app": app,
        }
    )


def test_all_eight_endpoints_are_registered_and_summary_precedes_device_id(
    app: FastAPI,
) -> None:
    paths = app.openapi()["paths"]
    operations = {
        (method, path)
        for path, path_operations in paths.items()
        for method in path_operations
    }

    assert operations == {
        ("post", "/devices"),
        ("get", "/devices"),
        ("get", "/devices/summary"),
        ("get", "/devices/{device_id}"),
        ("get", "/devices/{device_id}/probe"),
        ("patch", "/devices/{device_id}/status"),
        ("get", "/alerts"),
        ("get", "/health"),
    }

    route_paths = [
        route.path for route in devices_router.routes if isinstance(route, APIRoute)
    ]
    assert route_paths.index("/devices/summary") < route_paths.index(
        "/devices/{device_id}"
    )


def test_domain_exception_handlers_return_http_error_details(
    app: FastAPI,
) -> None:
    request = make_request(app)
    duplicate_handler = app.exception_handlers[DeviceAlreadyExistsError]
    missing_handler = app.exception_handlers[DeviceNotFoundError]

    duplicate_response = asyncio.run(
        duplicate_handler(request, DeviceAlreadyExistsError("RTR-101"))
    )
    missing_response = asyncio.run(
        missing_handler(request, DeviceNotFoundError("missing"))
    )

    assert duplicate_response.status_code == 409
    assert json.loads(duplicate_response.body) == {
        "detail": "Device 'RTR-101' already exists."
    }
    assert missing_response.status_code == 404
    assert json.loads(missing_response.body) == {
        "detail": "Device 'missing' not found."
    }


def test_fastapi_validation_handler_remains_422(app: FastAPI) -> None:
    handler = app.exception_handlers[RequestValidationError]
    error = RequestValidationError(
        [{"loc": ("body", "status"), "msg": "Field required", "type": "missing"}]
    )

    response = asyncio.run(handler(make_request(app), error))

    assert response.status_code == 422


def test_device_model_rejects_invalid_request_values() -> None:
    device = {
        "device_id": "RTR-101",
        "name": "Branch Router",
        "device_type": "router",
        "ip_address": "192.168.10.1",
        "status": "online",
    }

    for field, value in (
        ("ip_address", "999.999.999.999"),
        ("device_type", "firewall"),
        ("status", "unknown"),
    ):
        with pytest.raises(ValidationError):
            DeviceCreate(**{**device, field: value})


def test_list_devices_filters_searches_sorts_and_paginates(app: FastAPI) -> None:
    with TestClient(app) as client:
        rows = [
            ("RTR-Z", "Cisco Branch", "router", "192.168.1.2", "online"),
            ("RTR-A", "Office Router", "router", "192.168.1.1", "offline"),
            ("SW-1", "Cisco Access", "switch", "10.0.0.1", "online"),
        ]
        for device_id, name, device_type, ip_address, status in rows:
            response = client.post(
                "/devices",
                json={
                    "device_id": device_id,
                    "name": name,
                    "device_type": device_type,
                    "ip_address": ip_address,
                    "status": status,
                },
            )
            assert response.status_code == 201

        filtered = client.get("/devices?status=online&device_type=router")
        assert [row["device_id"] for row in filtered.json()] == ["RTR-Z"]

        searched = client.get("/devices?search=Cisco")
        assert [row["device_id"] for row in searched.json()] == ["RTR-Z", "SW-1"]

        paged = client.get("/devices?limit=1&offset=1")
        assert [row["device_id"] for row in paged.json()] == ["RTR-Z"]


def test_list_devices_rejects_invalid_pagination(app: FastAPI) -> None:
    with TestClient(app) as client:
        assert client.get("/devices?limit=0").status_code == 422
        assert client.get("/devices?limit=101").status_code == 422
        assert client.get("/devices?offset=-1").status_code == 422