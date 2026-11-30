"""Tests for request completion and error logging."""

import json
import logging
from hashlib import sha256

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.services.device_service import DeviceService


def test_request_logs_template_and_domain_errors(
    caplog: pytest.LogCaptureFixture,
) -> None:
    payload = {
        "device_id": "LOG-DUP",
        "name": "Router",
        "device_type": "router",
        "ip_address": "192.0.2.1",
    }
    with caplog.at_level(logging.INFO, logger="app"):
        with TestClient(app) as client:
            assert client.post("/devices", json=payload).status_code == 201
            duplicate = client.post(
                "/devices?token=hidden-query",
                json=payload,
                headers={"X-Request-ID": "duplicate"},
            )
            missing = client.get(
                "/devices/unknown-id?password=hidden-query",
                headers={"X-Request-ID": "missing"},
            )
            assert client.get("/unknown-path?token=hidden-query").status_code == 404

    assert duplicate.status_code == 409
    assert duplicate.json() == {"detail": "Device already exists"}
    assert missing.status_code == 404
    assert missing.json() == {"detail": "Device not found"}
    events = [
        json.loads(record.getMessage())
        for record in caplog.records
        if record.name.startswith("app.")
    ]
    warnings = [event for event in events if event["event"] == "domain_error"]
    assert [(event["error_type"], event["device_id"]) for event in warnings] == [
        ("DeviceAlreadyExistsError", sha256(b"LOG-DUP").hexdigest()),
        ("DeviceNotFoundError", sha256(b"unknown-id").hexdigest()),
    ]
    completed = [event for event in events if event["event"] == "request_completed"]
    assert len(completed) == 4
    assert [(event["method"], event["path"], event["status_code"]) for event in completed] == [
        ("POST", "/devices", 201),
        ("POST", "/devices", 409),
        ("GET", "/devices/{device_id}", 404),
        ("GET", "/unknown-path", 404),
    ]
    assert all(event["duration_ms"] >= 0 for event in completed)
    assert completed[1]["request_id"] == "duplicate"
    assert completed[2]["request_id"] == "missing"
    assert all("hidden-query" not in record.getMessage() for record in caplog.records)


def test_unexpected_error_logs_safe_stack_and_one_completion(
    caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail(self: DeviceService, device_id: str) -> None:
        raise RuntimeError("secret-url-and-password")

    monkeypatch.setattr(DeviceService, "get", fail)
    with caplog.at_level(logging.INFO, logger="app"):
        with TestClient(app, raise_server_exceptions=False) as client:
            response = client.get(
                "/devices/example?token=hidden-query",
                headers={"X-Request-ID": "failed-request"},
            )
    assert response.status_code == 500
    events = [
        json.loads(record.getMessage())
        for record in caplog.records
        if record.name.startswith("app.")
    ]
    failures = [event for event in events if event["event"] == "request_failed"]
    completed = [event for event in events if event["event"] == "request_completed"]
    assert len(failures) == len(completed) == 1
    assert failures[0]["level"] == "error"
    assert failures[0]["error_type"] == "RuntimeError"
    assert any(frame["function"] == "fail" for frame in failures[0]["stack_trace"])
    assert failures[0]["request_id"] == "failed-request"
    assert completed[0]["request_id"] == "failed-request"
    assert completed[0]["status_code"] == 500
    assert completed[0]["path"] == "/devices/{device_id}"
    assert all("secret-url-and-password" not in record.getMessage() for record in caplog.records)
    assert all("hidden-query" not in record.getMessage() for record in caplog.records)
