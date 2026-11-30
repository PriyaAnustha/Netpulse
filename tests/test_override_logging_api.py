"""Request logging and persistence through an overridden test session."""

import json
import logging
import re
from datetime import datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.db.models import AlertRow, DeviceRow
from app.models import AlertResponse
from app.repositories.sqlalchemy_device_repository import SQLAlchemyDeviceRepository


@pytest.mark.parametrize(
    ("headers", "expected"),
    [
        ({}, None),
        ({"X-Request-ID": "safe_ID-123"}, "safe_ID-123"),
        ({"X-Request-ID": "invalid value"}, None),
    ],
)
def test_request_id_in_rendered_json(
    overridden_client: TestClient,
    headers: dict[str, str],
    expected: str | None,
    capsys: pytest.CaptureFixture[str],
) -> None:
    app_logger = logging.getLogger("app")
    handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter("%(message)s"))
    old_level = app_logger.level
    app_logger.setLevel(logging.INFO)
    app_logger.addHandler(handler)
    try:
        response = overridden_client.get("/health", headers=headers)
        lines = capsys.readouterr().err.splitlines()
    finally:
        app_logger.removeHandler(handler)
        handler.close()
        app_logger.setLevel(old_level)

    assert response.status_code == 200
    request_id = response.headers["X-Request-ID"]
    if expected is None:
        assert re.fullmatch(r"[0-9a-f]{32}", request_id)
        assert request_id != headers.get("X-Request-ID")
    else:
        assert request_id == expected

    events = [json.loads(line) for line in lines]
    assert len(events) == 1
    event = events[0]
    assert event["event"] == "request_completed"
    assert event["level"] == "info"
    assert datetime.fromisoformat(event["timestamp"]).tzinfo is not None
    assert event["request_id"] == request_id


def test_offline_transition_persists_one_alert(
    overridden_client: TestClient,
    sqlite_sessions: sessionmaker[Session],
) -> None:
    payload = {
        "device_id": "OVERRIDE-1",
        "name": "Router",
        "device_type": "router",
        "ip_address": "192.0.2.10",
    }
    created = overridden_client.post("/devices", json=payload)
    assert created.status_code == 201
    assert created.json()["status"] == "online"

    for _ in range(2):
        response = overridden_client.patch(
            "/devices/OVERRIDE-1/status", json={"status": "offline"}
        )
        assert response.status_code == 200
        assert response.json()["status"] == "offline"

    alerts = overridden_client.get("/alerts").json()
    assert len(alerts) == 1
    assert alerts[0]["device_id"] == payload["device_id"]
    with sqlite_sessions() as session:
        device = session.get(DeviceRow, payload["device_id"])
        persisted_alerts = session.scalars(select(AlertRow)).all()
        assert device is not None and device.status == "offline"
        assert len(persisted_alerts) == 1
        assert persisted_alerts[0].device_id == payload["device_id"]


def test_override_rolls_back_status_and_alert_on_failure(
    overridden_client: TestClient,
    sqlite_sessions: sessionmaker[Session],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    payload = {
        "device_id": "OVERRIDE-ROLLBACK",
        "name": "Router",
        "device_type": "router",
        "ip_address": "192.0.2.11",
    }
    assert overridden_client.post("/devices", json=payload).status_code == 201
    original_save_alert = SQLAlchemyDeviceRepository.save_alert

    def fail_after_staging(
        repository: SQLAlchemyDeviceRepository, alert: AlertResponse
    ) -> AlertResponse:
        original_save_alert(repository, alert)
        raise RuntimeError("test transaction failure")

    monkeypatch.setattr(SQLAlchemyDeviceRepository, "save_alert", fail_after_staging)
    with pytest.raises(RuntimeError, match="test transaction failure"):
        overridden_client.patch(
            "/devices/OVERRIDE-ROLLBACK/status", json={"status": "offline"}
        )

    with sqlite_sessions() as session:
        device = session.get(DeviceRow, payload["device_id"])
        assert device is not None and device.status == "online"
        assert session.scalars(select(AlertRow)).all() == []
