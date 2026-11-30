"""Integration tests for the SQLAlchemy-backed API."""

from pathlib import Path
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

import app.db.database as database
import app.main as main_module
from app.db.models import AlertRow, DeviceRow
from app.models import AlertResponse
from app.repositories.sqlalchemy_device_repository import SQLAlchemyDeviceRepository


def test_persistent_api_across_restarts(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    engine = create_engine(
        f"sqlite:///{tmp_path / 'api.db'}",
        connect_args={"check_same_thread": False},
    )
    factory = Mock(wraps=sessionmaker(bind=engine))
    monkeypatch.setattr(main_module, "engine", engine)
    monkeypatch.setattr(database, "SessionLocal", factory)
    payload = {
        "device_id": "PERSIST-1",
        "name": "Router",
        "device_type": "router",
        "ip_address": "192.0.2.1",
    }

    try:
        with TestClient(main_module.app) as client:
            factory.reset_mock()
            assert client.post("/devices", json=payload).status_code == 201
            factory.assert_called_once_with()
            duplicate = client.post("/devices", json=payload)
            assert duplicate.status_code == 409
            assert duplicate.json() == {"detail": "Device already exists"}
            assert client.get("/devices/missing").status_code == 404
            assert (
                client.post("/devices", json={**payload, "name": ""}).status_code
                == 422
            )
            assert client.get("/devices/PERSIST-1/probe").json() == {
                "device_id": "PERSIST-1",
                "reachable": True,
                "simulated": True,
            }
            assert client.patch(
                "/devices/PERSIST-1/status", json={"status": "offline"}
            ).status_code == 200
            assert client.patch(
                "/devices/PERSIST-1/status", json={"status": "offline"}
            ).status_code == 200
            alerts = client.get("/alerts").json()
            assert len(alerts) == 1
            assert alerts[0]["device_id"] == "PERSIST-1"
            assert client.get("/devices/summary").json() == {
                "total_devices": 1,
                "online_count": 0,
                "offline_count": 1,
                "device_types": ["router"],
            }

        with TestClient(main_module.app) as client:
            assert client.get("/devices/PERSIST-1").json()["status"] == "offline"
            assert len(client.get("/alerts").json()) == 1
    finally:
        engine.dispose()


def test_failed_alert_creation_rolls_back_status(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    engine = create_engine(
        f"sqlite:///{tmp_path / 'rollback.db'}",
        connect_args={"check_same_thread": False},
    )
    factory = sessionmaker(bind=engine)
    monkeypatch.setattr(main_module, "engine", engine)
    monkeypatch.setattr(database, "SessionLocal", factory)
    payload = {
        "device_id": "ROLLBACK-1",
        "name": "Router",
        "device_type": "router",
        "ip_address": "192.0.2.2",
    }

    def fail_save_alert(
        self: SQLAlchemyDeviceRepository, alert: AlertResponse
    ) -> AlertResponse:
        raise RuntimeError("alert write failed")

    try:
        with TestClient(main_module.app, raise_server_exceptions=False) as client:
            assert client.post("/devices", json=payload).status_code == 201
            monkeypatch.setattr(SQLAlchemyDeviceRepository, "save_alert", fail_save_alert)
            assert client.patch(
                "/devices/ROLLBACK-1/status", json={"status": "offline"}
            ).status_code == 500
            assert client.get("/devices/ROLLBACK-1").json()["status"] == "online"
            assert client.get("/alerts").json() == []
        with factory() as session:
            row = session.scalar(
                select(DeviceRow).where(DeviceRow.device_id == "ROLLBACK-1")
            )
            assert row is not None
            assert row.status == "online"
            assert session.scalars(select(AlertRow)).all() == []
    finally:
        engine.dispose()


def test_staged_status_and_alert_roll_back_before_commit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    engine = create_engine(
        f"sqlite:///{tmp_path / 'staged-rollback.db'}",
        connect_args={"check_same_thread": False},
    )
    factory = sessionmaker(bind=engine)
    monkeypatch.setattr(main_module, "engine", engine)
    monkeypatch.setattr(database, "SessionLocal", factory)
    original_save_alert = SQLAlchemyDeviceRepository.save_alert
    staged_alerts: list[AlertResponse] = []

    def fail_after_staging_alert(
        self: SQLAlchemyDeviceRepository, alert: AlertResponse
    ) -> AlertResponse:
        saved = original_save_alert(self, alert)
        staged_alerts.append(saved)
        raise RuntimeError("failure after staging status and alert")

    try:
        with TestClient(main_module.app, raise_server_exceptions=False) as client:
            assert client.post(
                "/devices",
                json={
                    "device_id": "STAGED-1",
                    "name": "Router",
                    "device_type": "router",
                    "ip_address": "192.0.2.3",
                },
            ).status_code == 201
            monkeypatch.setattr(
                SQLAlchemyDeviceRepository, "save_alert", fail_after_staging_alert
            )
            response = client.patch(
                "/devices/STAGED-1/status", json={"status": "offline"}
            )
            assert response.status_code == 500
            assert len(staged_alerts) == 1
            assert staged_alerts[0].device_id == "STAGED-1"

        with factory() as session:
            row = session.scalar(
                select(DeviceRow).where(DeviceRow.device_id == "STAGED-1")
            )
            assert row is not None
            assert row.status == "online"
            assert session.scalars(select(AlertRow)).all() == []
    finally:
        engine.dispose()
