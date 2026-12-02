import io
import json
import logging
import re
from collections.abc import Generator, Iterator
from pathlib import Path
from typing import Any

import pytest
import structlog
from fastapi.testclient import TestClient
from sqlalchemy import Engine, create_engine, select
from sqlalchemy.orm import Session, sessionmaker

from app.db.database import Base, get_session
from app.db.models import AlertRow
from app.main import create_app


@pytest.fixture
def client(tmp_path: Path) -> Iterator[tuple[TestClient, Engine, io.StringIO]]:
    engine = create_engine(
        f"sqlite:///{tmp_path / 'logging-test.db'}",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(bind=engine)
    test_session_factory = sessionmaker(
        bind=engine, autoflush=False, autocommit=False
    )

    def override_get_session() -> Generator[Session, None, None]:
        session = test_session_factory()
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    app = create_app()
    app.dependency_overrides[get_session] = override_get_session
    try:
        with TestClient(app, raise_server_exceptions=False) as test_client:
            app_logger = logging.getLogger("app")
            formatter = next(
                handler.formatter
                for handler in app_logger.handlers
                if getattr(handler, "_netpulse_handler", False)
            )
            log_output = io.StringIO()
            capture_handler = logging.StreamHandler(log_output)
            capture_handler.setFormatter(formatter)
            app_logger.addHandler(capture_handler)
            try:
                yield test_client, engine, log_output
            finally:
                app_logger.removeHandler(capture_handler)
    finally:
        app.dependency_overrides.clear()
        engine.dispose()


def make_device() -> dict[str, str]:
    return {
        "device_id": "RTR-TRACE-101",
        "name": "Trace Router",
        "device_type": "router",
        "ip_address": "192.168.10.101",
        "status": "online",
    }


def read_json_logs(output: str) -> list[dict[str, Any]]:
    events = []
    for line in output.splitlines():
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(event, dict):
            events.append(event)
    return events


def test_request_ids_are_generated_supplied_and_validated(
    client: tuple[TestClient, Engine, io.StringIO]
) -> None:
    test_client, _, log_output = client

    generated = test_client.get("/health")
    assert re.fullmatch(r"[0-9a-f]{32}", generated.headers["X-Request-ID"])

    supplied = test_client.get(
        "/health", headers={"X-Request-ID": "lab-trace-101"}
    )
    assert supplied.headers["X-Request-ID"] == "lab-trace-101"

    invalid = test_client.get("/health", headers={"X-Request-ID": "bad.id"})
    assert invalid.headers["X-Request-ID"] != "bad.id"
    assert re.fullmatch(r"[0-9a-f]{32}", invalid.headers["X-Request-ID"])

    logged = log_output.getvalue()
    assert "bad.id" not in logged


def test_device_workflow_events_share_request_id_and_persist_one_alert(
    client: tuple[TestClient, Engine, io.StringIO]
) -> None:
    test_client, engine, log_output = client
    request_id = "lab-trace-workflow"
    headers = {"X-Request-ID": request_id}

    registered = test_client.post("/devices", json=make_device(), headers=headers)
    assert registered.status_code == 201
    assert registered.headers["X-Request-ID"] == request_id

    updated = test_client.patch(
        "/devices/RTR-TRACE-101/status",
        json={"status": "offline"},
        headers=headers,
    )
    assert updated.status_code == 200
    assert updated.headers["X-Request-ID"] == request_id

    logs = read_json_logs(log_output.getvalue())
    workflow_events = [event for event in logs if event.get("request_id") == request_id]
    event_names = {event.get("event") for event in workflow_events}
    assert {
        "device_registration_requested",
        "device_registered",
        "device_status_changed",
        "offline_alert_created",
        "request_completed",
    } <= event_names
    assert all("timestamp" in event and "level" in event for event in workflow_events)

    repeated = test_client.patch(
        "/devices/RTR-TRACE-101/status",
        json={"status": "offline"},
        headers=headers,
    )
    assert repeated.status_code == 200
    with Session(engine) as session:
        alerts = session.scalars(select(AlertRow)).all()
    assert len(alerts) == 1


def test_domain_not_found_logs_one_warning_and_completion(
    client: tuple[TestClient, Engine, io.StringIO]
) -> None:
    test_client, _, log_output = client
    response = test_client.get(
        "/devices/unknown-trace-id",
        headers={"X-Request-ID": "lab-trace-not-found"},
    )

    assert response.status_code == 404
    assert response.headers["X-Request-ID"] == "lab-trace-not-found"
    logs = read_json_logs(log_output.getvalue())
    request_logs = [
        event
        for event in logs
        if event.get("request_id") == "lab-trace-not-found"
    ]
    assert sum(event.get("event") == "device_not_found" for event in request_logs) == 1
    assert any(
        event.get("event") == "request_completed"
        and event.get("status_code") == 404
        and "duration_ms" in event
        for event in request_logs
    )


def test_sensitive_fields_are_redacted_in_rendered_json(
    client: tuple[TestClient, Engine, io.StringIO]
) -> None:
    test_client, _, log_output = client
    test_client.get("/health")
    structlog.get_logger("app.test").info(
        "redaction_check",
        TOKEN="DEMO-DO-NOT-USE",
        device_id="RTR-TEST",
    )

    output = log_output.getvalue()
    event = next(
        event
        for event in read_json_logs(output)
        if event.get("event") == "redaction_check"
    )
    assert event["TOKEN"] == "***"
    assert event["device_id"] == "RTR-TEST"
    assert "DEMO-DO-NOT-USE" not in output


def test_unexpected_error_is_logged_and_response_keeps_request_id(
    client: tuple[TestClient, Engine, io.StringIO],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    test_client, _, log_output = client
    assert test_client.post("/devices", json=make_device()).status_code == 201

    async def fail_probe(device_id: str) -> dict[str, Any]:
        raise RuntimeError("injected test failure")

    monkeypatch.setattr("app.routes.devices.simulate_device_probe", fail_probe)
    response = test_client.get(
        "/devices/RTR-TRACE-101/probe",
        headers={"X-Request-ID": "lab-trace-error"},
    )

    assert response.status_code == 500
    assert response.text == "Internal Server Error"
    assert response.headers["X-Request-ID"] == "lab-trace-error"
    logs = read_json_logs(log_output.getvalue())
    request_logs = [
        event for event in logs if event.get("request_id") == "lab-trace-error"
    ]
    assert any(
        event.get("event") == "request_failed"
        and event.get("error_type") == "RuntimeError"
        for event in request_logs
    )
    assert sum(event.get("event") == "request_completed" for event in request_logs) == 1
    assert any(
        event.get("event") == "request_completed"
        and event.get("status_code") == 500
        for event in request_logs
    )