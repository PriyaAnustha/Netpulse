"""Tests for safe application event logging."""

import json
import logging
from datetime import datetime
from hashlib import sha256
from types import SimpleNamespace

import pytest
import structlog
from fastapi.testclient import TestClient

import app.logging_config as logging_config
from app.main import app


def test_logging_configuration_is_idempotent(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    logger = logging.Logger("isolated-app")
    logging_module = SimpleNamespace(
        getLogger=lambda name: logger,
        NOTSET=logging.NOTSET,
        INFO=logging.INFO,
        StreamHandler=logging.StreamHandler,
        Formatter=logging.Formatter,
    )
    monkeypatch.setattr(logging_config, "logging", logging_module)

    logging_config.configure_logging()
    logging_config.configure_logging()

    assert logger.level == logging.INFO
    assert len(logger.handlers) == 1
    logger.handlers[0].close()


def test_structlog_emits_one_json_line_per_event(
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    logger = logging.Logger("isolated-app")
    logging_module = SimpleNamespace(
        getLogger=lambda name: logger,
        NOTSET=logging.NOTSET,
        INFO=logging.INFO,
        StreamHandler=logging.StreamHandler,
        Formatter=logging.Formatter,
    )
    monkeypatch.setattr(logging_config, "logging", logging_module)
    logging_config.configure_logging()
    logging_config.configure_logging()

    try:
        structlog.wrap_logger(logger).info("example", device_id="fingerprint")
        lines = capsys.readouterr().err.splitlines()
        assert len(lines) == 1
        event = json.loads(lines[0])
        assert set(event) == {"event", "level", "timestamp", "device_id"}
        assert event["event"] == "example"
        assert event["level"] == "info"
    finally:
        logger.handlers[0].close()
        logger.handlers.clear()


def test_sensitive_fields_are_redacted_in_json(
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    logger = logging.Logger("isolated-redaction")
    logging_module = SimpleNamespace(
        getLogger=lambda name: logger,
        NOTSET=logging.NOTSET,
        INFO=logging.INFO,
        StreamHandler=logging.StreamHandler,
        Formatter=logging.Formatter,
    )
    monkeypatch.setattr(logging_config, "logging", logging_module)
    logging_config.configure_logging()
    try:
        structlog.wrap_logger(logger).info(
            "redaction_demo",
            token="DEMO-DO-NOT-USE",
            device_id="RTR-TEST",
            Password="fake",
            API_KEY="fake",
            Authorization="fake",
            SECRET="fake",
            token_hint="safe-value",
        )
        lines = capsys.readouterr().err.splitlines()
        assert len(lines) == 1
        event = json.loads(lines[0])
        assert event["token"] == "***"
        assert all(
            event[key] == "***" for key in ("Password", "API_KEY", "Authorization", "SECRET")
        )
        assert event["device_id"] == "RTR-TEST"
        assert event["token_hint"] == "safe-value"
        assert "DEMO-DO-NOT-USE" not in lines[0]
    finally:
        logger.handlers[0].close()
        logger.handlers.clear()


def test_device_events_log_only_fingerprints_and_preserve_responses(
    caplog: pytest.LogCaptureFixture,
) -> None:
    device_id = "token=secret-value"
    missing_id = "password=missing-secret"
    payload = {
        "device_id": device_id,
        "name": "sensitive-name",
        "device_type": "router",
        "ip_address": "192.0.2.1",
    }

    with caplog.at_level(logging.INFO, logger="app"):
        with TestClient(app) as client:
            response = client.post("/devices", json=payload)
            missing = client.get(f"/devices/{missing_id}")

    assert response.status_code == 201
    assert response.json()["device_id"] == device_id
    assert missing.status_code == 404
    assert missing.json() == {"detail": "Device not found"}
    records = [record for record in caplog.records if record.name.startswith("app.")]
    events = [
        event
        for record in records
        if (event := json.loads(record.getMessage()))["event"] != "request_completed"
    ]
    assert len(events) == 3
    for event in events:
        assert {"event", "level", "timestamp", "device_id", "request_id"} <= set(event)
        assert datetime.fromisoformat(event["timestamp"]).tzinfo is not None
    assert [(event["event"], event["level"], event["device_id"]) for event in events] == [
        ("device_registration_requested", "info", sha256(device_id.encode()).hexdigest()),
        ("device_registered", "info", sha256(device_id.encode()).hexdigest()),
        ("domain_error", "warning", sha256(missing_id.encode()).hexdigest()),
    ]
    for record in records:
        assert device_id not in record.getMessage()
        assert missing_id not in record.getMessage()
        assert payload["name"] not in record.getMessage()


def test_workflow_events_are_correlated_and_not_duplicated(
    caplog: pytest.LogCaptureFixture,
) -> None:
    payload = {
        "device_id": "LOG-DEVICE",
        "name": "Router",
        "device_type": "router",
        "ip_address": "192.0.2.42",
    }

    with caplog.at_level(logging.INFO, logger="app"):
        with TestClient(app) as client:
            created = client.post(
                "/devices", json=payload, headers={"X-Request-ID": "registration"}
            )
            updated = client.patch(
                "/devices/LOG-DEVICE/status",
                json={"status": "offline"},
                headers={"X-Request-ID": "transition"},
            )
            repeated = client.patch(
                "/devices/LOG-DEVICE/status",
                json={"status": "offline"},
                headers={"X-Request-ID": "repeat"},
            )
            assert len(client.get("/alerts").json()) == 1

    assert created.status_code == 201
    assert updated.status_code == repeated.status_code == 200
    events = [
        json.loads(record.getMessage())
        for record in caplog.records
        if record.name.startswith("app.")
        and json.loads(record.getMessage())["event"] != "request_completed"
    ]
    assert [(event["event"], event["request_id"]) for event in events] == [
        ("device_registration_requested", "registration"),
        ("device_registered", "registration"),
        ("offline_alert_created", "transition"),
        ("device_status_changed", "transition"),
    ]
    assert all(
        event["device_id"] == sha256(payload["device_id"].encode()).hexdigest()
        for event in events
    )
